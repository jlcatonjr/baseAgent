// Results browser: registered results folders -> experiments -> families and runs, with a basket of families to
// compare across experiments. Needs the read-only results server (python -m baseagent.analytics.results serve).
import { configLabels, openManifest, UrlSource } from "../lib/load.js";
import { badge, clearReleases, codeOf, dataLine, el, fitChoice, initTheme, plural, showRelease, status, utcDate } from "../lib/ui.js";

const $ = (id) => document.getElementById(id);
const ROOT_KEY = "baseagent-analytics-root";
const BASKET_KEY = "baseagent-analytics-basket";
const state = { roots: [], root: null, exps: [], exp: null, man: null, basket: loadBasket() };

initTheme($("theme"));
$("filter").addEventListener("input", drawExperiments);
$("root").addEventListener("change", () => selectRoot($("root").value));
$("run-family").addEventListener("change", drawRuns);
$("clear-basket").addEventListener("click", () => { state.basket = []; saveBasket(); drawBasket(); if (state.man) drawFamilies(); });
drawBasket();
start();

function store(key, value) { try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch { /* per-viewer only */ } }
function read(key) { try { return localStorage.getItem(key); } catch { return null; } }
function loadBasket() { try { const b = JSON.parse(read(BASKET_KEY) ?? "[]"); return Array.isArray(b) ? b.filter((x) => x && x.manifest && x.config) : []; } catch { return []; } }
function saveBasket() { store(BASKET_KEY, JSON.stringify(state.basket)); }

async function api(path) {
  const r = await fetch(`../api/${path}`, { cache: "no-store" });
  if (!r.ok) throw new Error(r.status === 404 && path === "roots" ? "no-server" : `the server answered ${r.status}`);
  return r.json();
}

async function start() {
  try {
    const { roots, selected } = await api("roots");
    state.roots = roots;
    if (!roots.length) {
      status($("status"), "No results folder is registered. Add one with the command under \"Add or remove folders\".", "warn");
      $("howto").open = true;
      return;
    }
    $("root").replaceChildren(...roots.map((r) => el("option", { value: r.id, text: `${r.label}${r.available ? "" : " (missing)"}` })));
    fitChoice($("root"));
    const saved = read(ROOT_KEY);
    state.registrySelected = selected;
    await selectRoot(roots.some((r) => r.id === saved) ? saved : roots.some((r) => r.id === selected) ? selected : roots[0].id);
    const want = new URLSearchParams(location.hash.slice(1)).get("exp");   // the experiment open before Back or a reload
    const e = state.exps.find((x) => x.rel === want);
    if (e) await openExperiment(e);
  } catch (e) {
    status($("status"), e.message === "no-server"
      ? "This page needs the results server, which reads your registered folders: python -m baseagent.analytics.results serve"
      : `Could not list the folders: ${e.message}`, "error");
  }
}

async function selectRoot(id) {
  state.root = state.roots.find((r) => r.id === id);
  $("root").value = id;
  store(ROOT_KEY, id);
  $("root-path").textContent = `${state.root.path}${state.root.available ? "" : " (this folder is missing)"}`;
  const def = state.roots.find((r) => r.id === state.registrySelected);
  $("root-notices").replaceChildren(...(def && def.id !== id
    ? [el("p", { class: "notice info", text: `This browser remembers your last choice. The registry's default (roots select) is ${def.label}.` })] : []));
  $("detail").hidden = true;
  clearReleases();
  dataLine(null, null);
  const { experiments } = await api(`experiments?root=${encodeURIComponent(id)}`);
  state.exps = experiments;
  $("exp-panel").hidden = false;
  drawExperiments();
  status($("status"), `${state.root.label}: ${plural(experiments.length, "experiment")}.`);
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
  const cols = ["experiment", "model", "started", "status", "runs (done / censored / failed)", "design (settings × seeds)", "tags"];
  const head = el("tr", {}, ...cols.map((c) => el("th", { scope: "col", text: c })));
  const body = rows.map((e) => {
    const open = el("button", { type: "button", class: "linkish", text: e.name });
    open.addEventListener("click", () => openExperiment(e));
    return el("tr", {}, el("td", {}, open), el("td", { text: e.model ?? "–" }), el("td", { text: e.started ? utcDate(e.started) : "–" }),
      el("td", { text: e.status }), el("td", { text: e.runs ? `${e.runs} (${counts(e.counts).replace(/ /g, "")})` : "–" }),
      el("td", { text: e.configs ? `${e.configs} × ${e.seeds}` : "–" }), el("td", { text: (e.tags ?? []).join(", ") }));
  });
  $("experiments").replaceChildren(rows.length
    ? el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of experiments" }, el("table", {}, el("thead", {}, head), el("tbody", {}, ...body)))
    : el("p", { class: "empty-state", text: f ? "No experiment matches the filter." : "No experiments in this folder yet." }));
}

