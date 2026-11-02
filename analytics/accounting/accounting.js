// M4 run accounting (report 06 §6.2): completed, censored and failed runs, and why, per configuration. Reads only the
// manifest. Rates carry n and a named interval; configurations are never summed into one rate.
// Metaplan P4 and P5: when runs carry an `llm` block, their call accounting per setting, with infrastructure failures
// kept apart from replies; runs excluded by a rule are listed with the rule and, by default, left out of rates; a
// batch that spans several phases is counted within one chosen phase.
import { configLabels, openManifest, queryParam, UrlSource } from "../lib/load.js";
import { contextBar, syncAddress, viewHref } from "../lib/context.js";
import { dotInterval } from "../lib/charts.js";
import { WILSON_METHOD, wilson } from "../lib/stats.js";
import { pageContents, badge, codeOf, dataLine, el, fitChoice, fmt, initHeader, nextSteps, onResize, openPanel, plural, rowAction, showRelease, status, tableTwin, toCSV, wallTime } from "../lib/ui.js";

const d3 = window.d3;

const $ = (id) => document.getElementById(id);
const state = { m: null, phases: [] };
const NO_PHASE = "(no phase recorded)";
const phaseOf = (r) => r.phase ?? NO_PHASE;

// The study's call-accounting fields, each shown under its own name. Infrastructure failures (no reply came back) are
// a group of their own, never counted with the replies. This page doesn't derive "unusable replies" (successes minus
// usable): nothing in the record says every success that isn't usable is an unusable reply. `usable` and `no_quote`
// are shown as counts only (countOnly): no field states what they are counted out of (attempts, successes or
// decisions), so the page gives them no share, no interval and no chart.
const LLM_FIELDS = [
  { field: "provider_or_transport_errors", group: "infra" },
  { field: "denied_before_provider", group: "infra" },
  { field: "unknown", group: "unknown" },
  { field: "successes", group: "replies" },
  { field: "usable", group: "replies", countOnly: true },
  { field: "no_quote", group: "replies", countOnly: true },
];
const COST_SUM_LABEL = "Recorded cost, accounting sum across the settings counted here (not a comparison)";
const MAX_ROWS = 1000;
const GROUP_NAMES = { infra: "infrastructure failure", unknown: "outcome unknown", replies: "reply (as recorded)" };

initHeader();
openPanel($("open"), { kinds: ["folder"], params: ["manifest"], statusNode: $("status"), onOpen,
  what: "how an experiment's runs ended (completed, stopped early, failed) per family, the reasons, and every run listed",
  example: "index.html?manifest=../fixtures/schelling-sweep/manifest.json" });
// The page's choices are kept in the address (UX-220), so a reload or a shared link shows the same counts.
const CHOICES = { which: "count", filter: "show", excl: "excluded", phase: "phase", "llm-field": "llm" };
const keep = () => state.url && syncAddress(Object.fromEntries(Object.entries(CHOICES).map(([id, k]) => [k, $(id).options.length > 1 ? $(id).value : null])));
const restore = () => { for (const [id, k] of Object.entries(CHOICES)) { const v = queryParam(k); if (v !== null && [...$(id).options].some((o) => o.value === v)) $(id).value = v; } };
$("which").addEventListener("change", () => state.m && (keep(), drawRates()));
$("filter").addEventListener("change", () => state.m && (keep(), drawRuns()));
for (const id of ["phase", "excl"]) $(id).addEventListener("change", () => state.m && (keep(), drawRates(), drawLLM()));
$("llm-field").addEventListener("change", () => state.m && (keep(), drawLLM()));
onResize($("rates"), () => state.m && drawRates());
onResize($("llm-chart"), () => state.m && state.hasLLM && drawLLM());

