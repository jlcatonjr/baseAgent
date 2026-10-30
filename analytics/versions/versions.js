// Versions (P7): the experiments of a registered results folder, grouped by `study`, with lineage chains built from
// `supersedes` (experiment ids), each experiment's code identity, and the determinism and regression checks its
// manifest records, shown verbatim. Needs the read-only results server (python -m baseagent.analytics.results serve).
// The page compares code identities for equality only; it runs no check and computes no verdict.
import { queryParam } from "../lib/load.js";
import { el, initTheme, plural, status, tableTwin } from "../lib/ui.js";

const $ = (id) => document.getElementById(id);
const ROOT_KEY = "baseagent-analytics-root";   // shared with the results page: one remembered folder per viewer
const NO_STUDY = "No study recorded";
const state = { roots: [], root: null, exps: [], code: new Map() };

initTheme($("theme"));
$("root").addEventListener("change", () => selectRoot($("root").value).catch(fail));
start();

function store(v) { try { localStorage.setItem(ROOT_KEY, v); } catch { /* per-viewer only */ } }
function read() { try { return localStorage.getItem(ROOT_KEY); } catch { return null; } }
function fail(e) { status($("status"), `Could not read the folder: ${e.message}`, "error"); }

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
      status($("status"), "No results folder is registered. Add one with: python -m baseagent.analytics.results roots add PATH --label NAME", "warn");
      return;
    }
    $("root").replaceChildren(...roots.map((r) => el("option", { value: r.id, text: `${r.label}${r.available ? "" : " (missing)"}` })));
    let want = null;
    try { want = queryParam("root"); } catch { /* an absolute ?root= is ignored */ }
    const byParam = roots.find((r) => r.id === want || r.label === want);
    const saved = read();
    await selectRoot(byParam ? byParam.id : roots.some((r) => r.id === saved) ? saved : roots.some((r) => r.id === selected) ? selected : roots[0].id);
  } catch (e) {
    status($("status"), e.message === "no-server"
      ? "This page needs the results server, which reads your registered folders: python -m baseagent.analytics.results serve"
      : `Could not list the folders: ${e.message}`, "error");
  }
}

// An experiment's id is its folder's name (what `record` writes as `id` and what `supersedes` names).
const expId = (e) => (e.rel === "." ? "." : e.rel.split("/").pop());

async function selectRoot(id) {
  state.root = state.roots.find((r) => r.id === id);
  $("root").value = id;
  store(id);
  $("root-path").textContent = `${state.root.path}${state.root.available ? "" : " (this folder is missing)"}`;
  status($("status"), "Reading the experiments…");
  const { experiments } = await api(`experiments?root=${encodeURIComponent(id)}`);
  state.exps = experiments;
  state.code = new Map(await Promise.all(experiments.filter((e) => e.finished).map(async (e) => [e.rel, await codeOf(e)])));
  draw();
  const studies = new Set(experiments.map((e) => e.study ?? NO_STUDY));
  status($("status"), `${state.root.label}: ${plural(experiments.length, "experiment")} in ${plural(studies.size, "study", "studies")}.`);
}

// The manifest's code block: {identity, files} when the spec listed its code files, else identity null.
async function codeOf(e) {
  try {
    const r = await fetch(`../api/file/${state.root.id}/${e.rel === "." ? "" : `${e.rel}/`}manifest.json`, { cache: "no-store" });
    if (!r.ok) return { identity: null, files: 0, error: `HTTP ${r.status}` };
    const m = await r.json();
    const c = m && typeof m.code === "object" && m.code ? m.code : {};
    return { identity: typeof c.identity === "string" ? c.identity : null,
      files: c.files && typeof c.files === "object" ? Object.keys(c.files).length : 0 };
  } catch (err) {
    return { identity: null, files: 0, error: err.message };
  }
}

// Chains, oldest first. A chain ends at an experiment no other supersedes; it is followed back through `supersedes`
// until an experiment that supersedes nothing, an id not in this folder (a broken link) or a repeat (a cycle).
function lineage(exps) {
  const byId = new Map();
  const dupes = new Set();
  for (const e of exps) { const k = expId(e); if (byId.has(k)) dupes.add(k); else byId.set(k, e); }
  const superseded = new Set(exps.map((e) => e.supersedes).filter((s) => typeof s === "string" && byId.has(s)));
  const chains = [];
  const covered = new Set();
  for (const tip of exps.filter((e) => !superseded.has(expId(e)))) {
    const chain = { items: [tip], broken: null, cycle: false };
    const seen = new Set([expId(tip)]);
    let cur = tip;
    while (typeof cur.supersedes === "string" && cur.supersedes) {
      const p = byId.get(cur.supersedes);
      if (!p) { chain.broken = cur.supersedes; break; }
      if (seen.has(expId(p))) { chain.cycle = true; break; }
      seen.add(expId(p));
      chain.items.unshift(p);
      cur = p;
    }
    chain.items.forEach((e) => covered.add(e));
    chains.push(chain);
  }
  for (const e of exps) if (!covered.has(e)) chains.push({ items: [e], broken: null, cycle: true });   // only in cycles
  return { chains, byId, dupes };
}

