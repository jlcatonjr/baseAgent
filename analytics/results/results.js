// Results browser: registered results folders -> experiments -> families and runs, with a basket of families to
// compare across experiments. Needs the read-only results server (python -m baseagent.analytics.results serve).
// Two views on one page, chosen by the address (UX-004): a folder's experiments (#root=<id>) or one experiment
// (#root=<id>&exp=<rel>). Experiment names are real links, so Back, reload, a new tab and a shared link all work.
import { api, configLabels, openManifest, UrlSource } from "../lib/load.js";
import { contextBar, crumbsOnly, resultsHref, viewHref } from "../lib/context.js";
import { missingFolderNodes, substituted, badge, BASKET_KEY, clearReleases, codeOf, dataLine, drawCompareNav, el, fitChoice, fmt, initHeader, nextSteps, plural, read, readBasket, ROOT_KEY, rowAction, showRelease, status, store, utcDate } from "../lib/ui.js";

const $ = (id) => document.getElementById(id);
const MAX_RUN_ROWS = 200;   // runs listed on screen at most (UX-012); Run accounting lists and downloads them all
const state = { roots: [], root: null, exps: [], exp: null, man: null, basket: readBasket() };

initHeader();
$("filter").addEventListener("input", drawExperiments);
$("root").addEventListener("change", () => { location.hash = new URLSearchParams({ root: $("root").value }).toString(); });
$("run-family").addEventListener("change", drawRuns);
$("clear-basket").addEventListener("click", () => { state.basket = []; saveBasket(); drawBasket(); if (state.man) drawFamilies(); });
// Focus moves to the experiment's heading only when the reader moves within the page, not on arriving by a link
// (UX-036): arriving, they start at the top with the skip link.
addEventListener("hashchange", () => { state.moved = true; route().catch(fail); });
drawBasket();
start();

function saveBasket() { store(BASKET_KEY, JSON.stringify(state.basket)); drawCompareNav(state.basket); }
// An error shows where the reader is looking (UX-029): in the experiment view when one is open, else in the list's status.
function fail(e) {
  if (state.exp) {
    $("detail-status").textContent = `Could not open ${state.exp.name}: ${e.message}.`;
    $("detail-status").hidden = false;
    state.man = null;
    drawNext();   // unreadable: the way back, as for a withheld or unfinished experiment
  }
  else status($("status"), `Could not read the folder: ${e.message}`, "error");
}
const hashParams = () => new URLSearchParams(location.hash.slice(1));

async function start() {
  try {
    const { roots, selected } = await api("roots");
    state.roots = roots;
    state.registrySelected = selected;
    if (!roots.length) {
      status($("status"), "No results folder is registered. Add one with the command under \"Folder path, and adding or removing folders\".", "warn");
      $("howto").open = true;
      return;
    }
    $("root").replaceChildren(...roots.map((r) => el("option", { value: r.id, text: `${r.label}${r.available ? "" : " (missing)"}` })));
    fitChoice($("root"));
    await route();
  } catch (e) {
    status($("status"), e.message === "no-server"
      ? "This page needs the results server, which reads your registered folders: python -m baseagent.analytics.results serve"
      : `Could not list the folders: ${e.message}`, "error");
  }
}

// The folder named in the address (by id or label), else this viewer's last, else the registry's default, else the first.
function wantedRoot() {
  const h = hashParams().get("root");
  const byHash = state.roots.find((r) => r.id === h || r.label === h);
  if (byHash) return byHash.id;
  const saved = read(ROOT_KEY);
  if (state.roots.some((r) => r.id === saved)) return saved;
  return state.roots.some((r) => r.id === state.registrySelected) ? state.registrySelected : state.roots[0].id;
}

async function route() {
  if (!state.roots.length) return;
  const id = wantedRoot();
  if (!state.root || state.root.id !== id) await selectRoot(id);
  const rel = hashParams().get("exp");
  const e = rel === null ? null : state.exps.find((x) => x.rel === rel);
  // An address naming a folder or experiment that isn't there says so (UX-217), rather than show another silently.
  const h = hashParams().get("root");
  substituted(h !== null && !state.roots.some((r) => r.id === h || r.label === h) ? `No results folder "${h}" is registered; showing ${state.root.label}.`
    : rel !== null && !e ? `There is no experiment "${rel}" in ${state.root.label}; showing its list.` : null);
  if (e) return openExperiment(e).catch(fail);
  showList();
}