async function openExperiment(e) {
  state.exp = e;
  history.replaceState(null, "", `#exp=${encodeURIComponent(e.rel)}`);
  $("detail").hidden = false;
  $("detail-h").textContent = e.name;
  const notes = [];
  if (!e.finished) notes.push(`This experiment is ${e.status}: ${e.status_note ?? "it has no manifest"}. There is nothing to analyse yet.`);
  if (!e.recorded) notes.push("Found by discovery: it has no experiment.json, so no name, question or notes were recorded.");
  $("detail-notices").replaceChildren(...notes.map((t) => el("p", { class: "notice", text: t })));
  const kv = [["Folder", `${state.root.label} / ${e.rel}`], ["Question", e.question ?? "not recorded"], ["Notes", e.notes ?? "none"],
    ["Model", e.model ?? "–"], ["Design", e.design_kind ? `${e.design_kind}: ${plural(e.configs, "setting")} × ${plural(e.seeds, "seed")}` : "–"],
    ["Runs", `${e.runs ?? 0} (completed / censored / failed: ${counts(e.counts)})`], ["Commit", e.commit ?? "unknown"], ["Tags", (e.tags ?? []).join(", ") || "none"],
    ...(e.study ? [["Study", e.study]] : []), ...(e.supersedes ? [["Supersedes", e.supersedes]] : [])];
  $("detail-meta").replaceChildren(...kv.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  $("families").replaceChildren();
  $("runs").replaceChildren();
  state.man = null;
  clearReleases();
  dataLine(null, null);
  if (!e.finished) { $("detail-links").replaceChildren(); return; }
  const url = manifestUrl(state.root.id, e.rel);
  state.manUrl = url;
  state.man = await openManifest(new UrlSource(url), "manifest.json");
  showRelease(state.man);
  dataLine(e.name, codeOf(state.man));   // the name only (UX-107); the folder is in the Folder row
  const runs = state.man.runs;
  const extra = [["Phase", e.phase ?? state.man.phase ?? (tally(runs, "phase") || "not recorded")]];
  if (runs.some((r) => r.tier !== null)) extra.push(["Tier", tally(runs, "tier")]);
  if (runs.some((r) => r.cohort !== null)) extra.push(["Cohort", tally(runs, "cohort")]);
  // The Data line names a code identity when the runs record one (UX-103), so the details give it too.
  const ids = [...new Set(runs.map((r) => r.code_identity).filter(Boolean))];
  if (ids.length) extra.push(["Code identity", ids.map((h) => h.slice(0, 12)).join(", ")]);
  const ex = runs.filter((r) => r.excluded).length;
  if (ex) extra.push(["Excluded by a rule", `${plural(ex, "run")} (see run accounting)`]);
  $("detail-meta").append(...extra.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  if (new Set(runs.map((r) => r.phase)).size > 1) {
    $("detail-notices").append(el("p", { class: "notice", text: "This experiment's runs come from more than one phase. The family pages compute " +
      "within one phase at a time and say so; runs of different phases are never pooled." }));
  }
  $("detail-links").replaceChildren(el("a", { href: `../accounting/index.html?manifest=${encodeURIComponent(url)}`, text: "Run accounting for this experiment" }));
  drawFamilies();
  $("detail").scrollIntoView({ block: "start" });
}

function drawFamilies() {
  const m = state.man;
  const { labels } = configLabels(m.configs);
  const opt = [["phase", "phase"], ["tier", "tier"], ["cohort", "cohort"]].filter(([k]) => m.runs.some((r) => r[k] !== null));
  const cols = ["setting", "runs", "completed / censored / failed", ...opt.map(([, h]) => h), "one family", "seeds side by side", "add to comparison"];
  const head = el("tr", {}, ...cols.map((c) => el("th", { scope: "col", text: c })));
  const body = m.configs.map((c) => {
    const runs = m.runs.filter((r) => r.config_id === c.config_id);
    const k = { completed: 0, censored: 0, failed: 0 };
    runs.forEach((r) => k[r.status]++);
    const q = `manifest=${encodeURIComponent(state.manUrl)}&config=${c.config_id}`;
    const inBasket = state.basket.some((b) => b.manifest === state.manUrl && b.config === c.config_id);
    const box = el("input", { type: "checkbox", "aria-label": `add ${labels.get(c.config_id)} to comparison`, checked: inBasket });
    box.addEventListener("change", () => {
      state.basket = state.basket.filter((b) => !(b.manifest === state.manUrl && b.config === c.config_id));
      if (box.checked) state.basket.push({ manifest: state.manUrl, config: c.config_id, label: `${state.exp.name}: ${labels.get(c.config_id)}` });
      saveBasket();
      drawBasket();
      const n = state.basket.length;
      $("basket-status").textContent = `${box.checked ? "Added" : "Removed"} ${labels.get(c.config_id)}. ${plural(n, "family", "families")} chosen` +
        (n === 1 ? "; choose at least one more to compare." : n > 1 ? "; see \"Families to compare\"." : ".");
    });
    return el("tr", {}, el("td", { text: labels.get(c.config_id) }), el("td", { class: "num", text: String(runs.length) }),
      el("td", { text: `${k.completed} / ${k.censored} / ${k.failed}` }), ...opt.map(([key]) => el("td", { text: tally(runs, key) || "–" })),
      el("td", {}, el("a", { href: `../ensemble/index.html?${q}`, text: "Open family" })),
      el("td", {}, el("a", { href: `../replay/index.html?${q}`, text: "Replay seeds" })), el("td", {}, box));
  });
  $("families").replaceChildren(el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of families" },
    el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))));
  $("run-family").replaceChildren(el("option", { value: "", text: "all families" }),
    ...m.configs.map((c) => el("option", { value: c.config_id, text: labels.get(c.config_id) })));
  // One family: "all families" is that family, so there is nothing to choose (UX-101).
  $("run-family").closest("label").hidden = m.configs.length < 2;
  drawRuns();
}

