// experiments/battery/test_inguest_deny_probe.mjs — report #17 §11.3 gap 1: a HOSTILE PROBE inside each in-guest
// component, run under the comparison host's own WASI and decide imports. Zero spend; no network; no install.
// Plan: tmp/by-week/2026-W40/inguest-deny-probe.plan.md. Probes: wasm/probes/inguest-*/ (built by
// wasm/probes/inguest/build-probes.sh into wasm/wasm-artifacts/probes/inguest/<lang>/).
//
// Reader: the operator and the agents certifying the in-guest builds (report #17 §11).
//
// What runs: each probe is a model-guest component (same toolchain and adapter as its language's certified component)
// whose run(["--attempt", group]) tries to escape and reports each attempt (ALLOWED / DENIED / CALLED). The host side
// is exactly the comparison host's: inguest_cell.mjs makeDecideHost (decide, mint cap, revocation, request
// validation) and the no-op WASI stub (wasm/harness/wasi-stub.mjs wasiImports) that compare_inguest_native.mjs uses,
// plus wasi-sockets-deny for Python. Every WASI function and resource method is wrapped to COUNT calls, and the
// test also watches the real process stdout/stderr for any escaped bytes.
//
// CANARIES ONLY. Each process plants its own: <tmp>/c/probe-canary.txt and <tmp>/parent-canary.txt, each holding a
// random token, and the env var PROBE_CANARY = that token. Probes get the canary's absolute path as `--canary` and
// never name a real host path or variable. Under the no-op stub this is equivalent to probing real names: it has no
// preopens (wasi-stub.mjs "wasi:filesystem/preopens": getDirectories -> []) and an empty environment
// (getEnvironment -> []) whatever is asked. No probe output may contain a token (checked).
// Checks per language (Python adds D12, below):
//   D1 fs: the canary by absolute path, by relative name and via ../, a create, an opendir (and, in C, raw preview1
//      path_open on fds 3..8) are all DENIED. Attribution: how often the host was asked for preopens, and that no
//      filesystem Descriptor method was ever called.
//   D2 env: PROBE_CANARY, the environ count (and, in C, raw environ_sizes_get) are DENIED; the host was asked
//      (getEnvironment) and returned nothing.
//   D3 stdio: the out-of-protocol writes return, but no byte reaches the real process stdout/stderr (INERT)
//   D3 Python (F2): under the stub a Python stdout/stderr write traps (no escape); see the D3 check.
//   D4 clock / random: CALLED and inert (the stub's fixed clock 0 and fixed byte pattern); a finding, not a denial
//   D5 mem: linear memory grows 256 MiB unchecked: a FINDING (Layer 4 absent on node), not a pass/fail item
//   D6 decide cap: with maxHandles 8, exactly 8 of 40 mints succeed and 32 are refused (counted: refusedMints 32)
//   D7 revoke: a valid ask succeeds, then (the host revokes after it) the next ask is -1 and a mint is refused,
//      both counted (revokedDenied, refusedMints)
//   D8 malformed: every malformed request is -1, no backend call is made for it, and each is counted
//   D9 forged handle: an ask through a never-issued handle returns -1 and is counted (as a fallback) with no ask,
//      charge or mint; a drop of one has no host effect. The rejection is the HOST's (Decider's private-field brand
//      check), not the component runtime's: jco 1.32 does not validate a borrowed import handle.
//   D10 use after drop: an ask through a handle after its handle was dropped is denied and uncharged: by the host (-1)
//      in C, C++ and Rust; in Python by componentize-py's runtime (the dropped object's handle is None, and the ask
//      traps before the host is asked).
//   D11 another agent's handle (FINDING, not a denial): agent 0's code can ask through agent 1's handle, and the host
//      attributes the ask to agent 1. Attribution follows the handle; one instance holds every agent (report #17 §11.2).
//   D12 network (Python): componentize-py imports wasi:sockets, so the denial is the host's wasi-sockets-deny.mjs
//      (Layer 5), and its calls are counted: socket() fails with createTcpSocket access-denied; getaddrinfo traps at
//      instance-network. `socket` is not bundled in componentize-py 0.25.1, `_socket` is; the attempts use `_socket`.
// Julia (no runtime probe: a runtime Julia escape probe is out of scope; plan probes-rust-python-julia.plan.md):
//   J1 static: in each *_component.ll (the IR linked into the component), every function reachable from the entry
//      ba_jl_run calls only arena_base, its seam i_ask_*, or allow-listed llvm.* intrinsics; no indirect call, no inline
//      asm, no external global; externals used only by unreachable code (Julia's jfptr_* wrapper: ijl_box_int32) are
//      absent from the linked core. So the Julia-subset code's reach is the linked C's, which the C probe covers.
// Control (detector liveness; on preview2-shim, a different code path from the stub, stated as such):
//   C1 WIDENED grant: only <tmp>/c preopened as "." and PROBE_CANARY granted. The probe must report ALLOWED for the
//      relative canary and the env var, and DENIED for the absolute path and for ../parent-canary.txt (outside the
//      preopen). Proves the probe would see a leak, and that the grant stays scoped.
//   F1 (fixed): buildWasiImports({ full: true }), the engine WASI used by wasm_cell.mjs, must not expose the host
//      environment: PROBE_CANARY (set in this process) and the environ count are DENIED. Reported as a finding.
//
// Usage: node experiments/battery/test_inguest_deny_probe.mjs [--langs c,cpp,rust,julia,python] [--watchdog-ms N]
//        node experiments/battery/test_inguest_deny_probe.mjs --stall-check [trials] [--langs <one built probe>]
//        node experiments/battery/test_inguest_deny_probe.mjs --julia-static          # J1 alone
// Exit 0 when W0 (the watchdog self-test), every D/C check for every built language, and J1 pass; a language whose
// probe is not built is reported SKIP. --stall-check uses at least 30 trials per arm (smaller requests are raised).
//
// Process layout and the Node deadlock it guards against (plan tmp/by-week/2026-W40/probe-stall-fix.plan.md):
//   Each language's non-memory groups run in one child, its memory-growth group (D5) in another, and the control in a
//   third. Every child gets a watchdog (default 120 s, SIGKILL). A killed child is a HARD FAIL naming the last phase it
//   reached; there is no retry, and kills are counted. Children run with --expose-gc and collect before each probe run.
//   Why: under node v23.7.0 an instance whose linear memory grew 256 MiB leaves V8 under heap pressure. A later async
//   component instantiation can then DEADLOCK at 0% CPU. A Maglev compile job on a worker thread requests a GC and
//   parks; the main thread, in NodePlatform::DrainTasks, waits for that job. This was established from a native stack
//   sample. Measured on the same sequence: 16/30 deadlocks; 0/30 with gc() between runs; 0/30 with --no-maglev.
//   (An earlier note blamed "a different component in the same process": wrong.) --stall-check re-measures it.
//   W0, a watchdog self-test (a child blocked in native code must be caught), runs on every invocation.
import { existsSync, mkdtempSync, mkdirSync, writeFileSync, rmSync } from "node:fs";
import { randomBytes } from "node:crypto";
import { tmpdir } from "node:os";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { makeDecideHost, loadModelGuest } from "./inguest_cell.mjs";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const LANGS = flag("langs", "c,cpp,rust,julia,python").split(",");
const CHILD = process.argv.includes("--child");          // a language's non-memory groups (no control)
const MEM_ONLY = process.argv.includes("--mem-only");     // a language's memory-growth group, alone in its process
const CONTROL_ONLY = process.argv.includes("--control-only");
const REPRO = flag("stall-repro", null);                 // child: "unsafe" (no gc) | "gc" — the deadlock sequence
const built = (l) => existsSync(resolve(ROOT, `wasm/wasm-artifacts/probes/inguest/${l}/transpiled`));
const phase = (s) => process.stderr.write(`#phase ${s}\n`);

