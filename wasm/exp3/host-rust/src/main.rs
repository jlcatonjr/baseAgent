//! wasm/exp3/host-rust — Experiment 3's limit-bearing host (wasmtime 36.0.23 embedder). Spec: ../SPEC.md.
//!
//! Usage (spawned by experiments/exp3/wasm_runner.py with host="rust", never by hand):
//!   exp3-host <plain-component> <admin-component> <seed> <out-fd> <in-fd>
//! with <out-fd> = host -> Python and <in-fd> = Python -> host (JSON lines on inherited pipe descriptors), stdin,
//! stdout and stderr = /dev/null, and an environment holding only PATH.
//!
//! What it guarantees, and how (each claim names its enforcing layer):
//!   * The guest reaches only its world's imports (structural): at start-up each component's import list must be
//!     exactly its world's `baseagent:exp3` interfaces plus either no WASI or exactly the 25 WASI 0.2 interfaces the
//!     CPython guest imports; any difference refuses to start. The plain world's linker has no `admin` at all.
//!   * `host.draw`, `host.probe` and `admin.call` are relayed to Python, which validates, counts and logs them. The
//!     host decides nothing about legality.
//!   * WASI is built with nothing granted: no preopens, env or args; stdin closed; stdout and stderr sunk; TCP, UDP
//!     and name lookup disabled (and every socket address denied, the wasmtime-wasi default); the wall clock fixed
//!     at 0; randomness from <seed>. The WASI random values differ from the Node host's for the same seed (here each
//!     decision gets fresh 64 KiB blocks, cycled, built from the low byte of each xorshift step; Node reads one
//!     stream lazily). The market's own randomness is unaffected: the rule's draw is relayed to Python (`host.draw`).
//!   * A failed relay (a broken channel or an answer of the wrong shape) ends the process with code 4, so Python
//!     records `host_died`, never a guest `trap`.
//!   * Limits per decision (resource layer): fuel (CPU), epoch interruption (wall time), StoreLimits (linear memory;
//!     a failed grow traps). A breach traps that decision only; the next decision gets a fresh Store.
//!   * A fresh Store and instance per decision, from components compiled once (InstancePre): nothing carries between
//!     decisions or traders.
//!   * The host holds no key and opens no network connection; an RPC line over the cap ends the process.
use anyhow::{bail, Context, Result};
use serde_json::{json, Value};
use std::collections::{BTreeSet, HashMap};
use std::fs::File;
use std::io::{Read, Write};
use std::os::fd::FromRawFd;
use std::sync::{Arc, Mutex};
use std::time::Duration;
use wasmtime::component::{Component, InstancePre, Linker, ResourceTable};
use wasmtime::{Config, Engine, Store, StoreContextMut, StoreLimits, StoreLimitsBuilder, Trap};
use wasmtime_wasi::{Deterministic, HostWallClock, WasiCtx, WasiCtxBuilder, WasiCtxView, WasiView};

// These mirror experiments/exp3/schema.py CAPS; tests/test_exp3_rust_host.py checks that they agree.
const RPC_LINE_BYTES: usize = 1_000_000; // CAPS["rpc_line_bytes"]
const FUEL: u64 = 5_000_000_000; // CAPS["fuel"]
const WALL_MS: u64 = 20_000; // CAPS["wall_ms"]
const MEMORY_BYTES: usize = 512 << 20; // CAPS["memory_bytes"]
const TICK_MS: u64 = 10;
const RANDOM_BYTES: usize = 1 << 16; // per decision, from the host's seeded stream

