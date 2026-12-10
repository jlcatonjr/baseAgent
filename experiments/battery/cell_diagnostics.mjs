// cell_diagnostics.mjs — per-CELL aggregates of failure_labels.mjs rowDiagnostics() (per CALL), for paid_cell.mjs rows.
//
// Reader: anyone reading a battery row's diagnostic fields or wiring them. A library: no CLI, no side effects on
// import, no key, no network. Diagnostic only: nothing here alters a request, a reply, format_ok or any existing field.
//
// How the per-call inputs are obtained WITHOUT editing openrouter_backend.mjs: observeDiagnostics() wraps the cell's
// backend (live or stub) in a pass-through answer(prompt, ...rest) that forwards every argument unchanged and returns
// the inner reply unchanged. Per call it reads only what the backend already exposes:
//   - reached / answered: ledger.calls went up by one (the llm_calls / format_ok denominator; a denied or failed call
//     never reached the model and is not a diagnosed call);
//   - meta: the receipt the call pushed onto ledger.receipts (metadata / strictProfile path only; null otherwise);
//   - n / value range: read back from the prompt the host built (promptShape below; the host's prompt templates are
//     native_augmented_host.mjs buildSchellingPrompt / mediateAskLine and wasm/demo/model-hosts.mjs).
// Per seam (rowDiagnostics(meta, reply, n, {maxTokens, grid, maxIndex})):
//   index seams (schelling, sugarscape, dga; bare-count, rich, notool, described prompts): n = the option count,
//     grid = null (there is no price grid on an index seam), maxIndex = n - 1;
//   value seams (zi, cda price prompt "between lo and hi (inclusive)"): usability is the battery's own value parser
//     (parseIntInRangeStrict(reply, lo, hi)); a usable reply gets failure_label null. An unusable one is labelled
//     with n = 0 (no reply is an index) and grid = {low: lo, high: hi, step: 1}, maxIndex = hi - lo, so an
//     out-of-range integer is out_of_range_other and every other shape gets its descriptive label.
//   A prompt whose shape is not recognised: meta fields are still counted, failure_label is null, and the call is
//     counted (paid_cell.mjs stamps `diag_unknown_prompts` after the aggregates when > 0; not an `anomaly`).
// maxTokens: the model profile's (BATTERY_MODELS maxTokens, as makeBackend uses it); null for jev (no token cap).
//
// Aggregates (null = unknowable in this cell, never a stand-in for 0):
//   finish_reason_counts / native_finish_reason_counts  {reason: n} over the REPORTED strings; null when no diagnosed
//     call carried a receipt (stub, or a live cell without --metadata). With receipts, unreported calls are not keys.
//   reasoning_tokens_sum      sum over calls that reported reasoning_tokens; null when none did (absent != 0).
//   reasoning_tokens_reported the number of calls that reported reasoning_tokens (0 when none).
//   reasoning_present_calls   calls whose receipt said reasoning_present === true; null when no call reported the boolean.
//   failure_label_counts      {label: n} over unusable replies; {} when every diagnosed reply was usable (or none ran).
//     Computable from the reply alone, so it is never null; without a receipt the cap and reasoning evidence are
//     unknown (label(): empty_other, not empty_at_cap; reasoning_leak only from a <think tag).
import { rowDiagnostics } from "./failure_labels.mjs";
import { parseIntInRangeStrict } from "./native_augmented_host.mjs";

const BARE = /^Choose one of (\d+) legal options; reply ONLY an integer index in \[0,-?\d+\]\.$/;
const VALUE = /Reply with ONLY a single integer between (-?\d+) and (-?\d+) \(inclusive\)\.$/;
const OPTION = /^(\d+): /;

