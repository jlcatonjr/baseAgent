// schelling.mjs — Schelling segregation (1971) on the Endo.js baseAgent core, POLA-structured.
//
// A population of two kinds occupies a grid; an agent is content while the fraction of its same-kind
// occupied neighbours meets a happiness threshold, and relocates to a nearby empty cell otherwise.
// The famous emergent result: even a MILD same-kind preference (threshold below a majority) drives
// the whole population into strongly segregated clusters — segregation rises far above what any
// single agent "wants". (Mirrors models/schelling.py.)
//
// POLA endowment (doc 01 §2/§3, WIT `interface locale` census pattern): a SchellingAgent is granted
// EXACTLY two capabilities and nothing else —
//   * `census` — a NeighbourCensus (defined here): answers only "same/other neighbour-kind counts",
//     "nearby empty cells", "move". The neighbour OBJECTS never cross into the agent; the census
//     reads each neighbour's public `.kind` INSIDE the trusted, hardened capability and returns
//     integer counts. This narrows the core LocaleView.neighbours() (without `expose`: agent objects, deprecated) to
//     the WIT census contract `census(tag) -> (same, other)`. The LocaleView is captured privately.
//   * `rng` — a private RNG substream (reproducible per-agent move choice).
// No model back-reference, no whole-grid handle. Capabilities flow strictly downward from the model.

import { Agent, Model, Grid, RandomActivation, maybeHarden } from "../core/index.mjs";
import * as augmented from "../core/augmented.mjs";   // Route-C native-LLM decision seam (inert unless armed)

/**
 * A POLA-faithful capability: answer the Schelling agent's two questions, expose no neighbours.
 * `locale` (a hardened LocaleView) and `ownKind` are captured in the closure — genuinely
 * unreachable, so the agent cannot pierce to neighbour objects even by reflection.
 */
function makeNeighbourCensus(locale, ownKind, moveRadius) {
  return maybeHarden({
    /** (same, other) integer counts over occupied neighbours — the WIT census(tag) pattern. */
    sameOtherCounts() {
      let same = 0, total = 0;
      for (const [kind, n] of locale.tally("kind")) { total += n; if (kind === ownKind) same += n; }
      return [same, total - same];
    },
    emptyCells: () => locale.emptyCells(moveRadius),
    /** Same-kind fraction the owner would see AT `cell` (the rich augmented option value). ownKind stays
     *  captured here; the locale reads neighbour kinds internally and returns only the fraction. */
    fracAt: (cell) => locale.fracAt(cell, ownKind),
    moveTo: (cell) => locale.moveTo(cell),
  });
}

export class SchellingAgent extends Agent {
  constructor(aid, kind, threshold, endowment) {
    super(aid, endowment);
    this.kind = kind; // public: the ONLY field a neighbour census may read
    this.threshold = threshold;
  }

  happy() {
    const [same, other] = this.cap("census").sameOtherCounts();
    const total = same + other;
    if (total === 0) return true; // isolated agent is content (classic convention)
    return same / total >= this.threshold;
  }

  step() {
    if (this.happy()) return;
    const census = this.cap("census");
    let empties = census.emptyCells();
    if (empties.length > 8) empties = empties.slice(0, 8);   // cap 8 to match the WASM host
    const n = empties.length;
    if (n > 0) {
      // UNIFORM DECISION (matches the WASM host and the C/C++/Rust/Julia ports): options =
      // {wire 0: STAY, wire 1..n: move to one of up to 8 nearby empty cells}, each labelled with its
      // pre-computed same-kind fraction. The rich prompt is built host-side from the emitted fractions.
      const [same, other] = census.sameOtherCounts();
      const t = same + other;
      const ctx = [t ? same / t : 1.0, ...empties.map((c) => census.fracAt(c))];  // option 0 = STAY
      // PARITY: the rule moves to a RANDOM empty (never stays) — draw intBelow(n) exactly as before and
      // map to wire index 1..n. The augmented seam may override to any of the n+1 options (incl. STAY),
      // fail-closed to this rule when the host is absent.
      const rule = 1 + this.cap("rng").intBelow(n);
      const pick = augmented.pickCtx(n + 1, rule, ctx);
      if (pick > 0) census.moveTo(empties[pick - 1]);         // pick === 0 → STAY (no move)
    }
  }
}