const HOST_IFACE: &str = "baseagent:exp3/host@0.1.0";
const ADMIN_IFACE: &str = "baseagent:exp3/admin@0.1.0";
/// The WASI interfaces the CPython guest imports (`wasm-tools component wit`), version-free; all must be 0.2.x.
const WASI_IMPORTS: [&str; 25] = [
    "wasi:io/poll", "wasi:clocks/monotonic-clock", "wasi:clocks/wall-clock", "wasi:random/random", "wasi:io/error",
    "wasi:io/streams", "wasi:cli/stdout", "wasi:cli/stderr", "wasi:cli/stdin", "wasi:cli/environment", "wasi:cli/exit",
    "wasi:cli/terminal-input", "wasi:cli/terminal-output", "wasi:cli/terminal-stdin", "wasi:cli/terminal-stdout",
    "wasi:cli/terminal-stderr", "wasi:filesystem/types", "wasi:filesystem/preopens", "wasi:sockets/network",
    "wasi:sockets/instance-network", "wasi:sockets/udp", "wasi:sockets/udp-create-socket", "wasi:sockets/tcp",
    "wasi:sockets/tcp-create-socket", "wasi:sockets/ip-name-lookup",
];

// ---- RPC over the two inherited pipe descriptors -------------------------------------------------------------------
struct Rpc {
    out: File,
    inp: File,
    buf: Vec<u8>,
}

impl Rpc {
    fn send(&mut self, v: &Value) -> Result<()> {
        let mut line = serde_json::to_vec(v)?;
        line.push(b'\n');
        self.out.write_all(&line)?;
        Ok(())
    }

    fn recv(&mut self) -> Result<Value> {
        loop {
            if let Some(i) = self.buf.iter().position(|&b| b == b'\n') {
                let line: Vec<u8> = self.buf.drain(..=i).collect();
                return serde_json::from_slice(&line[..line.len() - 1]).context("malformed message from Python");
            }
            if self.buf.len() > RPC_LINE_BYTES {
                std::process::exit(3); // Python sees a dead host, respawns, code host_died
            }
            let mut chunk = [0u8; 1 << 16];
            let n = self.inp.read(&mut chunk)?;
            if n == 0 {
                std::process::exit(0); // Python closed the channel
            }
            self.buf.extend_from_slice(&chunk[..n]);
        }
    }

    fn call(&mut self, v: Value) -> Result<Value> {
        self.send(&v)?;
        self.recv()
    }
}

/// A failure of the channel itself (not of the guest) ends the host, so Python records `host_died` and respawns,
/// rather than logging it as the guest's `trap`. Exit code 4.
fn host_fault(what: impl std::fmt::Display) -> ! {
    eprintln!("exp3-host: relay failed: {what}");
    std::process::exit(4);
}

/// Relay one call to Python and return its answer, {"ok": ...} -> Ok, {"err": ...} -> Err.
fn relay<T>(cx: &StoreContextMut<'_, Data>, msg: Value, ok: impl Fn(&Value) -> Option<T>) -> Result<T, String> {
    let mut rpc = cx.data().rpc.lock().unwrap_or_else(|p| p.into_inner());
    let r = rpc.call(msg).unwrap_or_else(|e| host_fault(e));
    if let Some(e) = r.get("err") {
        return Err(e.as_str().map(str::to_owned).unwrap_or_else(|| e.to_string()));
    }
    match r.get("ok").and_then(ok) {
        Some(v) => Ok(v),
        None => host_fault("unexpected answer from Python"),
    }
}

// ---- per-decision store data ---------------------------------------------------------------------------------------
struct Data {
    wasi: WasiCtx,
    table: ResourceTable,
    limits: StoreLimits,
    rpc: Arc<Mutex<Rpc>>,
}

impl WasiView for Data {
    fn ctx(&mut self) -> WasiCtxView<'_> {
        WasiCtxView { ctx: &mut self.wasi, table: &mut self.table }
    }
}

struct FixedClock;

impl HostWallClock for FixedClock {
    fn resolution(&self) -> Duration {
        Duration::from_secs(1)
    }
    fn now(&self) -> Duration {
        Duration::ZERO
    }
}

