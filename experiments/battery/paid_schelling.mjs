// paid_schelling.mjs — concurrent, resumable, cap-guarded pool for the paid schelling battery across the
// node-driven substrates (python-native runs via run_inloop.py separately).
// Each cell runs in its own child process (paid_cell.mjs) so within-cell curl stays synchronous while the
// pool runs N cells concurrently. HARD stops: a pool-level USD cap (authoritative; see "Spend cap") + a per-cell call cap.
// Resume-safe: skips (canonical substrate, runner, model, seed) already in runs.jsonl (stub rows never count).
// A done cell has accepted > 0, except for a declared --known-zero (model, seam) pair (see "Resume" below).
//
// Usage: node paid_schelling.mjs --out experiments/results/inloop/paid-schelling --seeds 1 \
//        [--concurrency 12] [--percell 300] [--cap 35] [--ticks 40] [--substrates a,b] [--models x,y]
//        [--runner node|wasmtime] [--stub empty|last|hash   (zero-spend pool; its own --out)]
//        [--wasm on|off [--wasm-unenforced]   (the model-substrate WASM switch; launch_wave forwards a manifest's
//         "mixed" as --wasm mixed --wasm-source manifest --wasm-manifest <path>, re-checked here and in every cell;
//         wasm_switch.mjs: resolved ONCE here with the same function paid_cell.mjs uses, before any cell; under on a
//         language-only key (c, cpp, rust) becomes <lang>-wasm-cmd on wasmtime, under off <lang>-native; refusals exit 2.
//         Forwarded to every cell, which re-checks it. Default: BA_WASM, then .agentteams/sandbox-state.json, then unset)]
//        [--cell-timeout <s>  (per-child watchdog, default 3600, max 86400)] [--maglev  (children run --no-maglev by default)]
//        [--max-body-bytes B  (per-call request-body bound behind the kill charge, default 32768)]
//        [--plan-only  (print the resolved substrates, bounds and cells as JSON; run nothing)]
//        [--known-zero m[,m]  (models known to score 0 accepted on THIS pool's --seam; see "Resume" below)]
//        [--metadata  (live only: forwarded to every paid_cell child, which sends X-OpenRouter-Metadata, pushes receipts,
//                      and books the API's reported usage.cost when present; ignored by a --stub pool)]
// --cap must be a finite number > 0; --seeds, --concurrency, --ticks, --percell positive integers (else refused).
//
// Spend cap (pre-paid-readiness step 1, 2026-10-02). Before this change every child got `--cap <CAP>` on its OWN ledger,
// so the cap was per-child, and the pool only stopped dispatching once the reported costs of FINISHED cells reached CAP:
// in-flight cells were unbounded by it, and a killed cell counted $0. Now, in a live pool:
//   U(model) = percell x maxCallReserveUSD(model, B)    (openrouter_backend.mjs; the backend's own reservation formula
//              chat: ((B + 64) x ppM + maxTokens x cpM) / 1e6     jev: (B + JEV_INPUT_OVERHEAD_TOKENS) x ppM / 1e6
//              at a request body of B bytes)
//   (B default 32768: about 7x the largest prompt any recorded cell sent, 1154 prompt tokens: jev, dga, paid-dga-nodeup)
//   bounds one cell's spend: the child gets `--max-body-bytes B` (a call whose reservation exceeds the per-call bound is
//   refused, "reserve-over-bound") and `--cap U` (its ledger refuses a call that would take spent + unsettled +
//   reservation past U).
//   The pool tracks actual (finished cells' reported cost) + charged (U of every live cell that ended WITHOUT a usable
//   result row: watchdog kill, crash, spawn error, interrupt, unparseable output; PLUS the `unsettled` reservations a
//   finished cell reports, i.e. calls attempted but failed that the provider may have billed) + inflight (U of every
//   running cell), and launches the next cell only if actual + charged + inflight + U(next) <= CAP. If it does not fit,
//   the pool waits for running cells (a cell's reservation is released only after its actual cost and unsettled are
//   booked); with nothing running, dispatch halts (cells are never skipped, so a --shuffle subsample stays a prefix).
//   WHAT THIS BOUNDS: spend in LIST-price USD (the hard-coded ppM/cpM in BATTERY_MODELS). Provider routing to a pricier
//   provider, or a metadata usage.cost above the reservation, can exceed it; the backstop is a provider-side credit
//   limit on the key.
//   RESUME (battery-wave-launch 1(a), 2026-10-02): the cap covers the --out, not just this invocation. Spend already
//   recorded there (prior_spend.mjs: cost + charged_upper_bound + unsettled of every live row in runs.jsonl and in
//   <out>.charges-fallback.jsonl) is printed as a breakdown at start and counts toward --cap: a live pool whose prior
//   charges are already >= --cap is refused (exit 2) before any cell, and dispatch uses prior + actual + charged +
//   inflight + U(next) <= CAP. Unparseable lines in either file (spend unknown) are reported, not counted.
//   (Before 1(a) prior spend was reported but not counted.) A wave-level spend reconciliation (prior_spend.mjs,
//   reconcile_spend.mjs) is printed at start but never lowers this pool's own prior; launch_wave applies it via --cap.
//   A live cell without a usable result gets the row: error, cost 0 with cost_status "unknown" (its real spend was not
//   observed), and charged_upper_bound U with charge_basis. Its error row is never "done", so resume re-runs it.
//   An orphaned curl of a killed child can still complete one billed call; that call is inside the cell's percell x
//   per-call bound, so it is covered by U.
//   Stub pools (--stub) are zero-spend and unchanged: children keep `--cap <CAP>`, nothing is charged, and dispatch stops
//   only if the summed (zero) cost reaches CAP.
// Robustness (A5): children are spawned with process.execPath; a spawn error is charged like a kill. On SIGINT, SIGTERM,
// SIGHUP or SIGQUIT (exit 130/143/129/131), an uncaught exception or unhandled rejection (exit 1), and in the exit
// handler, the pool SIGKILLs every running child and books a charged error row for each BEFORE releasing the lock. A
// failed runs.jsonl append keeps the charge in memory, prints the row on stderr AND appends it to
// <out>.charges-fallback.jsonl (a sibling of --out), halts dispatch, and makes the exit code 1 (also on an interrupt).
// Logging never aborts the accounting (a console write that throws, e.g. EPIPE, is ignored).
// Lock (A6): a pool takes <out>/.paid_schelling.lock (O_EXCL; JSON pid/host/start) BEFORE reading runs.jsonl and
// removes it on exit; a second pool on the same --out is refused. A STALE lock (left by a pool that was SIGKILLed or
// lost its host) is never removed automatically: the refusal says whether the recorded pid is alive on this host; once
// no pool is writing that --out, delete the lock file by hand. --plan-only takes no lock.
// Hang guard: a paid_cell child still running after --cell-timeout seconds is SIGKILLed and an ERROR row is appended
// (never a done row, so resume re-runs it). Children get --no-maglev: a Node/V8 deadlock (Maglev compile job vs GC) can
// hang a child at 0% CPU.
// Test-only: BATTERY_PAID_TEST_CHILD=hang|crash|spawn-error|unsettled replaces every paid_cell child by a node child
// that blocks its main thread (Atomics.wait, like the deadlock), exits 3 with no output, or prints a finished row with
// cost 0.001 and unsettled 0.002; spawn-error spawns a nonexistent executable. No paid_cell runs, so no backend, key or
// network. BATTERY_PAID_TEST_POOL_THROW=<ms> throws an uncaught error in the pool after <ms> (the shutdown path).
//
// Default substrate set (P0-RETIRE-JSWORLD, 2026-10-02): the five report-#16 native substrates. The six report-#16
// WASM keys (<lang>-wasm-actuator, old names c-wasm, ...) run ONE shared host-side JS world (report #17) and are
// retired from default runs; an explicit --substrates request still runs them, with a note on stderr. Their keys,
// aliases, resume keys and historical analysis are unchanged.
import { mkdirSync, existsSync, readFileSync, openSync, writeSync, fsyncSync, closeSync, rmSync } from "node:fs";
import { spawn } from "node:child_process";
import { hostname } from "node:os";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { SUBSTRATES as KNOWN_SUBS, SUBSTRATE_ALIASES, resolveSubstrate, canonicalSubstrate,
         isRetiredFromDefault, RETIRED_NOTE } from "./substrate_keys.mjs";
