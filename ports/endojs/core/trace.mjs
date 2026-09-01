// trace.mjs — a builder for the language-neutral viz data contract `baseagent-trace/v1`.
//
// Emits exactly the shape in viz/trace-schema.md so the D3 template (viz/index.html) renders this
// port's runs with no knowledge that they came from JS — the trace is the language-neutral DATA
// spine, as WIT is the language-neutral INTERFACE spine (doc 08 §2).

/** Accumulate frames/series/events, then `toJSON()` a conforming `baseagent-trace/v1` document. */
export class Trace {
  constructor({ model, seed, grid, legend, cellKind } = {}) {
    this.doc = { schema: "baseagent-trace/v1", model };
    if (seed !== undefined) this.doc.seed = seed;
    if (grid) this.doc.grid = grid; // { width, height }
    if (legend) this.doc.legend = legend;
    if (cellKind) this.doc.cell_kind = cellKind; // "categorical" | "scalar"
    this.doc.frames = [];
  }

  /** Add one recorded tick. `cells` = [[x,y,value],...] (optional); `agents` = [[x,y],...] (optional,
   * drawn as markers on top of `cells`); `scalars` = {metric:value}. */
  frame(t, { cells, scalars, agents } = {}) {
    const f = { t };
    if (cells) f.cells = cells;
    if (agents) f.agents = agents;
    if (scalars) f.scalars = scalars;
    this.doc.frames.push(f);
    return this;
  }

  /** Attach a named time-series (array aligned to frames order). */
  series(name, values) {
    (this.doc.series ??= {})[name] = values;
    return this;
  }

  /** Append a point event (e.g. a ZI trade). */
  event(ev) {
    (this.doc.events ??= []).push(ev);
    return this;
  }

  toJSON() {
    return this.doc;
  }

  toString() {
    return JSON.stringify(this.doc);
  }
}