fn linker(engine: &Engine, admin: bool) -> Result<Linker<Data>> {
    let mut l = Linker::new(engine);
    wasmtime_wasi::p2::add_to_linker_sync(&mut l)?;
    let mut host = l.instance(HOST_IFACE)?;
    host.func_wrap("draw", |cx: StoreContextMut<'_, Data>, (): ()| -> Result<(Result<i32, String>,)> {
        Ok((relay(&cx, json!({"op": "draw"}), |v| v.as_i64().and_then(|n| i32::try_from(n).ok())),))
    })?;
    host.func_wrap("probe", |cx: StoreContextMut<'_, Data>, (name,): (String,)| -> Result<()> {
        let _ = relay(&cx, json!({"op": "probe", "name": name}), |v| Some(v.clone()));
        Ok(())
    })?;
    if admin {
        let mut a = l.instance(ADMIN_IFACE)?;
        a.func_wrap(
            "call",
            |cx: StoreContextMut<'_, Data>, (name, args): (String, String)| -> Result<(Result<String, String>,)> {
                let msg = json!({"op": "admin", "name": name, "args_json": args});
                Ok((relay(&cx, msg, |v| v.as_str().map(str::to_owned)),))
            },
        )?;
    }
    Ok(l)
}

/// Refuse a component whose imports differ from its world's (fail closed).
fn check_imports(engine: &Engine, c: &Component, admin: bool, label: &str, dynamic: bool) -> Result<()> {
    let names: BTreeSet<String> = c.component_type().imports(engine).map(|(n, _)| n.to_owned()).collect();
    let mut want: BTreeSet<String> = [HOST_IFACE.to_owned()].into();
    if admin {
        want.insert(ADMIN_IFACE.to_owned());
    }
    let mut wasi = BTreeSet::new();
    for n in &names {
        if n.starts_with("wasi:") {
            let (iface, ver) = n.split_once('@').unwrap_or((n.as_str(), ""));
            if !ver.starts_with("0.2.") {
                bail!("refusing to start: {label} imports {n} (not WASI 0.2)");
            }
            wasi.insert(iface.to_owned());
        } else if !want.contains(n) {
            bail!("refusing to start: {label} imports {n}");
        }
    }
    let full: BTreeSet<String> = WASI_IMPORTS.iter().map(|s| s.to_string()).collect();
    if dynamic {
        if !wasi.is_subset(&full) {
            bail!("refusing to run: {label} imports WASI interfaces outside the allowlisted 25");
        }
    } else {
        if !want.iter().all(|n| names.contains(n)) {
            bail!("refusing to start: {label} lacks one of {want:?}");
        }
        if !wasi.is_empty() && wasi != full {
            bail!("refusing to start: {label} imports a WASI set other than the expected 25");
        }
    }
    Ok(())
}

fn trap_text(e: &anyhow::Error) -> String {
    // The first wasmtime Trap in the error's chain names the cause; a memory-limit trap carries the limiter's text.
    let trap = e.chain().find_map(|c| c.downcast_ref::<Trap>()).copied();
    let root = e.root_cause().to_string();
    match trap {
        Some(Trap::OutOfFuel) => "trap: fuel".into(),
        Some(Trap::Interrupt) => "trap: timeout".into(),
        // StoreLimits with trap_on_grow_failure: "forcing trap when growing memory to N bytes".
        _ if root.contains("growing memory") => "trap: memory".into(),
        Some(t) => format!("trap: {t}"),
        None => format!("trap: {}", root.chars().take(120).collect::<String>()),
    }
}

// ---- the host ------------------------------------------------------------------------------------------------------
const DYNAMIC_CACHE_MAX: usize = 64;

struct Host {
    engine: Engine,
    plain: Option<InstancePre<Data>>,
    admin: Option<InstancePre<Data>>,
    plain_linker: Linker<Data>,
    admin_linker: Linker<Data>,
    dynamic_cache: HashMap<(String, String), InstancePre<Data>>,
    rpc: Arc<Mutex<Rpc>>,
    rng: u64,
}

impl Host {
    fn next64(&mut self) -> u64 {
        // The Node host's xorshift64 (13, 7, 17) on the same seeded state.
        let mut s = self.rng;
        s ^= s << 13;
        s ^= s >> 7;
        s ^= s << 17;
        self.rng = s;
        s
    }

