// paid_cell.mjs — run ONE paid schelling cell (substrate × model × seed) and print a JSON result line.
// Isolated per-process so the pool (paid_schelling.mjs) can run many concurrently; inside a cell the
// OpenRouter calls are synchronous (curl). Hard per-cell call cap + a cap-USD guard keep a cell bounded.
//
// Usage: node paid_cell.mjs --substrate c-wasm --model mistral-nemo --seed 3 [--ticks 40] [--percell 400] [--cap 30]
//        [--max-body-bytes B  (refuse a call whose reservation exceeds maxCallReserveUSD(model, B); the pool sets it)]
//
// cda seam (P5, WASM substrates only): --seam cda [--strategy ZI-C] (ZI-C only; any other strategy is refused). One cda tick = one activation
// round (40 traders; each active trader's quote is one value-seam call). The A12/P2 backend opt-ins are exposed as
// flags (defaults leave every existing cell unchanged): --provider <slug> (pin one upstream provider, fallbacks off),
// --temperature-null (omit temperature), --metadata (X-OpenRouter-Metadata receipts: served provider, response model,
// reported cost; emitted as `receipts`).
//
// Substrate keys (P0-NAMES; table in substrate_keys.mjs). Every row is stamped `substrate_kind` (native |
// wasm-actuator | wasm-cmd | wasm-inguest), appended AFTER the historical fields:
//   <lang>-wasm-actuator   the six report-#16 WASM cells; the old keys (c-wasm, ..., julia-wasm) are aliases and run
//                          the identical path (a row keeps the key it was run with; an alias row adds substrate_canonical).
//   c|cpp|rust-wasm-cmd    wasip1 command module over the stdio ASK protocol; --runner node (default; node:wasi, NOT a
//                          sandbox) | wasmtime (pinned grant + fuel/memory/timeout). Stamped `runner`.
//   c|cpp|rust|julia|python-wasm-inguest, js-guest, endojs-guest
//                          in-guest model component via inguest_cell.mjs (runner node-jco; accuracy guest-reported;
//                          per-cell counters under `inguest`).
//   python-askline         CPython models/ask_entry.py over stdio (NATIVE_AUGMENTED).
// wasm-cmd / wasm-inguest run schelling, sugarscape and zi only: dga is deferred and cda is actuator-only (refused,
// exit 2, before any backend exists).
// Zero-spend dry run: BATTERY_STUB_BACKEND=empty|last|hash (stub_backend.mjs) replaces the OpenRouter backend
// entirely (no backend constructed, no key, no network); refused when any OpenRouter env var is set; rows carry
// `stub_backend`. A live cell needs --live (paid_schelling.mjs passes it); with neither, or with an unknown flag (e.g.
// --stub), the cell is refused before any backend exists.
//
// Model-substrate WASM switch (wasm_switch.mjs; the one resolver paid_schelling.mjs and launch_wave.mjs share):
//   --wasm on|off  [--wasm-unenforced]   (launch_wave forwards a manifest's mixed as
//   --wasm mixed --wasm-source manifest --wasm-manifest <repo-relative path>). Default: BA_WASM, then the projected
//   .agentteams/sandbox-state.json, then unset = the behaviour above, unchanged.
//   on: a language-only --substrate (c, cpp, rust) runs as <lang>-wasm-cmd on wasmtime; a native key, --runner node
//   or a language without a wasm-cmd build refuses; wasm-inguest / wasm-actuator refuse unless --wasm-unenforced.
//   off: a language-only key runs as <lang>-native.
//   A projected "on" cannot be lowered yet: argv --wasm off against it refuses (wasm-relaxation-unavailable; it will
//   need a one-shot operator-signed decision).
//   Refusal rows carry a fixed reason code only; details go to stderr.
//   Rows gain wasm_sandbox, wasm_sandbox_source, wasm_enforced, wasm_runner, os_sandbox ("unverified") and
//   wasm_unenforced_ack when used, appended after every other field; a refusal row carries the first two.
//   A run error (`error`) is sanitized: no absolute path (repository root ".", home "~"); the full text goes to
//   stderr.
import { resolve, dirname } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath, pathToFileURL } from "node:url";
import { makeLedger, makeBackend, BATTERY_MODELS, maxCallReserveUSD, scrubCaptures } from "./openrouter_backend.mjs";
import { runWasmCell, assertCdaSeamStrategy } from "./wasm_cell.mjs";
import { ACCURACY_KIND } from "../../wasm/demo/decision-accuracy.mjs";
import { existsSync, readFileSync } from "node:fs";
import { resolveSubstrate, LEGACY_ANALYSIS_ID, primaryMetric, RETIRED_NOTE, accuracySource, accuracyBasis } from "./substrate_keys.mjs";
import { stubModeFromEnv, makeStubBackend } from "./stub_backend.mjs";
import { observeDiagnostics } from "./cell_diagnostics.mjs";
import { resolveWasmSwitch, resolveWasmSubstrate, wasmStamps, checkMixedManifest, refusalDetailLine, assertAckUsed,
         rowRunner, sanitizeText, WasmSwitchError } from "./wasm_switch.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