async function selectRoot(id) {
  state.root = state.roots.find((r) => r.id === id);
  $("root").value = id;
  store(ROOT_KEY, id);
  $("root-path").textContent = `${state.root.path}${state.root.available ? "" : " (this folder is missing)"}`;
  const def = state.roots.find((r) => r.id === state.registrySelected);
  $("root-notices").replaceChildren(...(def && def.id !== id
    ? [el("p", { class: "notice info", text: `Your last choice is shown. New viewers start in ${def.label}.` })] : []));
  const { experiments } = await api(`experiments?root=${encodeURIComponent(id)}`);
  state.exps = experiments;
  drawExperiments();
  if (!state.root.available) status($("status"), `Folder ${state.root.label} is missing.`, "warn");   // else drawExperiments counts
}

function showList() {
  const moved = !$("detail").hidden;
  state.exp = null;
  state.man = null;
  $("detail").hidden = true;
  $("list-view").hidden = false;
  clearReleases();
  dataLine(null, null);
  crumbsOnly([["Results", "../results/index.html"], [`folder ${state.root.label}`, null]]);
  document.querySelector("header h1").textContent = "Results";
  $("exp-nav").hidden = true;
  document.title = `${state.root.label} · Results · baseAgent analytics`;
  if (moved && state.moved) $("root-h").focus();
}

// "pilot (4), main (4)": each value of a run field with its number of runs, in first-seen order (metaplan P5).
function tally(runs, key) {
  const n = new Map();
  for (const r of runs) if (r[key] !== null && r[key] !== undefined) n.set(String(r[key]), (n.get(String(r[key])) ?? 0) + 1);
  return [...n].map(([v, k]) => `${v} (${k})`).join(", ");
}

const manifestUrl = (rootId, rel) => `../api/file/${rootId}/${rel === "." ? "" : `${rel}/`}manifest.json`;
const counts = (c) => (c ? `${c.completed} / ${c.censored} / ${c.failed}` : "–");

function drawExperiments() {
  const f = $("filter").value.trim().toLowerCase();
  const rows = state.exps.filter((e) => !f || [e.name, e.model, ...(e.tags ?? [])].some((v) => String(v ?? "").toLowerCase().includes(f)));
  // `narrow`: columns dropped below 600 px (UX-017), where status and runs matter more than the date and tags.
  const cols = [["experiment"], ["model", "narrow"], ["started", "narrow"], ["status"], ["runs"], ["design (settings × seeds)", "narrow"], ["tags", "narrow"]];
  const head = el("tr", {}, ...cols.map(([c, k]) => el("th", { scope: "col", class: k ?? null, text: c })));
  const body = rows.map((e) => el("tr", {},
    el("th", { scope: "row" }, rowAction(e.name, `#${new URLSearchParams({ root: state.root.id, exp: e.rel })}`)),
    el("td", { class: "narrow", text: e.model ?? "–" }), el("td", { class: "narrow", text: e.started ? utcDate(e.started) : "–" }),
    el("td", { text: e.status }), el("td", { text: e.runs ? `${fmt(e.runs, 4, true)} (${counts(e.counts).replace(/ /g, "")})` : "–" }),
    el("td", { class: "narrow", text: e.configs ? `${e.configs} × ${e.seeds}` : "–" }), el("td", { class: "narrow", text: (e.tags ?? []).join(", ") })));
  // The status counts what is shown (UX-222), and names the filter when one is set.
  if (state.root.available) status($("status"), f ? `Showing ${rows.length} of ${plural(state.exps.length, "experiment")} (filter: ${f}).` : `${state.root.label}: ${plural(state.exps.length, "experiment")}.`);
  $("experiments").replaceChildren(rows.length
    ? el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of experiments" }, el("table", { class: "exps" }, el("thead", {}, head), el("tbody", {}, ...body)))
    : el("p", { class: "empty-state" }, ...(f ? ["No experiment matches the filter."] : state.root.available ? ["No experiments in this folder yet."] : missingFolderNodes(state.root))));
}

