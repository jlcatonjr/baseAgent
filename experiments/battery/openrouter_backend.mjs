// openrouter_backend.mjs — node OpenRouter ModelBackend for the paid multi-substrate battery.
//
// Canonical harness backend: augment/backends/openrouter.py; this battery copy is frozen for reproducibility
// (A12 added only opt-in options, the Jev cost fix and the pre-call spend reservation).
//
// Provides `answer(prompt) -> string` (the seam every host expects), for the 4 chat models via
// /api/v1/chat/completions and jev via /api/alpha/decisions. Mirrors run_inloop.py's request shapes and
// its @security discipline: the API key lives ONLY in the Authorization header (never on argv/proctable);
// it is read once from .env (openrouter_API_KEY) and never echoed. EXACT cost from the API's usage
// tokens x per-million prices. A shared LEDGER enforces a HARD global spend cap and a per-cell call cap —
// fail-closed: once the cap is hit, `answer` throws and the caller degrades to the rule. Each call first
// RESERVES a conservative cost (prompt bytes + 64 as input tokens x the prompt price, plus maxTokens x the
// completion price; Jev: the request bytes x the prompt price) and is refused if spent + unsettled + that
// reservation would exceed capUSD.
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");

function readKey() {
  // .env line: openrouter_API_KEY=... (also accept OPENROUTER_API_KEY). Never logged.
  const env = readFileSync(resolve(ROOT, ".env"), "utf8");
  for (const line of env.split(/\r?\n/)) {
    const m = line.match(/^\s*(?:export\s+)?(openrouter_API_KEY|OPENROUTER_API_KEY)\s*=\s*(.+?)\s*$/);
    if (m) return m[2].replace(/^["']|["']$/g, "");
  }
  if (process.env.OPENROUTER_API_KEY) return process.env.OPENROUTER_API_KEY;
  throw new Error("no OpenRouter key in .env (openrouter_API_KEY) or env");
}

// Shared spend/limit ledger. capUSD is a HARD stop; perCellCap limits calls within one cell.
// `deniedKind` records WHY a call was refused (global-cap / per-cell-cap / backend-unavailable / error) —
// observability so a run that silently degrades to the rule is visible, not hidden (mirrors run_inloop's
// CapabilityManager denial accounting).
export function makeLedger({ capUSD = 30, perCellCap = 400 } = {}) {
  // receipts: filled ONLY by backends built with the opt-in `metadata: true` (served provider, model version,
  // the API's reported usage.cost) — empty otherwise, so default runs are unchanged.
  return { capUSD, perCellCap, spent: 0, calls: 0, denied: 0, deniedKind: {}, cell: { calls: 0 }, ptoks: [], ctoks: [],
           receipts: [],
           // unsettled: reservations of calls that failed after being attempted (the provider may have billed
           // them). Counted against capUSD with `spent`; `spent` itself stays the reported/priced actual cost.
           unsettled: 0,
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
  if (!ledger.fits(reserveUSD)) { ledger.deny("global-cap-reserve"); return ""; }
  try {
    const { text, cost, promptTokens, completionTokens, receipt } = callFn();
    ledger.note(cost, promptTokens, completionTokens);
    if (receipt) ledger.receipts.push(receipt);   // opt-in metadata only
    return text;
  } catch (e) {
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
export function reserveJev(body, ppM) {
  return (Buffer.byteLength(JSON.stringify(body), "utf8") * Number(ppM)) / 1e6;
}

const KEY = readKey();

// POST via curl — the sandbox routes egress through a filtering proxy that curl honors (node fetch does
// not) and, per run_inloop.py's @security discipline, the KEY goes through a curl `--config -` on stdin
// (NOT argv, so it never appears in ps/proctable); only the non-secret payload is on argv (-d).
// `headers` (optional, NON-secret only, e.g. X-OpenRouter-Metadata) go on argv; the key never does.
function postJSON(url, body, timeoutSec = 40, headers = {}) {   // fail-fast: a stalled call -> curl exits -> "" -> rule
  const cfg = `header = "Authorization: Bearer ${KEY}"\n`;
  const extra = [];
  for (const [k, v] of Object.entries(headers)) extra.push("-H", `${k}: ${v}`);
  const r = spawnSync("curl", ["-sS", "-m", String(timeoutSec), url,
    "-H", "Content-Type: application/json", ...extra, "--config", "-", "-d", JSON.stringify(body)],
    { input: cfg, encoding: "utf8", maxBuffer: 16 * 1024 * 1024 });
  if (r.status !== 0) throw new Error(`curl exit ${r.status}: ${(r.stderr || "").slice(0, 100)}`);
  let d;
  try { d = JSON.parse(r.stdout); } catch { throw new Error(`bad JSON: ${(r.stdout || "").slice(0, 100)}`); }
  if (d.error) throw new Error(String(d.error).slice(0, 100));
  return d;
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

// Jev accounting (bug fix): the decisions API reports usage.{input_tokens, output_tokens, cost} — NOT the chat
// keys — so the old reader recorded $0. Prefer the reported usage.cost; else input tokens x the prompt price.
export function jevAccounting(j, ppM) {
  const u = (j && j.usage) || {};
  const promptTokens = u.input_tokens ?? u.prompt_tokens ?? 0;
  const completionTokens = u.output_tokens ?? u.completion_tokens ?? 0;
  const cost = (typeof u.cost === "number" && Number.isFinite(u.cost)) ? u.cost : (promptTokens * ppM) / 1e6;
  return { cost, promptTokens, completionTokens };
}

// A chat model: answer(prompt) -> completion text. ppM/cpM = $/million prompt/completion tokens.
// temperature DEFAULT is 0 (deterministic) — battery policy: temp 0 everywhere EXCEPT where an
// evolutionary seam's GA selects sampling. The node path has no LLM-sampling genome (its DGA genome
// evolves ABM biology, not sampling), so all node cells are temp 0; only python-native DGA evolves
// `temperature` via augment/llm_params. A caller may still override via opts for a deliberate sweep.
// Opt-in (A12; defaults unchanged): `provider` (pin, fallbacks off), `temperature: null` (omit), `metadata: true`
// (send X-OpenRouter-Metadata: enabled; charge the API's reported usage.cost when present; push a receipt with
// the served provider, the response model and usage.cost onto ledger.receipts).
export function makeChatBackend(slug, ppM, cpM, ledger, { maxTokens = 64, temperature = 0, provider = null, metadata = false } = {}) {
  return {
    slug,
    answer(prompt) {   // SYNCHRONOUS + TOTAL (never throws) — see mediate()
      const body = chatBody(slug, prompt, { maxTokens, temperature, provider });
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
          receipt = { slug, provider_requested: provider, provider: servedProvider(j), model: j.model ?? null,
                      cost: reported, prompt_tokens: u.prompt_tokens ?? null, completion_tokens: u.completion_tokens ?? null,
                      generation_id: j.id ?? null };
        }
        return { text, cost, promptTokens: u.prompt_tokens || 0, completionTokens: u.completion_tokens || 0, receipt };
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
        const receipt = metadata ? { slug, provider: j.provider ?? null, model: j.model ?? null,
                                     cost: (j.usage && typeof j.usage.cost === "number") ? j.usage.cost : null,
                                     input_tokens: promptTokens, draw: ans ? (ans.choice ?? null) : null,
                                     distribution: ans ? (ans.probabilities ?? null) : null, generation_id: j.id ?? null } : null;
        return { text: ans && (ans.choice != null) ? String(ans.choice) : "", cost, promptTokens, completionTokens, receipt };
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