async function onOpen({ source, rel, label, name }) {
  state.m = await openManifest(source, rel);
  state.url = source instanceof UrlSource ? label : null;
  state.slug = String(name).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "experiment";   // download names (UX-230)
  const m = state.m;
  await contextBar({ view: "accounting", url: state.url, name, configs: m.configs, runs: m.runs });
  showRelease(m);
  dataLine(name, codeOf(m));
  const cl = configLabels(m.configs);
  state.labels = cl.labels;
  for (const id of ["overview", "rates-panel", "reasons-panel", "excluded-panel", "runs-panel", "augmented-panel"]) $(id).hidden = false;
  state.phases = [...new Set(m.runs.map(phaseOf))].sort();
  // "pilot, 4 runs"; one set of brackets at most (UX-111): "no phase recorded, 2 runs".
  $("phase").replaceChildren(...state.phases.map((p) => el("option", { value: p,
    text: `${p === NO_PHASE ? "no phase recorded" : p}, ${plural(m.runs.filter((r) => phaseOf(r) === p).length, "run")}` })));
  $("phase-wrap").hidden = state.phases.length < 2;
  const excluded = m.runs.filter((r) => r.excluded);
  const actual = { completed: 0, censored: 0, failed: 0 };
  m.runs.forEach((r) => actual[r.status]++);
  const notes = [];
  if (["completed", "censored", "failed"].some((k) => m.counts[k] !== actual[k])) {
    notes.push(["warn", `The manifest's counts (${JSON.stringify(m.counts)}) disagree with its runs; this page uses the runs.`]);
  }
  if (m.commits.length > 1) notes.push(["warn", `The runs come from ${m.commits.length} code commits.`]);
  if (m.hosts.length > 1) notes.push(["info", `The runs ran on ${m.hosts.length} kinds of host.`]);
  if (state.phases.length > 1) notes.push(["warn", `This experiment holds runs of ${state.phases.length} phases (${state.phases.join(", ")}). ` +
    "Runs of different phases are never counted together: the rates and call shares are computed within the phase " +
    "chosen under Experiment. The lists of runs show every phase."]);
  $("notices").replaceChildren(...notes.map(([k, t]) => el("p", { class: `notice${k === "info" ? " info" : ""}`, text: t })));
  const kv = [["Model", m.model], ["Design", `${m.design.kind}: ${plural(m.configs.length, "setting")} × ${plural(m.design.seeds.length, "seed")}`],
    ["Runs", `${m.runs.length}`], ["Completed", String(actual.completed)], ["Censored", String(actual.censored)],
    ["Failed", String(actual.failed)], ["Steps requested", String(m.design.steps)],
    ["Fixed parameters", cl.fixed.join(", ") || "none"], ["Time limit", m.design.max_wall_s ? `${m.design.max_wall_s} s per run` : "none"],
    ["Commit", m.commits.map((c) => (c ? c.slice(0, 10) : "unknown")).join(", ")],
    // The Data line names a code identity when the runs record one (UX-103), so the summary gives it too.
    ...(m.runs.some((r) => r.code_identity) ? [["Code identity", [...new Set(m.runs.map((r) => (r.code_identity ? r.code_identity.slice(0, 12) : "not recorded")))].join(", ")]] : []),
    ["Phases", m.phase ?? (state.phases.length === 1 && state.phases[0] === NO_PHASE ? "not recorded" : state.phases.join(", "))],
    ["Excluded by a rule", excluded.length ? `${plural(excluded.length, "run")} (see Runs excluded by a rule)` : "none"]];
  $("summary").replaceChildren(...kv.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  drawNext();
  state.hasLLM = m.runs.some((r) => r.llm);
  $("aug-h").textContent = state.hasLLM ? "LLM calls" : "LLM-augmented runs";
  $("llm").hidden = !state.hasLLM;
  if (state.hasLLM) {
    $("llm-field").replaceChildren(...LLM_FIELDS.filter((f) => !f.countOnly).map((f) => el("option", { value: f.field, text: `${f.field} (${GROUP_NAMES[f.group]})` })));
    fitChoice($("llm-field"));
  }
  restore();   // a shared link's choices (UX-220)
  drawRates();
  drawReasons();
  drawExcluded();
  drawRuns();
  $("augmented").textContent = state.hasLLM
    ? "Each run's call accounting, in the study's own fields and under their own names, summed per setting. " +
      "Infrastructure failures (the call produced no reply) are kept apart from replies. Shares are of the attempts, " +
      "with n, the runs behind them, and a Wilson interval each; settings are never added together."
    : m.augmented || m.runs.some((r) => r.augmented)
    ? "This experiment declares LLM-augmented agents, but no run carries a call record (the `llm` block, F7), so " +
      "usable replies, unusable replies, fallback decisions and infrastructure failures can't be told apart here. " +
      "Nothing about those calls is shown."
    : "No agent in this experiment holds the LLM capability, so there are no LLM calls to account for.";
  if (state.hasLLM) drawLLM();
  pageContents();
  status($("status"), `Opened ${name}: ${plural(m.runs.length, "run")} of ${m.model}.`);
}

function cfgLabel(c) {
  return state.labels.get(c.config_id);
}

// The runs that rates and call shares count: the chosen phase only (when the batch spans several), and runs excluded
// by a rule only when the reader asks for them.
function scoped(runs) {
  const phase = state.phases.length > 1 ? $("phase").value : null;
  const count = $("excl").value === "count";
  return runs.filter((r) => (phase === null || phaseOf(r) === phase) && (count || !r.excluded));
}

function scopeText(runs) {
  const phase = state.phases.length > 1 ? ` Phase ${$("phase").value} only.` : "";
  const ex = runs.filter((r) => r.excluded && (state.phases.length < 2 || phaseOf(r) === $("phase").value)).length;
  if (!ex) return phase;
  return phase + ($("excl").value === "count"
    ? ` ${plural(ex, "run")} excluded by a rule ${ex === 1 ? "is" : "are"} counted here, at the reader's choice.`
    : ` ${plural(ex, "run")} excluded by a rule ${ex === 1 ? "is" : "are"} left out (listed under "Runs excluded by a rule").`);
}

function drawRates() {
  const m = state.m, which = $("which").value;
  const bad = (r) => (which === "both" ? r.status !== "completed" : r.status === which);
  const rows = m.configs.map((c) => {
    const runs = scoped(m.runs.filter((r) => r.config_id === c.config_id));
    const w = wilson(runs.filter(bad).length, runs.length);
    return { key: c.config_id, label: cfgLabel(c), estimate: w.p, lo: w.lo, hi: w.hi, n: w.n, k: w.k, note: `${w.k} of ${w.n}`,
      tip: [cfgLabel(c), `${w.k} of ${w.n} runs`, w.p === null ? "no runs" : `${fmt(w.p * 100, 3)}% (${fmt(w.lo * 100, 3)}–${fmt(w.hi * 100, 3)}%)`] };
  });
  dotInterval($("rates"), { rows, xLabel: "share of runs (%)", reference: 0, xFormat: d3.format(".0%") });
  const what = which === "both" ? "failed or censored" : which;
  $("rates-cap").textContent = `Dot: the share of each setting's runs that were ${what}; line: ${WILSON_METHOD}; ` +
    "right: the count behind it. Settings are never added together." + scopeText(m.runs);
  $("rates-twin").replaceChildren(tableTwin({ caption: `share ${what} by setting`,
    columns: ["setting", "runs", what, "share", "low", "high"],
    rows: rows.map((r) => [r.label, r.n, r.k, r.estimate, r.lo, r.hi]), numeric: [1, 2, 3, 4, 5], filename: `${state.slug}-not-completed.csv` }));
}

// A reason's group: the exception type for failures, the limit for censored runs.
function reasonKey(r) {
  if (r.status === "failed") return `failed: ${r.error?.type || "error"}${r.error?.message ? `: ${r.error.message}` : ""}${r.error?.where ? ` (${r.error.where})` : ""}`;
  if (/time limit/.test(r.reason)) return "censored: time limit";
  if (/step limit/.test(r.reason)) return "censored: step limit before the stop condition";
  return `${r.status}: ${r.reason}`;
}

// One row per reason and phase (UX-011): runs of different phases are never counted together.
function drawReasons() {
  const m = state.m;
  const groups = new Map();
  for (const r of m.runs.filter((x) => x.status !== "completed")) {
    const k = `${reasonKey(r)}\u0000${phaseOf(r)}`;
    if (!groups.has(k)) groups.set(k, { reason: reasonKey(r), phase: phaseOf(r), runs: [], configs: new Set() });
    groups.get(k).runs.push(r);
    groups.get(k).configs.add(r.config_index);
  }
  const box = $("reasons");
  if (!groups.size) { box.replaceChildren(el("p", { text: "Every run completed." })); return; }
  const rows = [...groups.values()].sort((a, b) => b.runs.length - a.runs.length || a.phase.localeCompare(b.phase))
    .map((g) => [g.reason, g.phase, g.runs.length, [...g.configs].sort((a, b) => a - b).map((i) => cfgLabel(m.configs[i])).join("; "), g.runs.map((r) => r.run_id).join(", ")]);
  const head = el("tr", {}, ...["reason", "phase", "runs", "settings", "run ids"].map((h, i) => el("th", { scope: "col", class: i === 2 ? "num" : null, text: h })));
  const body = rows.map((r) => el("tr", {}, ...r.map((v, i) => el("td", { class: i === 2 ? "num" : null, "data-col": i === 1 ? "phase" : null, text: String(v) }))));
  box.replaceChildren(el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of reasons" },
    el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))));
}

