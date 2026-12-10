// check_dga.mjs — the FIDELITY GATE for the two-good Sugarscape-with-exchange DGA Endo.js port.
//
// Run:  node viz/check_dga.mjs        (prints PASS and exits 0 iff every check passes)
//
// Two layers, per plan tmp/by-week/2026-W37/dga-app-integration.plan.md decision D4:
//
//   (a) DETERMINISTIC PRIMITIVE CROSS-CHECKS — the real oracle. FIXED, RNG-free inputs; the exact
//       expected value is computed by the REAL Python modules (models/sugarscape_agents.py,
//       models/sugarscape_genetics.py) and HARD-CODED here. The Python one-liner that produced each
//       number is shown in a comment so it is reproducible. Cross-language float ops are IEEE-754
//       identical for these operations, so the tolerance is tight (1e-9).
//
//   (b) EMERGENT BANDS — secondary smoke test. Run the Endo DGA at the canonical config (D2:
//       exchange+reproduction+herding, decisions="rule", breeds="basic") for >=80 ticks x 3 seeds and
//       assert the documented signatures land: average_price becomes finite; the WITHIN-PERIOD trade-
//       price dispersion stays BOUNDED (2026-W38: was "narrows" — that encoded the pre-fix collapse;
//       GA-determined gamma keeps persistent heterogeneity, so dispersion is bounded, not shrinking,
//       pooled across seeds); wealth Gini rises from the near-equal tick-0 baseline; mean_r > 0 and self-regulates
//       downward; population/capital/births >= 0; no NaN leaks into any non-price emitted scalar.
//
// Bands are qualitative by design (cross-language RNG differs — mulberry32 vs SHA-512), so they use
// pooled/baseline comparisons rather than per-seed bit-exact equality.

import {
  SugarscapeExchangeModel, TwoGoodSugarAgent, BasicTwoGoodAgent, Market, cobbDouglasWelfare, gini, priceDispersion,
} from "../ports/endojs/models/sugarscape_exchange.mjs";
import { mutateContinuous } from "../ports/endojs/models/genetics.mjs";
import { Grid } from "../ports/endojs/core/index.mjs";

let failures = 0;
function ok(cond, msg) {
  if (cond) { console.log(`  PASS  ${msg}`); } else { console.log(`  FAIL  ${msg}`); failures += 1; }
}
const TOL = 1e-9;
const close = (a, b, tol = TOL) => Math.abs(a - b) <= tol;

/** A scripted RNG stub: returns the given sequence from random(), for forcing mutate/crossover branches. */
function stubRNG(seq) {
  let i = 0;
  return { random: () => seq[i++], randint: () => 0, choice: (arr) => arr[0], shuffle: (a) => a };
}

// =================================================================================================
// (a) DETERMINISTIC PRIMITIVE CROSS-CHECKS  (expected values from the real Python modules)
// =================================================================================================
console.log("\n== (a) Deterministic primitive cross-checks (Python-derived oracle) ==");

// --- cobb_douglas_welfare ------------------------------------------------------------------------
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import cobb_douglas_welfare as f;print(repr(f(10,5,2,3)))"
//   -> 2.586409289858933
{
  const expected = 2.586409289858933;
  const got = cobbDouglasWelfare(10, 5, 2, 3);
  ok(close(got, expected), `cobb_douglas_welfare(10,5,2,3) == ${expected} (got ${got})`);
}

// --- price_dispersion (transactions-time telemetry, 2026-11-02) ----------------------------------------------------
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape import _price_dispersion as d;print(repr(d([0.8,1.0,1.25,2.0])),repr(d([1.5])),d([]))"
//   -> 0.45466333698683026 0.0 nan
{
  const got = priceDispersion([0.8, 1.0, 1.25, 2.0]);
  ok(close(got, 0.45466333698683026, 1e-12), `price_dispersion([0.8,1,1.25,2]) == 0.45466333698683026 (got ${got})`);
  ok(priceDispersion([1.5]) === 0 && Number.isNaN(priceDispersion([])), "price_dispersion: 0 for one price, NaN for none");
  // the collector reads the Market's per-tick price list: exchanges == units settled, as Python's len(period_prices)
  const m = new SugarscapeExchangeModel({ n: 120, width: 30, height: 30, seed: 7, breeds: "basic", reproduction: true, herding: true });
  m.step(); m.step();
  const ex = m.data("exchanges"), pd = m.data("price_dispersion");
  ok(ex.length === 2 && ex.every((e) => Number.isInteger(e) && e >= 0), `exchanges recorded per tick (${ex.join(", ")})`);
  ok(ex.every((e, i) => (e === 0) === Number.isNaN(pd[i])), "price_dispersion is NaN exactly when no unit traded");
}