import { STUB_ENV, STUB_KINDS } from "./stub_backend.mjs";
import { BATTERY_MODELS, maxCallReserveUSD } from "./openrouter_backend.mjs";
import { priorSpend, fmtSpend, findWaveReconciliation, fmtRecon } from "./prior_spend.mjs";
import { KEY_NAME_RE, scrubEnv, makePosNum } from "./env_safety.mjs";
import { resolveWasmSwitch, resolveWasmSubstrate, checkMixedManifest, refusalDetailLine, assertAckUsed, rowRunner,
         WasmSwitchError } from "./wasm_switch.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const refuse = (msg) => { console.error(`paid_schelling: REFUSED — ${msg}`); process.exit(2); };
// B2: a bad or missing numeric value is refused (a NaN cap would never halt the pool). Shared: env_safety.mjs.
const posNum = makePosNum(flag, refuse);
const OUT = resolve(flag("out", "experiments/results/inloop/paid-schelling"));
const SEEDS = posNum("seeds", 1, true), CONC = posNum("concurrency", 12, true), PERCELL = posNum("percell", 300, true);
const CAP = posNum("cap", 35, false), TICKS = posNum("ticks", 40, true);
const MAX_BODY_BYTES = posNum("max-body-bytes", 32768, true);
// --cell-timeout <= 86400 s (24 h): setTimeout overflows above 2^31-1 ms and Node then fires it after 1 ms.
const CELL_TIMEOUT_MAX_S = 86400;
const CELL_TIMEOUT_MS = Math.round(posNum("cell-timeout", 3600, false) * 1000);
if (CELL_TIMEOUT_MS > CELL_TIMEOUT_MAX_S * 1000) refuse(`--cell-timeout must be <= ${CELL_TIMEOUT_MAX_S} s (24 h)`);
const NODE_FLAGS = process.argv.includes("--maglev") ? [] : ["--no-maglev"];
// Cross-substrate prompt uniformity axis (default "rich"): passed through to every paid_cell child so the
// whole battery runs one prompt regime. Run a "minimal" pass to a SEPARATE --out dir for the comparison arm.
const PROMPT_MODE = flag("prompt-mode", "rich");
const CAPTURE = process.argv.includes("--capture");   // opt-in raw-completion capture (A/B re-parse)
const CONTENTLESS = process.argv.includes("--contentless"); // prompt-content regime (report #14): bare-count
// --metadata (live only). Cap accounting with it on: the child's ledger books the REPORTED usage.cost, and admits a call
// only while spent + unsettled + reservation <= U, so a cell can exceed U by at most ONE call's (reported cost -
// reservation) overshoot (each earlier overshoot is already in `spent` at the next admission); the pool books the
// cell's reported cost as actual, so the pool can exceed --cap by at most one such overshoot per in-flight cell.
const METADATA = process.argv.includes("--metadata");
const SEAM = flag("seam", "schelling");               // schelling | sugarscape | zi | dga
// The report-#16 set (old key names, so resume and re-aggregation match the historical rows). Kept as the record of
// what that battery ran; the DEFAULT for new launches drops its retired wasm-actuator keys (P0-RETIRE-JSWORLD).
const REPORT16_SUBS = ["python-wasm","c-wasm","cpp-wasm","rust-wasm","endojs-wasm","julia-wasm",
                       "c-native","cpp-native","rust-native","julia-native","endojs-native"];
