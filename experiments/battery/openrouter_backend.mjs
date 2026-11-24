// openrouter_backend.mjs — node OpenRouter ModelBackend for the paid multi-substrate battery.
//
// Canonical harness backend: augment/backends/openrouter.py; this battery copy is frozen for reproducibility
// (A12 added only opt-in options, the Jev cost fix and the pre-call spend reservation).
//
// Provides `answer(prompt) -> string` (the seam every host expects), for the 4 chat models via
// /api/v1/chat/completions and jev via /api/alpha/decisions. Mirrors run_inloop.py's request shapes and
// its @security discipline: the API key lives ONLY in the Authorization header (never on argv/proctable);
// it is read once from .env (openrouter_API_KEY), lazily on the first live call (never at import), and never
// echoed; the process environment is consulted only with BATTERY_ALLOW_ENV_KEY=1 (see readKey).
// EXACT cost from the API's usage tokens x per-million prices. A shared LEDGER enforces a HARD global spend cap and a per-cell call cap —
// fail-closed: once the cap is hit, `answer` throws and the caller degrades to the rule. Each call first
// RESERVES a conservative cost (request bytes + 64 as input tokens x the prompt price, plus maxTokens x the
// completion price; Jev: (request bytes + JEV_INPUT_OVERHEAD_TOKENS) x the prompt price) and is refused if
// spent + unsettled + that reservation would exceed capUSD. All in LIST-price USD (the ppM/cpM below).
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");

