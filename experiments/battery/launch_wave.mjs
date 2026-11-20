// experiments/battery/launch_wave.mjs — launch a paid battery WAVE from a checked-in manifest, behind P0-SEC preflight
// gates (battery-wave-launch step 1(c), 2026-10-02; tmp/by-week/2026-W40/battery-wave-launch.plan.md).
//
// Reader: the operator launching the wave, and @security re-checking the gates. Builds the wave's cell list from the
// manifest (default experiments/battery/waves/lean-2026-10.json), asserts its size (expected_cells), and runs it as
// paid_schelling.mjs pools: ONE --out PER (part, block) under out_root/<part>/<block>, run ONE AT A TIME, each with
// the wave's --concurrency. Why that structure:
//   - paid_schelling.mjs runs one seam/regime per invocation and holds one lock per --out, and its resume key
//     (substrate|runner|model|seed) has no block field, so a block needs its own --out;
//   - pools run sequentially, so the global concurrency is exactly --concurrency (default 16; never two pools at once);
//   - the SHARED wave cap is exact: before each pool the launcher sums the spend already recorded in every pool's --out
//     (prior_spend.mjs: cost + charged_upper_bound + unsettled, runs.jsonl + charges-fallback), and passes
//     --cap = (that pool's prior) + (wave cap - wave total). paid_schelling counts its own prior toward --cap (step
//     1(a)), so after the pool: wave total <= wave cap. When nothing remains, the wave stops.
//   - resume = re-run the same command: each pool skips its done cells and every prior charge still counts.
//   - spend reconciliation (prior_spend.mjs; reconcile_spend.mjs writes it): a valid <out_root>/spend-reconciliation.jsonl
//     record replaces the charges of the rows it covers by its provider-observed upper bound in the WAVE total; the
//     pool's --cap is then (pool's full prior) + (cap - reconciled wave total). --plan prints the counted spend.
//   POOL ORDER (H2): manifest parts[] in order, and within a part its blocks[] in order. For lean-2026-10: main/
//   schelling-contentless, main/schelling-informed, main/sugarscape-contentless, main/sugarscape-informed, main/zi-informed,
//   r1min/sugarscape-informed, r1min/zi-informed. If the wave cap binds, the LATER pools are starved first: main/zi-informed
//   and then the whole r1min part (gpt-5-nano) lose cells before any earlier pool does. Inside a pool, --shuffle keeps
//   the cells that did run an unbiased subsample. --plan prints this order.
//   RE-CERTIFICATION (H1): editing native_augmented_host.mjs, env_safety.mjs (it imports it), or any path a G2
//   certification report records (artifacts, host/runner/shim files, buildInfo.sources) or a G3 probe exercises
//   (manifest gates.g3_deny_probes[].paths) fails G2/G3 until the G-STD reports are regenerated and the deny probes
//   re-run on a clean checkout of the launch commit. Editing paid_schelling/paid_cell/launch_wave alone does not.
//
//   KNOWN-ZERO PAIRS (resume-known-zero, operator decision 2026-10-06, option (a)): optional manifest field
//     "known_zero": [{ "model": "<BATTERY_MODELS key>", "seam": "<seam>", "evidence": "<where the 0 is documented>" }]
//   declares (model, seam) pairs that genuinely score 0 accepted (jev-1.13 on zi: report #16). paid_schelling's resume
//   treats a 0-accepted row as contamination and re-runs it, except for a declared pair (the rule itself is stated once,
//   in paid_schelling.mjs "Known-zero exception"). Validated strictly, fail closed (refused before
//   any mode runs): an array of objects with exactly the keys model, seam, evidence (no others); model a known battery
//   model; seam one of the ACCURACY_KIND seams; evidence a non-empty string; no duplicate pair; and every pair must
//   match at least one pool (a model of a part that runs a block of that seam). Each pool whose seam has declared pairs
//   gets `--known-zero <its models among them>`; the --plan-only cross-check requires paid_schelling to echo exactly that
//   set, and the run manifest records the pairs and each pool's list. The field is in the manifest, so it is hashed
//   (manifest_sha256) into every run manifest and, live, must be committed (S3). Absent = no pair (prior behaviour).
//
//   MODEL-SUBSTRATE WASM SWITCH (wasm_switch.mjs; operator decisions of 2026-11-19): optional manifest fields
//     "wasm": "on" | "off" | "mixed"     and     "wasm_unenforced_ack": true | false
//   and the launcher option --wasm on|off. Resolution: --wasm > manifest "wasm" > BA_WASM > the projected
//   .agentteams/sandbox-state.json > unset (unset = the wave exactly as before). Under on every substrate must be
//   wasm-cmd on wasmtime (runner_cmd) or, with "wasm_unenforced_ack": true, an acknowledged in-guest arm; a native key
//   refuses. Under mixed (manifest only) native arms run natively and every WASM arm must be enforced or acknowledged;
//   it is the only way a wave with native arms runs under a projected on. A manifest "off" or BA_WASM=off never lowers a
//   projected on, and --wasm off against it refuses too (wasm-relaxation-unavailable: lowering will need a one-shot
//   operator-signed decision, not yet implemented). A "mixed" manifest must be committed (C5). Checked in buildWave
//   (every mode, --plan included), forwarded to every pool (--wasm, --wasm-source manifest|cli, --wasm-manifest,
//   --wasm-unenforced) and re-checked there and in every cell, recorded in the run manifest ("wasm"), and checked on every
//   dry-run row (wasm_sandbox, wasm_enforced, wasm_runner, wasm_unenforced_ack).
//
// Modes (exactly one):
//   --plan                 print the cell list summary and pools; no gates, no runs.
//   --gates-only           run the preflight gates, print PASS/FAIL per gate, exit 0 iff all pass. Nothing runs.
//   --dry-run [--sample N] gates (reported, not blocking; G6 is stubbed when --credit-limit-confirmed is absent), then
//                          paid_schelling --plan-only for every pool at FULL size (the dispatch args reproduce the
//                          manifest's cell list exactly), then the wave in STUB mode (--stub last; zero spend: no
//                          backend, no key, no network) with seeds 0..N-1 per substrate x block x model (default: all
//                          seeds), into a temp --out-root (never the live out_root). Each row is checked: no error,
//                          substrate_kind, runner, prompt_regime, accuracy_source/accuracy_basis == the run manifest.
//   --live                 the paid wave. Refused unless EVERY gate passes. Filters (--blocks, --substrates,
//                          --sample, --stub) are refused in live mode: the live wave is exactly the manifest.
// Options: --manifest <path>  --cap <USD> (default manifest cap_usd)  --concurrency <n> (default manifest)
//          --credit-limit-confirmed <USD>  --usage-watchdog  --ledger <path>  --deny-probe <path> (overrides the first G3 evidence path)
//          --deny-probe-cmd <path> (the second)  --out-root <dir>  --blocks a,b  --substrates a,b (dry-run only)
//          --wasm on|off (the model-substrate WASM switch; see above)
//
// PREFLIGHT GATES (each prints PASS/FAIL; --live refuses unless all PASS):
//   G1 git: no tracked change; no untracked file under experiments/battery, wasm or ports; HEAD == origin/main (the
//      LOCAL ref: the launcher does not fetch, so "origin/main" is as of the last fetch). HEAD is recorded.
//   G2 certification: per wave substrate, its G-STD report(s) under Projects/LLMWorkflowReliabilityABM/data/ (wasm-cmd:
//      the --runner wasmtime report; in-guest: inguest-vs-native/<x>.json; natives: the reports whose native leg is
//      that substrate, plus python-askline/certification.json) all PASS with 0 mismatches/errors, were taken on a clean
//      tree at a commit that is an ancestor of HEAD, and: every recorded artifact sha256 equals the file on disk
//      (natives: the native-leg binaries/scripts only); every recorded host/runner/engine/WASI-shim file sha256 equals
//      the file on disk; no certified source path (buildInfo.sources; natives: ports/<lang>; python-askline: models,
//      augment, baseagent) changed from the report's commit to HEAD or to the working tree. A native binary is
//      "built from HEAD" only in this sense: its sha equals a certified binary whose port sources are unchanged
//      (assumes a reproducible build; the gate never builds).
//   G3 deny probe: each evidence file (manifest gates.g3_deny_probes; paths configurable) exists, its header names a
//      tested commit (the first 40-hex sha in a '#' line, else a short sha after "at"/"commit"; resolved by git),
//      every pass pattern matches, no line starts with FAIL, and the
//      paths that probe exercises are identical between that commit and HEAD (and the working tree). Edits to
//      paid_schelling/paid_cell/launch_wave alone do not force a re-probe; the per-probe path list is in the manifest.
//   G4 environment (F1): no variable whose NAME matches openrouter or api[_-]key, no BATTERY_ALLOW_ENV_KEY (names only;
//      no value is read); live: no BATTERY_STUB_BACKEND. paid_cell reads the key from .env itself; the launcher never does.
//   G5 ledger: a row matching gates.g5_ledger.row_match in the shared spend ledger, status announced or running; the
//      concurrency of OTHER rows marked running + ours <= global_concurrency_limit (an unparseable concurrency on a
//      running row fails). A session that starts AFTER the gate is not seen: the ledger is a convention.
//   G6 spend backstop, one of:
//      (a) --credit-limit-confirmed <USD> >= cap: the operator attests a provider-side credit limit on the key
//          (recorded in the run manifest, not verified here);
//      (b) --usage-watchdog: the automated backstop usage_watchdog.mjs (Jim, 2026-10-10). G6 checks that its child can
//          read the key's provider-reported usage (--once: one free GET, no spend); live, the launcher spawns it before
//          any pool, waits for it to report "armed", and stops the wave if it exits; it SIGINTs the launcher when the
//          key's usage rises more than the cap above its baseline. The launcher itself still never reads the key.
//      Stubbed in --dry-run when neither is given (and the watchdog's read is skipped in --dry-run: no network).
//   G7 accuracy labels: the run manifest records accuracy_source/accuracy_basis for every substrate x block, computed by
//      substrate_keys.mjs (the definition paid_cell.mjs stamps rows with), equal to the manifest's declared labels.
// The run manifest (out_root/run-manifest-<UTC>.json) records the gates, HEAD, cap, credit-limit attestation, pools and
// accuracy labels. Also printed with the gates (coordinator note, T0): on native and wasm-cmd cells stdout is the ASK
// channel, so a port could print a fake END line; the END parse takes the LAST END line and a row whose port printed
// more than one carries anomaly.end_lines.
// Test-only: BATTERY_WAVE_TEST_NO_SPAWN=1 stops --live after the gates and the run manifest (no pool is spawned).
import { spawn, spawnSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync, mkdirSync, mkdtempSync, openSync, writeSync, closeSync, rmSync } from "node:fs";
import { createHash } from "node:crypto";
import { tmpdir, homedir, hostname } from "node:os";
import { resolve, dirname, join, relative, isAbsolute } from "node:path";
import { fileURLToPath } from "node:url";
import { SUBSTRATES, resolveSubstrate, accuracySource, accuracyBasis } from "./substrate_keys.mjs";
import { BATTERY_MODELS } from "./openrouter_backend.mjs";
import { ACCURACY_KIND } from "../../wasm/demo/decision-accuracy.mjs";
import { priorSpend, fmtSpend, waveSpend as waveSpendOf, fmtRecon } from "./prior_spend.mjs";
import { resolveWasmtime } from "./wasmtime_cmd_runner.mjs";
import { keyNamedVars, scrubEnv, makePosNum } from "./env_safety.mjs";
import { armUsageWatchdog } from "./usage_watchdog_arm.mjs";
import { resolveWasmSwitch, resolveWasmSubstrate, refusalDetailLine, rowRunner, sanitizeText, WASM_LAUNCHER_VALUES,
         WasmSwitchError } from "./wasm_switch.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const argv = process.argv.slice(2);