// Fail-closed argv (incident 2026-10-06: `--stub hash` was silently ignored and the cell went live). Every argument must
// be a known flag, checked before any backend, key read or network; and a live (non-stub) cell needs an explicit --live,
// which paid_schelling.mjs passes. A refusal is a zero-spend JSON row and exit 2, like the refusals below.
const VALUE_FLAGS = new Set(["substrate", "model", "seed", "ticks", "percell", "cap", "seam", "strategy", "runner",
  "wasmtime-timeout", "max-body-bytes", "provider", "prompt-mode", "wasm", "wasm-source", "wasm-manifest"]);
const BOOL_FLAGS = new Set(["temperature-null", "metadata", "capture", "contentless", "live", "wasm-unenforced"]);
const refuseArgs = (msg) => { console.log(JSON.stringify({ error: msg, calls: 0, cost: 0, unsettled: 0 })); process.exit(2); };
let LIVE = false;   // set only by a --live in flag position, never by a flag's value
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i], k = a.startsWith("--") ? a.slice(2) : null;
  if (k === "stub") refuseArgs("--stub is not a paid_cell.mjs flag: a stub cell is BATTERY_STUB_BACKEND=empty|last|hash (paid_schelling.mjs takes --stub)");
  if (k !== null && BOOL_FLAGS.has(k)) { if (k === "live") LIVE = true; continue; }
  const v = process.argv[i + 1];
  if (k !== null && VALUE_FLAGS.has(k) && v !== undefined && !v.startsWith("--")) { i++; continue; }
  refuseArgs(`unknown or incomplete argument ${JSON.stringify(a)}`);
}
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const SUB_ARG = flag("substrate"), MODELKEY = flag("model"), SEED = +flag("seed", 0);
const TICKS = +flag("ticks", 40), PERCELL = +flag("percell", 400), CAP = +flag("cap", 30);
const SEAM = flag("seam", "schelling");   // schelling | sugarscape | zi | dga (node path) | cda (WASM substrates)
const STRATEGY = flag("strategy", "ZI-C"); // cda only
// Stub mode (fail-closed; see stub_backend.mjs) is decided before anything else, so a bad setting runs nothing.
let STUB = null;
try { STUB = stubModeFromEnv(); }
catch (e) { console.log(JSON.stringify({ substrate: SUB_ARG ?? null, seam: SEAM, error: String(e.message), calls: 0, cost: 0, unsettled: 0 })); process.exit(2); }
if (STUB === null && !LIVE) refuseArgs("a live cell needs --live (paid_schelling.mjs passes it); for a zero-spend cell set BATTERY_STUB_BACKEND=empty|last|hash");
if (STUB !== null && LIVE) refuseArgs(`--live with BATTERY_STUB_BACKEND=${STUB}: choose one`);
// Model-substrate WASM switch (header; wasm_switch.mjs). Resolved before any backend: a refusal is a zero-spend row,
// exit 2, carrying wasm_sandbox and wasm_sandbox_source. Unset leaves --substrate and --runner exactly as given.
let WASM = null, WSUB = null;
{
  // C1: the row carries the fixed reason (e.message, "<code>: <fixed text>") only; the detail goes to stderr.
  const refuseWasm = (e) => { console.error(refusalDetailLine(e));
    console.log(JSON.stringify({ substrate: SUB_ARG ?? null, seam: SEAM, error: e.message, calls: 0, cost: 0, unsettled: 0,
      ...wasmStamps(WASM, null) })); process.exit(2); };
  try {
    WASM = resolveWasmSwitch({ cli: flag("wasm", null), cliSource: flag("wasm-source", "cli") });
    if (SUB_ARG) WSUB = resolveWasmSubstrate(SUB_ARG, { mode: WASM.mode, source: WASM.source, runner: flag("runner", null),
      ack: process.argv.includes("--wasm-unenforced") });
    if (WASM.mode === "mixed") checkMixedManifest(flag("wasm-manifest", null), WSUB ? WSUB.key : SUB_ARG, { ack: !!(WSUB && WSUB.ack) });
    assertAckUsed(process.argv.includes("--wasm-unenforced"), [WSUB]);
  } catch (e) { if (e instanceof WasmSwitchError) refuseWasm(e); throw e; }
}
const SUB = WSUB ? WSUB.key : SUB_ARG;
// P0-NAMES: canonical key, kind and the legacy dispatch key (an actuator's new name runs its old key's path).
const RES = SUB ? resolveSubstrate(SUB) : null;
const KIND = RES ? RES.kind : null;
const DISPATCH = Object.hasOwn(LEGACY_ANALYSIS_ID, SUB ?? "") ? LEGACY_ANALYSIS_ID[SUB] : SUB;   // own keys only
const RUNNER = flag("runner", WSUB && WSUB.kind === "wasm-cmd" && WSUB.runner ? WSUB.runner : "node");     // wasm-cmd only: node | wasmtime (--wasm on|mixed: wasmtime)
// wasm-cmd under wasmtime: the engine's wall-clock -W timeout must outlast a LIVE cell (400 LLM calls take minutes;
// the pinned 120 s default is sized for stub certification). Default 3300 s, inside paid_schelling's 3600 s per-cell
// watchdog, so the watchdog stays the outer bound. Found 2026-10-03: the 120 s timeout interrupted live cells mid-ask.
const WASMTIME_TIMEOUT = flag("wasmtime-timeout", "3300s");
if (!/^\d+(ms|s)$/.test(WASMTIME_TIMEOUT)) { console.error(`--wasmtime-timeout must be <n>s or <n>ms, not ${WASMTIME_TIMEOUT}`); process.exit(2); }
if (KIND === "wasm-cmd" || KIND === "wasm-inguest") {
  const refuse = (msg) => { console.log(JSON.stringify({ substrate: SUB, seam: SEAM, substrate_kind: KIND, error: msg, calls: 0, cost: 0, unsettled: 0, ...wasmStamps(WASM, null) })); process.exit(2); };
  if (SEAM === "dga") refuse(`seam dga on ${KIND} substrates is deferred (not wired; no certified dga leg) — use a native or wasm-actuator substrate`);
  if (!RES.spec.seams.includes(SEAM)) refuse(`seam ${SEAM} is not available on ${KIND} substrates (${RES.spec.seams.join(", ")})`);
  if (KIND === "wasm-cmd" && !RES.spec.runners.includes(RUNNER)) refuse(`--runner must be ${RES.spec.runners.join(" or ")}, not ${RUNNER}`);
}
// The cda LLM seam is ZI-C only (see wasm_cell.mjs assertCdaSeamStrategy): refuse anything else before any call.
if (SEAM === "cda") {
  try { assertCdaSeamStrategy(STRATEGY); }
  catch (e) { console.log(JSON.stringify({ seam: SEAM, strategy: STRATEGY, error: String(e.message), calls: 0, cost: 0, unsettled: 0 })); process.exit(2); }
}
// primary headline metric per seam: primaryMetric (substrate_keys.mjs; shared with test_substrate_dispatch.mjs).
// Backend opt-ins (A12/P2; absent = the historical request body).
const PROVIDER = flag("provider", null);
const TEMPERATURE_NULL = process.argv.includes("--temperature-null");
const METADATA = process.argv.includes("--metadata");
// Cross-substrate prompt uniformity axis: "rich" (default — pre-computed same-kind fractions, what every
// port emits) or "minimal" (bare legal-option count). Threaded to every node-side host below.
const PROMPT_MODE = flag("prompt-mode", "rich");
// Opt-in raw-completion capture (text + option count n) for the offline same-string A/B re-parse.
// Text only — never headers/key. Emitted in the result JSON's `captures` field when set.
const CAPTURE = process.argv.includes("--capture");
// Prompt-content regime (report #14): default "informed" (node-up described/role-framed prompt, matching
// python-native). "--contentless" forces the bare-count "Choose one of N legal options" prompt — the
// uniform format-ability reference. Stamped as `prompt_regime` on every result row for traceability.
const CONTENTLESS = process.argv.includes("--contentless");
// The stamp is the regime the prompt ACTUALLY had (report #16 rec 10): schelling's `--prompt-mode minimal` sends the same
// bare-count prompt as --contentless, and the value seams (zi, cda) ignore --contentless on every host (their price
// prompt is always role-framed; wasm/demo/model-hosts.mjs ask(), native_augmented_host.mjs mediateAskLine).
const VALUE_SEAM = SEAM === "zi" || SEAM === "cda";
const PROMPT_REGIME = (CONTENTLESS && !VALUE_SEAM) || (SEAM === "schelling" && PROMPT_MODE === "minimal") ? "contentless" : "informed";
if (CONTENTLESS && VALUE_SEAM) console.error(`warning: --contentless has no effect on the ${SEAM} price seam; the prompt is informed and stamped so`);