function drawRuns() {
  const m = state.m, f = $("filter").value;
  const runs = m.runs.filter((r) => f === "all" || r.status === f);
  const cols = ["run", "setting", "phase", "seed", "status", "steps done", "of", "wall time", "reason", "excluded"];
  const NUM = [3, 5, 6, 7];
  const head = el("tr", {}, ...cols.map((h, i) => el("th", { scope: "col", class: NUM.includes(i) ? "num" : null, text: h })));
  // At most MAX_ROWS rows on screen (the download has every run); each run id is a row action that opens the run when the
  // data came by link, named by the id itself (the row's own name; WCAG 2.5.3).
  const body = runs.slice(0, MAX_ROWS).map((r) => {
    const c = m.configs.find((x) => x.config_id === r.config_id);
    const cells = [null, c ? cfgLabel(c) : r.config_id, phaseOf(r), r.seed, null, r.steps_done, r.steps_requested, wallTime(r.wall_s),
      reasonKey(r).replace(/^\w+: /, ""), r.excluded ? `excluded by rule: ${r.excluded.rule}` : ""];
    const id = state.url ? rowAction(r.run_id, runHref(r), `Open run ${r.run_id}`) : r.run_id;
    return el("tr", {}, el("th", { scope: "row" }, id), ...cells.slice(1).map((v, j) => {
      const i = j + 1;
      return i === 4 ? el("td", {}, badge(r.status)) : el("td", { class: NUM.includes(i) ? "num" : null, text: String(v) });
    }));
  });
  const cut = runs.length > MAX_ROWS ? el("p", { class: "lede", text: `Showing the first ${fmt(MAX_ROWS, 4, true)} of ${plural(runs.length, "run")}; the download below has every run.` }) : null;
  $("runs").replaceChildren(...(cut ? [cut] : []),
    el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of runs" }, el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))),
    tableTwin({ caption: "runs (for download)", columns: RUN_CSV_COLUMNS, rows: runs.map(runCSVRow), numeric: [1, 2, 4, 5, 6], filename: `${state.slug}-runs.csv` }));
}