const has = (k) => argv.includes("--" + k);
const flag = (k, d) => { const i = argv.indexOf("--" + k); return i > -1 ? argv[i + 1] : d; };
const refuse = (msg) => { console.error(`launch_wave: REFUSED — ${msg}`); process.exit(2); };
const say = (m) => { try { console.log(m); } catch {} };

// ---- mode and options -------------------------------------------------------------------------------------------------
const MODES = ["plan", "gates-only", "dry-run", "live"].filter(has);
if (MODES.length !== 1) refuse("give exactly one of --plan | --gates-only | --dry-run | --live");
const MODE = MODES[0], LIVE = MODE === "live", DRY = MODE === "dry-run";
const MANIFEST_PATH = resolve(ROOT, flag("manifest", "experiments/battery/waves/lean-2026-10.json"));
let M;
try { M = JSON.parse(readFileSync(MANIFEST_PATH, "utf8")); } catch (e) { refuse(`cannot read manifest ${MANIFEST_PATH}: ${e.message}`); }
if (M.schema !== "baseagent-battery-wave/v1") refuse(`manifest schema ${JSON.stringify(M.schema)} (want baseagent-battery-wave/v1)`);
if (M.metadata !== undefined && typeof M.metadata !== "boolean") refuse(`manifest "metadata" must be true or false`);
const posNum = makePosNum(flag, refuse);   // env_safety.mjs (shared with paid_schelling.mjs)
const CAP = posNum("cap", M.cap_usd, false);
// S2: a live wave may lower the cap, never raise it above the checked-in manifest's (the operator's budget line).
if (LIVE && CAP > M.cap_usd) refuse(`--cap $${CAP} exceeds the manifest's cap_usd $${M.cap_usd}; change the manifest (reviewed, committed) instead`);
// S1: a live wave writes exactly the manifest's out_root (its resume state and prior charges live there).
if (LIVE && has("out-root") && resolve(ROOT, flag("out-root")) !== resolve(ROOT, M.out_root))
  refuse(`--out-root ${flag("out-root")} != the manifest's out_root ${M.out_root}; a live wave writes only there`);
const CONC = posNum("concurrency", M.concurrency, true);
const SAMPLE = has("sample") ? posNum("sample", 1, true) : null;
const FILTER_BLOCKS = flag("blocks", null), FILTER_SUBS = flag("substrates", null);
const STUB_KIND = flag("stub", "last");
if (LIVE && (SAMPLE !== null || FILTER_BLOCKS || FILTER_SUBS || has("stub")))
  refuse("--sample, --blocks, --substrates and --stub are dry-run options; the live wave is exactly the manifest");
if (!["empty", "last", "hash"].includes(STUB_KIND)) refuse("--stub must be empty|last|hash");
const CREDIT = flag("credit-limit-confirmed", null);
const WATCHDOG = has("usage-watchdog");                            // G6 (b): the automated spend backstop
const WATCHDOG_JS = resolve(HERE, "usage_watchdog.mjs");
// a child's environment: scrubbed (env_safety.mjs), never BATTERY_STUB_BACKEND, and live without the watchdog's test hooks
// (G4 refuses them too). Used for the pools (childEnv) and for the watchdog (watchdogEnv).
const liveChildEnv = () => { const e = scrubEnv(process.env); delete e.BATTERY_STUB_BACKEND;
  if (LIVE) for (const k of Object.keys(e)) if (k.startsWith("BATTERY_WATCHDOG_TEST_")) delete e[k];
  return e; };
const watchdogEnv = liveChildEnv;

// ---- the cell list ----------------------------------------------------------------------------------------------------
const MODEL_KEYS = new Set(BATTERY_MODELS.map((m) => m.key));
const cmdRunner = M.runner_cmd || "wasmtime";
// Model-substrate WASM switch (header). The launcher's own --wasm is on|off only: "mixed" comes from the manifest (Q1).
if (M.wasm_unenforced_ack !== undefined && typeof M.wasm_unenforced_ack !== "boolean") refuse(`manifest "wasm_unenforced_ack" must be true or false`);
const WASM_ACK = M.wasm_unenforced_ack === true;
let WAVE_WASM;
try {
  const cli = flag("wasm", null);
  if (cli !== null && !WASM_LAUNCHER_VALUES.includes(cli)) refuse(`--wasm must be on|off (a wave's "mixed" is declared in its manifest), not ${JSON.stringify(cli)}`);
  WAVE_WASM = resolveWasmSwitch({ cli, manifest: M.wasm });
} catch (e) { if (e instanceof WasmSwitchError) refuse(refusalDetailLine(e)); throw e; }
if (WASM_ACK && !["on", "mixed"].includes(WAVE_WASM.mode)) refuse(`manifest "wasm_unenforced_ack": true needs "wasm" on or mixed (the wave's mode is ${WAVE_WASM.mode})`);
// -> the substrate under the wave's mode (wasm_switch.mjs resolveWasmSubstrate), or refuse; unset: the key's own runner.
const wasmOf = (s) => { try { return resolveWasmSubstrate(s, { mode: WAVE_WASM.mode, source: WAVE_WASM.source, runner: cmdRunner, ack: WASM_ACK }); }
  catch (e) { if (e instanceof WasmSwitchError) refuse(`substrate ${s}: ${refusalDetailLine(e)}`); throw e; } };
