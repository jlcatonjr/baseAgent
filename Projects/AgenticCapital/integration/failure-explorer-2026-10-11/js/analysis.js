// analysis.js: every derived table and test the failure explorer shows, computed from the extracted sources in data/
// (ported from the retired scipy build, whose outputs and source are frozen in tests/fixtures/scipy_expected.json.gz; tests/analysis_parity.mjs holds this file to them).
// Imports stats.js and estimate.js only. build(src, index) returns the object the page renders (shape "D").
import { wilson, chi2Table, stratified, chi2sf, log10chi2sf, holm, group, roundTo } from "./stats.js";
import { buildCells, midBin, BIN_S } from "./estimate.js";

const sum = (a, f) => a.reduce((s, x) => s + f(x), 0);
const groupsOf = (rs, f, kn) => [...group(rs, f)].map(([k, v]) => [k, ...kn(v)]);

// ---------------------------------------------------------------- battery wave
function waveTests(rows, receipts) {
  const T = {};
  const done = rows.filter(r => r.err === "none"), main = done.filter(r => r.part === "main");
  const kn = rs => [sum(rs, r => r.fail), sum(rs, r => r.fail + r.calls)];
  const by = (rs, f) => groupsOf(rs, f, kn);
  const strat = (rs, outer, inner, k = kn) => [...group(rs, outer).values()].map(v => groupsOf(v, inner, k));
  const ok95 = done.filter(r => (r.prov_share || 0) >= 0.95);
  const infra = [
    { name: "by model (pooled)", factor: "model", ...chi2Table(by(done, r => r.model)) },
    { name: "by model, main part only (4 models shuffled together in each pool)", factor: "model", ...chi2Table(by(main, r => r.model)) },
    { name: "by model, within each 10-min bin (main part)", factor: "model | time", ...stratified(strat(main, midBin, r => r.model)) },
    { name: "by served provider (dominant provider of the cell, cells >=95% one provider)", factor: "provider", ...chi2Table(by(ok95, r => r.prov)) },
    { name: "by provider within model (cells >=95% one provider)", factor: "provider | model", ...stratified(strat(ok95, r => r.model, r => r.prov)) },
    { name: "by substrate within model", factor: "substrate | model", ...stratified(strat(done, r => r.model, r => r.substrate)) },
    { name: "by block (prompt type) within model", factor: "block | model", ...stratified(strat(main, r => r.model, r => r.block)) },
    { name: "by seed within model x block", factor: "seed | model, block", ...stratified(strat(main, r => [r.model, r.block], r => r.seed)) },
    { name: "by 10-min bin within model (time)", factor: "time | model", ...stratified(strat(done, r => r.model, midBin)) },
  ];
  T.battery_infra = holm(infra);
  // time clustering: failures per bin vs expected from that bin's attempts, per model
  const disp = {};
  for (const [m, rs] of group(done, r => r.model)) {
    const bins = new Map(), calls = new Map();
    for (const r of rs) { const b = midBin(r); bins.set(b, (bins.get(b) || 0) + r.fail); calls.set(b, (calls.get(b) || 0) + r.calls + r.fail); }
    const totF = sum([...bins.values()], x => x), totC = sum([...calls.values()], x => x);
    if (!totF) { disp[m] = null; continue; }
    let chi = 0; for (const b of calls.keys()) { const e = totF * calls.get(b) / totC; if (e > 0) chi += ((bins.get(b) || 0) - e) ** 2 / e; }
    const top = [...calls.keys()].sort((a, b) => (bins.get(b) || 0) - (bins.get(a) || 0)).slice(0, 5);
    disp[m] = { bins: calls.size, failures: totF, attempts: totC, chi2: roundTo(chi, 2), df: calls.size - 1, p: chi2sf(chi, calls.size - 1), log10p: log10chi2sf(chi, calls.size - 1),
      share_in_top5_bins: roundTo(sum(top, b => bins.get(b) || 0) / totF, 3), calls_share_in_top5_bins: roundTo(sum(top, b => calls.get(b)) / totC, 3),
      top_bins: top.map(b => ({ t: b, fail: bins.get(b) || 0, attempts: calls.get(b) })) };
  }
  T.battery_infra_time = disp;
  const od = {};
  for (const [m, rs] of group(done, r => r.model)) {
    const K = sum(rs, r => r.fail), N = sum(rs, r => r.fail + r.calls), p = N ? K / N : 0;
    od[m] = { cells: rs.length, cells_with_failure: rs.filter(r => r.fail).length, expected_if_independent: roundTo(sum(rs, r => 1 - (1 - p) ** (r.fail + r.calls)), 1),
              max_in_one_cell: Math.max(0, ...rs.map(r => r.fail)), rate: p };
  }
  T.battery_infra_cells = od;
  // unusable replies (jev-1.13 on zi left out: structural)
  const us = done.filter(r => !(r.model === "jev-1.13" && r.seam === "zi"));
  const ku = rs => [sum(rs, r => r.unusable), sum(rs, r => r.calls)];
  const byu = (rs, f) => groupsOf(rs, f, ku);
  const mb = r => [r.model, r.block];
  T.battery_unusable = holm([
    { name: "by model (pooled)", factor: "model", ...chi2Table(byu(us, r => r.model)) },
    { name: "by block (prompt type) within model", factor: "block | model", ...stratified(strat(us, r => r.model, r => r.block, ku)) },
    { name: "by substrate within model x block (same prompts, different language port)", factor: "substrate | model, block", ...stratified(strat(us, mb, r => r.substrate, ku)) },
    { name: "by seed within model x block", factor: "seed | model, block", ...stratified(strat(us, mb, r => r.seed, ku)) },
    { name: "by 10-min bin within model x block (time)", factor: "time | model, block", ...stratified(strat(us, mb, midBin, ku)) },
    { name: "unusable vs infrastructure failure in the same cell (cells with vs without a failed attempt), within model x block", factor: "infra | model, block",
      ...stratified(strat(us, mb, r => (r.fail ? "had failure" : "no failure"), ku)) },
  ]);
  T.battery_time_stratified = holm([
    { name: "infrastructure: substrate within model x 10-min bin", factor: "substrate | model, time", ...stratified(strat(done, r => [r.model, midBin(r)], r => r.substrate)) },
    { name: "infrastructure: seed within model x block x 10-min bin", factor: "seed | model, block, time", ...stratified(strat(main, r => [r.model, r.block, midBin(r)], r => r.seed)) },
    { name: "unusable: substrate within model x block x 10-min bin", factor: "substrate | model, block, time", ...stratified(strat(us, r => [r.model, r.block, midBin(r)], r => r.substrate, ku)) },
  ]);
  // truncation by served provider (receipts of error-free rows; jev-1.13 has no text)
  const byMB = new Map();
  for (const [key, [n, ln]] of receipts) {
    const [, m, b, p] = JSON.parse(key); if (m === "jev-1.13") continue;
    const k = m + "\u0000" + b; if (!byMB.has(k)) byMB.set(k, new Map());
    const g = byMB.get(k); const x = g.get(p) || [0, 0]; x[0] += ln; x[1] += n; g.set(p, x);
  }
  const mbKeys = [...byMB.keys()].sort();
  const pv = [];
  for (const k of mbKeys) {
    const [m, b] = k.split("\u0000"), groups = [...byMB.get(k)].map(([p, [ln, n]]) => [p, ln, n]);
    const t = chi2Table(groups);
    if (t && t.note !== "no variation") pv.push({ name: `${m} / ${b}: truncation by served provider`, factor: "provider | model, block", ...t,
      rates: Object.fromEntries(groups.map(([p, ln, n]) => [p, roundTo(ln / n, 4)])) });
  }
  for (const k of mbKeys) {
    const [m, b] = k.split("\u0000"), strata = new Map();
    for (const [key, [n, ln]] of receipts) {
      const [, mm, bb, p, t] = JSON.parse(key);
      if (mm === m && bb === b) { const s = strata.get(t) || new Map(); s.set(p, [ln, n]); strata.set(t, s); }
    }
    const st = stratified([...strata.values()].map(s => [...s].map(([p, [ln, n]]) => [p, ln, n])));
    if (st.df) pv.push({ name: `${m} / ${b}: truncation by served provider, within the same 10-min bin`, factor: "provider | model, block, time", ...st });
  }
  T.battery_truncation_provider = holm(pv);
  // co-failure across models in the same 10-min bins (main part)
  const per = new Map();
  for (const r of main) { const k = JSON.stringify([midBin(r), r.model]); const a = per.get(k) || [0, 0]; a[0] += r.fail; a[1] += r.fail + r.calls; per.set(k, a); }
  const models = [...new Set([...per.keys()].map(k => JSON.parse(k)[1]))].sort();
  const cof = [];
  for (const A of models) {
    const fb = new Set([...per].filter(([k, [kk]]) => JSON.parse(k)[1] === A && kk > 0).map(([k]) => JSON.parse(k)[0]));
    if (!fb.size) continue;
    for (const B of models) {
      if (B === A) continue;
      const inside = [0, 0], outside = [0, 0];
      for (const [k, [kk, n]] of per) { const [b, m] = JSON.parse(k); if (m !== B) continue; const tgt = fb.has(b) ? inside : outside; tgt[0] += kk; tgt[1] += n; }
      const t = chi2Table([["in A's failing bins", ...inside], ["elsewhere", ...outside]]);
      const ri = inside[1] ? inside[0] / inside[1] : null, ro = outside[1] ? outside[0] / outside[1] : null;
      cof.push({ name: `${B}'s failure rate in ${A}'s failing 10-min bins vs elsewhere`, factor: "co-failure", A, B, bins: fb.size, inside, outside,
                 rate_inside: ri, rate_outside: ro, ratio: ri != null && ro ? ri / ro : null, ...(t || { p: 1 }) });
    }
  }
  T.battery_cofailure = holm(cof);
  return T;
}

