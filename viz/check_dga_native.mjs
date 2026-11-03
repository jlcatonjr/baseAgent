// check_dga_native.mjs — the REUSABLE fidelity driver for a NATIVE (compiled) two-good
// Sugarscape-with-exchange DGA port. Node ESM; no playwright.
//
// Usage:  node viz/check_dga_native.mjs <lang> <binary> <fixture.trace.json>
//   e.g.  node viz/check_dga_native.mjs c ports/c/build/dga viz/samples/c-dga.trace.json
//
// It is language-agnostic (the same driver serves cpp/rust later): it shells the port's `--selftest`
// mode and validates the EMITTED fixture, so any port that speaks the two contracts passes here.
//
// Two layers (plan tmp/by-week/2026-W37/dga-all-languages.plan.md, DA3/DA4):
//
//   (a) DETERMINISTIC GATE — the REAL fidelity check. FIXED, RNG-free inputs; the exact expected
//       value is computed by the real Python modules (models/sugarscape_agents.py,
//       models/sugarscape_genetics.py) via the `python3.12 -c "..."` one-liner shown in each comment,
//       and HARD-CODED here. The port's `--selftest` JSON must match. Covers BOTH breeds and the
//       reproduction/refuse paths. libm tolerance (DA4): TIGHT (<=1e-12) for sqrt/arithmetic/
//       settlement (correctly-rounded), LOOSE (~1e-9) for pow/exp/log (welfare, gmean, gamma-nudge —
//       NOT cross-libm correctly-rounded).
//
//   (b) EMERGENT BANDS — smoke test only, EXPLICITLY NON-DISCRIMINATING (DA4). Three independent RNGs
//       differ from Python, so a faithful and a subtly-wrong port both land in-band; the bands cannot
//       distinguish them. Fidelity rests ENTIRELY on (a). The bands merely catch a catastrophically
//       broken emit (no trades ever, population collapse, NaN token, a missing metric).
//
// Exit 0 iff every check in BOTH layers passes.

import { readFileSync } from "fs";
import { execFileSync } from "child_process";

const [, , LANG, BINARY, FIXTURE] = process.argv;
if (!LANG || !BINARY || !FIXTURE) {
  console.error("usage: node viz/check_dga_native.mjs <lang> <binary> <fixture.trace.json>");
  process.exit(2);
}

let failures = 0;
function ok(cond, msg) {
  if (cond) console.log(`  PASS  ${msg}`);
  else { console.log(`  FAIL  ${msg}`); failures += 1; }
}
const TIGHT = 1e-12;   // sqrt / arithmetic / settlement — IEEE correctly-rounded, cross-libm identical
const LIB = 1e-9;      // pow / exp / log — NOT cross-libm correctly-rounded (welfare, gmean, gamma-nudge)
const close = (a, b, tol) => Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= tol;

// =================================================================================================
// (a) DETERMINISTIC GATE — Python-derived expected values (one-liners reproduce each number).
// =================================================================================================
console.log(`\n== (a) Deterministic gate — ${LANG} port --selftest vs the real Python modules ==`);

let st;
try {
  const raw = execFileSync(BINARY, ["--selftest"], { encoding: "utf8" });
  st = JSON.parse(raw);
} catch (e) {
  console.log(`  FAIL  could not run/parse '${BINARY} --selftest': ${e.message}`);
  process.exit(1);
}

// --- 1. cobb_douglas_welfare (Optimizer) ---------------------------------------------------------
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import cobb_douglas_welfare as f;print(repr(f(10,5,2,3)))"
//   -> 2.586409289858933         (pow/exp/log ⇒ LIB tolerance)
ok(close(st.welfare_10_5_2_3, 2.586409289858933, LIB),
  `welfare(10,5,2,3) == 2.586409289858933 (got ${st.welfare_10_5_2_3})`);

// --- 2. mrs / reservation_mrs (Optimizer) --------------------------------------------------------
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import TwoGoodSugarAgent as A;from baseagent import Endowment;a=A(0,1,2,3,10,5,Endowment());print(repr(a.mrs()),repr(a.reservation_mrs()))"
//   -> 0.33333333333333337 0.33333333333333337    (pure division ⇒ TIGHT)
ok(close(st.mrs_10_5_2_3, 0.33333333333333337, TIGHT),
  `mrs(sugar=10,spice=5,ms=2,mt=3) == 0.33333333333333337 (got ${st.mrs_10_5_2_3})`);
