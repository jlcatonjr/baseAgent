// augmented.mjs — the Route-C AUGMENTED (native-LLM) entry for the Endo.js port. Runs a model with the
// mediated stdio decision seam armed; clean stdout — only "ASK <n>" lines (from the seam) and one final
// "END <k>=<v> ..." metrics line — so experiments/battery/native_augmented_host.mjs parses it exactly
// like the compiled ports. Zero-spend under a stub host; a real ModelBackend drives the paid battery.
//
// Usage: node ports/endojs/augmented.mjs --seam <schelling|sugarscape|zi|dga> [--seed 42] [--steps 40] [--augmented]
import { readSync } from "node:fs";
import * as augmented from "./core/augmented.mjs";
import { SchellingModel } from "./models/schelling.mjs";
import { SugarscapeModel, gini } from "./models/sugarscape.mjs";
import { runSimulation as runZI } from "./models/zi_traders.mjs";
import { SugarscapeExchangeModel } from "./models/sugarscape_exchange.mjs";

const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const seam = flag("seam", "schelling");
const seed = +flag("seed", 42);
const steps = +flag("steps", 40);
const fin = (v) => (Number.isFinite(v) ? v : 0);            // non-finite (zero-trade mean) -> 0

augmented.set(true, readSync);   // arm the stdio decision seam, granting it the stdin reader

if (seam === "schelling") {
  const m = new SchellingModel({ seed });
  m.recordBaseline();
  const seg0 = m.data("segregation")[0];
  for (let t = 1; t <= steps; t++) m.step();
  process.stdout.write(`END seg0=${fin(seg0).toFixed(6)} segF=${fin(m.data("segregation").at(-1)).toFixed(6)}\n`);
} else if (seam === "sugarscape") {
  const m = new SugarscapeModel({ n: 400, seed });
  m.recordBaseline();
  for (let t = 1; t <= steps; t++) m.step();
  const g = gini(m.agents.map((a) => a.sugar));
  process.stdout.write(`END population=${m.agents.length} gini=${fin(g).toFixed(6)}\n`);
} else if (seam === "zi") {
  const r = runZI({ seed, periods: steps });               // seam fires inside each trader's step
  process.stdout.write(`END ce_price=${fin(r.cePrice).toFixed(6)} mean_price=${fin(r.meanPriceAll).toFixed(6)} `
    + `efficiency=${fin(r.efficiency).toFixed(6)} trades=${fin(r.tradesPerPeriodMean).toFixed(6)}\n`);
} else if (seam === "dga") {
  const m = new SugarscapeExchangeModel({ seed, landscape: "split", breeds: "evolve" });
  for (let t = 1; t <= steps; t++) { m.step(); if (m.agents.length === 0) break; }
  process.stdout.write(`END population=${m.agents.length}\n`);
} else {
  process.stderr.write(`endojs augmented: unknown seam '${seam}'\n`);
  process.exit(2);
}