const DEFAULT_SUBS = REPORT16_SUBS.filter((k) => !isRetiredFromDefault(k));
const ALL_MODELS = ["gpt-5-nano","qwen-2.5-7b","llama-3.1-8b","mistral-nemo","jev-1.13"];
// The P0-NAMES keys (substrate_keys.mjs: <lang>-wasm-actuator, c|cpp|rust-wasm-cmd, *-wasm-inguest, js-guest,
// endojs-guest, python-askline) are opt-in via --substrates; an unknown key is refused before any cell runs.
// --runner node|wasmtime is forwarded to paid_cell.mjs (wasm-cmd cells only).
const SUBS_ARG = (flag("substrates") ? flag("substrates").split(",") : DEFAULT_SUBS);
// Model-substrate WASM switch (header; wasm_switch.mjs). Unset: --substrates and --runner exactly as before.
const WASM_UNENFORCED = process.argv.includes("--wasm-unenforced");
let WASM, WRES, WASM_MANIFEST_REL = null;
try {
  WASM = resolveWasmSwitch({ cli: flag("wasm", null), cliSource: flag("wasm-source", "cli") });
  WRES = SUBS_ARG.map((k) => resolveWasmSubstrate(k, { mode: WASM.mode, source: WASM.source, runner: flag("runner", null), ack: WASM_UNENFORCED }));
  // C5: the manifest is inside the repository, git-tracked and unmodified; it is forwarded repo-relative (C1).
  if (WASM.mode === "mixed") for (const r of WRES) WASM_MANIFEST_REL = checkMixedManifest(flag("wasm-manifest", null), r.key, { ack: r.ack });
  assertAckUsed(WASM_UNENFORCED, WRES);
} catch (e) { if (e instanceof WasmSwitchError) refuse(refusalDetailLine(e)); throw e; }
const SUBS = WRES.map((r) => r.key);
if (new Set(SUBS).size !== SUBS.length) refuse(`--substrates resolves to a substrate twice (${SUBS.join(",")})`);
// --wasm on|mixed: wasm-cmd cells run on wasmtime (resolveWasmSubstrate refused any other --runner).
const RUNNER = flag("runner", null) ?? (WRES.some((r) => r.kind === "wasm-cmd" && r.runner === "wasmtime" && WASM.mode !== "unset" && WASM.mode !== "off") ? "wasmtime" : null);
// What every cell gets: the mode as this pool resolved it (argv only when it came from argv or a launcher's manifest;
// BA_WASM and the projection reach the child through its own environment and checkout, and it re-resolves them).
const WASM_ARGS = [...(flag("wasm", null) !== null ? ["--wasm", flag("wasm"), "--wasm-source", flag("wasm-source", "cli")] : []),
  ...(WASM.mode === "mixed" ? ["--wasm-manifest", WASM_MANIFEST_REL] : []),
  ...(WASM_UNENFORCED ? ["--wasm-unenforced"] : [])];
{ const unknown = SUBS.filter((k) => !Object.hasOwn(KNOWN_SUBS, k) && !Object.hasOwn(SUBSTRATE_ALIASES, k));
  if (unknown.length) { console.error(`unknown substrate(s): ${unknown.join(",")}`); process.exit(2); } }