ok(close(st.reservation_mrs_10_5_2_3, 0.33333333333333337, TIGHT),
  `reservation_mrs (markup 1.0) == mrs (got ${st.reservation_mrs_10_5_2_3})`);

// --- 3. Optimizer SYMMETRIC settlement (natural termination) -------------------------------------
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import TwoGoodSugarAgent as T,Market;from models.sugarscape import Grid;from baseagent import Endowment;import math;A=T(1,1,1,1,2,20,Endowment());B=T(2,1,1,1,20,2,Endowment());m=Market(Grid(5,5,torus=True));d=m._trade_pair(A,B);g=math.exp(sum(math.log(p) for p in m.period_prices)/len(m.period_prices));print(d,len(m.period_prices),g,A.good,B.good)"
//   -> True 9 1.0 {'sugar': 11, 'spice': 11.0} {'sugar': 11, 'spice': 11.0}
{
  const s = st.sym;
  ok(s.did === true, "SYM: a trade occurred");
  ok(s.units === 9, `SYM: settled in 9 units (got ${s.units})`);
  ok(close(s.gmean, 1.0, LIB), `SYM: geometric-mean price == 1.0 (got ${s.gmean})`);   // exp(0) ⇒ LIB
  ok(s.a_sugar === 11 && close(s.a_spice, 11.0, TIGHT), `SYM: A == {11, 11} (got ${s.a_sugar}, ${s.a_spice})`);
  ok(s.b_sugar === 11 && close(s.b_spice, 11.0, TIGHT), `SYM: B == {11, 11} (got ${s.b_sugar}, ${s.b_spice})`);
  ok(s.a_sugar + s.b_sugar === 22 && close(s.a_spice + s.b_spice, 22.0, TIGHT), "SYM: both goods conserved (22, 22)");
}

// --- 4. Optimizer ASYMMETRIC first unit — price = geometric mean sqrt(vb*vs) ----------------------
// A=T(aid=1,vision=1,ms=1,mt=2,sugar=3,spice=30) [mrs 5.0, buyer]; B=T(aid=2,vision=1,ms=2,mt=1,sugar=25,spice=4) [mrs 0.32, seller]
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import TwoGoodSugarAgent as T,Market;from models.sugarscape import Grid;from baseagent import Endowment;A=T(1,1,1,2,3,30,Endowment());B=T(2,1,2,1,25,4,Endowment());m=Market(Grid(5,5,torus=True),max_units_per_pair=1);d=m._trade_pair(A,B);print(d,m.period_prices[0],A.good,B.good)"
//   -> price = sqrt(5.0*0.32) = 1.2649110640673518 ; A={sugar:4, spice:28.735088935932648}; B={sugar:24, spice:5.264911064067352}
{
  const s = st.asy;
  ok(s.did === true, "ASY first-unit: a trade occurred");
  ok(close(s.price0, 1.2649110640673518, TIGHT), `ASY: price == sqrt(5*0.32) == 1.2649110640673518 (got ${s.price0})`);  // sqrt ⇒ TIGHT
  ok(s.a_sugar === 4 && close(s.a_spice, 28.735088935932648, TIGHT), `ASY: buyer A == {4, 28.735088935932648} (got ${s.a_sugar}, ${s.a_spice})`);
  ok(s.b_sugar === 24 && close(s.b_spice, 5.264911064067352, TIGHT), `ASY: seller B == {24, 5.264911064067352} (got ${s.b_sugar}, ${s.b_spice})`);
}

// --- 5. BASIC settlement (holdings-sensitive (spice/sugar)/gamma reservation + would_cross_target) --
//     Reservation form changed to holdings-sensitive (2026-W38); this case's result is UNCHANGED because
//     the would_cross_target satiation stop dominates it (still 11 units, same final holdings).
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import BasicTwoGoodAgent as B,Market;from models.sugarscape import Grid;from baseagent import Endowment;A=B(1,1,1,1,5,20,Endowment(),gamma=0.5);Bb=B(2,1,1,1,20,5,Endowment(),gamma=2.0);m=Market(Grid(5,5,torus=True));d=m._trade_pair(A,Bb);print(d,len(m.period_prices),A.good,Bb.good)"
//   -> A(reservation (20/5)/0.5=8.0, sugar-buyer); B(reservation (5/20)/2.0=0.125, seller); would_cross_target
//      stops both at 11 units (same final holdings as the pre-fix 1/gamma form — the satiation stop dominates)
//   -> True 11 {'sugar': 16, 'spice': 9.0} {'sugar': 9, 'spice': 16.0}   (satiation stops both at 11 units)
{
  const s = st.basic;
  ok(s.did === true, "BASIC: a trade occurred");
  ok(s.units === 11, `BASIC: satiation stops at 11 units (got ${s.units})`);
  ok(s.a_sugar === 16 && close(s.a_spice, 9.0, TIGHT), `BASIC: buyer A == {16, 9} (got ${s.a_sugar}, ${s.a_spice})`);
  ok(s.b_sugar === 9 && close(s.b_spice, 16.0, TIGHT), `BASIC: seller B == {9, 16} (got ${s.b_sugar}, ${s.b_spice})`);
}

