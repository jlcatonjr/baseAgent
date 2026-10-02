// paid_cell.mjs — run ONE paid schelling cell (substrate × model × seed) and print a JSON result line.
// Isolated per-process so the pool (paid_schelling.mjs) can run many concurrently; inside a cell the
// OpenRouter calls are synchronous (curl). Hard per-cell call cap + a cap-USD guard keep a cell bounded.
//
// Usage: node paid_cell.mjs --substrate c-wasm --model mistral-nemo --seed 3 [--ticks 40] [--percell 400] [--cap 30]
//
// cda seam (P5, WASM substrates only): --seam cda [--strategy ZI-C] (ZI-C only; any other strategy is refused). One cda tick = one activation
// round (40 traders; each active trader's quote is one value-seam call). The A12/P2 backend opt-ins are exposed as
// flags (defaults leave every existing cell unchanged): --provider <slug> (pin one upstream provider, fallbacks off),
// --temperature-null (omit temperature), --metadata (X-OpenRouter-Metadata receipts: served provider, response model,
// reported cost; emitted as `receipts`).
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { makeLedger, makeBackend, BATTERY_MODELS } from "./openrouter_backend.mjs";
import { runWasmCell, assertCdaSeamStrategy } from "./wasm_cell.mjs";
import { ACCURACY_KIND } from "../../wasm/demo/decision-accuracy.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const SUB = flag("substrate"), MODELKEY = flag("model"), SEED = +flag("seed", 0);
const TICKS = +flag("ticks", 40), PERCELL = +flag("percell", 400), CAP = +flag("cap", 30);
const SEAM = flag("seam", "schelling");   // schelling | sugarscape | zi | dga (node path) | cda (WASM substrates)
const STRATEGY = flag("strategy", "ZI-C"); // cda only
// The cda LLM seam is ZI-C only (see wasm_cell.mjs assertCdaSeamStrategy): refuse anything else before any call.
if (SEAM === "cda") {
  try { assertCdaSeamStrategy(STRATEGY); }
  catch (e) { console.log(JSON.stringify({ seam: SEAM, strategy: STRATEGY, error: String(e.message), calls: 0, cost: 0 })); process.exit(2); }
}
// primary headline metric per seam, from the driver's generic metrics/scalars dict (best-effort). cda: the mean
// per-period efficiency so far (null until a period completes).
const primaryMetric = (o) => !o ? null : ("mean_efficiency" in o) ? o.mean_efficiency
  : (o.segF ?? o.segregation ?? o.population ?? o.mean_price ?? o.ce_price ?? o.gini ?? Object.values(o)[0]);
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
const PROMPT_REGIME = CONTENTLESS ? "contentless" : "informed";

const WASM_DIR = {   // transpiled guest bundles (jco) for the string-ABI WASM guests
  "python-wasm": "wasm/wasm-artifacts/python-augmented-transpiled",
  "c-wasm": "wasm/wasm-artifacts/ccpp-augmented-transpiled",
  "cpp-wasm": "wasm/wasm-artifacts/cxx-augmented-transpiled",
  "rust-wasm": "wasm/wasm-artifacts/rust-augmented-transpiled",
  "endojs-wasm": "wasm/wasm-artifacts/endojs-augmented-transpiled",
};

const model = BATTERY_MODELS.find((m) => m.key === MODELKEY);
if (!model) { console.error("unknown model " + MODELKEY); process.exit(2); }
const ledger = makeLedger({ capUSD: CAP, perCellCap: PERCELL });
ledger.startCell();
const backendOpts = { ...(PROVIDER ? { provider: PROVIDER } : {}), ...(TEMPERATURE_NULL ? { temperature: null } : {}),
                      ...(METADATA ? { metadata: true } : {}) };
const backend = makeBackend(model, ledger, backendOpts);   // per-model maxTokens from BATTERY_MODELS; opt-ins above

let result;
try {
  if (SUB in WASM_DIR) {
    result = await runWasm(WASM_DIR[SUB]);
  } else if (SEAM === "cda") {
    throw new Error(`seam cda runs on the WASM substrates only (${Object.keys(WASM_DIR).join(", ")})`);
  } else if (SUB === "julia-wasm") {
    const { runJuliaWasm } = await import(pathToFileURL(resolve(HERE, "julia_wasm_host.mjs")).href);
    const r = await runJuliaWasm(SEAM, SEED, TICKS, backend, { promptMode: PROMPT_MODE, contentless: CONTENTLESS });
    result = { metric: primaryMetric(r.scalars), calls: r.backendCalls, accepted: r.llmAccepted,
               accN: r.accN, agree: r.agree, chanceSum: r.chanceSum };
  } else {   // native compiled + endojs-native — stdio-mediated
    const na = await import(pathToFileURL(resolve(HERE, "native_augmented_host.mjs")).href);
    const reg = (na.NATIVE_AUGMENTED[SUB] || {})[SEAM];
    if (!reg) throw new Error(`no native-augmented ${SEAM} for ${SUB}`);
    const cmdIsPath = reg.cmd.includes("/");
    const cmd = cmdIsPath ? resolve(ROOT, reg.cmd) : reg.cmd;
    const pre = reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p));
    const r = await na.runNativeAugmented(cmd, [...pre, ...(reg.args || []), "--steps", String(TICKS), "--seed", String(SEED)], backend, { promptMode: PROMPT_MODE, capture: CAPTURE, contentless: CONTENTLESS });
    result = { metric: primaryMetric(r.metrics), calls: r.asks, accepted: r.accepted, captures: r.captures,
               accN: r.accN, agree: r.agree, chanceSum: r.chanceSum };
  }
} catch (e) { result = { error: String(e).slice(0, 120) }; }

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
  ...(CAPTURE && result.captures ? { captures: result.captures } : {}),
  ...(SEAM === "cda" ? { strategy: STRATEGY, fallbacks: result.fallbacks ?? 0, denied_kind: ledger.deniedKind } : {}),
  ...(PROVIDER || TEMPERATURE_NULL || METADATA ? { provider_pin: PROVIDER, temperature: TEMPERATURE_NULL ? null : 0 } : {}),
  ...(METADATA ? { receipts: ledger.receipts } : {}),
}));

// --- WASM (string-ABI guest via the node host) ---------------------------------------------------
async function runWasm(dir) {   // the shared runner (wasm_cell.mjs) — same host, WASI stub and instantiation as before
  const { world, last } = await runWasmCell({ dir, seam: SEAM, seed: SEED, ticks: TICKS, backend,
    worldOpts: { promptMode: PROMPT_MODE, capture: CAPTURE, contentless: CONTENTLESS, ...(SEAM === "cda" ? { strategy: STRATEGY } : {}) } });
  const c = world.ctx;
  return { metric: last ? primaryMetric(last.scalars) : null, calls: c.backendCalls || 0, accepted: c.llmAccepted || 0,
           captures: c.captures, fallbacks: c.fallbacks || 0, accN: c.accN || 0, agree: c.agree || 0, chanceSum: c.chanceSum || 0 };
}
