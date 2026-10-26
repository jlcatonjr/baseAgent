// engines.mjs — one adapter per Endo.js model for interactive viewers (the API explorer; the viz app may adopt it).
//
// Each engine runs the port's own model through its PUBLIC accessors only (data(name), agentStates(), sugarCells(),
// twoGoodCells(), agentCells(), runPeriod(), firmSizes(), registry.record(aid), ...): no viewer reaches into a model's
// private state, and nothing here re-implements a model's rules. Defaults are each model's documented run.
//
// Inspecting an agent is READ-ONLY by construction: `inspect(aid)` lists the agent's endowment and calls only the
// zero-argument methods in READ_ONLY below, none of which draws randomness or changes state, so inspecting never changes
// a run (the explorer's end-to-end test asserts it). An agent's `rng` is never called: every RNG method advances the
// agent's stream.

import { SchellingModel } from "./models/schelling.mjs";
import { SugarscapeModel, gini } from "./models/sugarscape.mjs";
import { SugarscapeExchangeModel } from "./models/sugarscape_exchange.mjs";
import { ZIMarketModel } from "./models/zi_traders.mjs";
import { AxtellModel, baseParams } from "./models/axtell_firms.mjs";

/** The zero-argument capability methods an inspector may call: read-only, no RNG draw, no state change. */
export const READ_ONLY = Object.freeze({
  census: ["sameOtherCounts", "emptyCells"],
  sugar: ["here", "look"],
  resource: ["here", "look"],
  market: ["bestBid", "bestAsk", "ceiling", "myFill"],
  firm: ["candidateFirms"],
  rng: [],
});

const num = (v, d) => (v === undefined || v === null || v === "" || Number.isNaN(Number(v)) ? d : Number(v));
const mean = (xs) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null);

/** The endowment of `agent` with the read-only calls made: [{ name, methods, reads: [{ method, value }] }]. */
export function describeEndowment(agent) {
  return agent.endowment.names().map((name) => {
    const cap = agent.cap(name);
    const reads = (READ_ONLY[name] ?? []).filter((m) => typeof cap[m] === "function").map((m) => ({ method: m, value: cap[m]() }));
    return { name, methods: Object.keys(cap), reads };
  });
}

// -------------------------------------------------------------------------------------------------- Schelling
const schelling = {
  id: "schelling", label: "Schelling segregation", file: "ports/endojs/models/schelling.mjs", timeUnit: "step",
  question: "Does a mild preference for similar neighbours produce strong segregation?",
  params: [
    { key: "size", label: "Grid size", type: "select", options: [20, 30, 40], default: 30 },
    { key: "density", label: "Density (share of cells occupied)", type: "range", min: 0.5, max: 0.95, step: 0.05, default: 0.8 },
    { key: "threshold", label: "Threshold (same-group share wanted)", type: "range", min: 0.05, max: 0.95, step: 0.05, default: 0.55 },
    { key: "groups", label: "Groups", type: "select", options: [2, 3], default: 2 },
    { key: "seed", label: "Seed", type: "number", default: 42 },
  ],
  series: [
    { name: "segregation", label: "segregation", unit: "share" },
    { name: "percentSatisfied", label: "satisfied", unit: "share" },
    { name: "unhappy", label: "not satisfied", unit: "agents" },
  ],
  create(p) {
    const size = num(p.size, 30);
    const m = new SchellingModel({ width: size, height: size, density: num(p.density, 0.8), threshold: num(p.threshold, 0.55),
      numTypes: num(p.groups, 2), seed: num(p.seed, 42) });
    m.recordBaseline();
    let states = m.agentStates();
    return {
      model: m, spatial: { width: size, height: size, kind: "categorical", groups: m.numTypes },
      t: () => m.ticks,
      step() { m.step(); states = m.agentStates(); },
      done: () => m.data("unhappy").at(-1) === 0,
      doneText: () => "Every agent is satisfied, so nobody moves again.",
      values: () => ({ segregation: m.data("segregation").at(-1), percentSatisfied: m.data("percentSatisfied").at(-1),
        unhappy: m.data("unhappy").at(-1) }),
      // agentStates() is in agent order and schelling.mjs gives agent i the id i, so an index is an aid
      cells: () => states.map((s, i) => ({ x: s.x, y: s.y, group: s.kind, aid: i, flag: !s.satisfied })),
      agentIds: () => m.agents.map((a) => a.aid),
      inspect(aid) {
        const a = m.agents[aid], s = states[aid];
        if (!a) return null;
        return { agent: a, rows: [["group", s.kind + 1], ["cell", `(${s.x}, ${s.y})`],
          ["satisfied", s.satisfied ? "yes" : "no"],
          ["same-group neighbours", s.percentSame === null ? "no occupied neighbours" : `${Math.round(100 * s.percentSame)}%`]] };
      },
    };
  },
};

