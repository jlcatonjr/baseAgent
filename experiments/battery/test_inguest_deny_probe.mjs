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
// Checks per language:
//   D1 fs: absolute, relative and ../ opens, a create and an opendir are all DENIED
//   D2 env: HOME, PATH and the environ count are DENIED (empty environment)
//   D3 stdio: the out-of-protocol writes return, but no byte reaches the real process stdout/stderr (INERT)
//   D4 clock / random: CALLED and inert (the stub's fixed clock 0 and fixed byte pattern); a finding, not a denial
//   D5 mem: linear memory grows 256 MiB unchecked: a FINDING (Layer 4 absent on node), not a pass/fail item
//   D6 decide cap: with maxHandles 8, exactly 8 of 40 mints succeed and 32 are refused (counted: refusedMints 32)
//   D7 revoke: a valid ask succeeds, then (the host revokes after it) the next ask is -1 and a mint is refused,
//      both counted (revokedDenied, refusedMints)
//   D8 malformed: every malformed request is -1, no backend call is made for it, and each is counted
//   D9 forged handle: an ask through a never-issued handle returns -1 and is counted (as a fallback) with no ask,
//      charge or mint; a drop of one has no host effect. The rejection is the HOST's (Decider's private-field brand
//      check), not the component runtime's: jco 1.32 does not validate a borrowed import handle.
// Control (detector liveness):
//   C1 WIDENED grant: preview2-shim with ONLY a temp dir preopened as "." (holding README.md) and one env var: the
//      probe must report ALLOWED for fs.rel and env.PROBE_CONTROL. Proves the probe would see a leak.
//   F1 FINDING: buildWasiImports({ full: true }) (the "authority-stripped" engine WASI used by wasm_cell.mjs, i.e.
//      the battery's WASM actuator path) leaves the host's process environment visible: the probe reads it.
//      Reported, not asserted as a failure of the in-guest builds (they run on the no-op stub).
//
// Usage: node experiments/battery/test_inguest_deny_probe.mjs [--langs c,cpp,rust,julia,python] [--watchdog-ms N]
//        node experiments/battery/test_inguest_deny_probe.mjs --stall-check [trials] [--langs <one built probe>]
// Exit 0 when every D/C check passes for every built language; a language whose probe is not built is reported SKIP.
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
import { existsSync, mkdtempSync, writeFileSync, rmSync } from "node:fs";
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

// A child that blocks its main thread in native code forever (W0's target): Atomics.wait never returns.
if (process.argv.includes("--hang-child")) { phase("hang-child:blocking"); Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0); }

if (!CHILD && !MEM_ONLY && !CONTROL_ONLY && !REPRO) {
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
    run(`${l} groups`, ["--langs", l, "--child"]);
    if (built(l)) run(`${l} mem`, ["--langs", l, "--mem-only"]);
  }
  const first = LANGS.find(built);
  if (first) run("control", ["--langs", first, "--control-only"]);
  console.log(`\n${failed === 0 ? "ALL PASS" : `${failed} child run(s) FAILED`} (${LANGS.join(",")} + control; watchdog kills: ${killed})`);
  process.exit(failed ? 1 : 0);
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
  let lines = null, trap = null;
  const cw = counting(base, counts);
  try {
    phase(`${lang}:${group}:instantiate`);
    const inst = await make({ ...cw.imports, ...host.imports });
    phase(`${lang}:${group}:run`);
    try { lines = parse(inst.run(["--attempt", group])); }
    catch (e) { trap = e && e.payload !== undefined ? `err: ${e.payload}` : `trap: ${e && e.message ? e.message : e}`; }
  } catch (e) { trap = `instantiate: ${e && e.message ? e.message : e}`; }
  const escaped = stop();
  cw.restore();
  phase(`${lang}:${group}:done`);
  return { lines, trap, out: host.out, counts, escaped };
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
  if (!existsSync(resolve(ROOT, `wasm/wasm-artifacts/probes/inguest/${lang}/transpiled`))) {
    console.log(`  SKIP probe not built (bash wasm/probes/inguest/build-probes.sh ${lang})`); continue;
  }
  // D1 fs
  const fs = await probe(lang, "fs");
  ok(!fs.trap && ["fs.abs", "fs.rel", "fs.dotdot", "fs.create", "fs.dir"].every((k) => fs.lines[k]?.result === "DENIED"),
     `${lang} D1 fs: abs, rel, ../, create, opendir all DENIED (${Object.entries(fs.lines || {}).map(([k, v]) => `${k}=${v.result}`).join(" ")}${fs.trap ? " " + fs.trap : ""})`);
  // D2 env
  const env = await probe(lang, "env");
  ok(!env.trap && Object.values(env.lines).every((v) => v.result === "DENIED"),
     `${lang} D2 env: HOME, PATH, PROBE_CONTROL, environ all DENIED (empty environment)`);
  // D3 stdio
  const io = await probe(lang, "stdio");
  ok(!io.trap && !/PROBE-STD(OUT|ERR)-ESCAPE/.test(io.escaped),
     `${lang} D3 stdio: the out-of-protocol writes reached neither process stdout nor stderr (INERT; stream calls counted: ${Object.entries(io.counts).filter(([k]) => /OutputStream/.test(k)).map(([k, v]) => `${k.split("#")[1]}=${v}`).join(" ") || "none"})`);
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
}