for (const k of SUBS) if (isRetiredFromDefault(k)) console.error(RETIRED_NOTE(k));
const MODELS = (flag("models") ? flag("models").split(",") : ALL_MODELS);
// --known-zero m[,m] (resume-known-zero, operator decision 2026-10-06, option (a)): the models that are KNOWN to score 0
// accepted on this pool's --seam (launch_wave passes the wave manifest's known_zero pairs for the pool's seam). Each must
// be one of this pool's --models; anything else is refused before any cell.
const KNOWN_ZERO = (() => {
  if (!process.argv.includes("--known-zero")) return new Set();
  const v = flag("known-zero", "");
  if (typeof v !== "string" || !v || v.startsWith("--")) refuse("--known-zero needs a comma-separated model list");
  const ms = v.split(",");
  if (ms.some((m) => !m)) refuse("--known-zero has an empty model entry");
  const bad = ms.filter((m) => !MODELS.includes(m));
  if (bad.length) refuse(`--known-zero model(s) not in this pool's --models: ${bad.join(",")}`);
  if (new Set(ms).size !== ms.length) refuse("--known-zero lists a model twice");
  return new Set(ms);
})();

// Stub (zero-spend) vs live runs — fail closed, so stub rows and live rows never share an --out:
//   --stub empty|last|hash   explicit stub pool: every child gets BATTERY_STUB_BACKEND=<kind> (stub_backend.mjs);
//                            refused when an OpenRouter-named env var is present or --out already holds live rows.
//   no --stub                live pool: refused when BATTERY_STUB_BACKEND is set in this environment (no silent
//                            inheritance) or when --out already holds stub rows; children get an env WITHOUT it.
const STUB = flag("stub", null);
if (STUB !== null && !STUB_KINDS.includes(STUB)) refuse(`--stub must be ${STUB_KINDS.join("|")}`);
if (STUB === null && process.env[STUB_ENV]) refuse(`${STUB_ENV} is set but this is a LIVE run; unset it, or pass --stub <kind> for a zero-spend pool`);
if (STUB !== null && Object.keys(process.env).some((k) => KEY_NAME_RE.test(k))) refuse("--stub with an OpenRouter/API-key-named env var present; unset it for a stub pool");
// P0-SEC condition 4 (F1): children never inherit a key or other secret-named variable from the launching shell
// (env_safety.mjs scrubEnv); paid_cell reads the key from .env. Only an explicit BATTERY_ALLOW_ENV_KEY=1 lets the
// OpenRouter-named variables through (readKey honours the same opt-in).
const CHILD_ENV = (() => { const e = scrubEnv(process.env, { allowOpenRouter: process.env.BATTERY_ALLOW_ENV_KEY === "1" });
  delete e[STUB_ENV]; if (STUB !== null) e[STUB_ENV] = STUB; return e; })();
const TEST_CHILD_ENV = "BATTERY_PAID_TEST_CHILD";
const TEST_CHILD_KINDS = ["hang", "crash", "spawn-error", "unsettled"];
const TEST_CHILD = process.env[TEST_CHILD_ENV] || null;
if (TEST_CHILD !== null && !TEST_CHILD_KINDS.includes(TEST_CHILD)) refuse(`${TEST_CHILD_ENV} must be ${TEST_CHILD_KINDS.join("|")}`);
if (TEST_CHILD !== null) console.error(`paid_schelling: TEST HOOK ${TEST_CHILD_ENV}=${TEST_CHILD} — no paid_cell child runs`);
const testChildSrc = (cell) => TEST_CHILD === "hang" ? "Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0)"
  : TEST_CHILD === "crash" ? "process.exit(3)"
  : `console.log(${JSON.stringify(JSON.stringify({ substrate: cell.s, model: cell.m, seed: cell.seed, accepted: 0, cost: 0.001,
      error: "test hook: unsettled", unsettled: 0.002, ...(STUB !== null ? { stub_backend: STUB } : {}) }))})`;
// The runner a row is stamped with (paid_cell.mjs): wasm-cmd -> --runner (default node); wasm-inguest -> node-jco.
// (wasm_switch.mjs rowRunner: the one definition paid_cell stamps and launch_wave keys cells by)
const runnerOf = (sub) => { const r = resolveSubstrate(sub); return (r && rowRunner(r.kind, r.spec, RUNNER)) ?? ""; };
// --wasm-unenforced goes only to the cells that need it (paid_cell refuses an acknowledgement it has no use for).
const ACKED = new Set(WRES.filter((r) => r.ack).map((r) => r.key));
const cellWasmArgs = (sub) => WASM_ARGS.filter((a) => a !== "--wasm-unenforced" || ACKED.has(sub));
// Resume key: canonical id (an alias and its <lang>-wasm-actuator name are the same cell) + runner + model + seed.
const cellKey = (sub, runner, model, seed) => `${canonicalSubstrate(sub)}|${runner || ""}|${model}|${seed}`;

