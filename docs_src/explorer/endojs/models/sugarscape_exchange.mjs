// sugarscape_exchange.mjs — the two-good Sugarscape-with-exchange distributed genetic algorithm (DGA),
// a POLA-structured Endo.js port of the two-good tier in models/sugarscape_agents.py +
// models/sugarscape.py (Epstein & Axtell 1996 ch. 4 "Sugar and Spice"; Johnson, Caton, Miljkovic &
// Rayamajhee, *The Market Algorithm as Distributed Genetic Algorithm*).
//
// SOURCE OF RECORD: the economics is verbatim from models/sugarscape_agents.py — two-good SugarField,
// ResourceView (two-good look/harvest), TwoGoodSugarAgent (Cobb-Douglas welfare movement, MRS
// valuation), BasicTwoGoodAgent (gamma/delta/reservation_check), the model-owned Market (quote →
// match → retrade at the geometric mean → mutual-benefit gate → per-breed satiation → settlement →
// period_price), reproduction_criteria/can_reproduce/make_child, apply_crossover. Orchestration
// (landscape peaks, step() order, collectors) is verbatim from models/sugarscape.py.
//
// CANONICAL CONFIG (the DGA plan's): exchange=True, reproduction=True, herding=True, decisions="rule",
// breeds="basic". decisions="rule" ⇒ no trade backend ⇒ every agent's reservation markup stays 1.0
// (no augment). This file implements the Basic breed (what makes mean_r / basic_share / mean_gamma
// meaningful) alongside the Optimizer it inherits from.
//
// POLA: the Market is MODEL-OWNED (agents never hold it); each agent reaches the world only through a
// scoped ResourceView + its own private RNG substream — no model back-reference. Cross-language RNG
// differs from Python (mulberry32 vs SHA-512), so parity is qualitative (bands), not bit-exact; the
// substream key structure ("genome:i", "herd:aid:ticks", child_aid) is mirrored so within-run
// independence holds.

import { Agent, Model, Grid, RandomActivation, maybeHarden } from "../core/index.mjs";
import * as augmented from "../core/augmented.mjs";   // Route-C native-LLM decision seam (inert unless armed)
import {
  mutateContinuous, mutateBoolean, drawMutRate, drawTheta, drawGamma, drawDelta, inheritTheta,
  THETA_MIN, THETA_MAX,
} from "./genetics.mjs";

// ------------------------------------------------------------------------------------------------
// The environment the MODEL owns (never handed to an agent): a per-cell, per-good resource grid.
// ------------------------------------------------------------------------------------------------
class SugarField {
  constructor(width, height, growback = 1, goods = ["sugar", "spice"]) {
    this.width = width;
    this.height = height;
    this.growback = growback;
    this.goods = goods.slice();
    this.value = new Map(); // good -> Map("x,y" -> current)
    this._cap = new Map(); // good -> Map("x,y" -> capacity)
    for (const g of this.goods) {
      this.value.set(g, new Map());
      this._cap.set(g, new Map());
    }
  }
  setCapacity(x, y, cap, good = "sugar") {
    const k = `${x},${y}`;
    this._cap.get(good).set(k, cap);
    this.value.get(good).set(k, cap); // sites begin fully grown (at capacity)
  }
  sugarAt(x, y, good = "sugar") {
    return this.value.get(good).get(`${x},${y}`) ?? 0;
  }
  harvest(x, y, good = "sugar") {
    const k = `${x},${y}`;
    const amount = this.value.get(good).get(k) ?? 0;
    this.value.get(good).set(k, 0);
    return amount;
  }
  grow() {
    const gb = this.growback;
    for (const g of this.goods) {
      const cap = this._cap.get(g);
      const val = this.value.get(g);
      for (const [k, c] of cap) {
        const s = val.get(k);
        if (s < c) val.set(k, Math.min(c, s + gb));
      }
    }
  }
}

// ------------------------------------------------------------------------------------------------
// The two-good scoped capability (POLA): see sugar+spice within THIS agent's vision, move+harvest
// from THIS agent's position. Neighbour identity is never exposed — matching stays a Market concern.
// grid/field/agent captured in the closure. Mirrors ResourceView(SugarView) in sugarscape_agents.py.
// ------------------------------------------------------------------------------------------------
function makeResourceView(grid, field, agent, vision) {
  const wrap = (x, y) => {
    if (grid.torus) {
      return [((x % grid.width) + grid.width) % grid.width, ((y % grid.height) + grid.height) % grid.height];
    }
    if (x >= 0 && x < grid.width && y >= 0 && y < grid.height) return [x, y];
    return null;
  };
  const here = () => grid.positionOf(agent);
  const visibleAxisCells = () => {
    const [cx, cy] = here();
    const out = [];
    for (let d = 1; d <= vision; d++) {
      for (const [dx, dy] of [[d, 0], [-d, 0], [0, d], [0, -d]]) {
        const w = wrap(cx + dx, cy + dy);
        if (w) out.push([w, d]);
      }
    }
    return out;
  };
  return maybeHarden({
    here,
    /** Rule-M two-good candidate set: own site (dist 0) + every UNOCCUPIED visible site, as
     *  [cell, sugar, spice, dist]. */
    look() {
      const [cx, cy] = here();
      const candidates = [[[cx, cy], field.sugarAt(cx, cy, "sugar"), field.sugarAt(cx, cy, "spice"), 0]];
      for (const [cell, dist] of visibleAxisCells()) {
        const [wx, wy] = cell;
        if ((wx !== cx || wy !== cy) && grid.occupant(cell) === null) {
          candidates.push([cell, field.sugarAt(wx, wy, "sugar"), field.sugarAt(wx, wy, "spice"), dist]);
        }
      }
      return candidates;
    },
    /** Move to the current site or a site on the N/S/E/W rays within vision (the rule-M candidates); throws
     *  otherwise (bounded since 1.1, ABM audit KF-01). */
    moveTo: (cell) => {
      const [cx, cy] = here();
      if (Array.isArray(cell) && cell[0] === cx && cell[1] === cy) return;   // staying put: the common case
      const [x, y] = grid.cell(cell);
      if (x === cx && y === cy) return;
      const [dx, dy] = grid.offset([cx, cy], [x, y]);                       // on a N/S/E/W ray, within vision
      if ((dy === 0 && dx <= vision) || (dx === 0 && dy <= vision)) { grid.move(agent, [x, y]); return; }
      throw new RangeError(`cell ${JSON.stringify(cell)} is not within this agent's vision ${vision}`);
    },
    harvestBoth() {
      const [x, y] = here();
      return { sugar: field.harvest(x, y, "sugar"), spice: field.harvest(x, y, "spice") };
    },
  });
}