const WASM_DIR = {   // transpiled guest bundles (jco) for the string-ABI WASM guests
  "python-wasm": "wasm/wasm-artifacts/python-augmented-transpiled",
  "c-wasm": "wasm/wasm-artifacts/ccpp-augmented-transpiled",
  "cpp-wasm": "wasm/wasm-artifacts/cxx-augmented-transpiled",
  "rust-wasm": "wasm/wasm-artifacts/rust-augmented-transpiled",
  "endojs-wasm": "wasm/wasm-artifacts/endojs-augmented-transpiled",
};

const model = BATTERY_MODELS.find((m) => m.key === MODELKEY);
if (!model) { console.error("unknown model " + MODELKEY); process.exit(2); }
// P0-RETIRE-JSWORLD: an explicitly requested wasm-actuator key still runs; say what it is (stderr only).
if (KIND === "wasm-actuator") console.error(RETIRED_NOTE(SUB));
// --max-body-bytes B (opt-in; paid_schelling.mjs passes it on every live cell): refuse any call whose reservation
// exceeds maxCallReserveUSD(model, B), so this cell's spend is <= --percell x that bound (the pool's kill charge).
// Absent: the historical ledger (no per-call bound).
const MAX_BODY_BYTES = flag("max-body-bytes", null);
let MAX_RESERVE = null;
if (MAX_BODY_BYTES !== null) {
  MAX_RESERVE = maxCallReserveUSD(model, +MAX_BODY_BYTES);
  if (!Number.isFinite(MAX_RESERVE)) { console.error(`--max-body-bytes ${MAX_BODY_BYTES}: no finite per-call bound for ${MODELKEY}`); process.exit(2); }
}
const ledger = makeLedger({ capUSD: CAP, perCellCap: PERCELL, maxReserveUSD: MAX_RESERVE });
ledger.startCell();
const backendOpts = { ...(PROVIDER ? { provider: PROVIDER } : {}), ...(TEMPERATURE_NULL ? { temperature: null } : {}),
                      ...(METADATA ? { metadata: true } : {}) };
