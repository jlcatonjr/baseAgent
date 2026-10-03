// failure_labels.mjs — the JS port (P4, battery backend parity) of the harness's screen failure labels
// (experiments/agenticcapital_production/failure_labels.py on branch ac-harness-a12-v3), for INDEX answers only.
// Diagnostic only: it never decides usability, never changes format_ok, and nothing in the battery halts on it.
//
// base(reply, n) -> { index, reason }: the experiment's classify_reply reasons ("empty" | "out_of_range" |
//   "unparseable"; reason null for a usable reply). Usability is the battery's own strict parser
//   (tests/parse_index_ref.mjs parseIndex, inlined as native_augmented_host.mjs parseIndexStrict): a reply is
//   usable exactly when that parser accepts it, so a label is given exactly to the replies the battery rejects.
// label(reply, n, opts) -> { base, label }: the descriptive second axis (both null for a usable reply). For an
//   unusable reply the first rule that matches gives the label (precedence as in the Python module):
//     1. reasoning_leak            meta.reasoning_present === true, or meta.reasoning_tokens > 0, or a `<think` tag;
//     2. empty_at_cap / empty_other  the stripped reply is empty, at the token cap or not (unknown counts as not);
//     3. out_of_range_grid_price / out_of_range_ambiguous / out_of_range_other  the strict integer is outside [0, n):
//        a grid price above maxIndex (default 20) / a grid price <= maxIndex (it could be an index) / anything else
//        (no grid, or an integer too long for Python's int()) ;
//     4. echoed_option_line        "11: bid 65";
//     5. index_with_punctuation    first token an integer then only punctuation ("1.", "3)");
//     6. marked_up_number          "**3**", "`3`", "[3]", "\"5\".";
//     7. visible_reasoning_cut / prose_complete  prose-led, cut at the cap or not (without cap evidence: cut unless
//        it ends in sentence punctuation);
//     8. other.
//   "At the cap": meta.finish_reason === "length" when a non-empty finish_reason is reported; otherwise
//   meta.completion_tokens >= maxTokens when both are integers; otherwise unknown.
// Shared fixture: experiments/harness/fixtures/failure_labels.json (byte-identical to the harness branch's copy);
// test: experiments/battery/test_failure_labels.mjs.
//
// Known non-parity with the Python labeller (none is exercised by the shared fixture):
//   - usability follows the battery's JS parser, not augment.llm_choice._strict_int: the Python parser reads only the
//     first 8192 characters and accepts Unicode decimal digits ("٣" is index 3 there, unparseable here); the JS
//     parser's trim()/split(/\s+/) whitespace set also differs from Python's str.isspace at the edges (U+001C-U+001F,
//     U+0085, U+FEFF). Where the parsers disagree on usability, base and label differ.
//   - JSON cannot tell 8 from 8.0 in JS: Python treats a float completion_tokens / max_tokens / grid bound as
//     "not an int" (cap unknown, grid ignored); here an integral float counts as an integer.
//   - The label regexes use Unicode classes chosen to approximate Python's re (\d = \p{Nd}; Python's whitespace set;
//     [^\W\d] = letters, Nl, No and "_"); rare code points (e.g. CJK numerals with a numeric value) may differ.
//
// Mapping to the framing sub-study's reply classes (framing_substudy/arms.mjs:77-93, classify(); not edited here).
// The two taxonomies answer different questions (arms.mjs: usable price/menu answer of a sub-study arm, with a
// lenient echo; this module: why an INDEX reply failed the strict parser), so the mapping is approximate:
//   arms "usable"            -> base null (label null); arms is laxer on menus only via "echo" below
//   arms "echo"              -> echoed_option_line ("0: bid 98" on a menu); a grid echo "bid 98" is prose-led here
//                               (visible_reasoning_cut / prose_complete), there is no grid answer type in this port
//   arms "empty"             -> empty_at_cap / empty_other (or reasoning_leak when meta reports reasoning)
//   arms "refusal"           -> prose_complete or visible_reasoning_cut (no refusal label; REFUSAL is not ported)
//   arms "cut_structure"     -> reasoning_leak for an unclosed <think> tag; an unclosed ``` fence -> other
//                               (or marked_up_number / prose labels by its first token)
//   arms "cut_before_number" -> visible_reasoning_cut when prose-led; reasoning_leak when the receipt reports
//                               reasoning (reasoning_present / reasoning_tokens > 0, which takes precedence); else other
//   arms "prose"             -> prose_complete / visible_reasoning_cut, index_with_punctuation, marked_up_number,
//                               out_of_range_* or other, by the reply's shape
//   arms flags "menu_reply_is_a_price" ~ out_of_range_grid_price (a listed price above maxIndex) or
//              out_of_range_ambiguous (a price that is also a possible index); "price_reply_is_an_index" has no
//              counterpart (this port labels index answers only).
//
// Import of the parser: parseIndex is imported from ./tests/parse_index_ref.mjs DELIBERATELY. That file is the
// canonical cross-host reference (the source of truth that native_augmented_host.mjs and wasm/demo/model-hosts.mjs
// inline), so usability here is by construction the battery's rule; it is not a test-only helper leaking into
// production code. strictToken() below duplicates its token rule (without the range check, which out_of_range
// needs); test_failure_labels.mjs asserts the two agree so they cannot drift.
//
// Null vs omitted (the convention the P4 fields follow end to end):
//   - receipts (openrouter_backend.mjs chatReplyMeta) OMIT finish_reason / native_finish_reason / reasoning_tokens
//     when the API does not report them; reasoning_present is always present on a metadata receipt;
//   - rowDiagnostics() returns finish_reason / native_finish_reason / reasoning_present as NULL when absent;
//   - reasoning_tokens is OMITTED in both (receipt and row) unless reported as a non-negative integer
//     (absent != 0: neither a 0 nor a null stands in for "not reported").
//
// Status: rowDiagnostics() is STAGED, not wired. Row wiring is done by baseagent-26 in paid_cell.mjs after P4 merges
// (agreed 2 Oct), appending the fields after accuracy_source / accuracy_basis; nothing in this branch calls it.
import { parseIndex } from "./tests/parse_index_ref.mjs";