// ------------------------------------------------------------------------------------------------
// Cobb-Douglas welfare W = ws^(m_s/m_T) * wt^(m_t/m_T), w_g = holding_g / metabolism_g. Verbatim
// from sugarscape_agents.cobb_douglas_welfare. Zero in either good ⇒ zero welfare.
// ------------------------------------------------------------------------------------------------
export function cobbDouglasWelfare(sugar, spice, mSugar, mSpice) {
  const mt = mSugar + mSpice;
  const ws = mSugar ? sugar / mSugar : sugar;
  const wt = mSpice ? spice / mSpice : spice;
  if (ws <= 0 || wt <= 0) return 0.0;
  return ws ** (mSugar / mt) * wt ** (mSpice / mt);
}

// Basic-breed movement CES substitution parameter. The Basic ranks sites by a gamma-weighted CES of
// prospective holdings, elasticity sigma = 1/(1-rho): rho=1 is the paper's linear/perfect-substitutes
// Eq. 8 (no diminishing returns -> plows into single-good territory and strands on the patch margin,
// collapsing the split map under Leontief); rho->0 is Cobb-Douglas (fully deficiency-seeking, but the
// resulting low death rate weakens the mean_r self-regulation signature). rho=0.6 (sigma=2.5, strong-
// but-imperfect substitutes) is the calibrated middle: it eliminates the margin-stranding and keeps the
// split map viable WHILE preserving mean_r self-regulation (validated: 0 stranded + mean_r down on 5/5
// seeds). A DELIBERATE, calibrated replacement for the linear Eq. 8; the Optimizer already moves by a
// (metabolism-weighted) Cobb-Douglas, so both breeds are deficiency-seeking.
const MOVE_RHO = 0.6;


// ------------------------------------------------------------------------------------------------
// The Optimizer breed: holds two goods, moves by Cobb-Douglas welfare, values by MRS. Its `step` does
// movement + harvest ONLY; the model applies the market phase and metabolism/death after. Mirrors
// TwoGoodSugarAgent in sugarscape_agents.py.
// ------------------------------------------------------------------------------------------------
export class TwoGoodSugarAgent extends Agent {
  static breed = "optimizer";

  constructor(aid, {
    vision, metabolismSugar, metabolismSpice, sugar, spice, endowment,
    theta = 0.0, mutRate = 0.0, initEndow = null, gamma = 1.0, delta = 0.0,
    herder = false, herdMetric = "wealth",
  }) {
    super(aid, endowment);
    this.vision = vision;
    this.metabolism = metabolismSugar; // sugar metabolism mirror (inherited-helper parity)
    this.good = { sugar, spice };
    this.metabolism2 = { sugar: metabolismSugar, spice: metabolismSpice };
    this.sugar = sugar; // inherited `sugar` mirror (telemetry / gini)
    this.alive = true;
    this._markup = 1.0; // reservation-price multiplier; 1.0 = rule (no backend adjustment)
    // Distributed-GA genome (inert 0/None unless the model draws it).
    this.theta = theta;
    this.mutRate = mutRate;
    this.initEndow = initEndow ? { ...initEndow } : { sugar, spice };
    this.nChildren = 0;
    // Heuristic-breed genome, carried by both breeds (latent for an Optimizer).
    this.gamma = gamma;
    this.delta = delta;
    // Herding / crossover state.
    this.herder = herder;
    this.herdMetric = herdMetric; // "wealth" | "children"
    this.bestPartner = null;
  }

  get breed() {
    return this.constructor.breed;
  }

  // -- movement (welfare-maximizing generalization of Rule M) ------------------------------------
  step() {
    if (!this.alive) return;
    const view = this.cap("resource");
    const candidates = view.look();
    const bestCell = this._choose(candidates);
    const [hx, hy] = view.here();
    if (bestCell[0] !== hx || bestCell[1] !== hy) view.moveTo(bestCell);
    const h = view.harvestBoth();
    this.good.sugar += h.sugar;
    this.good.spice += h.spice;
  }

