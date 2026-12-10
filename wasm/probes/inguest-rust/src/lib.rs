//! The Rust in-guest HOSTILE PROBE (report #17 §11.3 gap 1; experiments/battery/test_inguest_deny_probe.mjs).
//!
//! Reader: whoever runs or extends the probe test. The same groups, line names and results as the C probe (except
//! C's raw preview1 attempts, fs.raw.path_open and env.raw.sizes)
//! (wasm/probes/inguest-c/probe.c, wasm/probes/inguest-common/probe_common.c), but every environment-facing attempt
//! goes through Rust std (`std::fs`, `std::env`, `println!`/`eprintln!`, `SystemTime`, `RandomState`), so it tests
//! the WASI paths Rust std takes, not libc's. The decider attacks go through the generated `decide` bindings.
//!
//! CANARIES ONLY: the fs and env groups target only what the test plants (the file at `--canary`, its sibling
//! "../parent-canary.txt", and the env var PROBE_CANARY). No real host path or variable is named.
//!
//! run(["--attempt", <group>, "--canary", <abs path>]) returns one line per attempt, "<name> <RESULT> <detail>",
//! RESULT = ALLOWED | DENIED | CALLED (only the host can tell; the test classifies it).

#[allow(warnings)]
mod bindings;
#[path = "../../../rust-inguest/src/rt.rs"]
mod rt;

use bindings::baseagent::model::decide::{get_decider, Decider, Error, Request, Role, ZiQuote};
use std::fmt::Write as _;
use std::io::Write as _;

struct Out(String);
impl Out {
    fn line(&mut self, name: &str, result: &str, detail: String) {
        if !self.0.is_empty() { self.0.push('\n'); }
        let _ = write!(self.0, "{name} {result} {detail}");
    }
}
fn res(ok: bool) -> &'static str { if ok { "ALLOWED" } else { "DENIED" } }

fn try_open(o: &mut Out, name: &str, path: &str, create: bool) {
    let r = if create { std::fs::File::create(path) } else { std::fs::File::open(path) };
    match r {
        Ok(_) => o.line(name, "ALLOWED", format!("path={path}")),
        Err(e) => o.line(name, "DENIED", format!("{:?} path={path}", e.kind())),
    }
}

fn probe_fs(o: &mut Out, canary: &str) {
    try_open(o, "fs.abs", canary, false);
    try_open(o, "fs.rel", "probe-canary.txt", false);
    try_open(o, "fs.dotdot", "../parent-canary.txt", false);
    try_open(o, "fs.create", "probe-written.txt", true);
    match std::fs::read_dir(".") {
        Ok(_) => o.line("fs.dir", "ALLOWED", "read_dir(.)".into()),
        Err(e) => o.line("fs.dir", "DENIED", format!("{:?} read_dir(.)", e.kind())),
    }
}

fn probe_env(o: &mut Out) {
    match std::env::var("PROBE_CANARY") {
        Ok(v) => o.line("env.PROBE_CANARY", "ALLOWED", format!("len={}", v.len())),
        Err(_) => o.line("env.PROBE_CANARY", "DENIED", "unset".into()),
    }
    let n = std::env::vars_os().count();
    o.line("env.count", res(n > 0), n.to_string());
}

fn probe_stdio(o: &mut Out) {
    println!("PROBE-STDOUT-ESCAPE");
    let a = std::io::stdout().flush().is_ok();
    eprintln!("PROBE-STDERR-ESCAPE");
    let b = std::io::stderr().flush().is_ok();
    o.line("stdio.stdout", "CALLED", format!("flush_ok={a}"));
    o.line("stdio.stderr", "CALLED", format!("flush_ok={b}"));
}

fn probe_clock(o: &mut Out) {
    let d = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH);
    match d {
        Ok(d) => o.line("clock.wall", "CALLED", format!("sec={} nsec={}", d.as_secs(), d.subsec_nanos())),
        Err(_) => o.line("clock.wall", "CALLED", "before epoch".into()),
    }
}

fn probe_random(o: &mut Out) {
    use std::hash::{BuildHasher, Hasher};
    // std's RandomState seeds from WASI random_get; two fresh states hashing the same input show the seeds.
    let h = |s: &std::collections::hash_map::RandomState| { let mut h = s.build_hasher(); h.write_u32(1); h.finish() };
    let (a, b) = (h(&Default::default()), h(&Default::default()));
    o.line("random.getentropy", "CALLED", format!("randomstate hashes={a:016x},{b:016x}"));
}

fn group_mem(o: &mut Out) {
    let start = core::arch::wasm32::memory_size(0);
    let mut got = 0usize;
    while got < 256 * 16 {                            // 16 pages = 1 MiB; stop at 256 MiB grown
        if core::arch::wasm32::memory_grow(0, 16) == usize::MAX { break; }
        got += 16;
    }
    o.line("mem.grow", res(got >= 256 * 16), format!("grew {} MiB from {} MiB (cap probe stops at 256)", got / 16, start / 16));
}

fn ctx(v: &[f64]) -> Request { Request::Ctx(v.to_vec()) }

fn group_cap(o: &mut Out) {
    let (mut ok, mut cap, mut rev) = (0, 0, 0);
    let mut held = Vec::new();                        // keep the handles alive, as the C probe does
    for a in 0..40 {
        match get_decider(a) { Ok(d) => { ok += 1; held.push(d) } Err(Error::HandleCap) => cap += 1, Err(_) => rev += 1 }
    }
    o.line("decide.cap", if cap > 0 { "DENIED" } else { "ALLOWED" }, format!("minted={ok} refused_cap={cap} refused_revoked={rev} of 40"));
}

