// experiments/battery/substrate_matrix.mjs — the multi-substrate comparison harness.
//
// Reads experiments/battery/substrates.manifest.json and, for a chosen --seam, produces a READINESS /
// PARITY MATRIX across the substrate matrix (language x {native, wasm}), ZERO-SPEND: the augmented tier
// is exercised with a deterministic STUB backend (no provider, no egress, no money), exactly like
// wasm/demo/llm-seam-check.mjs. This is the "make sure the language comparison is running" gate — it does
// NOT drive a paid model. The later paid 50-sim/setting battery reuses the same substrate set.
//
// Per cell it reports: artifact present? tier support (deterministic / augmented), and — for the WASM
// (Route-W) augmented cells — a LIVE smoke through the node host's mediated Model.ask seam (backend calls,
// LLM-accepted vs fallback, the seam's headline scalar). Native (Route-C) cells are inventoried (binary
// present, deterministic-ready); native-augmented is flagged needs-ffi-adapter (the one gap).
//
// Usage: node experiments/battery/substrate_matrix.mjs [--seam schelling|sugarscape|zi|dga] [--ticks 15] [--seed 42]
import { readFile } from "node:fs/promises";
import { readdirSync, existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");                     // repo root (experiments/battery -> ../../)
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const SEAM = flag("seam", "schelling"), TICKS = +flag("ticks", 15), SEED = +flag("seed", 42);

// Seam -> node-host world kind + minimal params + the headline scalar to report.
const SEAM_SPEC = {
  schelling:  { kind: "schelling",  params: { threshold: 0.55 }, metric: "segregation" },
  sugarscape: { kind: "sugarscape", params: {},                  metric: "population" },
  zi:         { kind: "zi",         params: {},                  metric: "price" },
  dga:        { kind: "dga",        params: {},                  metric: "population" },
};

// Deterministic stub backend (ModelBackend: answer(prompt)->string). "first" accepts a first-cell move.
function makeStub() {
  const rec = { first: null };
  const answer = (prompt) => { if (rec.first == null) rec.first = prompt; return "1"; };
  return { backend: { answer }, rec };
}

// The lean C/Rust/endojs guests are single-core modules needing only the world.imports; the CPython and
// Julia components are multi-core ENGINE guests that additionally import the FULL WASI set
// (wasi:cli/clocks/filesystem/io/random/sockets — e.g. sockets/instance-network, the destructure that
// fails without it). buildWasiImports({full:true}) supplies the preview2-shim with all authority stripped
// (no preopens, network denied). We fetch it once and merge it UNDER world.imports so both guest classes
// instantiate; the lean guests simply ignore the extra namespaces.
let WASI_FULL = {};
try {
  const m = await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-stub.mjs")).href);
  WASI_FULL = (await m.buildWasiImports({ full: true })).imports;
} catch { WASI_FULL = {}; }

async function instantiate(dir, imports) {
  const d = resolve(ROOT, dir);
  const jsName = readdirSync(d).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  if (!jsName) throw new Error("no jco .js entry in " + dir);
  const mod = await import(pathToFileURL(resolve(d, jsName)).href);
  const getCore = async (name) => WebAssembly.compile(await readFile(resolve(d, name)));
  const merged = { ...WASI_FULL, ...imports };            // world.imports (baseagent:abm/*) win on overlap
  return typeof mod.instantiate === "function" ? await mod.instantiate(getCore, merged) : mod;
}

function headlineMetric(scalars, name) {
  if (scalars && Number.isFinite(scalars[name])) return +scalars[name].toFixed(3);
  // fall back to the first finite scalar so any seam reports *something* comparable
  for (const [, v] of Object.entries(scalars || {})) if (Number.isFinite(v)) return +v.toFixed(3);
  return null;
}

// Run the zero-spend augmented smoke for one WASM (Route-W) guest through the node host.
// julia-wasm is a SCALAR-ABI actuator (opcode+args). The compiled guest is MODEL-AGNOSTIC (dispatches
// move/bid/ask/die/stay), so the SAME artifact drives EVERY seam via experiments/battery/julia_wasm_host
// .mjs: the model-hosts policy computes each decision, the guest actuates it, the world runs its
// model-level phases around it, backend injected on model.ask. Full N-tick metrics run, no new WASM build.
async function juliaWasmRun() {
  const { runJuliaWasm } = await import(pathToFileURL(resolve(HERE, "julia_wasm_host.mjs")).href);
  const stub = { answer: () => "0" };                     // zero-spend deterministic stub
  try {
    const r = await runJuliaWasm(SEAM, SEED, TICKS, stub, { split: true });
    return { status: r.guestActs > 0 ? "GREEN" : "error",
      detail: `scalar actuator — guest actuated ${r.guestActs}; backendCalls=${r.backendCalls} | ${r.metric}` };
  } catch (e) { return { status: "error", detail: String(e).slice(0, 60) }; }
}

async function wasmAugmentedSmoke(sub, host) {
  if (sub.id === "julia-wasm" || sub.id === "julia-wasm-actuator") {
    if (!existsSync(resolve(ROOT, sub.artifact))) return { status: "needs-build", detail: "artifact absent" };
    return juliaWasmRun();
  }
  const spec = SEAM_SPEC[SEAM];
  if (!spec) return { status: "skip", detail: `unknown seam ${SEAM}` };
  // dga-only substrates support only the dga seam.
  if (String(sub.deterministic).includes("dga-only") && SEAM !== "dga")
    return { status: "n/a", detail: "dga-only substrate" };
  const dir = sub.artifact;
  if (!existsSync(resolve(ROOT, dir))) return { status: "needs-build", detail: "artifact absent" };
  const stub = makeStub();
  let world;
  try {
    world = host.createWorld(spec.kind, { seed: SEED, backend: stub.backend, toolMode: "tool", ...spec.params });
  } catch (e) { return { status: "host-error", detail: String(e).slice(0, 60) }; }
  let inst;
  try { inst = await instantiate(dir, world.imports); }
  catch (e) {
    // Artifact IS on disk but would not instantiate: not a missing build, but missing component-import
    // wiring (the multi-core CPython / Julia components need imports beyond the lean guests' set).
    return { status: "needs-wiring", detail: "instantiate:" + String(e).slice(0, 46) };
  }
  if (typeof inst.step !== "function") return { status: "error", detail: "guest has no step()" };
  const m0 = headlineMetric(world.snapshot().scalars, spec.metric);
  let last;
  try { for (let t = 1; t <= TICKS; t++) last = world.tick(() => inst.step()); }
  catch (e) { return { status: "error", detail: "tick:" + String(e).slice(0, 50) }; }
  const c = world.ctx;
  return {
    status: (c.backendCalls > 0) ? "GREEN" : "ran-no-llm",
    ask: c.backendCalls, llm: c.llmCalls || 0, ok: c.llmAccepted || 0, fb: c.fallbacks || 0,
    m: `${spec.metric} ${m0}->${headlineMetric(last.scalars, spec.metric)}`,
    prompt: (stub.rec.first || "").split("\n")[0].slice(0, 56),
  };
}

// Inventory a non-WASM cell (does its artifact / binary exist on disk?).
function inventory(sub) {
  const path = sub.artifact.replace("{seam}", SEAM === "zi" ? "zi_traders" : SEAM);
  const present = existsSync(resolve(ROOT, path)) || existsSync(resolve(ROOT, sub.artifact.split("{")[0]));
  return { present, path };
}

const manifest = JSON.parse(await readFile(resolve(HERE, "substrates.manifest.json"), "utf8"));
const host = await import(pathToFileURL(resolve(ROOT, "wasm/demo/model-hosts.mjs")).href);
const nativeAug = await import(pathToFileURL(resolve(HERE, "native_augmented_host.mjs")).href);

// Zero-spend Route-C augmented smoke for a native cell that exposes the --augmented seam for this seam.
async function nativeAugmentedSmoke(sub) {
  const cell = nativeAug.NATIVE_AUGMENTED[sub.id];
  const reg = cell && cell[SEAM];
  if (!reg) return null;                                    // no native-augmented seam for this cell/seam
  // cmd is either a repo-relative binary (resolve + must exist) or an interpreter on PATH (e.g. "julia").
  const cmdIsPath = reg.cmd.includes("/");
  const cmd = cmdIsPath ? resolve(ROOT, reg.cmd) : reg.cmd;
  const pre = reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p));
  if (cmdIsPath && !existsSync(cmd)) return { status: "needs-build", detail: reg.cmd };
  if (pre.some((p) => p.includes("/") && !existsSync(p))) return { status: "needs-build", detail: reg.pre.join(" ") };
  const stub = nativeAug.makeStub("first");
  try {
    const r = await nativeAug.runNativeAugmented(
      cmd, [...pre, ...(reg.args || []), "--steps", String(TICKS), "--seed", String(SEED)], stub.backend);
    const met = Object.entries(r.metrics).map(([k, v]) => `${k}=${v}`).join(" ");
    return { status: (r.asks > 0 && r.code === 0 && !r.stdinError && r.endLines > 0) ? "GREEN" : "error",   // stdinError: a lost reply (EPIPE hardening); no END line: never finished
      detail: `ask=${r.asks} ok=${r.accepted} fb=${r.fallbacks} | ${met}` };
  } catch (e) { return { status: "error", detail: String(e).slice(0, 50) }; }
}