  _choose(candidates) {
    const ms = this.metabolism2.sugar;
    const mt = this.metabolism2.spice;
    const s = this.good.sugar;
    const t = this.good.spice;
    const scored = candidates.map(([cell, cs, ct, dist]) =>
      [cobbDouglasWelfare(s + cs, t + ct, ms, mt), dist, cell]);
    let bestW = -Infinity;
    for (const sc of scored) if (sc[0] > bestW) bestW = sc[0];
    let nearest = Infinity;
    for (const sc of scored) if (sc[0] === bestW && sc[1] < nearest) nearest = sc[1];
    const winners = scored.filter((sc) => sc[0] === bestW && sc[1] === nearest).map((sc) => sc[2]);
    // PARITY: draw the rule's optimal-tie winner exactly as before (keeps the rng stream). NODE-UP: the
    // LLM then chooses among ALL candidates (described with sugar/spice/distance), byte-identical to the
    // python-native describe; fail-closed to the rule cell.
    const ruleCell = winners[winners.length === 1 ? 0 : this.cap("rng").intBelow(winners.length)];
    const ruleIdx = candidates.findIndex(([cell]) => cell[0] === ruleCell[0] && cell[1] === ruleCell[1]);
    const feats = [];
    for (const [, cs, ct, dist] of candidates) feats.push(cs, ct, dist);
    const idx = augmented.pickDesc(candidates.length, ruleIdx < 0 ? 0 : ruleIdx, "dgadesc", feats);
    return candidates[idx][0];
  }

  // -- valuation (computed from OWN state only) --------------------------------------------------
  mrs() {
    const ms = this.metabolism2.sugar;
    const mt = this.metabolism2.spice;
    const s = this.good.sugar;
    const t = this.good.spice;
    if (s <= 0) return Infinity; // out of sugar — maximal willingness to buy it
    if (t <= 0) return 1e-9; // out of spice — cannot pay, effectively a seller
    return (t / mt) / (s / ms);
  }

  reservationMrs() {
    const base = this.mrs();
    if (!Number.isFinite(base)) return base;
    return Math.max(1e-6, base * this._markup);
  }

  // decisions="rule": markup stays 1.0 (no backend). Kept as a seam for parity with the Python source.
  decideMarkup(/* publicPrice */) {
    this._markup = 1.0;
  }

  payMetabolism() {
    // A single, fixed LEONTIEF rule: two goods are strict survival complements, so the agent dies if
    // EITHER good depletes (goes below zero) — even when the other is abundant. There is no subsistence
    // (single-good) tolerance. Mirrors TwoGoodSugarAgent.pay_metabolism in the Python source.
    this.good.sugar -= this.metabolism2.sugar;
    this.good.spice -= this.metabolism2.spice;
    this.sugar = this.good.sugar; // keep the inherited mirror in sync
    if (this.good.sugar < 0 || this.good.spice < 0) this.alive = false;
  }

  // -- distributed-GA reproduction predicate (computed from OWN state only) -----------------------
  reproductionCriteria() {
    const out = {};
    for (const g of Object.keys(this.good)) out[g] = this.theta * this.initEndow[g];
    return out;
  }

  canReproduce() {
    if (this.theta <= 0 || !this.alive) return false;
    const crit = this.reproductionCriteria();
    return Object.keys(this.good).every((g) => this.good[g] > crit[g]);
  }

  // -- mixed-market trade seams (breed-agnostic Market; Optimizer values by MRS) ------------------
  sugarReservation() {
    return this.reservationMrs();
  }

  wouldCrossTarget(/* afterSugar, afterSpice */) {
    return false; // Optimizer has no satiation stop (reservation cross + gate handle it)
  }

  herdFitness() {
    if (this.herdMetric === "children") return this.nChildren;
    return this.good.sugar + this.good.spice;
  }

  traitSnapshot() {
    return { theta: this.theta, herder: this.herder, herdMetric: this.herdMetric };
  }

  static _CROSSOVER_KEYS = ["theta", "herder", "herdMetric"];

  applyCrossover(snapshot, k, rng) {
    for (const key of this.constructor._CROSSOVER_KEYS) {
      if (Object.prototype.hasOwnProperty.call(snapshot, key) && rng.random() < k) {
        this[key] = snapshot[key];
      }
    }
  }

  _inheritHerdingFlags(childR, rng, herding) {
    if (!herding) return [this.herder, this.herdMetric];
    return [mutateBoolean(this.herder, childR, rng), this._mutateMetric(childR, rng)];
  }

  _mutateMetric(r, rng) {
    const flip = mutateBoolean(this.herdMetric === "children", r, rng);
    return flip ? "children" : "wealth";
  }

  /** Construct this agent's asexual child — the breed-agnostic reproduction seam for BOTH breeds.
   *  breedMutation / rScale kept at the Python defaults (false / 1.0) for the canonical config. */
  makeChild(childAid, gift, rng, herding, breedMutation = false, rScale = 1.0) {
    let childIsBasic = this.breed === "basic";
    if (breedMutation) childIsBasic = mutateBoolean(childIsBasic, this.mutRate, rng);
    // child_r: a Basic child inherits+mutates the parent's r; an Optimizer child draws fresh.
    const childR = childIsBasic ? mutateContinuous(this.mutRate, this.mutRate, rng) : drawMutRate(rng);
    const effR = childR * rScale;
    const childTheta = inheritTheta(this.theta, effR, rng);
    let childGamma = this.gamma;
    let childDelta = this.delta;
    if (childIsBasic) {
      childGamma = mutateContinuous(this.gamma, effR, rng);
      childDelta = mutateContinuous(this.delta, effR, rng);
    }
    const [childHerder, childMetric] = this._inheritHerdingFlags(childR, rng, herding);
    const Cls = childIsBasic ? BasicTwoGoodAgent : TwoGoodSugarAgent;
    return new Cls(childAid, {
      vision: this.vision,
      metabolismSugar: this.metabolism2.sugar, metabolismSpice: this.metabolism2.spice,
      sugar: gift.sugar, spice: gift.spice, endowment: undefined,
      theta: childTheta, mutRate: childR, initEndow: { ...gift },
      gamma: childGamma, delta: childDelta, herder: childHerder, herdMetric: childMetric,
    });
  }
}

