// space.mjs — a 2D grid the MODEL owns, exposed to agents only as scoped capabilities.
//
// POLA in the spatial dimension (binds baseagent-abm.wit `interface locale`, doc 01 §3): an agent is
// NOT handed the whole grid (ambient authority over every cell and every other agent). It is handed a
// `LocaleView` capability bound to its own position — see its neighbourhood, request a move, nothing
// else. The Grid object itself stays with the model.
//
// Since 1.1 the view's reach is fixed at mint (ABM audit KF-01; mirrors baseagent/space.py): perception up to
// `radius`, movement to an empty cell within `moveRadius` (default `radius`; 0 = never move), and every cell the
// grid stores is validated (wrapped on a torus, refused off a bounded grid). Before 1.1 a radius override reached the
// whole grid, `fracAt` read any cell and `moveTo` went anywhere.

import { maybeHarden } from "./harden.mjs";

const key = (x, y) => `${x},${y}`;

/** A 2D grid of single-occupancy cells (toroidal). Owned by the model, never handed to an agent. */
export class Grid {
  constructor(width, height, torus = true) {
    this.width = width;
    this.height = height;
    this.torus = torus;
    this._occupant = new Map(); // "x,y" -> agent
    this._pos = new Map(); // agent -> [x,y]
  }

  _wrap(x, y) {
    if (this.torus) {
      return [((x % this.width) + this.width) % this.width, ((y % this.height) + this.height) % this.height];
    }
    if (x >= 0 && x < this.width && y >= 0 && y < this.height) return [x, y];
    return null;
  }

  /** `c` as a stored coordinate [x, y]: two integers, wrapped on a torus. Throws on a malformed cell (TypeError) or
   *  one off a bounded grid (RangeError). */
  cell(c) {
    if (!Array.isArray(c) || c.length !== 2) throw new TypeError(`not a cell: ${JSON.stringify(c)} (expected [x, y] integers)`);
    const x = c[0], y = c[1];                                    // read once
    if (!Number.isInteger(x) || !Number.isInteger(y)) {
      throw new TypeError(`not a cell: ${JSON.stringify(c)} (expected [x, y] integers)`);
    }
    const w = this._wrap(x, y);
    if (!w) throw new RangeError(`cell ${key(x, y)} is off the ${this.width}x${this.height} grid`);
    return w;
  }

  place(agent, cell) {
    const [x, y] = this.cell(cell);
    if (this._occupant.has(key(x, y))) throw new Error(`cell ${key(x, y)} already occupied`);
    this._occupant.set(key(x, y), agent);
    this._pos.set(agent, [x, y]);
  }

  move(agent, cell) {
    const [x, y] = this.cell(cell);
    const [ox, oy] = this._pos.get(agent);
    if ((x !== ox || y !== oy) && this._occupant.has(key(x, y))) {
      throw new Error(`cell ${key(x, y)} already occupied`);
    }
    this._occupant.delete(key(ox, oy));
    this._occupant.set(key(x, y), agent);
    this._pos.set(agent, [x, y]);
  }

  remove(agent) {
    const [x, y] = this._pos.get(agent);
    this._pos.delete(agent);
    this._occupant.delete(key(x, y));
  }

  positionOf(agent) {
    return this._pos.get(agent);
  }

  /** Whether stored cell `b` lies in neighbourhood(a, radius, moore): per-axis distance, wrapped on a torus, within
   *  `radius` (Chebyshev for Moore, Manhattan for von Neumann). O(1); equals the membership test. */
  within(a, b, radius, moore = true) {
    const [dx, dy] = this.offset(a, b);
    return (moore ? Math.max(dx, dy) : dx + dy) <= radius;
  }

  /** The per-axis distance [|dx|, |dy|] between stored cells, the short way round on a torus. */
  offset(a, b) {
    let dx = Math.abs(b[0] - a[0]), dy = Math.abs(b[1] - a[1]);
    if (this.torus) { dx = Math.min(dx, this.width - dx); dy = Math.min(dy, this.height - dy); }
    return [dx, dy];
  }

  /** The agent at a cell, or null. Cells are looked up as stored: wrapped, in-range [x, y] (every cell the grid hands
   *  out is one; normalize any other with `cell`). */
  occupant([x, y]) {
    return this._occupant.get(key(x, y)) ?? null;
  }

