#!/usr/bin/env node
// No-dependency check of the analytics data path (runs in CI with plain Node):
//   1. lib/stats.js against values frozen from numpy 2.5.4 and scipy 1.18.1 (2026-10-30). Tolerance 1e-4: scipy's
//      Wilson interval uses z = 1.959964, the page z = 1.96.
//   2. lib/load.js's path rule refuses escapes.
//   3. every fixture file matches fixtures/index.json (sha256 and size), and the index lists every fixture file.
//   4. the vendored D3 is byte-identical to viz/vendor's copy.
// Usage: node analytics/tests/check_data.mjs
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as S from "../lib/stats.js";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const fails = [];
let checks = 0;
const ok = (cond, msg) => { checks++; if (!cond) fails.push(msg); };
const near = (a, b, msg) => ok(a !== null && Math.abs(a - b) < 1e-4, `${msg}: ${a} vs ${b}`);

const REF = {
  xs: [0.71, 0.66, 0.74, 0.69, 0.72, 0.68, 0.75],
  quantile: { 0.1: 0.672, 0.25: 0.685, 0.5: 0.71, 0.75: 0.73, 0.9: 0.744 },
  mean: 0.7071428571428572, sd: 0.03251373336211725, ci: [0.6770726690809565, 0.7372130452047578],
  wilson: { "0/4": [0.0, 0.4898908364545973], "3/10": [0.10779126740630102, 0.6032218525388546],
    "4/4": [0.5101091635454027, 1.0], "7/16": [0.23098652405492354, 0.6682144360118811] },
};
for (const [p, v] of Object.entries(REF.quantile)) near(S.quantile(REF.xs, Number(p)), v, `quantile ${p}`);
near(S.mean(REF.xs), REF.mean, "mean");
near(S.sd(REF.xs), REF.sd, "sd");
const ci = S.meanCI(REF.xs);
near(ci.lo, REF.ci[0], "meanCI low");
near(ci.hi, REF.ci[1], "meanCI high");
for (const [kn, [lo, hi]] of Object.entries(REF.wilson)) {
  const [k, n] = kn.split("/").map(Number);
  const w = S.wilson(k, n);
  near(w.lo, lo, `wilson ${kn} low`);
  near(w.hi, hi, `wilson ${kn} high`);
}
near(S.t975(1), 12.706205, "t975 df=1");
near(S.t975(3), 3.182446, "t975 df=3");
near(S.t975(100), 1.983972, "t975 df=100");
near(S.t975(1000), 1.962339, "t975 df=1000 (Cornish-Fisher)");
const w = S.welch(REF.xs, [0.62, 0.65, 0.60, 0.66, 0.63]);   // scipy: df 9.9623, (0.038851, 0.111434) at fractional df
near(w.df, 9.962253133935954, "welch df");
near(w.diff, 0.07514285714285718, "welch difference");
near(w.lo, 0.038316188564845435, "welch low (df rounded down to 9)");
near(w.hi, 0.11196952572086892, "welch high (df rounded down to 9)");
ok(w.lo <= 0.0388513497884635 && w.hi >= 0.11143436449725086, "welch never narrower than scipy's fractional-df interval");
ok(S.welch([1], [2, 3]).lo === null && S.welch([1, 1], [2, 2]).lo === null, "welch: null interval below two values or with no spread");
ok(S.meanCI([1]).lo === null && S.meanCI([]).mean === null, "intervals are null, not zero-width, below two values");
ok(S.wilson(0, 0).p === null, "wilson with n = 0 is null");
ok(S.quantile([3, null, NaN, 1], 0.5) === 2, "non-finite values are skipped");
const rm = S.runningMean([1, 2, 3]);
ok(rm.length === 3 && rm[2].mean === 2 && rm[0].lo === null, "running mean");
const band = S.bandByTick([{ t: [0, 1, 2], y: [1, 2, 3] }, { t: [0, 1], y: [3, 4] }], [0.5]);
ok(JSON.stringify(band.map((b) => [b.t, b.n, b["q0.5"]])) === JSON.stringify([[0, 2, 2], [1, 2, 3], [2, 1, 3]]),
  "band by tick uses only the runs that sampled each tick");
ok(JSON.stringify(band.map((b) => b.mean)) === JSON.stringify([2, 3, 3]), "band by tick gives each tick's mean over the runs that sampled it");
ok(S.runStatistic([0, 1, 2, 3], [5, 6, null, 8], "final").value === 8, "final value");
ok(S.runStatistic([0, 1, 2, 3], [5, 6, 7, 8], "window", 2).value === 7.5, "window mean from the warm-up's end");

// 2. the path rule (load.js reads `location` only inside its classes, so importing it in Node is safe)
const { SAFE_REL } = await import("../lib/load.js");
for (const bad of ["../x", "/etc/x", "a/../b", "a/./b", "a//b", "", ".", "a\\b", "runs/r1/.."]) ok(!SAFE_REL.test(bad), `path refused: ${bad}`);
for (const good of ["manifest.json", "runs/r01/model.table.json", "a-b_c.d"]) ok(SAFE_REL.test(good), `path allowed: ${good}`);

// 3. fixtures against their index
const FIX = path.join(ROOT, "fixtures");
const index = JSON.parse(fs.readFileSync(path.join(FIX, "index.json"), "utf8"));
const listed = new Set();
for (const f of index.files) {
  listed.add(f.path);
  const b = fs.readFileSync(path.join(FIX, f.path));
  ok(b.length === f.bytes && crypto.createHash("sha256").update(b).digest("hex") === f.sha256, `fixture differs from its index: ${f.path}`);
}
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]);
for (const p of walk(FIX)) {
  const rel = path.relative(FIX, p).split(path.sep).join("/");
  if (rel !== "index.json") ok(listed.has(rel), `fixture not in the index: ${rel}`);
}

// 3b. the hub's example link to the families page names settings that exist in the fixture
const hub = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const sweep = JSON.parse(fs.readFileSync(path.join(FIX, "schelling-sweep/manifest.json"), "utf8"));
const linked = [...hub.matchAll(/manifest\.json%7C([0-9a-f]{16})/g)].map((m) => m[1]);
ok(linked.length >= 2 && linked.every((id) => sweep.configs.some((c) => c.config_id === id)), `hub family link names unknown settings: ${linked}`);

// 4. vendored D3
const sha = (p) => crypto.createHash("sha256").update(fs.readFileSync(p)).digest("hex");
ok(sha(path.join(ROOT, "vendor/d3.v7.min.js")) === sha(path.resolve(ROOT, "../viz/vendor/d3.v7.min.js")),
  "analytics/vendor/d3.v7.min.js differs from viz/vendor/d3.v7.min.js");

console.log(JSON.stringify({ verdict: fails.length ? "FAIL" : "PASS", checks, failures: fails }, null, 1));
process.exit(fails.length ? 1 : 0);
