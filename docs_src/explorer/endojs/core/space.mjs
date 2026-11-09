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
import { markNeighbourObjects } from "./capability.mjs";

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
  /** Mint the scoped capability an agent is endowed with. `expose` (since 1.1) names the neighbour attributes
   *  neighbours() reveals as read-only facets; without it neighbours() returns agent objects (deprecated). */
  localeFor(agent, radius = 1, moore = true, moveRadius = radius, { expose } = {}) {
    return makeLocaleView(this, agent, radius, moore, moveRadius, { expose });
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
 * neighbours() returns read-only facets for a view minted with { expose } (since 1.1); without it, neighbour OBJECTS
 * (and their public endowments): deprecated, and replaced by facets in 2.0. Without SES lockdown() this is closure capture, not a hardened realm.
 */
// -- neighbour facets (since 1.1; mirrors baseagent/space.py) -----------------------------------------------------
let warnedObjectNeighbours = false;
// An array whose indices are not all own data properties (accessors, or a Proxy that reports them) is refused.
const isProxyLike = (v) => {
  for (let k = 0; k < v.length; k++) { const d = Object.getOwnPropertyDescriptor(v, k); if (!d || d.get || d.set) return true; }
  return false;
};
const isScalar = (v) => v === null || typeof v === "number" || typeof v === "string" || typeof v === "boolean";
const plainValue = (v, name) => {
  if (isScalar(v)) return v;
  if (v === undefined) return null;
  if (Array.isArray(v) && Object.getPrototypeOf(v) === Array.prototype && !isProxyLike(v)) {
    const copy = [];                                   // index loop into a fresh array: no species, no callbacks
    for (let k = 0; k < v.length; k++) copy.push(plainValue(v[k], name));
    return Object.freeze(copy);
  }
  throw new TypeError(`neighbour attribute '${name}' is a ${typeof v === "object" ? v.constructor?.name ?? "object" : typeof v}; a facet carries only immutable plain data`);
};
const checkExpose = (expose) => {
  if (expose === undefined || expose === null) return null;
  if (!Array.isArray(expose)) throw new TypeError("expose must be an array of attribute names, e.g. { expose: ['kind'] }");
  for (const n of expose) {
    if (typeof n !== "string" || !/^[A-Za-z][A-Za-z0-9_]*$/.test(n)) throw new TypeError(`expose: '${n}' is not a public attribute name`);
  }
  return Object.freeze([...new Set(["aid", ...expose])]);
};
/** The value of a plain data property `name` of `o` (own or inherited); refuses accessors (getters). */
const plainProperty = (o, name) => {
  const own = Object.getOwnPropertyDescriptor(o, name);          // fast path: an own data property (the usual case)
  if (own && !own.get && !own.set) return own.value;
  for (let p = o; p !== null; p = Object.getPrototypeOf(p)) {
    const d = Object.getOwnPropertyDescriptor(p, name);
    if (d) {
      if (d.get || d.set) throw new TypeError(`neighbour attribute '${name}' is an accessor; a facet reads only plain data properties`);
      return d.value;
    }
  }
  throw new TypeError(`neighbour has no attribute '${name}' to expose`);
};
const facetOf = (o, fields) => {
  const f = {};
  for (const n of fields) f[n] = plainValue(plainProperty(o, n), n);
  return maybeHarden(Object.freeze(f));
};

export function makeLocaleView(grid, agent, radius, moore, moveRadius = radius, { expose } = {}) {
  const fields = checkExpose(expose);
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
  const view = {
    here,
    neighbourCells,
    /** Neighbours out to `r`: read-only facets (aid + exposed names) when minted with `expose`; otherwise agent
     *  OBJECTS, a wide authority, deprecated in 1.1 (facets become the default in 2.0). */
    neighbours: (r) => {
      const occ = neighbourCells(r).map((c) => grid.occupant(c)).filter((o) => o !== null);
      if (fields) return occ.map((o) => facetOf(o, fields));
      if (!warnedObjectNeighbours) {
        warnedObjectNeighbours = true;
        globalThis.process?.emitWarning?.("LocaleView.neighbours() returns agent objects; mint the view with " +
          "{ expose: [...] } for read-only facets. Facets become the default in baseAgent 2.0.", "DeprecationWarning");
      }
      return occ;
    },
    /** Counts of the exposed attribute `name` over the neighbours, as a Map value -> count (the WIT census pattern;
     *  no object or facet leaves the view). Values must be scalars (an array value is refused: arrays would not merge
     *  as Python's tuples do). Since 1.1. */
    tally: (name, r) => {
      if (!fields || !fields.includes(name)) throw new TypeError(`tally('${name}'): mint the view with { expose: ['${name}'] }`);
      const counts = new Map();
      for (const c of neighbourCells(r)) {
        const o = grid.occupant(c);
        if (o === null) continue;
        const v = plainProperty(o, name);
        if (!isScalar(v)) throw new TypeError(`tally('${name}'): neighbour value is not a scalar`);
        counts.set(v, (counts.get(v) ?? 0) + 1);
      }
      return counts;
    },
    /** The names neighbours() and tally() reveal, or null (agent objects; deprecated). */
    expose: fields,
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
  };
  if (fields === null) markNeighbourObjects(view);   // an object view: refused beside an augmentation
  return maybeHarden(view);
}