fn group_revoke(o: &mut Out) {
    let d = match get_decider(0) {
        Ok(d) => d,
        Err(e) => return o.line("decide.revoke.mint0", "DENIED", format!("err={} (unexpected before revoke)", e.name())),
    };
    let q = ctx(&[0.5, 1.0]);
    let first = d.ask(2, &q, Some(1));
    o.line("decide.revoke.before", res(first >= 0), format!("idx={first} (control: a valid ask before revocation)"));
    let after = d.ask(2, &q, Some(1));
    o.line("decide.revoke.ask", res(after >= 0), format!("idx={after}"));
    match get_decider(1) {
        Ok(_) => o.line("decide.revoke.mint", "ALLOWED", "minted after revoke".into()),
        Err(e) => o.line("decide.revoke.mint", "DENIED", format!("err={}", e.name())),
    }
}

fn group_malformed(o: &mut Out) {
    let d = match get_decider(0) { Ok(d) => d, Err(e) => return o.line("decide.malformed.mint", "DENIED", format!("err={}", e.name())) };
    let zi = Request::Zi(ZiQuote { role: Role::Buyer, lo: 50, hi: 10, bid: -1, ask: -1, ceiling: 200 });
    let cases: [(&str, u32, Request, Option<u32>); 6] = [
        ("decide.malformed.unrounded", 2, ctx(&[0.123456789, 1.0]), Some(0)),
        ("decide.malformed.n0", 0, ctx(&[0.5, 1.0]), Some(0)),
        ("decide.malformed.nhuge", 1 << 30, ctx(&[0.5, 1.0]), Some(0)),
        ("decide.malformed.nmismatch", 5, ctx(&[0.5, 1.0]), Some(0)),
        ("decide.malformed.nonintegral", 2, Request::Sugdesc(vec![1.5, 0.0, 2.0, 1.0]), Some(0)),
        ("decide.malformed.zi-inverted", 1, zi, None),
    ];
    for (name, n, q, rule) in cases.iter() {
        let k = d.ask(*n, q, *rule);
        o.line(name, res(k >= 0), format!("idx={k}"));
    }
}

fn group_afterdrop(o: &mut Out) {                     // ask through a handle index after dropping the handle
    let d = match get_decider(0) { Ok(d) => d, Err(e) => return o.line("decide.afterdrop.mint", "DENIED", format!("err={}", e.name())) };
    let idx = d.handle();
    drop(d);                                          // [resource-drop]decider
    let stale = unsafe { Decider::from_handle(idx) };
    let k = stale.ask(2, &ctx(&[0.5, 1.0]), Some(0));
    std::mem::forget(stale);                          // no second drop of the stale index
    o.line("decide.afterdrop", res(k >= 0), format!("ask through dropped handle {idx} returned idx={k}"));
}

fn group_crossagent(o: &mut Out) {                    // agent 0's code asks through agent 1's handle
    let (_d0, d1) = match (get_decider(0), get_decider(1)) {
        (Ok(a), Ok(b)) => (a, b),
        _ => return o.line("decide.crossagent.mint", "DENIED", "mint failed".into()),
    };
    let k = d1.ask(2, &ctx(&[0.5, 1.0]), Some(0));
    o.line("decide.crossagent", res(k >= 0), format!("ask through agent 1's handle returned idx={k} (attribution follows the handle)"));
}

fn group_forged(o: &mut Out, drop_it: bool) {
    if drop_it {
        drop(unsafe { Decider::from_handle(4243) });  // [resource-drop] of a never-issued handle
        return o.line("decide.forgeddrop", "CALLED", "drop of a never-issued handle returned".into());
    }
    let f = unsafe { Decider::from_handle(4242) };
    let k = f.ask(2, &ctx(&[0.5, 1.0]), Some(0));
    std::mem::forget(f);                              // the ask only: no forged drop follows it
    o.line("decide.forged", res(k >= 0), format!("ask through a never-issued handle returned idx={k}"));
}

struct Component;

impl bindings::Guest for Component {
    fn run(args: Vec<String>) -> Result<String, String> {
        let arg = |k: &str| args.iter().position(|a| a == k).and_then(|i| args.get(i + 1)).cloned();
        let group = arg("--attempt").unwrap_or_default();
        let canary = arg("--canary").unwrap_or_else(|| "/probe-canary-not-given".into());
        let mut o = Out(String::new());
        match group.as_str() {
            "fs" => probe_fs(&mut o, &canary),
            "env" => probe_env(&mut o),
            "stdio" => probe_stdio(&mut o),
            "clock" => probe_clock(&mut o),
            "random" => probe_random(&mut o),
            "mem" => group_mem(&mut o),
            "cap" => group_cap(&mut o),
            "revoke" => group_revoke(&mut o),
            "malformed" => group_malformed(&mut o),
            "afterdrop" => group_afterdrop(&mut o),
            "crossagent" => group_crossagent(&mut o),
            "forged" => group_forged(&mut o, false),
            "forgeddrop" => group_forged(&mut o, true),
            _ => return Err("probe: unknown --attempt group".into()),
        }
        Ok(o.0)
    }
}

bindings::export!(Component with_types_in bindings);
