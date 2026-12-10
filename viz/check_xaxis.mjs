// node viz/check_xaxis.mjs — checks the math behind the viewer's selectable x-axis and ensemble view (viz/xaxis.mjs,
// on the shared analytics/lib/xaxis.js, whose own checks are in analytics/tests/check_data.mjs): synthetic cases with
// known answers, then the committed DGA fixtures and ensemble runs. Exit 0 PASS, 1 FAIL.
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  TICK, CUM_EXCHANGES, cumulative, xOptions, xValues, pairPoints, isMonotone, mean, ensembleMean, polyfit, finalValues,
  sameOnEveryScale,
} from "./xaxis.mjs";
import { interpolate } from "../analytics/lib/xaxis.js";

const HERE = dirname(fileURLToPath(import.meta.url));
let pass = 0, fail = 0;
const ok = (cond, msg) => { if (cond) pass++; else { fail++; console.log("FAIL", msg); } };
const near = (a, b, tol = 1e-9) => Math.abs(a - b) <= tol * Math.max(1, Math.abs(b));

// ---- synthetic ----------------------------------------------------------------------------------------------------
ok(JSON.stringify(cumulative([null, 2, 3, null, 5])) === "[0,2,5,5,10]", "cumulative treats null as 0");
ok(xOptions(["population"]).join() === [TICK, "population"].join(), "no derived clock without exchanges");
ok(xOptions(["exchanges", "population"])[1] === CUM_EXCHANGES, "derived clock offered with exchanges");
ok(xValues("missing", [0, 1], {}) === null, "an unrecorded x gives null, not zeros");
{
  const ticks = [0, 1, 2, 3, 4], xs = [0, 1, 2, null, 4], ys = [5, 0, 7, 8, -1];
  const r = pairPoints(ticks, xs, ys, { burnIn: 1, logX: true, logY: true });
  ok(r.dropped.burnIn === 1 && r.dropped.missing === 1, "burn-in and missing counted");
  ok(r.dropped.nonPositiveY === 2 && r.pts.length === 1 && r.pts[0][2] === 2, "log y drops y<=0 and counts it");
  ok(r.logDropped === 2, "logDropped totals the log-axis drops");
  ok(r.all.length === 3 && r.all.every(([, , t]) => t >= 1), "all keeps every finite pair after burn-in, whatever the scale");
  const lin = pairPoints(ticks, xs, ys);
  ok(lin.pts.length === 4 && lin.logDropped === 0, "linear axes keep zeros and negatives");
}
ok(isMonotone([[1, 0, 0], [1, 0, 1], [2, 0, 2]]) && isMonotone([[2, 0, 0], [1, 0, 1]])
  && !isMonotone([[1, 0, 0], [3, 0, 1], [2, 0, 2]]), "monotone: x that only rises or only falls; not one that does both");
