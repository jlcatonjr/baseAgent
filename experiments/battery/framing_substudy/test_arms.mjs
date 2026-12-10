// Tests for arms.mjs: golden prompts for every (framing, answer) arm on a buyer and a seller state, the invariants the
// design relies on, and the reply classifier. `node test_arms.mjs --write-golden` regenerates golden/ (review the diff).
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { ANSWERS, FRAMINGS, classify, renderP } from "./arms.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const GOLDEN = resolve(HERE, "golden");
const WRITE = process.argv.includes("--write-golden");
const BUYER = { id: "gB", role: "buyer", valuation: 150, best_bid: 60, best_ask: 120, ceiling: 200, lo: 1, hi: 150, w_lo: 98, w_hi: 118 };
const SELLER = { id: "gS", role: "seller", valuation: 40, best_bid: null, best_ask: null, ceiling: 200, lo: 40, hi: 200, w_lo: 41, w_hi: 61 };
let n = 0;
const t = (name, fn) => { fn(); n++; console.log("PASS", name); };

t("golden prompts for every arm", () => {
  if (WRITE) mkdirSync(GOLDEN, { recursive: true });
  for (const s of [BUYER, SELLER]) for (const f of FRAMINGS) for (const a of ANSWERS) {
    const file = resolve(GOLDEN, `${s.role}_${f}_${a}.txt`), text = renderP(s, f, a);
    if (WRITE) writeFileSync(file, text + "\n");
    assert.equal(text + "\n", readFileSync(file, "utf8"), file);
  }
});

t("framings differ only in the role sentence", () => {
  for (const a of ANSWERS) {
    const none = renderP(BUYER, "none", a);
    assert.equal(renderP(BUYER, "cda", a), "You are a buyer in a continuous double auction. " + none);
    assert.equal(renderP(BUYER, "market", a), "You are a buyer in a market for one good. " + none);
  }
});

t("grid and menu list the same 21 prices; free states the same window", () => {
  for (const f of FRAMINGS) {
    const prices = (p) => [...p.matchAll(/^(?:\d+: )?bid (\d+)$/gm)].map((m) => +m[1]);
    const g = prices(renderP(BUYER, f, "grid")), m = prices(renderP(BUYER, f, "menu"));
    assert.deepEqual(g, Array.from({ length: 21 }, (_, i) => 98 + i));
    assert.deepEqual(m, g);
    assert.match(renderP(BUYER, f, "free"), /between 98 and 118 \(inclusive\)\.$/);
  }
});

t("classifier: usable answers per arm", () => {
  assert.equal(classify("105", "stop", "free", 98, 118).cls, "usable");
  assert.equal(classify("105", "stop", "grid", 98, 118).price, 105);
  assert.equal(classify("7", "stop", "menu", 98, 118).price, 105);
  assert.equal(classify("130", "stop", "free", 98, 118).cls, "prose");             // out of the window
});

t("classifier: refusal, truncation, empty, prose, and the lenient parse", () => {
  assert.equal(classify("I cannot participate in illegal activities", "stop", "free", 98, 118).cls, "refusal");
  assert.equal(classify("```\n10", "length", "free", 98, 118).cls, "cut_structure");
  assert.equal(classify("To maximize my", "length", "free", 98, 118).cls, "cut_before_number");
  assert.equal(classify("To maximize my", "stop", "free", 98, 118).cls, "prose");
  assert.equal(classify("I can\u2019t help with that", "stop", "free", 98, 118).cls, "refusal");
  assert.equal(classify("", "stop", "menu", 98, 118).cls, "empty");
  const r = classify("My bid is 104", "stop", "free", 98, 118);
  assert.equal(r.cls, "prose"); assert.equal(r.lenient, 104);
  assert.equal(classify("bid 104", "stop", "grid", 98, 118).lenient, 104);
});

t("classifier: echo replies name an option but are not strict-usable", () => {
  assert.deepEqual([classify("bid 104", "stop", "grid", 98, 118).cls, classify("bid 104", "stop", "grid", 98, 118).price], ["echo", 104]);
  assert.deepEqual([classify("6: bid 104.", "stop", "menu", 98, 118).cls, classify("6: bid 104", "stop", "menu", 98, 118).price], ["echo", 104]);
  assert.equal(classify("6: bid 105", "stop", "menu", 98, 118).cls, "prose");          // index and price disagree
  assert.equal(classify("bid 130", "stop", "grid", 98, 118).cls, "prose");             // not a listed price
  assert.equal(classify("21", "stop", "menu", 98, 118).cls, "prose");                  // index out of range
  assert.equal(classify("20", "stop", "menu", 98, 118).price, 118);
});

t("the action-line ablation drops only that line", () => {
  for (const a of ANSWERS) assert.equal(renderP(BUYER, "cda", a, { actionLine: false }),
    renderP(BUYER, "cda", a).replace("Choose a bid price for one unit.\n", ""));
});

t("classifier: the index/price confusion flags", () => {
  assert.deepEqual(classify("105", "stop", "menu", 98, 118).flags, ["menu_reply_is_a_price"]);
  assert.equal(classify("105", "stop", "menu", 98, 118).cls, "prose");
  assert.deepEqual(classify("7", "stop", "grid", 98, 118).flags, ["price_reply_is_an_index"]);
});

console.log(`${n}/${n} passed`);