// -> { kind: "index", n } | { kind: "value", lo, hi } | null (unrecognised).
export function promptShape(prompt) {
  const s = String(prompt ?? "");
  const lines = s.split("\n");
  const bare = BARE.exec(lines[0]);
  if (bare) return { kind: "index", n: Number(bare[1]) };
  const v = VALUE.exec(s);
  if (v && /^You are a .+ in a continuous double auction\./.test(lines[0])) {
    const lo = Number(v[1]), hi = Number(v[2]);
    return Number.isSafeInteger(lo) && Number.isSafeInteger(hi) && hi >= lo ? { kind: "value", lo, hi } : null;
  }
  let n = 0;   // option lines "k: ..." numbered contiguously from 0
  for (const line of lines) {
    const m = OPTION.exec(line);
    if (m && Number(m[1]) === n) n++;
  }
  return n > 0 ? { kind: "index", n } : null;
}

// One call's rowDiagnostics with the seam's n / grid / maxIndex (see the header). shape null -> failure_label null.
export function callDiagnostics(meta, reply, shape, { maxTokens = null } = {}) {
  if (shape && shape.kind === "index")
    return rowDiagnostics(meta, reply, shape.n, { maxTokens, grid: null, maxIndex: Math.max(0, shape.n - 1) });
  if (shape && shape.kind === "value") {
    const d = rowDiagnostics(meta, reply, 0, { maxTokens, grid: { low: shape.lo, high: shape.hi, step: 1 }, maxIndex: shape.hi - shape.lo });
    if (parseIntInRangeStrict(reply, shape.lo, shape.hi) !== null) d.failure_label = null;
    return d;
  }
  const d = rowDiagnostics(meta, reply, 0, { maxTokens });
  d.failure_label = null;
  return d;
}

// The five row aggregates (in row order) from per-call records { diag, hasReceipt }.
export function aggregateDiagnostics(records) {
  const count = (obj, k) => { obj[k] = (obj[k] || 0) + 1; };
  const anyReceipt = records.some((r) => r.hasReceipt);
  const fr = anyReceipt ? {} : null, nfr = anyReceipt ? {} : null, fl = {};
  let rtSum = 0, rtN = 0, rpTrue = 0, rpKnown = 0;
  for (const { diag: d } of records) {
    if (fr && typeof d.finish_reason === "string") count(fr, d.finish_reason);
    if (nfr && typeof d.native_finish_reason === "string") count(nfr, d.native_finish_reason);
    if (Number.isInteger(d.reasoning_tokens)) { rtSum += d.reasoning_tokens; rtN++; }
    if (typeof d.reasoning_present === "boolean") { rpKnown++; if (d.reasoning_present) rpTrue++; }
    if (typeof d.failure_label === "string") count(fl, d.failure_label);
  }
  return { finish_reason_counts: fr, native_finish_reason_counts: nfr,
           reasoning_tokens_sum: rtN ? rtSum : null, reasoning_tokens_reported: rtN,
           reasoning_present_calls: rpKnown ? rpTrue : null, failure_label_counts: fl };
}

// Wrap `backend` (answer(prompt, ...rest) -> string, total) so each answered call is diagnosed. The returned backend
// has the same own properties (slug, the stub's `prompts`, ...) and an answer() that forwards its arguments unchanged
// and returns the inner reply unchanged; diagnosis never throws into the caller.
export function observeDiagnostics(backend, ledger, { maxTokens = null } = {}) {
  const records = [];
  let unknown = 0;
  const wrapped = {
    ...backend,
    answer(prompt, ...rest) {
      const calls0 = ledger.calls, rec0 = ledger.receipts.length;
      const text = backend.answer(prompt, ...rest);
      try {
        if (ledger.calls === calls0 + 1) {
          const hasReceipt = ledger.receipts.length > rec0;
          const meta = hasReceipt ? ledger.receipts[ledger.receipts.length - 1] : null;
          const shape = promptShape(prompt);
          if (!shape) unknown++;
          records.push({ diag: callDiagnostics(meta, text, shape, { maxTokens }), hasReceipt });
        }
      } catch { /* diagnostic only: never disturb the call */ }
      return text;
    },
  };
  return { backend: wrapped, records, aggregate: () => aggregateDiagnostics(records), unknownPrompts: () => unknown };
}