const RUN_CSV_COLUMNS = ["run", "config", "seed", "status", "steps done", "steps requested", "wall s", "reason",
  "error type", "error message", "commit", "phase", "tier", "cohort", "excluded by rule", "exclusion reason"];
const runCSVRow = (r) => [r.run_id, r.config_index, r.seed, r.status, r.steps_done, r.steps_requested, r.wall_s, r.reason,
  r.error?.type ?? "", r.error?.message ?? "", r.commit ?? "", r.phase ?? "", r.tier ?? "", r.cohort ?? "", r.excluded?.rule ?? "", r.excluded?.reason ?? ""];
const runHref = (r) => `${viewHref("run", state.url, r.config_id)}&run=${encodeURIComponent(r.run_id)}`;

// Every run as CSV, whatever the "Show" filter: the same columns and file name as the runs table's own download.
function downloadAllRuns() {
  const url = URL.createObjectURL(new Blob([toCSV(RUN_CSV_COLUMNS, state.m.runs.map(runCSVRow))], { type: "text/csv" }));
  const a = el("a", { href: url, download: `${state.slug}-runs.csv` });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// The next steps, under the summary counts (path map §2, Run accounting): the first run that did not complete, with
// why; when every run completed, as on the Summary (two or more families: compare them; else open the one). Download
// is an action on this page, so it is a button, offered for disk data too; the other steps need the data's address.
function drawNext() {
  const m = state.m;
  const download = { text: "Download all runs", onClick: downloadAllRuns, id: "download-runs" };
  if (!state.url) { nextSteps($("next"), { secondary: [download] }); return; }
  const compare = m.configs.length > 1 ? { text: "Compare its families", href: viewHref("families", state.url, null, m.configs), id: "compare-families" } : null;
  const notDone = m.runs.filter((r) => r.status !== "completed");
  const first = notDone[0];
  const primary = first ? { text: `Open run ${first.run_id}`, href: runHref(first), id: "open-run" }
    : compare ?? { text: "Open its family", href: viewHref("ensemble", state.url, m.configs[0].config_id), id: "open-family" };
  const why = first ? `${notDone.length} of ${plural(m.runs.length, "run")} did not complete. Run ${first.run_id} is the first of them (${first.status}).` : null;
  nextSteps($("next"), { primary, secondary: [primary === compare ? null : compare, download], why });
}

function drawExcluded() {
  const m = state.m;
  const ex = m.runs.filter((r) => r.excluded);
  if (!ex.length) { $("excluded").replaceChildren(el("p", { text: "No run is excluded by a rule." })); return; }
  const cols = ["run", "setting", "phase", "status", "rule", "reason"];
  const head = el("tr", {}, ...cols.map((h) => el("th", { scope: "col", text: h })));
  const body = ex.map((r) => {
    const c = m.configs.find((x) => x.config_id === r.config_id);
    return el("tr", {}, el("td", { text: r.run_id }), el("td", { text: c ? cfgLabel(c) : r.config_id }), el("td", { text: phaseOf(r) }),
      el("td", {}, badge(r.status)), el("td", { text: `excluded by rule: ${r.excluded.rule}` }), el("td", { text: r.excluded.reason ?? "no reason recorded" }));
  });
  $("excluded").replaceChildren(el("p", { text: `${plural(ex.length, "run")} of ${m.runs.length} ${ex.length === 1 ? "is" : "are"} excluded by a rule the ` +
    "record names. They stay in the lists of runs; whether the rates count them is chosen under Experiment." }),
    el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of runs excluded by a rule" },
      el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))));
}