async function openExperiment(e) {
  state.exp = e;
  $("list-view").hidden = true;
  $("detail").hidden = false;
  document.querySelector("header h1").textContent = e.name;   // the heading names what is open (UX-228)
  $("detail-h").replaceChildren(el("span", { class: "skip", text: `${e.name}: ` }), "Summary");   // focus lands here (UX-241)
  $("basket-status").textContent = "";   // the last "Added …" was said about another experiment (UX-230)
  const notes = [];
  const withheld = /^withheld/.test(e.status ?? "");
  if (withheld) notes.push(`This experiment is withheld (${e.status.replace(/^withheld:\s*/, "")}). ${e.status_note ?? "Its data is served only while its release verifies"}, so nothing of it is shown.`);
  else if (!e.finished) notes.push(`This experiment is ${e.status}: ${e.status_note ?? "it has no manifest"}. There is nothing to analyse yet.`);
  if (!e.recorded) notes.push("Found by discovery: it has no experiment.json, so no name, question or notes were recorded.");
  $("detail-notices").replaceChildren(...notes.map((t) => el("p", { class: "notice", text: t })));
  const kv = [["Folder", e.rel === "." ? state.root.label : `${state.root.label} › ${e.rel.split("/").pop()}`], ["Question", e.question ?? "not recorded"], ["Notes", e.notes ?? "none"],
    ["Model", e.model ?? "–"], ["Design", e.design_kind ? `${e.design_kind === "rows" ? "" : `${e.design_kind}: `}${plural(e.configs, "setting")} × ${plural(e.seeds, "seed")}` : "–"],
    ["Runs", e.counts ? `${fmt(e.runs ?? 0, 4, true)}: ${e.counts.completed} completed, ${e.counts.censored} stopped early (censored), ${e.counts.failed} failed` : fmt(e.runs ?? 0, 4, true)], ["Commit", e.commit ?? "unknown"], ["Tags", (e.tags ?? []).join(", ") || "none"],
    ...(e.study ? [["Study", e.study]] : []), ...(e.supersedes ? [["Supersedes", e.supersedes]] : [])];
  // Withheld: only what the folder says about itself; no run counts, model or design, which would read as measured.
  const shown = withheld ? [["Folder", kv[0][1]], ["Runs", "withheld"], ...kv.filter(([k]) => ["Question", "Tags", "Study", "Supersedes"].includes(k))] : kv;
  $("detail-meta").replaceChildren(...shown.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  $("families").replaceChildren();
  $("runs").replaceChildren();
  $("detail-next").replaceChildren();
  state.man = null;
  clearReleases();
  dataLine(null, null);
  document.title = `${e.name} · Results · baseAgent analytics`;
  const finished = !!e.finished;
  for (const id of ["fam-h", "basket-panel", "runs-h", "runs"]) $(id).hidden = !finished;
  $("run-family").closest("label").hidden = true;
  $("detail-status").hidden = true;
  if (state.moved) $("detail-h").focus();
  // The folder crumb is the way back to the list (it replaces "All experiments in …"); contextBar redraws it once the
  // manifest is read, and until then (or if it can't be read) this one stands.
  crumbsOnly([["Results", "../results/index.html"], [`folder ${state.root.label}`, resultsHref(state.root.id)], [e.name, null]]);
  if (!finished) {
    $("exp-nav").hidden = true;
    $("fam-h").nextElementSibling.hidden = true;
    drawNext();
    return;
  }
  $("fam-h").nextElementSibling.hidden = false;
  const url = manifestUrl(state.root.id, e.rel);
  state.manUrl = url;
  state.man = await openManifest(new UrlSource(url), "manifest.json");
  showRelease(state.man);
  dataLine(e.name, codeOf(state.man));   // the name only (UX-107); the folder is in the Folder row
  await contextBar({ view: "overview", url, name: e.name, configs: state.man.configs, runs: state.man.runs });
  const runs = state.man.runs;
  const extra = [["Phase", e.phase ?? state.man.phase ?? (tally(runs, "phase") || "not recorded")]];
  if (runs.some((r) => r.tier !== null)) extra.push(["Tier", tally(runs, "tier")]);
  if (runs.some((r) => r.cohort !== null)) extra.push(["Cohort", tally(runs, "cohort")]);
  // The Data line names a code identity when the runs record one (UX-103), so the details give it too.
  const ids = [...new Set(runs.map((r) => r.code_identity).filter(Boolean))];
  if (ids.length) extra.push(["Code identity", ids.map((h) => h.slice(0, 12)).join(", ")]);
  const ex = runs.filter((r) => r.excluded).length;
  if (ex) extra.push(["Excluded by a rule", `${plural(ex, "run")} (see Run accounting)`]);
  $("detail-meta").append(...extra.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  if (new Set(runs.map((r) => r.phase)).size > 1) {
    $("detail-notices").append(el("p", { class: "notice", text: "This experiment's runs come from more than one phase. The family pages compute " +
      "within one phase at a time and say so; runs of different phases are never pooled." }));
  }
  drawFamilies();
  drawNext();
}

// The Summary's next steps (path map §2), under the summary list. Finished: the primary depends on the data (runs not
// completed, then two or more families, else the one family), the other two follow, and Versions when the experiment
// has a study or supersedes another. Two or more families chosen in the tray: its "Compare these N families" is the
// one primary, so these drop to secondary. Withheld, unfinished or unreadable: the way back to the list.
function drawNext() {
  const e = state.exp, m = state.man;
  if (!e) return;
  const versions = { text: "Open in Versions", href: `../versions/index.html?${new URLSearchParams({ root: state.root.id })}`, id: "versions" };
  if (!m) {
    nextSteps($("detail-next"), { primary: { text: "Back to all experiments", href: `#${new URLSearchParams({ root: state.root.id })}`, id: "back" },
      secondary: [e.study ? versions : null] });
    return;
  }
  const n = { completed: 0, censored: 0, failed: 0 };
  m.runs.forEach((r) => { n[r.status] = (n[r.status] ?? 0) + 1; });
  const open = m.runs.length - n.completed;
  const acc = { text: "Open run accounting", href: viewHref("accounting", state.manUrl), id: "accounting" };
  const fams = m.configs.length > 1 ? { text: "Compare its families", href: viewHref("families", state.manUrl, null, m.configs), id: "compare-families" } : null;
  // one family: open it; several: go to the families table, where each is offered (UX-271: never an arbitrary one)
  const fam = m.configs.length === 1 ? { text: "Open its family", href: viewHref("ensemble", state.manUrl, m.configs[0].config_id), id: "family" }
    : m.configs.length ? { text: "Choose a family", id: "family", onClick: () => { const a = document.querySelector("#families .row-action"); a?.scrollIntoView({ block: "center" }); a?.focus(); } } : null;
  const order = open ? [acc, fams, fam] : fams ? [fams, acc, fam] : [fam, acc];
  const steps = [...order.filter(Boolean), e.study || e.supersedes ? versions : null].filter(Boolean);
  const tray = state.basket.length >= 2;
  const why = open && !tray ? `${open} of ${plural(m.runs.length, "run")} did not complete: ${n.censored} stopped early (censored), ${n.failed} failed.` : null;
  nextSteps($("detail-next"), tray ? { secondary: steps } : { primary: steps[0], secondary: steps.slice(1), why });
}

function drawFamilies() {
  const m = state.man;
  const { labels } = configLabels(m.configs);
  const opt = [["phase", "phase"], ["tier", "tier"], ["cohort", "cohort"]].filter(([k]) => m.runs.some((r) => r[k] !== null));
  const cols = ["family (setting)", "runs", "completed / censored / failed", ...opt.map(([, h]) => h), "replay", "compare"];
  const head = el("tr", {}, ...cols.map((c) => el("th", { scope: "col", text: c })));
  const body = m.configs.map((c) => {
    const runs = m.runs.filter((r) => r.config_id === c.config_id);
    const k = { completed: 0, censored: 0, failed: 0 };
    runs.forEach((r) => k[r.status]++);
    const label = labels.get(c.config_id);
    const inBasket = state.basket.some((b) => b.manifest === state.manUrl && b.config === c.config_id);
    const box = el("input", { type: "checkbox", "aria-label": `compare ${label}`, checked: inBasket });
    box.addEventListener("change", () => {
      state.basket = state.basket.filter((b) => !(b.manifest === state.manUrl && b.config === c.config_id));
      if (box.checked) state.basket.push({ manifest: state.manUrl, config: c.config_id, label: `${state.exp.name}: ${label}` });
      saveBasket();
      drawBasket();
      const n = state.basket.length;
      $("basket-status").textContent = `${box.checked ? "Added" : "Removed"} ${label}.`;
    });
    // The family's name opens it; the row header gives every link in the row its context (UX-011).
    return el("tr", {}, el("th", { scope: "row" }, rowAction(label, viewHref("ensemble", state.manUrl, c.config_id))),
      el("td", { class: "num", text: fmt(runs.length, 4, true) }),
      el("td", { text: `${k.completed} / ${k.censored} / ${k.failed}` }), ...opt.map(([key]) => el("td", { text: tally(runs, key) || "–" })),
      replayCell(c, label),
      el("td", {}, el("label", { class: "check" }, box, el("span", { "aria-hidden": "true", text: "compare" }))));
  });
  $("families").replaceChildren(el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of families" },
    el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))));
  // More runs than fit on screen: start from the first family, so the list is one family's runs (UX-012).
  const big = m.runs.length > MAX_RUN_ROWS;
  $("run-family").replaceChildren(...(big ? [] : [el("option", { value: "", text: "all families" })]),
    ...m.configs.map((c) => el("option", { value: c.config_id, text: labels.get(c.config_id) })));
  // One family: "all families" is that family, so there is nothing to choose (UX-101).
  $("run-family").closest("label").hidden = m.configs.length < 2;
  drawRuns();
}