// --- 6. reservation_check is a NO-OP (gamma is GA-determined, 2026-W38; DGA audit doc §5i) --------
// The former per-period gamma-nudge was removed: `gamma` is now determined by competition via the
// distributed GA (heritable/mutable/herded/selected), not a hand-coded within-life rule. So
// reservation_check must leave gamma unchanged.
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import BasicTwoGoodAgent as B;from baseagent import Endowment;b=B(3,1,1,1,10,20,Endowment(),gamma=1.0,delta=0.5,init_endow={'sugar':10,'spice':8});b.reservation_check();print(repr(b.gamma))"
//   -> 1.0    (no-op)
{
  const s = st.reservation_check;
  ok(close(s.gamma_before, 1.0, TIGHT), `reservation_check: gamma_before == 1.0 (got ${s.gamma_before})`);
  ok(close(s.gamma_after, 1.0, TIGHT), `reservation_check: gamma_after == 1.0 no-op (got ${s.gamma_after})`);
}

// --- 7. reproduction gift-split (gift=crit/2, int() sugar truncation, parent debit) ---------------
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import BasicTwoGoodAgent as B;from baseagent import Endowment;p=B(4,1,1,1,25,20,Endowment(),theta=2.0,init_endow={'sugar':10,'spice':8});c=p.reproduction_criteria();g={k:c[k]/2.0 for k in p.good};g['sugar']=int(g['sugar']);[p.good.__setitem__(k,p.good[k]-g[k]) for k in p.good];print(c,g,p.good)"
//   -> crit {'sugar':20.0,'spice':16.0}; gift {'sugar':10,'spice':8.0}; parent_after {'sugar':15,'spice':12.0}; child gets gift {10, 8.0}
{
  const s = st.reproduction;
  ok(close(s.crit_sugar, 20.0, TIGHT) && close(s.crit_spice, 16.0, TIGHT), `reproduction: crit == {20, 16} (got ${s.crit_sugar}, ${s.crit_spice})`);
  ok(s.gift_sugar === 10 && close(s.gift_spice, 8.0, TIGHT), `reproduction: gift == {10 (int-trunc), 8} (got ${s.gift_sugar}, ${s.gift_spice})`);
  ok(s.parent_sugar === 15 && close(s.parent_spice, 12.0, TIGHT), `reproduction: parent debited to {15, 12} (got ${s.parent_sugar}, ${s.parent_spice})`);
  ok(s.child_sugar === 10 && close(s.child_spice, 8.0, TIGHT), `reproduction: child endowed {10, 8} (got ${s.child_sugar}, ${s.child_spice})`);
  ok(s.parent_sugar + s.child_sugar === 25 && close(s.parent_spice + s.child_spice, 20.0, TIGHT), "reproduction: goods conserved (parent+child == {25, 20})");
}

// --- 8. mutual-benefit REFUSE (vs < price < vb fails ⇒ no trade) ----------------------------------
// python3.12 -c "import sys;sys.path.insert(0,'.');from models.sugarscape_agents import TwoGoodSugarAgent as T,Market;from models.sugarscape import Grid;from baseagent import Endowment;A=T(1,1,1,1,0,20,Endowment());B=T(2,1,1,1,20,2,Endowment());m=Market(Grid(5,5,torus=True));d=m._trade_pair(A,B);print(d,len(m.period_prices),A.good,B.good)"
//   -> buyer A out of sugar ⇒ reservation inf ⇒ price inf ⇒ (price < vb) is (inf < inf) = False ⇒ gate refuses
//   -> False 0 {'sugar': 0, 'spice': 20} {'sugar': 20, 'spice': 2}   (no unit trades; holdings unchanged)
{
  const s = st.refuse;
  ok(s.did === false, "REFUSE: no trade occurred (did === false)");
  ok(s.units === 0, `REFUSE: zero units settled (got ${s.units})`);
  ok(s.a_sugar === 0 && close(s.a_spice, 20.0, TIGHT) && s.b_sugar === 20 && close(s.b_spice, 2.0, TIGHT),
    `REFUSE: both agents' holdings unchanged (A {0,20}, B {20,2})`);
}

