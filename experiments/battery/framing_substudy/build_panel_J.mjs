// Panel J (pre-registration addendum 1): the zi prompts of the shared JavaScript model that the battery's six WASM
// cells ran (now the *-wasm-actuator substrates), through the battery's own driver at its settings: seeds 0..24,
// --ticks 40, the first 400 prompts per cell, on a recording stub that answers "" (every decision falls back to the
// rule; no LLM call). All six actuators must give byte-identical prompts per seed, or the build stops. 240 prompts
// are drawn from the shared sequence's pool by the smallest sha256(PANEL_SEED:js-world:seed:k), as Panel N.
//
// Run: node experiments/battery/framing_substudy/build_panel_J.mjs   (writes panel_J.json beside this file)
import { createHash } from "node:crypto";
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { runWasmCell } from "../wasm_cell.mjs";
import { runJuliaWasm } from "../julia_wasm_host.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const SEEDS = 25, TICKS = 40, PERCELL = 400, N = 240, PANEL_SEED = 410033;
// The battery's five string-ABI actuator bundles (paid_cell.mjs WASM_DIR), plus the Julia scalar actuator.
const DIRS = {
  "python-wasm-actuator": "wasm/wasm-artifacts/python-augmented-transpiled",
  "c-wasm-actuator": "wasm/wasm-artifacts/ccpp-augmented-transpiled",
  "cpp-wasm-actuator": "wasm/wasm-artifacts/cxx-augmented-transpiled",
  "rust-wasm-actuator": "wasm/wasm-artifacts/rust-augmented-transpiled",
  "endojs-wasm-actuator": "wasm/wasm-artifacts/endojs-augmented-transpiled",
};
const RE = /^You are a (buyer|seller) in a continuous double auction\. Public state: best bid=(None|\d+), best ask=(None|\d+), ceiling=(\d+)\.\nReply with ONLY a single integer between (\d+) and (\d+) \(inclusive\)\.$/;
const num = (x) => (x === "None" ? null : +x);
const sha = (s) => createHash("sha256").update(s).digest("hex");
const recorder = () => { const kept = []; return { kept, backend: { answer: (p) => { if (kept.length < PERCELL) kept.push(p); return ""; } } }; };

const pool = [];
for (let seed = 0; seed < SEEDS; seed++) {
  const seqs = {};
  for (const [key, dir] of Object.entries(DIRS)) {
    const r = recorder();
    await runWasmCell({ dir, seam: "zi", seed, ticks: TICKS, backend: r.backend, worldOpts: { promptMode: "rich" } });
    seqs[key] = r.kept;
  }
  { const r = recorder(); await runJuliaWasm("zi", seed, TICKS, r.backend, { promptMode: "rich" }); seqs["julia-wasm-actuator"] = r.kept; }
  const ref = seqs["c-wasm-actuator"];
  if (ref.length !== PERCELL) throw new Error(`seed ${seed}: ${ref.length} prompts, expected ${PERCELL}`);
  for (const [key, s] of Object.entries(seqs))
    if (s.length !== ref.length || s.some((p, i) => p !== ref[i])) throw new Error(`seed ${seed}: ${key} differs from c-wasm-actuator`);
  ref.forEach((prompt, k) => {
    const m = RE.exec(prompt);
    if (!m) throw new Error(`seed ${seed} prompt ${k} is not the battery's zi prompt: ${JSON.stringify(prompt)}`);
    pool.push({ substrate: "js-world", seed, k, prompt, role: m[1], best_bid: num(m[2]), best_ask: num(m[3]),
                ceiling: +m[4], lo: +m[5], hi: +m[6], key: sha(`${PANEL_SEED}:js-world:${seed}:${k}`) });
  });
}
console.error(`all six actuators identical on ${SEEDS} seeds`);
const states = [...pool].sort((a, b) => (a.key < b.key ? -1 : 1)).slice(0, N)
  .map(({ key, ...s }, i) => ({ id: `J${String(i).padStart(3, "0")}`, ...s }));
const body = { panel: "J", source: "the shared JavaScript model (six identical *-wasm-actuator cells), rule-only stub",
               actuators: [...Object.keys(DIRS), "julia-wasm-actuator"], seeds: [0, SEEDS - 1], ticks: TICKS,
               percell: PERCELL, panel_seed: PANEL_SEED, pool_size: pool.length, states };
const text = JSON.stringify(body, null, 1);
writeFileSync(resolve(HERE, "panel_J.json"), text + "\n");
console.log(`${states.length} prompts from a pool of ${pool.length}; sha256 ${sha(text)}`);