// --- mrs / reservation_mrs -----------------------------------------------------------------------
// python: TwoGoodSugarAgent(aid=0,vision=1,metabolism_sugar=2,metabolism_spice=3,sugar=10,spice=5,endowment=Endowment())
//         a.mrs() -> 0.33333333333333337 ; a.reservation_mrs() -> 0.33333333333333337
{
  const a = new TwoGoodSugarAgent(0, {
    vision: 1, metabolismSugar: 2, metabolismSpice: 3, sugar: 10, spice: 5, endowment: undefined,
  });
  ok(close(a.mrs(), 0.33333333333333337), `mrs(sugar=10,spice=5,ms=2,mt=3) == 0.33333333333333337 (got ${a.mrs()})`);
  ok(close(a.reservationMrs(), 0.33333333333333337), `reservation_mrs (markup 1.0) == mrs (got ${a.reservationMrs()})`);
}

// --- ONE Market settlement: symmetric pair, natural termination ----------------------------------
// python: A=TwoGood(ms=1,mt=1,sugar=2,spice=20); B=TwoGood(ms=1,mt=1,sugar=20,spice=2)
//         Market(Grid(5,5))._trade_pair(A,B) -> did=True; A.good={sugar:11,spice:11.0}; B.good={sugar:11,spice:11.0};
//         9 units; geometric-mean period price = 1.0; goods conserved (sugar 22, spice 22).
{
  const A = new TwoGoodSugarAgent(1, { vision: 1, metabolismSugar: 1, metabolismSpice: 1, sugar: 2, spice: 20, endowment: undefined });
  const B = new TwoGoodSugarAgent(2, { vision: 1, metabolismSugar: 1, metabolismSpice: 1, sugar: 20, spice: 2, endowment: undefined });
  const mkt = new Market(new Grid(5, 5, true));
  const did = mkt._tradePair(A, B);
  const gmean = Math.exp(mkt.periodPrices.reduce((s, p) => s + Math.log(p), 0) / mkt.periodPrices.length);
  ok(did === true, "market SYM settlement: a trade occurred (did === true)");
  ok(A.good.sugar === 11 && close(A.good.spice, 11.0), `market SYM: A post-trade == {sugar:11, spice:11} (got ${A.good.sugar}, ${A.good.spice})`);
  ok(B.good.sugar === 11 && close(B.good.spice, 11.0), `market SYM: B post-trade == {sugar:11, spice:11} (got ${B.good.sugar}, ${B.good.spice})`);
  ok(mkt.periodPrices.length === 9, `market SYM: settled in 9 units (got ${mkt.periodPrices.length})`);
  ok(close(gmean, 1.0), `market SYM: geometric-mean period price == 1.0 (got ${gmean})`);
  ok(A.good.sugar + B.good.sugar === 22 && close(A.good.spice + B.good.spice, 22.0), "market SYM: both goods conserved (sugar 22, spice 22)");
}

// --- ONE Market settlement: asymmetric pair, FIRST unit — tests gmean price = sqrt(vb*vs) ---------
// python: A=TwoGood(ms=1,mt=2,sugar=3,spice=30) [mrs 5.0, buyer]; B=TwoGood(ms=2,mt=1,sugar=25,spice=4) [mrs 0.32, seller]
//         Market(Grid(5,5), max_units_per_pair=1)._trade_pair(A,B):
//         price = sqrt(5.0*0.32) = 1.2649110640673518 ; A.good={sugar:4, spice:28.735088935932648};
//         B.good={sugar:24, spice:5.264911064067352}
{
  const A = new TwoGoodSugarAgent(1, { vision: 1, metabolismSugar: 1, metabolismSpice: 2, sugar: 3, spice: 30, endowment: undefined });
  const B = new TwoGoodSugarAgent(2, { vision: 1, metabolismSugar: 2, metabolismSpice: 1, sugar: 25, spice: 4, endowment: undefined });
  const mkt = new Market(new Grid(5, 5, true), 1);
  const did = mkt._tradePair(A, B);
  ok(did === true, "market ASY first-unit: a trade occurred");
  ok(close(mkt.periodPrices[0], 1.2649110640673518), `market ASY: first-unit price == sqrt(5*0.32) == 1.2649110640673518 (got ${mkt.periodPrices[0]})`);
  ok(A.good.sugar === 4 && close(A.good.spice, 28.735088935932648), `market ASY: buyer A == {sugar:4, spice:28.735088935932648} (got ${A.good.sugar}, ${A.good.spice})`);
  ok(B.good.sugar === 24 && close(B.good.spice, 5.264911064067352), `market ASY: seller B == {sugar:24, spice:5.264911064067352} (got ${B.good.sugar}, ${B.good.spice})`);
}