// (wasm_switch.mjs rowRunner: the one definition paid_cell stamps and paid_schelling keys resume by)
const runnerOf = (sub) => { const r = resolveSubstrate(sub); return rowRunner(r.kind, r.spec, cmdRunner) ?? ""; };
function buildWave(manifest) {
  const pools = [], cells = [], seen = new Set();
  for (const part of manifest.parts) {
    const subs = manifest.substrate_sets[part.substrates];
    if (!Array.isArray(subs) || !subs.length) refuse(`part ${part.name}: unknown substrate set ${part.substrates}`);
    for (const s of subs) {
      const r = resolveSubstrate(s);
      if (!r || r.alias) refuse(`part ${part.name}: ${s} is not a canonical substrate key`);
      if (r.kind === "wasm-actuator") refuse(`part ${part.name}: ${s} is a retired wasm-actuator substrate`);
      wasmOf(s);   // the model-substrate WASM switch (refuses under on / mixed / a chosen off as wasm_switch.mjs rules)
    }
    for (const m of part.models) if (!MODEL_KEYS.has(m)) refuse(`part ${part.name}: unknown model ${m}`);
    if (!(Number.isInteger(part.seeds) && part.seeds > 0)) refuse(`part ${part.name}: seeds must be a positive integer`);
    for (const b of part.blocks) {
      const blk = manifest.blocks[b];
      if (!blk) refuse(`part ${part.name}: unknown block ${b}`);
      for (const s of subs) { const r = resolveSubstrate(s);
        if (r.spec.seams && !r.spec.seams.includes(blk.seam)) refuse(`${s} does not run seam ${blk.seam}`); }
      const pool = { part: part.name, block: b, seam: blk.seam, contentless: !!blk.contentless, substrates: subs,
                     models: part.models, seeds: part.seeds, out: join(part.name, b), cells: 0 };
      for (const s of subs) for (const m of part.models) for (let seed = 0; seed < part.seeds; seed++) {
        const key = `${b}|${s}|${runnerOf(s)}|${m}|${seed}`;
        if (seen.has(key)) refuse(`duplicate cell ${key}`);
        seen.add(key); cells.push({ part: part.name, block: b, s, m, seed }); pool.cells++;
      }
      if (pools.some((p) => p.out === pool.out)) refuse(`two pools share --out ${pool.out}`);
      pools.push(pool);
    }
  }
  return { pools, cells };
}
const WAVE = buildWave(M);
if (WAVE.cells.length !== M.expected_cells)
  refuse(`the manifest builds ${WAVE.cells.length} cells, expected_cells is ${M.expected_cells}`);
const WAVE_SUBS = [...new Set(WAVE.pools.flatMap((p) => p.substrates))];
// KNOWN-ZERO PAIRS (see the header): validated fail-closed, then each pool gets the declared models for its seam.
function knownZeroPairs(manifest, wave) {
  const kz = manifest.known_zero;
  if (kz === undefined) return [];
  if (!Array.isArray(kz)) refuse(`manifest "known_zero" must be an array of { model, seam, evidence }`);
  const seen = new Set(), FIELDS = ["model", "seam", "evidence"];
  return kz.map((e, k) => {
    const at = `known_zero[${k}]`;
    if (!e || typeof e !== "object" || Array.isArray(e)) refuse(`${at} must be an object { model, seam, evidence }`);
    const extra = Object.keys(e).filter((f) => !FIELDS.includes(f));
    if (extra.length) refuse(`${at}: unknown field(s) ${extra.join(", ")} (allowed: ${FIELDS.join(", ")})`);
    if (typeof e.model !== "string" || !MODEL_KEYS.has(e.model)) refuse(`${at}: unknown model ${JSON.stringify(e.model)}`);
    if (typeof e.seam !== "string" || !Object.hasOwn(ACCURACY_KIND, e.seam)) refuse(`${at}: unknown seam ${JSON.stringify(e.seam)}`);
    if (typeof e.evidence !== "string" || !e.evidence.trim()) refuse(`${at}: "evidence" must be a non-empty string`);
    const key = `${e.model}|${e.seam}`;
    if (seen.has(key)) refuse(`${at}: duplicate pair ${e.model} on ${e.seam}`);
    seen.add(key);
    if (!wave.pools.some((p) => p.seam === e.seam && p.models.includes(e.model)))
      refuse(`${at}: ${e.model} on ${e.seam} matches no pool of this wave`);
    return { model: e.model, seam: e.seam, evidence: e.evidence };
  });
}
const KNOWN_ZERO = knownZeroPairs(M, WAVE);
for (const p of WAVE.pools) p.known_zero = p.models.filter((m) => KNOWN_ZERO.some((e) => e.model === m && e.seam === p.seam));

if (MODE === "plan") {
  say(`wave ${M.wave_id}: ${WAVE.cells.length} cells (asserted == expected_cells ${M.expected_cells}); ${WAVE.pools.length} pools, run one at a time; `
    + `concurrency ${CONC}; cap $${CAP}; ${WAVE_SUBS.length} substrates`);
  say("  pools in run order (parts[] then blocks[]); if the wave cap binds, the LAST pools are starved first:");
  WAVE.pools.forEach((p, k) => say(`  ${String(k + 1).padStart(2)}. ${p.out.padEnd(30)} seam=${p.seam}${p.contentless ? " --contentless" : ""}  ${p.substrates.length} subs x ${p.models.length} models x ${p.seeds} seeds = ${p.cells}`
    + `${p.known_zero.length ? `  known-zero: ${p.known_zero.join(",")}` : ""}`));
  say(`  known-zero (model, seam) pairs: ${KNOWN_ZERO.length ? KNOWN_ZERO.map((e) => `${e.model} on ${e.seam}`).join(", ")
    + " (resume rule: paid_schelling.mjs \"Known-zero exception\")" : "none"}`);
  {   // read-only: the spend a live resume would count (prior_spend.mjs waveSpend, with any spend reconciliation)
    const root = resolve(ROOT, flag("out-root", M.out_root)), w = waveSpendOf(root, WAVE.pools.map((p) => p.out));
    say(`  wave spend counted on resume (${relative(ROOT, root) || root}): $${w.total.toFixed(4)} of cap $${CAP}`
      + `${w.unparsed ? `; ${w.unparsed} UNPARSEABLE line(s): a live resume STOPS` : ""}`);
    say(`  ${fmtRecon(w)}`);
  }
  say(JSON.stringify({ wave_id: M.wave_id, cells: WAVE.cells.length, pools: WAVE.pools.map(({ out, cells, known_zero }) => ({ out, cells, known_zero })),
    substrates: WAVE_SUBS, known_zero: KNOWN_ZERO.map(({ model, seam }) => ({ model, seam })) }));
  process.exit(0);
}

