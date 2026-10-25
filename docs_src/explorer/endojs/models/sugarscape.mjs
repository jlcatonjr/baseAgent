// sugarscape.mjs — Sugarscape (Epstein & Axtell 1996) on the Endo.js baseAgent core, POLA-structured.
//
// Two classic rules of the carrying-capacity model (mirrors models/sugarscape.py):
//   * Rule G (growback): every site regrows sugar toward its fixed capacity by `growback` each tick.
//   * Rule M (movement): each agent looks out to `vision` sites along the four cardinal (von Neumann)
//     directions, moves to the nearest UNOCCUPIED visible site with the most sugar (staying put is a
//     candidate), harvests ALL the sugar there, then pays `metabolism`. sugar < 0 ⇒ dies, is reaped.
// With no replacement these reproduce the textbook results: a population seeded ABOVE carrying
// capacity dies off to a stable plateau, and the surviving wealth distribution is strongly SKEWED
// (Gini well above zero) from agents differing only in vision/metabolism draws.
//
// POLA (doc 01 §2/§3, WIT `locale.resource-at`): agents are PLAIN — no LLM. Each SugarAgent reaches
// the world ONLY through a per-agent SugarView capability, scoped to its own position + vision. The
// SugarField (every cell's value, capacities, growback) and the Grid stay with the model, captured
// privately in the view's closure. endowment.names() === ["sugar","rng"] (rng added for the rule-M random tie-break).

import { Agent, Model, Grid, RandomActivation, maybeHarden } from "../core/index.mjs";
import * as augmented from "../core/augmented.mjs";   // Route-C native-LLM decision seam (inert unless armed)

/** A grid of sugar values with a fixed per-cell capacity and a growback rule (model-owned). */
class SugarField {
  constructor(width, height, growback = 1) {
    this.width = width;
    this.height = height;
    this.growback = growback;
    this.capacity = new Map(); // "x,y" -> cap
    this.sugar = new Map(); // "x,y" -> current
  }
  setCapacity(x, y, cap) {
    this.capacity.set(`${x},${y}`, cap);
    this.sugar.set(`${x},${y}`, cap); // sites begin fully grown
  }
  sugarAt(x, y) {
    return this.sugar.get(`${x},${y}`) ?? 0;
  }
  harvest(x, y) {
    const amount = this.sugar.get(`${x},${y}`) ?? 0;
    this.sugar.set(`${x},${y}`, 0);
    return amount;
  }
  grow() {
    for (const [k, cap] of this.capacity) {
      const s = this.sugar.get(k);
      if (s < cap) this.sugar.set(k, Math.min(cap, s + this.growback));
    }
  }
}

/**
 * A capability minted per-agent: see sugar+occupancy within THIS agent's vision, and move+harvest
 * from THIS agent's position — nothing else. grid/field/agent captured in the closure (POLA).
 */
function makeSugarView(grid, field, agent, vision) {
  const wrap = (x, y) => {
    if (grid.torus) {
      return [((x % grid.width) + grid.width) % grid.width, ((y % grid.height) + grid.height) % grid.height];
    }
    if (x >= 0 && x < grid.width && y >= 0 && y < grid.height) return [x, y];
    return null;
  };
  const here = () => grid.positionOf(agent);
  return maybeHarden({
    here,
    /** Rule-M candidate set: own site (dist 0) + every UNOCCUPIED visible site, as [cell,sugar,dist]. */
    look() {
      const [cx, cy] = here();
      const candidates = [[[cx, cy], field.sugarAt(cx, cy), 0]];
      for (let d = 1; d <= vision; d++) {
        for (const [dx, dy] of [[d, 0], [-d, 0], [0, d], [0, -d]]) {
          const w = wrap(cx + dx, cy + dy);
          if (!w) continue;
          const [wx, wy] = w;
          if ((wx !== cx || wy !== cy) && grid.occupant(w) === null) {
            candidates.push([w, field.sugarAt(wx, wy), d]);
          }
        }
      }
      return candidates;
    },
    /** Move to the current site or a site on the N/S/E/W rays within vision (the rule-M candidates); throws
     *  otherwise (bounded since 1.1, ABM audit KF-01). */
    moveTo: (cell) => {
      const [cx, cy] = here();
      if (Array.isArray(cell) && cell[0] === cx && cell[1] === cy) return;   // staying put: the common case
      const [x, y] = grid.cell(cell);
      if (x === cx && y === cy) return;
      const [dx, dy] = grid.offset([cx, cy], [x, y]);                       // on a N/S/E/W ray, within vision
      if ((dy === 0 && dx <= vision) || (dx === 0 && dy <= vision)) { grid.move(agent, [x, y]); return; }
      throw new RangeError(`cell ${JSON.stringify(cell)} is not within this agent's vision ${vision}`);
    },
    harvest: () => {
      const [x, y] = here();
      return field.harvest(x, y);
    },
  });
}

export class SugarAgent extends Agent {
  constructor(aid, vision, metabolism, sugar, endowment) {
    super(aid, endowment);
    this.vision = vision;
    this.metabolism = metabolism;
    this.sugar = sugar;
    this.alive = true;
  }

