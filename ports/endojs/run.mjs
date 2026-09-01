// run.mjs — PLAIN-NODE entry (no SES). Runs all three models, ASSERTS the emergent results, and
// writes conforming `baseagent-trace/v1` documents to viz/samples/. This is the IN-SESSION validated
// path: `node ports/endojs/run.mjs`.
//
// HONEST CEILING: this path exercises the MODEL LOGIC and the POLA closure-capture discipline. It is
// NOT the SES runtime boundary — that is authored in ./harden.mjs and is OPERATOR-OOB (needs
// `npm install ses`; SES-on-StarlingMonkey UNVERIFIED per doc 05 §F3). Guardrail: plain-agent models
// only — no real LLM, no wasm.

import { writeFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

import { Trace, sesActive } from "./core/index.mjs";
import { SchellingModel } from "./models/schelling.mjs";
import { SugarscapeModel, gini } from "./models/sugarscape.mjs";
import { runSimulation as runZI, ZIMarketModel } from "./models/zi_traders.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const SAMPLES = resolve(HERE, "../../viz/samples");
mkdirSync(SAMPLES, { recursive: true });

let failures = 0;
function assert(cond, msg) {
  if (cond) {
    console.log(`    PASS  ${msg}`);
  } else {
    console.log(`    FAIL  ${msg}`);
    failures += 1;
  }
}
function writeTrace(name, trace) {
  const path = resolve(SAMPLES, name);
  // Compact JSON (no indentation): nested [x,y,v] cell arrays otherwise inflate ~5x, matching the
  // sibling C/Python trace files' compact form.
  writeFileSync(path, JSON.stringify(trace.toJSON()));
  return path;
}

// ---------------------------------------------------------------------------------------------
// Schelling
// ---------------------------------------------------------------------------------------------
function schelling(seed = 42, ticks = 40) {
  console.log("\n== Schelling segregation (30x30, density 0.80, threshold 0.55) ==");
  const m = new SchellingModel({ seed });
  m.recordBaseline(); // tick-0 metrics BEFORE any relocation (mirrors Python Model.run)
  const trace = new Trace({
    model: "schelling",
    seed,
    grid: { width: 30, height: 30 },
    cellKind: "categorical",
    legend: {
      0: { label: "empty", color: "#eeeeee" },
      1: { label: "type A", color: "#1f77b4" },
      2: { label: "type B", color: "#d62728" },
    },
  });
  trace.frame(0, { cells: m.occupiedCells(), scalars: { segregation: m.data("segregation")[0], unhappy: m.data("unhappy")[0] } });
  for (let t = 1; t <= ticks; t++) {
    m.step();
    trace.frame(t, {
      cells: m.occupiedCells(),
      scalars: { segregation: m.data("segregation")[t], unhappy: m.data("unhappy")[t] },
    });
  }
  trace.series("segregation", m.data("segregation")).series("unhappy", m.data("unhappy"));

  const seg = m.data("segregation");
  const unhappy = m.data("unhappy");
  const seg0 = seg[0];
  const segN = seg[seg.length - 1];
  console.log(`   segregation: ${seg0.toFixed(3)} -> ${segN.toFixed(3)}  (+${(segN - seg0).toFixed(3)})`);
  console.log(`   unhappy:     ${unhappy[0]} -> ${unhappy[unhappy.length - 1]}`);
  assert(seg0 < 0.6, "initial segregation near random mix (< 0.60)");
  assert(segN - seg0 > 0.2, "segregation RISES substantially from a mild preference (emergent)");
  assert(segN > 0.75, "final segregation is high (> 0.75)");
  assert(unhappy[unhappy.length - 1] < unhappy[0], "unhappy count falls (population settles)");
  const path = writeTrace("endojs-schelling.trace.json", trace);
  console.log(`   wrote ${path}`);
  return { seg0, segN, unhappyEnd: unhappy[unhappy.length - 1] };
}

// ---------------------------------------------------------------------------------------------
// Sugarscape
// ---------------------------------------------------------------------------------------------
function sugarscape(seed = 42, ticks = 150) {
  console.log("\n== Sugarscape (50x50, n=400, two peaks, growback 1) ==");
  const m = new SugarscapeModel({ n: 400, seed });
  m.recordBaseline(); // tick-0 population/total_sugar
  const trace = new Trace({
    model: "sugarscape",
    seed,
    grid: { width: 50, height: 50 },
    cellKind: "scalar", // sugar heatmap
  });
  // Frames are DENSE (one per tick, so series align to frames per schema rule 3); the heavy `cells`
  // (sugar heatmap) payload is attached only on sampled ticks to keep the trace file small.
  const sampleEvery = 5;
  // Agent positions overlay (markers on top of the sugar heatmap) so agents are visible, not just the
  // landscape. Emitted alongside `cells` on the sampled frames.
  const agentCells = () => m.agents.map((a) => m.grid.positionOf(a));
  trace.frame(0, { cells: m.sugarCells(), agents: agentCells(), scalars: { population: m.agents.length } });
  const giniSeries = [gini(m.agents.map((a) => a.sugar))];
  for (let t = 1; t <= ticks; t++) {
    m.step();
    giniSeries.push(gini(m.agents.map((a) => a.sugar)));
    const sampled = t % sampleEvery === 0 || t === ticks;
    const cells = sampled ? m.sugarCells() : undefined;
    const agents = sampled ? agentCells() : undefined;
    trace.frame(t, { cells, agents, scalars: { population: m.agents.length } });
  }
  const pop = m.data("population");
  trace.series("population", pop).series("total_sugar", m.data("total_sugar")).series("gini", giniSeries);

  const wealth = m.agents.map((a) => a.sugar);
  const g = gini(wealth);
  const peak = Math.max(...pop);
  const final = pop[pop.length - 1];
  const lastQuarter = pop.slice(Math.floor(pop.length * 0.75));
  const flat = Math.max(...lastQuarter) - Math.min(...lastQuarter);
  console.log(`   population: start ${pop[0]} -> plateau ${final}  (peak ${peak}, die-off ${pop[0] - final})`);
  console.log(`   surviving-wealth Gini = ${g.toFixed(3)}   last-quarter spread = ${flat}`);
  assert(final < pop[0], "population DIES OFF (seeded above carrying capacity)");
  assert(isMonotoneNonIncreasing(pop), "population trajectory is monotone non-increasing (no replacement)");
  assert(flat <= Math.max(3, final * 0.05), "population STABILIZES on a plateau (last quarter ~flat)");
  assert(g > 0.25, "surviving wealth is SKEWED (Gini > 0.25 — emergent inequality)");
  const path = writeTrace("endojs-sugarscape.trace.json", trace);
  console.log(`   wrote ${path}`);
  return { start: pop[0], final, gini: g };
}
function isMonotoneNonIncreasing(xs) {
  for (let i = 1; i < xs.length; i++) if (xs[i] > xs[i - 1]) return false;
  return true;
}

// ---------------------------------------------------------------------------------------------
// Zero-Intelligence Traders
// ---------------------------------------------------------------------------------------------
function ziTraders(seed = 0, periods = 25) {
  console.log("\n== Zero-Intelligence Traders (Gode & Sunder 1993, CDA) ==");
  const r = runZI({ seed, periods });
  // Re-run to build a per-period trace (events = trades, series = mean price per period).
  const model = new ZIMarketModel({ seed });
  const trace = new Trace({ model: "zi_traders", seed });
  const meanPricePerPeriod = [];
  const ceLine = [];
  for (let p = 0; p < periods; p++) {
    const prices = model.runPeriod();
    const mp = prices.length ? prices.reduce((a, b) => a + b, 0) / prices.length : null;
    meanPricePerPeriod.push(mp);
    ceLine.push(r.cePrice);
    trace.frame(p, { scalars: { mean_price: mp, trades: prices.length } });
    for (const price of prices) trace.event({ t: p, kind: "trade", price });
  }
  trace.series("mean_price_per_period", meanPricePerPeriod).series("ce_price", ceLine);

  console.log(`   CE: price ${r.cePrice.toFixed(1)}  quantity ${r.ceQuantity}  max surplus/period ${r.maxSurplusPerPeriod}`);
  console.log(`   allocative efficiency = ${r.efficiency.toFixed(4)}  (realized ${r.realizedSurplus} / max ${r.maxPossibleSurplus})`);
  console.log(`   mean price all = ${r.meanPriceAll.toFixed(2)}   mean price last period = ${r.meanPriceLastPeriod.toFixed(2)}   (CE ${r.cePrice.toFixed(1)})`);
  console.log(`   mean trades/period = ${r.tradesPerPeriodMean.toFixed(2)}  (CE quantity ${r.ceQuantity})`);
  assert(r.efficiency > 0.9, "allocative efficiency > 0.90 despite ZERO intelligence (emergent)");
  assert(r.efficiency <= 1.0001, "efficiency does not exceed the maximum surplus");
  assert(Math.abs(r.meanPriceAll - r.cePrice) < 15, "mean transaction price CONVERGES near CE (within 15)");
  assert(Math.abs(r.tradesPerPeriodMean - r.ceQuantity) < 4, "trades/period near CE quantity");
  const path = writeTrace("endojs-zi.trace.json", trace);
  console.log(`   wrote ${path}`);
  return { efficiency: r.efficiency, meanPriceAll: r.meanPriceAll, cePrice: r.cePrice };
}

// ---------------------------------------------------------------------------------------------
console.log(`baseAgent — Endo.js port (Track E anchor).  SES active: ${sesActive()} (plain-node path: expected false)`);
schelling();
sugarscape();
ziTraders();
console.log(`\n${failures === 0 ? "ALL EMERGENT-RESULT ASSERTIONS PASS" : `${failures} ASSERTION(S) FAILED`}`);
process.exit(failures === 0 ? 0 : 1);