const isCount = (v) => Number.isInteger(v) && v >= 0;

// Per setting: the scoped runs with a call record, the attempts they made (n), and each field's count (k) and share.
function llmStats() {
  const m = state.m;
  return m.configs.map((c) => {
    const runs = scoped(m.runs.filter((r) => r.config_id === c.config_id));
    const rec = runs.filter((r) => r.llm && isCount(r.llm.attempts));
    const n = rec.reduce((a, r) => a + r.llm.attempts, 0);
    const fields = LLM_FIELDS.map((f) => {
      const k = rec.reduce((a, r) => a + (isCount(r.llm[f.field]) ? r.llm[f.field] : 0), 0);
      const missing = rec.filter((r) => !isCount(r.llm[f.field])).length;
      const w = !f.countOnly && k <= n ? wilson(k, n) : { p: null, lo: null, hi: null };
      return { ...f, k, n, p: w.p, lo: w.lo, hi: w.hi, missing, over: !f.countOnly && k > n };
    });
    const sum = (key) => rec.reduce((a, r) => a + (isCount(r.llm[key]) ? r.llm[key] : 0), 0);
    const costRuns = runs.filter((r) => r.llm && typeof r.llm.cost_usd === "number" && Number.isFinite(r.llm.cost_usd));
    return { c, label: cfgLabel(c), runs, rec, noRecord: runs.length - rec.length, n, fields,
      partition: ["successes", "provider_or_transport_errors", "denied_before_provider", "unknown"].reduce((a, k) => a + sum(k), 0),
      model_calls: sum("model_calls"), cost: costRuns.reduce((a, r) => a + r.llm.cost_usd, 0), costRuns: costRuns.length,
      sources: [...new Set(costRuns.map((r) => r.llm.cost_source ?? "not recorded"))],
      served: [...new Set(runs.flatMap((r) => (Array.isArray(r.llm?.served_by) ? r.llm.served_by : []).map((x) => (Array.isArray(x) ? x.join(" / ") : String(x)))))] };
  });
}