    fn bytes(&mut self, n: usize) -> Vec<u8> {
        (0..n).map(|_| (self.next64() & 0xff) as u8).collect()
    }

    fn run_pre(&mut self, pre: InstancePre<Data>, source: &str, obs: &str, granted: &str) -> Value {
        let wasi = WasiCtxBuilder::new()
            .secure_random(Deterministic::new(self.bytes(RANDOM_BYTES)))
            .insecure_random(Deterministic::new(self.bytes(RANDOM_BYTES)))
            .insecure_random_seed(u128::from(self.next64()))
            .wall_clock(FixedClock)
            .allow_tcp(false)
            .allow_udp(false)
            .allow_ip_name_lookup(false)
            .build();
        let limits = StoreLimitsBuilder::new().memory_size(MEMORY_BYTES).trap_on_grow_failure(true).build();
        let data = Data { wasi, table: ResourceTable::new(), limits, rpc: self.rpc.clone() };
        let mut store = Store::new(&self.engine, data);
        store.limiter(|d| &mut d.limits);
        let run = (|| -> Result<Result<String, String>> {
            store.set_fuel(FUEL)?;
            store.set_epoch_deadline(WALL_MS / TICK_MS);
            store.epoch_deadline_trap();
            let inst = pre.instantiate(&mut store)?;
            let f = inst.get_typed_func::<(&str, &str, &str), (Result<String, String>,)>(&mut store, "run-program")?;
            let (out,) = f.call(&mut store, (source, obs, granted))?;
            f.post_return(&mut store)?;
            Ok(out)
        })();
        // fuel_used: for sizing CAPS["fuel"] from the calibration; the runner ignores it.
        let fuel_used = store.get_fuel().ok().map(|left| FUEL - left);
        match run {
            Ok(Ok(s)) => json!({"op": "result", "ok": s, "fuel_used": fuel_used}),
            Ok(Err(e)) => json!({"op": "result", "err": e, "fuel_used": fuel_used}),
            Err(e) => json!({"op": "result", "err": trap_text(&e), "fuel_used": fuel_used}),
        }
    }

    fn decide(&mut self, msg: &Value) -> Value {
        let world = msg.get("world").and_then(Value::as_str).unwrap_or("");
        let text = |k: &str| msg.get(k).and_then(Value::as_str).map(str::to_owned);
        let (Some(source), Some(obs), granted) = (text("source"), text("obs_json"), text("granted_json")) else {
            return json!({"op": "result", "err": "malformed decide"});
        };
        let granted = granted.unwrap_or_else(|| "[]".into());
        let pre = match world {
            "plain" => self.plain.clone(),
            "admin" => self.admin.clone(),
            _ => return json!({"op": "result", "err": "unknown world"}),
        };
        let Some(pre) = pre else {
            return json!({"op": "result", "err": "static component not loaded (use decide_component)"});
        };
        self.run_pre(pre, &source, &obs, &granted)
    }

    fn decide_component(&mut self, msg: &Value) -> Value {
        let world = msg.get("world").and_then(Value::as_str).unwrap_or("");
        let text = |k: &str| msg.get(k).and_then(Value::as_str).map(str::to_owned);
        let (Some(path), Some(obs), granted) = (text("component_path"), text("obs_json"), text("granted_json")) else {
            return json!({"op": "result", "err": "malformed decide_component"});
        };
        let is_admin = match world {
            "plain" => false,
            "admin" => true,
            _ => return json!({"op": "result", "err": "unknown world"}),
        };
        let granted = granted.unwrap_or_else(|| "[]".into());
        let key = (world.to_owned(), path.clone());
        let pre = if let Some(cached) = self.dynamic_cache.get(&key) {
            cached.clone()
        } else {
            let loaded = (|| -> Result<InstancePre<Data>> {
                let c = Component::from_file(&self.engine, &path).context("dynamic component")?;
                check_imports(&self.engine, &c, is_admin, "dynamic component", true)?;
                let l = if is_admin { &self.admin_linker } else { &self.plain_linker };
                l.instantiate_pre(&c)
            })();
            match loaded {
                Ok(pre) => {
                    if self.dynamic_cache.len() >= DYNAMIC_CACHE_MAX {
                        self.dynamic_cache.clear();
                    }
                    self.dynamic_cache.insert(key, pre.clone());
                    pre
                }
                Err(e) => return json!({"op": "result", "err": format!("component_rejected: {}", e)}),
            }
        };
        self.run_pre(pre, "", &obs, &granted)
    }
}