// ------------------------------------------------------------------------------------------------
// The Basic heuristic breed: a scalar reservation ratio gamma (preferred spice:sugar) + change rate
// delta. Moves by a gamma-weighted valuation, trades by a HOLDINGS-SENSITIVE (spice/sugar)/gamma
// reservation (self-limiting) with a satiation stop. gamma is GA-DETERMINED — reservationCheck is a
// no-op (no within-life nudge, no clamp; audit §5e/§5i). Mirrors BasicTwoGoodAgent.
// ------------------------------------------------------------------------------------------------
export class BasicTwoGoodAgent extends TwoGoodSugarAgent {
  static breed = "basic";
  static _CROSSOVER_KEYS = ["theta", "gamma", "delta", "mutRate", "herder", "herdMetric"];

  // -- movement: DEFICIENCY-SEEKING gamma-weighted CES site valuation (see MOVE_RHO) -------------
  // The Basic ranks visible sites by a gamma-weighted CES of prospective holdings,
  //   V = ( a*(s+cs)^rho + b*(t+ct)^rho )^(1/rho),   a=1/(1+g), b=g/(1+g),   rho = MOVE_RHO = 0.6.
  // The mild concavity (elasticity 2.5) gives diminishing returns, so a Basic already rich in one good is
  // pulled toward the OTHER good — back toward the divide where it can trade — instead of plowing into
  // single-good territory and stranding on the sparse patch margin (where, under the fixed Leontief rule,
  // it starves of the good it lacks and the split map collapses). rho=0.6 is calibrated to eliminate the
  // stranding while KEEPING the mean_r self-regulation signature (see MOVE_RHO). This deliberately replaces
  // the paper's linear Eq. 8; the Optimizer already moves by a Cobb-Douglas, so both breeds now diminish.
  _choose(candidates) {
    const g = this.gamma > 0 ? this.gamma : 1e-6;
    const s = this.good.sugar;
    const t = this.good.spice;
    const a = 1 / (1 + g), b = g / (1 + g);   // gamma-weighted CES: peaks at spice/sugar == gamma
    const scored = candidates.map(([cell, cs, ct, dist]) =>
      [(a * ((s + cs) ** MOVE_RHO) + b * ((t + ct) ** MOVE_RHO)) ** (1 / MOVE_RHO), dist, cell]);
    let bestV = -Infinity;
    for (const sc of scored) if (sc[0] > bestV) bestV = sc[0];
    let nearest = Infinity;
    for (const sc of scored) if (sc[0] === bestV && sc[1] < nearest) nearest = sc[1];
    const winners = scored.filter((sc) => sc[0] === bestV && sc[1] === nearest).map((sc) => sc[2]);
    // PARITY: draw the rule's optimal-tie winner (keeps the rng stream). NODE-UP: the LLM then chooses
    // among ALL candidates (described sugar/spice/distance), byte-identical to python; fail-closed.
    const ruleCell = winners[winners.length === 1 ? 0 : this.cap("rng").intBelow(winners.length)];
    const ruleIdx = candidates.findIndex(([cell]) => cell[0] === ruleCell[0] && cell[1] === ruleCell[1]);
    const feats = [];
    for (const [, cs, ct, dist] of candidates) feats.push(cs, ct, dist);
    const idx = augmented.pickDesc(candidates.length, ruleIdx < 0 ? 0 : ruleIdx, "dgadesc", feats);
    return candidates[idx][0];
  }

  // -- mixed-market trade seams (Basic values by gamma) ------------------------------------------
  sugarReservation() {
    // HOLDINGS-SENSITIVE reservation price for sugar (analogous to the Optimizer's MRS, with gamma the
    // preference target): (spice/sugar)/gamma. Varies within the retrade loop so trades SELF-LIMIT at the
    // target instead of running to depletion — fixes the Basic whipsaw (see DGA audit doc §5e).
    const s = this.good.sugar;
    const t = this.good.spice;
    if (s <= 0) return Infinity;   // out of sugar — maximal willingness to buy it
    if (t <= 0) return 1e-6;       // out of spice — nothing to pay
    const g = this.gamma > 0 ? this.gamma : 1e-6;
    return (t / s) / g;
  }

  wouldCrossTarget(afterSugar, afterSpice) {
    if (afterSugar <= 0 || afterSpice <= 0) return true; // undefined post-trade ratio — refuse
    if (this.good.sugar <= 0) return false; // was zero (ratio ≫ gamma) → buying sugar helps
    const before = this.good.spice / this.good.sugar;
    const after = afterSpice / afterSugar;
    return (before - this.gamma) * (after - this.gamma) < 0;
  }

  reservationCheck() {
    // NO-OP: gamma is DETERMINED BY COMPETITION via the distributed GA (heritable/mutable/herded/
    // selected), not by a hand-coded within-life update. The former per-period gamma-nudge was removed;
    // there is no clamp. See DGA audit doc §5i. Kept (not deleted) so the step-loop call site is uniform.
  }