// ---------------------------------------------------------------- battery v1 (call level)
export function errClass(e) {
  if (!e) return null;
  const s = String(e); let m = /'code': (\d{3})/.exec(s);
  if (m) return `HTTP ${m[1]}`;
  m = /curl: \((\d+)\)/.exec(s);
  if (m) return ({ 56: "curl 56 proxy CONNECT aborted", 28: "curl 28 timeout 120 s" })[m[1]] || `curl ${m[1]}`;
  if (!s.trim()) return "empty reply";
  return "other";
}
const pyStr = x => (x === null || x === undefined ? "None" : String(x));
function v1Groups(calls) {
  const agg = new Map();
  for (const r of calls) {
    const key = JSON.stringify([r.run, r.model ?? null, r.seam ?? null, r.mode ?? null, r.n ?? null]);
    const a = agg.get(key) || { calls: 0, err: 0, measured: 0, unusable: 0, truncated: 0, errs: {} };
    a.calls++;
    const ec = errClass(r.error);
    if (ec) { a.err++; a.errs[ec] = (a.errs[ec] || 0) + 1; }
    else if (r.format_ok !== null && r.format_ok !== undefined) { a.measured++; a.unusable += r.format_ok ? 0 : 1; }
    a.truncated += r.truncated ? 1 : 0;
    agg.set(key, a);
  }
  const cmp = (a, b) => { for (let i = 0; i < a.length; i++) { if (a[i] < b[i]) return -1; if (a[i] > b[i]) return 1; } return 0; };
  return [...agg].map(([k, a]) => [JSON.parse(k), a]).sort((x, y) => cmp(x[0].map(pyStr), y[0].map(pyStr)))
    .map(([[run, model, seam, mode, n], a]) => ({ src: "battery-v1", run, model: (model || "?").split("/").pop(), seam, mode, n_options: n, ...a }));
}
function v1Tests(v1) {
  const kn = (rs, f) => [sum(rs, r => r[f]), sum(rs, r => r.calls)];
  const byM = f => [...group(v1, r => r.model)].map(([m, rs]) => [m, ...kn(rs, f)]);
  const ok = v1.map(r => ({ ...r, calls: r.measured }));
  const stratOf = (rows, outer, inner, f) => [...group(rows, outer).values()].map(rs => [...group(rs, inner)].map(([s, x]) => [s, ...kn(x, f)]));
  return holm([
    { name: "infrastructure error by model", factor: "model", ...chi2Table(byM("err")) },
    { name: "infrastructure error by seam within model", factor: "seam | model", ...stratified(stratOf(v1, r => r.model, r => r.seam, "err")) },
    { name: "unusable by model", factor: "model", ...chi2Table([...group(ok, r => r.model)].map(([m, rs]) => [m, ...kn(rs, "unusable")])) },
    { name: "unusable by seam within model", factor: "seam | model", ...stratified(stratOf(ok, r => r.model, r => r.seam, "unusable")) },
    { name: "unusable by mode (tool/notool) within model x seam", factor: "mode | model, seam", ...stratified(stratOf(ok, r => [r.model, r.seam], r => r.mode, "unusable")) },
    { name: "unusable by number of options within model x seam", factor: "n options | model, seam", ...stratified(stratOf(ok, r => [r.model, r.seam], r => r.n_options, "unusable")) },
  ]);
}