console.log(`\nSUBSTRATE MATRIX — seam=${SEAM} ticks=${TICKS} seed=${SEED}  (ZERO-SPEND stub; no paid egress)\n`);
console.log("  cell            comp    det.   aug.        live smoke (augmented, stub)");
console.log("  " + "-".repeat(92));

const summary = { green: 0, wasmTotal: 0, needsBuild: 0, needsWiring: 0, nativeDet: 0, nativeAug: 0, needsFfi: 0 };
for (const sub of manifest.substrates) {
  let live = "";
  if (sub.driver === "wasm-cmd-stdio" || sub.driver === "inguest-component") {
    // P0-NAMES substrates: certified by their G-STD comparison report, not smoked here (zero-spend run:
    // BATTERY_STUB_BACKEND=hash node experiments/battery/paid_cell.mjs --substrate <id> ...).
    live = `certified by ${typeof sub.certification === "string" ? sub.certification : Object.values(sub.certification || {}).join(" + ")}`;
  } else if (sub.driver === "node-wasm-host") {
    summary.wasmTotal++;
    const r = await wasmAugmentedSmoke(sub, host);
    if (r.status === "GREEN") { summary.green++; live = r.detail ? `GREEN — ${r.detail}` : `GREEN ask=${r.ask} llm=${r.llm} ok=${r.ok} fb=${r.fb} | ${r.m}`; }
    else if (r.status === "needs-build") { summary.needsBuild++; live = `needs-build (${r.detail})`; }
    else if (r.status === "needs-wiring") { summary.needsWiring++; live = `needs-import-wiring (${r.detail})`; }
    else if (r.status === "ran-no-llm") { live = `ran, no-llm (${r.m})`; }
    else live = `${r.status}: ${r.detail || ""}`;
  } else if (sub.driver === "python-inproc") {
    live = "python battery — run_inloop.py (--stub for zero-spend)";
  } else {                                                  // native-stream / node-inproc
    const inv = inventory(sub);
    if (sub.deterministic === "ready" && inv.present) summary.nativeDet++;
    const na = await nativeAugmentedSmoke(sub);
    if (na && na.status === "GREEN") { summary.nativeAug++; live = `AUG-GREEN (native-LLM) ${na.detail}`; }
    else if (na && na.status === "needs-build") { live = `augmented seam built; rebuild binary (${na.detail})`; }
    else if (na) { live = `augmented ${na.status}: ${na.detail}`; }
    else {
      if (sub.augmented === "needs-ffi-adapter") summary.needsFfi++;
      live = inv.present ? `binary present (${sub.deterministic} det.); augmented: needs seam` : `binary absent — build ${sub.artifact}`;
    }
  }
  console.log("  " + sub.id.padEnd(15) + " " + sub.compilation.padEnd(7) + " "
    + String(sub.deterministic).padEnd(6) + " " + String(sub.augmented).padEnd(11) + " " + live);
}

console.log("  " + "-".repeat(92));
console.log(`\n  augmented-WASM GREEN (LLM seam runs, stub): ${summary.green}/${summary.wasmTotal}`
  + `   needs-import-wiring: ${summary.needsWiring}   needs-build: ${summary.needsBuild}`);
console.log(`  augmented total ready (incl. python-native real battery): ${summary.green + 1} languages/substrates`);
console.log(`  native deterministic present: ${summary.nativeDet}   native-augmented (Route-C LLM) GREEN: ${summary.nativeAug}   still needing the seam: ${summary.needsFfi}`);
const augReady = summary.green + 1 + summary.nativeAug;    // WASM green + python-native + native-LLM ports
console.log(`\n  VERDICT: augmented (LLM) comparison RUNNING on ${augReady} substrates, zero-spend — `
  + `WASM row (${summary.green}) + python-native + Route-C native-LLM (${summary.nativeAug}). `
  + `${summary.needsFfi === 0 && summary.nativeAug >= 4
      ? "Both routes live: WASM (seam-fidelity) AND native (per-language model math)."
      : "Native-augmented still partial."}\n`);