const inner = STUB ? makeStubBackend(STUB, ledger)       // zero-spend: makeBackend is never called (no key, no network)
  : makeBackend(model, ledger, backendOpts);   // per-model maxTokens from BATTERY_MODELS; opt-ins above
// P4 row diagnostics (cell_diagnostics.mjs): a pass-through observer over the backend (arguments and reply unchanged)
// that runs failure_labels.mjs rowDiagnostics per answered call, from that call's receipt (if any) and the prompt's
// option count / value range; maxTokens is the model profile's (as makeBackend uses it; jev has none).
const DIAG = observeDiagnostics(inner, ledger, { maxTokens: model.jev ? null : (model.maxTokens || 8) });
const backend = DIAG.backend;

let result;
try {
  if (KIND === "wasm-cmd") {
    result = await runCmd(RES.spec);
  } else if (KIND === "wasm-inguest") {
    result = await runInGuest(RES.spec);
  } else if (Object.hasOwn(WASM_DIR, DISPATCH ?? "")) {
    result = await runWasm(WASM_DIR[DISPATCH]);
  } else if (SEAM === "cda") {
    throw new Error(`seam cda runs on the WASM substrates only (${Object.keys(WASM_DIR).join(", ")})`);
  } else if (DISPATCH === "julia-wasm") {
    const { runJuliaWasm } = await import(pathToFileURL(resolve(HERE, "julia_wasm_host.mjs")).href);
    const r = await runJuliaWasm(SEAM, SEED, TICKS, backend, { promptMode: PROMPT_MODE, contentless: CONTENTLESS });
    result = { metric: primaryMetric(r.scalars), calls: r.backendCalls, accepted: r.llmAccepted,
               accN: r.accN, agree: r.agree, chanceSum: r.chanceSum };
  } else {   // native compiled + endojs-native — stdio-mediated
    const na = await import(pathToFileURL(resolve(HERE, "native_augmented_host.mjs")).href);
    if (!RES) throw new Error(`unknown substrate ${SUB}`);   // not in substrate_keys.mjs (own keys; toString etc. too)
    const reg = Object.hasOwn(na.NATIVE_AUGMENTED, SUB) && Object.hasOwn(na.NATIVE_AUGMENTED[SUB], SEAM) ? na.NATIVE_AUGMENTED[SUB][SEAM] : undefined;
    if (!reg) throw new Error(`no native-augmented ${SEAM} for ${SUB}`);
    const cmdIsPath = reg.cmd.includes("/");
    const cmd = cmdIsPath ? resolve(ROOT, reg.cmd) : reg.cmd;
    const pre = reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p));
    const r = await na.runNativeAugmented(cmd, [...pre, ...(reg.args || []), "--steps", String(TICKS), "--seed", String(SEED)], backend, { promptMode: PROMPT_MODE, capture: CAPTURE, contentless: CONTENTLESS });
    // A failed port run is the row's `error`, so paid_schelling.mjs never counts it done (resume re-runs it), even when
    // the port accepted picks before failing. Checked in order: the host lost the port's stdin (EPIPE hardening: a
    // reply never received); the port exited non-zero, or was killed by a signal (code null); the port printed no END
    // line (no metrics: it never finished). More than one END line after exit 0 is NOT a failure: the metric is the
    // last END line's and the row keeps its `anomaly.end_lines` flag (below), as before. The check lives here, not in
    // native_augmented_host.mjs, which the G2 certification reports pin by sha256.
    const nativeError = r.stdinError ? `host stdin ${r.stdinError} (port exit ${r.code})`
      : r.code !== 0 ? `native port exit ${r.code}`
      : !(r.endLines > 0) ? "native port printed no END line" : null;
    result = { metric: primaryMetric(r.metrics), calls: r.asks, accepted: r.accepted, captures: r.captures,
               accN: r.accN, agree: r.agree, chanceSum: r.chanceSum, endLines: r.endLines,
               ...(nativeError ? { error: nativeError } : {}) };
  }
} catch (e) {   // C1: the row gets a sanitized message (no absolute path); the full error goes to stderr
  console.error(`paid_cell: run error: ${(e && e.stack) || e}`);
  result = { error: sanitizeText(String(e), { root: ROOT, tmp: tmpdir() }).slice(0, 120) };
}

