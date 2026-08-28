// wasm/bench/bench.mjs — speed battery #1: ACTUATOR THROUGHPUT.
//
// Times four engines on the SAME Schelling run (grid, seed, ticks): the pure-JS Endo.js framework
// (no wasm boundary) and the C / Rust / Endo.js-SES augmented-agent WASM COMPONENTS (each agent step
// crosses the Canonical ABI, mediated by the shared JS host). Warmup + repetitions + median; each row
// prints as it finishes. ns/agent-step normalizes for the per-engine tick counts (the SES engine runs
// fewer ticks because it is ~10x slower — see the caveat).
//
// HONEST CAVEAT (why C and Rust look identical): in the generic-actuator design the MODEL WORK runs in
// the JS host, identical for all three components, so the only per-language difference here is the
// boundary-crossing + guest-engine cost. Two LLVM->wasm system languages therefore land on top of each
// other; the JS-in-wasm engine (SES) does not. `bench-compute.mjs` moves real work INTO the guest,
// where the languages diverge on their own terms.  Run:  node wasm/bench/bench.mjs
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { readFile } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { createWorld } from "../demo/model-hosts.mjs";
import { SchellingModel } from "../../ports/endojs/models/schelling.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../..");
const GRID = 30, THRESHOLD = 0.7, SEED = 42;                 // threshold 0.7 keeps agents churning (sustained work)
const newWorld = () => createWorld("schelling", { seed: SEED, threshold: THRESHOLD, width: GRID, height: GRID });

async function componentFactory(lang) {
  const dir = resolve(REPO, `wasm/wasm-artifacts/${lang}-augmented-transpiled`);
  const js = readdirSync(dir).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  const mod = await import(pathToFileURL(resolve(dir, js)).href);
  const getCore = async (name) => WebAssembly.compile(await readFile(resolve(dir, name)));
  return (imports) => mod.instantiate(getCore, imports);
}
const median = (a) => { const s = [...a].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };

async function benchWasm(lang, { ticks, warmup, reps }) {
  const factory = await componentFactory(lang);
  const times = []; let agents = 0;
  for (let r = 0; r < reps; r++) {
    const w = newWorld(); agents = w.agents.length;
    const inst = await factory(w.imports);
    for (let t = 0; t < warmup; t++) w.tick(() => inst.step());
    const t0 = performance.now();
    for (let t = 0; t < ticks; t++) w.tick(() => inst.step());
    times.push(performance.now() - t0);
  }
  return summarize(times, agents, ticks);
}
function benchFramework({ ticks, warmup, reps }) {
  const times = []; let agents = 0;
  for (let r = 0; r < reps; r++) {
    const m = new SchellingModel({ width: GRID, height: GRID, threshold: THRESHOLD, seed: SEED }); m.recordBaseline();
    agents = m.agents.length;
    for (let t = 0; t < warmup; t++) m.step();
    const t0 = performance.now();
    for (let t = 0; t < ticks; t++) m.step();
    times.push(performance.now() - t0);
  }
  return summarize(times, agents, ticks);
}
const summarize = (times, agents, ticks) => {
  const med = median(times);
  return { med, ticks, ticksPerSec: Math.round(ticks / (med / 1000)), nsPerStep: (med * 1e6) / (agents * ticks), agents };
};
// The SAME framework under a REAL SES realm (lockdown + harden, no wasm). lockdown() is irreversible
// and process-global, so it must run in its own process — spawn the child and fold in its one result.
function benchFrameworkLockdown() {
  const out = execFileSync(process.execPath, [resolve(HERE, "bench-lockdown-child.mjs")], { encoding: "utf8", timeout: 120000 });
  const j = JSON.parse(out.trim().split("\n").pop());
  if (j.error) throw new Error(j.error);
  return { med: j.ms, ticks: j.ticks, ticksPerSec: Math.round(j.ticks / (j.ms / 1000)), nsPerStep: j.nsPerStep, agents: j.agents };
}

// Per-engine workload — ns/agent-step is invariant to tick count, so the slow SES engine runs fewer.
const ENGINES = [
  { name: "Endo.js framework (pure JS, no lockdown)", run: () => benchFramework({ ticks: 300, warmup: 40, reps: 7 }) },
  { name: "Endo.js framework + SES lockdown (no wasm)", run: async () => benchFrameworkLockdown() },
  { name: "C wasm component",                     run: () => benchWasm("ccpp",   { ticks: 200, warmup: 30, reps: 7 }) },
  { name: "Rust wasm component",                  run: () => benchWasm("rust",   { ticks: 200, warmup: 30, reps: 7 }) },
  { name: "Endo.js/SES wasm component",           run: () => benchWasm("endojs", { ticks: 40,  warmup: 8,  reps: 3 }) },
];

console.log(`Schelling ${GRID}x${GRID} (${newWorld().agents.length} agents), threshold ${THRESHOLD}, median of N, seed ${SEED}\n`);
console.log("engine".padEnd(44) + "ticks".padStart(7) + "ms/run".padStart(9) + "ticks/s".padStart(9) + "ns/agent-step".padStart(15));
console.log("-".repeat(84));
const rows = [];
for (const e of ENGINES) {
  try {
    const r = await e.run(); rows.push({ name: e.name, ...r });
    console.log(e.name.padEnd(44) + String(r.ticks).padStart(7) + r.med.toFixed(1).padStart(9) + String(r.ticksPerSec).padStart(9) + r.nsPerStep.toFixed(1).padStart(15));
  } catch (err) { console.log(e.name.padEnd(44) + "  (skipped: " + (err.message || err) + ")"); }
}
const fastest = Math.min(...rows.map((r) => r.nsPerStep));
console.log("\nrelative to fastest (ns/agent-step):");
for (const r of rows) console.log("  " + r.name.padEnd(44) + "×" + (r.nsPerStep / fastest).toFixed(2));
console.log("\nns/agent-step = median run time / (agents × ticks). The two framework rows are the SAME model:");
console.log("SES lockdown+harden (real in-realm ocap boundary) costs ~nothing per step; the ~12× gap to the");
console.log("wasm components is the Component-Model boundary tax (a step's model work is all in the host, so C≈Rust).");
