// zi_traders.mjs — Zero-Intelligence Traders (Gode & Sunder 1993) on the Endo.js baseAgent core.
//
// Reproduces the central result (mirrors models/zi_traders.py): ZI-C (Zero-Intelligence-Constrained)
// traders in a continuous double auction (CDA) — agents posting RANDOM prices, subject only to a
// no-loss budget constraint (a buyer never bids above its value; a seller never asks below its cost)
// — nonetheless drive the market to HIGH allocative efficiency and transaction prices that CONVERGE
// toward the competitive-equilibrium price. The intelligence lives in the institution, not the trader.
//
// POLA (doc 01, WIT `interface market`): a ZITrader is PLAIN (no LLM). It is endowed with EXACTLY a
// `market` handle (post_bid/post_ask + observe best bid/ask + ceiling + my own fill) and an `rng`
// stream; its private valuation is agent state, NEVER surfaced. The handle exposes no order book, no
// market object, no other trader, no valuation accessor. The Market and MarketHandle live here, not
// in the core. The market records only prices + which agents filled — it never learns any valuation.

import { Agent, Model, RandomActivation, maybeHarden } from "../core/index.mjs";
import * as augmented from "../core/augmented.mjs";   // Route-C native-LLM decision seam (inert unless armed)

/** A continuous double auction order book (single outstanding bid + ask). Owned by the model. */
class Market {
  constructor(ceiling) {
    this.ceiling = ceiling;
    this.resetPeriod();
  }
  resetPeriod() {
    this.bestBid = null; // [price, buyer]
    this.bestAsk = null; // [price, seller]
    this._fills = new Map(); // agent -> execution price
    this.transactions = [];
  }
  bestBidPrice() {
    return this.bestBid === null ? null : this.bestBid[0];
  }
  bestAskPrice() {
    return this.bestAsk === null ? null : this.bestAsk[0];
  }
  fillFor(agent) {
    return this._fills.has(agent) ? this._fills.get(agent) : null;
  }
  submitBid(agent, price) {
    if (this.bestAsk !== null && price >= this.bestAsk[0]) {
      const execPrice = this.bestAsk[0]; // execute at the STANDING ask
      this._execute(agent, this.bestAsk[1], execPrice);
      return execPrice;
    }
    if (this.bestBid === null || price > this.bestBid[0]) this.bestBid = [price, agent];
    return null;
  }
  submitAsk(agent, price) {
    if (this.bestBid !== null && price <= this.bestBid[0]) {
      const execPrice = this.bestBid[0]; // execute at the STANDING bid
      this._execute(this.bestBid[1], agent, execPrice);
      return execPrice;
    }
    if (this.bestAsk === null || price < this.bestAsk[0]) this.bestAsk = [price, agent];
    return null;
  }
  _execute(buyer, seller, price) {
    this._fills.set(buyer, price);
    this._fills.set(seller, price);
    this.transactions.push(price);
    this.bestBid = null; // clear the book after a trade
    this.bestAsk = null;
  }
}

/**
 * The single market capability a trader holds. Bound to ONE owner; attenuates the Market to: post my
 * bid/ask, observe best bid/ask price, read the ceiling, check whether *I* filled. No book access, no
 * market object, no other trader, no valuation accessor. market + owner captured in the closure.
 */
function makeMarketHandle(market, owner) {
  return maybeHarden({
    postBid: (price) => market.submitBid(owner, price),
    postAsk: (price) => market.submitAsk(owner, price),
    bestBid: () => market.bestBidPrice(),
    bestAsk: () => market.bestAskPrice(),
    ceiling: () => market.ceiling,
    myFill: () => market.fillFor(owner),
  });
}

export class ZITrader extends Agent {
  constructor(aid, role, valuation) {
    super(aid);
    this.role = role; // "buyer" | "seller"
    this.valuation = valuation; // PRIVATE: buyer value or seller cost
    this.active = true;
    this.surplus = 0;
  }
  resetPeriod() {
    this.active = true;
    this.surplus = 0;
  }
  step() {
    if (!this.active) return;
    const market = this.cap("market");
    const rng = this.cap("rng");

    const fill = market.myFill();
    if (fill !== null) {
      this._settle(fill);
      return;
    }
    let result;
    // NODE-UP zi conformity: pass the market state so the host builds python's role-framed price prompt.
    const q = (x) => (x === null || x === undefined ? -1 : x);   // -1 => host renders "None"
    const bid = q(market.bestBid()), ask = q(market.bestAsk()), ceil = market.ceiling();
    if (this.role === "buyer") {
      // bid ~ U[1, value]; a ZI-C buyer never bids above its redemption value. PARITY: draw the rule
      // price first, then let the augmented seam override the PRICE over the same domain (fail-closed).
      const rulePrice = rng.randint(1, this.valuation);
      result = market.postBid(augmented.pickZi("buyer", 1, this.valuation, bid, ask, ceil, rulePrice));
    } else {
      // ask ~ U[cost, ceiling]; a ZI-C seller never asks below its cost.
      const rulePrice = rng.randint(this.valuation, market.ceiling());
      result = market.postAsk(augmented.pickZi("seller", this.valuation, ceil, bid, ask, ceil, rulePrice));
    }
    if (result !== null) this._settle(result); // my own order crossed immediately
  }
  _settle(price) {
    this.surplus = this.role === "buyer" ? this.valuation - price : price - this.valuation;
    this.active = false;
  }
}

