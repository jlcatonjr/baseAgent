// check_schelling.mjs — headless in-session check of the Schelling "Round 2" viz model logic.
//
// The browser render (canvas pixels, the live legend/tooltip DOM) is operator-OOB — no browser in the
// build sandbox — exactly as viz/README.md states. This test covers the part that CAN be verified
// without a browser: the Endo.js SchellingModel's N-type generalization, the satisfaction series, the
// extended occupiedCells tuple, agentStates(), and the shared schellingLegend() HSL builder that the
// viz engine uses. `check_render.mjs` covers only the saved trace-replay math, not these live paths.
//
// Run:  node viz/check_schelling.mjs        (exit 0 = all checks pass)

import { SchellingModel, schellingLegend } from "../ports/endojs/models/schelling.mjs";

let failures = 0;
function ok(cond, msg) { if (!cond) { console.error("FAIL:", msg); failures++; } }

// ---- schellingLegend() — the shared HSL builder (used by the viz engine) -----------------------
for (const n of [2, 5, 10]) {
  const L = schellingLegend(n);
  ok(Object.keys(L).length === n + 1, `legend(${n}) has ${n}+1 keys (empty + N types)`);
  ok(L[0] && L[0].color === "#1a1d26", `legend(${n}) key 0 is dark empty (not #fff — dark theme)`);
  ok(L[1] && /^hsl\(0,70%,50%\)$/.test(L[1].color), `legend(${n}) type 0 hue is 0 (from (1-1)/n)`);
  ok(L[n] && L[n].label === `type ${n - 1}`, `legend(${n}) last label is 0-based "type ${n - 1}"`);
  // hue must be the 0-based type: key k ⇒ hue round(((k-1)/n)*360)
  for (let k = 1; k <= n; k++) {
    const expect = `hsl(${Math.round(((k - 1) / n) * 360)},70%,50%)`;
    ok(L[k].color === expect, `legend(${n}) key ${k} hue = ${expect}`);
  }
}

// ---- model: N-type population, satisfaction series, extended cells, agentStates ----------------
for (const numTypes of [2, 5]) {
  const m = new SchellingModel({ width: 20, height: 20, numTypes, threshold: 0.5, seed: 7 });
  m.recordBaseline();
  const pop = m.agents.length;
  ok(pop > 0, `numTypes=${numTypes}: non-empty population`);

  // kinds span exactly [0, numTypes)
  const kinds = new Set(m.agents.map((a) => a.kind));
  ok([...kinds].every((k) => k >= 0 && k < numTypes), `numTypes=${numTypes}: every kind in [0,${numTypes})`);
  ok(kinds.size === numTypes, `numTypes=${numTypes}: all ${numTypes} kinds present`);

  // satisfaction series registered at t=0 (constructor-registered collectors)
  const ps0 = m.data("percentSatisfied").at(-1), ns0 = m.data("numSatisfied").at(-1);
  ok(ps0 >= 0 && ps0 <= 1, `numTypes=${numTypes}: percentSatisfied in [0,1] at t=0 (=${ps0})`);
  ok(Number.isInteger(ns0) && ns0 >= 0 && ns0 <= pop, `numTypes=${numTypes}: numSatisfied in [0,pop] at t=0`);
  ok(ns0 === pop - m.countUnhappy(), `numTypes=${numTypes}: numSatisfied == pop - unhappy`);

  // extended occupiedCells tuple [x,y,kind+1,satisfied,intPercentSame]
  const cells = m.occupiedCells();
  ok(cells.length === pop, `numTypes=${numTypes}: occupiedCells covers the population`);
  ok(cells.every((c) => c.length === 5), `numTypes=${numTypes}: every cell tuple has 5 fields`);
  ok(cells.every((c) => c[2] >= 1 && c[2] <= numTypes), `numTypes=${numTypes}: legendValue (kind+1) in [1,${numTypes}]`);
  ok(cells.every((c) => c[3] === 0 || c[3] === 1), `numTypes=${numTypes}: satisfied flag is 0/1`);
  ok(cells.every((c) => c[4] === -1 || (c[4] >= 0 && c[4] <= 100)), `numTypes=${numTypes}: intPercentSame is -1 or 0..100`);

  // agentStates() object form
  const st = m.agentStates();
  ok(st.length === pop, `numTypes=${numTypes}: agentStates covers the population`);
  ok(st.every((s) => typeof s.satisfied === "boolean"), `numTypes=${numTypes}: agentStates.satisfied is boolean`);
  ok(st.every((s) => s.percentSame === null || (s.percentSame >= 0 && s.percentSame <= 1)),
     `numTypes=${numTypes}: agentStates.percentSame is null or [0,1]`);

  // step a few times: series stay well-formed and monotone in length
  for (let i = 0; i < 5; i++) m.step();
  const ps = m.data("percentSatisfied");
  ok(ps.length >= 6, `numTypes=${numTypes}: percentSatisfied recorded per tick (>=6)`);
  ok(ps.every((v) => v >= 0 && v <= 1), `numTypes=${numTypes}: percentSatisfied stays in [0,1] over the run`);
}

if (failures) { console.error(`\ncheck_schelling: ${failures} FAILURE(S)`); process.exit(1); }
console.log("check_schelling: all checks passed (model logic; browser render remains OOB).");
