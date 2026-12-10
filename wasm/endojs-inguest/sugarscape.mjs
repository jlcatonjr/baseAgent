// wasm/endojs-inguest/sugarscape.mjs — model-guest entry, seam sugarscape. END text = ports/endojs/augmented.mjs.
import "virtual:inguest-mode";
import { SugarscapeModel, gini } from "../../ports/endojs/models/sugarscape.mjs";
import { makeRun, fin } from "./run-common.mjs";

export const run = makeRun("sugarscape", ({ seed, steps }) => {
  const m = new SugarscapeModel({ n: 400, seed });
  m.recordBaseline();
  for (let t = 1; t <= steps; t++) m.step();
  const g = gini(m.agents.map((a) => a.sugar));
  return `END population=${m.agents.length} gini=${fin(g).toFixed(6)}`;
});
