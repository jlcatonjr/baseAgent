// wasm/endojs-inguest/zi.mjs — model-guest entry, seam zi. END text = ports/endojs/augmented.mjs.
import "virtual:inguest-mode";
import { runSimulation as runZI } from "../../ports/endojs/models/zi_traders.mjs";
import { makeRun, fin } from "./run-common.mjs";

export const run = makeRun("zi", ({ seed, steps }) => {
  const r = runZI({ seed, periods: steps });
  return `END ce_price=${fin(r.cePrice).toFixed(6)} mean_price=${fin(r.meanPriceAll).toFixed(6)} `
    + `efficiency=${fin(r.efficiency).toFixed(6)} trades=${fin(r.tradesPerPeriodMean).toFixed(6)}`;
});