// The key source is ROOT/.env, read first. The process environment (OPENROUTER_API_KEY) is a fallback ONLY when the
// operator opts in with BATTERY_ALLOW_ENV_KEY=1 (F1: an ambient env key must not silently fund a battery run);
// otherwise a missing .env key is refused with a pointer to .env.
export const ALLOW_ENV_KEY_ENV = "BATTERY_ALLOW_ENV_KEY";
function readKey() {   // call only through liveKey(): importing this module must not read .env
  // .env line: openrouter_API_KEY=... (also accept OPENROUTER_API_KEY). Never logged.
  let env = "";
  try { env = readFileSync(resolve(ROOT, ".env"), "utf8"); } catch {}
  for (const line of env.split(/\r?\n/)) {
    const m = line.match(/^\s*(?:export\s+)?(openrouter_API_KEY|OPENROUTER_API_KEY)\s*=\s*(.+?)\s*$/);
    if (m) return m[2].replace(/^["']|["']$/g, "");
  }
  if (process.env[ALLOW_ENV_KEY_ENV] === "1" && process.env.OPENROUTER_API_KEY) return process.env.OPENROUTER_API_KEY;
  throw new Error(`no OpenRouter key in ${resolve(ROOT, ".env")} (openrouter_API_KEY=...); the environment is used only with ${ALLOW_ENV_KEY_ENV}=1`);
}
// The same reader, for reconcile_spend.mjs's single key-info GET (additive export, 2026-10-04: no request here changes).
// Never log its result; pass it to curl only via `--config -` on stdin, as postJSON does.
export const readOpenRouterKey = () => readKey();

// Shared spend/limit ledger. capUSD is a HARD stop; perCellCap limits calls within one cell.
// `deniedKind` records WHY a call was refused (global-cap / per-cell-cap / backend-unavailable / error) —
// observability so a run that silently degrades to the rule is visible, not hidden (mirrors run_inloop's
// CapabilityManager denial accounting).
// maxReserveUSD (opt-in; null = the historical ledger): a call whose pre-call reservation exceeds it is refused
// ("reserve-over-bound"). paid_schelling.mjs sets it (via paid_cell.mjs --max-body-bytes) to maxCallReserveUSD, so a
// cell's spend is bounded by perCellCap x maxReserveUSD, the amount the pool charges a killed cell.
export function makeLedger({ capUSD = 30, perCellCap = 400, maxReserveUSD = null } = {}) {
  // receipts: filled ONLY by backends built with the opt-in `metadata: true` (served provider, model version,
  // the API's reported usage.cost) — empty otherwise, so default runs are unchanged.
  return { capUSD, perCellCap, maxReserveUSD, spent: 0, calls: 0, denied: 0, deniedKind: {}, cell: { calls: 0 }, ptoks: [], ctoks: [],
           receipts: [],
           // unsettled: reservations of calls that failed after being attempted (the provider may have billed
           // them). Counted against capUSD with `spent`; `spent` itself stays the reported/priced actual cost.
           unsettled: 0,
           // unpriced: answered calls whose response carried no usable `usage` (booked into `unsettled`, cost 0).
           unpriced: 0,
           startCell() { this.cell = { calls: 0 }; this.ptoks = []; this.ctoks = []; },
           // ptok/ctok = usage.prompt_tokens / completion_tokens for this call. Collected per cell for the
           // context-bloat metric (input) AND full token accounting per model (input+output). Both are
           // already fetched for cost — persisting them is free. context_fraction/totals derived downstream.
           note(cost, ptok, ctok) { this.spent += cost; this.calls++; this.cell.calls++; if (ptok) this.ptoks.push(ptok); if (ctok) this.ctoks.push(ctok); },
           deny(kind) { this.denied++; this.deniedKind[kind] = (this.deniedKind[kind] || 0) + 1; },
           tripped() { return this.spent + this.unsettled >= this.capUSD; },
           fits(reserveUSD) { return this.spent + this.unsettled + reserveUSD <= this.capUSD; } };
}

// THE FAIL-CLOSED MEDIATION CONTRACT (single point of truth).
// `answer()` is a TOTAL function: it NEVER throws. On any guard (global/per-cell cap) or failure (curl
// error, non-JSON, API error, timeout) it records the reason and returns "" — which every driver already
// treats as "no valid answer -> use the rule". Callers therefore CANNOT crash the run by forgetting to
// catch; the guarantee lives here, once, not scattered across each host's mediation loop. This mirrors the
// python side's CapabilityManager._ask (verify-before-trust, fail-closed, denial accounting).
// `reserveUSD` is the pre-call reservation (see reserveChat / reserveJev); a non-finite or negative one is refused.
function mediate(ledger, reserveUSD, callFn) {
  if (ledger.tripped()) { ledger.deny("global-cap"); return ""; }
  if (ledger.cell.calls >= ledger.perCellCap) { ledger.deny("per-cell-cap"); return ""; }
  if (!(Number.isFinite(reserveUSD) && reserveUSD >= 0)) { ledger.deny("no-price"); return ""; }
  if (ledger.maxReserveUSD != null && !(reserveUSD <= ledger.maxReserveUSD)) { ledger.deny("reserve-over-bound"); return ""; }
  if (!ledger.fits(reserveUSD)) { ledger.deny("global-cap-reserve"); return ""; }
  try {
    const { text, cost, promptTokens, completionTokens, receipt, unpriced } = callFn();
    if (unpriced) {   // answered, but no usable usage: the spend is unknown -> booked as unsettled at its reservation
      ledger.unsettled += reserveUSD; ledger.unpriced++; ledger.note(0, 0, 0);
    } else ledger.note(cost, promptTokens, completionTokens);
    if (receipt) ledger.receipts.push(receipt);   // opt-in metadata only
    return text;
  } catch (e) {
    if (e && e.noKey) { ledger.deny("no-key"); return ""; }   // lazy key read failed: nothing was sent
    ledger.unsettled += reserveUSD;               // attempted: the provider may have billed it
    ledger.deny(/timeout|curl|HTTP|abort/i.test(String(e)) ? "backend-unavailable" : "error");
    return "";
  }
}

// Pre-call reservations (USD). Bytes bound tokens from above; a missing price makes the reservation NaN → refused.
export function reserveChat(body, ppM, cpM, maxTokens) {
  const bytes = Buffer.byteLength(JSON.stringify(body), "utf8");
  return ((bytes + 64) * Number(ppM) + Number(maxTokens) * Number(cpM)) / 1e6;
}
// Jev bills input tokens only (recorded jev cells: cost == input_tokens x ppM to within 1e-6, completion unbilled), but
// its input_tokens include a fixed server-side overhead beyond the request body: recorded means are ~314-327 tokens/call
// for ~223-byte contentless sugarscape bodies and ~343 for ~321-byte zi bodies (pre-paid-readiness B3, 2026-10-02). So
// "input tokens <= body bytes" is FALSE for short bodies; the reservation adds this margin (about 5x the largest mean excess seen, ~100 tokens; per-call maxima are not recorded).
export const JEV_INPUT_OVERHEAD_TOKENS = 512;
export function reserveJev(body, ppM) {
  return ((Buffer.byteLength(JSON.stringify(body), "utf8") + JEV_INPUT_OVERHEAD_TOKENS) * Number(ppM)) / 1e6;
}
// The largest reservation one call of BATTERY_MODELS entry `m` can make when its request body is at most
// maxBodyBytes (UTF-8): reserveChat / reserveJev evaluated at bytes = maxBodyBytes, with makeBackend's maxTokens.
//   chat: ((maxBodyBytes + 64) x ppM + maxTokens x cpM) / 1e6     jev: (maxBodyBytes + JEV_INPUT_OVERHEAD_TOKENS) x ppM / 1e6
// NaN for a missing price (the backend refuses such a call: "no-price"). Both reservations increase with bytes.
export function maxCallReserveUSD(m, maxBodyBytes) {
  const B = Number(maxBodyBytes);
  if (!m || !(Number.isInteger(B) && B > 0)) return NaN;
  if (m.jev) return m.ppM > 0 ? ((B + JEV_INPUT_OVERHEAD_TOKENS) * Number(m.ppM)) / 1e6 : NaN;
  return (m.ppM > 0 && m.cpM > 0) ? ((B + 64) * Number(m.ppM) + Number(m.maxTokens || 8) * Number(m.cpM)) / 1e6 : NaN;
}

// K10 step 4 (P6 follow-up): the key is read on the FIRST live call, not at module load, so importing this module
// (tests, the strict-profile helpers, a dry run) never reads .env. A read that fails is not cached; a successful one
// is kept for the process. The request bytes are unchanged: only WHEN the key is read moved.
// A missing key is refused as "no-key" before curl runs (no reservation is left unsettled: nothing was attempted).
let KEY = null;
function liveKey() {
  if (KEY === null) {
    try { KEY = readKey(); } catch (e) { throw Object.assign(new Error("no OpenRouter key"), { noKey: true }); }
  }
  return KEY;
}

// POST via curl — the sandbox routes egress through a filtering proxy that curl honors (node fetch does
// not) and, per run_inloop.py's @security discipline, the KEY goes through a curl `--config -` on stdin
// (NOT argv, so it never appears in ps/proctable); only the non-secret payload is on argv (-d).
// `headers` (optional, NON-secret only, e.g. X-OpenRouter-Metadata) go on argv; the key never does.
// `-q` MUST stay the FIRST argument: it stops curl reading ~/.curlrc, whose `data=`/`header=`/`url=` lines would
// otherwise alter the request after it was built (post-merge @adversarial B1). The request body is unchanged.
export function curlArgv(url, body, timeoutSec = 40, headers = {}) {
  const extra = [];
  for (const [k, v] of Object.entries(headers)) extra.push("-H", `${k}: ${v}`);
  return ["-q", "-sS", "-m", String(timeoutSec), url,
    "-H", "Content-Type: application/json", ...extra, "--config", "-", "-d", JSON.stringify(body)];
}
function postJSON(url, body, timeoutSec = 40, headers = {}) {   // fail-fast: a stalled call -> curl exits -> "" -> rule
  const cfg = `header = "Authorization: Bearer ${liveKey()}"\n`;
  const r = spawnSync("curl", curlArgv(url, body, timeoutSec, headers),
    { input: cfg, encoding: "utf8", maxBuffer: 16 * 1024 * 1024 });
  if (r.status !== 0) throw new Error(`curl exit ${r.status}: ${(r.stderr || "").slice(0, 100)}`);
  let d;
  try { d = JSON.parse(r.stdout); } catch { throw new Error(`bad JSON: ${(r.stdout || "").slice(0, 100)}`); }
  if (d.error) throw new Error(String(d.error).slice(0, 100));
  return d;
}

// A served string that echoes the key never reaches a receipt (post-merge @adversarial N6; the Python backend's
// recursive meta scrub): any string holding the loaded key becomes "***". Non-strings pass through unchanged.
export function scrubKey(v, key = KEY) {
  return (typeof v === "string" && typeof key === "string" && key && v.includes(key)) ? "***" : v;
}

// M1 (@security backlog, 2026-11-19): a capture's `raw` is reply text that the hosts cut to 512 characters
// (native_augmented_host.mjs, wasm/demo/model-hosts.mjs), so an echoed key can be split by the cut and a whole-key
// match would miss the part that remains. Here any KEY_FRAGMENT-character window of the loaded key redacts the string.
// Limit: a remnant shorter than the window is not caught. For an OpenRouter key the first 9 characters ("sk-or-v1-")
// are public, so up to 6 secret characters can remain. Nothing is redacted before a key is loaded: with no live call
// yet, nothing could echo one.
export const KEY_FRAGMENT = 16;
export function scrubKeyFragments(v, key = KEY, w = KEY_FRAGMENT) {
  if (typeof key !== "string" || key.length <= w) return scrubKey(v, key);
  if (typeof v !== "string") return v;
  for (let i = 0; i + w <= key.length; i++) if (v.includes(key.slice(i, i + w))) return "***";
  return v;
}
// Captures as the Node battery emits them in a cell row: each entry's `raw` is scrubbed, and every other field (n, lo,
// hi, malformed, denied) is unchanged. paid_cell.mjs calls it at its single emission point, which covers the Node
// hosts. The Python runner (run_inloop.py) scrubs its own captures.
export function scrubCaptures(caps, key = KEY) {
  if (!Array.isArray(caps)) return caps;
  return caps.map((c) => (c && typeof c === "object" && "raw" in c) ? { ...c, raw: scrubKeyFragments(c.raw, key) } : c);
}

// The served provider from `openrouter_metadata` (requires the X-OpenRouter-Metadata: enabled header): the last
// successful attempt, else the selected available endpoint, else the summary's `selected=`. Null if unknown.
export function servedProvider(j) {
  const md = j && j.openrouter_metadata;
  if (!md || typeof md !== "object") return null;
  const ok = (md.attempts || []).filter((a) => a && a.provider && (a.status === 200 || a.status == null));
  if (ok.length) return String(ok[ok.length - 1].provider);
  const sel = ((md.endpoints && md.endpoints.available) || []).filter((e) => e && e.selected && e.provider);
  if (sel.length === 1) return String(sel[0].provider);
  const m = /selected=([^,]+)/.exec(String(md.summary || ""));
  return m ? m[1].trim() : null;
}

// Request body of a chat call. OPT-IN options (defaults leave the historical body byte-identical):
//   provider: "<slug>"   pin one upstream provider, fallbacks off, parameters required;
//   temperature: null    omit temperature (for a model/provider that fixes its sampling).
export function chatBody(slug, prompt, { maxTokens = 64, temperature = 0, provider = null } = {}) {
  const body = { model: slug };
  if (temperature !== null && temperature !== undefined) body.temperature = temperature;
  body.max_tokens = maxTokens;
  body.usage = { include: true };
  body.messages = [{ role: "user", content: prompt }];
  if (provider) body.provider = { order: [provider], allow_fallbacks: false, require_parameters: true };
  return body;
}

// K1 X6 — the OPT-IN strict profile (the harness's frozen profile object, as augment/backends/openrouter.py takes it).
// No defaults: temperature and every sampling key are sent only when set (not null), `usage.include` is omitted, the
// provider is pinned with fallbacks off and parameters required, `reasoning` is supported, and a missing max_tokens
// or an unknown key is refused. The request parameters are canonically identical to the Python ChatBackend's
// (tests/test_request_parity_py_node.py), and the profile VALUES get the Python checks that need no snapshot
// (ranges, top_k, reasoning). The endpoint-snapshot and supported_parameters checks and the seal stay on the Python
// side: the node strict path has none of them.
const STRICT_KEYS = new Set(["provider", "slug", "temperature", "max_tokens", "reasoning", "top_p",
  "frequency_penalty", "presence_penalty", "top_k", "min_p", "seed_policy"]);
const STRICT_SAMPLING = ["temperature", "top_p", "frequency_penalty", "presence_penalty", "top_k", "min_p"];
const SEED_RULES = new Set(["call-identity-v1"]);
// The Python ChatBackend's profile VALUE checks that need no endpoint snapshot (post-merge @adversarial N3):
// the same ranges, top_k a non-negative integer, and the reasoning keys and values.
const STRICT_RANGE = { temperature: [0, 2], top_p: [0, 1], frequency_penalty: [-2, 2], presence_penalty: [-2, 2],
  min_p: [0, 1] };
const REASONING_KEYS = new Set(["effort", "max_tokens", "exclude", "enabled"]);
const REASONING_EFFORTS = new Set(["none", "minimal", "low", "medium", "high", "xhigh"]);
function checkReasoning(r) {
  if (!r || typeof r !== "object" || Array.isArray(r) || !Object.keys(r).length
      || Object.keys(r).some((k) => !REASONING_KEYS.has(k)))
    throw new Error(`strictProfile: reasoning must be a non-empty object over ${[...REASONING_KEYS].sort().join(",")}`);
  if ("effort" in r && !REASONING_EFFORTS.has(r.effort))
    throw new Error(`strictProfile: reasoning effort must be one of ${[...REASONING_EFFORTS].sort().join(",")}`);
  if ("max_tokens" in r && !(Number.isInteger(r.max_tokens) && r.max_tokens > 0))
    throw new Error("strictProfile: reasoning max_tokens must be a positive integer");
  for (const k of ["exclude", "enabled"])
    if (k in r && typeof r[k] !== "boolean") throw new Error(`strictProfile: reasoning ${k} must be a boolean`);
}
function seedPart(v, name) {   // an integer outside the safe range would serialize differently from Python's
  if (typeof v === "number" && !Number.isSafeInteger(v))
    throw new Error(`callSeed: ${name} must be a safe integer (|n| <= Number.MAX_SAFE_INTEGER) or a string`);
  return v;
}

// R15 `call-identity-v1`: the first 4 bytes (big-endian) of sha256(canonical JSON [runSeed, agentId, period,
// callNumber]) — the same bytes as Python's canonical_json for ints and strings.
// A number above Number.MAX_SAFE_INTEGER is refused (its JSON would not be Python's exact integer).
export function callSeed(runSeed, agentId, period, callNumber) {
  seedPart(runSeed, "runSeed"); seedPart(agentId, "agentId"); seedPart(period, "period"); seedPart(callNumber, "callNumber");
  return createHash("sha256").update(JSON.stringify([runSeed, agentId, period, callNumber]), "utf8").digest().readUInt32BE(0);
}

// The request minus the prompt and the per-call seed, from a strict profile; throws on an invalid profile.
export function strictParams(profile) {
  if (!profile || typeof profile !== "object" || Array.isArray(profile)) throw new Error("strictProfile must be an object");
  const unknown = Object.keys(profile).filter((k) => !STRICT_KEYS.has(k)).sort();
  if (unknown.length) throw new Error(`strictProfile: unknown key(s) ${unknown.join(",")}`);
  if (typeof profile.slug !== "string" || !profile.slug) throw new Error("strictProfile: slug required");
  if (typeof profile.provider !== "string" || !profile.provider) throw new Error("strictProfile: provider must be an endpoint tag");
  const mt = profile.max_tokens;
  if (!Number.isInteger(mt) || mt <= 0) throw new Error("strictProfile: max_tokens must be a positive integer");
  const sp = profile.seed_policy;
  if (sp !== null && sp !== undefined && !(typeof sp === "object" && Object.keys(sp).length === 1 && SEED_RULES.has(sp.rule)))
    throw new Error("strictProfile: seed_policy must be {rule: 'call-identity-v1'}");
  const body = { model: profile.slug, max_tokens: mt };
  for (const k of STRICT_SAMPLING) {
    const v = profile[k];
    if (v === null || v === undefined) continue;
    if (typeof v !== "number" || !Number.isFinite(v)) throw new Error(`strictProfile: ${k} must be a number or null`);
    if (k === "top_k") {
      if (!Number.isInteger(v) || v < 0) throw new Error("strictProfile: top_k must be null or a non-negative integer (0 = off)");
    } else {
      const [lo, hi] = STRICT_RANGE[k];
      if (!(v >= lo && v <= hi)) throw new Error(`strictProfile: ${k} must be null or a number in [${lo}, ${hi}]`);
    }
    body[k] = v;
  }
  if (profile.reasoning !== null && profile.reasoning !== undefined) {
    checkReasoning(profile.reasoning);
    body.reasoning = JSON.parse(JSON.stringify(profile.reasoning));
  }
  body.provider = { order: [profile.provider], allow_fallbacks: false, require_parameters: true };
  return body;
}

// The full strict body. With a seed_policy the per-call `seed` (callSeed of the bound call identity) is required.
export function strictChatBody(profile, prompt, seed = null) {
  const body = strictParams(profile);
  body.messages = [{ role: "user", content: prompt }];
  if (profile.seed_policy) {
    if (!Number.isInteger(seed) || seed < 0) throw new Error("strictProfile: a seed_policy needs the call's seed");
    body.seed = seed;
  }
  return body;
}

// Jev accounting (bug fix): the decisions API reports usage.{input_tokens, output_tokens, cost} — NOT the chat
// keys — so the old reader recorded $0. Prefer the reported usage.cost; else input tokens x the prompt price.
// Whether a successful response carries usage the backend can price (pre-paid-readiness re-audit 3). Chat: a numeric
// usage.prompt_tokens or usage.completion_tokens, or a numeric usage.cost. Jev: a numeric usage.input_tokens /
// prompt_tokens, or usage.cost. Otherwise mediate() books the call as unsettled at its reservation, never as $0.
export function usagePriced(j, jev = false) {
  const u = j && j.usage;
  if (!u || typeof u !== "object") return false;
  const num = (v) => typeof v === "number" && Number.isFinite(v) && v >= 0;
  if (num(u.cost)) return true;
  return jev ? (num(u.input_tokens) || num(u.prompt_tokens)) : (num(u.prompt_tokens) || num(u.completion_tokens));
}
export function jevAccounting(j, ppM) {
  const u = (j && j.usage) || {};
  const promptTokens = u.input_tokens ?? u.prompt_tokens ?? 0;
  const completionTokens = u.output_tokens ?? u.completion_tokens ?? 0;
  const cost = (typeof u.cost === "number" && Number.isFinite(u.cost)) ? u.cost : (promptTokens * ppM) / 1e6;
  return { cost, promptTokens, completionTokens };
}

// P4 (battery backend parity with augment/backends/openrouter.py v3; receipts only, so the request bodies and what
// answer() returns are unchanged). reasoningPresent: fail-closed, as the Python `_reasoning_present` — a
// `reasoning` / `reasoning_content` / `reasoning_details` field that is not null, "", [] or {} (any other value of any
// type counts); a case-insensitive `<think` in a string content; or a list content with a part whose type names
// reasoning or thinking, or whose text carries `<think`. Only the boolean is kept, never the reasoning itself.
const filled = (v) => v !== null && v !== undefined
  && !((typeof v === "string" || Array.isArray(v)) ? v.length === 0
    : (typeof v === "object" && Object.getPrototypeOf(v) === Object.prototype && Object.keys(v).length === 0));
export function reasoningPresent(msg) {
  const isMsg = msg !== null && typeof msg === "object" && !Array.isArray(msg);
  const text = isMsg && typeof msg.content === "string" ? msg.content : "";
  if (text.toLowerCase().includes("<think")) return true;
  if (!isMsg) return false;
  if (["reasoning", "reasoning_content", "reasoning_details"].some((k) => filled(msg[k]))) return true;
  if (Array.isArray(msg.content)) {
    for (const x of msg.content) {
      if (!x || typeof x !== "object" || Array.isArray(x)) continue;
      const t = x.type;
      if (typeof t === "string" && (t.toLowerCase().includes("reasoning") || t.toLowerCase().includes("thinking"))) return true;
      if (typeof x.text === "string" && x.text.toLowerCase().includes("<think")) return true;
    }
  }
  return false;
}
// The receipt fields a chat reply adds on the metadata / strictProfile path, as the Python meta records them:
// finish_reason and native_finish_reason (strings from choices[0]; OMITTED when unreported), reasoning_tokens
// (usage.completion_tokens_details.reasoning_tokens when a non-negative integer; OMITTED otherwise: absent != 0), and
// reasoning_present (always). Total: never throws on any parsed response.
export function chatReplyMeta(j) {
  const out = {};
  const ch = j && Array.isArray(j.choices) ? j.choices[0] : undefined;
  const chOk = ch !== null && typeof ch === "object" && !Array.isArray(ch);
  for (const k of ["finish_reason", "native_finish_reason"])
    if (chOk && typeof ch[k] === "string") out[k] = scrubKey(ch[k]);
  const u = j && j.usage;
  const det = u && typeof u === "object" ? u.completion_tokens_details : undefined;
  const rt = det && typeof det === "object" && !Array.isArray(det) ? det.reasoning_tokens : undefined;
  if (Number.isInteger(rt) && rt >= 0) out.reasoning_tokens = rt;
  out.reasoning_present = reasoningPresent(chOk ? ch.message : undefined);
  return out;
}

// A chat model: answer(prompt) -> completion text. ppM/cpM = $/million prompt/completion tokens.
// temperature DEFAULT is 0 (deterministic) — battery policy: temp 0 everywhere EXCEPT where an
// evolutionary seam's GA selects sampling. The node path has no LLM-sampling genome (its DGA genome
// evolves ABM biology, not sampling), so all node cells are temp 0; only python-native DGA evolves
// `temperature` via augment/llm_params. A caller may still override via opts for a deliberate sweep.
// Opt-in (A12; defaults unchanged): `provider` (pin, fallbacks off), `temperature: null` (omit), `metadata: true`
// (send X-OpenRouter-Metadata: enabled; charge the API's reported usage.cost when present; push a receipt with
// the served provider, the response model and usage.cost onto ledger.receipts).
// Opt-in (K1 X6): `strictProfile` (see strictParams) replaces maxTokens/temperature/provider entirely and implies
// `metadata: true` (the Python path always asks for metadata); it is validated HERE, at construction (throws). With
// a seed_policy, pass `runSeed` and call `answer(prompt, { agentId, period, callNumber })`; a call without a call
// identity is refused ("no-call-identity") and never reaches curl.
export function makeChatBackend(slug, ppM, cpM, ledger, { maxTokens = 64, temperature = 0, provider = null, metadata = false,
                                                          strictProfile = null, runSeed = null } = {}) {
  const strict = strictProfile ? JSON.parse(JSON.stringify(strictProfile)) : null;
  if (strict) {
    strictParams(strict);
    if (strict.slug !== slug) throw new Error("strictProfile: slug differs from the backend's slug");
    if (strict.seed_policy && !(Number.isSafeInteger(runSeed) || (typeof runSeed === "string" && runSeed)))
      throw new Error("strictProfile: a seed_policy needs runSeed (a safe integer <= Number.MAX_SAFE_INTEGER, or a non-empty string)");
    maxTokens = strict.max_tokens; provider = strict.provider; metadata = true;
  }
  return {
    slug,
    answer(prompt, callIdentity = null) {   // SYNCHRONOUS + TOTAL (never throws) — see mediate()
      let body;
      if (strict) {
        let seed = null;
        if (strict.seed_policy) {
          const c = callIdentity || {};
          const okId = (Number.isSafeInteger(c.agentId) || (typeof c.agentId === "string" && c.agentId))
            && Number.isSafeInteger(c.period) && c.period >= 0 && Number.isSafeInteger(c.callNumber) && c.callNumber >= 0;
          if (!okId) { ledger.deny("no-call-identity"); return ""; }
          seed = callSeed(runSeed, c.agentId, c.period, c.callNumber);
        }
        body = strictChatBody(strict, prompt, seed);
      } else {
        body = chatBody(slug, prompt, { maxTokens, temperature, provider });
      }
      const reserve = (ppM > 0 && cpM > 0) ? reserveChat(body, ppM, cpM, maxTokens) : NaN;
      return mediate(ledger, reserve, () => {
        const j = postJSON("https://openrouter.ai/api/v1/chat/completions", body, 40,
          metadata ? { "X-OpenRouter-Metadata": "enabled" } : {});
        const u = j.usage || {};
        let cost = ((u.prompt_tokens || 0) * ppM + (u.completion_tokens || 0) * cpM) / 1e6;
        const text = (j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || "";
        let receipt = null;
        if (metadata) {
          const reported = (typeof u.cost === "number" && Number.isFinite(u.cost)) ? u.cost : null;
          if (reported !== null) cost = reported;
          receipt = { slug, provider_requested: provider, provider: scrubKey(servedProvider(j)), model: scrubKey(j.model ?? null),
                      cost: reported, prompt_tokens: u.prompt_tokens ?? null, completion_tokens: u.completion_tokens ?? null,
                      generation_id: scrubKey(j.id ?? null), ...chatReplyMeta(j) };   // P4 fields appended last
        }
        return { text, cost, promptTokens: u.prompt_tokens || 0, completionTokens: u.completion_tokens || 0, receipt,
                 unpriced: !usagePriced(j, false) };
      });
    },
  };
}

// jev: the decisions API. Parses the host's "N: description" option lines into a choice question and
// POSTs /api/alpha/decisions; returns the chosen index as a string (the host extracts the integer).
// Opt-in (A12; defaults unchanged): `stateLimit` (default 4000 characters; null = send the whole prompt as the
// state), `instructions` (default "Pick the best option index."), `metadata: true` (push a receipt with the
// provider, the dated model and the distribution onto ledger.receipts).
export function makeJevBackend(slug, ppM, ledger, { timeoutMs = 40000, stateLimit = 4000, instructions = "Pick the best option index.", metadata = false } = {}) {
  return {
    slug,
    answer(prompt) {   // SYNCHRONOUS + TOTAL (never throws) — see mediate()
      const criteria = {};
      for (const line of String(prompt).split(/\r?\n/)) {
        const m = line.match(/^\s*(\d+)\s*[:.)]\s*(.+?)\s*$/);
        if (m) criteria[m[1]] = m[2];
      }
      if (!Object.keys(criteria).length) criteria["0"] = "default";
      const state = (stateLimit === null || stateLimit === undefined) ? String(prompt) : String(prompt).slice(0, stateLimit);
      const body = { model: slug, state, questions: { choice: { type: "choice", instructions, criteria } } };
      const reserve = ppM > 0 ? reserveJev(body, ppM) : NaN;
      return mediate(ledger, reserve, () => {
        const j = postJSON("https://openrouter.ai/api/alpha/decisions", body, Math.round(timeoutMs / 1000));
        const { cost, promptTokens, completionTokens } = jevAccounting(j, ppM);   // jev completion is free (cp=0)
        const ans = j.answers && j.answers.choice;
        const receipt = metadata ? { slug, provider: scrubKey(j.provider ?? null), model: scrubKey(j.model ?? null),
                                     cost: (j.usage && typeof j.usage.cost === "number") ? j.usage.cost : null,
                                     input_tokens: promptTokens, draw: ans ? (ans.choice ?? null) : null,
                                     distribution: ans ? (ans.probabilities ?? null) : null, generation_id: scrubKey(j.id ?? null) } : null;
        return { text: ans && (ans.choice != null) ? String(ans.choice) : "", cost, promptTokens, completionTokens, receipt,
                 unpriced: !usagePriced(j, true) };
      });
    },
  };
}

// The 5 battery models (slug, prompt $/M, completion $/M, per-model max_tokens). jev routes to the
// decisions API. maxTokens: instruct models answer an index in a few tokens (8); gpt-5-nano is a
// REASONING model — its reasoning tokens count against max_tokens, so it needs ~300 to emit anything
// (at 8 it returns "" with finish_reason=length → all rule-fallback; measured usage ~169 tokens, so 300
// is headroom, not extra cost).
// contextWindow: max context length in tokens, sourced from OpenRouter /models `context_length`
// (2026-09-28). Used for context_fraction = prompt_tokens / contextWindow (context-bloat metric).
// jev is a structured decisions endpoint with no chat context window → null (context_fraction N/A).
export const BATTERY_MODELS = [
  { key: "gpt-5-nano",   slug: "openai/gpt-5-nano",               ppM: 0.05, cpM: 0.40, jev: false, maxTokens: 2000, contextWindow: 400000 },
  { key: "qwen-2.5-7b",  slug: "qwen/qwen-2.5-7b-instruct",       ppM: 0.10, cpM: 0.20, jev: false, maxTokens: 8, contextWindow: 32768 },
  { key: "llama-3.1-8b", slug: "meta-llama/llama-3.1-8b-instruct", ppM: 0.05, cpM: 0.08, jev: false, maxTokens: 8, contextWindow: 131072 },
  { key: "mistral-nemo", slug: "mistralai/mistral-nemo",          ppM: 0.02, cpM: 0.04, jev: false, maxTokens: 8, contextWindow: 131072 },
  { key: "jev-1.13",     slug: "typesafe/jev-1.13",               ppM: 0.042, cpM: 0.0, jev: true, contextWindow: null },
];

export function makeBackend(m, ledger, opts = {}) {
  return m.jev ? makeJevBackend(m.slug, m.ppM, ledger, opts)
               : makeChatBackend(m.slug, m.ppM, m.cpM, ledger, { maxTokens: m.maxTokens || 8, temperature: 0, ...opts });
}