ok(near(mean([1, 4, 16], true), 4) && near(mean([1, 2, null, 3]), 2) && mean([]) === null, "means");
{
  const runs = [{ pts: [[0, 1, 0], [1, 4, 1]] }, { pts: [[0, 4, 0], [1, 16, 1]] }];
  const g = ensembleMean(runs, { xName: TICK, yName: "average_price" });
  ok(g.mode === "tick" && near(g.line[0][1], 2) && near(g.line[1][1], 8), "per-tick mean is geometric for prices");
  const a = ensembleMean(runs, { xName: TICK, yName: "tfp" });
  ok(near(a.line[0][1], 2.5), "per-tick mean is arithmetic otherwise");
  // two runs on the same line y = x but sampled at different x: the grid mean must stay on the line (a
  // mean-of-x vs mean-of-y pairing would not, for runs progressing at different speeds)
  const r2 = [{ pts: [[0, 0, 0], [2, 2, 1], [10, 10, 2]] }, { pts: [[1, 1, 0], [9, 9, 1], [12, 12, 2]] }];
  const m = ensembleMean(r2, { xName: "x", yName: "y", gridN: 11 });
  ok(m.mode === "grid" && m.line.every(([x, y]) => near(x, y)), "grid mean is a mean at the same x");
  ok(near(m.line[0][0], 1) && near(m.line[m.line.length - 1][0], 10), "grid covers only the shared x-range");
  const nm = ensembleMean([{ pts: [[1, 0, 0], [3, 0, 1], [2, 0, 2]] }], { xName: "population", yName: "y" });
  ok(nm.mode === "none" && /rises and falls/.test(nm.reason), "no mean line for an x that goes up and down");
  // an x that only falls is averaged too, read backwards
  const down = [{ pts: [[10, 10, 0, 0], [0, 0, 1, 1]] }, { pts: [[8, 8, 0, 0], [2, 2, 1, 1]] }];
  const dm = ensembleMean(down, { xName: "stock", yName: "y", gridN: 7 });
  ok(dm.mode === "grid" && near(dm.line[0][0], 2) && dm.line.every(([x, y]) => near(x, y)), "a falling x gets a mean at a common x");
  // a gap (samples 0 and 2, nothing at 1) is left blank, not bridged
  const gap = [{ pts: [[0, 0, 0, 0], [10, 10, 2, 2]] }, { pts: [[0, 0, 0, 0], [5, 5, 1, 1], [10, 10, 2, 2]] }];
  const gm = ensembleMean(gap, { xName: "x", yName: "y", gridN: 11 });
  ok(gm.blank === 9 && gm.line.filter(([, y]) => y === null).length === 9 && gm.line[0][1] === 0 && gm.line[10][1] === 10,
    "inside a gap the mean is null and counted as blank");
  // the mean doesn't depend on the scale: a log axis hides points from drawing, not from the mean
  const t = [0, 1, 2, 3], xs = [0, 1, 2, 3];
  const scaled = (o) => ensembleMean([pairPoints(t, xs, [0, 2, 4, 6], o), pairPoints(t, xs, [2, 4, 6, 8], o)], { xName: "x", yName: "y", gridN: 9 });
  const lin = scaled({}), log = scaled({ logX: true, logY: true });
  ok(JSON.stringify(lin.line) === JSON.stringify(log.line) && near(lin.line[0][1], 1), "the mean is the same on every scale");
  // a geometric mean leaves out values at or below zero, and its run count says so (FU2): per tick, ...
  const z = [{ pts: [[0, 0, 0], [1, 4, 1], [2, 0, 2]] }, { pts: [[0, 4, 0], [1, 0, 1], [2, 0, 2]] }, { pts: [[0, 1, 0], [1, 1, 1], [2, -1, 2]] }];
  const zg = ensembleMean(z, { xName: TICK, yName: "average_price" });
  ok(zg.line.length === 2 && zg.line.every(([, y, n]) => near(y, 2) && n === 2) && zg.noMean === 1 && zg.leftOut === 2 && zg.blank === 0,
    "geometric per tick: n counts values above zero; a tick with none has no point and is counted");
  const za = ensembleMean(z, { xName: TICK, yName: "tfp" });
  ok(za.line.length === 3 && za.line.every(([, , n]) => n === 3) && za.noMean === 0 && za.leftOut === 0, "arithmetic per tick counts every value");
  // ... and on a grid, where a point with no value above zero is left blank and counted
  const zr = [{ pts: [[0, 0, 0], [2, 0, 1], [3, 1, 2], [10, 1, 3]] }, { pts: [[0, 0, 0], [4, 0, 1], [6, 4, 2], [10, 4, 3]] }];
  const zx = ensembleMean(zr, { xName: "x", yName: "average_price", gridN: 11 }), ns = zx.line.map(([, , n]) => n).join("");
  ok(zx.blank === 0 && zx.noMean === 3 && zx.leftOut === 2 && ns === "00011222222" && zx.line.slice(0, 3).every(([, y]) => y === null)
    && near(zx.line[3][1], 1) && near(zx.line[5][1], Math.SQRT2) && near(zx.line[10][1], 2),
    `geometric on a grid: n counts values above zero; points with none get no mean and are counted apart from gaps (n by point ${ns})`);
  const zy = ensembleMean(zr, { xName: "x", yName: "y", gridN: 11 });
  ok(zy.blank === 0 && zy.noMean === 0 && zy.leftOut === 0 && zy.line.every(([, , n]) => n === 2), "arithmetic on a grid counts every value");
}
{
  const cubic = (x) => 2 - x + 0.5 * x * x - 0.1 * x ** 3;
  const pts = Array.from({ length: 30 }, (_, i) => [i / 3, cubic(i / 3), i]);
  const f = polyfit(pts);
  ok(f && near(f(4.2), cubic(4.2), 1e-7), "cubic fit recovers a cubic");
  const pw = Array.from({ length: 20 }, (_, i) => [1 + i, 3 * (1 + i) ** 1.5, i]);
  const g = polyfit(pw, { degree: 1, logX: true, logY: true });
  ok(g && near(g(7), 3 * 7 ** 1.5, 1e-7), "log-log linear fit recovers a power law");
  ok(polyfit([[1, 1, 0], [1, 2, 1]]) === null, "too few distinct x gives no fit");
}
{
  const runs = [{ seed: 1, ticks: [0, 1, 2], series: { y: [1, 2, null] } }, { seed: 2, ticks: [0, 1], series: { y: [null, null] } }];
  const f = finalValues(runs, "y");
  ok(f.length === 1 && f[0].y === 2 && f[0].t === 1, "final value is the last finite one; empty runs are skipped");
}