// LLM performance measures (free — derived from counters the run already tracks, no extra LLM calls):
//   format_ok  = valid in-range picks / LLM calls that reached the backend (faithfulness).
//   reliability ≡ format_ok (candidates are pre-filtered legal; parser enforces [0,n)).
//   accuracy   = of the valid picks whose decision has a defined optimal set, the share inside it; scored
//     host-side by wasm/demo/decision-accuracy.mjs (schelling/sugarscape/dga: the rule's optimal set;
//     zi/cda: TAKE agreement, defined only when a strictly profitable quote stands). acc_n = its
//     denominator; accuracy_chance = the mean |optimal|/n over the same decisions (a uniform-random valid
//     pick's expected score; acc_agree = the raw count of agreeing picks). accuracy and accuracy_chance are null
//     when no scored decision occurred.
const acc = result.accepted ?? 0, llmc = ledger.calls;
const format_ok = llmc > 0 ? +(acc / llmc).toFixed(4) : null;
const accN = result.accN ?? 0;
const accuracy = accN > 0 ? +((result.agree ?? 0) / accN).toFixed(4) : null;
const accuracy_chance = accN > 0 ? +((result.chanceSum ?? 0) / accN).toFixed(4) : null;
const accuracy_kind = SEAM === "cda" ? "take" : (ACCURACY_KIND[SEAM] ?? null);
// Context-bloat metric: input-token stats for this cell (from usage.prompt_tokens, collected in the
// ledger). context_fraction = prompt_tokens / model contextWindow. jev has no chat window -> null.
const pt = ledger.ptoks || [], ct = ledger.ctoks || [];
const ptSorted = [...pt].sort((a, b) => a - b);
const ptMean = pt.length ? +(pt.reduce((a, b) => a + b, 0) / pt.length).toFixed(1) : null;
const ptMax = pt.length ? ptSorted[ptSorted.length - 1] : null;
const ptP95 = pt.length ? ptSorted[Math.min(pt.length - 1, Math.floor(0.95 * (pt.length - 1)))] : null;
const cw = model.contextWindow || null;
// Full token accounting per model (input+output). Sums enable per-model totals across the battery.
const sum = (a) => a.reduce((x, y) => x + y, 0);
const ptSum = sum(pt), ctSum = sum(ct);
const ctMean = ct.length ? +(ctSum / ct.length).toFixed(1) : null;
const ctMax = ct.length ? Math.max(...ct) : null;
console.log(JSON.stringify({
  substrate: SUB, model: MODELKEY, seed: SEED, seam: SEAM, prompt_mode: PROMPT_MODE, prompt_regime: PROMPT_REGIME, parser_version: "v1-strict",
  metric: result.metric ?? null, calls: result.calls ?? 0, accepted: acc,
  llm_calls: llmc, cost: +ledger.spent.toFixed(8), denied: ledger.denied,
  format_ok, reliability: format_ok, accuracy, acc_n: accN, acc_agree: result.agree ?? 0, accuracy_chance, accuracy_kind,
  prompt_tokens_mean: ptMean, prompt_tokens_max: ptMax, prompt_tokens_p95: ptP95, prompt_tokens_n: pt.length,
  prompt_tokens_sum: ptSum, completion_tokens_sum: ctSum, completion_tokens_mean: ctMean, completion_tokens_max: ctMax,
  total_tokens: ptSum + ctSum,
  context_window: cw,
  context_fraction_mean: (ptMean != null && cw) ? +(ptMean / cw).toFixed(6) : null,
  context_fraction_max: (ptMax != null && cw) ? +(ptMax / cw).toFixed(6) : null,
  error: result.error || null,
  ...(CAPTURE && result.captures ? { captures: scrubCaptures(result.captures) } : {}),   // M1: no key fragment in a row
  ...(SEAM === "cda" ? { strategy: STRATEGY, fallbacks: result.fallbacks ?? 0, denied_kind: ledger.deniedKind } : {}),
  ...(PROVIDER || TEMPERATURE_NULL || METADATA ? { provider_pin: PROVIDER, temperature: TEMPERATURE_NULL ? null : 0 } : {}),
  ...(METADATA ? { receipts: ledger.receipts } : {}),
  // P0-NAMES stamps (appended; the fields above are unchanged for every existing key)
  substrate_kind: KIND,
  ...(RES && RES.alias ? { substrate_canonical: RES.canonical } : {}),
  ...(rowRunner(KIND, RES && RES.spec, RUNNER) !== null ? { runner: rowRunner(KIND, RES && RES.spec, RUNNER) } : {}),
  ...(result.exitCode !== undefined ? { exit_code: result.exitCode } : {}),
  ...(result.inguest ? { inguest: result.inguest } : {}),
  ...(STUB ? { stub_backend: STUB } : {}),
  // stub only: the families of the prompts actually sent (stub_backend.mjs promptFamily), to check prompt_regime against
  ...(STUB ? { stub_prompt: backend.prompts } : {}),
  // B1 (pre-paid-readiness): reservations of calls that were attempted but failed (the provider may have billed them;
  // NOT in `cost`); the pool adds them to its charged total. reserve_basis: the per-call bound and this cell's cap.
  unsettled: ledger.unsettled,   // unrounded: rounding must never shrink a charge
  ...(MAX_RESERVE !== null ? { reserve_basis: { max_body_bytes: +MAX_BODY_BYTES, max_call_reserve_usd: +MAX_RESERVE.toFixed(10),
                                                per_cell_cap: PERCELL, cap_usd: CAP } } : {}),
  // Accuracy labels (battery-wave-launch 1(b); substrate_keys.mjs accuracySource/accuracyBasis), appended last: who
  // supplied the rule pick (host-computed | port-reported | guest-reported) and the scoring basis (schelling: rule
  // agreement, provisional; else accuracy_kind).
  accuracy_source: accuracySource(KIND), accuracy_basis: accuracyBasis(SEAM, accuracy_kind),
  // native / wasm-cmd: stdout is the ASK channel, so a port could print a second (fake) END line; the metric is the LAST
  // END line's (native_augmented_host.mjs) and a row whose port printed more than one is flagged (absent otherwise).
  ...(result.endLines > 1 ? { anomaly: { end_lines: result.endLines } } : {}),
  // P4 per-cell aggregates of rowDiagnostics (cell_diagnostics.mjs header): finish_reason_counts,
  // native_finish_reason_counts, reasoning_tokens_sum, reasoning_tokens_reported, reasoning_present_calls,
  // failure_label_counts. null = unknowable here (no receipts: stub, or live without --metadata), never 0.
  ...DIAG.aggregate(),
  // calls whose prompt shape cell_diagnostics.promptShape did not recognise (failure_label null for them); absent when 0.
  // Not an `anomaly` (that field flags cell integrity and is counted by the aggregators).
  ...(DIAG.unknownPrompts() > 0 ? { diag_unknown_prompts: DIAG.unknownPrompts() } : {}),
  // Model-substrate WASM switch stamps (wasm_switch.mjs wasmStamps), appended last: the mode and its source, whether the
  // engine enforced bounds (wasm-cmd on wasmtime only), the runner, os_sandbox "unverified", and the ack / relaxation.
  ...wasmStamps(WASM, WSUB ?? { key: SUB, kind: KIND, runner: KIND === "wasm-cmd" ? RUNNER : null, enforced: false, ack: false }, WASM && WASM.relaxation),
}));

