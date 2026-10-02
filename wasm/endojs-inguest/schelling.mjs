// wasm/endojs-inguest/schelling.mjs — model-guest entry, seam schelling. END text = ports/endojs/augmented.mjs.
import "virtual:inguest-mode";   // first: the endojs-guest mode locks the realm before the models evaluate
import { SchellingModel } from "../../ports/endojs/models/schelling.mjs";
import { makeRun, fin } from "./run-common.mjs";

export const run = makeRun("schelling", ({ seed, steps }) => {
  const m = new SchellingModel({ seed });
  m.recordBaseline();
  const seg0 = m.data("segregation")[0];
  for (let t = 1; t <= steps; t++) m.step();
  return `END seg0=${fin(seg0).toFixed(6)} segF=${fin(m.data("segregation").at(-1)).toFixed(6)}`;
});