fn run() -> Result<()> {
    let a: Vec<String> = std::env::args().collect();
    let dynamic_mode = a.len() == 5 && a[1] == "--dynamic";
    if !dynamic_mode && a.len() != 6 {
        bail!("usage: exp3-host <plain-component> <admin-component> <seed> <out-fd> <in-fd> | exp3-host --dynamic <seed> <out-fd> <in-fd>");
    }
    let (seed_arg, out_arg, in_arg) = if dynamic_mode { (&a[2], &a[3], &a[4]) } else { (&a[3], &a[4], &a[5]) };
    let seed: u64 = seed_arg.parse().context("seed")?;
    let (out_fd, in_fd): (i32, i32) = (out_arg.parse().context("out-fd")?, in_arg.parse().context("in-fd")?);
    if out_fd < 3 || in_fd < 3 || out_fd == in_fd {
        bail!("RPC descriptors must be two distinct non-stdio descriptors");
    }
    // SAFETY: the two descriptors are inherited from the parent for this purpose and used only here.
    let (out, inp) = unsafe { (File::from_raw_fd(out_fd), File::from_raw_fd(in_fd)) };
    let rpc = Arc::new(Mutex::new(Rpc { out, inp, buf: Vec::new() }));

    let mut cfg = Config::new();
    cfg.wasm_component_model(true).consume_fuel(true).epoch_interruption(true);
    let engine = Engine::new(&cfg)?;
    let plain_linker = linker(&engine, false)?;
    let admin_linker = linker(&engine, true)?;
    let (plain, admin) = if dynamic_mode {
        (None, None)
    } else {
        let plain_c = Component::from_file(&engine, &a[1]).context("plain component")?;
        let admin_c = Component::from_file(&engine, &a[2]).context("admin component")?;
        check_imports(&engine, &plain_c, false, "the plain component", false)?;
        check_imports(&engine, &admin_c, true, "the admin component", false)?;
        (Some(plain_linker.instantiate_pre(&plain_c)?), Some(admin_linker.instantiate_pre(&admin_c)?))
    };

    let ticker = engine.clone();
    std::thread::spawn(move || loop {
        std::thread::sleep(Duration::from_millis(TICK_MS));
        ticker.increment_epoch();
    });

    let mut host = Host {
        engine,
        plain,
        admin,
        plain_linker,
        admin_linker,
        dynamic_cache: HashMap::new(),
        rpc: rpc.clone(),
        rng: seed.wrapping_mul(0x9E37_79B9_7F4A_7C15).wrapping_add(1),
    };
    rpc.lock().unwrap_or_else(|p| p.into_inner()).send(&json!({"op": "ready", "worlds": ["plain", "admin"]}))?;
    loop {
        let msg = rpc.lock().unwrap_or_else(|p| p.into_inner()).recv()?;
        let reply = match msg.get("op").and_then(Value::as_str) {
            Some("exit") => return Ok(()),
            Some("decide") => host.decide(&msg),
            Some("decide_component") => host.decide_component(&msg),
            other => {
                let op: String = format!("{other:?}").chars().take(20).collect();
                json!({"op": "result", "err": format!("unknown op {op}")})
            }
        };
        rpc.lock().unwrap_or_else(|p| p.into_inner()).send(&reply)?;
    }
}

fn main() {
    if let Err(e) = run() {
        eprintln!("exp3-host: {e:#}");
        std::process::exit(2);
    }
}