// the log-scale caption: the viewer's ensemble note, word for word as it read before the shared no-band form (FU3)
ok(sameOnEveryScale("mean", { band: false }) === "The mean is computed the same way on every scale; the scale changes only how it is drawn.",
  "sameOnEveryScale's no-band form is the viewer's sentence");

// ---- the committed fixtures -------------------------------------------------------------------------------------
// Series as the viewer's recorder sees them: the Python fixtures carry lifted `series`; the native ones keep their
// scalars per frame only, so lift them the way record() does (one value per frame, null where a frame lacks one).
function seriesOf(doc) {
  if (doc.series) return doc.series;
  const out = {};
  doc.frames.forEach((fr, i) => {
    for (const k of Object.keys(fr.scalars || {})) out[k] ||= new Array(i).fill(null);
    for (const k of Object.keys(out)) out[k].push(fr.scalars?.[k] ?? null);
  });
  return out;
}
const samples = join(HERE, "samples");
const dga = readdirSync(samples).filter((f) => /-dga.*\.trace\.json$/.test(f));
ok(dga.length === 20, `20 DGA fixtures (found ${dga.length})`);
for (const f of dga) {
  const doc = JSON.parse(readFileSync(join(samples, f), "utf8"));
  const ticks = doc.frames.map((fr) => fr.t), series = seriesOf(doc);
  ok(ticks.every((t, i) => t === i), `${f}: series index = tick`);
  ok(Object.values(series).every((a) => a.length === ticks.length), `${f}: every series has one value per frame`);
  const cx = xValues(CUM_EXCHANGES, ticks, series);
  ok(cx && cx.every((x, i) => !i || x >= cx[i - 1]), `${f}: cumulative exchanges never decreases`);
  ok(cx[cx.length - 1] > 0, `${f}: units traded`);
  const births = pairPoints(ticks, ticks, series.births, { logY: true });
  const zeros = series.births.filter((v) => v === 0).length;
  ok(births.dropped.nonPositiveY === zeros, `${f}: log y drops exactly the zero births (${zeros})`);
}
{
  const doc = JSON.parse(readFileSync(join(samples, "python-dga.trace.json"), "utf8"));
  const ticks = doc.frames.map((fr) => fr.t);
  const p = pairPoints(ticks, doc.series.population, doc.series.tfp);
  ok(!isMonotone(p.pts), "python-dga: population as x is drawn as a path (it rises and falls)");
}