// ---------------------------------------------------------------- Experiment 1 pilots (call accounting only)
export function edtToUtc(day, hhmmss) {
  if (!hhmmss) return null;
  const t = new Date(`${day}T${hhmmss.slice(-8)}-04:00`);
  return t.toISOString().replace(".000Z", "+00:00");
}
function pilotOf(d) {
  const day = d.started.slice(0, 10), models = [];
  for (const [m, v] of Object.entries(d.models)) {
    const segs = v.segments || [{ workers: v.jims_runs_in_parallel, settled: v.settled, infrastructure_failures: v.infrastructure_failures, started_at: d.started.slice(11, 19),
      stopped_at: (v.finished || "").slice(11, 19) || v.stopped_at, note: "whole pilot, one segment" }];
    models.push({ model: m, endpoint: v.endpoint, status: v.status, settled: v.settled, failures: v.infrastructure_failures, other_errors: v.other_errors,
      halts: v.halts_total ?? null, runs_published: v.runs_published, runs_planned: v.runs_planned, seconds: v.seconds ?? null,
      finished: v.finished || v.stopped_at || null, planned_parallel: v.jims_runs_in_parallel,
      finished_utc: v.finished ? edtToUtc(v.finished.slice(0, 10), v.finished.slice(11)) : edtToUtc(day, v.stopped_at),
      lat_fail_ms: v.failed_attempt_latency_ms_median ?? null, lat_ok_ms: v.successful_call_latency_ms_median ?? null,
      ci: wilson(v.infrastructure_failures, v.settled),
      segments: segs.map(s => ({ workers: s.workers, settled: s.settled, failures: s.infrastructure_failures, started: s.started_at ?? null, stopped: s.stopped_at ?? null,
        halts: s.halts ?? null, started_utc: edtToUtc(day, s.started_at), stopped_utc: edtToUtc(day, s.stopped_at), per_hour: s.calls_per_hour ?? null, note: s.note ?? null,
        ci: wilson(s.infrastructure_failures, s.settled) })) });
  }
  const tests = [{ name: "infrastructure failure by model (endpoint)", factor: "model/endpoint", ...chi2Table(models.map(m => [m.model, m.failures, m.settled])) }];
  for (const m of models) if (m.segments.length > 1)
    tests.push({ name: `${m.model}: failure share by runs in parallel (${m.segments.map(s => s.workers).join(" vs ")})`, factor: "parallelism",
      ...chi2Table(m.segments.map(s => [`${s.workers} in parallel`, s.failures, s.settled])) });
  return [{ started: d.started, started_utc: edtToUtc(day, d.started.slice(11, 19)), as_of: d.as_of, what: d.what, models }, holm(tests)];
}
function haltClustering(pilot) {
  const out = [];
  for (const m of pilot.models) {
    if (!m.failures) continue;
    const segs = m.segments; let exp = 0, obs = 0; const per = [];
    for (const sg of segs) {
      const n = sg.settled, k = sg.failures;
      const h = sg.halts != null ? sg.halts : (segs.length === 1 ? (m.halts || 0) : ((sg.note || "").includes("three attempts") ? 1 : 0));
      const p = n ? k / n : 0, e = ((n - k) + h) * p ** 3;
      exp += e; obs += h; per.push({ workers: sg.workers, observed: h, expected: roundTo(e, 2) });
    }
    obs = m.halts || obs;
    out.push({ name: `${m.model}: halts observed vs expected if attempts failed independently at a constant rate (per segment, summed)`, factor: "clustering",
      model: m.model, observed: obs, expected: roundTo(exp, 2), ratio: exp && obs ? roundTo(obs / exp, 1) : null, share_in_halts: roundTo(Math.min(1, 3 * obs / m.failures), 3),
      segments: per, p: null, note: "descriptive; no p-value (bursts, resumes)" });
  }
  return out;
}