// ---- helpers ----------------------------------------------------------------------------------------------------------
const git = (...a) => spawnSync("git", a, { cwd: ROOT, encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
const gitOut = (...a) => { const r = git(...a); return r.status === 0 ? r.stdout.trim() : null; };
const isAncestor = (c) => git("merge-base", "--is-ancestor", c, "HEAD").status === 0;
// S3: a file a live wave relies on (the manifest, deny-probe evidence) must be tracked and identical to HEAD's copy.
function trackedAtHead(abs) {
  const rel = relative(ROOT, abs);
  if (!rel || rel.startsWith("..") || rel.startsWith("/")) return `${abs} is outside the repository`;
  // ":(literal)": the name is a file name, never a glob (an untracked `waves/*.json` must not match a tracked file)
  if (git("ls-files", "--error-unmatch", "--", `:(literal)${rel}`).status !== 0) return `${rel} is not tracked by git`;
  if (git("diff", "--quiet", "HEAD", "--", `:(literal)${rel}`).status !== 0) return `${rel} differs from HEAD`;
  return null;
}
if (LIVE) {   // S3
  const bad = [MANIFEST_PATH, ...["deny-probe", "deny-probe-cmd"].filter((k) => flag(k, null)).map((k) => resolve(ROOT, flag(k)))]
    .map(trackedAtHead).filter(Boolean);
  if (bad.length) refuse(`a live wave reads only committed inputs: ${bad.join("; ")}`);
}
// pathspecs unchanged between commit and HEAD AND between commit and the working tree (tracked files)
function unchangedSince(commit, paths) {
  if (!paths.length) return { ok: true, changed: [] };
  const a = git("diff", "--name-only", commit, "HEAD", "--", ...paths), b = git("diff", "--name-only", commit, "--", ...paths);
  // C1: a fixed reason in the gate detail (it is written to the run manifest); git's own message goes to stderr only
  if (a.status !== 0 || b.status !== 0) { console.error(`launch_wave: git diff failed: ${(a.stderr || b.stderr).trim()}`);
    return { ok: false, changed: ["git-diff-failed"] }; }
  const changed = [...new Set([...a.stdout.split("\n"), ...b.stdout.split("\n")].filter(Boolean))];
  return { ok: changed.length === 0, changed };
}
const expand = (p) => (p.startsWith("~/") ? join(homedir(), p.slice(2)) : resolve(ROOT, p));
const shaFile = (p) => { try { return createHash("sha256").update(readFileSync(expand(p))).digest("hex"); } catch { return null; } };
const short = (xs, n = 4) => (xs.length > n ? `${xs.slice(0, n).join("; ")}; +${xs.length - n} more` : xs.join("; "));

// ---- G1 ---------------------------------------------------------------------------------------------------------------
function gateG1() {
  const head = gitOut("rev-parse", "HEAD"), upRef = M.gates.g1_upstream_ref || "origin/main";
  const up = gitOut("rev-parse", "--verify", upRef);
  const st = git("status", "--porcelain=v1", "-uall");
  if (!head || st.status !== 0) return { ok: false, detail: "not a git worktree (git rev-parse/status failed)", head };
  const lines = st.stdout.split("\n").filter(Boolean);
  const tracked = lines.filter((l) => !l.startsWith("??") && !l.startsWith("!!")).map((l) => l.slice(3));
  const forb = M.gates.g1_untracked_forbidden || [];
  const untracked = lines.filter((l) => l.startsWith("??")).map((l) => l.slice(3))
    .filter((p) => forb.some((f) => p === f || p.startsWith(f.replace(/\/$/, "") + "/")));
  const why = [];
  if (tracked.length) why.push(`${tracked.length} tracked change(s): ${short(tracked)}`);
  if (untracked.length) why.push(`${untracked.length} untracked file(s) under ${forb.join(", ")}: ${short(untracked)}`);
  if (!up) why.push(`${upRef} does not resolve`);
  else if (up !== head) why.push(`HEAD ${head.slice(0, 12)} != ${upRef} ${up.slice(0, 12)}`);
  return { ok: why.length === 0, head, upstream: up, upstream_ref: upRef,
    detail: why.length ? why.join(" | ") : `clean; HEAD ${head} == ${upRef} (local ref as of the last fetch; not fetched)` };
}

// ---- G2 ---------------------------------------------------------------------------------------------------------------
const DATA = "Projects/LLMWorkflowReliabilityABM/data";
const reportCache = new Map();
const loadReport = (rel) => { if (!reportCache.has(rel)) { let d = null; try { d = JSON.parse(readFileSync(resolve(ROOT, rel), "utf8")); } catch {} reportCache.set(rel, d); } return reportCache.get(rel); };
// every certification report the key table names (for the natives' reverse lookup by config.registry)
const ALL_REPORTS = [...new Set(Object.values(SUBSTRATES).flatMap((s) => !s.certification ? []
  : typeof s.certification === "string" ? [s.certification] : Object.values(s.certification)))];
function artifactEntries(artifacts, nativeOnly) {
  const out = [];
  const walk = (o, underNative) => {
    if (!o || typeof o !== "object") return;
    if (typeof o.path === "string" && typeof o.sha256 === "string") { if (!nativeOnly || underNative) out.push([o.path, o.sha256]); return; }
    for (const [k, v] of Object.entries(o)) {
      if (typeof v === "string" && /^[0-9a-f]{64}$/.test(v) && k.includes("/")) { if (!nativeOnly || underNative) out.push([k, v]); }
      else walk(v, underNative || k === "native");
    }
  };
  walk(artifacts, false);
  return out;
}
function runtimeFiles(prov, nativeOnly) {
  const out = [];
  const h = prov.host;
  if (h && typeof h === "object") { if (typeof h.path === "string") out.push([h.path, h.sha256]); else for (const [k, v] of Object.entries(h)) out.push([k, v]); }
  if (nativeOnly) return out;
  if (prov.runner && prov.runner.path) out.push([prov.runner.path, prov.runner.sha256]);
  if (prov.runner && prov.runner.engine && prov.runner.engine.path) out.push([prov.runner.engine.path, prov.runner.engine.sha256]);
  if (prov.wasiShim && prov.wasiShim.path) out.push([prov.wasiShim.path, prov.wasiShim.sha256]);
  if (prov.wasiShim && prov.wasiShim.plus && prov.wasiShim.plus.path) out.push([prov.wasiShim.plus.path, prov.wasiShim.plus.sha256]);
  return out;
}
function checkReport(rel, { nativeOnly, nativeSources }) {
  const why = [], d = loadReport(rel);
  if (!d) return { ok: false, why: [`${rel}: absent or unparseable`] };
  const p = d.provenance || {}, s = d.summary || {};
  if (!(s.mismatches === 0 && s.errors === 0 && s.pass === s.total && s.total > 0)) why.push(`summary not all-pass (${JSON.stringify(s).slice(0, 100)})`);
  if (s.parityTotal !== undefined && s.parityPass !== s.parityTotal) why.push("parity not all-pass");
  if (s.importSurfaceOk === false) why.push("importSurfaceOk false");
  if (p.dirty !== false) why.push("certified on a dirty tree");
  if (!p.commit || !isAncestor(p.commit)) why.push(`commit ${p.commit} is not an ancestor of HEAD`);
  else {
    const srcs = nativeOnly ? nativeSources : ((p.buildInfo && p.buildInfo.sources) || []);
    const u = unchangedSince(p.commit, srcs);
    if (!u.ok) why.push(`certified sources changed since ${p.commit.slice(0, 7)}: ${short(u.changed)}`);
  }
  const arts = artifactEntries(p.artifacts, nativeOnly);
  if (!nativeOnly && !arts.length) why.push("no artifact sha256 recorded");
  const badA = arts.filter(([f, h]) => shaFile(f) !== h).map(([f]) => `${f}${shaFile(f) ? "" : " (absent)"}`);
  if (badA.length) why.push(`${badA.length} artifact sha256 != report: ${short(badA, 3)}`);
  const badR = runtimeFiles(p, nativeOnly).filter(([f, h]) => shaFile(f) !== h).map(([f]) => f);
  if (badR.length) why.push(`${badR.length} host/runner/shim file(s) changed since certification: ${short(badR, 3)}`);
  if (!nativeOnly && p.runner && p.runner.engine && p.runner.kind === "wasmtime") {
    const w = resolveWasmtime();
    if (!w || shaFile(w) !== p.runner.engine.sha256) {   // C1: no local path in the gate detail; it goes to stderr only
      console.error(`launch_wave: G2: the wasmtime the runner resolves (${w || "none"}) is not the certified engine`);
      why.push(`wasmtime-engine-mismatch: the wasmtime the runner resolves is not the certified engine`);
    }
  }
  return { ok: why.length === 0, why: why.map((w) => `${rel.replace(DATA + "/", "")}: ${w}`), commit: p.commit, artifacts: arts.length };
}
function checkAskline(rel) {
  const why = [], d = loadReport(rel);
  if (!d) return { ok: false, why: [`${rel}: absent or unparseable`] };
  if (d.git_dirty !== false) why.push("certified on a dirty tree");
  const fails = Object.values(d.tally || {}).reduce((a, t) => a + (t.FAIL || 0), 0);
  if (!d.tally || fails) why.push(`tally has ${fails} FAIL`);
  if (shaFile(d.entry) !== d.entry_sha256) why.push(`${d.entry} sha256 != report`);
  if (shaFile("augment/ask_line.py") !== d.transport_sha256) why.push("augment/ask_line.py sha256 != report");
  if (!d.git_head || !isAncestor(d.git_head)) why.push(`git_head ${d.git_head} is not an ancestor of HEAD`);
  else { const u = unchangedSince(d.git_head, ["models", "augment", "baseagent", "experiments/battery/python_askline_registry.mjs"]);
         if (!u.ok) why.push(`certified sources changed since ${d.git_head.slice(0, 7)}: ${short(u.changed)}`); }
  return { ok: why.length === 0, why: why.map((w) => `${rel.replace(DATA + "/", "")}: ${w}`), commit: d.git_head };
}
function certPlan(sub) {
  const r = resolveSubstrate(sub), spec = r.spec;
  if (r.kind === "wasm-cmd") return [{ rel: spec.certification[cmdRunner], opts: { nativeOnly: false } }];
  if (r.kind === "wasm-inguest") return [{ rel: spec.certification, opts: { nativeOnly: false } }];
  if (sub === "python-askline") return [{ rel: spec.certification, askline: true },
    { rel: SUBSTRATES["python-wasm-inguest"].certification, opts: { nativeOnly: true, nativeSources: ["models", "augment", "baseagent"] } }];
  const reps = ALL_REPORTS.filter((rel) => { const d = loadReport(rel); return d && d.config && d.config.registry === sub; });
  return reps.map((rel) => ({ rel, opts: { nativeOnly: true, nativeSources: [`ports/${spec.lang}`] } }));
}
function gateG2() {
  const per = {}, why = [];
  for (const sub of WAVE_SUBS) {
    const plan = certPlan(sub);
    if (!plan.length) { per[sub] = { ok: false, why: ["no certification report names this substrate"] }; why.push(`${sub}: no report`); continue; }
    const res = plan.map((c) => (c.askline ? checkAskline(c.rel) : checkReport(c.rel, c.opts)));
    per[sub] = { ok: res.every((x) => x.ok), reports: plan.map((c) => c.rel), why: res.flatMap((x) => x.why), commits: [...new Set(res.map((x) => x.commit))] };
    if (!per[sub].ok) why.push(sub);
  }
  return { ok: why.length === 0, per, detail: why.length ? `${why.length}/${WAVE_SUBS.length} substrate(s) not certified at HEAD: ${why.join(", ")}`
    : `${WAVE_SUBS.length}/${WAVE_SUBS.length} substrates: artifacts, runtime files and certified sources match their reports` };
}

// ---- G3 ---------------------------------------------------------------------------------------------------------------
function gateG3() {
  const entries = (M.gates.g3_deny_probes || []).map((e) => ({ ...e }));
  if (flag("deny-probe", null) && entries[0]) entries[0].path = flag("deny-probe");
  if (flag("deny-probe-cmd", null) && entries[1]) entries[1].path = flag("deny-probe-cmd");
  const per = [], why = [];
  for (const e of entries) {
    const abs = resolve(ROOT, e.path), r = { path: e.path, required: !!e.required, covers: e.covers };
    if (!existsSync(abs)) { r.ok = !e.required; r.status = e.required ? "FAIL: absent" : "SKIP: absent (optional)"; per.push(r); if (e.required) why.push(`${e.path} absent`); continue; }
    const text = readFileSync(abs, "utf8"), lines = text.split("\n"), w = [];
    const hdrText = lines.filter((l) => l.startsWith("#")).join("\n");
    const hdr = hdrText.match(/\b[0-9a-f]{40}\b/) || hdrText.match(/\b(?:at|commit:?)\s+([0-9a-f]{7,39})\b/);
    r.tested_commit = hdr ? gitOut("rev-parse", "--verify", "--quiet", `${hdr[1] || hdr[0]}^{commit}`) : null;
    const relE = relative(ROOT, abs);
    r.evidence_commit = (!relE.startsWith("..") && gitOut("log", "-1", "--format=%H", "--", relE)) || "(uncommitted)";
    if (!r.tested_commit) w.push("no tested commit in the header");
    if (LIVE) {   // S3: live evidence must be committed and unmodified
      if (r.evidence_commit === "(uncommitted)") w.push("the evidence file is not committed");
      else { const t = trackedAtHead(abs); if (t) w.push(t); }
    }
    for (const pat of e.pass_patterns || []) if (!new RegExp(pat, "m").test(text)) w.push(`pass pattern /${pat}/ not found`);
    if (lines.some((l) => /^\s*FAIL\b/.test(l))) w.push("a FAIL line");
    if (r.tested_commit) {
      if (!isAncestor(r.tested_commit)) w.push(`tested commit ${r.tested_commit.slice(0, 7)} is not an ancestor of HEAD`);
      else { const u = unchangedSince(r.tested_commit, e.paths || []);
             if (!u.ok) w.push(`probe-exercised paths changed since ${r.tested_commit.slice(0, 7)}: ${short(u.changed)}`); }
    }
    r.ok = w.length === 0 || !e.required;
    r.status = w.length ? `${e.required ? "FAIL" : "WARN (optional)"}: ${w.join("; ")}` : `PASS (tested at ${r.tested_commit.slice(0, 7)}; exercised paths == HEAD)`;
    if (w.length && e.required) why.push(e.path.split("/").slice(-2).join("/"));
    per.push(r);
  }
  return { ok: why.length === 0 && per.some((x) => x.required), per,
    detail: why.length ? `re-probe needed: ${why.join(", ")}` : "every required deny probe was run at a commit whose exercised paths equal HEAD's" };
}

// ---- G4 ---------------------------------------------------------------------------------------------------------------
function gateG4() {
  const names = Object.keys(process.env);
  const bad = [...keyNamedVars(process.env), ...names.filter((k) => k === "BATTERY_ALLOW_ENV_KEY")];
  if (LIVE && process.env.BATTERY_STUB_BACKEND !== undefined) bad.push("BATTERY_STUB_BACKEND");
  // the usage watchdog's test hooks would feed it a fake usage: never in a live launch
  if (LIVE) bad.push(...names.filter((k) => k.startsWith("BATTERY_WATCHDOG_TEST_")));
  return { ok: bad.length === 0, detail: bad.length ? `unset: ${bad.join(", ")} (names only; no value read)` : "no key-named variable in the launcher's environment (names checked; values never read)" };
}

// ---- G5 ---------------------------------------------------------------------------------------------------------------
function gateG5() {
  const cfg = M.gates.g5_ledger, path = resolve(ROOT, flag("ledger", cfg.path));
  if (!existsSync(path)) return { ok: false, detail: `ledger ${relative(ROOT, path)} absent` };
  const rows = readFileSync(path, "utf8").split("\n").filter((l) => /^\|/.test(l.trim()))
    .map((l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
  const head = rows.find((r) => r.some((c) => /^concurrency$/i.test(c)) && r.some((c) => /^status$/i.test(c)));
  if (!head) return { ok: false, detail: "ledger table header (concurrency, status) not found" };
  const ci = head.findIndex((c) => /^concurrency$/i.test(c)), si = head.findIndex((c) => /^status$/i.test(c));
  const body = rows.filter((r) => r !== head && !r.every((c) => /^[-: ]*$/.test(c)));
  const match = new RegExp(cfg.row_match, "i");
  const ours = body.filter((r) => r.some((c) => match.test(c)));
  const okStatus = new RegExp(`\\b(${(cfg.ok_status || ["announced", "running"]).join("|")})\\b`, "i");
  const why = [];
  if (!ours.length) why.push(`no row matching /${cfg.row_match}/`);
  else if (!ours.some((r) => okStatus.test(r[si] || "") && !/\bdone\b/i.test(r[si] || ""))) why.push(`our row's status is not ${cfg.ok_status.join("/")} (${ours.map((r) => r[si]).join(" | ")})`);
  let others = 0;
  for (const r of body) {
    if (ours.includes(r) || !/\brunning\b/i.test(r[si] || "") || /\bdone\b/i.test(r[si] || "")) continue;
    const n = (r[ci] || "").match(/\d+/);
    if (!n) why.push(`a running row has no numeric concurrency (${(r[ci] || "").slice(0, 20)})`); else others += +n[0];
  }
  const lim = M.global_concurrency_limit;
  if (others + CONC > lim) why.push(`other running ${others} + ours ${CONC} > ${lim}`);
  return { ok: why.length === 0, ledger: relative(ROOT, path), row: ours.map((r) => r.join(" | ")), others_running: others,
    detail: why.length ? why.join(" | ") : `row found (${ours.map((r) => r[si]).join("; ").slice(0, 60)}); running elsewhere ${others} + ours ${CONC} <= ${lim}` };
}

// ---- G6 ---------------------------------------------------------------------------------------------------------------
function gateG6() {
  if (CREDIT === null && !WATCHDOG) return DRY ? { ok: true, stubbed: true, detail: "STUBBED in --dry-run (no --credit-limit-confirmed or --usage-watchdog)" }
    : { ok: false, detail: `a spend backstop is required: --credit-limit-confirmed <USD> (>= cap $${CAP}; the operator attests the provider-side credit limit on the key) or --usage-watchdog (automated)` };
  const parts = [], out = { ok: true };
  if (CREDIT !== null) {                                            // (a) the operator's attestation
    const x = Number(CREDIT);
    if (!(Number.isFinite(x) && x > 0)) return { ok: false, detail: `--credit-limit-confirmed ${JSON.stringify(CREDIT)} is not a number > 0` };
    out.credit_limit_confirmed_usd = x;
    if (x < CAP) return { ok: false, credit_limit_confirmed_usd: x, detail: `credit limit $${x} < cap $${CAP}` };
    parts.push(`operator attests a provider credit limit of $${x} >= cap $${CAP} (not verifiable here; recorded)`);
  }
  if (WATCHDOG) {                                                   // (b) the automated backstop: its child must read the usage
    out.mode = "usage-watchdog"; out.threshold_usd = CAP;
    if (DRY) return { ...out, ok: true, stubbed: true, detail: "STUBBED in --dry-run (--usage-watchdog: the key read is skipped; no network)" };
    if (LIVE && Object.keys(process.env).some((k) => k.startsWith("BATTERY_WATCHDOG_TEST_")))
      return { ...out, ok: false, detail: "--usage-watchdog: not checked (a watchdog test hook is set; see G4); no key was read" };
    // the child reads the key itself (.env); the launcher's environment is scrubbed for it as for the pools
    const r = spawnSync(process.execPath, [WATCHDOG_JS, "--once"], { cwd: ROOT, env: watchdogEnv(), encoding: "utf8", timeout: 60000 });
    if (r.status !== 0) {   // C1: a fixed reason in the gate detail (run manifest); the watchdog's own output goes to stderr only
      console.error(`launch_wave: G6: usage_watchdog --once failed: ${((r.stderr || r.stdout || "") + (r.error ? " " + r.error.message : "")).trim()}`);
      return { ...out, ok: false, detail: "watchdog-usage-read-failed: the watchdog could not read the key's usage (details on stderr)" };
    }
    parts.push(`automated backstop: usage_watchdog.mjs can read the key's provider-reported usage; live, it is armed before any pool and stops the wave at usage > baseline + cap $${CAP}`);
  }
  return { ...out, detail: parts.join("; ") };
}

// ---- G7 ---------------------------------------------------------------------------------------------------------------
function accuracyLabels() {
  const t = {};
  for (const p of WAVE.pools) for (const s of p.substrates) {
    const kind = resolveSubstrate(s).kind;
    t[`${p.block}|${s}`] = { substrate_kind: kind, seam: p.seam, accuracy_source: accuracySource(kind),
      accuracy_basis: accuracyBasis(p.seam, ACCURACY_KIND[p.seam] ?? null) };
  }
  return t;
}
function gateG7(runManifest) {
  const want = M.accuracy_labels || {}, why = [];
  const rec = runManifest.accuracy_labels || {};
  for (const p of WAVE.pools) for (const s of p.substrates) {
    const k = `${p.block}|${s}`, r = rec[k];
    if (!r || !r.accuracy_source || !r.accuracy_basis) { why.push(`${k}: not recorded`); continue; }
    if ((want.accuracy_source_by_kind || {})[r.substrate_kind] !== r.accuracy_source) why.push(`${k}: source ${r.accuracy_source} != manifest`);
    if ((want.accuracy_basis_by_seam || {})[r.seam] !== r.accuracy_basis) why.push(`${k}: basis ${r.accuracy_basis} != manifest`);
  }
  return { ok: why.length === 0, detail: why.length ? short(why) : `${Object.keys(rec).length} substrate x block labels recorded; schelling basis "${(want.accuracy_basis_by_seam || {}).schelling}"` };
}

// ---- run the gates ----------------------------------------------------------------------------------------------------
const STARTED = new Date().toISOString();
// H5: the dry-run temp dir is created only when no --out-root is given.
const OUT_ROOT = has("out-root") ? resolve(ROOT, flag("out-root"))
  : DRY ? mkdtempSync(join(tmpdir(), `wave-${M.wave_id}-dryrun-`)) : resolve(ROOT, M.out_root);
if (DRY && resolve(ROOT, M.out_root) === OUT_ROOT) refuse("--dry-run never writes into the manifest's live out_root");
// C1: what the run manifest records. A path inside the repository is recorded repo-relative; one under an out_root
// outside it (a dry run's temp dir) as "<out-root>/..."; any other path outside the repository as "<outside-repo>".
// The children still get real paths in their argv; only the recorded copy is rewritten. Before every write, the whole
// manifest also passes sanitizeText (repository root ".", home "~", temp dir "<tmp>", any other absolute path
// "<abs-path>"), so a gate detail or row text cannot carry a local path either.
const OUT_ROOT_INSIDE = !relative(ROOT, OUT_ROOT).startsWith("..") && !isAbsolute(relative(ROOT, OUT_ROOT));
function recordPath(p) {
  const abs = resolve(ROOT, String(p));
  const r = relative(ROOT, abs);
  if (!r.startsWith("..") && !isAbsolute(r)) return r || ".";
  const o = relative(OUT_ROOT, abs);
  if (!OUT_ROOT_INSIDE && !o.startsWith("..") && !isAbsolute(o)) return o ? `<out-root>/${o}` : "<out-root>";
  return "<outside-repo>";
}
// an argv as recorded: every element that is a path (absolute, or relative and leaving the repository) is recordPath'd
const recordArgv = (xs) => xs.map((a) => (typeof a === "string" && (isAbsolute(a) || a.startsWith("..") || a.startsWith("~/"))
  ? recordPath(a.startsWith("~/") ? join(homedir(), a.slice(2)) : a) : a));
const sanitizeManifest = (v) => typeof v === "string" ? sanitizeText(v, { root: ROOT, tmp: tmpdir() })
  : Array.isArray(v) ? v.map(sanitizeManifest)
  : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, sanitizeManifest(x)])) : v;
const manifestText = () => JSON.stringify(sanitizeManifest(runManifest), null, 1) + "\n";
const runManifest = {
  schema: "baseagent-battery-wave-run/v1", wave_id: M.wave_id, mode: MODE, started: STARTED, manifest: recordPath(MANIFEST_PATH),
  manifest_sha256: shaFile(MANIFEST_PATH), argv: recordArgv(argv), node: process.version, platform: `${process.platform}-${process.arch}`,
  cells: WAVE.cells.length, cap_usd: CAP, concurrency: CONC, out_root: recordPath(OUT_ROOT),
  accuracy_labels: accuracyLabels(), known_zero: KNOWN_ZERO,
  wasm: { mode: WAVE_WASM.mode, source: WAVE_WASM.source, projected: WAVE_WASM.projected, unenforced_ack: WASM_ACK,
          relaxation: WAVE_WASM.relaxation, substrates: Object.fromEntries(WAVE_SUBS.map((s) => [s, (({ enforced, runner, ack }) => ({ enforced, runner, ack }))(wasmOf(s))])) },
  end_line_note: "native and wasm-cmd: stdout is the ASK channel; the END parse takes the LAST END line; rows whose port printed more than one END line carry anomaly.end_lines (T0: ports trusted)",
  gates: {},
};
const G = { G1: gateG1(), G2: gateG2(), G3: gateG3(), G4: gateG4(), G5: gateG5(), G6: gateG6() };
G.G7 = gateG7(runManifest);
runManifest.head = G.G1.head; runManifest.upstream = G.G1.upstream;
runManifest.credit_limit_confirmed_usd = G.G6.credit_limit_confirmed_usd ?? null;
runManifest.usage_watchdog = WATCHDOG ? { requested: true, threshold_usd: CAP } : null;
for (const [k, v] of Object.entries(G)) runManifest.gates[k] = v;
say(`launch_wave ${MODE}: wave ${M.wave_id}, ${WAVE.cells.length} cells (== expected ${M.expected_cells}), ${WAVE.pools.length} pools, `
  + `cap $${CAP}, concurrency ${CONC}, HEAD ${(G.G1.head || "?").slice(0, 12)}`);
for (const [k, v] of Object.entries(G)) {
  say(`  ${k} ${v.stubbed ? "STUB" : v.ok ? "PASS" : "FAIL"} — ${v.detail}`);
  if (k === "G2") for (const [s, r] of Object.entries(v.per)) if (!r.ok) say(`       ${s}: ${short(r.why, 3)}`);
  if (k === "G3") for (const r of v.per) say(`       ${r.path}: ${r.status}`);
}
say(`  NOTE (T0): ${runManifest.end_line_note}.`);
const failed = Object.entries(G).filter(([, v]) => !v.ok).map(([k]) => k);
const writeRunManifest = () => { mkdirSync(OUT_ROOT, { recursive: true });
  const f = join(OUT_ROOT, `run-manifest-${STARTED.replace(/[:.]/g, "")}.json`);
  writeFileSync(f, manifestText()); return f; };

if (MODE === "gates-only") { say(failed.length ? `GATES: FAIL (${failed.join(", ")})` : "GATES: ALL PASS"); process.exit(failed.length ? 1 : 0); }
if (LIVE && failed.length) refuse(`preflight gate(s) failed: ${failed.join(", ")}. Nothing was launched.`);
if (DRY) say(failed.length ? `  (dry-run continues; a --live launch would be REFUSED: ${failed.join(", ")})` : "  (all gates pass)");

// S4: one launcher per out_root (O_EXCL, like paid_schelling's per---out lock), taken BEFORE any prior spend is read, so
// two launchers can never both compute the same remaining wave budget. Removed on exit; a stale lock (a SIGKILLed
// launcher) is never removed automatically: the refusal says whether its pid is alive on this host.
const WAVE_LOCK = join(OUT_ROOT, ".launch_wave.lock");
const WAVE_LOCK_TEXT = JSON.stringify({ pid: process.pid, host: hostname(), started: STARTED, mode: MODE, wave_id: M.wave_id }) + "\n";
let WAVE_LOCK_HELD = false;
mkdirSync(OUT_ROOT, { recursive: true });
try { const fd = openSync(WAVE_LOCK, "wx"); writeSync(fd, WAVE_LOCK_TEXT); closeSync(fd); WAVE_LOCK_HELD = true; }
catch (e) {
  if (!e || e.code !== "EEXIST") refuse(`cannot create ${WAVE_LOCK}: ${e && e.message}`);
  let held = null; try { held = JSON.parse(readFileSync(WAVE_LOCK, "utf8")); } catch {}
  let alive = "unknown";
  if (held && held.host === hostname() && Number.isInteger(held.pid)) {
    try { process.kill(held.pid, 0); alive = "alive"; } catch (err) { alive = err && err.code === "EPERM" ? "alive" : "not running"; }
  }
  refuse(`${WAVE_LOCK} exists (${held ? `pid ${held.pid} on ${held.host}, started ${held.started}` : "unreadable"}; that pid is ${alive} on this host). `
    + "Another launcher may be running this wave. If none is (a stale lock), delete the lock file by hand.");
}
// Signals (installed with the lock so it is always released): with a pool running, forward the signal (the pool kills
// and charges its cells) and stop after it exits; with none running, exit now (the exit handler removes the lock).
let current = null, interrupted = null;
const SIG_EXIT = { SIGINT: 130, SIGTERM: 143, SIGHUP: 129 };
for (const sig of Object.keys(SIG_EXIT)) process.on(sig, () => {
  interrupted = sig;
  if (!current) { say(`launch_wave: ${sig}: no pool running; stopping`); process.exit(SIG_EXIT[sig]); }
  say(`launch_wave: ${sig}: forwarding to the running pool (it kills and charges its cells), then stopping`);
  try { current.kill(sig); } catch {}
});
process.on("exit", () => { if (!WAVE_LOCK_HELD) return; WAVE_LOCK_HELD = false;
  try { if (readFileSync(WAVE_LOCK, "utf8") === WAVE_LOCK_TEXT) rmSync(WAVE_LOCK, { force: true }); } catch {} });

// Wave spend (prior_spend.mjs waveSpend): every pool's recorded charges, with a valid spend reconciliation applied
// (observed upper bound + rows after its covered prefixes); an invalid one is ignored (everything counts).
const waveSpend = () => waveSpendOf(OUT_ROOT, WAVE.pools.map((p) => p.out));
{ const w = waveSpend();
  runManifest.spend_reconciliation = { status: w.recon.status, why: w.recon.why, record_ts: w.recon.record ? w.recon.record.ts ?? null : null,
    counted_usd: +w.total.toFixed(6), unreconciled_usd: +w.unreconciled.toFixed(6) };
  say(`  wave spend at start: $${w.total.toFixed(4)} of cap $${CAP}; ${fmtRecon(w)}`); }

// ---- pools ------------------------------------------------------------------------------------------------------------
const pickSubs = FILTER_SUBS ? new Set(FILTER_SUBS.split(",")) : null, pickBlocks = FILTER_BLOCKS ? new Set(FILTER_BLOCKS.split(",")) : null;
const POOLS = WAVE.pools.filter((p) => !pickBlocks || pickBlocks.has(p.block))
  .map((p) => ({ ...p, substrates: pickSubs ? p.substrates.filter((s) => pickSubs.has(s)) : p.substrates }))
  .filter((p) => p.substrates.length);
const childEnv = liveChildEnv();
const poolArgs = (p, { seeds, cap, planOnly, live = LIVE }) => [resolve(HERE, "paid_schelling.mjs"), "--out", join(OUT_ROOT, p.out),
  "--seam", p.seam, ...(p.contentless ? ["--contentless"] : []), "--substrates", p.substrates.join(","), "--models", p.models.join(","),
  "--seeds", String(seeds), "--concurrency", String(CONC), "--percell", String(M.percell), "--ticks", String(M.ticks),
  "--cap", String(cap), "--cell-timeout", String(M.cell_timeout_s), "--max-body-bytes", String(M.max_body_bytes),
  "--runner", cmdRunner, "--prompt-mode", M.prompt_mode || "rich", ...(M.shuffle ? ["--shuffle"] : []), ...(M.maglev ? ["--maglev"] : []),
  ...(p.known_zero.length ? ["--known-zero", p.known_zero.join(",")] : []), ...poolWasmArgs(p),
  ...(live ? (METADATA ? ["--metadata"] : []) : ["--stub", STUB_KIND]), ...(planOnly ? ["--plan-only"] : [])];
const NODE = [process.execPath, M.maglev ? [] : ["--no-maglev"]];
// The wave's WASM mode as each pool gets it: argv when it came from --wasm or the manifest (BA_WASM and the projection
// reach the pool through its environment and checkout, and it re-resolves them); "mixed" carries the manifest path, and
// --wasm-unenforced goes only to a pool with an acknowledged arm.
function poolWasmArgs(p) {
  if (!["cli", "manifest"].includes(WAVE_WASM.source)) return [];
  const ack = WASM_ACK && p.substrates.some((s) => wasmOf(s).ack);
  return ["--wasm", WAVE_WASM.mode, "--wasm-source", WAVE_WASM.source,
    // repo-relative (C1: it reaches the run manifest's live_argv); the pool and every cell re-check it is committed (C5)
    ...(WAVE_WASM.mode === "mixed" ? ["--wasm-manifest", relative(ROOT, MANIFEST_PATH)] : []), ...(ack ? ["--wasm-unenforced"] : [])];
}
// Manifest "metadata": true -> every LIVE pool gets --metadata (paid_cell sends X-OpenRouter-Metadata, pushes receipts,
// books the reported usage.cost; cell_diagnostics.mjs then has finish_reason etc.). A --dry-run keeps stub behaviour
// (stub pools never get it) but records the setting and the exact live argv of every pool in the run manifest.
const METADATA = M.metadata === true;

// Cross-check (dry-run and live): paid_schelling's own --plan-only for each pool reproduces the manifest cells. Live:
// the plan excludes cells already done in that --out (resume), so it must be a subset; dry-run plans a fresh --out.
let planCells = 0;
for (const p of POOLS) {
  const r = spawnSync(NODE[0], [...NODE[1], ...poolArgs(p, { seeds: p.seeds, cap: CAP, planOnly: true })], { cwd: ROOT, env: childEnv, encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
  let plan = null; try { plan = JSON.parse(r.stdout.trim().split("\n").pop()); } catch {}
  if (r.status !== 0 || !plan) refuse(`paid_schelling --plan-only failed for ${p.out} (exit ${r.status}${r.error ? ", " + r.error.message : ""}): ${(r.stderr || "").trim().slice(0, 200)}`);
  const want = new Set(WAVE.cells.filter((c) => c.block === p.block && c.part === p.part && p.substrates.includes(c.s)).map((c) => `${c.s}|${c.m}|${c.seed}`));
  const got = plan.cells.map((c) => `${c.s}|${c.m}|${c.seed}`);
  if (got.some((k) => !want.has(k)) || (!LIVE && got.length !== want.size)) refuse(`${p.out}: paid_schelling's plan (${got.length}) != the manifest's cells (${want.size})`);
  // known-zero: paid_schelling must apply exactly this pool's declared pairs (the models for its seam, nothing else)
  const kzGot = Array.isArray(plan.known_zero) ? plan.known_zero : null;
  const kzKey = (ms) => [...ms].sort().join(",");
  if (!kzGot || kzGot.some((e) => !e || e.seam !== p.seam) || kzKey(kzGot.map((e) => e.model)) !== kzKey(p.known_zero)
      || !(Number.isInteger(plan.known_zero_done) && plan.known_zero_done >= 0))
    refuse(`${p.out}: paid_schelling's known-zero pairs ${JSON.stringify(kzGot)} (done ${plan.known_zero_done}) != the manifest's for seam ${p.seam} (${JSON.stringify(p.known_zero)})`);
  p.known_zero_done = plan.known_zero_done;
  p.planned = got.length; p.prior_usd = plan.prior_usd; planCells += got.length;
}
say(`  dispatch cross-check: paid_schelling --plan-only reproduces the manifest cells for ${POOLS.length} pool(s) (${planCells} cell(s) to run${LIVE ? " after resume" : ""})`);
runManifest.pools = POOLS.map((p) => ({ out: recordPath(join(OUT_ROOT, p.out)), seam: p.seam, contentless: p.contentless,
  substrates: p.substrates, models: p.models, seeds: p.seeds, cells: p.cells, planned_now: p.planned,
  known_zero: p.known_zero, known_zero_done: p.known_zero_done,
  // the paid_schelling argv this pool gets in a LIVE launch (dry-run: what --live would pass; the cap is the wave cap)
  // recorded with repo-relative paths (C1); the pool itself gets the real paths
  live_argv: recordArgv(poolArgs(p, { seeds: p.seeds, cap: CAP, planOnly: false, live: true }).slice(1)) }));
runManifest.metadata = { enabled: METADATA, applied_to_pools: LIVE && METADATA,
  note: LIVE ? "live pools get --metadata when enabled" : "dry-run: stub pools never get --metadata; live_argv shows what --live passes" };
const RM = writeRunManifest();
say(`  run manifest: ${RM}`);
if (LIVE && process.env.BATTERY_WAVE_TEST_NO_SPAWN === "1") { say("TEST HOOK BATTERY_WAVE_TEST_NO_SPAWN=1: gates passed; no pool spawned"); process.exit(0); }

// ---- G6 (b): arm the usage watchdog before any pool (live only) ----------------------------------------------------
// It SIGINTs this launcher on a trip; if this launcher dies, it stops the pool named in the pool-pid file (usage_watchdog.mjs).
let watchdog = null, wavePhase = "starting";
const WD_HEARTBEAT = join(OUT_ROOT, "usage-watchdog.json"), WD_POOL_PID = join(OUT_ROOT, "usage-watchdog.pool-pid");
if (LIVE && WATCHDOG) {
  const a = await armUsageWatchdog({ script: WATCHDOG_JS, cwd: ROOT, env: watchdogEnv(), threshold: CAP, targetPid: process.pid,
    heartbeat: WD_HEARTBEAT, poolPidFile: WD_POOL_PID,
    onExit: (code) => {
      if (wavePhase === "done") return;
      say(`launch_wave: the usage watchdog exited (code ${code}${code === 3 ? ": tripped" : ""}); stopping the wave`);
      if (code !== 3) { try { process.kill(process.pid, "SIGINT"); } catch {} }   // tripped: it has already sent SIGINT
    } });
  if (!a.child) refuse(`--usage-watchdog: ${a.why}. Nothing was launched.`);
  watchdog = a.child;
  if (a.heartbeat.test_hook) { try { watchdog.kill("SIGTERM"); } catch {} refuse("--usage-watchdog: the watchdog armed from a test hook in a live launch. Nothing was launched."); }
  runManifest.usage_watchdog = { requested: true, threshold_usd: CAP, test_hook: false, pid: a.heartbeat.pid,
    baseline_usd: a.heartbeat.baseline_usd, armed_at: a.heartbeat.last_poll,
    heartbeat: recordPath(WD_HEARTBEAT), pool_pid_file: recordPath(WD_POOL_PID),
    g6_basis: "G6 (b): the 2026-10-02 condition (6) provider-side credit limit is met by the automated usage watchdog under "
      + "Jim's decision of 2026-10-10 ('proceed along whichever path you can fully automate'); a provider-side limit remains the preferred control" };
  writeFileSync(RM, manifestText());
  say(`  usage watchdog armed (pid ${a.heartbeat.pid}): baseline $${a.heartbeat.baseline_usd.toFixed(4)}; trips at usage > baseline + $${CAP}`);
}

// ---- run the pools one at a time --------------------------------------------------------------------------------------
const runPool = (args) => new Promise((res) => {
  current = spawn(NODE[0], [...NODE[1], ...args], { cwd: ROOT, env: childEnv, stdio: "inherit" });
  if (watchdog && current.pid) writeFileSync(WD_POOL_PID, String(current.pid) + "\n");   // for the watchdog, if this launcher dies
  const clear = () => { if (watchdog) rmSync(WD_POOL_PID, { force: true }); };
  current.on("error", (e) => { current = null; clear(); res({ code: -1, err: String(e) }); });
  current.on("close", (code, signal) => { current = null; clear(); res({ code, signal }); });
});
const results = [];
wavePhase = "running";
for (const p of POOLS) {
  if (interrupted) break;
  const seeds = SAMPLE ? Math.min(SAMPLE, p.seeds) : p.seeds;
  let cap = CAP;
  if (LIVE) {
    const w = waveSpend(), mine = priorSpend(join(OUT_ROOT, p.out));
    if (w.unparsed) { say(`launch_wave: STOP — ${w.unparsed} unparseable line(s) in the wave's runs/fallback files (spend unknown); inspect before resuming`); break; }
    // The pool's --cap = its FULL recorded prior (paid_schelling counts that, never the reconciled figure) + the wave
    // remainder (reconciled): the pool's allowance is exactly the reconciled remainder.
    const remaining = CAP - w.total;
    say(`\n== pool ${p.out}: wave spend so far $${w.total.toFixed(4)} of cap $${CAP}`
      + `${w.recon.status === "valid" ? ` (reconciled; unreconciled $${w.unreconciled.toFixed(4)})` : ""}; this --out: ${fmtSpend(mine)}`);
    if (remaining <= 0) { say(`launch_wave: wave cap $${CAP} reached; stopping before ${p.out}`); break; }
    cap = +(mine.total + remaining).toFixed(8);
  } else say(`\n== stub pool ${p.out}: seeds 0..${seeds - 1} (${p.substrates.length} subs x ${p.models.length} models)`);
  const r = await runPool(poolArgs(p, { seeds, cap }));
  results.push({ out: p.out, code: r.code, signal: r.signal ?? null, cap_usd: cap });
  if (r.code !== 0) { say(`launch_wave: pool ${p.out} exited ${r.code}${r.signal ? " " + r.signal : ""}; stopping the wave`); break; }
}
wavePhase = "done";
if (watchdog) { try { watchdog.kill("SIGTERM"); } catch {}
  await new Promise((r) => setTimeout(r, 300));
  try { runManifest.usage_watchdog.final = JSON.parse(readFileSync(WD_HEARTBEAT, "utf8")); } catch {} }
runManifest.results = results; runManifest.finished = new Date().toISOString();
if (LIVE) { const w = waveSpend(); runManifest.wave_spend_usd = +w.total.toFixed(6); runManifest.wave_spend_unreconciled_usd = +w.unreconciled.toFixed(6); }

// ---- dry-run: check every row --------------------------------------------------------------------------------------
let exitCode = results.length === POOLS.length && results.every((r) => r.code === 0) && !interrupted ? 0 : 1;
if (DRY) {
  const combos = new Map(), problems = [];
  let rows = 0, anomalies = 0;
  for (const p of POOLS) {
    const f = join(OUT_ROOT, p.out, "runs.jsonl");
    const rs = existsSync(f) ? readFileSync(f, "utf8").split("\n").filter(Boolean).map((l) => { try { return JSON.parse(l); } catch { return null; } }) : [];
    for (const r of rs) {
      rows++;
      if (!r) { problems.push(`${p.out}: unparseable row`); continue; }
      const lab = runManifest.accuracy_labels[`${p.block}|${r.substrate}`], kind = resolveSubstrate(r.substrate).kind;
      const wantRunner = runnerOf(r.substrate) || undefined;   // the key table's runner (substrate_keys.mjs), as dispatched
      const bad = [];
      if (r.error) bad.push(`error ${String(r.error).slice(0, 60)}`);
      if (r.stub_backend !== STUB_KIND || r.cost !== 0) bad.push("not a zero-cost stub row");
      if (r.seam !== p.seam) bad.push(`seam ${r.seam}`);
      if (r.prompt_regime !== (p.contentless ? "contentless" : "informed")) bad.push(`prompt_regime ${r.prompt_regime}`);
      if (r.substrate_kind !== kind) bad.push(`substrate_kind ${r.substrate_kind}`);
      if (r.runner !== wantRunner) bad.push(`runner ${r.runner}`);
      { const w = wasmOf(r.substrate);   // the model-substrate WASM stamps (wasm_switch.mjs wasmStamps) == the wave's resolution
        if (r.wasm_sandbox !== WAVE_WASM.mode || r.wasm_sandbox_source !== WAVE_WASM.source) bad.push(`wasm_sandbox ${r.wasm_sandbox}/${r.wasm_sandbox_source}`);
        if (r.wasm_enforced !== !!w.enforced) bad.push(`wasm_enforced ${r.wasm_enforced}`);
        if (r.wasm_runner !== (w.kind === "native" ? null : (w.runner ?? null))) bad.push(`wasm_runner ${r.wasm_runner}`);
        if ((r.wasm_unenforced_ack === true) !== !!w.ack) bad.push(`wasm_unenforced_ack ${r.wasm_unenforced_ack}`);
        if (r.os_sandbox !== "unverified") bad.push(`os_sandbox ${r.os_sandbox}`); }
      if (!lab || r.accuracy_source !== lab.accuracy_source || r.accuracy_basis !== lab.accuracy_basis) bad.push(`accuracy labels ${r.accuracy_source}/${r.accuracy_basis}`);
      if (!(r.llm_calls > 0)) bad.push("no LLM call reached the (stub) backend");
      if (r.anomaly) anomalies++;
      if (bad.length) problems.push(`${p.out} ${r.substrate}/${r.model}/s${r.seed}: ${bad.join(", ")}`);
      const k = `${p.part}|${p.block}|${r.substrate}|${r.model}`;
      combos.set(k, (combos.get(k) || 0) + (bad.length ? 0 : 1));
    }
  }
  const wantCombos = POOLS.flatMap((p) => p.substrates.flatMap((s) => p.models.map((m) => `${p.part}|${p.block}|${s}|${m}`)));
  const missing = wantCombos.filter((k) => !combos.get(k));
  runManifest.dry_run = { stub: STUB_KIND, sample_seeds: SAMPLE, rows, combos_expected: wantCombos.length, combos_ok: wantCombos.length - missing.length,
    missing: missing.slice(0, 50), problems: problems.slice(0, 50), anomaly_rows: anomalies };
  say(`\nDRY RUN (stub ${STUB_KIND}, zero spend): ${rows} rows; substrate x block x model combinations dispatched OK: `
    + `${wantCombos.length - missing.length}/${wantCombos.length}; problems ${problems.length}; END-line anomalies ${anomalies}`);
  for (const x of problems.slice(0, 20)) say(`  PROBLEM ${x}`);
  for (const x of missing.slice(0, 20)) say(`  MISSING ${x}`);
  if (missing.length || problems.length) exitCode = 1;
  say(`DRY RUN ${exitCode === 0 ? "PASS" : "FAIL"}; a --live launch ${failed.length ? `would be REFUSED (gates ${failed.join(", ")})` : "would pass the gates"}`);
} else say(`\nWAVE ${exitCode === 0 ? "COMPLETE" : "STOPPED"}: spend recorded across the wave $${(runManifest.wave_spend_usd ?? 0).toFixed(4)} of cap $${CAP}`);
writeFileSync(RM, manifestText());
say(`run manifest: ${RM}`);
process.exit(exitCode);