  *neighbourhood([cx, cy], radius = 1, moore = true) {
    for (let dx = -radius; dx <= radius; dx++) {
      for (let dy = -radius; dy <= radius; dy++) {
        if (dx === 0 && dy === 0) continue;
        if (!moore && Math.abs(dx) + Math.abs(dy) > radius) continue;
        const w = this._wrap(cx + dx, cy + dy);
        if (w) yield w;
      }
    }
  }

  /** Mint the scoped capability an agent is endowed with for spatial interaction. */
  localeFor(agent, radius = 1, moore = true, moveRadius = radius) {
    return makeLocaleView(this, agent, radius, moore, moveRadius);
  }
}

/**
 * A capability: read the neighbourhood of ONE agent's position and request a move. Scoped to the agent it was
 * minted for, with its reach fixed at mint (since 1.1): perception (neighbourCells, neighbours) up to `radius`; move
 * options (emptyCells) up to max(radius, moveRadius), disclosing which cells are EMPTY that far; fracAt only at the
 * current cell or a cell within `moveRadius` (it reads kinds around that cell, so up to moveRadius + radius away, and
 * returns only a fraction); moveTo only to the current cell or an empty cell within `moveRadius`. Anything beyond
 * throws. The grid + agent references are captured in the closure.
 *
 * Not bounded here: neighbours() returns neighbour OBJECTS (and their public endowments). Models that need less grant
 * a narrower view, as the Schelling census does. Without SES lockdown() this is closure capture, not a hardened realm.
 */
export function makeLocaleView(grid, agent, radius, moore, moveRadius = radius) {
  if (!Number.isInteger(radius) || !Number.isInteger(moveRadius) || radius < 0 || moveRadius < 0) {
    throw new RangeError("radius and moveRadius must be non-negative integers");
  }
  const here = () => grid.positionOf(agent);
  const bounded = (r, limit, what) => {
    if (!Number.isInteger(r) || r < 0 || r > limit) {
      throw new RangeError(`${what} radius ${r} is outside this view's reach (0..${limit}, fixed at mint)`);
    }
    return r;
  };
  const neighbourCells = (r = radius) =>
    [...grid.neighbourhood(here(), r === radius ? r : bounded(r, radius, "perception"), moore)];
  const inMoveReach = (cell) => {
    const [x, y] = grid.cell(cell);
    const [hx, hy] = here();
    if ((x === hx && y === hy) || grid.within([hx, hy], [x, y], moveRadius, moore)) return [x, y];
    throw new RangeError(`cell ${JSON.stringify(cell)} is outside this view's move radius ${moveRadius}`);
  };
  return maybeHarden({
    here,
    neighbourCells,
    /** Neighbour OBJECTS — a WIDE authority; the Schelling census narrows this to counts. */
    neighbours: (r) => neighbourCells(r).map((c) => grid.occupant(c)).filter((o) => o !== null),
    emptyCells: (r = radius) => [...grid.neighbourhood(here(), r === radius ? r : bounded(r, Math.max(radius, moveRadius), "move-option"), moore)]
      .filter((c) => grid.occupant(c) === null),
    /**
     * Same-kind fraction the owner (of kind `ownKind`) would see AT `cell` — the option value the rich augmented
     * prompt lists (mirrors the WASM host's fracAt, ports/c/schelling.c::frac_at, and the C++/Rust/Julia ports).
     * `cell` must be the current cell or within moveRadius. Only the resulting fraction crosses out; neighbour objects
     * do not. Empty neighbourhood → 1.0 (content), matching the host convention.
     */
    fracAt: (cell, ownKind) => {
      const c = inMoveReach(cell);
      let same = 0, total = 0;
      for (const n of grid.neighbourhood(c, radius, moore)) {
        const occ = grid.occupant(n);
        if (occ !== null) { total += 1; if (occ.kind === ownKind) same += 1; }
      }
      return total ? same / total : 1.0;
    },
    /** Move to the current cell (no move) or an empty cell within moveRadius; throws otherwise. */
    moveTo: (cell) => {
      const c = inMoveReach(cell);
      const [hx, hy] = here();
      if (c[0] === hx && c[1] === hy) return;
      grid.move(agent, c);
    },
  });
}
