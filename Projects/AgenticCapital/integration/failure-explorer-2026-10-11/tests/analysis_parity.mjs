#!/usr/bin/env node
// Parity: js/analysis.js on data/* against the frozen outputs of the scipy build (tests/fixtures/scipy_expected.json.gz).
// Counts and labels must match exactly; floats to 1e-9 relative; χ² to the reference's 3-decimal rounding;
// p-values to 1e-6 relative where p > 1e-15, else |Δ log10 p| < 1e-3, or both below 1e-300.
// Keys the reference has must exist in the JS output; extra JS keys (log10p) are allowed.
// Usage: node tests/analysis_parity.mjs   (exit 1 on any mismatch)
import fs from "node:fs";
import zlib from "node:zlib";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "../js/analysis.js";
import { log10chi2sf } from "../js/stats.js";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const index = JSON.parse(fs.readFileSync(path.join(ROOT, "index.json"), "utf8"));
const src = {};
for (const d of index.datasets) {
  const text = fs.readFileSync(path.join(ROOT, d.file), "utf8");
  src[d.id] = d.file.endsWith(".jsonl") ? text.split("\n").filter(Boolean).map(l => JSON.parse(l)) : JSON.parse(text);
}
const fx = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(ROOT, "tests/fixtures/scipy_expected.json.gz"))).toString());
const ref = fx.data, js = build(src, index);

const bad = [];
const P_KEYS = new Set(["p", "p_holm"]);
function close(key, a, b) {
  if (a === b) return true;
  if (typeof a !== "number" || typeof b !== "number") return false;
  if (P_KEYS.has(key)) {
    if (a > 1e-15 && b > 1e-15) return Math.abs(a - b) <= 1e-6 * Math.max(a, b);
    if (a < 1e-300 && b < 1e-300) return true;
    if (a > 0 && b > 0) return Math.abs(Math.log10(a) - Math.log10(b)) < 1e-3;
    return false;
  }
  if (key === "chi2") return Math.abs(a - b) <= 0.0011 + 1e-9 * Math.abs(b);
  return Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
}
function cmp(pathStr, r, j, key = "") {
  if (bad.length > 60) return;
  if (r === null || typeof r !== "object") { if (!close(key, j, r)) bad.push(`${pathStr}: js ${JSON.stringify(j)} vs scipy ${JSON.stringify(r)}`); return; }
  if (Array.isArray(r)) {
    if (!Array.isArray(j) || j.length !== r.length) { bad.push(`${pathStr}: length js ${j && j.length} vs scipy ${r.length}`); return; }
    r.forEach((x, i) => cmp(`${pathStr}[${i}]`, x, j[i], key)); return;
  }
  if (!j || typeof j !== "object") { bad.push(`${pathStr}: missing in js`); return; }
  for (const k of Object.keys(r)) {
    if (!(k in j)) { bad.push(`${pathStr}.${k}: missing in js`); continue; }
    cmp(`${pathStr}.${k}`, r[k], j[k], k);
  }
}
const sortBy = (a, f) => [...a].sort((x, y) => (f(x) < f(y) ? -1 : f(x) > f(y) ? 1 : 0));
// Python stores tests for tails below 1e-300 as 0.0; a JS p that underflows is also 0 (handled in close()).
cmp("tests", ref.tests, js.tests);
cmp("battery", ref.battery, js.battery);
const rk = r => JSON.stringify([r.wave, r.model, r.block, r.provider, String(r.t)]);
cmp("receipts", sortBy(ref.receipts, rk), sortBy(js.receipts, rk));
cmp("battery_v1", ref.battery_v1, js.battery_v1);
cmp("pilot", ref.pilot, js.pilot);
cmp("screens", ref.screens, js.screens);
cmp("screen_notes", ref.screen_notes, js.screen_notes);
cmp("probe", ref.probe, js.probe);
for (const k of ["failure_units", "failure_fits", "failure_estimate_sensitivity", "cells_planned", "cells_with_completed_row", "bin_seconds"])
  cmp(`provenance.${k}`, ref.provenance[k], js.provenance[k], k);
cmp("profiles", ref.profiles, js.profiles); cmp("waves", ref.waves, js.waves); cmp("percell", ref.percell, js.percell);

const nTests = Object.values(ref.tests).reduce((s, v) => s + (Array.isArray(v) ? v.length : Object.keys(v || {}).length), 0);
console.log(`${bad.length ? "FAIL" : "PASS"}: parity of js/analysis.js with the scipy reference (scipy ${fx.scipy}, frozen at ${String(fx.repo_head).slice(0, 10)}); ` +
  `${ref.battery.length} battery rows, ${ref.receipts.length} receipt groups, ${nTests} test entries; ${bad.length} mismatches`);
for (const b of bad.slice(0, 40)) console.log("  " + b);
process.exit(bad.length ? 1 : 0);