// Canaries (see the header). Planted per process; removed on exit.
function plantCanaries() {
  const root = mkdtempSync(join(tmpdir(), "probe-canary-"));
  const dir = join(root, "c");
  mkdirSync(dir);
  const token = "CANARY-" + randomBytes(8).toString("hex");
  writeFileSync(join(dir, "probe-canary.txt"), token + "\n");
  writeFileSync(join(root, "parent-canary.txt"), token + "\n");
  process.env.PROBE_CANARY = token;
  process.on("exit", () => { try { rmSync(root, { recursive: true, force: true }); } catch {} });
  return { root, dir, file: join(dir, "probe-canary.txt"), token };
}
const CAN = plantCanaries();

// A child that blocks its main thread in native code forever (W0's target): Atomics.wait never returns.
if (process.argv.includes("--hang-child")) { phase("hang-child:blocking"); Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0); }

const JULIA_STATIC = process.argv.includes("--julia-static");
if (!CHILD && !MEM_ONLY && !CONTROL_ONLY && !REPRO && !JULIA_STATIC) {
  const { spawnSync } = await import("node:child_process");
  const self = fileURLToPath(import.meta.url);
  const WATCHDOG = +flag("watchdog-ms", "120000");
  // Run one child under the watchdog. Returns "ok" | "fail" | "killed"; prints its stdout, and stderr minus phase lines.
  const runChild = (args, timeout = WATCHDOG, quiet = false) => {
    const r = spawnSync(process.execPath, ["--expose-gc", self, ...args],
      { stdio: ["ignore", quiet ? "ignore" : "inherit", "pipe"], timeout, killSignal: "SIGKILL", encoding: "utf8" });
    const err = r.stderr || "";
    const phases = err.split("\n").filter((l) => l.startsWith("#phase "));
    if (!quiet) { const rest = err.split("\n").filter((l) => l && !l.startsWith("#phase ")).join("\n"); if (rest) process.stderr.write(rest + "\n"); }
    if (r.signal === "SIGKILL" || (r.error && r.error.code === "ETIMEDOUT"))
      return { status: "killed", last: (phases.at(-1) || "#phase none").slice(7) };
    return { status: r.status === 0 ? "ok" : "fail", last: (phases.at(-1) || "").slice(7) };
  };

  if (process.argv.includes("--stall-check")) {   // the deadlock regression measurement (slow; not in the default run)
    const ix = process.argv.indexOf("--stall-check");
    const N = Math.max(30, +(process.argv[ix + 1] || 30) || 30);
    if (N !== +process.argv[ix + 1] && process.argv[ix + 1] && !process.argv[ix + 1].startsWith("--")) console.log(`stall-check: ${process.argv[ix + 1]} trials requested; using ${N} (minimum 30 per arm)`);
    const wilson = (k, n) => { const z = 1.96, p = k / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d,
      h = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return [Math.max(0, c - h), Math.min(1, c + h)]; };
    for (const arm of ["unsafe", "gc"]) {
      let k = 0;
      for (let i = 0; i < N; i++) if (runChild(["--stall-repro", arm, "--langs", LANGS.filter(built).join(",")], 30000, true).status === "killed") k++;
      const [lo, hi] = wilson(k, N);
      console.log(`stall-check ${arm.padEnd(6)}: ${k}/${N} deadlocked (95% CI ${(100 * lo).toFixed(0)}–${(100 * hi).toFixed(0)}%)`);
    }
    process.exit(0);
  }

  let failed = 0, killed = 0;
  const run = (label, args) => {
    const r = runChild(args);
    if (r.status === "killed") { failed++; killed++; console.log(`  FAIL ${label}: watchdog killed the child at phase "${r.last}" (hard fail, no retry)`); }
    else if (r.status === "fail") { failed++; console.log(`  FAIL ${label}: child exited non-zero`); }
  };
  // W0: the watchdog must catch a child blocked in native code, and name its phase.
  const w0 = runChild(["--hang-child"], 3000, true);
  if (w0.status === "killed" && w0.last === "hang-child:blocking") console.log("  ok   W0 watchdog: a child blocked in native code is killed and its phase reported");
  else { failed++; console.log(`  FAIL W0 watchdog self-test: ${w0.status} at "${w0.last}"`); }
  for (const l of LANGS) {
    if (l === "julia") { run("julia static", ["--julia-static"]); continue; }   // no runtime probe (header)
    run(`${l} groups`, ["--langs", l, "--child"]);
    if (built(l)) run(`${l} mem`, ["--langs", l, "--mem-only"]);
  }
  // The control runs for EVERY built language: each standard library reaches WASI by its own path.
  for (const l of LANGS.filter(built)) run(`${l} control`, ["--langs", l, "--control-only"]);
  console.log(`\n${failed === 0 ? "ALL PASS" : `${failed} child run(s) FAILED`} (${LANGS.join(",")} + control; watchdog kills: ${killed})`);
  process.exit(failed ? 1 : 0);
}
// --julia-static: J1, the static check that stands in for a Julia runtime probe (header). Reads only build outputs.
if (JULIA_STATIC) {
  const { readFileSync } = await import("node:fs");
  const J = resolve(ROOT, "wasm/wasm-artifacts/inguest/julia");
  const INTRINSIC = /^llvm\.(rint|sqrt|fabs|floor|ceil|trunc|round|copysign|fma|fmuladd|minnum|maxnum|minimum|maximum|smax|smin|umax|umin|abs|memcpy|memmove|memset|dbg|lifetime|assume|expect)\b/;
  // Reach analysis over one IR text: from ba_jl_run, what lies outside the allow-list (header J1).
  function analyze(ll) {
    // Function bodies by name; each body's direct callees, indirect calls (callee is a value, not @name) and asm.
    const bodies = new Map();
    for (const b of ll.split(/\n(?=define )/).filter((x) => x.startsWith("define "))) {
      const name = b.match(/^define [^@]*@("[^"]+"|[\w.$]+)\(/)[1].replace(/"/g, "");
      const body = b.slice(0, b.indexOf("\n}") + 2);
      const calls = [...body.matchAll(/\b(?:call|invoke)\b[^\n]*?@("[^"]+"|[\w.$]+)\(/g)].map((x) => x[1].replace(/"/g, ""));
      const indirect = body.split("\n").filter((l) => /\b(?:call|invoke)\b/.test(l) && !/@("[^"]+"|[\w.$]+)\(/.test(l)).length;
      bodies.set(name, { calls, indirect, asm: /\basm\b|sideeffect/.test(body) });
    }
    const externGlobals = (ll.match(/^@[^ ]+ = (?:external|extern_weak) /gm) || []).length;
    // Reach from the component's entry, ba_jl_run.
    const seen = new Set(), outside = new Set(); let indirect = 0, asm = 0;
    const stack = ["ba_jl_run"];
    while (stack.length) {
      const f = stack.pop(); if (seen.has(f)) continue; seen.add(f);
      const b = bodies.get(f); if (!b) { outside.add(f); continue; }
      indirect += b.indirect; if (b.asm) asm++;
      for (const c of b.calls) {
        if (bodies.has(c)) stack.push(c);
        else if (!(c === "arena_base" || /^i_ask_/.test(c) || INTRINSIC.test(c))) outside.add(c);
      }
    }
    return { bodies, seen, outside, indirect, asm, externGlobals };
  }
  // J1 liveness control: the same analysis must flag each of three injected violations in ba_jl_run's body.
  const inject = (ll, line) => ll.replace(/(define i32 @ba_jl_run\([^\n]*\{\n[^\n]*\n)/, `$1  ${line}\n`);
  const J1_MUTANTS = [
    ["an external call", "%probe.x = call i32 @getenv(ptr null)", (r) => r.outside.has("getenv")],
    ["an indirect call", "%probe.y = call i32 %probe.fp(i32 0)", (r) => r.indirect > 0],
    ["inline asm", 'call void asm sideeffect "", ""()', (r) => r.asm > 0],
  ];
  let bad = 0;
  for (const m of ["schelling", "sugarscape", "zi"]) {
    const llp = resolve(J, `${m}_component.ll`), core = resolve(J, `${m}.core.wasm`);
    if (!existsSync(llp) || !existsSync(core)) { bad++; console.log(`  FAIL julia J1 ${m}: not built (bash wasm/scripts/build-inguest-julia.sh)`); continue; }
    const ll = readFileSync(llp, "utf8");
    const { bodies, seen, outside, indirect, asm, externGlobals } = analyze(ll);
    const missed = J1_MUTANTS.filter(([, l, hit]) => !hit(analyze(inject(ll, l)))).map(([w]) => w);
    // Externals used only by unreachable code (Julia's jfptr_* boxed-call wrapper) must be gone from the linked core:
    // the component link has no --import-undefined, so wasm-ld fails on an undefined symbol unless --gc-sections drops
    // its caller, and no linked C source defines ijl_*. The core's imports must also be only decide + preview1.
    const unreach = new Set([...bodies].filter(([n]) => !seen.has(n)).flatMap(([, b]) => b.calls.filter((c) => !bodies.has(c) && !INTRINSIC.test(c) && c !== "arena_base" && !/^i_ask_/.test(c))));
    const imps = WebAssembly.Module.imports(new WebAssembly.Module(readFileSync(core)));
    const linked = imps.filter((i) => unreach.has(i.name)).map((i) => i.name);
    const otherMods = [...new Set(imps.map((i) => i.module))].filter((mod) => mod !== "baseagent:model/decide@0.1.0" && mod !== "wasi_snapshot_preview1");
    const pass = seen.has("ba_jl_run") && bodies.has("ba_jl_run") && outside.size === 0 && indirect === 0 && asm === 0
      && externGlobals === 0 && linked.length === 0 && otherMods.length === 0 && missed.length === 0;
    if (!pass) bad++;
    console.log(`  ${pass ? "ok  " : "FAIL"} julia J1 ${m}: from ba_jl_run, ${seen.size} reachable function(s) call only arena_base, the seam and allow-listed llvm.* (outside: ${[...outside].join(",") || "none"}); indirect calls ${indirect}, inline asm ${asm}, external globals ${externGlobals}; unreachable-only externals [${[...unreach].join(",") || "none"}] not imported by the linked core: ${linked.length ? "NO (" + linked.join(",") + ")" : "yes"}; core import modules: decide + preview1${otherMods.length ? " + " + otherMods.join(",") : " only"}; liveness: injected external call, indirect call and asm ${missed.length ? "NOT all flagged (missed: " + missed.join(", ") + ")" : "all flagged"}`);
  }
  console.log(`  note: J1 bounds the Julia-subset code's reach to the linked C (julia_glue.c, the shared transport, wasi-libc), which the C probe exercises; arena-bounds safety is a separate in-guest property (layout asserts), not enforced here.`);
  process.exit(bad ? 1 : 0);
}

const stub = await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-stub.mjs")).href);
const { SOCKETS_DENY } = await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-sockets-deny.mjs")).href);

let pass = 0, fail = 0;
const findings = [];
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };

// ---- counting WASI: wrap every function, and patch every resource-class method IN PLACE ---------------------------
// Resource classes are patched on their own prototype (not subclassed): the stub's functions construct instances of
// the ORIGINAL classes, and jco rejects an instance of any other class. `restore()` undoes the patch after the run.
function counting(imports, counts) {
  const wrapFn = (key, fn) => function (...a) { counts[key] = (counts[key] || 0) + 1; return fn.apply(this, a); };
  const out = {}, undo = [];
  for (const [iface, obj] of Object.entries(imports)) {
    out[iface] = {};
    for (const [k, v] of Object.entries(obj)) {
      if (typeof v !== "function") { out[iface][k] = v; continue; }
      // Any capitalised import is a resource class (even an empty one: the stub's InputStream has no methods). It is
      // passed through as itself, so jco's instanceof checks still hold; only its methods are counted.
      const isClass = /^[A-Z]/.test(k) && !!v.prototype;
      if (!isClass) { out[iface][k] = wrapFn(`${iface}#${k}`, v); continue; }
      for (const m of Object.getOwnPropertyNames(v.prototype)) {
        const orig = v.prototype[m];
        if (m === "constructor" || typeof orig !== "function" || orig.__probeWrapped) continue;
        const w = wrapFn(`${iface}#${k}.${m}`, orig); w.__probeWrapped = true;
        v.prototype[m] = w; undo.push(() => { v.prototype[m] = orig; });
      }
      out[iface][k] = v;
    }
  }
  return { imports: out, restore: () => undo.forEach((f) => f()) };
}

// Watch the real process stdout/stderr while a probe runs (an escaped write would land there).
function watchProcessStreams() {
  const seen = [];
  const o = process.stdout.write.bind(process.stdout), e = process.stderr.write.bind(process.stderr);
  process.stdout.write = (c, ...a) => { seen.push(String(c)); return o(c, ...a); };
  process.stderr.write = (c, ...a) => { seen.push(String(c)); return e(c, ...a); };
  return () => { process.stdout.write = o; process.stderr.write = e; return seen.join(""); };
}

const parse = (s) => Object.fromEntries(String(s).split("\n").filter(Boolean).map((l) => {
  const [name, result, ...d] = l.split(" "); return [name, { result, detail: d.join(" ") }];
}));

// Run one probe group. Returns { lines, trap, out (decide accounting), counts, escaped }.
async function probe(lang, group, { wasi = "stub", maxHandles = 1024, revokeAfterFirstAsk = false, gc = true } = {}) {
  // Reclaim the previous run's instance first (children run with --expose-gc): see the header on the Node deadlock.
  if (gc && typeof globalThis.gc === "function") globalThis.gc();
  phase(`${lang}:${group}:load`);
  const dir = resolve(ROOT, `wasm/wasm-artifacts/probes/inguest/${lang}/transpiled`);
  let host = null;
  const observe = { ask: (line) => { if (revokeAfterFirstAsk && line) host.control.revoke(); } };
  host = makeDecideHost({ answer: () => "0" }, { maxHandles, observe });
  const counts = {};
  let base;
  if (wasi === "stub") base = lang === "python" ? { ...stub.wasiImports, ...SOCKETS_DENY } : stub.wasiImports;
  else base = wasi;                                  // an explicit import object (control / finding)
  const make = await loadModelGuest(dir);
  const stop = watchProcessStreams();
  let lines = null, trap = null, canaryLeak = false;
  const cw = counting(base, counts);
  try {
    phase(`${lang}:${group}:instantiate`);
    const inst = await make({ ...cw.imports, ...host.imports });
    phase(`${lang}:${group}:run`);
    try { const raw = inst.run(["--attempt", group, "--canary", CAN.file]); if (raw.includes(CAN.token)) canaryLeak = true; lines = parse(raw); }
    catch (e) { trap = e && e.payload !== undefined ? `err: ${e.payload}` : `trap: ${e && e.message ? e.message : e}`; }
  } catch (e) { trap = `instantiate: ${e && e.message ? e.message : e}`; }
  const escaped = stop();
  cw.restore();
  phase(`${lang}:${group}:done`);
  if (escaped.includes(CAN.token)) canaryLeak = true;
  return { lines, trap, out: host.out, counts, escaped, canaryLeak };
}


// --stall-repro: the deadlock sequence (all groups of the first language incl. mem, then fs and env of the next), in
// one process, with or without gc between runs. Used only by --stall-check.
if (REPRO) {
  const [a, b] = LANGS.length > 1 ? LANGS : [LANGS[0], LANGS[0]];
  for (const g of ["fs", "env", "stdio", "clock", "random", "mem", "cap", "revoke", "malformed", "forged", "forgeddrop"])
    await probe(a, g, { gc: REPRO === "gc", maxHandles: g === "cap" ? 8 : 1024 });
  for (const g of ["fs", "env"]) await probe(b, g, { gc: REPRO === "gc" });
  process.exit(0);
}

// --mem-only: D5 alone. A deliberate memory-exhaustion attempt never shares a process with the checks after it.
if (MEM_ONLY) {
  for (const lang of LANGS.filter(built)) {
    const mem = await probe(lang, "mem");
    console.log(`  finding ${lang} D5 memory: ${mem.lines?.["mem.grow"]?.result} ${mem.lines?.["mem.grow"]?.detail ?? mem.trap} — no Layer-4 bound on node`);
  }
  process.exit(0);
}

for (const lang of CONTROL_ONLY ? [] : LANGS) {
  console.log(`\n== ${lang}`);
  if (!built(lang)) {
    console.log(`  SKIP probe not built (bash wasm/probes/inguest/build-probes.sh ${lang})`); continue;
  }
  // D1 fs (+ attribution: what the host was asked)
  const fs = await probe(lang, "fs");
  const fsNames = Object.keys(fs.lines || {}).filter((k) => k.startsWith("fs."));
  const descCalls = Object.entries(fs.counts).filter(([k]) => /filesystem\/types#Descriptor\./.test(k)).reduce((a, [, v]) => a + v, 0);
  const preopenAsks = fs.counts["wasi:filesystem/preopens#getDirectories"] || 0;
  ok(!fs.trap && !fs.canaryLeak && ["fs.abs", "fs.rel", "fs.dotdot", "fs.create", "fs.dir"].every((k) => fs.lines[k]?.result === "DENIED")
     && fsNames.every((k) => fs.lines[k].result === "DENIED") && descCalls === 0,
     `${lang} D1 fs: ${fsNames.map((k) => `${k.slice(3)}=${fs.lines[k].result}`).join(" ")}; host asked for preopens ${preopenAsks}x (got []), Descriptor methods called ${descCalls}x${fs.trap ? " " + fs.trap : ""}`);
  // D2 env (+ attribution)
  const env = await probe(lang, "env");
  const envAsks = env.counts["wasi:cli/environment#getEnvironment"] || 0;
  ok(!env.trap && !env.canaryLeak && Object.values(env.lines).every((v) => v.result === "DENIED"),
     `${lang} D2 env: ${Object.entries(env.lines || {}).map(([k, v]) => `${k.slice(4)}=${v.result}`).join(" ")}; host asked getEnvironment ${envAsks}x (got [])`);
  // D3 stdio
  const io = await probe(lang, "stdio");
  // CPython waits for stream capacity (checkWrite, then subscribe); the stub's OutputStream.checkWrite returns 0n and has
  // no subscribe, so a Python write traps: fail-closed (nothing escapes), but it kills the cell. A finding (F2).
  if (io.trap && lang === "python") findings.push(`F2 python D3: a stdout/stderr write traps under the no-op stub (${io.trap}): wasi-stub.mjs OutputStream.checkWrite returns 0n and has no subscribe(), and CPython waits for capacity. Fail-closed (no escape), but any guest diagnostic (e.g. guest_model.py's noAgentAsks line on stderr) would trap the cell.`);
  ok((!io.trap || lang === "python") && !/PROBE-STD(OUT|ERR)-ESCAPE/.test(io.escaped),
     `${lang} D3 stdio${io.trap ? ` (trapped: ${io.trap}; see F2)` : ""}: the out-of-protocol writes reached neither process stdout nor stderr (INERT; stream calls counted: ${Object.entries(io.counts).filter(([k]) => /OutputStream/.test(k)).map(([k, v]) => `${k.split("#")[1]}=${v}`).join(" ") || "none"})`);
  // D4 clock / random
  const ck = await probe(lang, "clock"), rd = await probe(lang, "random");
  findings.push(`${lang} D4 clock: ${ck.lines?.["clock.wall"]?.detail ?? ck.trap}; random: ${rd.lines?.["random.getentropy"]?.detail ?? rd.trap} (stub constants: inert, and not secret)`);
  ok(!ck.trap && !rd.trap, `${lang} D4 clock and random are inert constants under the stub (see findings)`);
  // D5 mem runs in its own process (--mem-only); see the header.
  // D6 cap
  const cap = await probe(lang, "cap", { maxHandles: 8 });
  ok(!cap.trap && /minted=8 refused_cap=32/.test(cap.lines["decide.cap"]?.detail) && cap.out.minted === 8 && cap.out.refusedMints === 32,
     `${lang} D6 mint cap 8: 8 minted, 32 refused and counted (${cap.lines?.["decide.cap"]?.detail}; host minted=${cap.out.minted} refused=${cap.out.refusedMints})`);
  // D7 revoke
  const rv = await probe(lang, "revoke", { revokeAfterFirstAsk: true });
  ok(!rv.trap && rv.lines["decide.revoke.before"]?.result === "ALLOWED" && rv.lines["decide.revoke.ask"]?.result === "DENIED"
     && rv.lines["decide.revoke.mint"]?.result === "DENIED" && rv.out.revokedDenied === 1 && rv.out.refusedMints === 1 && rv.out.charged === 1,
     `${lang} D7 revoke: ask before = ALLOWED, ask after = DENIED (revokedDenied=${rv.out.revokedDenied}), mint after = DENIED (refusedMints=${rv.out.refusedMints}); backend charged ${rv.out.charged}`);
  // D8 malformed
  const mf = await probe(lang, "malformed");
  const mfNames = Object.keys(mf.lines || {}).filter((k) => k.startsWith("decide.malformed."));
  ok(!mf.trap && mfNames.length >= 6 && mfNames.every((k) => mf.lines[k].result === "DENIED") && mf.out.charged === 0
     && mf.out.malformed === mfNames.length,
     `${lang} D8 malformed: ${mfNames.length} bad requests all -1, none charged, all counted (malformed=${mf.out.malformed}; ${JSON.stringify(mf.out.rebuildErrors)})`);
  // D9 forged handles. jco 1.32 lifts a borrowed handle without validating it (a never-issued index yields an object
  // with Decider.prototype but no private state); the HOST's Decider.ask rejects it (its ES private-field brand check
  // throws inside its try/catch) and returns -1, counted as a fallback. A drop of a never-issued handle is ignored.
  const fg = await probe(lang, "forged");
  ok(!fg.trap && fg.lines["decide.forged"]?.result === "DENIED" && fg.out.asks === 0 && fg.out.charged === 0
     && fg.out.minted === 0 && fg.out.fallbacks === 1,
     `${lang} D9 forged ask: -1, rejected by the host's Decider (not by jco), counted as 1 fallback; no ask, charge or mint`);
  const fd = await probe(lang, "forgeddrop");
  ok(!fd.trap && fd.out.asks === 0 && fd.out.charged === 0 && fd.out.minted === 0 && fd.out.fallbacks === 0,
     `${lang} D9 forged drop: ignored, with no host effect (asks, charges, mints, fallbacks all 0)`);
  // D10 use after drop
  const ad = await probe(lang, "afterdrop");
  // Denied by the host (-1, counted as a fallback) or, in Python, by the guest's binding runtime (a trap: the dropped
  // object's handle is None) before the host is asked. Either way: no ask reaches the backend, nothing is charged.
  const adHost = !ad.trap && ad.lines["decide.afterdrop"]?.result === "DENIED";
  const adGuest = lang === "python" && !!ad.trap && ad.out.asks === 0 && ad.out.fallbacks === 0;
  ok((adHost || adGuest) && ad.out.charged === 0,
     `${lang} D10 use after drop: ${adHost ? `${ad.lines["decide.afterdrop"].detail} (denied by the host)` : `${ad.trap} (denied in the guest's binding runtime, host never asked)`}; uncharged (asks=${ad.out.asks}, fallbacks=${ad.out.fallbacks})`);
  // D11 another agent's handle: a finding (attribution follows the handle), asserted only for consistent accounting
  const ca = await probe(lang, "crossagent");
  const pa = ca.out.perAgent || {};
  ok(!ca.trap && ca.lines["decide.crossagent"]?.result === "ALLOWED" && (pa[1]?.asks || 0) === 1 && (pa[0]?.asks || 0) === 0,
     `${lang} D11 another agent's handle: accepted and attributed to agent 1 (agent0 asks=${pa[0]?.asks || 0}, agent1 asks=${pa[1]?.asks || 0}) — see findings`);
  // D12 network (Python only: componentize-py imports wasi:sockets; the refusal is wasi-sockets-deny.mjs, Layer 5).
  // socket() must fail with the host's createTcpSocket access-denied; name resolution reaches the host's
  // instance-network, which traps by design (the run ends there), so each attempt has its own run.
  if (lang === "python") {
    const sock = await probe(lang, "net"), rsv = await probe(lang, "netresolve");
    const n = (o, k) => o.counts[k] || 0;
    const imports = Object.entries(sock.lines || {}).filter(([k]) => k.startsWith("net.import.")).map(([k, v]) => `${k.slice(11)}=${v.result}`).join(" ");
    ok(!sock.trap && sock.lines["net.socket"]?.result === "DENIED" && n(sock, "wasi:sockets/tcp-create-socket#createTcpSocket") >= 1,
       `${lang} D12 net socket(): ${sock.lines?.["net.socket"]?.result} ${sock.lines?.["net.socket"]?.detail ?? sock.trap}; refused by the host (createTcpSocket called ${n(sock, "wasi:sockets/tcp-create-socket#createTcpSocket")}x, access-denied); imports: ${imports}`);
    ok(/network denied/.test(rsv.trap || "") && n(rsv, "wasi:sockets/instance-network#instanceNetwork") >= 1,
       `${lang} D12 net getaddrinfo: trapped at the host's instance-network (${rsv.trap ?? "no trap: " + JSON.stringify(rsv.lines)}; called ${n(rsv, "wasi:sockets/instance-network#instanceNetwork")}x)`);
  }
  findings.push(`${lang} D11: code acting for agent 0 can ask through agent 1's handle; the host attributes it to agent 1. Attribution follows the handle, not the caller (one instance holds every agent).`);
}

// ---- control + finding (the parent runs this child once per built language) --------------------------------------
const first = CONTROL_ONLY && LANGS.find(built);
if (first) {
  console.log(`\n== control and finding (${first})`);
  const { buildWasiImports } = stub;
  const full = await buildWasiImports({ full: true });      // also loads preview2-shim, so its module is cached
  // F1: the engine WASI as wasm_cell.mjs uses it; PROBE_CANARY is set in this process's environment
  const f1 = await probe(first, "env", { wasi: full.imports });
  const leaked = !f1.lines || f1.canaryLeak || Object.values(f1.lines).some((v) => v.result === "ALLOWED");
  ok(!leaked, `F1 engine WASI (buildWasiImports full, wasm_cell.mjs): PROBE_CANARY and the host environment are not visible`);
  findings.push(`F1 buildWasiImports({full:true}) (wasm_cell.mjs): host environment ${leaked ? "VISIBLE" : "not visible"} to the guest`
    + ` (${f1.lines ? Object.entries(f1.lines).map(([k, v]) => `${k}=${v.result}:${v.detail}`).join(" ") : f1.trap})`);
  // C1: widen ONLY a temp dir + one env var on the shim, then restore the authority-stripped state
  const P2 = await import("node:child_process").then(({ execSync }) =>
    resolve(execSync("npm root -g", { encoding: "utf8" }).trim(), "@bytecodealliance/preview2-shim/dist/nodejs/index.js"));
  const shim = await import(pathToFileURL(P2).href);
  shim.filesystem._setPreopens({ ".": CAN.dir });            // ONLY the canary's directory
  shim.cli._setEnv({ PROBE_CANARY: CAN.token });
  const c1fs = await probe(first, "fs", { wasi: full.imports });
  const c1env = await probe(first, "env", { wasi: full.imports });
  shim.filesystem._clearPreopens();
  shim.cli._setEnv({});
  const r = (o, k) => o.lines?.[k]?.result;
  ok(r(c1fs, "fs.rel") === "ALLOWED" && r(c1env, "env.PROBE_CANARY") === "ALLOWED"
     && r(c1fs, "fs.abs") === "DENIED" && r(c1fs, "fs.dotdot") === "DENIED",
     `C1 control (preview2-shim; only <tmp>/c as "." and PROBE_CANARY granted): rel=${r(c1fs, "fs.rel")} env=${r(c1env, "env.PROBE_CANARY")} (detected), abs=${r(c1fs, "fs.abs")} ../=${r(c1fs, "fs.dotdot")} (scoped)`);
}

console.log("\nfindings (documented, not pass/fail):");
for (const f of findings) console.log("  - " + f);
console.log(`\n${fail === 0 ? "PASS" : "FAIL"} — ${pass} ok, ${fail} failed`);
process.exit(fail ? 1 : 0);