  traitSnapshot() {
    return {
      theta: this.theta, gamma: this.gamma, delta: this.delta,
      mutRate: this.mutRate, herder: this.herder, herdMetric: this.herdMetric,
    };
  }
}

// ------------------------------------------------------------------------------------------------
// The MODEL's bilateral exchange institution (Epstein & Axtell rule T). Model-owned; agents never
// hold it. Matches von-Neumann neighbours with differing reservations, prices at the geometric mean,
// settles atomically one unit of sugar for `price` spice, repeating until reservations cross or
// holdings bind. Verbatim from Market in sugarscape_agents.py.
// ------------------------------------------------------------------------------------------------
export class Market {
  constructor(grid, maxUnitsPerPair = 50) {
    this._grid = grid;
    this.periodPrices = [];
    this.periodPrice = NaN;
    this.maxUnitsPerPair = maxUnitsPerPair;
  }

  _neighbours(agent) {
    const here = this._grid.positionOf(agent);
    const out = [];
    for (const cell of this._grid.neighbourhood(here, 1, false)) {
      const occ = this._grid.occupant(cell);
      if (occ !== null && occ.alive && occ !== agent) out.push(occ);
    }
    return out;
  }

  run(agents, rng) {
    this.periodPrices = [];
    const order = agents.slice();
    rng.shuffle(order);
    const traded = new Set();
    for (const a of order) {
      if (!a.alive || traded.has(a)) continue;
      const partners = this._neighbours(a).filter((p) => !traded.has(p));
      if (partners.length === 0) continue;
      const b = partners.length === 1 ? partners[0] : rng.choice(partners);
      if (this._tradePair(a, b)) {
        traded.add(a);
        traded.add(b);
      }
    }
    this.periodPrice = this.periodPrices.length
      ? Math.exp(this.periodPrices.reduce((acc, p) => acc + Math.log(p), 0) / this.periodPrices.length)
      : NaN;
  }

  _tradePair(a, b) {
    let did = false;
    for (let i = 0; i < this.maxUnitsPerPair; i++) {
      const ra = a.sugarReservation();
      const rb = b.sugarReservation();
      if (!(ra > rb || rb > ra)) break; // equal → no gains
      const buyer = ra > rb ? a : b;
      const seller = ra > rb ? b : a;
      const vb = buyer.sugarReservation();
      const vs = seller.sugarReservation();
      const price = Math.sqrt(vb * vs); // geometric mean of the two reservations (one scale)
      // Mutual-benefit gate: price must lie strictly between the two reservations.
      if (!(vs < price && price < vb)) break;
      // Legality: seller must have a sugar unit, buyer must afford `price` spice.
      if (seller.good.sugar < 1 || buyer.good.spice < price) break;
      // Per-breed satiation STOP (Basic refuses a unit crossing its gamma; Optimizer returns false).
      if (buyer.wouldCrossTarget(buyer.good.sugar + 1, buyer.good.spice - price)
        || seller.wouldCrossTarget(seller.good.sugar - 1, seller.good.spice + price)) break;
      buyer.good.sugar += 1;
      buyer.good.spice -= price;
      seller.good.sugar -= 1;
      seller.good.spice += price;
      buyer.sugar = buyer.good.sugar;
      seller.sugar = seller.good.sugar;
      this.periodPrices.push(price);
      did = true;
    }
    return did;
  }
}

// ------------------------------------------------------------------------------------------------
// The model: two-good landscape (sugar NE/SW, spice NW/SE), scoped views, Rule G / M / T,
// reproduction, herding, and the Basic end-of-period preference adjustment. Verbatim step() order and
// collectors from SugarscapeModel (two-good path) in sugarscape.py.
// ------------------------------------------------------------------------------------------------
export class SugarscapeExchangeModel extends Model {
  static RINGS = [[6, 4], [12, 3], [18, 2], [24, 1]];

