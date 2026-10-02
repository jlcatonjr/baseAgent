// wasm/demo/decision-accuracy.mjs — the battery's per-decision ACCURACY scorer, shared by every host
// (wasm/demo/model-hosts.mjs for the WASM + julia-wasm guests, experiments/battery/native_augmented_host.mjs
// for the native ports) so one definition scores every substrate. Browser-safe (no node built-ins).
//
// accuracy = of the decisions where the LLM returned a VALID pick and an optimal set is defined, the share
// whose pick lies in that set. Each scored decision also adds |optimal|/n to `chanceSum`, so
// chanceSum/accN is what a uniform-random valid pick would score on the same decisions (the null baseline).
//
// Optimal set per seam (a "spec" describes one decision):
//   schelling  {kind:"schelling", n, ruleIndex}  The rule stays iff the agent is happy and otherwise moves to
//              a uniformly random empty cell, so its support is {0} when the rule stays (ruleIndex 0) and
//              every move option {1..n-1} otherwise (ruleIndex >= 1, or -1 when the rule's random cell is not
//              among the listed options).
//   described  {kind:"described", n, ruleIndex, features}  sugarscape (sugar, distance) and dga
//              (sugar, spice, distance). The rule scores a site by its goods given the agent's own state, then
//              takes the nearest, then breaks ties at random, so its tied winners are the options whose
//              features equal the rule pick's. Exact for sugarscape and for dga's basic breed. dga's optimizer
//              breed has Cobb-Douglas welfare flat at 0 when the agent holds none of one good, so sites with
//              DIFFERENT goods can tie there and are missed: the set is then a subset of the true one, so
//              accuracy is understated, never inflated (~0.07% of optimizer decisions;
//              experiments/battery/test_decision_accuracy.mjs measures it).
//   take       {kind:"take", role, lo, hi, bestBid, bestAsk}  zi. ZI-C has no optimum, so zi is scored against
//              Kevin's TAKE (models/cda/strategies.py::Take): when a strictly profitable standing quote exists
//              (buyer: ask < value = hi; seller: bid > cost = lo) the optimal prices are those that cross it
//              (they trade at the standing price, the same surplus TAKE gets). Undefined otherwise.
//              bestBid/bestAsk: null/undefined (or a negative number, the native wire form) = no quote.
// A spec that is null, or whose optimal set is undefined, leaves the accumulator unchanged.

export const ACCURACY_KIND = { schelling: "rule", sugarscape: "rule", dga: "rule", zi: "take" };

const noQuote = (q) => q === null || q === undefined || !Number.isFinite(q) || q < 0;

// -> { isOpt(choice) -> bool, size, n } or null. `choice` is an option index, or (take) a price.
export function optimalSet(spec) {
  if (!spec) return null;
  if (spec.kind === "schelling") {
    const { n, ruleIndex } = spec;
    if (!(n >= 1) || ruleIndex === undefined || ruleIndex === null || ruleIndex >= n || ruleIndex < -1) return null;
    if (ruleIndex === 0) return { isOpt: (k) => k === 0, size: 1, n };
    if (n < 2) return null;
    return { isOpt: (k) => k >= 1 && k < n, size: n - 1, n };
  }
  if (spec.kind === "described") {
    const { n, ruleIndex, features } = spec;
    if (!Array.isArray(features) || features.length !== n || !(ruleIndex >= 0 && ruleIndex < n)) return null;
    const key = (f) => (Array.isArray(f) ? f.join(",") : String(f));
    const want = key(features[ruleIndex]);
    const opt = new Set();
    features.forEach((f, k) => { if (key(f) === want) opt.add(k); });
    return { isOpt: (k) => opt.has(k), size: opt.size, n };
  }
  if (spec.kind === "take") {
    const { role, lo, hi, bestBid, bestAsk } = spec;
    if (!(hi >= lo)) return null;
    const n = hi - lo + 1;
    if (role === "buyer") {
      if (noQuote(bestAsk) || !(bestAsk < hi)) return null;   // no strictly profitable ask
      const from = Math.max(lo, bestAsk);
      return { isOpt: (p) => p >= from && p <= hi, size: hi - from + 1, n };
    }
    if (role === "seller") {
      if (noQuote(bestBid) || !(bestBid > lo)) return null;   // no strictly profitable bid
      const to = Math.min(hi, bestBid);
      return { isOpt: (p) => p >= lo && p <= to, size: to - lo + 1, n };
    }
    return null;
  }
  return null;
}

export function newAccuracy() { return { accN: 0, agree: 0, chanceSum: 0 }; }

// Score one VALID pick into `acc` (mutated). Returns true/false when scored, null when undefined.
export function scoreDecision(acc, spec, choice) {
  const o = optimalSet(spec);
  if (!o) return null;
  const hit = !!o.isOpt(choice);
  acc.accN += 1;
  if (hit) acc.agree += 1;
  acc.chanceSum += o.size / o.n;
  return hit;
}