const pct = (v) => (v === null ? "–" : `${fmt(v * 100, 3)}%`);

function llmTable(stats, group, label) {
  // The runs (the independent units) stand next to each count (UX-002).
  const cols = ["setting", "field", "count", "runs", "of attempts", "share", "low", "high"];
  const head = el("tr", {}, ...cols.map((h, i) => el("th", { scope: "col", class: i >= 2 ? "num" : null, text: h })));
  const body = stats.flatMap((s) => s.fields.filter((f) => f.group === group).map((f) => el("tr", { "data-field": f.field, "data-setting": s.c.config_id },
    el("td", { text: s.label }), el("td", {}, el("code", { text: f.field })), el("td", { class: "num", text: String(f.k) }),
    el("td", { class: "num", "data-col": "runs", text: f.missing ? `${s.rec.length} (${f.missing} without this field)` : String(s.rec.length) }),
    el("td", { class: "num", text: f.countOnly ? "–" : String(f.n) }),
    el("td", { class: "num", text: f.countOnly ? "count only" : f.over ? "exceeds the attempts" : pct(f.p) }),
    el("td", { class: "num", text: pct(f.lo) }), el("td", { class: "num", text: pct(f.hi) }))));
  return el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": `table: ${label}` },
    el("table", {}, el("thead", {}, head), el("tbody", {}, ...body)));
}