// ---- the viewer and the generator name the same runs ------------------------------------------------------------
// The ensemble loads by naming convention (no manifest), so the viewer's ENSEMBLE constants and viz/make_ensemble.py's
// must agree, or the panel would request runs that don't exist.
{
  const html = readFileSync(join(HERE, "index.html"), "utf8"), py = readFileSync(join(HERE, "make_ensemble.py"), "utf8");
  const ev = /breeds: \[([^\]]*)\], seeds: (\d+), ticks: (\d+), n: (\d+)/.exec(html);
  const pyBreeds = /^BREEDS = \(([^)]*)\)/m.exec(py), pyNum = (k) => +(new RegExp(`^${k} = (\\d+)`, "m").exec(py) || [])[1];
  const list = (s) => s.split(",").map((x) => x.trim().replace(/["']/g, "")).filter(Boolean).join();
  ok(ev && pyBreeds, "found ENSEMBLE in viz/index.html and BREEDS in viz/make_ensemble.py");
  if (ev && pyBreeds) {
    ok(list(ev[1]) === list(pyBreeds[1]), `breed sets agree (${list(ev[1])} vs ${list(pyBreeds[1])})`);
    ok(+ev[2] === pyNum("RUNS") && +ev[3] === pyNum("STEPS") && +ev[4] === pyNum("N"),
      `seeds/ticks/n agree (viewer ${ev[2]}/${ev[3]}/${ev[4]}, generator ${pyNum("RUNS")}/${pyNum("STEPS")}/${pyNum("N")})`);
  }
}

// ---- the committed ensemble ---------------------------------------------------------------------------------------
const ens = join(samples, "ensemble");
if (!existsSync(ens)) { fail++; console.log("FAIL viz/samples/ensemble/ is missing (python3 viz/make_ensemble.py)"); }
else {
  const files = readdirSync(ens).filter((f) => f.endsWith(".trace.json"));
  ok(files.length === 48, `48 ensemble runs (found ${files.length})`);
  for (const breeds of ["basic", "optimizer", "evolve"]) {
    const runs = files.filter((f) => f.includes(`-ens-${breeds}-`)).map((f) => {
      const doc = JSON.parse(readFileSync(join(ens, f), "utf8"));
      const ticks = doc.series.population.map((_, i) => i);
      return { seed: doc.seed, ticks, series: doc.series };
    });
    ok(runs.length === 16, `${breeds}: 16 runs`);
    ok(runs.every((r) => !("frames" in r) && r.series.population[0] === 250), `${breeds}: series only, index 0 = n`);
    const paired = runs.map((r) => pairPoints(r.ticks, xValues(CUM_EXCHANGES, r.ticks, r.series), r.series.tfp,
      { burnIn: 1, logX: true, logY: true }));
    const m = ensembleMean(paired, { xName: CUM_EXCHANGES, yName: "tfp" });
    ok(m.mode === "grid" && m.line.length === 200 && m.blank === 0, `${breeds}: mean over cumulative exchanges, no blanks`);
    ok(m.line.every(([, , n]) => n === runs.length), `${breeds}: every grid point averages all runs (shared range)`);
    const lin = ensembleMean(runs.map((r) => pairPoints(r.ticks, xValues(CUM_EXCHANGES, r.ticks, r.series), r.series.tfp,
      { burnIn: 1 })), { xName: CUM_EXCHANGES, yName: "tfp" });
    ok(JSON.stringify(lin.line) === JSON.stringify(m.line), `${breeds}: the mean is the same on log and linear axes`);
    // on a log x the grid is spaced in log x (the first decades aren't thin); the mean at each point is unchanged:
    // the plain mean of every run's linear interpolation there
    const lg = ensembleMean(paired, { xName: CUM_EXCHANGES, yName: "tfp", logX: true });
    const r0 = lg.line[0][0], r1 = lg.line[1][0], rN = lg.line.at(-1)[0];
    ok(lg.mode === "grid" && near(r1 / r0, (rN / r0) ** (1 / 199), 1e-6), `${breeds}: log x spaces the grid in log x`);
    ok(lg.line.every(([x, y]) => near(y, mean(paired.map((p) => interpolate(p.all, x))))),
      `${breeds}: on the log grid each mean is the mean of the runs at that x`);
    // doc 08's claim: wherever the panel draws a mean at a common x, the gap rule blanks no point of it
    const names = Object.keys(runs[0].series), blanks = [], priceOut = [];
    for (const xName of [TICK, CUM_EXCHANGES, ...names]) for (const yName of names) {
      if (xName === yName) continue;
      const pr = runs.map((r) => { const xs = xValues(xName, r.ticks, r.series);
        return xs ? pairPoints(r.ticks, xs, r.series[yName] || []) : { pts: [] }; });
      for (const logX of [false, true]) {             // the linear grid and the log-spaced one
        const e = ensembleMean(pr, { xName, yName, logX });
        if (e.mode === "grid" && e.blank) blanks.push(`${yName} by ${xName}${logX ? " (log x)" : ""}: ${e.blank}`);
        if (e.noMean || e.leftOut) priceOut.push(`${yName} by ${xName}: ${e.noMean} no mean, ${e.leftOut} left out`);
      }
    }
    ok(!blanks.length, `${breeds}: no blank mean point for any x and y (${blanks.join("; ")})`);
    // FU2: the geometric mean (average_price) leaves no value out on this ensemble, so its numbers are as before
    ok(!priceOut.length, `${breeds}: no mean leaves out a value at or below zero (${priceOut.join("; ")})`);
    const t = ensembleMean(runs.map((r) => pairPoints(r.ticks, r.ticks, r.series.average_price)),
      { xName: TICK, yName: "average_price" });
    ok(t.mode === "tick" && t.line.every(([, y]) => y > 0), `${breeds}: geometric mean price per tick`);
  }
}

console.log(`check_xaxis: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
