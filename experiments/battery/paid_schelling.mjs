// paid_schelling.mjs — concurrent, resumable, cap-guarded pool for the paid schelling battery across the
// node-driven substrates (the 11 non-python cells; python-native runs via run_inloop.py separately).
// Each cell runs in its own child process (paid_cell.mjs) so within-cell curl stays synchronous while the
// pool runs N cells concurrently. HARD stops: a global USD cap (stop dispatching) + a per-cell call cap.
// Resume-safe: skips (substrate,model,seed) already in runs.jsonl.
//
// Usage: node paid_schelling.mjs --out experiments/results/inloop/paid-schelling --seeds 1 \
//        [--concurrency 12] [--percell 300] [--cap 35] [--ticks 40] [--substrates a,b] [--models x,y]
import { mkdirSync, existsSync, readFileSync, appendFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const OUT = resolve(flag("out", "experiments/results/inloop/paid-schelling"));
const SEEDS = +flag("seeds", 1), CONC = +flag("concurrency", 12), PERCELL = +flag("percell", 300);
const CAP = +flag("cap", 35), TICKS = +flag("ticks", 40);
// Cross-substrate prompt uniformity axis (default "rich"): passed through to every paid_cell child so the
// whole battery runs one prompt regime. Run a "minimal" pass to a SEPARATE --out dir for the comparison arm.
const PROMPT_MODE = flag("prompt-mode", "rich");
const CAPTURE = process.argv.includes("--capture");   // opt-in raw-completion capture (A/B re-parse)
const CONTENTLESS = process.argv.includes("--contentless"); // prompt-content regime (report #14): bare-count
const SEAM = flag("seam", "schelling");               // schelling | sugarscape | zi | dga
const ALL_SUBS = ["python-wasm","c-wasm","cpp-wasm","rust-wasm","endojs-wasm","julia-wasm",
                  "c-native","cpp-native","rust-native","julia-native","endojs-native"];
const ALL_MODELS = ["gpt-5-nano","qwen-2.5-7b","llama-3.1-8b","mistral-nemo","jev-1.13"];
const SUBS = (flag("substrates") ? flag("substrates").split(",") : ALL_SUBS);
const MODELS = (flag("models") ? flag("models").split(",") : ALL_MODELS);

mkdirSync(OUT, { recursive: true });
const RUNS = resolve(OUT, "runs.jsonl");
const done = new Set();
// Resume: a cell counts as DONE only if it succeeded AND actually made LLM decisions (accepted>0).
// Errored cells AND contaminated cells (0 accepted — e.g. the gpt-5-nano max_tokens bug, or an egress
// outage where every call fell back to the rule) are RE-RUN, not skipped.
if (existsSync(RUNS)) for (const l of readFileSync(RUNS, "utf8").split(/\n/)) {
  if (!l.trim()) continue;
  try { const r = JSON.parse(l); if (!r.error && (r.accepted || 0) > 0) done.add(`${r.substrate}|${r.model}|${r.seed}`); } catch {}
}

const cells = [];
for (const s of SUBS) for (const m of MODELS) for (let seed = 0; seed < SEEDS; seed++)
  if (!done.has(`${s}|${m}|${seed}`)) cells.push({ s, m, seed });
// Optional seeded shuffle: if the global cap binds mid-run, an UNBIASED uniform subsample remains
// (nested sub×model×seed order would otherwise drop whole trailing substrates/seeds). Deterministic.
if (process.argv.includes("--shuffle")) {
  let x = 0x9e3779b9 >>> 0;                       // mulberry32-style deterministic PRNG (fixed seed)
  const rnd = () => { x |= 0; x = (x + 0x6d2b79f5) | 0; let t = Math.imul(x ^ (x >>> 15), 1 | x); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  for (let k = cells.length - 1; k > 0; k--) { const j = Math.floor(rnd() * (k + 1)); [cells[k], cells[j]] = [cells[j], cells[k]]; }
}

let spent = 0, ran = 0, active = 0, i = 0, stopped = false;
console.log(`paid-schelling: ${cells.length} cells to run (${SUBS.length} subs × ${MODELS.length} models × ${SEEDS} seeds), `
  + `concurrency=${CONC} percell=${PERCELL} cap=$${CAP}  out=${OUT}`);

function runCell(cell) {
  return new Promise((res) => {
    const args = ["experiments/battery/paid_cell.mjs", "--substrate", cell.s, "--model", cell.m,
      "--seed", String(cell.seed), "--ticks", String(TICKS), "--percell", String(PERCELL), "--cap", String(CAP),
      "--prompt-mode", PROMPT_MODE, "--seam", SEAM, ...(CAPTURE ? ["--capture"] : []), ...(CONTENTLESS ? ["--contentless"] : [])];
    const ch = spawn("node", args, { cwd: resolve(HERE, "..", ".."), encoding: "utf8" });
    let out = "";
    ch.stdout.on("data", (d) => { out += d; });
    ch.stderr.on("data", () => {});
    ch.on("close", () => {
      let rec = null;
      const line = out.trim().split(/\n/).filter(Boolean).pop();
      try { rec = JSON.parse(line); } catch { rec = { substrate: cell.s, model: cell.m, seed: cell.seed, error: "no result", cost: 0 }; }
      appendFileSync(RUNS, JSON.stringify(rec) + "\n");
      spent += rec.cost || 0; ran++;
      console.log(`  [${ran}/${cells.length}] ${cell.s}/${cell.m}/s${cell.seed}: metric=${rec.metric} `
        + `llm=${rec.llm_calls} $${(rec.cost||0).toFixed(5)} | total $${spent.toFixed(4)}${rec.error ? " ERR:"+rec.error : ""}`);
      res();
    });
  });
}

async function pump() {
  while (i < cells.length && active < CONC) {
    if (spent >= CAP) { if (!stopped) { stopped = true; console.log(`\n*** GLOBAL CAP $${CAP} reached — dispatch halted (running cells finish) ***`); } break; }
    const cell = cells[i++]; active++;
    runCell(cell).then(() => { active--; pump(); });
  }
  if (active === 0) finish();
}
function finish() {
  console.log(`\nDONE: ran ${ran} cells, total spend $${spent.toFixed(4)} (cap $${CAP}).  runs.jsonl -> ${RUNS}`);
}
pump();