// --- reproduction_criteria / can_reproduce -------------------------------------------------------
// python: TwoGood(...,sugar=25,spice=20,theta=2.0,init_endow={'sugar':10,'spice':8})
//         .reproduction_criteria() -> {'sugar':20.0,'spice':16.0} ; .can_reproduce() -> True
{
  const r = new TwoGoodSugarAgent(3, {
    vision: 1, metabolismSugar: 1, metabolismSpice: 1, sugar: 25, spice: 20, endowment: undefined,
    theta: 2.0, initEndow: { sugar: 10, spice: 8 },
  });
  const crit = r.reproductionCriteria();
  ok(close(crit.sugar, 20.0) && close(crit.spice, 16.0), `reproduction_criteria(theta=2, init={10,8}) == {sugar:20, spice:16} (got ${crit.sugar}, ${crit.spice})`);
  ok(r.canReproduce() === true, "can_reproduce (good {25,20} > crit {20,16}) == true");
}

// --- mutate_continuous step magnitude on FIXED (value, r, forced branch) --------------------------
// python (StubRNG scripting rng.random()):
//   mutate_continuous(2.0, 0.25, [0.0, 0.0]) -> 2.5   (fires; phi=+1 -> *1.25)
//   mutate_continuous(2.0, 0.25, [0.0, 0.9]) -> 1.6   (fires; phi=-1 -> /1.25)
//   mutate_continuous(2.0, 0.25, [0.9, ...]) -> 2.0   (does not fire)
{
  ok(close(mutateContinuous(2.0, 0.25, stubRNG([0.0, 0.0])), 2.5), "mutate_continuous(2.0, 0.25, fire+up) == 2.5");
  ok(close(mutateContinuous(2.0, 0.25, stubRNG([0.0, 0.9])), 1.6), "mutate_continuous(2.0, 0.25, fire+down) == 1.6");
  ok(close(mutateContinuous(2.0, 0.25, stubRNG([0.9, 0.0])), 2.0), "mutate_continuous(2.0, 0.25, no-fire) == 2.0 (no-op)");
}

// --- apply_crossover key set (Basic breed) -------------------------------------------------------
// python: BasicTwoGoodAgent._CROSSOVER_KEYS == ('theta','gamma','delta','mut_rate','herder','herd_metric');
//         with k=1.0 and rng.random()==0.0 every key present in the snapshot is copied (all 6 change).
// The JS port names the same set {theta,gamma,delta,mutRate,herder,herdMetric} (camelCase mirror).
{
  const expectedKeys = ["theta", "gamma", "delta", "mutRate", "herder", "herdMetric"].sort();
  ok(JSON.stringify(BasicTwoGoodAgent._CROSSOVER_KEYS.slice().sort()) === JSON.stringify(expectedKeys),
    `Basic _CROSSOVER_KEYS == {theta,gamma,delta,mutRate,herder,herdMetric} (6 keys, mirrors Python)`);
  const basic = new BasicTwoGoodAgent(4, {
    vision: 1, metabolismSugar: 1, metabolismSpice: 1, sugar: 5, spice: 5, endowment: undefined,
    theta: 1.0, gamma: 1.0, delta: 1.0, mutRate: 1.0, herder: false, herdMetric: "wealth",
  });
  const snap = { theta: 9.0, gamma: 9.0, delta: 9.0, mutRate: 9.0, herder: true, herdMetric: "children" };
  const before = {};
  for (const k of expectedKeys) before[k] = basic[k];
  basic.applyCrossover(snap, 1.0, stubRNG([0, 0, 0, 0, 0, 0]));
  const changed = expectedKeys.filter((k) => basic[k] !== before[k]).sort();
  ok(JSON.stringify(changed) === JSON.stringify(expectedKeys), `apply_crossover(k=1, rng=0) copies all 6 heritable keys (changed: ${changed.join(",")})`);
}

// =================================================================================================
// (b) EMERGENT BANDS  (canonical config, >=80 ticks x 3 seeds)
// =================================================================================================
console.log("\n== (b) Emergent bands (canonical DGA: exchange+reproduction+herding, rule, basic) ==");

const SEEDS = [1, 2, 3];
const TICKS = 80;
const NON_PRICE_SERIES = [
  "population", "total_sugar", "total_spice", "births", "capital", "tfp",
  "mean_theta", "mean_r", "mean_children", "basic_share", "mean_gamma", "herder_share",
];
const mean = (xs) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0);
const stddev = (xs) => {
  if (xs.length < 2) return 0;
  const m = mean(xs);
  return Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / xs.length);
};
const cv = (xs) => { const m = mean(xs); return m > 0 ? stddev(xs) / m : 0; }; // within-period price dispersion

