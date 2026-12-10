// experiments/battery/stub_backend.mjs — the zero-spend stub backend for paid_cell.mjs (P0-NAMES verification hook).
//
// Reader: anyone dry-running battery cells. A library: no CLI, no side effects on import, no key, no network.
//
//   BATTERY_STUB_BACKEND=empty|last|hash node experiments/battery/paid_cell.mjs --substrate ... --model ... --seed ...
//
// Kinds are compare_common.mjs makeCompareStub's (the stubs the G-STD certification reports used), so a stub cell is
// directly comparable with those reports:  empty -> "" (every decision falls back to the rule);  last -> n-1
// (zi: hi);  hash -> sha256(prompt) mod n (zi: lo + sha256 mod (hi-lo+1)).
//
// Fail-closed design (stub mode must make a paid call impossible):
//   1. THE guarantee: paid_cell.mjs decides stub mode BEFORE any backend exists and, in stub mode, never calls
//      makeBackend. The only code that reads the key (openrouter_backend.mjs liveKey -> readKey: ROOT/.env first, then
//      OPENROUTER_API_KEY only when BATTERY_ALLOW_ENV_KEY=1) and the only code that reaches the network (postJSON) run inside
//      makeChatBackend/makeJevBackend.answer, so neither is reachable. The stub answers in-process and spawns nothing.
//   2. Hygiene, not the guarantee: refused (exit 2, before any cell runs) when the variable holds anything but
//      empty|last|hash, or when ANY environment variable whose NAME contains "openrouter" (case-insensitive) is set
//      (only names are inspected; no value is read). This keeps stub runs out of a live-key environment; it does NOT
//      detect the key in ROOT/.env, which stays on disk and unread (point 1 is what keeps it unread).
//   3. Every stub row carries `stub_backend: <kind>`, cost 0, and the analysis scripts' usable() rejects such rows,
//      so a stub row that lands in a runs.jsonl can never enter a figure.
// The ledger is still used (note(0,0,0) per answered call; per-cell cap honoured), so llm_calls / format_ok are
// computed exactly as for a live backend that returned the same text.
import { createHash } from "node:crypto";
import { makeCompareStub } from "./compare_common.mjs";

export const STUB_KINDS = Object.freeze(["empty", "last", "hash"]);
export const STUB_ENV = "BATTERY_STUB_BACKEND";

// -> null (live mode) | "empty"|"last"|"hash". Throws (the caller refuses the cell) on a bad value or an
// OpenRouter-named env variable (hygiene only; ROOT/.env is not inspected — safety is that no backend is built).
export function stubModeFromEnv(env = process.env) {
  const v = env[STUB_ENV];
  if (v === undefined || v === "") return null;
  if (!STUB_KINDS.includes(v)) throw new Error(`${STUB_ENV}=${JSON.stringify(v)} refused (allowed: ${STUB_KINDS.join("|")})`);
  const keyVars = Object.keys(env).filter((k) => /openrouter/i.test(k));
  if (keyVars.length) throw new Error(`${STUB_ENV} refused: OpenRouter variable(s) present in the environment (${keyVars.join(",")}); unset them for a stub run`);
  return v;
}

// The prompt FAMILY of a prompt the backend actually received (from its first line; the builders are
// native_augmented_host.mjs buildSchellingPrompt / mediateAskLine and wasm/demo/model-hosts.mjs):
//   bare-count      "Choose one of N legal options; reply ONLY an integer index in [0,N-1]."  (contentless / minimal)
//   schelling-rich  "Pick the option with the highest same-kind fraction (pre-computed). ..."
//   schelling-notool "Schelling agent kind=..."   described  "Choose ONE option. ..."   (sugarscape / dga features)
//   auction-price   "You are a <role> in a continuous double auction. ..."  (zi / cda value seam)   other  anything else
export function promptFamily(prompt) {
  const first = String(prompt).split("\n", 1)[0];
  if (/^Choose one of \d+ legal options; reply ONLY an integer index in \[0,-?\d+\]\.$/.test(first)) return "bare-count";
  if (first.startsWith("Pick the option with the highest same-kind fraction")) return "schelling-rich";
  if (first.startsWith("Schelling agent kind=")) return "schelling-notool";
  if (first === "Choose ONE option. Reply with ONLY the integer index of your choice.") return "described";
  if (/^You are a .+ in a continuous double auction\./.test(first)) return "auction-price";
  return "other";
}

// A ModelBackend (answer(prompt) -> string; total) over the compare stub, accounted on `ledger` at zero cost.
// `prompts` (paid_cell.mjs stamps it on stub rows as stub_prompt): the family count of every prompt received and the
// sha256 of the first prompt's first line, i.e. what was SENT, independent of the prompt_regime stamp.
export function makeStubBackend(kind, ledger) {
  if (!STUB_KINDS.includes(kind)) throw new Error(`unknown stub ${kind}`);
  const s = makeCompareStub(kind);
  const prompts = { families: {}, first_line_sha256: null };
  return {
    slug: `stub:${kind}`,
    prompts,
    answer(prompt) {
      const fam = promptFamily(prompt);
      prompts.families[fam] = (prompts.families[fam] || 0) + 1;
      if (prompts.first_line_sha256 === null)
        prompts.first_line_sha256 = createHash("sha256").update(String(prompt).split("\n", 1)[0], "utf8").digest("hex");
      if (ledger.cell.calls >= ledger.perCellCap) { ledger.deny("per-cell-cap"); return ""; }
      let text = "";
      try { text = s.backend.answer(String(prompt)); } catch { ledger.deny("error"); return ""; }
      ledger.note(0, 0, 0);
      return text;
    },
  };
}
