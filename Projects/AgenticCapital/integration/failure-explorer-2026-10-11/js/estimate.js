// estimate.js: battery cell rows from data/battery_cells.jsonl, with the estimated failed attempts per cell
// (ported from the retired scipy build; see tests/fixtures/scipy_expected.json.gz). Imports stats.js only.
import { roundHalfEven, roundTo } from "./stats.js";

export const BIN_S = 600;

export function errorKind(e) {
  if (!e) return "none";
  e = String(e);
  if (e.includes("SIGINT")) return "operator-SIGINT";
  if (e.includes("SIGTERM")) return "operator-SIGTERM";
  if (e.includes("watchdog")) return "cell-watchdog-3600s";
  if (e.includes("exit")) return "cell-exit-1";
  return "other";
}

// cells: extracted rows (file order). Returns { rows, units, fits, receipts } where receipts is the
// (wave, model, block, provider, bin) -> [calls, length, error] map over error-free rows.
export function buildCells(cells) {
  const rows = [], receipts = new Map();
  for (const c of cells) {
    const calls = c.llm_calls || 0, rel = c.reliability;
    const prov = new Map(); let fin = c.finish_reason_counts || {};
    for (const [p, bins] of Object.entries(c.hist || {})) {
      let tot = 0;
      for (const [b, [n, ln, er]] of Object.entries(bins)) {
        tot += n;
        if (!c.error) {
          const key = JSON.stringify([c.wave, c.model, c.block, p, b === "null" ? null : +b]);
          const a = receipts.get(key) || [0, 0, 0]; a[0] += n; a[1] += ln; a[2] += er; receipts.set(key, a);
        }
      }
      prov.set(p, tot);
    }
    let top = null, topN = -1, sumN = 0;
    for (const [p, n] of prov) { sumN += n; if (n > topN) { top = p; topN = n; } }
    const labels = {}; for (const [k, v] of Object.entries(c.failure_label_counts || {})) if (v) labels[k] = v;
    rows.push({
      ptok: c.prompt_tokens_mean, src: "battery", wave: c.wave, part: c.part, block: c.block,
      seam: c.seam || c.block.split("-")[0], regime: c.prompt_regime || c.block.split("-")[1], substrate: c.substrate,
      kind: c.substrate_kind || "", model: c.model, seed: c.seed, err: errorKind(c.error), line: c.line, calls,
      unsettled: c.unsettled || 0, unusable: rel != null && calls ? roundHalfEven(calls * (1 - rel)) : 0, labels,
      length: fin.length || 0, fin_error: fin.error || 0, t0: c.t0, t1: c.t1,
      prov: top, prov_share: sumN ? roundTo(topN / sumN, 3) : null, provmix: Object.fromEntries(prov),
    });
  }
  // failed attempts: unsettled / one call's reservation. Unit = smallest positive unsettled per (model, block).
  const units = new Map(), uk = r => r.model + "|" + r.block;
  for (const r of rows) if (r.unsettled > 0) units.set(uk(r), Math.min(units.has(uk(r)) ? units.get(uk(r)) : Infinity, r.unsettled));
  for (const r of rows) r.fail_unit = r.unsettled > 0 ? Math.max(1, roundHalfEven(r.unsettled / units.get(uk(r)))) : 0;
  // Primary estimate: per-model linear fit of one call's reservation on the cell's mean prompt tokens, calibrated on
  // cells whose unsettled is within 0.03 of 1-3 units.
  const fits = {};
  for (const m of new Set(rows.map(r => r.model))) {
    const pts = rows.filter(r => r.model === m && r.unsettled > 0 && r.ptok && r.fail_unit <= 3 && Math.abs(r.unsettled / units.get(uk(r)) - r.fail_unit) < 0.03)
      .map(r => [r.ptok, r.unsettled / r.fail_unit]);
    if (new Set(pts.map(p => p[0])).size > 2) {
      const n = pts.length; let mx = 0, my = 0; for (const [x, y] of pts) { mx += x; my += y; } mx /= n; my /= n;
      let sxx = 0, sxy = 0; for (const [x, y] of pts) { sxx += (x - mx) ** 2; sxy += (x - mx) * (y - my); }
      const a = sxx ? sxy / sxx : 0; fits[m] = { slope: a, intercept: my - a * mx, n };
    }
  }
  for (const r of rows) {
    const f = fits[r.model];
    r.fail = r.unsettled > 0 && f && r.ptok ? Math.max(1, roundHalfEven(r.unsettled / (f.slope * r.ptok + f.intercept))) : r.fail_unit;
  }
  // repeat completions of the same cell (identical results, reruns across resumes)
  const seen = new Map(), last = new Map(), ck = r => JSON.stringify([r.wave, r.part, r.block, r.substrate, r.model, r.seed]);
  for (const r of rows) { if (r.err === "none") { seen.set(ck(r), (seen.get(ck(r)) || 0) + 1); r.run_ix = seen.get(ck(r)); last.set(ck(r), r); } else r.run_ix = 0; }
  for (const r of rows) r.final = false;
  for (const r of last.values()) r.final = true;
  return { rows, units: Object.fromEntries(units), fits, receipts };
}

export const midBin = r => (r.t0 ? Math.floor(Math.floor((r.t0 + r.t1) / 2) / BIN_S) * BIN_S : null);