const RUNS = resolve(OUT, "runs.jsonl");
const PLAN_ONLY = process.argv.includes("--plan-only");
if (!PLAN_ONLY) mkdirSync(OUT, { recursive: true });   // --plan-only creates nothing (H6)
const LOCK = resolve(OUT, ".paid_schelling.lock");
const LOCK_TEXT = JSON.stringify({ pid: process.pid, host: hostname(), started: new Date().toISOString(), stub: STUB }) + "\n";
// Fallback charge record when runs.jsonl cannot be appended (a sibling of --out, so a broken --out does not take it too).
const FALLBACK = `${OUT}.charges-fallback.jsonl`;

// Pool state (declared before the lock and the exit/signal handlers, which read it).
// actual: reported cost of finished cells; charged: U of live cells without a usable result + reported unsettled;
// inflight: U of running cells; prior: spend already recorded in --out (live pools; set after the lock, see RESUME).
let actual = 0, charged = 0, inflight = 0, prior = 0, ran = 0, active = 0, i = 0, stopped = false, finished = false;
let writeFailed = false, shuttingDown = false, LOCK_HELD = false, cells = [];
const running = new Set();   // { ch, finalize } of every running cell
const committed = () => prior + actual + charged;
const say = (m) => { try { console.log(m); } catch {} };     // logging must never abort the accounting (EPIPE)
const warn = (m) => { try { console.error(m); } catch {} };
// Shutdown (synchronous, idempotent): SIGKILL every running child and book each as charged (row + charge) BEFORE the
// lock is released. Reached from a signal, an uncaught exception / unhandled rejection, and the exit handler.
function shutdown(reason) {
  if (shuttingDown) return;
  shuttingDown = true; stopped = true;
  if (running.size) warn(`paid_schelling: ${reason}: killing ${running.size} running cell(s); each is charged its upper bound`);
  for (const e of [...running]) { try { if (e.ch) e.ch.kill("SIGKILL"); } catch {} try { e.finalize("interrupted", null, reason); } catch {} }
}
function releaseLock() {
  if (!LOCK_HELD) return;
  LOCK_HELD = false;
  try { if (readFileSync(LOCK, "utf8") === LOCK_TEXT) rmSync(LOCK, { force: true }); } catch {}
}
function abort(reason, code) {   // shutdown, summary, exit; a failed append makes the exit code 1
  shutdown(reason);
  if (!finished) { finished = true; finish(); }
  releaseLock();
  process.exit(writeFailed ? 1 : code);
}
process.on("exit", () => { shutdown("pool exiting"); releaseLock(); });
const SIGNAL_EXIT = { SIGINT: 130, SIGTERM: 143, SIGHUP: 129, SIGQUIT: 131 };
for (const sig of Object.keys(SIGNAL_EXIT)) process.on(sig, () => abort(sig, SIGNAL_EXIT[sig]));
for (const ev of ["uncaughtException", "unhandledRejection"]) process.on(ev, (e) => {
  warn(`paid_schelling: ${ev}: ${(e && e.stack) || e}`);
  abort(`${ev}: ${String((e && e.message) || e).slice(0, 80)}`, 1);
});

// A6: one pool per --out (O_EXCL lock; removed on exit; a stale lock is never auto-removed, see the header). Taken
// BEFORE runs.jsonl is read (resume set, stub/live check), so two pools can never both plan from the same rows.
if (!PLAN_ONLY) try { const fd = openSync(LOCK, "wx"); writeSync(fd, LOCK_TEXT); closeSync(fd); LOCK_HELD = true; }
catch (e) {
  if (!e || e.code !== "EEXIST") refuse(`cannot create ${LOCK}: ${e && e.message}`);
  let held = null; try { held = JSON.parse(readFileSync(LOCK, "utf8")); } catch {}
  let alive = "unknown";
  if (held && held.host === hostname() && Number.isInteger(held.pid)) {
    try { process.kill(held.pid, 0); alive = "alive"; } catch (err) { alive = err && err.code === "EPERM" ? "alive" : "not running"; }
  }
  refuse(`${LOCK} exists (${held ? `pid ${held.pid} on ${held.host}, started ${held.started}` : "unreadable"}; that pid is ${alive} on this host). `
    + `Another pool may be writing this --out. If none is (a stale lock from a SIGKILLed pool), delete the lock file by hand.`);
}
const done = new Set();
// Resume: a cell counts as DONE only if it succeeded AND actually made LLM decisions (accepted>0) AND is not a stub row.
// Errored cells AND contaminated cells (0 accepted — e.g. the gpt-5-nano max_tokens bug, or an egress
// outage where every call fell back to the rule) are RE-RUN, not skipped.
// Known-zero exception (--known-zero; operator decision 2026-10-06, option (a)): for a declared model on this pool's
// seam, a row with no error, no stub_backend, seam == --seam and llm_calls > 0 (at least one call was ANSWERED: the
// ledger counts answered calls only, so a cell cut short after one answer also qualifies, as with accepted > 0) is DONE
// even at accepted 0 (jev-1.13 on zi scores 0 accepted, format_ok 0: report #16). Every other 0-accepted row re-runs.
// This is the single statement of the rule; launch_wave.mjs only passes the declared pairs.
const knownZeroDone = (r) => KNOWN_ZERO.has(r.model) && r.seam === SEAM && Number.isFinite(r.llm_calls) && r.llm_calls > 0;
let stubRows = 0, liveRows = 0;
const kzKeys = new Set();   // cells done ONLY by the known-zero rule (for the header and --plan-only)
if (existsSync(RUNS)) for (const l of readFileSync(RUNS, "utf8").split(/\n/)) {
  if (!l.trim()) continue;
  try {
    const r = JSON.parse(l);
    if (r.stub_backend) stubRows++;
    else liveRows++;
    if (r.error || r.stub_backend) continue;
    const key = cellKey(r.substrate, r.runner, r.model, r.seed);
    if ((r.accepted || 0) > 0) { done.add(key); kzKeys.delete(key); }
    else if (knownZeroDone(r) && !done.has(key)) { done.add(key); kzKeys.add(key); }
  } catch {}
}
const kzDone = kzKeys.size;
const KZ_LIST = [...KNOWN_ZERO].map((model) => ({ model, seam: SEAM }));
const KZ_NOTE = KZ_LIST.length ? `${KZ_LIST.map((p) => `${p.model} on ${p.seam}`).join(", ")} (done = no error, not stub, llm_calls > 0, `
  + `even at 0 accepted; ${kzDone} cell(s) counted done by this rule)` : "none";