// --- WASM (string-ABI guest via the node host) ---------------------------------------------------
async function runWasm(dir) {   // the shared runner (wasm_cell.mjs) — same host, WASI stub and instantiation as before
  const { world, last } = await runWasmCell({ dir, seam: SEAM, seed: SEED, ticks: TICKS, backend,
    worldOpts: { promptMode: PROMPT_MODE, capture: CAPTURE, contentless: CONTENTLESS, ...(SEAM === "cda" ? { strategy: STRATEGY } : {}) } });
  const c = world.ctx;
  return { metric: last ? primaryMetric(last.scalars) : null, calls: c.backendCalls || 0, accepted: c.llmAccepted || 0,
           captures: c.captures, fallbacks: c.fallbacks || 0, accN: c.accN || 0, agree: c.agree || 0, chanceSum: c.chanceSum || 0 };
}

// --- wasm-cmd (wasip1 command module over the stdio ASK protocol; P0-CMD-*) -------------------------------------------
// Same mediation as the native branch (runNativeAugmented), same per-seam args as the native port (spec.argsFrom).
// node: node:wasi via wasi_cmd_runner.mjs — NOT a sandbox (Node docs); empty env, no preopens is runner policy.
// wasmtime: the pinned grant + fuel/memory/timeout of wasmtime_cmd_runner.mjs (assertGrantFlags checks the shape).
async function runCmd(spec) {
  const na = await import(pathToFileURL(resolve(HERE, "native_augmented_host.mjs")).href);
  const reg = (na.NATIVE_AUGMENTED[spec.argsFrom] || {})[SEAM];
  if (!reg) throw new Error(`no ${spec.argsFrom} ${SEAM} registry entry for ${SUB}`);
  const wasm = resolve(ROOT, spec.dir, `${SEAM}.wasm`);
  if (!existsSync(wasm)) throw new Error(`wasm-cmd artifact absent: ${spec.dir}/${SEAM}.wasm`);
  const tail = [...(reg.args || []), "--steps", String(TICKS), "--seed", String(SEED)];
  let bin, argv;
  if (RUNNER === "wasmtime") {
    const { wasmtimeInvocation } = await import(pathToFileURL(resolve(HERE, "wasmtime_cmd_runner.mjs")).href);
    ({ bin, argv } = wasmtimeInvocation(wasm, tail, { timeout: WASMTIME_TIMEOUT }));
  } else { bin = process.execPath; argv = [resolve(HERE, "wasi_cmd_runner.mjs"), wasm, ...tail]; }
  const r = await na.runNativeAugmented(bin, argv, backend, { promptMode: PROMPT_MODE, capture: CAPTURE, contentless: CONTENTLESS });
  return { metric: primaryMetric(r.metrics), calls: r.asks, accepted: r.accepted, captures: r.captures,
           accN: r.accN, agree: r.agree, chanceSum: r.chanceSum, exitCode: r.code, endLines: r.endLines,
           // a clean exit with no END line (no metrics: the module never finished) is a failure too (PR #43 follow-up)
           ...(r.code !== 0 || r.stdinError ? { error: `wasm-cmd exit ${r.code}${r.stdinError ? `; host stdin ${r.stdinError}` : ""}` }
             : !(r.endLines > 0) ? { error: "wasm-cmd module printed no END line" } : {}) };
}