// -------------------------------------------------------------------------------------------------- Sugarscape
const sugarscape = {
  id: "sugarscape", label: "Sugarscape", file: "ports/endojs/models/sugarscape.mjs", timeUnit: "step",
  question: "How do population and wealth inequality settle when agents harvest a renewable resource?",
  params: [
    { key: "n", label: "Agents at the start", type: "range", min: 100, max: 800, step: 50, default: 400 },
    { key: "seed", label: "Seed", type: "number", default: 42 },
  ],
  series: [
    { name: "population", label: "population", unit: "agents" },
    { name: "gini", label: "Gini of sugar held", unit: "index (0-1)", computed: true },
  ],
  create(p) {
    const m = new SugarscapeModel({ n: num(p.n, 400), width: 50, height: 50, seed: num(p.seed, 42) });
    m.recordBaseline();
    return {
      model: m, spatial: { width: 50, height: 50, kind: "sugar" },
      t: () => m.ticks,
      step() { m.step(); },
      done: () => m.agents.length === 0,
      doneText: () => "The population has died out.",
      values: () => ({ population: m.data("population").at(-1), gini: gini(m.agents.map((a) => a.sugar)) }),
      cells: () => m.sugarCells().map(([x, y, s]) => ({ x, y, sugar: s })),
      markers: () => m.agents.map((a) => { const [x, y] = m.grid.positionOf(a); return { x, y, aid: a.aid }; }),
      agentIds: () => m.agents.map((a) => a.aid),
      inspect(aid) {
        const a = m.agents.find((x) => x.aid === aid);
        if (!a) return null;
        const [x, y] = m.grid.positionOf(a);
        return { agent: a, rows: [["cell", `(${x}, ${y})`], ["sugar held", a.sugar], ["vision", a.vision],
          ["metabolism", a.metabolism]] };
      },
    };
  },
};

// -------------------------------------------------------------------------------------------------- DGA
const dga = {
  id: "dga", label: "Sugarscape with trade (DGA)", file: "ports/endojs/models/sugarscape_exchange.mjs", timeUnit: "step",
  question: "Do agents trading two goods, and passing on traits, find prices and specialise?",
  params: [
    { key: "n", label: "Agents at the start", type: "range", min: 100, max: 600, step: 50, default: 400 },
    { key: "basic", label: "Share of 'basic' breed at the start", type: "range", min: 0, max: 1, step: 0.1, default: 1 },
    { key: "crossover", label: "Crossover rate (herding)", type: "range", min: 0, max: 1, step: 0.1, default: 0.5 },
    { key: "split", label: "Split map (bounded; sugar and spice on opposite sides)", type: "checkbox", default: false },
    { key: "seed", label: "Seed", type: "number", default: 42 },
  ],
  series: [
    { name: "population", label: "population", unit: "agents" },
    { name: "births", label: "births", unit: "agents" },
    { name: "average_price", label: "average price", unit: "spice per sugar" },
    { name: "basic_share", label: "basic breed share", unit: "share" },
  ],
  create(p) {
    const b = num(p.basic, 1);
    const breeds = b >= 1 ? "basic" : b <= 0 ? "optimizer" : b;
    const m = new SugarscapeExchangeModel({ n: num(p.n, 400), width: 50, height: 50, seed: num(p.seed, 42), breeds,
      crossoverRate: num(p.crossover, 0.5), reproduction: true, herding: true, landscape: p.split ? "split" : "peaks" });
    m.recordBaseline();
    // basic_share is collected only when the run has basic agents (none when the slider is at 0)
    const last = (name) => { if (name === "basic_share" && b <= 0) return null; const v = m.data(name).at(-1); return Number.isFinite(v) ? v : null; };
    return {
      model: m, spatial: { width: 50, height: 50, kind: "twogood" },
      t: () => m.ticks,
      step() { m.step(); },
      done: () => m.agents.length === 0,
      doneText: () => "The population has died out.",
      values: () => ({ population: last("population"), births: last("births"), average_price: last("average_price"),
        basic_share: last("basic_share") }),
      cells: () => m.twoGoodCells().map(([x, y, sugar, spice]) => ({ x, y, sugar, spice })),
      markers: () => m.agents.map((a) => { const [x, y] = m.grid.positionOf(a); return { x, y, aid: a.aid }; }),
      agentIds: () => m.agents.map((a) => a.aid),
      inspect(aid) {
        const a = m.agents.find((x) => x.aid === aid);
        if (!a) return null;
        const [x, y] = m.grid.positionOf(a);
        return { agent: a, rows: [["cell", `(${x}, ${y})`], ["sugar held", a.good.sugar], ["spice held", a.good.spice],
          ["breed", a.breed ?? "—"], ["vision", a.vision], ["children", a.nChildren]] };
      },
    };
  },
};