// =================================================================================================
// (b) EMERGENT BANDS — non-discriminating smoke test over the emitted fixture.
// =================================================================================================
console.log(`\n== (b) Emergent bands — ${FIXTURE} (smoke test only, NON-discriminating per DA4) ==`);

const rawFixture = readFileSync(FIXTURE, "utf8");
ok(!/[^"\w.]NaN/.test(rawFixture), "fixture contains no bare NaN token (JSON-safe)");
let trace;
try { trace = JSON.parse(rawFixture); ok(true, "fixture parses as JSON"); }
catch (e) { ok(false, `fixture parses as JSON: ${e.message}`); trace = { frames: [] }; }

ok(trace.schema === "baseagent-trace/v1", `schema == baseagent-trace/v1 (got ${trace.schema})`);
ok(trace.cell_kind === "scalar", `cell_kind == scalar (got ${trace.cell_kind})`);
ok(trace.legend === undefined, "no legend emitted (DA2 — DGA render computes its own ramp)");

const frames = trace.frames || [];
ok(frames.length > 1, `fixture has frames (got ${frames.length})`);

const METRICS = ["population", "average_price", "gini_wealth", "tfp", "capital",
  "mean_r", "mean_theta", "births", "basic_share", "mean_gamma", "herder_share", "exchanges", "price_dispersion"];

// all 13 scalars present in EVERY frame (average_price and price_dispersion may be JSON null when no trades that
// tick). exchanges / price_dispersion are bookkeeping on the Market's per-tick price list (no draw), added 2026-11-02.
let allPresent = true;
for (const f of frames) {
  const sc = f.scalars || {};
  for (const k of METRICS) if (!(k in sc)) { allPresent = false; break; }
  if (!allPresent) break;
}
ok(allPresent, "all 13 DGA scalars present in every frame");
// exchanges counts units settled; price_dispersion is null exactly when none settled.
const exOk = frames.every((f) => { const e = f.scalars.exchanges, d = f.scalars.price_dispersion;
  return Number.isInteger(e) && e >= 0 && ((e === 0) === (d === null)) && (d === null || d >= 0); });
ok(exOk, "exchanges is a non-negative integer and price_dispersion is null exactly when it is 0");

// no NON-price scalar is null/NaN (average_price is legitimately null before/without a trade).
let cleanNonPrice = true;
for (const f of frames) {
  const sc = f.scalars || {};
  for (const k of METRICS) {
    if (k === "average_price" || k === "price_dispersion") continue;   // price statistics: null when no unit traded
    if (sc[k] == null || !Number.isFinite(sc[k])) { cleanNonPrice = false; break; }
  }
  if (!cleanNonPrice) break;
}
ok(cleanNonPrice, "every non-price scalar is finite in every frame");

// average_price finite in at least one frame (a market cleared at least once).
const priceFinite = frames.some((f) => Number.isFinite((f.scalars || {}).average_price));
ok(priceFinite, "average_price is finite in at least one frame (the market cleared)");

// population / capital >= 0 everywhere, and grow (reproduction drives expansion).
const pop = frames.map((f) => f.scalars.population);
const cap = frames.map((f) => f.scalars.capital);
ok(pop.every((v) => v >= 0) && cap.every((v) => v >= 0), "population/capital >= 0 in every frame");
ok(pop[pop.length - 1] > pop[0], `population grows (first ${pop[0]} -> last ${pop[pop.length - 1]})`);
ok(frames.every((f) => f.scalars.births >= 0), "births >= 0 in every frame");

// Gini rises from the tick-0 baseline to the late window (inequality emerges).
const gini = frames.map((f) => f.scalars.gini_wealth);
const gini0 = gini[0];
const late = gini.slice(Math.floor(gini.length * 0.75));
const giniLate = late.reduce((a, b) => a + b, 0) / late.length;
ok(giniLate > gini0, `wealth Gini rises (t0 ${gini0.toFixed(3)} -> late ${giniLate.toFixed(3)})`);

// =================================================================================================
console.log("");
if (failures === 0) {
  console.log(`PASS — ${LANG}: deterministic gate + emergent bands hold.`);
  process.exit(0);
} else {
  console.log(`FAIL — ${LANG}: ${failures} check(s) failed.`);
  process.exit(1);
}