  step() {
    if (!this.alive) return;
    const view = this.cap("sugar");
    const rng = this.cap("rng");
    const candidates = view.look();
    // Rule M (Epstein & Axtell): the MOST sugar, the NEAREST among those, and — critically — a
    // RANDOM pick among the remaining ties. A deterministic coordinate tie-break (e.g. "lowest cell
    // coord") instead biases every ambiguous move in one fixed direction: on the concentric
    // equal-sugar rings around each peak many candidates tie, so agents systematically drift toward
    // one corner (the up-left bias this replaces). Random ties keep the population symmetric.
    let maxSugar = -Infinity;
    for (const c of candidates) if (c[1] > maxSugar) maxSugar = c[1];
    let minDist = Infinity;
    for (const c of candidates) if (c[1] === maxSugar && c[2] < minDist) minDist = c[2];
    const winners = candidates.filter((c) => c[1] === maxSugar && c[2] === minDist);
    // PARITY: draw the rule winner index exactly as choice() would (intBelow only when >1 winner), then
    // let the augmented seam override the choice over the winners (fail-closed to the rule).
    // PARITY: draw the rule winner (no rng on the len==1 fast path). NODE-UP: the LLM then chooses among
    // ALL candidates (described sugar/distance), byte-identical to python; fail-closed to the rule.
    const ruleCand = winners[winners.length === 1 ? 0 : rng.intBelow(winners.length)];
    const ruleIdx = candidates.findIndex((c) => c[0][0] === ruleCand[0][0] && c[0][1] === ruleCand[0][1]);
    const feats = [];
    for (const c of candidates) feats.push(c[1], c[2]);
    const idx = augmented.pickDesc(candidates.length, ruleIdx < 0 ? 0 : ruleIdx, "sugdesc", feats);
    const bestCell = candidates[idx][0];
    const [hx, hy] = view.here();
    if (bestCell[0] !== hx || bestCell[1] !== hy) view.moveTo(bestCell);
    this.sugar += view.harvest();
    this.sugar -= this.metabolism;
    if (this.sugar < 0) this.alive = false; // starved — reaped at end of tick
  }
}

export class SugarscapeModel extends Model {
  static RINGS = [[6, 4], [12, 3], [18, 2], [24, 1]];

  constructor({
    n = 400,
    width = 50,
    height = 50,
    growback = 1,
    visionMax = 6,
    metabolismMax = 4,
    sugarMin = 5,
    sugarMax = 25,
    seed = 0,
  } = {}) {
    super(seed, new RandomActivation());
    this.grid = new Grid(width, height, true);
    this.field = new SugarField(width, height, growback);
    this._width = width;
    this._height = height;
    this._buildLandscape(width, height);

    const cells = [];
    for (let x = 0; x < width; x++) for (let y = 0; y < height; y++) cells.push([x, y]);
    this.rng.shuffle(cells);
    if (n > cells.length) throw new Error("more agents than cells");
    for (let i = 0; i < n; i++) {
      const vision = this.rng.randint(1, visionMax);
      const metabolism = this.rng.randint(1, metabolismMax);
      const sugar = this.rng.randint(sugarMin, sugarMax);
      const a = new SugarAgent(i, vision, metabolism, sugar, undefined);
      this.grid.place(a, cells[i]);
      a.endowment = this.endow({
        sugar: makeSugarView(this.grid, this.field, a, vision),
        rng: this.rngSubstream(i), // private stream for the rule-M random tie-break (POLA)
      });
      this.add(a);
    }

    this.collect("population", (m) => m.agents.length);
    this.collect("total_sugar", (m) => m.agents.reduce((s, ag) => s + ag.sugar, 0));
  }

  _buildLandscape(width, height) {
    const peaks = [
      [Math.round(0.7 * width), Math.round(0.3 * height)],
      [Math.round(0.3 * width), Math.round(0.7 * height)],
    ];
    for (let x = 0; x < width; x++) {
      for (let y = 0; y < height; y++) {
        let cap = 0;
        for (const [px, py] of peaks) {
          const d = Math.sqrt((x - px) ** 2 + (y - py) ** 2);
          for (const [radius, ringCap] of SugarscapeModel.RINGS) {
            if (d <= radius) {
              cap = Math.max(cap, ringCap);
              break;
            }
          }
        }
        this.field.setCapacity(x, y, cap);
      }
    }
  }

  _reap() {
    const dead = this.agents.filter((a) => !a.alive);
    if (dead.length) {
      for (const a of dead) this.grid.remove(a);
      this.agents = this.agents.filter((a) => a.alive);
    }
  }

  step() {
    this.field.grow(); // Rule G
    this.scheduler.step(this.agents, this.rng); // Rule M
    this._reap();
    this.ticks += 1;
    this._record();
  }

  /** Non-zero sugar sites as [x, y, sugar] for the scalar (heatmap) trace. */
  sugarCells() {
    const out = [];
    for (const [k, s] of this.field.sugar) {
      if (s > 0) {
        const [x, y] = k.split(",").map(Number);
        out.push([x, y, s]);
      }
    }
    return out;
  }
}

/** Gini of non-negative wealth values (0 = equal, →1 = concentrated). */
export function gini(values) {
  const xs = values.slice().sort((a, b) => a - b);
  const n = xs.length;
  const total = xs.reduce((a, b) => a + b, 0);
  if (n === 0 || total === 0) return 0;
  let cum = 0;
  for (let i = 0; i < n; i++) cum += (i + 1) * xs[i];
  return (2 * cum) / (n * total) - (n + 1) / n;
}