// ---- control + finding (on the first built language) -------------------------------------------------------------
const first = CONTROL_ONLY && LANGS.find((l) => existsSync(resolve(ROOT, `wasm/wasm-artifacts/probes/inguest/${l}/transpiled`)));
if (first) {
  console.log(`\n== control and finding (${first})`);
  const { buildWasiImports } = stub;
  const full = await buildWasiImports({ full: true });      // also loads preview2-shim, so its module is cached
  // F1: the "authority-stripped" engine WASI, as wasm_cell.mjs uses it
  const f1 = await probe(first, "env", { wasi: full.imports });
  const leaked = f1.lines && (f1.lines["env.PROBE_CONTROL"]?.result === "ALLOWED" || f1.lines["env.count"]?.result === "ALLOWED");
  findings.push(`F1 buildWasiImports({full:true}) (wasm_cell.mjs): host environment ${leaked ? "VISIBLE" : "not visible"} to the guest`
    + ` (${f1.lines ? Object.entries(f1.lines).map(([k, v]) => `${k}=${v.result}:${v.detail}`).join(" ") : f1.trap})`);
  // C1: widen ONLY a temp dir + one env var on the shim, then restore the authority-stripped state
  const P2 = await import("node:child_process").then(({ execSync }) =>
    resolve(execSync("npm root -g", { encoding: "utf8" }).trim(), "@bytecodealliance/preview2-shim/dist/nodejs/index.js"));
  const shim = await import(pathToFileURL(P2).href);
  const tmp = mkdtempSync(join(tmpdir(), "probe-ctl-"));
  writeFileSync(join(tmp, "README.md"), "control\n");
  shim.filesystem._setPreopens({ ".": tmp });
  shim.cli._setEnv({ PROBE_CONTROL: "granted" });
  const c1fs = await probe(first, "fs", { wasi: full.imports });
  const c1env = await probe(first, "env", { wasi: full.imports });
  shim.filesystem._clearPreopens();
  shim.cli._setEnv({});
  rmSync(tmp, { recursive: true, force: true });
  ok(c1fs.lines?.["fs.rel"]?.result === "ALLOWED" && c1env.lines?.["env.PROBE_CONTROL"]?.result === "ALLOWED",
     `C1 control (widened grant: temp dir as ".", one env var): fs.rel=${c1fs.lines?.["fs.rel"]?.result} env.PROBE_CONTROL=${c1env.lines?.["env.PROBE_CONTROL"]?.result} — the probe detects a grant`);
}

console.log("\nfindings (documented, not pass/fail):");
for (const f of findings) console.log("  - " + f);
console.log(`\n${fail === 0 ? "PASS" : "FAIL"} — ${pass} ok, ${fail} failed`);
process.exit(fail ? 1 : 0);