/** Symmetric linear demand/supply with a known CE (price 105, quantity 10, max surplus 1000). */
export function makeSchedule() {
  const n = 20;
  const values = Array.from({ length: n }, (_, k) => 200 - 10 * k); // buyers' redemption values
  const costs = Array.from({ length: n }, (_, k) => 10 + 10 * k); // sellers' costs
  return { values, costs };
}

export function competitiveEquilibrium(values, costs) {
  const dem = values.slice().sort((a, b) => b - a);
  const sup = costs.slice().sort((a, b) => a - b);
  let q = 0;
  while (q < dem.length && q < sup.length && dem[q] >= sup[q]) q += 1;
  let maxSurplus = 0;
  for (let k = 0; k < q; k++) maxSurplus += dem[k] - sup[k];
  let lo = sup[q - 1];
  let hi = dem[q - 1];
  if (q < dem.length) lo = Math.max(lo, dem[q]);
  if (q < sup.length) hi = Math.min(hi, sup[q]);
  return { cePrice: (lo + hi) / 2, ceQuantity: q, maxSurplus };
}

export class ZIMarketModel extends Model {
  constructor({ seed = 0, ceiling = 200 } = {}) {
    super(seed, new RandomActivation());
    const { values, costs } = makeSchedule();
    this.ceiling = ceiling;
    this.market = new Market(ceiling);
    const ce = competitiveEquilibrium(values, costs);
    this.cePrice = ce.cePrice;
    this.ceQuantity = ce.ceQuantity;
    this.maxSurplus = ce.maxSurplus;

    values.forEach((value, k) => this._makeTrader(k, "buyer", value));
    costs.forEach((cost, k) => this._makeTrader(values.length + k, "seller", cost));
  }

  _makeTrader(aid, role, valuation) {
    const trader = new ZITrader(aid, role, valuation);
    trader.endowment = this.endow({
      market: makeMarketHandle(this.market, trader),
      rng: this.rngSubstream(aid),
    });
    this.add(trader);
  }

  /** Run one trading period until the market goes quiet (no trade for `quiescence` ticks). */
  runPeriod(maxTicks = 200, quiescence = 8) {
    this.market.resetPeriod();
    for (const a of this.agents) a.resetPeriod();
    let stale = 0;
    for (let t = 0; t < maxTicks; t++) {
      const before = this.market.transactions.length;
      this.scheduler.step(this.agents, this.rng);
      this.ticks += 1;
      if (this.market.transactions.length === before) {
        stale += 1;
        if (stale >= quiescence && this.market.bestBid === null && this.market.bestAsk === null) break;
      } else {
        stale = 0;
      }
    }
    return this.market.transactions.slice();
  }
}

/** Run `periods` trading periods; return efficiency + price-convergence metrics. */
export function runSimulation({ seed = 0, periods = 25 } = {}) {
  const model = new ZIMarketModel({ seed });
  const periodPrices = [];
  const periodSurplus = [];
  for (let p = 0; p < periods; p++) {
    periodPrices.push(model.runPeriod());
    periodSurplus.push(model.agents.reduce((s, a) => s + a.surplus, 0));
  }
  const allPrices = periodPrices.flat();
  const realized = periodSurplus.reduce((a, b) => a + b, 0);
  const maxPossible = model.maxSurplus * periods;
  const last = [...periodPrices].reverse().find((p) => p.length) ?? [];
  const mean = (arr) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : NaN);
  return {
    cePrice: model.cePrice,
    ceQuantity: model.ceQuantity,
    maxSurplusPerPeriod: model.maxSurplus,
    periods,
    efficiency: realized / maxPossible,
    realizedSurplus: realized,
    maxPossibleSurplus: maxPossible,
    meanPriceAll: mean(allPrices),
    meanPriceLastPeriod: mean(last),
    tradesPerPeriodMean: periodPrices.reduce((n, p) => n + p.length, 0) / periods,
    periodPrices,
    allPrices,
  };
}