  constructor({
    n = 400, width = 50, height = 50, growback = 1,
    visionMax = 6, metabolismMax = 4, spiceMetabolismMax = 4,
    sugarMin = 5, sugarMax = 25, spiceMin = 5, spiceMax = 25,
    seed = 0,
    // canonical config (the DGA plan's)
    reproduction = true, herding = true, breeds = "basic",
    crossoverRate = 0.5, landscape = "peaks",
  } = {}) {
    super(seed, new RandomActivation());
    // The SPLIT supply-chain map is BOUNDED, not toroidal: a torus wraps the map edges, and on the
    // DIAGONAL SW->NE divide that wrap forms a SECOND, unintended sugar<->spice seam along the edges —
    // edge agents then teleport across it (~1% of moves, all edge agents), the "up-left / down-right"
    // bias. A supply chain must be crossed at the divide, not wrapped around, so split turns the torus
    // off. The peaks map is torus-symmetric (classic Sugarscape) and stays toroidal.
    this.grid = new Grid(width, height, landscape !== "split");
    this._width = width;
    this._height = height;
    this._reproduction = !!reproduction;
    this._herding = !!herding;
    this._breeds = breeds;
    // breeds="evolve": BREED is GA-DETERMINED (seed ~50/50, flip at each birth, selection prunes) —
    // mirrors the Python breeds="evolve" mode. Implies breed mutation + a mixed (basic-carrying) start.
    this._breedEvolve = (breeds === "evolve");
    this._breedMutation = this._breedEvolve;
    this._crossoverRate = crossoverRate;
    // SURVIVAL RULE. A single, fixed LEONTIEF rule: an agent needs BOTH goods continuously and dies if
    // EITHER good depletes (see TwoGoodSugarAgent.payMetabolism). Two goods are strict survival
    // complements — no subsistence (single-good) tolerance and no per-agent variation. Mirrors sugarscape.py.
    // LANDSCAPE MODE (opt-in). "peaks" (default) = two OPPOSED peak-pairs (sugar NE/SW, spice NW/SE),
    // both goods reachable in most regions. "split" = the map is CUT ALONG THE SW->NE DIAGONAL into two
    // single-good regions (a sugar mountain in the sy>sx triangle, a spice mountain in sy<sx, each good
    // ZERO on the far side) — a genuine supply chain. split is a two-good map, so requires exchange
    // (always true here). Mirrors sugarscape.py.
    if (!["peaks", "split"].includes(landscape)) {
      throw new Error(`landscape must be 'peaks' | 'split' (got ${landscape})`);
    }
    this._landscape = landscape;
    this._hasBasic = this._breedEvolve || !(breeds === "optimizer" || breeds === 0);
    this._nextAid = n; // monotonic child-id counter → collision-free rng substream keys
    this.births = 0;

    this.field = new SugarField(width, height, growback, ["sugar", "spice"]);
    if (this._landscape === "split") {
      // SW->NE diagonal split: sugar-only sy>sx triangle, spice-only sy<sx triangle (supply chain).
      this._buildSplitLandscape(width, height);
    } else {
      this._buildTwoGoodLandscape(width, height);
    }
    this._market = new Market(this.grid);

    const cells = [];
    for (let x = 0; x < width; x++) for (let y = 0; y < height; y++) cells.push([x, y]);
    this.rng.shuffle(cells);
    if (n > cells.length) throw new Error("more agents than cells");

    this._buildTwoGoodAgents(n, cells, visionMax, metabolismMax, spiceMetabolismMax,
      sugarMin, sugarMax, spiceMin, spiceMax);

    // Collectors — identical NAMES to the Python two-good path (sugarscape.py).
    this.collect("population", (m) => m.agents.length);
    this.collect("total_sugar", (m) => m.agents.reduce((s, ag) => s + ag.good.sugar, 0));
    this.collect("total_spice", (m) => m.agents.reduce((s, ag) => s + ag.good.spice, 0));
    this.collect("average_price", (m) => m._market.periodPrice);
    // Transactions time: units settled this tick and the spread of their prices (bookkeeping only, no draw).
    this.collect("exchanges", (m) => m._market.periodPrices.length);
    this.collect("price_dispersion", (m) => priceDispersion(m._market.periodPrices));
    if (this._reproduction) {
      this.collect("births", (m) => m.births);
      this.collect("capital", (m) => m.agents.length); // GA-framing alias of population (K in A=Y/K)
      this.collect("tfp", (m) => (m.agents.length
        ? m.agents.reduce((y, ag) => y + ag.good.sugar + ag.good.spice, 0) / m.agents.length : 0.0));
      this.collect("mean_theta", (m) => (m.agents.length
        ? m.agents.reduce((s, ag) => s + ag.theta, 0) / m.agents.length : 0.0));
      this.collect("mean_r", (m) => (m.agents.length
        ? m.agents.reduce((s, ag) => s + ag.mutRate, 0) / m.agents.length : 0.0));
      this.collect("mean_children", (m) => (m.agents.length
        ? m.agents.reduce((s, ag) => s + ag.nChildren, 0) / m.agents.length : 0.0));
    }
    if (this._hasBasic) {
      this.collect("basic_share", (m) => (m.agents.length
        ? m.agents.filter((a) => a.breed === "basic").length / m.agents.length : 0.0));
      this.collect("mean_gamma", (m) => {
        const gammas = m.agents.filter((a) => a.breed === "basic").map((a) => a.gamma);
        return gammas.length ? gammas.reduce((s, g) => s + g, 0) / gammas.length : 0.0;
      });
    }
    if (this._herding) {
      this.collect("herder_share", (m) => (m.agents.length
        ? m.agents.filter((a) => a.herder).length / m.agents.length : 0.0));
    }
  }

  _selectBasic() {
    const b = this._breeds;
    if (b === "evolve") return this.rng.random() < 0.5;   // GA-determined breed: seed ~50/50
    if (b === "optimizer" || b === 0) return false;
    if (b === "basic" || b === 1) return true;
    return this.rng.random() < b;
  }

  _buildTwoGoodAgents(n, cells, visionMax, metabolismMax, spiceMetabolismMax,
    sugarMin, sugarMax, spiceMin, spiceMax) {
    for (let i = 0; i < n; i++) {
      const vision = this.rng.randint(1, visionMax);
      const mSugar = this.rng.randint(1, metabolismMax);
      const mSpice = this.rng.randint(1, spiceMetabolismMax);
      const sugar = this.rng.randint(sugarMin, sugarMax);
      const spice = this.rng.randint(spiceMin, spiceMax);
      const isBasic = this._selectBasic();
      let theta = 0.0;
      let mutRate = 0.0;
      let gamma = 1.0;
      let delta = 0.0;
      let herder = false;
      let herdMetric = "wealth";
      if (this._reproduction || this._hasBasic || this._herding) {
        // Distinct ("genome", i) substream — never correlates with the movement rng or the model rng.
        const sub = this.rngSubstream(`genome:${i}`);
        theta = drawTheta(sub);
        mutRate = drawMutRate(sub);
        if (isBasic || this._breedMutation) { // breed can flip ⇒ Optimizers draw LATENT gamma/delta too
          gamma = drawGamma(sub);
          delta = drawDelta(sub);
        }
        if (this._herding) {
          herder = sub.random() < 0.5;
          herdMetric = sub.random() < 0.5 ? "children" : "wealth";
        }
      }
      const Cls = isBasic ? BasicTwoGoodAgent : TwoGoodSugarAgent;
      const a = new Cls(i, {
        vision, metabolismSugar: mSugar, metabolismSpice: mSpice, sugar, spice, endowment: undefined,
        theta, mutRate, gamma, delta, herder, herdMetric,
      });
      this.grid.place(a, cells[i]);
      a.endowment = this.endow({
        resource: makeResourceView(this.grid, this.field, a, vision),
        rng: this.rngSubstream(i),
      });
      this.add(a);
    }
  }