function drawRuns() {
  const m = state.man;
  if (!m) return;
  const f = $("run-family").value;
  const { labels } = configLabels(m.configs);
  const runs = m.runs.filter((r) => !f || r.config_id === f);
  const head = el("tr", {}, ...["run", "setting", "seed", "status", "reason", "open"].map((c) => el("th", { scope: "col", text: c })));
  const body = runs.map((r) => el("tr", {}, el("td", { text: r.run_id }), el("td", { text: labels.get(r.config_id) }),
    el("td", { class: "num", text: String(r.seed) }), el("td", {}, badge(r.status)), el("td", { text: r.reason }),
    el("td", {}, el("a", { href: `../run/index.html?manifest=${encodeURIComponent(state.manUrl)}&run=${encodeURIComponent(r.run_id)}`, text: `Open run ${r.run_id}` }))));
  $("runs").replaceChildren(el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": "table of runs" },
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
    "None chosen. Check \"add to comparison\" beside two or more families; they may come from different experiments.";
  $("basket-empty").hidden = b.length > 1;
  const link = $("compare-link");
  link.hidden = b.length < 2;
  $("clear-basket").hidden = b.length === 0;
  link.textContent = `Compare these ${b.length} families`;
  link.href = `../families/index.html?${b.map((x) => `f=${encodeURIComponent(`${x.manifest}|${x.config}`)}`).join("&")}`;
}
