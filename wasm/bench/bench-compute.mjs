// wasm/bench/bench-compute.mjs — speed battery #2: IN-GUEST COMPUTE.
//
// bench.mjs showed the actuator step is boundary-dominated, so C≈Rust and the language is invisible.
// This benchmark moves real work INTO the guest: the `compute` host hands every agent a `y N` action,
// and each guest runs the SAME N-iteration 32-bit integer-mix loop IN ITS OWN LANGUAGE (C uint32_t /
// Rust u32 / JS Math.imul), posting the result through a capability so nothing is optimized away.
//
// It measures each engine at work=0 and work=W and reports the SLOPE — (ns/agent-step at W − at 0) / W
// — which cancels the fixed boundary/parse/sink cost and leaves ns per loop-iteration: raw per-language
// compute throughput. This is where C, Rust, and the JS-in-wasm engine actually separate (or don't).
//   Run:  node wasm/bench/bench-compute.mjs
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { readFile } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { createWorld } from "../demo/model-hosts.mjs";

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const GRID = 30, SEED = 42, W = 20_000;          // iterations per agent-step at the "high" end of the sweep
const median = (a) => { const s = [...a].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };

async function componentFactory(lang) {
  const dir = resolve(REPO, `wasm/wasm-artifacts/${lang}-augmented-transpiled`);
  const js = readdirSync(dir).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  const mod = await import(pathToFileURL(resolve(dir, js)).href);
  const getCore = async (name) => WebAssembly.compile(await readFile(resolve(dir, name)));
  return (imports) => mod.instantiate(getCore, imports);
}
async function measure(lang, work, { ticks, warmup, reps }) {
  const factory = await componentFactory(lang);
  const times = []; let agents = 0, sink = { sink: 0, sinkCalls: 0 };
  for (let r = 0; r < reps; r++) {
    const w = createWorld("compute", { seed: SEED, width: GRID, height: GRID, work });
    const inst = await factory(w.imports);
    for (let t = 0; t < warmup; t++) w.tick(() => inst.step());
    const t0 = performance.now();
    for (let t = 0; t < ticks; t++) sink = w.tick(() => inst.step());
    times.push(performance.now() - t0); agents = w.agents.length;
  }
  // sink accumulates over warmup+timed ticks within the final rep (fresh world each rep) — every step
  // posts once, so a healthy run has sinkCalls === agents × (warmup + ticks): proof no loop was elided.
  return { nsPerStep: (median(times) * 1e6) / (agents * ticks), agents, sinkPerRun: sink.sinkCalls, expectSink: agents * (warmup + ticks) };
}

// Slow engines get fewer ticks — the slope is per-agent-step, invariant to tick count.
const LANGS = [
  { name: "C wasm",           lang: "ccpp",   cfg: { ticks: 60, warmup: 10, reps: 5 } },
  { name: "Rust wasm",        lang: "rust",   cfg: { ticks: 60, warmup: 10, reps: 5 } },
  { name: "Endo.js/SES wasm", lang: "endojs", cfg: { ticks: 15, warmup: 3,  reps: 3 } },
];

console.log(`In-guest compute — 32-bit integer-mix loop, ${W.toLocaleString()} iterations/agent-step at the high end.`);
console.log(`Schelling-sized grid ${GRID}x${GRID}, seed ${SEED}. Slope = (ns/step at W − at 0) / W = ns per loop-iteration.\n`);
console.log("engine".padEnd(20) + "ns/step @0".padStart(12) + `ns/step @${(W / 1000)}k`.padStart(14) + "ns/iter".padStart(10) + "M iter/s".padStart(11) + "rel".padStart(7) + "  sink");
console.log("-".repeat(82));
const rows = [];
for (const { name, lang, cfg } of LANGS) {
  try {
    const base = await measure(lang, 0, cfg);
    const hi = await measure(lang, W, cfg);
    const nsPerIter = (hi.nsPerStep - base.nsPerStep) / W;
    const sinkOk = hi.sinkPerRun === hi.expectSink ? "ok" : `${hi.sinkPerRun}/${hi.expectSink}`;
    rows.push({ name, nsPerIter, base, hi, sinkOk });
    // stream each row as it finishes (so a slow/partial run still shows data)
    console.log(name.padEnd(20) + base.nsPerStep.toFixed(0).padStart(12) + hi.nsPerStep.toFixed(0).padStart(14) +
      nsPerIter.toFixed(3).padStart(10) + (1000 / nsPerIter).toFixed(0).padStart(11) + "       " + sinkOk);
  } catch (err) { console.log(name.padEnd(20) + "  (skipped: " + (err.message || err) + ")"); }
}
const fastest = Math.min(...rows.map((r) => r.nsPerIter));
console.log("\nrelative per-iteration compute (lower = faster):");
for (const r of rows) console.log("  " + r.name.padEnd(20) + "×" + (r.nsPerIter / fastest).toFixed(2));
console.log("\nns/iter isolates raw per-language compute (boundary + parse + sink cancel out). 'sink' = every");
console.log("agent-step posted its bid (loop not optimized away). The AOT languages (C/Rust) should land together.");