// ---------------------------------------------------------------- screens
const TIME_TOKEN = /\bmidnight\b|\b(\d{1,2}):(\d{2})(\s?[AP]M)?\b/g;
export function noteToUtc(text) {
  const out = text.replace(TIME_TOKEN, (m0, hh, mm, ap) => {
    let h, mi;
    if (m0 === "midnight") { h = 0; mi = 0; } else { h = +hh; mi = +mm; ap = (ap || "").trim(); if (ap === "PM" && h < 12) h += 12; if (ap === "AM" && h === 12) h = 0; }
    const h2 = (h + 4) % 24;
    return `${String(h2).padStart(2, "0")}:${String(mi).padStart(2, "0")} UTC` + (h + 4 >= 24 ? " (next day)" : "");
  }).replaceAll(" UTC EDT", " UTC").replaceAll(" EDT", "");
  return [out, out !== text];
}
function screensOf(files, endpoints) {
  const out = [], notes = [];
  const pre = m => { const e = endpoints.models.find(x => m.startsWith(x)); return e ? `${endpoints.pre_v5_endpoint} (per README v${endpoints.readme_version})` : null; };
  for (const d of files) {
    const ver = d.screen;
    for (const [m, v] of Object.entries(d.models)) {
      for (const cond of ["core", "t0"]) {
        const c = v[cond]; if (!c || typeof c !== "object") continue;
        out.push({ screen: ver, model: m, endpoint: v.endpoint || (!ver.endsWith("v5") ? pre(m) : null), condition: cond, status: c.status ?? null,
          prompts: c.prompts ?? null, answered: c.answered ?? null, unusable: c.unusable ?? null, failures: c.infrastructure_failures ?? null, settled: c.calls_settled ?? null });
      }
      if (v.note && !notes.some(n => n.screen === ver && n.model === m)) { const [txt, conv] = noteToUtc(v.note); notes.push({ screen: ver, model: m, note: txt, converted: conv }); }
    }
  }
  return [out, notes];
}
function screensTests(screens, pilot) {
  const att = s => (s.settled != null ? s.settled : (s.answered || 0) + (s.failures || 0));
  const v5 = screens.filter(s => s.screen.endsWith("v5"));
  const acc = (rows, kf, nf) => { const g = new Map(); for (const s of rows) { const a = g.get(s.model) || [0, 0]; a[0] += kf(s); a[1] += nf(s); g.set(s.model, a); } return [...g].map(([k, [a, b]]) => [k, a, b]); };
  const strata = new Map();
  for (const s of screens) { const k = s.screen + "|" + s.model; const g = strata.get(k) || new Map(); g.set(s.condition, [s.unusable || 0, s.answered || 0]); strata.set(k, g); }
  const T = [
    { name: "screens v5: infrastructure failure by model", factor: "model", ...chi2Table(acc(v5, s => s.failures || 0, att)) },
    { name: "screens v5: unusable replies by model", factor: "model", ...chi2Table(acc(v5, s => s.unusable || 0, s => s.answered || 0)) },
    { name: "screens: unusable replies by condition (temperature 1 vs 0) within screen x model", factor: "condition | screen, model",
      ...stratified([...strata.values()].map(g => [...g].map(([c, [k, n]]) => [c, k, n]))) },
  ];
  for (const model of ["gemma-3-27b-it", "llama-3.3-70b-instruct"]) {
    const grp = new Map();
    for (const s of screens) if (s.model === model) { const k = `${s.screen.replace("screens_", "")} (${s.endpoint || ""})`; const a = grp.get(k) || [0, 0]; a[0] += s.failures || 0; a[1] += att(s); grp.set(k, a); }
    const pm = pilot.models.find(m => m.model === model); if (pm) grp.set(`pilot (${pm.endpoint})`, [pm.failures, pm.settled]);
    T.push({ name: `${model}: infrastructure failure by screen / pilot (endpoint changes at v5)`, factor: "run | model", ...chi2Table([...grp].map(([k, [a, b]]) => [k, a, b])) });
  }
  return holm(T);
}

