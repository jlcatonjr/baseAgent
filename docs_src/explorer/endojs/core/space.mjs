// space.mjs — a 2D grid the MODEL owns, exposed to agents only as scoped capabilities.
//
// POLA in the spatial dimension (binds baseagent-abm.wit `interface locale`, doc 01 §3): an agent is
// NOT handed the whole grid (ambient authority over every cell and every other agent). It is handed a
// `LocaleView` capability bound to its own position — see its neighbourhood, request a move, nothing
// else. The Grid object itself stays with the model.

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

  place(agent, [x, y]) {
    if (this._occupant.has(key(x, y))) throw new Error(`cell ${key(x, y)} already occupied`);
    this._occupant.set(key(x, y), agent);
    this._pos.set(agent, [x, y]);
  }

  move(agent, [x, y]) {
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
  localeFor(agent, radius = 1, moore = true) {
    return makeLocaleView(this, agent, radius, moore);
  }
}

/**
 * A capability: read the neighbourhood of ONE agent's position and request a move. Scoped to the
 * agent it was minted for. The grid + agent references are captured in the closure — the whole
 * spatial authority the agent has, and no more.
 */
export function makeLocaleView(grid, agent, radius, moore) {
  const here = () => grid.positionOf(agent);
  const neighbourCells = (r = radius) => [...grid.neighbourhood(here(), r, moore)];
  return maybeHarden({
    here,
    neighbourCells,
    /** Neighbour OBJECTS — a WIDE authority; the Schelling census narrows this to counts. */
    neighbours: (r) => neighbourCells(r).map((c) => grid.occupant(c)).filter((o) => o !== null),
    emptyCells: (r) => neighbourCells(r).filter((c) => grid.occupant(c) === null),
    /**
     * Same-kind fraction the owner (of kind `ownKind`) would see AT an arbitrary `cell` — the option
     * value the rich augmented prompt lists (mirrors the WASM host's fracAt, ports/c/schelling.c::frac_at,
     * and the C++/Rust/Julia ports). Only the resulting fraction crosses out; neighbour objects do not
     * (kinds are read internally through the captured grid). Empty neighbourhood → 1.0 (content), matching
     * the host convention.
     */
    fracAt: (cell, ownKind) => {
      let same = 0, total = 0;
      for (const c of grid.neighbourhood(cell, radius, moore)) {
        const occ = grid.occupant(c);
        if (occ !== null) { total += 1; if (occ.kind === ownKind) same += 1; }
      }
      return total ? same / total : 1.0;
    },
    moveTo: (cell) => grid.move(agent, cell),
  });
}
