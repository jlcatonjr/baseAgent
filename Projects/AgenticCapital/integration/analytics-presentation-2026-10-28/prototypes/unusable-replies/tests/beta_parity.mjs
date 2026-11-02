#!/usr/bin/env node
// Parity: (1) js/beta.js against scipy.stats.beta.ppf frozen in tests/fixtures/scipy_beta_ppf.json (made by
// tests/make_beta_fixture.py), to 1e-6 relative (1e-12 absolute at 0); (2) the estimated failed attempts of
// js/cells.js, which runs per model, against the failure explorer's own js/estimate.js on the same rows (exact).
// Usage: node tests/beta_parity.mjs   (exit 1 on any mismatch)
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { betaPpf, betaInterval } from "../js/beta.js";
import { prepareModel } from "../js/cells.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const fx = JSON.parse(fs.readFileSync(path.join(ROOT, "tests/fixtures/scipy_beta_ppf.json"), "utf8"));
const bad = [];
let worst = 0;
const close = (js, ref, where) => {
  const e = Math.abs(js - ref), rel = ref === 0 ? e : e / Math.abs(ref);
  worst = Math.max(worst, ref === 0 ? 0 : rel);
  if (!(ref === 0 ? e <= 1e-12 : rel <= 1e-6)) bad.push(`${where}: js ${js} vs scipy ${ref} (rel ${rel.toExponential(2)})`);
};
for (const { k, n, lo_hi } of fx.intervals) { const [lo, hi] = betaInterval(k, n); close(lo, lo_hi[0], `interval k=${k} n=${n} lo`); close(hi, lo_hi[1], `interval k=${k} n=${n} hi`); }
for (const { p, a, b, x } of fx.ppf) close(betaPpf(p, a, b), x, `ppf p=${p} a=${a} b=${b}`);

// (2) failed-attempt estimate, model by model, against the failure explorer's estimate.js (read-only import).
const EX = path.resolve(ROOT, "../../../failure-explorer-2026-10-11");
const { buildCells } = await import(pathToFileURL(path.join(EX, "js/estimate.js")).href);
const D = JSON.parse(fs.readFileSync(path.join(ROOT, "data/runs.json"), "utf8"));
const orig = fs.readFileSync(path.join(EX, "data/battery_cells.jsonl"), "utf8").split("\n").filter(Boolean).map(l => JSON.parse(l));
const ref = buildCells(orig).rows;
const refKey = r => JSON.stringify([r.wave, r.part, r.block, r.line, r.model]);
const refMap = new Map(ref.map(r => [refKey(r), r]));
let compared = 0;
for (const m of D.models) {
  const pm = prepareModel(m, D.fields);
  for (const r of pm.runs) {
    const o = refMap.get(refKey({ ...r, model: m.model }));
    if (!o) { bad.push(`no explorer row for ${m.model} ${r.wave} ${r.block} line ${r.line}`); continue; }
    compared++;
    if (o.fail !== r.fail) bad.push(`${m.model} ${r.block} line ${r.line}: fail ${r.fail} vs explorer ${o.fail}`);
    if (r.done && o.unusable !== r.k) bad.push(`${m.model} ${r.block} line ${r.line}: unusable ${r.k} vs explorer ${o.unusable}`);
  }
}
if (compared !== orig.length) bad.push(`compared ${compared} runs, the explorer has ${orig.length}`);
console.log(`${bad.length ? "FAIL" : "PASS"}: ${fx.intervals.length} intervals + ${fx.ppf.length} ppf points vs scipy ${fx.scipy} (worst rel ${worst.toExponential(2)}); ${compared} runs' failed-attempt estimates vs the failure explorer; ${bad.length} mismatches`);
for (const b of bad.slice(0, 30)) console.log("  " + b);
process.exit(bad.length ? 1 : 0);