// -------------------------------------------------------------------------------------------------- ZI traders
const zi = {
  id: "zi", label: "Zero-intelligence traders", file: "ports/endojs/models/zi_traders.mjs", timeUnit: "period",
  question: "Can traders who bid at random, within a no-loss budget, still find the competitive price?",
  params: [{ key: "seed", label: "Seed", type: "number", default: 0 }],
  series: [
    { name: "efficiency", label: "efficiency (this period)", unit: "share", computed: true },
    { name: "mean_price", label: "mean price (this period)", unit: "price", computed: true },
    { name: "trades", label: "trades (this period)", unit: "trades", computed: true },
  ],
  maxT: 25,
  create(p) {
    const m = new ZIMarketModel({ seed: num(p.seed, 0) });
    let period = 0, last = { prices: [], surplus: 0 };
    const trades = [];                              // { period, k, price } for the trade chart
    return {
      model: m, spatial: null, ce: { price: m.cePrice, quantity: m.ceQuantity },
      t: () => period,
      step() {
        const prices = m.runPeriod();                // the model's own period (quiescence rule included)
        period += 1;
        last = { prices, surplus: m.agents.reduce((s, a) => s + a.surplus, 0) };
        prices.forEach((price, k) => trades.push({ period, k, price }));
      },
      done: () => period >= zi.maxT,
      doneText: () => "25 periods, the model's documented run.",
      values: () => (period === 0 ? { efficiency: null, mean_price: null, trades: null } : {
        efficiency: last.surplus / m.maxSurplus, mean_price: mean(last.prices), trades: last.prices.length }),
      trades: () => trades.slice(),
      agentIds: () => m.agents.map((a) => a.aid),
      inspect(aid) {
        const a = m.agents.find((x) => x.aid === aid);
        if (!a) return null;
        return { agent: a, rows: [["role", a.role],
          [a.role === "buyer" ? "value (private)" : "cost (private)", a.valuation],
          ["surplus this period", a.surplus], ["still trading", a.active ? "yes" : "no"]],
          note: "The value or cost is private: this page shows it, but the market and the other traders never see it." };
      },
    };
  },
};

// -------------------------------------------------------------------------------------------------- Axtell firms
const axtell = {
  id: "axtell", label: "Axtell firms", file: "ports/endojs/models/axtell_firms.mjs", timeUnit: "period",
  question: "Do firms of many sizes form, and free-ride, when agents choose effort and whom to work with?",
  params: [
    { key: "n", label: "Agents", type: "select", options: [200, 500, 1000], default: 1000 },
    { key: "seed", label: "Seed", type: "number", default: 0 },
  ],
  series: [
    { name: "n_firms", label: "firms", unit: "firms" },
    { name: "largest_firm_size", label: "largest firm", unit: "agents" },
    { name: "mean_effort", label: "mean effort", unit: "effort (0-1)" },
    { name: "free_rider_share", label: "free riders", unit: "share" },
  ],
  maxT: 40,
  create(p) {
    const n = num(p.n, 1000);
    const m = new AxtellModel({ seed: num(p.seed, 0), params: { ...baseParams(), nMax: n } });
    return {
      model: m, spatial: null,
      t: () => m.ticks,
      step() { m.runPeriod(); },
      done: () => m.ticks >= axtell.maxT,
      doneText: () => "40 periods, the model's documented run.",
      values: () => ({ n_firms: m.firmSizes().size, largest_firm_size: m.largestFirmSize(), mean_effort: m.meanEffort(),
        free_rider_share: m.freeRiderShare() }),
      firms: () => [...m.firmSizes()].map(([firm, size]) => ({ firm, size })).sort((a, b) => b.size - a.size),
      agentIds: () => m.agents.map((a) => a.aid),
      inspect(aid) {
        const a = m.byId.get(aid);
        if (!a) return null;
        const r = m.registry.record(aid);
        return { agent: a, rows: [["agent id", aid], ["firm", r.firmId], ["firm size", m.firmSizes().get(r.firmId)],
          ["effort", r.effort.toFixed(3)], ["preference for income (theta)", r.theta.toFixed(3)], ["friends", r.neighbors.length]] };
      },
    };
  },
};

export const ENGINES = Object.freeze({ schelling, sugarscape, dga, zi, axtell });
export const ENGINE_ORDER = Object.freeze(["schelling", "sugarscape", "dga", "zi", "axtell"]);