  _buildTwoGoodLandscape(width, height) {
    const goodPeaks = {
      sugar: [[Math.round(0.70 * width), Math.round(0.30 * height)],
        [Math.round(0.30 * width), Math.round(0.70 * height)]],
      spice: [[Math.round(0.30 * width), Math.round(0.30 * height)],
        [Math.round(0.70 * width), Math.round(0.70 * height)]],
    };
    for (const [good, peaks] of Object.entries(goodPeaks)) {
      for (let x = 0; x < width; x++) {
        for (let y = 0; y < height; y++) {
          let cap = 0;
          for (const [px, py] of peaks) {
            const d = Math.sqrt((x - px) ** 2 + (y - py) ** 2);
            for (const [radius, ringCap] of SugarscapeExchangeModel.RINGS) {
              if (d <= radius) { cap = Math.max(cap, ringCap); break; }
            }
          }
          this.field.setCapacity(x, y, cap, good);
        }
      }
    }
  }

  /** SUPPLY-CHAIN map: the field is cut along the SW->NE diagonal into two SINGLE-GOOD regions. A SUGAR
   *  mountain (peak at (0.30w, 0.70h)) lives in the sy>sx triangle and a SPICE mountain (peak at
   *  (0.70w, 0.30h)) in the sy<sx triangle, each built from the same concentric RINGS. Each good is ZERO
   *  on the far side of the diagonal (and the sy==sx seam is empty for both), so a patch yields at most
   *  ONE good — a genuine, geographically-forced supply chain. The split is by the NORMALIZED diagonal
   *  (patch centers (y+0.5)/h vs (x+0.5)/w) so it is correct for non-square grids too. RNG-free and
   *  per-patch independent. Mirrors _build_split_landscape in sugarscape.py. */
  _buildSplitLandscape(width, height) {
    // SW->NE dividing line = the ANTI-diagonal sx+sy==1 (viewer y-DOWN ⇒ bottom-left → top-right).
    // The two mountains sit ON that line — SW quadrant (0.3w,0.7h) and NE quadrant (0.7w,0.3h) — so the
    // line runs through the MIDDLE of each, bisecting it: its NW face (sx+sy<1) yields SUGAR, its SE face
    // (sx+sy>=1, incl. the line) yields SPICE. Both goods therefore sit within a step or two of every
    // hilltop, so an agent living on a mountain reaches sugar AND spice locally — no forced long migration,
    // no unnecessary die-offs — yet each patch still yields at most ONE good (supply chain preserved).
    const hillSW = [Math.round(0.30 * width), Math.round(0.70 * height)];
    const hillNE = [Math.round(0.70 * width), Math.round(0.30 * height)];
    const ringCap = (x, y, peak) => {
      const d = Math.sqrt((x - peak[0]) ** 2 + (y - peak[1]) ** 2);
      for (const [radius, cap] of SugarscapeExchangeModel.RINGS) {
        if (d <= radius) return cap;
      }
      return 0;
    };
    // Elevation = the stronger of the two mountains, so each hill feeds whichever good its patch's side of
    // the line calls for — both goods peak at both hilltops. The line runs through the peaks, so it is the
    // richest ground (no empty seam); only the far valleys off the line are empty.
    const hillCap = (x, y) => Math.max(ringCap(x, y, hillSW), ringCap(x, y, hillNE));
    for (let x = 0; x < width; x++) {
      for (let y = 0; y < height; y++) {
        const sx = (x + 0.5) / width;
        const sy = (y + 0.5) / height;
        const r = hillCap(x, y);
        if (sx + sy < 1.0) { // NW face of the ridge -> sugar
          this.field.setCapacity(x, y, r, "sugar");
          this.field.setCapacity(x, y, 0, "spice");
        } else { // SE face incl. the line itself -> spice
          this.field.setCapacity(x, y, 0, "sugar");
          this.field.setCapacity(x, y, r, "spice");
        }
      }
    }
  }

  _reap() {
    const dead = this.agents.filter((a) => !a.alive);
    if (dead.length) {
      for (const a of dead) this.grid.remove(a);
      this.agents = this.agents.filter((a) => a.alive);
    }
  }

  step() {
    this.field.grow(); // Rule G
    this.scheduler.step(this.agents, this.rng); // Rule M (per agent: move + harvest)
    // Trade tier (decisions="rule": no markup backend). Model-owned Market does all matching + settle.
    this._market.run(this.agents.filter((a) => a.alive), this.rng);
    if (this._herding) this._herd(); // crossover (= herding) — after trade
    if (this._hasBasic) {
      for (const a of this.agents) {
        if (a.alive && a.breed === "basic") a.reservationCheck();
      }
    }
    for (const a of this.agents) if (a.alive) a.payMetabolism(); // fixed Leontief: die if EITHER good depletes
    this._reap(); // remove the starved FIRST so cells freed by death are available birth cells
    if (this._reproduction) this._reproduce();
    this.ticks += 1;
    this._record();
  }

