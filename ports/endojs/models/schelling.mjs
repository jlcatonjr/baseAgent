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
//     integer counts. This narrows the core LocaleView.neighbours() (which returns agent objects) to
//     the WIT census contract `census(tag) -> (same, other)`. The LocaleView is captured privately.
//   * `rng` — a private RNG substream (reproducible per-agent move choice).
// No model back-reference, no whole-grid handle. Capabilities flow strictly downward from the model.

import { Agent, Model, Grid, RandomActivation, maybeHarden } from "../core/index.mjs";

/**
 * A POLA-faithful capability: answer the Schelling agent's two questions, expose no neighbours.
 * `locale` (a hardened LocaleView) and `ownKind` are captured in the closure — genuinely
 * unreachable, so the agent cannot pierce to neighbour objects even by reflection.
 */
function makeNeighbourCensus(locale, ownKind, moveRadius) {
  return maybeHarden({
    /** (same, other) integer counts over occupied neighbours — the WIT census(tag) pattern. */
    sameOtherCounts() {
      let same = 0;
      let other = 0;
      for (const nb of locale.neighbours()) {
        if (nb.kind === ownKind) same += 1;
        else other += 1;
      }
      return [same, other];
    },
    emptyCells: () => locale.emptyCells(moveRadius),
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
    const empties = census.emptyCells();
    if (empties.length) census.moveTo(this.cap("rng").choice(empties));
  }
}

export class SchellingModel extends Model {
  constructor({
    width = 30,
    height = 30,
    density = 0.8,
    minorityShare = 0.5,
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

    const cells = [];
    for (let x = 0; x < width; x++) for (let y = 0; y < height; y++) cells.push([x, y]);
    this.rng.shuffle(cells);
    const nAgents = Math.round(width * height * density);
    const nMinority = Math.round(nAgents * minorityShare);

    for (let i = 0; i < nAgents; i++) {
      const kind = i < nMinority ? 0 : 1;
      const agent = new SchellingAgent(i, kind, threshold, undefined);
      this.grid.place(agent, cells[i]); // place first — census binds to position
      const locale = this.grid.localeFor(agent, radius, true);
      agent.endowment = this.endow({
        census: makeNeighbourCensus(locale, kind, moveRadius),
        rng: this.rngSubstream(i),
      });
      this.add(agent);
    }

    this.collect("segregation", (m) => m.meanSameKindFraction());
    this.collect("unhappy", (m) => m.countUnhappy());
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

  /** Occupied cells as [x, y, legendValue] (kind 0→1, kind 1→2; 0 is empty in the legend). */
  occupiedCells() {
    return this.agents.map((a) => {
      const [x, y] = this.grid.positionOf(a);
      return [x, y, a.kind + 1];
    });
  }
}
