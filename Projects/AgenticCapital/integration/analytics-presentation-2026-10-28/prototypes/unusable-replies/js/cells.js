// cells.js: per-model, per-cell counts from data/runs.json. No DOM; runs in the browser and in Node.
// Every function takes ONE model's record and returns values for that model only. Nothing here reads a second model,
// and nothing is summed across models (the e2e source scan fails on aggregation primitives in js/).
import { betaInterval } from "./beta.js";

// Python's round(x) for integers: round half to even (as the failure explorer's estimate).
const roundHalfEven = x => { const r = Math.round(x); return Math.abs(x % 1) === 0.5 ? 2 * Math.round(x / 2) : r; };

// Rows of one model as objects, with the estimated failed attempts per run. The estimate is the failure explorer's
// (js/estimate.js there), restricted to this model: one call's reservation is the smallest positive `unsettled` per
// block, refined by a line of reservation on mean prompt tokens fitted to this model's clean 1-3-unit runs.
export function prepareModel(m, fields) {
  const runs = m.runs.map(a => { const o = {}; fields.forEach((f, i) => { o[f] = a[i]; }); return o; });
  const unit = new Map();
  for (const r of runs) if (r.unsettled > 0) unit.set(r.block, Math.min(unit.has(r.block) ? unit.get(r.block) : Infinity, r.unsettled));
  for (const r of runs) r.fail_unit = r.unsettled > 0 ? Math.max(1, roundHalfEven(r.unsettled / unit.get(r.block))) : 0;
  const pts = [];
  for (const r of runs) if (r.unsettled > 0 && r.ptok && r.fail_unit <= 3 && Math.abs(r.unsettled / unit.get(r.block) - r.fail_unit) < 0.03) pts.push([r.ptok, r.unsettled / r.fail_unit]);
  let fit = null;
  if (new Set(pts.map(p => p[0])).size > 2) {
    let mx = 0, my = 0; for (const [x, y] of pts) { mx += x; my += y; } mx /= pts.length; my /= pts.length;
    let sxx = 0, sxy = 0; for (const [x, y] of pts) { sxx += (x - mx) ** 2; sxy += (x - mx) * (y - my); }
    const a = sxx ? sxy / sxx : 0; fit = { slope: a, intercept: my - a * mx, n: pts.length };
  }
  for (const r of runs) {
    r.fail = r.unsettled > 0 && fit && r.ptok ? Math.max(1, roundHalfEven(r.unsettled / (fit.slope * r.ptok + fit.intercept))) : r.fail_unit;
    r.done = r.error_kind === null;
    r.mid = r.done ? (r.t0 + r.t1) / 2 : null;
    let k = 0; if (r.done) for (const v of Object.values(r.unusable)) k += v;
    r.k = r.done ? k : null;
  }
  return { model: m.model, slug: m.slug, jev: m.jev, undefined_blocks: m.undefined_blocks, runs, fit };
}

export const cellKey = (block, substrate) => `${block} · ${substrate}`;

// The runs of one model that pass the filters. `win` is this facet's own time window [a, b] (seconds) or null; while a
// window is set, runs that ended without a result (no time) are left out, and reported as such.
export function filterRuns(pm, f, win) {
  const out = [];
  for (const r of pm.runs) {
    if (!f.blocks.has(r.block) || !f.substrates.has(r.substrate) || !f.waves.has(r.wave)) continue;
    if (win && !(r.done && r.mid >= win[0] && r.mid <= win[1])) continue;
    out.push(r);
  }
  return out;
}

// One model's cells (block x substrate) from its filtered runs. k = unusable replies, n = answered calls (both exact
// counts); the interval is the Beta(1,1) equal-tailed 95% interval. rule = estimated share of the cell's LLM
// opportunities decided by the default rule: (unusable + estimated failed attempts) / (answered + estimated failed).
export function cellsOf(pm, runs, blocksOrder, label_kinds) {
  const by = new Map();
  for (const r of runs) {
    const key = cellKey(r.block, r.substrate);
    let c = by.get(key);
    if (!c) {
      c = { model: pm.model, key, block: r.block, substrate: r.substrate, runs: 0, runs_done: 0, failed_runs: {}, k: 0, n: 0,
            fail: 0, kinds: {}, length: 0, defined: !(r.block in pm.undefined_blocks) };
      by.set(key, c);
    }
    c.runs++;
    if (!r.done) { c.failed_runs[r.error_kind] = (c.failed_runs[r.error_kind] || 0) + 1; continue; }
    c.runs_done++; c.n += r.calls; c.fail += r.fail; c.length += r.length;
    if (c.defined) { c.k += r.k; for (const [kind, v] of Object.entries(r.unusable)) c.kinds[kind] = (c.kinds[kind] || 0) + v; }
  }
  const cells = [...by.values()];
  for (const c of cells) {
    c.rate = c.defined && c.n ? c.k / c.n : null;
    c.ci = c.defined && c.n ? betaInterval(c.k, c.n) : null;
    c.opps = c.n + c.fail;
    c.rule = c.defined && c.opps ? (c.k + c.fail) / c.opps : null;
    c.kind_list = label_kinds.filter(k => c.kinds[k]).map(k => [k, c.kinds[k]]);
  }
  const bi = b => blocksOrder.indexOf(b);
  cells.sort((a, b) => bi(a.block) - bi(b.block) || (a.substrate < b.substrate ? -1 : a.substrate > b.substrate ? 1 : 0));
  return cells;
}

export function sortCells(cells, how) {
  const s = cells.slice();
  const nul = (v, d) => (v === null ? d : v);
  if (how === "rate-desc") s.sort((a, b) => nul(b.rate, -1) - nul(a.rate, -1));
  else if (how === "rate-asc") s.sort((a, b) => nul(a.rate, 2) - nul(b.rate, 2));
  else if (how === "n-desc") s.sort((a, b) => b.n - a.n);
  return s;
}