function checksBlock(checks) {
  if (!checks || typeof checks !== "object") return null;
  const parts = [];
  for (const kind of ["determinism", "regression"]) {
    const c = checks[kind];
    if (!c || typeof c !== "object") continue;
    const kv = Object.entries(c).flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: typeof v === "string" ? v : JSON.stringify(v) })]);
    parts.push(el("h4", { text: `${kind[0].toUpperCase()}${kind.slice(1)} check, as recorded` }), el("dl", { class: "kv", "data-check": kind }, ...kv));
  }
  return parts.length ? el("div", { class: "checks" }, ...parts) : null;
}

const short = (h) => (h ? `${h.slice(0, 12)}…` : "not recorded");

function codeLine(e, prev) {
  const c = state.code.get(e.rel);
  if (!c) return "not read (the experiment has no manifest)";
  if (!c.identity) return c.error ? `could not be read (${c.error})` : "not recorded (the spec listed no code files)";
  const p = prev ? state.code.get(prev.rel) : null;
  const rel = !prev ? "" : !p || !p.identity ? "; the previous version has none to compare" :
    p.identity === c.identity ? "; same as the previous version" : "; differs from the previous version";
  return `${short(c.identity)} over ${plural(c.files, "file")}${rel}`;
}

function item(e, prev, groupStudy) {
  const meta = [["Started (UTC)", (e.started ?? "not recorded").replace("T", " ").replace("Z", "")], ["Status", e.status],
    ["Code identity", codeLine(e, prev)]];
  if (prev === null && e.supersedes) meta.push(["Supersedes", e.supersedes]);
  return el("li", { "data-id": expId(e) },
    el("p", { class: "exp-h", text: e.name }),
    el("p", { class: "exp-id", text: `id ${expId(e)}` }),
    prev ? el("p", { class: "rel", text: `supersedes ${expId(prev)}${(prev.study ?? NO_STUDY) !== groupStudy ? ` (of ${prev.study ?? "no study"})` : ""}` }) : null,
    el("dl", { class: "kv" }, ...meta.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])),
    checksBlock(e.checks));
}

function draw() {
  $("lineage-panel").hidden = false;
  const { chains, dupes } = lineage(state.exps);
  const groups = new Map();
  for (const ch of chains) {
    const s = ch.items[ch.items.length - 1].study ?? NO_STUDY;
    if (!groups.has(s)) groups.set(s, []);
    groups.get(s).push(ch);
  }
  const names = [...groups.keys()].sort((a, b) => (a === NO_STUDY) - (b === NO_STUDY) || a.localeCompare(b));
  const notes = [];
  const broken = chains.filter((c) => c.broken);
  for (const c of broken) {
    const e = c.items[0];
    notes.push(["warn", `Broken link: ${e.name} (${expId(e)}) supersedes ${c.broken}, which is not in this folder. It may be in another folder, renamed or deleted.`]);
  }
  if (chains.some((c) => c.cycle)) notes.push(["warn", "Some experiments supersede one another in a cycle; each chain stops where it repeats."]);
  if (dupes.size) notes.push(["warn", `Two folders share the id ${[...dupes].join(", ")}; links to it use the first found.`]);
  if (!state.exps.length) notes.push(["info", "No experiments in this folder yet."]);
  $("notices").replaceChildren(...notes.map(([k, t]) => el("p", { class: `notice${k === "info" ? " info" : ""}`, role: k === "warn" ? "note" : null, text: t })));
  $("studies").replaceChildren(...names.flatMap((s) => {
    const cs = groups.get(s).sort((a, b) => b.items.length - a.items.length || a.items[0].name.localeCompare(b.items[0].name));
    const n = cs.reduce((k, c) => k + c.items.length, 0);
    return [el("h3", { class: "study-h", text: s }),
      el("p", { class: "lede", text: `${plural(n, "experiment")}, ${plural(cs.length, "chain")}.` }),
      ...cs.map((c) => el("ol", { class: "lineage", "aria-label": `${s}: ${c.items.map((e) => e.name).join(", then ")}`, "data-chain": c.items.map(expId).join(" ") },
        ...(c.broken ? [el("li", { class: "broken", text: `${c.broken}: not in this folder (broken link)` })] : []),
        ...c.items.map((e, i) => item(e, i ? c.items[i - 1] : null, s))))];
  }));
  const supersededBy = new Map();
  for (const e of state.exps) if (e.supersedes) supersededBy.set(e.supersedes, [...(supersededBy.get(e.supersedes) ?? []), expId(e)]);
  const ids = new Set(state.exps.map(expId));
  const rows = state.exps.map((e) => {
    const c = state.code.get(e.rel);
    return [e.study ?? "", expId(e), e.name, e.supersedes ?? "", e.supersedes ? (ids.has(e.supersedes) ? "found" : "broken") : "",
      (supersededBy.get(expId(e)) ?? []).join(" "), e.status, (e.started ?? ""), c?.identity ?? "",
      e.checks?.determinism ? JSON.stringify(e.checks.determinism) : "", e.checks?.regression ? JSON.stringify(e.checks.regression) : ""];
  });
  $("twin").replaceChildren(tableTwin({ caption: "experiments, their links and checks", filename: "versions.csv", rows,
    columns: ["study", "experiment id", "name", "supersedes", "link", "superseded by", "status", "started", "code identity", "determinism (as recorded)", "regression (as recorded)"] }));
}
