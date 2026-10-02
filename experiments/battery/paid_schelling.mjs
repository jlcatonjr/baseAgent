// paid_schelling.mjs — concurrent, resumable, cap-guarded pool for the paid schelling battery across the
// node-driven substrates (the 11 non-python cells; python-native runs via run_inloop.py separately).
// Each cell runs in its own child process (paid_cell.mjs) so within-cell curl stays synchronous while the
// pool runs N cells concurrently. HARD stops: a global USD cap (stop dispatching) + a per-cell call cap.
// Resume-safe: skips (canonical substrate, runner, model, seed) already in runs.jsonl (stub rows never count).
//
// Usage: node paid_schelling.mjs --out experiments/results/inloop/paid-schelling --seeds 1 \
//        [--concurrency 12] [--percell 300] [--cap 35] [--ticks 40] [--substrates a,b] [--models x,y]
//        [--runner node|wasmtime] [--stub empty|last|hash   (zero-spend pool; its own --out)]
//        [--cell-timeout <s>  (per-child watchdog, default 3600)] [--maglev  (children run --no-maglev by default)]
// Hang guard: a paid_cell child still running after --cell-timeout seconds is SIGKILLed and an ERROR row is appended
// ({substrate, model, seed, error: "watchdog: ...", cost: 0}, plus stub_backend in a stub pool), never a done row, so
// resume re-runs it. Its cost is unknown (recorded 0): the global cap does not see spend made by a killed cell.
// Children get --no-maglev: a Node/V8 deadlock (Maglev compile job vs GC) can hang a child at 0% CPU.
import { mkdirSync, existsSync, readFileSync, appendFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { SUBSTRATES as KNOWN_SUBS, SUBSTRATE_ALIASES, resolveSubstrate, canonicalSubstrate } from "./substrate_keys.mjs";
import { STUB_ENV, STUB_KINDS } from "./stub_backend.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const OUT = resolve(flag("out", "experiments/results/inloop/paid-schelling"));
const SEEDS = +flag("seeds", 1), CONC = +flag("concurrency", 12), PERCELL = +flag("percell", 300);
const CAP = +flag("cap", 35), TICKS = +flag("ticks", 40);
const CELL_TIMEOUT_MS = Math.round(+flag("cell-timeout", 3600) * 1000);
if (!(CELL_TIMEOUT_MS > 0)) { console.error("paid_schelling: --cell-timeout must be a positive number of seconds"); process.exit(2); }
const NODE_FLAGS = process.argv.includes("--maglev") ? [] : ["--no-maglev"];
// Cross-substrate prompt uniformity axis (default "rich"): passed through to every paid_cell child so the
// whole battery runs one prompt regime. Run a "minimal" pass to a SEPARATE --out dir for the comparison arm.
const PROMPT_MODE = flag("prompt-mode", "rich");
const CAPTURE = process.argv.includes("--capture");   // opt-in raw-completion capture (A/B re-parse)
const CONTENTLESS = process.argv.includes("--contentless"); // prompt-content regime (report #14): bare-count
const SEAM = flag("seam", "schelling");               // schelling | sugarscape | zi | dga
const ALL_SUBS = ["python-wasm","c-wasm","cpp-wasm","rust-wasm","endojs-wasm","julia-wasm",
                  "c-native","cpp-native","rust-native","julia-native","endojs-native"];
const ALL_MODELS = ["gpt-5-nano","qwen-2.5-7b","llama-3.1-8b","mistral-nemo","jev-1.13"];
// ALL_SUBS stays the report-#16 set (old key names, so resume and re-aggregation match the historical rows). The
// P0-NAMES keys (substrate_keys.mjs: <lang>-wasm-actuator, c|cpp|rust-wasm-cmd, *-wasm-inguest, js-guest,
// endojs-guest, python-askline) are opt-in via --substrates; an unknown key is refused before any cell runs.
// --runner node|wasmtime is forwarded to paid_cell.mjs (wasm-cmd cells only).
const SUBS = (flag("substrates") ? flag("substrates").split(",") : ALL_SUBS);
const RUNNER = flag("runner", null);
{ const unknown = SUBS.filter((k) => !Object.hasOwn(KNOWN_SUBS, k) && !Object.hasOwn(SUBSTRATE_ALIASES, k));
  if (unknown.length) { console.error(`unknown substrate(s): ${unknown.join(",")}`); process.exit(2); } }
const MODELS = (flag("models") ? flag("models").split(",") : ALL_MODELS);

// Stub (zero-spend) vs live runs — fail closed, so stub rows and live rows never share an --out:
//   --stub empty|last|hash   explicit stub pool: every child gets BATTERY_STUB_BACKEND=<kind> (stub_backend.mjs);
//                            refused when an OpenRouter-named env var is present or --out already holds live rows.
//   no --stub                live pool: refused when BATTERY_STUB_BACKEND is set in this environment (no silent
//                            inheritance) or when --out already holds stub rows; children get an env WITHOUT it.
const STUB = flag("stub", null);
const refuse = (msg) => { console.error(`paid_schelling: REFUSED — ${msg}`); process.exit(2); };
if (STUB !== null && !STUB_KINDS.includes(STUB)) refuse(`--stub must be ${STUB_KINDS.join("|")}`);
if (STUB === null && process.env[STUB_ENV]) refuse(`${STUB_ENV} is set but this is a LIVE run; unset it, or pass --stub <kind> for a zero-spend pool`);
if (STUB !== null && Object.keys(process.env).some((k) => /openrouter/i.test(k))) refuse("--stub with an OpenRouter-named env var present; unset it for a stub pool");
const CHILD_ENV = (() => { const e = { ...process.env }; delete e[STUB_ENV]; if (STUB !== null) e[STUB_ENV] = STUB; return e; })();
// The runner a row is stamped with (paid_cell.mjs): wasm-cmd -> --runner (default node); wasm-inguest -> node-jco.
const runnerOf = (sub) => { const r = resolveSubstrate(sub); return !r ? "" : r.kind === "wasm-cmd" ? (RUNNER ?? "node") : r.kind === "wasm-inguest" ? r.spec.runner : ""; };
// Resume key: canonical id (an alias and its <lang>-wasm-actuator name are the same cell) + runner + model + seed.
const cellKey = (sub, runner, model, seed) => `${canonicalSubstrate(sub)}|${runner || ""}|${model}|${seed}`;

mkdirSync(OUT, { recursive: true });
const RUNS = resolve(OUT, "runs.jsonl");
const done = new Set();
// Resume: a cell counts as DONE only if it succeeded AND actually made LLM decisions (accepted>0) AND is not a stub row.
// Errored cells AND contaminated cells (0 accepted — e.g. the gpt-5-nano max_tokens bug, or an egress
// outage where every call fell back to the rule) are RE-RUN, not skipped.
let stubRows = 0, liveRows = 0;
if (existsSync(RUNS)) for (const l of readFileSync(RUNS, "utf8").split(/\n/)) {
  if (!l.trim()) continue;
  try {
    const r = JSON.parse(l);
    if (r.stub_backend) stubRows++; else liveRows++;
    if (!r.error && (r.accepted || 0) > 0 && !r.stub_backend) done.add(cellKey(r.substrate, r.runner, r.model, r.seed));
  } catch {}
}
if (STUB === null && stubRows) refuse(`${RUNS} holds ${stubRows} stub row(s); a live run needs a clean --out`);
if (STUB !== null && liveRows) refuse(`${RUNS} holds ${liveRows} live row(s); a stub pool needs its own --out`);

const cells = [];
for (const s of SUBS) for (const m of MODELS) for (let seed = 0; seed < SEEDS; seed++)
  if (STUB !== null || !done.has(cellKey(s, runnerOf(s), m, seed))) cells.push({ s, m, seed });
// Optional seeded shuffle: if the global cap binds mid-run, an UNBIASED uniform subsample remains
// (nested sub×model×seed order would otherwise drop whole trailing substrates/seeds). Deterministic.
if (process.argv.includes("--shuffle")) {
  let x = 0x9e3779b9 >>> 0;                       // mulberry32-style deterministic PRNG (fixed seed)
  const rnd = () => { x |= 0; x = (x + 0x6d2b79f5) | 0; let t = Math.imul(x ^ (x >>> 15), 1 | x); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  for (let k = cells.length - 1; k > 0; k--) { const j = Math.floor(rnd() * (k + 1)); [cells[k], cells[j]] = [cells[j], cells[k]]; }
}

let spent = 0, ran = 0, active = 0, i = 0, stopped = false;
console.log(`paid-schelling: ${cells.length} cells to run (${SUBS.length} subs × ${MODELS.length} models × ${SEEDS} seeds), `
  + `concurrency=${CONC} percell=${PERCELL} cap=$${CAP}  out=${OUT}` + (STUB !== null ? `  STUB=${STUB} (zero-spend)` : "")
  + `  cell-timeout=${CELL_TIMEOUT_MS / 1000}s node ${process.version} ${NODE_FLAGS.join(" ") || "(maglev on)"}`);

function runCell(cell) {
  return new Promise((res) => {
    const args = ["experiments/battery/paid_cell.mjs", "--substrate", cell.s, "--model", cell.m,
      "--seed", String(cell.seed), "--ticks", String(TICKS), "--percell", String(PERCELL), "--cap", String(CAP),
      "--prompt-mode", PROMPT_MODE, "--seam", SEAM, ...(CAPTURE ? ["--capture"] : []), ...(CONTENTLESS ? ["--contentless"] : []),
      ...(RUNNER ? ["--runner", RUNNER] : [])];
    const ch = spawn("node", [...NODE_FLAGS, ...args], { cwd: resolve(HERE, "..", ".."), encoding: "utf8", env: CHILD_ENV });
    let out = "", killed = false;
    // The watchdog lives in this (idle) parent: a deadlocked child cannot block it.
    const timer = setTimeout(() => { killed = true; ch.kill("SIGKILL"); }, CELL_TIMEOUT_MS);
    ch.stdout.on("data", (d) => { out += d; });
    ch.stderr.on("data", () => {});
    ch.on("close", () => {
      clearTimeout(timer);
      let rec = null;
      const line = out.trim().split(/\n/).filter(Boolean).pop();
      if (killed) rec = { substrate: cell.s, model: cell.m, seed: cell.seed,
        error: `watchdog: killed after ${CELL_TIMEOUT_MS / 1000}s (no result)`, cost: 0, ...(STUB !== null ? { stub_backend: STUB } : {}) };
      else try { rec = JSON.parse(line); } catch { rec = { substrate: cell.s, model: cell.m, seed: cell.seed, error: "no result", cost: 0 }; }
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