// The replay link of one family, saying so when no run of it saved a trace (UX-227: depth visible before it is entered).
function replayCell(c, label) {
  const none = !state.man.runs.some((r) => r.config_id === c.config_id && r.files?.trace);
  return el("td", {}, none ? el("span", { class: "muted", text: "no traces" })
    : rowAction("Replay seeds", viewHref("replay", state.manUrl, c.config_id), `Replay seeds of ${label}`));
}

function drawRuns() {
  const m = state.man;
  if (!m) return;
  const f = $("run-family").value;
  const { labels } = configLabels(m.configs);
  const runs = m.runs.filter((r) => !f || r.config_id === f);
  const head = el("tr", {}, ...["run", "family (setting)", "seed", "status", "reason"].map((c) => el("th", { scope: "col", text: c })));
  const body = runs.slice(0, MAX_RUN_ROWS).map((r) => el("tr", {},
    el("th", { scope: "row" }, rowAction(r.run_id, `../run/index.html?${new URLSearchParams({ manifest: state.manUrl, run: r.run_id })}`, `Open run ${r.run_id}`)),
    el("td", { text: labels.get(r.config_id) }), el("td", { class: "num", text: String(r.seed) }), el("td", {}, badge(r.status)), el("td", { text: r.reason })));
  // The cap note's step is a secondary button beside it, not a link in the sentence.
  const cut = runs.length > MAX_RUN_ROWS
    ? [el("p", { class: "lede", text: `Showing the first ${MAX_RUN_ROWS} of ${plural(runs.length, "run")}. Run accounting lists every run and downloads them.` }),
      el("p", {}, el("a", { class: "cta secondary", href: viewHref("accounting", state.manUrl), "data-step": "all-runs", text: "See all runs" }))] : [];
  $("runs").replaceChildren(...cut, el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of runs" },
    el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))));
}

function drawBasket() {
  const b = state.basket;
  $("basket").replaceChildren(...b.map((x, i) => {
    const rm = el("button", { type: "button", class: "linkish", text: "remove", "aria-label": `remove ${x.label}` });
    rm.addEventListener("click", () => { state.basket.splice(i, 1); saveBasket(); drawBasket(); if (state.man) drawFamilies(); });
    return el("li", {}, `${x.label} `, rm);
  }));
  $("basket-empty").textContent = b.length === 1 ? "One family chosen; choose at least one more to compare." :
    "None chosen. Tick \"compare\" beside two or more families; they may come from different experiments.";
  $("basket-empty").hidden = b.length > 1;
  const link = $("compare-link");
  link.hidden = b.length < 2;
  drawNext();   // the tray's compare is the one primary while it shows
  $("clear-basket").hidden = b.length === 0;
  link.textContent = `Compare these ${b.length} families`;
  link.href = `../families/index.html?${b.map((x) => `f=${encodeURIComponent(`${x.manifest}|${x.config}`)}`).join("&")}`;
}