export class SchellingModel extends Model {
  constructor({
    width = 30,
    height = 30,
    density = 0.8,
    minorityShare = 0.5,
    numTypes = 2,
    threshold = 0.55,
    radius = 1,
    moveRadius = 6,
    seed = 0,
  } = {}) {
    super(seed, new RandomActivation());
    this.grid = new Grid(width, height, true);
    this.threshold = threshold;
    this._width = width;
    this._height = height;
    // numTypes generalizes the classic 2-kind model to N kinds (viz "Round 2" spec). Clamped to
    // [2, 10]; the two-kind default preserves the exact original minorityShare partition so existing
    // samples/tests are unchanged.
    this.numTypes = Math.max(2, Math.min(10, Math.round(numTypes)));

    const cells = [];
    for (let x = 0; x < width; x++) for (let y = 0; y < height; y++) cells.push([x, y]);
    this.rng.shuffle(cells);
    const nAgents = Math.round(width * height * density);
    const nMinority = Math.round(nAgents * minorityShare);

    for (let i = 0; i < nAgents; i++) {
      // 2-kind: keep the original minorityShare split (bit-for-bit backward compatible).
      // N-kind (numTypes > 2): assign evenly across kinds over the shuffled cells (i % numTypes).
      const kind = this.numTypes === 2 ? (i < nMinority ? 0 : 1) : i % this.numTypes;
      const agent = new SchellingAgent(i, kind, threshold, undefined);
      this.grid.place(agent, cells[i]); // place first — census binds to position
      const locale = this.grid.localeFor(agent, radius, true, moveRadius, { expose: ["kind"] });
      agent.endowment = this.endow({
        census: makeNeighbourCensus(locale, kind, moveRadius),
        rng: this.rngSubstream(i),
      });
      this.add(agent);
    }

    this.collect("segregation", (m) => m.meanSameKindFraction());
    this.collect("unhappy", (m) => m.countUnhappy());
    // Satisfaction series (viz "Round 2" spec). numSatisfied = population - unhappy;
    // percentSatisfied = numSatisfied / population. Computed under baseAgent's own convention
    // (an isolated agent is content — see happy()), so these never contradict the movement rule.
    // Registered in the constructor so recordBaseline() captures them at t=0.
    this.collect("numSatisfied", (m) => m.agents.length - m.countUnhappy());
    this.collect("percentSatisfied", (m) =>
      m.agents.length ? (m.agents.length - m.countUnhappy()) / m.agents.length : 0);
  }

  // Model-owned observation (authority root; NOT exposed to agents).
  meanSameKindFraction() {
    const fracs = [];
    for (const agent of this.agents) {
      const cell = this.grid.positionOf(agent);
      let same = 0;
      let total = 0;
      for (const nb of this.grid.neighbourhood(cell, 1, true)) {
        const occ = this.grid.occupant(nb);
        if (occ !== null) {
          total += 1;
          if (occ.kind === agent.kind) same += 1;
        }
      }
      if (total) fracs.push(same / total);
    }
    return fracs.length ? fracs.reduce((a, b) => a + b, 0) / fracs.length : 0;
  }

  countUnhappy() {
    return this.agents.reduce((n, a) => n + (a.happy() ? 0 : 1), 0);
  }

  /**
   * Model-owned neighbour census for ONE agent (authority root; NOT the agent's `census` cap — POLA:
   * per-agent satisfaction is observed by the model, never by widening the agent's granted view).
   * Returns {x, y, same, total}. Mirrors meanSameKindFraction()'s neighbour loop.
   */
  _sameFrac(agent) {
    const [x, y] = this.grid.positionOf(agent);
    let same = 0, total = 0;
    for (const nb of this.grid.neighbourhood([x, y], 1, true)) {
      const occ = this.grid.occupant(nb);
      if (occ !== null) { total += 1; if (occ.kind === agent.kind) same += 1; }
    }
    return { x, y, same, total };
  }

  /**
   * Occupied cells as the extended tuple [x, y, legendValue, satisfied(0/1), intPercentSame].
   * legendValue = kind + 1 (0 stays reserved for empty), unchanged from the 2-kind version, so the
   * categorical legend / spotlight / check_render (which read only c[2]) are undisturbed. The extra
   * two fields drive the enriched Schelling hover tooltip. `satisfied` uses happy() (isolated =
   * content); `intPercentSame` is -1 when the agent has no occupied neighbours.
   */
  occupiedCells() {
    return this.agents.map((a) => {
      const { x, y, same, total } = this._sameFrac(a);
      const satisfied = a.happy() ? 1 : 0;
      const intPct = total ? Math.round((100 * same) / total) : -1;
      return [x, y, a.kind + 1, satisfied, intPct];
    });
  }

  /** Per-agent state for tests/inspection (object form of occupiedCells' extra fields). */
  agentStates() {
    return this.agents.map((a) => {
      const { x, y, same, total } = this._sameFrac(a);
      return { x, y, kind: a.kind, satisfied: a.happy(), percentSame: total ? same / total : null };
    });
  }
}

/**
 * The categorical legend for an N-type Schelling render: key 0 is empty (dark, matches the app's
 * `--empty`); keys 1..numTypes are the 0-based types coloured `hsl(((k-1)/numTypes)*360, 70%, 50%)`
 * — the `-1` maps legend key (kind+1) back to the 0-based type so the hue matches the "Round 2" spec.
 * Exported so the viz engine and the headless test share one definition.
 */
export function schellingLegend(numTypes) {
  const n = Math.max(2, Math.min(10, Math.round(numTypes)));
  const legend = { 0: { label: "empty", color: "#1a1d26" } };
  for (let k = 1; k <= n; k++) {
    legend[k] = { label: `type ${k - 1}`, color: `hsl(${Math.round(((k - 1) / n) * 360)},70%,50%)` };
  }
  return legend;
}
