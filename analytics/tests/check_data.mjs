#!/usr/bin/env node
// No-dependency check of the analytics data path (runs in CI with plain Node):
//   1. lib/stats.js against values frozen from numpy 2.5.4 and scipy 1.18.1 (2026-10-30). Tolerance 1e-4: scipy's
//      Wilson interval uses z = 1.959964, the page z = 1.96.
//   2. lib/load.js's path rule refuses escapes.
//   3. every fixture file matches fixtures/index.json (sha256 and size), and the index lists every fixture file.
//   4. the vendored D3 is byte-identical to viz/vendor's copy.
//   5. lib/xaxis.js: pairing by sample index, log drops, interpolation, and the band at a common x.
// Usage: node analytics/tests/check_data.mjs
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as S from "../lib/stats.js";
import * as X from "../lib/xaxis.js";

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

// 5. a chosen x-axis (lib/xaxis.js)
{
  // the log-scale caption, word for word as the pages printed it before it gained a no-band form (FU3, 2026-11-03)
  for (const avg of ["mean", "median"])
    ok(X.sameOnEveryScale(avg) === `The ${avg} and band are computed the same way on every scale; the scale changes only how they are drawn.`,
      `sameOnEveryScale(${avg}) is unchanged`);
  ok(S.finite(0) && S.finite(-1.5) && ![null, undefined, NaN, Infinity, -Infinity, "1"].some(S.finite), "finite: numbers only, not null, NaN, ±Infinity or strings");
  const pp = X.pairPoints([0, 1, 2, 3], [0, 2, null, 5], [1, -1, 3, 4], { logX: true, logY: true });
  ok(JSON.stringify(pp.pts) === JSON.stringify([[5, 4, 3, 3]]) && pp.dropped.missing === 1 && pp.dropped.nonPositiveX === 1 &&
    pp.dropped.nonPositiveY === 1, `pairPoints drops and counts by reason: ${JSON.stringify(pp)}`);
  ok(pp.all.length === 3 && pp.yCount === 4, "pairPoints keeps every finite pair for the statistics, whatever the scale");
  ok(X.pairPoints([0, 1, 2], [1, 2], [1, 2, 3]).pts.length === 2, "pairPoints pairs by sample index up to the shortest column");
  ok(X.direction([1, 1, 2]) === "up" && X.direction([3, null, 2, 2]) === "down" && X.direction([5, 5]) === "flat" && X.direction([1, 3, 2]) === null,
    "direction: up, down, flat, or rises and falls (null)");
  const lin = [[0, 0, 0, 0], [10, 10, 1, 1]];
  ok(X.interpolate(lin, 5) === 5 && X.interpolate(lin, -1) === null && X.interpolate(lin, 11) === null, "interpolate inside and outside");
  ok(X.interpolate([[0, 1, 0, 0], [1, 2, 1, 1], [1, 5, 2, 2], [2, 6, 3, 3]], 1) === 5, "interpolate at a level x takes its last sample");
  ok(X.interpolate([[0, 0, 0, 0], [10, 10, 3, 3]], 5) === null && X.interpolate([[0, 0, 0, 0], [10, 10, 3, 3]], 10) === 10,
    "interpolate leaves a gap blank (no value invented between samples that aren't neighbours), but gives the samples themselves");
  const g = X.grid(0, 3, 4);
  ok(JSON.stringify(g) === "[0,1,2,3]", `linear grid: ${g}`);
  const lg = X.grid(1, 100, 3, true), lz = X.grid(0, 2, 3, true);
  ok(lg[0] === 1 && Math.abs(lg[1] - 10) < 1e-12 && lg[2] === 100 && JSON.stringify(lz) === "[0,1,2]",
    `log-spaced grid, linear from 0: ${lg} ${lz}`);
  // two runs with x a running total: the band is over the x-range both cover, and every row has both runs
  const r1 = X.pairPoints([0, 1, 2], [0, 2, 4], [0, 2, 4]), r2 = X.pairPoints([0, 1, 2], [1, 2, 3], [10, 20, 30]);
  const b = X.bandAtX([r1, r2], [0.5], { gridN: 3 });
  ok(b.mode === "grid" && JSON.stringify(b.range) === "[1,3]" && b.N === 2 && b.blank === 0 && b.start === r2 && b.end === r2,
    `band range is the shared x-range, and names the runs that set it: ${JSON.stringify({ ...b, start: null, end: null })}`);
  ok(JSON.stringify(b.rows.map((r) => [r.t, r.n, r.mean])) === JSON.stringify([[1, 2, 5.5], [2, 2, 11], [3, 2, 16.5]]),
    `band at a common x: ${JSON.stringify(b.rows)}`);
  ok(b.rows.every((r) => r["q0.5"] === r.mean), "the median of two runs is their mean");
  // a caller's own mean (the DGA viewer's geometric mean for prices, viz/xaxis.mjs) replaces the mean, nothing else
  const gb = X.bandAtX([r1, r2], [0.5], { gridN: 3, mean: (ys) => Math.exp(ys.reduce((a, y) => a + Math.log(y), 0) / ys.length) });
  ok(Math.abs(gb.rows[1].mean - Math.sqrt(40)) < 1e-12 && gb.rows.every((r, i) => r["q0.5"] === b.rows[i]["q0.5"] && r.n === b.rows[i].n),
    `a given mean is used, and the band is unchanged: ${JSON.stringify(gb.rows)}`);
  // the default count is every value, as before; a given count sets n (a geometric mean counts values above zero), and
  // a row whose mean leaves out every value is blank and counted apart from a gap (noMean)
  ok(JSON.stringify(X.bandAtX([r1, r2], [0.5], { gridN: 3, count: (ys) => ys.length })) === JSON.stringify(b) && b.noMean === 0,
    "the default count is every value at the x");
  const z1 = X.pairPoints([0, 1, 2], [0, 1, 2], [0, 0, 4]), z2 = X.pairPoints([0, 1, 2], [0, 1, 2], [0, 2, 4]);
  const pos = (ys) => ys.filter((y) => y > 0);
  const zc = X.bandAtX([z1, z2], [0.5], { gridN: 3, count: (ys) => pos(ys).length,
    mean: (ys) => (pos(ys).length ? Math.exp(pos(ys).reduce((a, y) => a + Math.log(y), 0) / pos(ys).length) : null) });
  ok(JSON.stringify(zc.rows.map((r) => [r.n, r.mean, r["q0.5"]])) === "[[0,null,null],[1,2,1],[2,4,4]]" && zc.blank === 1 && zc.noMean === 1,
    `a given count sets n; a row with no mean is blank and counted: ${JSON.stringify(zc.rows)}`);
  // the same runs on log axes: the same numbers (the scale changes only the drawing)
  const logged = X.bandAtX([X.pairPoints([0, 1, 2], [0, 2, 4], [0, 2, 4], { logX: true, logY: true }), X.pairPoints([0, 1, 2], [1, 2, 3], [10, 20, 30], { logX: true, logY: true })], [0.5], { gridN: 3 });
  ok(JSON.stringify(logged.rows) === JSON.stringify(b.rows), "the band doesn't depend on the scale");
  // an x that only falls (a stock drawn down) has a band too
  const down = X.bandAtX([X.pairPoints([0, 1, 2], [4, 2, 0], [4, 2, 0]), X.pairPoints([0, 1, 2], [3, 2, 1], [30, 20, 10])], [0.5], { gridN: 3 });
  ok(down.mode === "grid" && JSON.stringify(down.rows.map((r) => [r.t, r.mean])) === JSON.stringify([[1, 5.5], [2, 11], [3, 16.5]]), `band when x only falls: ${JSON.stringify(down.rows)}`);
  const up = X.bandAtX([r1, X.pairPoints([0, 1, 2], [1, 3, 2], [1, 2, 3])], [0.5]);
  ok(up.mode === "none" && up.reason === "rises and falls" && up.k === 1 && !up.rows.length, "no band when x rises and falls within a run, and how many");
  ok(X.bandAtX([r1, X.pairPoints([0, 1], [10, 11], [1, 2])], [0.5]).reason === "no shared range", "no band when runs share no x-range");
  ok(X.bandAtX([X.pairPoints([0, 1], [5, 5], [1, 2]), X.pairPoints([0, 1], [5, 5], [3, 4])], [0.5]).reason === "does not change", "no band when x is constant in every run");
  // x falls only where y <= 0: on log y those samples aren't drawn, but x still rises and falls, so still no band
  const dip = X.pairPoints([0, 1, 2, 3], [1, 3, 2, 4], [1, 2, -1, 3], { logY: true });
  ok(dip.pts.length === 3 && dip.pts.every((q, i) => !i || q[0] >= dip.pts[i - 1][0]) && dip.xDir === null && X.bandAtX([dip, r1], [0.5]).reason === "rises and falls",
    "whether x rises and falls is judged before the log drops");
  // a run with values but no x (its x column missing) is refused, not silently left out
  const noX = X.bandAtX([r1, X.pairPoints([0, 1, 2], [], [1, 2, 3])], [0.5]);
  ok(noX.mode === "none" && noX.reason === "no x" && noX.k === 1, `a run with no x is refused: ${JSON.stringify(noX)}`);
  // a gap in one run's y: rows inside it are blank (n < N), never bridged
  const gap = X.bandAtX([X.pairPoints([0, 1, 2, 3], [0, 1, 2, 3], [0, null, null, 3]), X.pairPoints([0, 1, 2, 3], [0, 1, 2, 3], [0, 1, 2, 3])], [0.5], { gridN: 4 });
  ok(gap.mode === "grid" && gap.blank === 2 && gap.rows[1].n === 1 && gap.rows[1].mean === null && gap.rows[3].mean === 3,
    `a gap leaves the band blank there: ${JSON.stringify(gap.rows)}`);
  ok(X.scaleOf("loglog").logX && X.scaleOf("loglog").logY && !X.scaleOf("nonsense").logX && X.scaleOf(null).value === "linear", "scaleOf");
  ok(X.logNote({ x: 2, y: 1, band: 3 }, "level", "change") === "2 samples with level at zero or below and 1 sample with change at zero or below aren't drawn: a log axis can't show them. The band is left blank at 3 points where its lower edge is zero or below."
    && X.logNote({}, "a", "b") === "", "logNote");
  ok(X.xReason({ reason: "rises and falls", k: 9 }, "segregation", 16).startsWith("segregation rises and falls within 9 of the 16 runs"), "xReason counts the runs");
  // a declared clock (FU4): the running total of a count per tick; a missing sample counts as 0
  ok(JSON.stringify(X.runningTotal([0, 2, null, 3, NaN, 1])) === "[0,2,2,5,5,6]" && JSON.stringify(X.runningTotal([])) === "[]", "runningTotal: nulls count as 0");
  const reps = [{ name: "trades", level: "model", unit: "units", cumulative: true }, { name: "price", level: "model", unit: null },
    { name: "held", level: "agent", unit: null, cumulative: true }];
  ok(JSON.stringify(X.xChoices(reps, 1)) === '[{"value":"cumulative trades","text":"cumulative trades (units)","clock":"trades"},{"value":"trades","text":"trades (units)"},{"value":"price","text":"price"}]',
    `xChoices: the clock first, then the model-level reporters; none for an agent-level one: ${JSON.stringify(X.xChoices(reps, 1))}`);
  const sparse = X.xChoices(reps, 5), none = X.xChoices(reps, undefined), periods = X.xChoices(reps, 3, { timeWord: "period" });
  ok(sparse[0].disabled && sparse[0].value === "cumulative trades" && sparse[0].text === "cumulative trades (unavailable)"
    && sparse[0].why.includes("every 5 ticks") && sparse[0].why.endsWith("rerun with every tick sampled (every = 1) to use it") && none[0].disabled
    && none[0].why.includes("don't record how often") && periods[0].why.includes("every 3 periods") && periods[0].why.includes("every period sampled") && JSON.stringify(X.xChoices(reps, 5, { units: false }).map((c) => c.text).slice(1)) === '["trades","price"]',
    `xChoices: a clock for runs not sampled every tick is listed, disabled, with the reason: ${JSON.stringify(sparse[0])}`);
  ok(X.xChoices([{ name: "trades", level: "model", cumulative: true }, { name: "cumulative trades", level: "model" }], 1).filter((c) => c.value === "cumulative trades").length === 1,
    "xChoices: a reporter already named like the clock keeps the name");
  const both = X.commonChoices([X.xChoices(reps, 1), X.xChoices(reps, 2)]), only = X.commonChoices([X.xChoices(reps, 1), X.xChoices(reps.slice(1), 1)]);
  ok(both[0].disabled && both.length === 3 && !only.some((c) => c.value === "cumulative trades") && only.length === 1,
    "commonChoices: the choices every list offers; disabled when any list disables it");
  const named = X.commonChoices([X.xChoices(reps, 1), X.xChoices([{ name: "cumulative trades", level: "model" }, ...reps.slice(1)], 1)]);
  ok(!named.some((c) => c.value === "cumulative trades"), "commonChoices: a clock never matches a reporter only named like it");
  ok(X.clockRefused(sparse, "cumulative trades") === `"cumulative trades" isn't offered as the x-axis: ${sparse[0].why}` && X.clockRefused(sparse, "price") === null
    && X.clockRefused(X.xChoices(reps, 1), "cumulative trades") === null, "clockRefused: only for a disabled clock");
  const tab = { columns: ["t", "trades", "price"], rows: [[0, 0, 1], [1, 2, 2], [2, null, 3], [3, 1, 4]], every: 1 };
  ok(JSON.stringify(X.xColumn(tab, "cumulative trades")) === "[0,2,2,3]" && JSON.stringify(X.xColumn(tab, "price")) === "[1,2,3,4]"
    && X.xColumn({ ...tab, every: 2 }, "cumulative trades") === null && X.xColumn(tab, "cumulative price2") === null
    && JSON.stringify(X.xColumn({ ...tab, columns: ["t", "trades", "cumulative trades"] }, "cumulative trades")) === "[1,2,3,4]",
    "xColumn: a clock's running total, only for a table sampled every tick; a column of that name is used as it is");
  const gappy = { ...tab, rows: [[0, null, 1], ...tab.rows.slice(1), [4, NaN, 5]] };
  ok(X.clockCover(tab, "cumulative trades").missing === 1 && X.clockCover(gappy, "cumulative trades").missing === 2 && X.clockCover(tab, "price") === null && X.clockCover(tab, "") === null
    && X.clockCover({ ...tab, columns: ["t", "trades", "cumulative trades"] }, "cumulative trades") === null && X.clockCover({ ...gappy, every: 2 }, "cumulative trades") === null,
    "clockCover: missing or non-finite counts after t = 0, only for a computed clock on a table sampled every tick");
  // a table that starts late or skips ticks (gap A)
  const miss = (ts, col = ts.map(() => 1)) => X.missingCounts(ts, col);
  ok(miss([0, 1, 2]) === 0 && miss([1, 2, 3]) === 0 && miss([5, 6, 7]) === 0 && miss([0, 1, 3, 4]) === 1 && miss([5, 8]) === 2 && miss([]) === 0,
    "missingCounts: times skipped between rows count; times before the first row aren't samples passed over");
  ok(miss([0, 1, 2], [null, 1, 1]) === 0 && miss([0, 1, 2], [0, null, 1]) === 1 && miss([1, 2], [null, 1]) === 1 && miss([0, 1, 1, 2]) === 0 && miss([3, 2, 4]) === 0,
    "missingCounts: a null counts except at t = 0; times that repeat or fall add nothing");
  const cover = (...rows) => X.clockCover({ ...tab, rows }, "cumulative trades");
  ok(cover([0, 1, 1]).late === null && cover([1, 1, 1]).late === null && cover([5, 1, 1], [6, 1, 2]).late === 5 && cover().late === null, "clockCover: a late first row is after t = 1");
  // a trace's clock (gap B): frames read as a table
  const frames = [{ t: 0, scalars: { price: 1 } }, { t: 1, scalars: { trades: 2, price: 2 } }, { t: 2, scalars: { price: 3 } }, { t: 3, scalars: { trades: 1, price: NaN } }];
  const ft = X.traceTable(frames, 1), reps2 = [{ name: "trades", level: "model", unit: null, cumulative: true }, { name: "other", level: "model", unit: null, cumulative: true }];
  ok(JSON.stringify(X.xColumn(ft, "cumulative trades")) === "[0,2,2,3]" && JSON.stringify(X.xColumn(ft, "price")) === "[1,2,3,null]", "traceTable: a clock's running total and a scalar, from frames");
  ok(X.xColumn(X.traceTable([{ t: 0, scalars: { price: 1 } }], 1), "cumulative trades") === null && X.xColumn(X.traceTable(frames, 2), "cumulative trades") === null && X.xColumn(X.traceTable(frames), "cumulative trades") === null,
    "traceTable: no clock for a run lacking the scalar, not a false zero, or for frames not every tick, or a lone trace");
  ok(X.clockCover(ft, "cumulative trades").missing === 1, "traceTable: a clock's missing samples, t = 0 aside");
  const tc = X.traceChoices(["price", "trades"], reps2, 1);
  ok(tc.length === 3 && tc[0].value === "cumulative trades" && tc[0].clock === "trades" && tc[1] === "price" && tc[2] === "trades", "traceChoices: only clocks on the traces' scalars, first");
  ok(X.traceChoices(["trades"], reps2, 2)[0].disabled && X.traceChoices(["price"], reps2, 1).length === 1, "traceChoices: disabled when not every tick; none without its scalar");
  const CT = "cumulative trades", NONE = { late: null, missing: 0 };
  ok(X.clockNote([NONE, null], CT) === "" && X.clockNote([], CT) === "", "clockNote: nothing to say");
  ok(X.clockNote([{ late: 1000, missing: 0 }], CT) === "This run's samples start at t = 1,000, so cumulative trades counts only from there.", "clockNote: one run starts late");
  ok(X.clockNote([{ late: 5, missing: 0 }], CT, { timeWord: "period" }) === "This run's samples start at period 5, so cumulative trades counts only from there.", "clockNote: the data's time word");
  ok(X.clockNote([{ late: 5, missing: 0 }, { late: 9, missing: 0 }, NONE], CT, { band: "median" }) === "2 of 3 runs start late, the latest at t = 9, so cumulative trades counts only from there. So at a given total these runs may be at later ticks than the others, in the median and band too.", "clockNote: several runs, with a band");
  ok(X.clockNote([{ late: 5, missing: 0 }, NONE], CT).endsWith("counts only from there."), "clockNote: no band, no band sentence");
  ok(X.clockNote([{ late: null, missing: 1 }], CT) === "1 missing sample adds nothing to cumulative trades: the total leaves out whatever happened at that tick.", "clockNote: one run, one sample");
  ok(X.clockNote([{ late: null, missing: 2 }, { late: null, missing: 1 }, NONE], CT) === "3 missing samples, in 2 of the 3 runs, add nothing to cumulative trades: the total leaves out whatever happened at those ticks.", "clockNote: several runs");
}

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