const pooledEarlyCV = [];
const pooledLateCV = [];

for (const seed of SEEDS) {
  const m = new SugarscapeExchangeModel({ n: 250, seed, reproduction: true, herding: true, breeds: "basic" });
  const giniSeries = [];
  const withinPeriodCV = [];
  m.recordBaseline();
  giniSeries.push(gini(m.agents.map((a) => a.good.sugar + a.good.spice))); // tick-0 near-equal baseline
  for (let t = 1; t <= TICKS; t++) {
    m.step();
    giniSeries.push(gini(m.agents.map((a) => a.good.sugar + a.good.spice)));
    withinPeriodCV.push(cv(m._market.periodPrices.slice())); // dispersion of THIS tick's trade prices
  }

  const price = m.data("average_price");
  const halfP = Math.floor(price.length / 2);

  // average_price becomes finite (a gmean exists in the late window)
  ok(price.slice(halfP).some(Number.isFinite), `seed ${seed}: average_price finite in late window`);

  // no NaN leaks into any NON-price emitted scalar (average_price is legitimately NaN before 1st trade)
  let cleanScalars = true;
  for (const name of NON_PRICE_SERIES) {
    if (m.data(name).some((v) => !Number.isFinite(v))) cleanScalars = false;
  }
  ok(cleanScalars, `seed ${seed}: no NaN/Inf leaked into any non-price collector`);

  // population / capital / births >= 0
  const popOk = m.data("population").every((v) => v >= 0);
  const capOk = m.data("capital").every((v) => v >= 0);
  const birthsOk = m.data("births").every((v) => v >= 0);
  ok(popOk && capOk && birthsOk, `seed ${seed}: population/capital/births all >= 0`);

  // Gini rises: tick-0 baseline < late-window mean (top quartile of the run)
  const gini0 = giniSeries[0];
  const giniLate = mean(giniSeries.slice(Math.floor(giniSeries.length * 0.75)));
  ok(giniLate > gini0, `seed ${seed}: wealth Gini rises (t0 ${gini0.toFixed(3)} -> late ${giniLate.toFixed(3)})`);

  // mean_r > 0 everywhere and self-regulates downward (late-window mean <= early-window mean)
  const r = m.data("mean_r");
  const halfR = Math.floor(r.length / 2);
  const rEarly = mean(r.slice(1, halfR));
  const rLate = mean(r.slice(halfR));
  ok(r.slice(1).every((v) => v > 0), `seed ${seed}: mean_r > 0 throughout`);
  ok(rLate <= rEarly + 1e-12, `seed ${seed}: mean_r self-regulates down (early ${rEarly.toFixed(4)} -> late ${rLate.toFixed(4)})`);

  // accumulate within-period price CV for the pooled dispersion-narrowing test
  const halfC = Math.floor(withinPeriodCV.length / 2);
  pooledEarlyCV.push(...withinPeriodCV.slice(5, halfC).filter((v) => v > 0));
  pooledLateCV.push(...withinPeriodCV.slice(halfC).filter((v) => v > 0));
}

// Price-dispersion stays BOUNDED (a functioning, non-degenerate discovery market), pooled across seeds.
// NOTE (2026-W38): the old gate asserted dispersion NARROWS ("Epstein-Axtell convergence"). That was an
// artifact of the pre-fix collapse — dispersion shrank only because gamma floor-pinned and prices
// converged to a degenerate value. With the Basic whipsaw fixed (holdings-sensitive reservation) and
// gamma DETERMINED BY THE GA (heritable/mutable/herded/selected, no within-life rule; DGA audit §5e–§5i),
// the market is stable and clamp-free but retains PERSISTENT preference heterogeneity, so within-period
// price dispersion does not shrink to zero — it stays bounded. The honest health check is boundedness, not
// narrowing.
{
  const earlyCV = mean(pooledEarlyCV);
  const lateCV = mean(pooledLateCV);
  ok(pooledEarlyCV.length > 0 && pooledLateCV.length > 0, "pooled within-period trade-price samples exist in both windows");
  ok(Number.isFinite(lateCV) && lateCV < 3.0,
     `within-period trade-price dispersion stays bounded (not degenerate/exploding): early CV ${earlyCV.toFixed(4)} -> late CV ${lateCV.toFixed(4)}`);
}

// =================================================================================================
console.log("");
if (failures === 0) {
  console.log("PASS — all deterministic cross-checks and emergent bands hold.");
  process.exit(0);
} else {
  console.log(`FAIL — ${failures} check(s) failed.`);
  process.exit(1);
}
