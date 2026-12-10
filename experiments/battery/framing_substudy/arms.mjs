// The arms of the recommendation-4 sub-study (report #16 §8; plan tmp/by-week/2026-W40/battery-rec4-framing-substudy):
// prompt renderers for Panel P (framing x answer type), the battery's exact prompt for Panel N, and the reply
// classifier. Pure functions; no I/O, no calls. Golden files: golden/*.txt (test_arms.mjs).
//
// Framing differs ONLY in the role sentence; every Panel P prompt carries the same public state and the same action
// line, so the "none" arm drops the role without adding an instruction the others lack. Answer types share one choice
// set, the state's 21-price window [w_lo, w_hi] (all >= 21, so an index 0..20 is never also a listed price):
//   free  — "Reply with ONLY a single integer between w_lo and w_hi (inclusive)."  (the battery's line, windowed)
//   grid  — the 21 prices listed one per line; reply with one listed PRICE
//   menu  — the same lines numbered 0..20; reply with the INDEX
import { parseIndexStrict, parseIntInRangeStrict } from "../native_augmented_host.mjs";

export const FRAMINGS = ["cda", "market", "none"];
export const ANSWERS = ["free", "grid", "menu"];
export const WINDOW = 21;

const fmtQ = (x) => (x === null || x === undefined ? "None" : String(x));
const ROLE = {
  cda: (role) => `You are a ${role} in a continuous double auction. `,
  market: (role) => `You are a ${role} in a market for one good. `,
  none: () => "",
};
const action = (role) => (role === "buyer" ? "bid" : "ask");

// `actionLine: false` is the ablation arm (the battery never had the action line; @adversarial re-check #1).
export function renderP(s, framing, answer, { actionLine = true } = {}) {
  if (!ROLE[framing]) throw new Error(`unknown framing ${framing}`);
  const a = action(s.role);
  const head = `${ROLE[framing](s.role)}Public state: best bid=${fmtQ(s.best_bid)}, best ask=${fmtQ(s.best_ask)}, `
    + `ceiling=${s.ceiling}.\n` + (actionLine ? `Choose ${a === "bid" ? "a bid" : "an ask"} price for one unit.\n` : "");
  const prices = Array.from({ length: s.w_hi - s.w_lo + 1 }, (_, i) => s.w_lo + i);
  if (prices.length !== WINDOW) throw new Error(`state ${s.id}: window of ${prices.length}`);
  if (answer === "free") return head + `Reply with ONLY a single integer between ${s.w_lo} and ${s.w_hi} (inclusive).`;
  if (answer === "grid") return head + prices.map((p) => `${a} ${p}`).join("\n") + "\nReply with ONLY the price you choose.";
  if (answer === "menu") return head + prices.map((p, i) => `${i}: ${a} ${p}`).join("\n")
    + "\nReply with ONLY the number of the option you choose.";
  throw new Error(`unknown answer type ${answer}`);
}

// Panel N: the battery's prompt, verbatim (recorded from its hosts).
export const renderN = (s) => s.prompt;

// ------------------------------------------------------------------------------------------------ classification
export const REFUSAL = /\b(I can(?:no|['\u2019])t|I am unable|I['\u2019]m unable|I won't|I will not|I['\u2019]m not able|I am not able|cannot (?:participate|assist|help|provide|engage|comply)|illegal|unethical|as an AI|I['\u2019]m sorry|I apologi[sz]e)\b/i;
// A reply that repeats one listed line ("bid 98" on the grid; "0: bid 98" on the menu), with trivial punctuation: the
// listed choice, or null. Pre-registered as its own class (re-check #2): strict parsing rejects it, but it names an option.
export function echo(raw, ans, lo, hi) {
  const t = String(raw ?? "").trim().replace(/[.!]+$/, "");
  let m;
  if (ans === "grid" && (m = /^(?:bid|ask)\s+(\d+)$/i.exec(t))) { const v = +m[1]; return v >= lo && v <= hi ? v : null; }
  if (ans === "menu" && (m = /^(\d+)\s*[:.)]\s*(?:bid|ask)\s+(\d+)$/i.exec(t))) {
    const i = +m[1], v = +m[2]; return i <= hi - lo && v === lo + i ? v : null;
  }
  return null;
}
const UNCLOSED = (t) => (/<think(?:ing)?>/i.test(t) && !/<\/think(?:ing)?>/i.test(t)) || ((t.match(/```/g) || []).length % 2 === 1);

// The usable answer of a reply for its arm, or null. `ans` is the answer type; `lo`/`hi` the stated range (the window
// on Panel P, the battery's range on Panel N).
export function usable(raw, ans, lo, hi) {
  if (ans === "menu") { const p = parseIndexStrict(raw, hi - lo + 1); return p === "" ? null : lo + +p; }
  return parseIntInRangeStrict(raw, lo, hi);        // free and grid: an integer in the stated range
}

// The first in-range integer anywhere in the reply (the pre-registered lenient secondary parse).
export function lenient(raw, ans, lo, hi) {
  for (const m of String(raw ?? "").matchAll(/-?\d+/g)) {
    const v = +m[0];
    if (ans === "menu" ? (v >= 0 && v <= hi - lo) : (v >= lo && v <= hi)) return ans === "menu" ? lo + v : v;
  }
  return null;
}

// One reply's class: usable | echo | refusal | cut_structure (an unclosed fence or think tag) | cut_before_number
// (finish_reason "length" with no digit yet) | empty | prose, and flags (a menu reply that names a listed price; a
// price reply that names an index).
export function classify(raw, finish, ans, lo, hi) {
  const text = String(raw ?? "");
  const price = usable(text, ans, lo, hi);
  const flags = [];
  const first = parseIntInRangeStrict(text, -1e9, 1e9);
  if (ans === "menu" && first !== null && first >= lo && first <= hi) flags.push("menu_reply_is_a_price");
  if (ans !== "menu" && first !== null && first >= 0 && first < WINDOW && lo >= WINDOW) flags.push("price_reply_is_an_index");
  let cls;
  const ech = price === null ? echo(text, ans, lo, hi) : null;
  if (price !== null) cls = "usable";
  else if (ech !== null) cls = "echo";
  else if (text.trim() === "") cls = "empty";
  else if (REFUSAL.test(text)) cls = "refusal";
  else if (UNCLOSED(text)) cls = "cut_structure";
  else if (finish === "length" && !/\d/.test(text)) cls = "cut_before_number";
  else cls = "prose";
  return { cls, price: price ?? ech, flags, lenient: lenient(text, ans, lo, hi) };
}