if (STUB === null && stubRows) refuse(`${RUNS} holds ${stubRows} stub row(s); a live run needs a clean --out`);
if (STUB !== null && liveRows) refuse(`${RUNS} holds ${liveRows} live row(s); a stub pool needs its own --out`);
// RESUME (1(a)): prior charges in --out (runs.jsonl + the charges-fallback file) count toward --cap in a live pool.
const PRIOR = priorSpend(OUT);
if (STUB === null) prior = PRIOR.total;

// Live: every model needs a finite per-cell upper bound U (refused before any cell otherwise). Stub: U = 0.
const UPPER = {};
for (const m of MODELS) {
  if (STUB !== null) { UPPER[m] = 0; continue; }
  const per = maxCallReserveUSD(BATTERY_MODELS.find((x) => x.key === m), MAX_BODY_BYTES);
  if (!(Number.isFinite(per) && per > 0)) refuse(`no finite spend upper bound for model ${m} (unknown model or missing price)`);
  UPPER[m] = PERCELL * per;
}

for (const s of SUBS) for (const m of MODELS) for (let seed = 0; seed < SEEDS; seed++)
  if (STUB !== null || !done.has(cellKey(s, runnerOf(s), m, seed))) cells.push({ s, m, seed });
// Optional seeded shuffle: if the global cap binds mid-run, an UNBIASED uniform subsample remains
// (nested sub×model×seed order would otherwise drop whole trailing substrates/seeds). Deterministic.
if (process.argv.includes("--shuffle")) {
  let x = 0x9e3779b9 >>> 0;                       // mulberry32-style deterministic PRNG (fixed seed)
  const rnd = () => { x |= 0; x = (x + 0x6d2b79f5) | 0; let t = Math.imul(x ^ (x >>> 15), 1 | x); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  for (let k = cells.length - 1; k > 0; k--) { const j = Math.floor(rnd() * (k + 1)); [cells[k], cells[j]] = [cells[j], cells[k]]; }
}

// --plan-only: print the resolved plan (substrates, per-model bound, cells) as one JSON line and exit; spawns nothing.
if (PLAN_ONLY) {
  // exit only once the line is flushed: process.exit right after a large write to a pipe truncates it (macOS pipes are
  // asynchronous in Node), and launch_wave.mjs parses this line for pools of 1,600 cells.
  await new Promise((res) => process.stdout.write(JSON.stringify({ substrates: SUBS, stub: STUB, upper_bound_usd: UPPER,
    max_body_bytes: MAX_BODY_BYTES, cells, prior_usd: STUB === null ? +prior.toFixed(8) : 0, cap_usd: CAP,
    metadata: METADATA && STUB === null, known_zero: KZ_LIST, known_zero_done: kzDone,
    wasm: { mode: WASM.mode, source: WASM.source, runner: RUNNER, unenforced_ack: [...ACKED] } }) + "\n", res));
  process.exit(0);
}
// A live pool whose --out already holds charges >= --cap would only ever halt: refuse it before any cell (and say why).
if (STUB === null && prior >= CAP)
  refuse(`prior charges recorded for ${OUT} (${fmtSpend(PRIOR)}) already reach --cap $${CAP}; they count toward the cap on `
    + `resume. Raise --cap only within the operator's budget line.`);

console.log(`paid-schelling: ${cells.length} cells to run (${SUBS.length} subs × ${MODELS.length} models × ${SEEDS} seeds), `
  + `concurrency=${CONC} percell=${PERCELL} cap=$${CAP}  out=${OUT}` + (STUB !== null ? `  STUB=${STUB} (zero-spend)` : "")
  + `  cell-timeout=${CELL_TIMEOUT_MS / 1000}s node ${process.version} ${NODE_FLAGS.join(" ") || "(maglev on)"}`);
console.log(`  known-zero (model, seam) pairs: ${KZ_NOTE}`);
if (STUB === null) {
  console.log(`  pool-level cap (list-price USD): per-cell upper bound U = percell x maxCallReserveUSD(model, ${MAX_BODY_BYTES} B): `
    + MODELS.map((m) => `${m} $${UPPER[m].toFixed(6)}`).join(", "));
  console.log(`  prior charges in --out (counted toward --cap): ${fmtSpend(PRIOR)}; remaining under the cap $${(CAP - prior).toFixed(4)}`);
  // A wave-level spend reconciliation (prior_spend.mjs) is REPORTED, never applied to this pool's prior: the full
  // recorded figure above counts here (conservative when run alone); under launch_wave, --cap already carries the
  // reconciled wave remainder (--cap = this pool's full prior + cap - reconciled wave total).
  const WR = findWaveReconciliation(OUT);
  if (WR) console.log(`  wave ${WR.w ? fmtRecon(WR.w, { scope: "covered pools only" }) : `spend reconciliation: ${WR.note}`} — NOT applied to this pool's prior `
    + `(the full figure counts here; launch_wave's --cap carries the reconciled wave remainder)`);
}

// M2 (@security backlog, 2026-11-19): each row is written whole and fsynced before persist() returns, so a pool or OS crash
// cannot drop a charged row that dispatch has already counted. When the call creates the file, its directory is fsynced
// too, so the new entry survives. Limits: on darwin, fsync does not issue F_FULLFSYNC, so a power loss can still drop a
// row (reconcile_spend.mjs remains the backstop); and if fsync or close fails after a full write, the row can be in both
// runs.jsonl and the fallback file, which overcounts toward --cap on resume (the safe side). One fsync per cell row, not
// per model call, so its cost is negligible.
function appendDurable(path, line) {
  const created = !existsSync(path);
  const fd = openSync(path, "a");
  try {
    const buf = Buffer.from(line, "utf8");
    for (let off = 0; off < buf.length; ) off += writeSync(fd, buf, off, buf.length - off);
    fsyncSync(fd);
  } finally { closeSync(fd); }
  if (created && process.platform !== "win32") { const dfd = openSync(dirname(path), "r"); try { fsyncSync(dfd); } finally { closeSync(dfd); } }
}

// A5: a failed append must not crash the pool (orphaning running children uncharged): the charge stays booked in memory,
// the row goes to stderr AND to the fallback file next to --out, dispatch halts, and the pool exits 1.
function persist(rec) {
  try { appendDurable(RUNS, JSON.stringify(rec) + "\n"); }
  catch (e) {
    writeFailed = true;
    warn(`paid_schelling: runs.jsonl append FAILED (${e && e.message}); row: ${JSON.stringify(rec)}`);
    try { appendDurable(FALLBACK, JSON.stringify({ ...rec, runs_jsonl_write_error: String(e && e.message) }) + "\n");
          warn(`paid_schelling: row written to ${FALLBACK}`); }
    catch (e2) { warn(`paid_schelling: fallback ${FALLBACK} also failed (${e2 && e2.message}); the stderr line above is the only record`); }
    halt("a row could not be appended to runs.jsonl", "RUNS.JSONL WRITE FAILED");
  }
}

function runCell(cell, U) {
  return new Promise((res) => {
    const args = ["experiments/battery/paid_cell.mjs", "--substrate", cell.s, "--model", cell.m,
      "--seed", String(cell.seed), "--ticks", String(TICKS), "--percell", String(PERCELL),
      // live: the child's own ledger is capped at its pool reservation U and bounded per call; stub: unchanged
      ...(STUB === null ? ["--live", "--cap", String(U), "--max-body-bytes", String(MAX_BODY_BYTES)] : ["--cap", String(CAP)]),
      "--prompt-mode", PROMPT_MODE, "--seam", SEAM, ...(CAPTURE ? ["--capture"] : []), ...(CONTENTLESS ? ["--contentless"] : []),
      ...(METADATA && STUB === null ? ["--metadata"] : []),
      ...(RUNNER ? ["--runner", RUNNER] : []), ...cellWasmArgs(cell.s)];
    const argv = TEST_CHILD !== null && TEST_CHILD !== "spawn-error" ? ["-e", testChildSrc(cell)] : args;
    const bin = TEST_CHILD === "spawn-error" ? resolve(HERE, ".no-such-executable") : process.execPath;
    let out = "", killed = false, settled = false, timer = null, ch = null;
    const entry = { ch: null, finalize: null };
    // how: "exit" (the child closed) | "killed" (watchdog) | "spawn-error" | "interrupted" (pool shutdown; signal = reason)
    const finalize = (how, code, signal, detail) => {
      if (settled) return;
      settled = true; clearTimeout(timer); running.delete(entry);
      let rec = null;
      if (how === "exit") {
        const line = out.trim().split(/\n/).filter(Boolean).pop();
        try { rec = JSON.parse(line); } catch {}
        const okNum = (v) => typeof v === "number" && Number.isFinite(v) && v >= 0;
        // usable only if its spend is reported: cost, and (live) the unsettled reservations (B1)
        if (!rec || typeof rec !== "object" || !okNum(rec.cost) || (STUB === null && !okNum(rec.unsettled))) rec = null;
      }
      let charge = 0;
      if (rec) { if (STUB === null) charge = rec.unsettled; }   // B1: attempted-but-failed calls may have been billed
      else {
        const error = how === "killed" ? `watchdog: killed after ${CELL_TIMEOUT_MS / 1000}s (no result)`
          : how === "spawn-error" ? `spawn error: ${detail} (no result)`
          : how === "interrupted" ? `pool interrupted (${signal}); cell killed (no result)`
          : `no result (exit ${code}${signal ? " " + signal : ""})`;
        rec = { substrate: cell.s, model: cell.m, seed: cell.seed, error, cost: 0 };
        if (STUB !== null) rec.stub_backend = STUB;
        else {   // live: spend unobserved; charge the cell's upper bound against the pool cap
          charge = U;
          Object.assign(rec, { cost_status: "unknown", charged_upper_bound: +U.toFixed(8),
            charge_basis: { percell: PERCELL, max_call_reserve_usd: +(U / PERCELL).toFixed(10), max_body_bytes: MAX_BODY_BYTES } });
        }
      }
      actual += rec.cost || 0; charged += charge; ran++;   // booked BEFORE the reservation is released (res -> pump)
      persist(rec);
      say(`  [${ran}/${cells.length}] ${cell.s}/${cell.m}/s${cell.seed}: metric=${rec.metric} `
        + `llm=${rec.llm_calls} $${(rec.cost||0).toFixed(5)}${charge ? ` charged $${charge.toFixed(5)}` : ""} | total $${committed().toFixed(4)}`
        + `${rec.error ? " ERR:"+rec.error : ""}`);
      res();
    };
    entry.finalize = finalize;
    running.add(entry);
    try { ch = spawn(bin, [...NODE_FLAGS, ...argv], { cwd: resolve(HERE, "..", ".."), encoding: "utf8", env: CHILD_ENV }); }
    catch (e) { finalize("spawn-error", null, null, String((e && e.code) || e)); return; }
    entry.ch = ch;
    // The watchdog lives in this (idle) parent: a deadlocked child cannot block it.
    timer = setTimeout(() => { killed = true; try { ch.kill("SIGKILL"); } catch {} }, CELL_TIMEOUT_MS);
    ch.stdout.on("data", (d) => { out += d; });
    ch.stderr.on("data", () => {});
    ch.on("error", (e) => { try { ch.kill("SIGKILL"); } catch {} finalize("spawn-error", null, null, String((e && e.code) || e)); });
    ch.on("close", (code, signal) => finalize(killed ? "killed" : "exit", code, signal));
  });
}

function halt(why, label = `GLOBAL CAP $${CAP}`) {
  if (!stopped) { stopped = true; say(`\n*** ${label}: ${why} — dispatch halted ***`); }
}
function pump() {
  while (!stopped && i < cells.length && active < CONC) {
    const cell = cells[i], U = UPPER[cell.m];
    if (STUB !== null) { if (committed() >= CAP) { halt("reached"); break; } }
    else if (committed() >= CAP || committed() + inflight + U > CAP) {
      if (active > 0) break;   // wait: running cells release their reservation when they end
      halt(`prior $${prior.toFixed(4)} + actual $${actual.toFixed(4)} + charged $${charged.toFixed(4)} + next cell's bound $${U.toFixed(4)} exceeds it`);
      break;
    }
    i++; active++; inflight += U;
    runCell(cell, U).then(() => { active--; inflight -= U; pump(); });
  }
  if (active === 0 && !finished) { finished = true; finish(); }
}
function finish() {
  say(`\nDONE: ran ${ran} cells, total spend $${actual.toFixed(4)} actual + $${charged.toFixed(4)} charged (upper bounds + unsettled) `
    + `this invocation${prior ? ` + $${prior.toFixed(4)} prior in --out` : ""} = $${committed().toFixed(4)} (cap $${CAP})`
    + `${stopped ? `; ${cells.length - i} cell(s) not launched` : ""}.  runs.jsonl -> ${RUNS}`);
  if (writeFailed) { warn(`paid_schelling: runs.jsonl could not be written for some cells (rows on stderr and in ${FALLBACK})`); process.exitCode = 1; }
}
// Test-only: BATTERY_PAID_TEST_POOL_THROW=<ms> throws an uncaught error in the pool after <ms> (the shutdown path).
if (process.env.BATTERY_PAID_TEST_POOL_THROW) {
  const ms = Number(process.env.BATTERY_PAID_TEST_POOL_THROW);
  if (!(Number.isInteger(ms) && ms >= 0)) refuse("BATTERY_PAID_TEST_POOL_THROW must be a non-negative integer (ms)");
  setTimeout(() => { throw new Error("test hook: forced pool throw"); }, ms);
}
pump();