// ---------------------------------------------------------------- probe
function probeOf(records) {
  const out = records.map(r => ({ label: r.label, endpoint: r.endpoint, conc: r.conc, i: r.i, t: r.t, ok: r.ok, status: r.status ?? null, lat_ms: r.lat_ms ?? null, err: r.ok ? null : r.err }));
  const fk = rs => [rs.filter(r => !r.ok).length, rs.length];
  const tests = [{ name: "probe failure by endpoint", factor: "endpoint", ...chi2Table([...group(out, r => r.endpoint)].map(([e, rs]) => [e, ...fk(rs)])) }];
  const par = out.filter(r => r.endpoint.startsWith("parasail"));
  tests.push({ name: "Parasail failure by probe phase (pace / concurrency)", factor: "phase", ...chi2Table([...group(par, r => r.label)].map(([l, rs]) => [l, ...fk(rs)])) });
  return [out, holm(tests)];
}

// ---------------------------------------------------------------- the page's data object
export function build(src, index) {
  const { rows, units, fits, receipts } = buildCells(src.battery_cells);
  const tests = waveTests(rows, receipts);
  const v1 = v1Groups(src.battery_v1_calls); tests.battery_v1 = v1Tests(v1);
  const [pilot, pilotTests] = pilotOf(src.pilot_summary); tests.pilot = pilotTests;
  const [screens, screenNotes] = screensOf([src.screens_v3, src.screens_v4, src.screens_v5], src.experiment1_endpoints);
  tests.pilot_halts = haltClustering(pilot);
  tests.screens = screensTests(screens, pilot);
  const [probe, probeTests] = probeOf(src.probe_records); tests.probe = probeTests;
  const finalKeys = new Set(rows.filter(r => r.final).map(r => JSON.stringify([r.part, r.block, r.substrate, r.model, r.seed])));
  const sens = {};
  for (const m of [...new Set(rows.map(r => r.model))].sort()) {
    const rs = rows.filter(r => r.model === m && r.err === "none");
    sens[m] = { fitted: sum(rs, r => r.fail), smallest_unit: sum(rs, r => r.fail_unit) };
  }
  const recArr = [...receipts].map(([k, v]) => { const [wave, model, block, provider, t] = JSON.parse(k); return { wave, model, block, provider, t, n: v[0], length: v[1], error: v[2] }; });
  const owners = {};
  for (const d of (index && index.datasets) || []) owners[d.id] = { owner: d.owner, label: d.owner === "Kevin" ? "Kevin's ZI simulations" : "jlcatonjr's runs",
    key: d.owner === "Kevin" ? "Kevin's OpenRouter key" : "Jim's OpenRouter key", what: d.title };
  const waves = src.waves;
  return {
    provenance: { generated: index ? index.generated : null, repo_head: index ? (index.extracted_at_head || index.repo_head) : null, script: "js/analysis.js",
      bin_seconds: BIN_S, failure_units: units, failure_fits: fits, failure_estimate_sensitivity: sens,
      cells_planned: waves["lean-2026-10"].expected_cells, cells_with_completed_row: finalKeys.size,
      inputs: ((index && index.datasets) || []).flatMap(d => d.sources.map(s => ({ path: s.path, sha256: s.sha256, rows: s.rows }))),
      exposure: "Experiment 1 pilot: call-accounting keys only (whitelisted); no reply, price, trade or market outcome. Battery: no market metric." },
    battery: rows, receipts: recArr, battery_v1: v1, pilot, screens, screen_notes: screenNotes, probe, owners,
    profiles: Object.fromEntries(Object.entries(src.models).map(([m, v]) => [m, { max_tokens: v.maxTokens }])),
    waves: Object.fromEntries(Object.entries(waves).map(([w, v]) => [w, { concurrency: v.concurrency }])),
    percell: waves["lean-2026-10"].percell, tests,
  };
}
