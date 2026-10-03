// experiments/battery/prior_spend.mjs — the spend already recorded in a paid_schelling.mjs --out (battery-wave-launch
// step 1(a), 2026-10-02). One reader for paid_schelling.mjs (prior charges count toward --cap on resume) and
// launch_wave.mjs (the wave's shared cap across its pools). A library: no CLI, no side effects, no backend, no key.
//
// Counted, per LIVE row (a row with `stub_backend` is zero-spend and skipped):
//   actual   = cost                                   (reported spend of a finished cell)
//   charged  = charged_upper_bound + unsettled        (a killed/crashed cell's bound; attempted-but-failed calls)
// from <out>/runs.jsonl AND <out>.charges-fallback.jsonl (paid_schelling writes a row there only when its runs.jsonl
// append failed, so the two files do not overlap; if an operator copies fallback rows into runs.jsonl by hand, they
// are counted twice, which over-counts: the safe direction).
// A line that does not parse is counted in `unparsed` (its spend is unknown); callers decide how to treat it.
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

const num = (v) => { const x = +v; return Number.isFinite(x) && x > 0 ? x : 0; };

export function readSpendFile(path) {
  const t = { actual: 0, charged: 0, liveRows: 0, stubRows: 0, unparsed: 0 };
  if (!existsSync(path)) return t;
  for (const l of readFileSync(path, "utf8").split(/\n/)) {
    if (!l.trim()) continue;
    let r;
    try { r = JSON.parse(l); } catch { t.unparsed++; continue; }
    if (!r || typeof r !== "object") { t.unparsed++; continue; }
    if (r.stub_backend) { t.stubRows++; continue; }
    t.liveRows++;
    t.actual += num(r.cost);
    t.charged += num(r.charged_upper_bound) + num(r.unsettled);
  }
  return t;
}

export const fallbackPathOf = (outDir) => `${resolve(outDir)}.charges-fallback.jsonl`;

// -> { runs, fallback, actual, charged, total, unparsed } for one --out directory.
export function priorSpend(outDir) {
  const runs = readSpendFile(resolve(outDir, "runs.jsonl"));
  const fallback = readSpendFile(fallbackPathOf(outDir));
  const actual = runs.actual + fallback.actual, charged = runs.charged + fallback.charged;
  return { runs, fallback, actual, charged, total: actual + charged, unparsed: runs.unparsed + fallback.unparsed };
}

export const fmtSpend = (p) => `actual $${p.actual.toFixed(4)} + charged upper bounds + unsettled $${p.charged.toFixed(4)} `
  + `= $${p.total.toFixed(4)} (runs.jsonl ${p.runs.liveRows} live row(s); charges-fallback ${p.fallback.liveRows} row(s)`
  + `${p.unparsed ? `; ${p.unparsed} UNPARSEABLE line(s): spend unknown` : ""})`;