export const LABELS = ["reasoning_leak", "empty_at_cap", "empty_other", "out_of_range_grid_price", "out_of_range_ambiguous",
  "out_of_range_other", "echoed_option_line", "index_with_punctuation", "marked_up_number", "visible_reasoning_cut",
  "prose_complete", "other"];   // in precedence order
export const BASES = ["empty", "out_of_range", "unparseable"];
export const MAX_INDEX = 20;    // Experiment 1's menus have at most 21 options (0..20)
const PY_INT_MAX_DIGITS = 4300; // Python's default int() string-conversion limit (a longer integer raises ValueError)

// Python's str.isspace set (also re's \s for str patterns).
const WS = "\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const pyStrip = (s) => s.replace(new RegExp(`^[${WS}]+|[${WS}]+$`, "gu"), "");
const pyFirstToken = (s) => (s ? s.split(new RegExp(`[${WS}]+`, "u"))[0] : "");

const THINK = /<think/iu;      // Python re.I also folds a few code points JS does not (e.g. dotless ı)
const ECHO = new RegExp(`^-?\\p{Nd}+[${WS}]*:[${WS}]*[^${WS}]`, "u");
const PUNCT = /^-?\p{Nd}+[.,;:!?)\]]+$/u;
const MARKUP = new RegExp(`^([*_\`"'\\[(]+)[${WS}]*-?\\p{Nd}+[${WS}]*([*_\`"')\\]]+)[.,;:!?]*$`, "u");
const PROSE_LEAD = /^[\p{L}\p{Nl}\p{No}_]|^[#*_>\-]/u;
const SENTENCE_END = /[.!?]["')\]*_`]*$/u;

const isInt = (v) => typeof v === "number" && Number.isInteger(v);
const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

// The battery parser's strict token (same rule as parseIndex, no range check): the /^-?\d+$/ token string,
// or null when the reply has no strict integer. Exported for the drift test only.
export function strictToken(raw) {
  if (raw == null) return null;
  let s = String(raw);
  if (s === "") return null;
  s = s.replace(/<think(?:ing)?>[\s\S]*?<\/think(?:ing)?>/i, "");
  s = s.replace(/```[a-zA-Z]*\n?/g, "").replace(/```/g, "");
  s = s.trim();
  if (s === "") return null;
  const TOK = /^-?\d+$/;
  if (TOK.test(s)) return s;
  const first = s.split(/\s+/)[0];
  return TOK.test(first) ? first : null;
}
// The strict integer as a BigInt (exact for any length), or undefined when it is too long for Python's int().
function strictValue(tok) {
  return tok.replace(/^-/, "").length > PY_INT_MAX_DIGITS ? undefined : BigInt(tok);
}

// classify_reply: { index, reason }. Total for any input (null/undefined read as "").
export function base(reply, n) {
  const r = reply == null ? "" : String(reply);
  const p = parseIndex(r, n);
  if (p !== "") return { index: Number(p), reason: null };
  if (pyStrip(r) === "") return { index: null, reason: "empty" };
  return { index: null, reason: strictToken(r) !== null ? "out_of_range" : "unparseable" };
}

export function atCap(meta, maxTokens) {
  const m = isObj(meta) ? meta : {};
  const fr = m.finish_reason;
  if (typeof fr === "string" && fr) return fr === "length";
  if (isInt(m.completion_tokens) && isInt(maxTokens)) return m.completion_tokens >= maxTokens;
  return null;
}

function reasoning(reply, meta) {
  const m = isObj(meta) ? meta : {};
  const rt = m.reasoning_tokens;
  return m.reasoning_present === true || (typeof rt === "number" && rt > 0) || THINK.test(reply);
}

function inGrid(v, grid) {
  if (grid == null) return false;
  if (isObj(grid)) {
    const { low, high, step } = grid;
    if (![low, high, step].every(isInt) || step <= 0) return false;
    const lo = BigInt(low), hi = BigInt(high), st = BigInt(step);
    return lo <= v && v <= hi && (v - lo) % st === 0n;
  }
  if (Array.isArray(grid) || grid instanceof Set) {
    for (const g of grid) if (isInt(g) && BigInt(g) === v) return true;
  }
  return false;
}

// (base, label) for one reply: { base: null, label: null } when usable. `grid` is {low, high, step} or a collection
// of prices; `maxIndex` is the largest option index of any menu. Total: never throws.
export function label(reply, n, { meta = null, maxTokens = 8, grid = null, maxIndex = MAX_INDEX } = {}) {
  const r = reply == null ? "" : String(reply);
  const why = base(r, n).reason;
  if (why === null) return { base: null, label: null };
  const s = pyStrip(r);
  const cap = atCap(meta, maxTokens);
  const out = (lab) => ({ base: why, label: lab });
  if (reasoning(r, meta)) return out("reasoning_leak");
  if (!s) return out(cap ? "empty_at_cap" : "empty_other");
  if (why === "out_of_range") {
    const tok = strictToken(r);
    const v = tok === null ? undefined : strictValue(tok);
    if (v === undefined || !inGrid(v, grid)) return out("out_of_range_other");
    return out(v > BigInt(maxIndex) ? "out_of_range_grid_price" : "out_of_range_ambiguous");
  }
  const tok = pyFirstToken(s);
  if (ECHO.test(s)) return out("echoed_option_line");
  if (PUNCT.test(tok)) return out("index_with_punctuation");
  if (MARKUP.test(tok) || MARKUP.test(s)) return out("marked_up_number");
  if (PROSE_LEAD.test(s)) {
    const cut = cap !== null ? cap : !SENTENCE_END.test(s);
    return out(cut ? "visible_reasoning_cut" : "prose_complete");
  }
  return out("other");
}

// The diagnostic fields a row builder can append (after the historical fields) for one reply on the metadata /
// strictProfile path, from that call's receipt (`meta`, as openrouter_backend.mjs pushes it onto ledger.receipts).
// finish_reason / native_finish_reason: the reported string, else null. reasoning_tokens: ONLY when reported as a
// non-negative integer (absent != 0). reasoning_present: the receipt's boolean, else null (no receipt). failure_label:
// the label of an unusable index reply, else null. Never alters the reply, format_ok or any existing field.
export function rowDiagnostics(meta, reply, n, { maxTokens = 8, grid = null, maxIndex = MAX_INDEX } = {}) {
  const m = isObj(meta) ? meta : {};
  const str = (v) => (typeof v === "string" ? v : null);
  const d = { finish_reason: str(m.finish_reason), native_finish_reason: str(m.native_finish_reason) };
  if (isInt(m.reasoning_tokens) && m.reasoning_tokens >= 0) d.reasoning_tokens = m.reasoning_tokens;
  d.reasoning_present = typeof m.reasoning_present === "boolean" ? m.reasoning_present : null;
  let lab = null;
  try { lab = label(reply, n, { meta: m, maxTokens, grid, maxIndex }).label; } catch { lab = null; }
  d.failure_label = lab;
  return d;
}