  _reproduce() {
    for (const parent of this.agents.slice()) { // snapshot — never iterate the list we append to
      if (!parent.canReproduce()) continue;
      const here = this.grid.positionOf(parent);
      const empties = [...this.grid.neighbourhood(here, 1, false)]
        .filter((c) => this.grid.occupant(c) === null);
      if (empties.length === 0) continue; // no room to place a child this tick
      const rng = parent.cap("rng"); // ALL child-creation draws from the parent's stream
      const birthCell = empties.length === 1 ? empties[0] : rng.choice(empties);
      const crit = parent.reproductionCriteria();
      const gift = {};
      for (const g of Object.keys(parent.good)) gift[g] = crit[g] / 2.0; // child gets half each criterion
      gift.sugar = Math.trunc(gift.sugar); // sugar is integer (conserved exactly; int() truncation)
      for (const g of Object.keys(parent.good)) parent.good[g] -= gift[g]; // parent-debited transfer
      parent.sugar = parent.good.sugar;
      const childAid = this._nextAid;
      this._nextAid += 1;
      const child = parent.makeChild(childAid, gift, rng, this._herding, this._breedMutation, 1.0);
      this.grid.place(child, birthCell);
      child.endowment = this.endow({
        resource: makeResourceView(this.grid, this.field, child, parent.vision),
        rng: this.rngSubstream(childAid),
      });
      this.add(child);
      parent.nChildren += 1;
      this.births += 1;
    }
  }

  _herd() {
    const idToAgent = new Map();
    for (const a of this.agents) if (a.alive) idToAgent.set(a.aid, a);
    for (const h of this.agents) {
      if (!h.alive || !h.herder) continue;
      let best = h.bestPartner;
      // Refresh the tracked-best from the live agent if it survives; drop it if it died.
      if (best !== null) {
        const live = idToAgent.get(best.aid);
        best = (live === undefined || live === h) ? null
          : { aid: live.aid, fitness: live.herdFitness(), traits: live.traitSnapshot() };
      }
      const here = this.grid.positionOf(h);
      for (const cell of this.grid.neighbourhood(here, 1, false)) {
        const occ = this.grid.occupant(cell);
        if (occ === null || occ === h || !occ.alive) continue;
        const f = occ.herdFitness();
        if (best === null || f > best.fitness) {
          best = { aid: occ.aid, fitness: f, traits: occ.traitSnapshot() };
        }
      }
      h.bestPartner = best;
      if (best !== null) {
        const rng = this.rngSubstream(`herd:${h.aid}:${this.ticks}`);
        h.applyCrossover(best.traits, this._crossoverRate, rng);
      }
    }
  }

  // -- render accessors (mirror the single-good sugarscape.mjs surface) ---------------------------
  /** Combined-resource heatmap cells as [x, y, level] where level = sugar+spice at the cell. */
  occupiedCells() {
    const combined = new Map(); // "x,y" -> sugar+spice
    for (const good of this.field.goods) {
      for (const [k, v] of this.field.value.get(good)) {
        if (v > 0) combined.set(k, (combined.get(k) ?? 0) + v);
      }
    }
    const out = [];
    for (const [k, level] of combined) {
      if (level > 0) {
        const [x, y] = k.split(",").map(Number);
        out.push([x, y, level]);
      }
    }
    return out;
  }

  /** Two-good cells as [x, y, sugar, spice] for every cell holding either good (a read-only render accessor, added
   *  for the API explorer so a viewer need not reach into the field or decode a packed value). */
  twoGoodCells() {
    const sugar = this.field.value.get("sugar"), spice = this.field.value.get("spice");
    const out = [];
    for (const k of new Set([...sugar.keys(), ...spice.keys()])) {
      const s = sugar.get(k) ?? 0, t = spice.get(k) ?? 0;
      if (s + t > 0) { const [x, y] = k.split(",").map(Number); out.push([x, y, s, t]); }
    }
    return out;
  }

  /** Agent positions + wealth as [x, y, sugar, spice] for the agent overlay. */
  agentCells() {
    return this.agents.map((a) => {
      const [x, y] = this.grid.positionOf(a);
      return [x, y, a.good.sugar, a.good.spice];
    });
  }
}

/** Population standard deviation of one tick's unit prices (arithmetic mean); NaN when none traded.
 * Verbatim from sugarscape.py `_price_dispersion`. */
export function priceDispersion(prices) {
  if (prices.length === 0) return NaN;
  const mean = prices.reduce((a, p) => a + p, 0) / prices.length;
  return Math.sqrt(prices.reduce((a, p) => a + (p - mean) ** 2, 0) / prices.length);
}

/** Gini of non-negative wealth values (0 = equal, →1 = concentrated). Verbatim from sugarscape.py. */
export function gini(values) {
  const xs = values.slice().sort((a, b) => a - b);
  const n = xs.length;
  const total = xs.reduce((a, b) => a + b, 0);
  if (n === 0 || total === 0) return 0;
  let cum = 0;
  for (let i = 0; i < n; i++) cum += (i + 1) * xs[i];
  return (2 * cum) / (n * total) - (n + 1) / n;
}

export { THETA_MIN, THETA_MAX };