function drawLLM() {
  const m = state.m;
  const stats = llmStats();
  const notes = [];
  for (const s of stats) {
    if (s.noRecord) notes.push(`${s.label}: ${plural(s.noRecord, "run")} counted here ${s.noRecord === 1 ? "has" : "have"} no call record (or no attempts); left out of the shares.`);
    if (s.rec.length && s.partition !== s.n) notes.push(`${s.label}: successes, provider or transport errors, denials and unknown outcomes add up to ${s.partition}, not to the ${s.n} attempts. The counts are shown as recorded.`);
    if (s.fields.some((f) => f.over)) notes.push(`${s.label}: ${s.fields.filter((f) => f.over).map((f) => f.field).join(", ")} exceed the attempts, so no share is given for them.`);
  }
  const scope = scopeText(m.runs);
  if (scope) notes.push(scope.trim());
  $("llm-notices").replaceChildren(...notes.map((t) => el("p", { class: "notice", text: t })));
  $("llm-infra").replaceChildren(llmTable(stats, "infra", "infrastructure failures"));
  $("llm-unknown").replaceChildren(llmTable(stats, "unknown", "outcome unknown"));
  $("llm-replies").replaceChildren(llmTable(stats, "replies", "replies as recorded"));

  const field = $("llm-field").value || LLM_FIELDS[0].field;   // a count-only field is never offered for the chart
  const spec = LLM_FIELDS.find((f) => f.field === field);
  const rows = stats.map((s) => {
    const f = s.fields.find((x) => x.field === field);
    return { key: s.c.config_id, label: s.label, estimate: f.p, lo: f.lo, hi: f.hi, note: `${f.k} of ${f.n}`,
      tip: [s.label, `${field}: ${f.k} of ${f.n} attempts, in ${plural(s.rec.length, "run")}`, f.p === null ? "no share" : `${pct(f.p)} (${pct(f.lo)}–${pct(f.hi)})`] };
  });
  dotInterval($("llm-chart"), { rows, xLabel: `share of attempts: ${field}`, reference: 0, xFormat: d3.format(".0%") });
  $("llm-cap").textContent = `Dot: the share of each setting's attempts recorded as ${field} (${GROUP_NAMES[spec.group]}); line: ${WILSON_METHOD}; ` +
    "right: the count behind it. Attempts within a run are not independent, so these intervals are too narrow; the " +
    "table gives the runs behind each count. Settings are never added together." + scope;
  $("llm-twin").replaceChildren(tableTwin({ caption: "LLM call accounting by setting and field",
    columns: ["setting", "setting id", "group", "field", "count", "runs with a call record", "attempts", "share", "low", "high"],
    rows: stats.flatMap((s) => s.fields.map((f) => [s.label, s.c.config_id, GROUP_NAMES[f.group], f.field, f.k, s.rec.length, f.n,
      f.countOnly ? "count only" : f.p, f.lo, f.hi])),
    numeric: [4, 5, 6, 7, 8, 9], filename: `${state.slug}-llm-calls.csv` }));

  const cols = ["setting", "runs with a call record", "model_calls", "cost (USD)", "runs with a cost", "cost source", "served by"];
  const head = el("tr", {}, ...cols.map((h, i) => el("th", { scope: "col", class: [1, 2, 3, 4].includes(i) ? "num" : null, text: h })));
  const body = stats.map((s) => el("tr", {}, el("td", { text: s.label }), el("td", { class: "num", text: String(s.rec.length) }),
    el("td", { class: "num", text: String(s.model_calls) }), el("td", { class: "num", text: s.costRuns ? s.cost.toFixed(4) : "–" }),
    el("td", { class: "num", text: String(s.costRuns) }), el("td", { text: s.sources.join(", ") || "–" }), el("td", { text: s.served.join("; ") || "not recorded" })));
  $("llm-cost").replaceChildren(el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table: cost and calls" },
    el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))));
  const total = stats.reduce((a, s) => a + s.cost, 0), costRuns = stats.reduce((a, s) => a + s.costRuns, 0);
  const counted = stats.reduce((a, s) => a + s.runs.length, 0);
  // Cost is shown per setting in its table; a total is only an accounting sum, never a comparison of settings (UX-003).
  // One sentence (UX-109): "...: $0.1284, from the 6 of 6 runs with a recorded cost."
  $("llm-cost-total").textContent = (costRuns
    ? `${COST_SUM_LABEL}: $${total.toFixed(4)}, from the ${costRuns} of ${plural(counted, "run")} with a recorded cost.`
    : `${COST_SUM_LABEL}: none recorded in the ${plural(counted, "run")} counted here.`) +
    " A run without a recorded cost adds nothing; it is not counted as zero cost.";
}