// --- wasm-inguest (model-guest component via inguest_cell.mjs; P0-HOST) ------------------------------------------------
// The guest runs the port with the native port's per-seam args; each decider.ask is rebuilt into the canonical ASK
// line and mediated by the shared mediateAskLine. The BUILD-INFO.json `lang` must match the key (fail closed: a js
// build never runs as endojs-guest). The ledger's per-cell cap binds every ask (per-process = per-guest; Layer 5);
// handle cap = inguest_cell.mjs default (1024 >= the 720 the schelling components need).
async function runInGuest(spec) {
  const ig = await import(pathToFileURL(resolve(HERE, "inguest_cell.mjs")).href);
  const na = await import(pathToFileURL(resolve(HERE, "native_augmented_host.mjs")).href);
  const reg = (na.NATIVE_AUGMENTED[spec.argsFrom] || {})[SEAM];
  if (!reg) throw new Error(`no ${spec.argsFrom} ${SEAM} registry entry for ${SUB}`);
  const infoPath = resolve(ROOT, spec.dir, "BUILD-INFO.json");
  const info = existsSync(infoPath) ? JSON.parse(readFileSync(infoPath, "utf8")) : null;
  if (!info || info.lang !== spec.buildLang) throw new Error(`${spec.dir}/BUILD-INFO.json lang ${JSON.stringify(info && info.lang)} != ${spec.buildLang}`);
  const tdir = resolve(ROOT, spec.dir, "transpiled", spec.singleComponent ? "model" : SEAM);
  if (!existsSync(tdir)) throw new Error(`in-guest artifact absent: ${spec.dir}/transpiled/${spec.singleComponent ? "model" : SEAM}`);
  const base = await ig.loadModelGuest(tdir);
  let instantiate = base;
  if (spec.socketsDeny) {   // componentize-py imports wasi:sockets/*; deny-only entries (Layer 5), as compare_inguest_python.mjs
    const { makeSocketsDeny } = await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-sockets-deny.mjs")).href);
    const deny = makeSocketsDeny();
    instantiate = (imports) => base({ ...deny, ...imports });
  }
  const tail = [...(reg.args || []), "--steps", String(TICKS), "--seed", String(SEED)];
  const r = await ig.runInGuestCell({ instantiate, args: tail, backend, promptMode: PROMPT_MODE, capture: CAPTURE, contentless: CONTENTLESS });
  // C8 (@security 2026-11-19): a guest's own error text can carry absolute build-time paths; sanitize before any row.
  const guestError = r.guestError == null ? r.guestError : sanitizeText(String(r.guestError), { root: ROOT, tmp: tmpdir() });
  return { metric: primaryMetric(r.metrics), calls: r.asks, accepted: r.accepted, captures: r.captures,
           accN: r.accN, agree: r.agree, chanceSum: r.chanceSum,
           inguest: { code: r.code, guest_error: guestError, accuracy_provenance: r.accuracyProvenance, minted: r.minted,
                      refused_mints: r.refusedMints, charged: r.charged, budget_denied: r.budgetDenied,
                      revoked_denied: r.revokedDenied, malformed: r.malformed, rebuild_errors: r.rebuildErrors },
           ...(r.code !== 0 ? { error: `guest: ${String(guestError).slice(0, 100)}` } : {}) };
}
