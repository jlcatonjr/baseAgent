// metrics.js: the fixed list of named values the reports may use ({{name}} or {{name|format}} in reports/*).
// Computed from analysis.js's output; a report naming a key not listed here renders a visible error.
// Imports format.js only. Numbers stay numbers (formatted by the placeholder); list values are pre-formatted text.
import { fmtPct, fmtInt, plural, utcIso, daySpan, signed, fmtP } from "./format.js";

const sum = (a, f) => a.reduce((s, x) => s + f(x), 0);
const quantile = (a, q) => { const s = [...a].sort((x, y) => x - y); if (!s.length) return null; const i = (s.length - 1) * q, lo = Math.floor(i); return s[lo] + (s[Math.min(lo + 1, s.length - 1)] - s[lo]) * (i - lo); };

export function metrics(D) {
  const T = D.tests, P = D.provenance;
  const done = D.battery.filter(r => r.err === "none"), inter = D.battery.filter(r => r.err !== "none");
  const qwen = done.filter(r => r.model === "qwen-2.5-7b");
  const provOf = {}; for (const r of D.receipts) { (provOf[r.model] ||= {})[r.provider] = (provOf[r.model][r.provider] || 0) + r.n; }
  const domProv = m => provOf[m] ? Object.entries(provOf[m]).sort((a, b) => b[1] - a[1])[0][0] : "?";
  const totFail = sum(done, r => r.fail), qFail = sum(qwen, r => r.fail), qAtt = sum(qwen, r => r.fail + r.calls);
  const cof = T.battery_cofailure.filter(t => t.A === "qwen-2.5-7b");
  const cofIn = sum(cof, t => t.inside[0]), cofInN = sum(cof, t => t.inside[1]), cofOut = sum(cof, t => t.outside[0]), cofOutN = sum(cof, t => t.outside[1]);
  const SM = ["jev-1.13", "llama-3.1-8b", "mistral-nemo"];
  const pairs = T.battery_cofailure.filter(t => SM.includes(t.A) && SM.includes(t.B) && t.ratio != null);
  const novBlocks = ["schelling-contentless", "schelling-informed", "sugarscape-contentless"];
  const nov = D.receipts.filter(r => r.model === "llama-3.1-8b" && r.provider === "Novita" && novBlocks.includes(r.block));
  const oth = D.receipts.filter(r => r.model === "llama-3.1-8b" && r.provider !== "Novita" && novBlocks.includes(r.block));
  const llama = done.filter(r => r.model === "llama-3.1-8b");
  const zi = done.filter(r => r.wave === "lean-2026-10-zi-rerun");
  const par = D.probe.filter(r => r.endpoint.startsWith("parasail")), oth2 = D.probe.filter(r => !r.endpoint.startsWith("parasail"));
  const qA = T.battery_infra_cells["qwen-2.5-7b"], qT = T.battery_infra_time["qwen-2.5-7b"];
  const PM = D.pilot.models, gem = PM.find(m => m.model.startsWith("gemma")), lla = PM.find(m => m.model.startsWith("llama"));
  const totB = sum(PM, m => m.failures), topB = [...PM].sort((a, b) => b.failures - a.failures).slice(0, 2);
  const halts = T.pilot_halts.filter(t => t.observed > 0);
  const att = s => s.settled ?? ((s.answered || 0) + (s.failures || 0)), srate = g => sum(g, s => s.failures || 0) / sum(g, att);
  const gemDI = D.screens.filter(s => s.model === "gemma-3-27b-it" && !s.screen.endsWith("v5")), gemV5 = D.screens.filter(s => s.model === "gemma-3-27b-it" && s.screen.endsWith("v5"));
  const incomplete = PM.filter(m => m.runs_published < m.runs_planned), nearZero = PM.filter(m => m.failures / m.settled < 0.001);
  const [g0, g1] = gem.segments, [l0, l1] = lla.segments;
  const wald = (a, b) => { const p1 = a.failures / a.settled, p2 = b.failures / b.settled, d = p2 - p1, se = Math.sqrt(p1 * (1 - p1) / a.settled + p2 * (1 - p2) / b.settled); return `${signed(d * 100, 2)} percentage points, Wald 95% ${signed((d - 1.96 * se) * 100, 1)} to ${signed((d + 1.96 * se) * 100, 1)}`; };
  const ts = T.battery_time_stratified, timeTest = T.battery_infra.find(t => t.factor === "time | model");
  const prompts = [...new Set(D.screens.map(s => s.prompts).filter(Boolean))];
  const M = {
    // battery, general
    percell: D.percell, cells_planned: P.cells_planned, cells_done: P.cells_with_completed_row,
    battery_rows: D.battery.length, battery_done: done.length, battery_interrupted: inter.length, repeat_completions: done.filter(r => r.run_ix > 1).length,
    wave_concurrency: Object.entries(D.waves).map(([w, v]) => `${w}: ${v.concurrency}`).join(", "),
    v1_calls: sum(D.battery_v1, r => r.calls), probe_calls: D.probe.length,
    // where the battery's failures were
    total_fail: totFail, qwen_fail: qFail, qwen_share: qFail / totFail, qwen_att_rate: qFail / qAtt, qwen_provider: domProv("qwen-2.5-7b"),
    qwen_smallest_unit: P.failure_estimate_sensitivity["qwen-2.5-7b"].smallest_unit,
    // network?
    cof_ratio: (cofIn / cofInN) / (cofOut / cofOutN), cof_bins: cof.length ? cof[0].bins : 0, qwen_time_bins: qT.bins,
    cof_in_rate: cofIn / cofInN, cof_in_k: cofIn, cof_in_n: cofInN, cof_out_rate: cofOut / cofOutN,
    small_total: sum(done.filter(r => SM.includes(r.model)), r => r.fail), small_pairs: pairs.length,
    small_above: pairs.filter(t => t.ratio > 1).length, small_below: pairs.filter(t => t.ratio < 1).length,
    // truncation and the provider
    nov_rate: sum(nov, r => r.length) / sum(nov, r => r.n), oth_rate: sum(oth, r => r.length) / sum(oth, r => r.n),
    llama_max_tokens: D.profiles["llama-3.1-8b"].max_tokens, nov_blocks: novBlocks.join(", "),
    llama_trunc_share: sum(llama, r => r.length) / sum(llama, r => r.unusable),
    // incomplete cells, rule takeover
    max_rule_share: Math.max(...qwen.map(r => r.fail / (r.fail + r.calls))),
    // zi rerun
    zi_days: daySpan(zi.flatMap(r => [r.t0, r.t1])), zi_fail: sum(zi, r => r.fail), zi_cells: plural(zi.filter(r => r.fail).length, "cell", "cells"),
    // probe
    probe_parasail_rate: par.filter(r => !r.ok).length / par.length, probe_other_rate: oth2.filter(r => !r.ok).length / oth2.length,
    probe_parasail_k: par.filter(r => !r.ok).length, probe_parasail_n: par.length, probe_other_k: oth2.filter(r => !r.ok).length, probe_other_n: oth2.length,
    probe_fail_median: quantile(par.filter(r => !r.ok).map(r => r.lat_ms), 0.5), probe_ok_median: quantile(D.probe.filter(r => r.ok).map(r => r.lat_ms), 0.5),
    // clustering (battery)
    qwen_cells_hit: qA.cells_with_failure, qwen_cells: qA.cells, qwen_cells_expected: Math.round(qA.expected_if_independent), qwen_max_cell: qA.max_in_one_cell,
    qwen_burst_days: daySpan(qT.top_bins.map(b => b.t)), qwen_top5_fail_share: qT.share_in_top5_bins, qwen_top5_att_share: qT.calls_share_in_top5_bins,
    time_test_name: timeTest ? timeTest.name : "time within model",
    ts_substrate_ratio: ts[0].df ? ts[0].chi2 / ts[0].df : null, ts_seed_ratio: ts[1].df ? ts[1].chi2 / ts[1].df : null,
    // Kevin's pilots
    pilot_models: PM.length, pilot_total_fail: totB, pilot_top_fail: sum(topB, m => m.failures), pilot_top_share: sum(topB, m => m.failures) / totB,
    pilot_top_list: topB.map(m => `${m.model} at ${m.endpoint} (${fmtPct(m.failures / m.settled)} of its attempts)`).join(" and "),
    pilot_as_of: D.pilot.as_of, pilot_start: utcIso(D.pilot.started_utc), gemma_finish: utcIso(gem.finished_utc), llama_finish: utcIso(lla.finished_utc),
    halts_obs: halts.map(t => fmtInt(t.observed)).join(" and "), halts_exp: halts.map(t => t.expected.toFixed(1)).join(" and "),
    halts_models: halts.map(t => t.model).join(", "), halts_ratios: halts.map(t => `${t.ratio}×`).join(" and "),
    halts_shares: halts.map(t => fmtPct(t.share_in_halts)).join(" and "), halts_min_ratio: Math.min(...halts.map(t => t.ratio || 0)),
    halts_detail: halts.map(t => `${t.model}: ${fmtInt(t.observed)} halts against ${t.expected.toFixed(1)} expected; ${fmtPct(t.share_in_halts)} of its failed attempts sat inside a halt`).join(". "),
    gem_di_rate: srate(gemDI), gem_v5_rate: srate(gemV5), gem_pilot_rate: gem.failures / gem.settled, gem_screen_pilot_x: Math.round((gem.failures / gem.settled) / srate(gemV5)),
    incomplete_num: incomplete.map(m => `${m.runs_published} of ${m.runs_planned}`).join(", ") || "none",
    incomplete_models: incomplete.map(m => m.model).join(", "),
    incomplete_text: incomplete.map(m => `${m.model}'s pilot at ${m.endpoint} is incomplete, halted after ${fmtInt(m.halts)} halts`).join("; "),
    llama_model: lla.model, llama_endpoint: lla.endpoint, llama_halts: lla.halts, gemma_endpoint: gem.endpoint, gemma_runs: gem.runs_published, gemma_runs_planned: gem.runs_planned,
    gem_seg0_rate: g0.failures / g0.settled, gem_seg1_rate: g1.failures / g1.settled, gem_seg0_workers: g0.workers, gem_seg1_workers: g1.workers,
    gem_wald: wald(g0, g1), gem_load_p: fmtP(T.pilot.find(t => t.name.startsWith("gemma")).p), gem_load_p_value: T.pilot.find(t => t.name.startsWith("gemma")).p,
    llama_seg0_rate: l0.failures / l0.settled, llama_seg1_rate: l1.failures / l1.settled,
    near_zero_count: nearZero.length, near_zero_list: nearZero.map(m => `${m.model} (${m.endpoint}): ${plural(m.failures, "failure", "failures")} in ${fmtInt(m.settled)}`).join("; "),
    makers_list: nearZero.map(m => `${m.model} (${m.endpoint}) had ${plural(m.failures, "failure", "failures")}`).join(", "),
    llama_fail_ms: lla.lat_fail_ms, llama_ok_ms: lla.lat_ok_ms,
    latency_pairs: [lla, gem].map(m => `${m.model}: failed ${fmtInt(m.lat_fail_ms)} ms, answered ${fmtInt(m.lat_ok_ms)} ms`).join("; "),
    screen_prompts: prompts.map(fmtInt).join(" or "), screen_rows: plural(D.screens.length, "row", "rows"),
  };
  return M;
}
