// baseAgent API explorer. Three views, hash-routed: #/api[/module[/name]], #/endowment, #/schelling.
// The playgrounds import the vendored Endo.js core (./endojs/, a byte-identical copy of ports/endojs that
// scripts/build_api_site.py writes and checks); nothing here re-implements the core.

import { Agent, Model, Grid, CapabilityError, maybeHarden } from "./endojs/core/index.mjs";
import { SchellingModel } from "./endojs/models/schelling.mjs";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const fmtInt = (n) => n.toLocaleString("en-US");
const pct = (x) => `${(100 * x).toFixed(1)}%`;

// ---------------------------------------------------------------------------------------------- theme
const THEME_KEY = "baseagent-explorer-theme";
function applyTheme(v) {
  if (v === "light" || v === "dark") document.documentElement.setAttribute("data-theme", v);
  else document.documentElement.removeAttribute("data-theme");
  try { localStorage.setItem(THEME_KEY, v); } catch { /* storage unavailable: theme still applies */ }
  if (schelling.model) { drawGrid(); drawChart(); }
}
{
  let saved = "auto";
  try { saved = localStorage.getItem(THEME_KEY) || "auto"; } catch { /* ignore */ }
  $("#theme").value = ["auto", "light", "dark"].includes(saved) ? saved : "auto";
  $("#theme").addEventListener("change", (e) => applyTheme(e.target.value));
}
const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

// ---------------------------------------------------------------------------------------------- tooltip
const tip = $("#tooltip");
function showTip(html, x, y) {
  tip.innerHTML = html;
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  const px = Math.min(window.innerWidth - r.width - 8, x + 14);
  const py = y + 14 + r.height > window.innerHeight ? y - r.height - 10 : y + 14;
  tip.style.left = `${Math.max(8, px)}px`;
  tip.style.top = `${Math.max(8, py)}px`;
}
const hideTip = () => { tip.hidden = true; };
document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideTip(); });

// ---------------------------------------------------------------------------------------------- routing
const VIEWS = ["api", "endowment", "schelling"];
function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  const view = VIEWS.includes(parts[0]) ? parts[0] : "api";
  for (const v of VIEWS) $(`#view-${v}`).hidden = v !== view;
  for (const a of $$(".tabs a")) {
    if (a.dataset.view === view) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  hideTip();
  if (view !== "schelling") pause();
  if (view === "api") api.show(parts[1] || null, parts[2] || null);
  if (view === "schelling" && !schelling.model) rebuild();
  document.title = `${{ api: "API browser", endowment: "Endowment playground", schelling: "Schelling model" }[view]} · baseAgent API explorer`;
}
let lastView = null;
window.addEventListener("hashchange", () => {
  route();
  const view = $$(".view").find((v) => !v.hidden);
  // A symbol or module route moves focus to its detail heading; a view switch to the view's heading (UX-007).
  const target = view?.id === "view-api" && view.id === lastView ? $("#detail h2") : view?.querySelector("h2");
  lastView = view?.id ?? null;
  if (target) { target.setAttribute("tabindex", "-1"); target.focus({ preventScroll: view?.id !== "view-api" }); }
});

// ---------------------------------------------------------------------------------------------- docstring rendering
// A small, safe subset: paragraphs, "- " and "1. " lists, `code`, **bold**. Everything is escaped first.
function inline(s) {
  return esc(s)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=[\s.,;:)]|$)/g, "$1<em>$2</em>");
}
function renderDoc(doc) {
  if (!doc) return "";
  const out = [];
  for (const block of doc.trim().split(/\n\s*\n/)) {
    const lines = block.split("\n");
    const isList = (re) => lines.length > 0 && re.test(lines[0].trim());
    if (isList(/^[-*] /) || isList(/^\d+\. /)) {
      const ordered = isList(/^\d+\. /);
      const items = [];
      for (const ln of lines) {
        const t = ln.trim();
        if (/^([-*]|\d+\.) /.test(t)) items.push(t.replace(/^([-*]|\d+\.) /, ""));
        else if (items.length) items[items.length - 1] += " " + t;
      }
      out.push(`<${ordered ? "ol" : "ul"}>${items.map((i) => `<li>${inline(i)}</li>`).join("")}</${ordered ? "ol" : "ul"}>`);
    } else {
      out.push(`<p>${inline(lines.map((l) => l.trim()).join(" "))}</p>`);
    }
  }
  return out.join("");
}

// ---------------------------------------------------------------------------------------------- API browser
const api = {
  ref: null,
  index: [], // {module, slug, group, name, kind, summary, haystack, sym}
  current: { module: null, name: null },

  init(ref) {
    this.ref = ref;
    $("#version").textContent = `version ${ref.version}`;
    $("#foot-version").textContent = ref.version;
    const grp = $("#grp");
    for (const g of ref.groups) grp.insertAdjacentHTML("beforeend", `<option value="${esc(g.name)}">${esc(g.name)}</option>`);
    for (const m of ref.modules) {
      for (const s of m.symbols) {
        this.index.push({
          module: m.module, slug: m.slug, group: m.group, name: s.name, kind: s.kind, summary: s.summary, sym: s,
          nameL: s.name.toLowerCase(), hay: `${m.module} ${s.name} ${s.summary} ${s.doc}`.toLowerCase(),
        });
      }
    }
    $("#q").addEventListener("input", () => this.renderList());
    grp.addEventListener("change", () => this.renderList());
    for (const cb of $$('input[name="kind"]')) cb.addEventListener("change", () => this.renderList());
    $("#reset").addEventListener("click", () => {
      $("#q").value = ""; grp.value = "";
      for (const cb of $$('input[name="kind"]')) cb.checked = true;
      this.renderList();
      $("#q").focus();
    });
    this.renderList();
  },

  filters() {
    return {
      q: $("#q").value.trim().toLowerCase(),
      group: $("#grp").value,
      kinds: new Set($$('input[name="kind"]:checked').map((c) => c.value)),
    };
  },

  matches() {
    const f = this.filters();
    const terms = f.q.split(/\s+/).filter(Boolean);
    const scored = [];
    for (const e of this.index) {
      if (f.group && e.group !== f.group) continue;
      if (!f.kinds.has(e.kind)) continue;
      let score = 0;
      if (terms.length) {
        let all = true;
        for (const t of terms) {
          if (!e.hay.includes(t)) { all = false; break; }
          score += e.nameL === t ? 100 : e.nameL.startsWith(t) ? 40 : e.nameL.includes(t) ? 20 : 1;
        }
        if (!all) continue;
      }
      scored.push([score, e]);
    }
    if (terms.length) scored.sort((a, b) => b[0] - a[0]);
    return { f, list: scored.map((x) => x[1]), terms };
  },

  renderList() {
    const { f, list, terms } = this.matches();
    const filtered = f.q || f.group || f.kinds.size < 5;
    $("#reset").disabled = !filtered;
    const kindsNote = f.kinds.size < 5 ? `; kinds: ${[...f.kinds].join(", ") || "none"}` : "";
    const scope = [f.group || "all packages", f.q ? `matching “${f.q}”` : ""].filter(Boolean).join(", ");
    $("#count").textContent = `Showing ${fmtInt(list.length)} of ${fmtInt(this.index.length)} public names (${scope}${kindsNote}).`;
    const ul = $("#results");
    if (!list.length) {
      ul.innerHTML = `<li class="none">No public names match these filters. <button type="button" class="linkish" id="reset-inline">Reset filters</button></li>`;
      $("#reset-inline").addEventListener("click", () => $("#reset").click());
      return;
    }
    const html = [];
    if (terms.length) {
      for (const e of list) html.push(this.itemHTML(e, true));
    } else {
      let last = null;
      for (const e of list) {
        if (e.module !== last) {
          html.push(`<li class="mod-head"><a href="#/api/${encodeURIComponent(e.module)}">${esc(e.module)}</a></li>`);
          last = e.module;
        }
        html.push(this.itemHTML(e, false));
      }
    }
    ul.innerHTML = html.join("");
    this.markCurrent();
  },

  itemHTML(e, withModule) {
    const href = `#/api/${encodeURIComponent(e.module)}/${encodeURIComponent(e.name)}`;
    const label = `${e.name}, ${e.kind} in ${e.module}`;
    return `<li class="item"><a href="${href}" aria-label="${esc(label)}" data-key="${esc(e.module + "/" + e.name)}">` +
      `<span class="nm">${esc(e.name)}</span><span class="badge">${esc(e.kind)}</span>` +
      `<span class="sm">${withModule ? `<span class="mono">${esc(e.module)}</span> · ` : ""}${esc(e.summary || "No docstring in source.")}</span></a></li>`;
  },

  markCurrent() {
    const key = this.current.module && this.current.name ? `${this.current.module}/${this.current.name}` : null;
    for (const a of $$("#results a[data-key]")) {
      if (a.dataset.key === key) a.setAttribute("aria-current", "true");
      else a.removeAttribute("aria-current");
    }
  },

  docsHref(slug, name) {
    const anchor = name ? `#${name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")}` : "";
    return `../api-reference/${slug}/${anchor}`;
  },

  srcHref(path) { return esc(`${this.ref.repo}/blob/main/${path.split("/").map(encodeURIComponent).join("/")}`); },

  show(module, name) {
    if (!this.ref) return;
    this.current = { module, name };
    this.markCurrent();
    const d = $("#detail");
    const m = module && this.ref.modules.find((x) => x.module === module);
    if (!m) { d.innerHTML = this.overviewHTML(module); return; }
    const s = name && m.symbols.find((x) => x.name === name);
    d.innerHTML = s ? this.symbolHTML(m, s) : this.moduleHTML(m);
  },

  overviewHTML(missing) {
    const r = this.ref;
    const parts = [];
    if (missing) parts.push(`<p role="alert">No public module is called <code>${esc(missing)}</code>. Pick one below.</p>`);
    parts.push(`<h2>Public API</h2><p class="doc">${fmtInt(this.index.length)} public names in ${r.modules.length} modules, exactly the surface the <a href="../stability/">stability policy</a> lists. Search or filter the list, or start from a package.</p>`);
    for (const g of r.groups) {
      const mods = r.modules.filter((m) => m.group === g.name);
      parts.push(`<h3>${esc(g.name)}</h3><p class="hint">${inline(g.blurb)}</p><div class="cards">` +
        mods.map((m) => `<div class="card"><a href="#/api/${encodeURIComponent(m.module)}">${esc(m.module)}</a>` +
          `<p>${m.symbols.length} ${m.symbols.length === 1 ? "name" : "names"}. ${inline(m.summary.length > 140 ? m.summary.slice(0, 137) + "…" : m.summary)}</p></div>`).join("") +
        `</div>`);
    }
    if (r.schemas?.length) {
      parts.push(`<h3>JSON Schemas</h3><ul>${r.schemas.map((s) => `<li><code>${esc(s.file)}</code>${s.id ? ` (<code>${esc(s.id)}</code>)` : ""}</li>`).join("")}</ul>` +
        `<p class="hint">Documented on the <a href="../api-reference/schemas/">JSON Schemas</a> page.</p>`);
    }
    return parts.join("");
  },

  moduleHTML(m) {
    const rows = m.symbols.map((s) => `<tr><td><a href="#/api/${encodeURIComponent(m.module)}/${encodeURIComponent(s.name)}"><code>${esc(s.name)}</code></a></td>` +
      `<td>${esc(s.kind)}</td><td>${inline(s.summary || "No docstring in source.")}</td></tr>`).join("");
    const nc = m.not_covered.length
      ? `<p class="note" role="note">Exported but not covered by the <a href="../stability/">stability policy</a>, so it may change in any release: ${m.not_covered.map((n) => `<code>${esc(n.name)}</code> (${esc(n.reason)})`).join("; ")}.</p>` : "";
    return `<h2>${esc(m.module)}</h2>
      <div class="meta"><span>${esc(m.group)}</span><span>source <a href="${this.srcHref(m.source)}">${esc(m.source)}</a></span>
      <span><a href="${this.docsHref(m.slug)}">reference page</a></span></div>
      <div class="doc">${renderDoc(m.doc)}</div>
      <h3>Public names</h3><div class="table-scroll"><table><thead><tr><th scope="col">Name</th><th scope="col">Kind</th><th scope="col">Summary</th></tr></thead><tbody>${rows}</tbody></table></div>${nc}`;
  },

  symbolHTML(m, s) {
    const prefix = s.kind === "class" || s.kind === "exception" ? "class " : s.kind === "function" ? "def " : "";
    const meta = [
      `<span><a href="#/api/${encodeURIComponent(m.module)}">${esc(m.module)}</a></span>`,
      `<span>${esc(s.kind)}</span>`,
    ];
    if (s.bases?.length) meta.push(`<span>bases ${s.bases.map((b) => `<code>${esc(b)}</code>`).join(", ")}</span>`);
    if (s.alias_of) meta.push(`<span>the same object as <code>${esc(s.alias_of)}</code></span>`);
    else if (s.defined_in !== m.module) meta.push(`<span>defined in <code>${esc(s.defined_in)}</code></span>`);
    meta.push(`<span>source <a href="${this.srcHref(s.source)}">${esc(s.source)}</a></span>`);
    meta.push(`<span><a href="${this.docsHref(m.slug, s.name)}">reference page</a></span>`);
    const sig = s.kind === "module" ? "" : `<pre><code>${esc(prefix + s.name + s.signature)}</code></pre>`;
    const js = s.endojs ? `<p class="note" role="note">Endo.js counterpart: <code>${esc(s.endojs.name)}</code> in <a href="${this.srcHref(s.endojs.source)}">${esc(s.endojs.source)}</a>.${
      ["Endowment", "CapabilityError", "Agent", "NO_ENDOWMENT"].includes(s.name) ? ` <a href="#/endowment">Try it in the endowment playground.</a>` :
      ["Model", "Grid", "LocaleView", "RandomActivation", "RNGStream", "Scheduler"].includes(s.name) ? ` <a href="#/schelling">See it run in the Schelling model.</a>` : ""}</p>` : "";
    const members = (s.members || []).length
      ? `<h3>Members</h3><ul class="members">${s.members.map((x) => `<li><span class="sig">${esc(x.name + (x.signature || ""))}</span>${x.kind !== "method" ? ` <span class="badge">${esc(x.kind)}</span>` : ""}${x.summary ? `<div>${inline(x.summary)}</div>` : ""}</li>`).join("")}</ul>` : "";
    const doc = s.doc ? `<div class="doc">${renderDoc(s.doc)}</div>` : s.kind === "module"
      ? "" : `<p class="empty">No docstring in source.</p>`;
    return `<h2>${esc(s.name)}</h2><div class="meta">${meta.join("")}</div>${sig}${doc}${js}${members}`;
  },
};

// ---------------------------------------------------------------------------------------------- Endowment playground
const PY = {
  construct: (caps) => `agent = Agent("a1", model.endow(${caps.map((c) => `${c}=…`).join(", ")}))`,
  reach: (n) => `agent.cap(${JSON.stringify(n)})`,
  augment: () => `richer = agent.endowment.augmented(model=…)`,
  peek: () => `# Python has no closure boundary here: agent.endowment._caps is reachable (discipline, not a boundary)`,
};
const play = { agent: null, model: null, grid: null, standIn: null };

function makeStandInModelAccess() {
  // A page-made stand-in: the Endo.js port has no CapabilityManager (the Python `augment` package does).
  return maybeHarden({ ask: (prompt) => ({ ok: true, value: `stand-in reply to ${JSON.stringify(String(prompt).slice(0, 20))}` }) });
}

function logEntry(js, py, ok, result) {
  $("#log-empty").hidden = true;
  $("#clearlog").disabled = false;
  $("#log").insertAdjacentHTML("beforeend",
    `<li><code>${esc(js)}</code><p class="res ${ok ? "ok" : "err"}">${result}</p><div class="py">Python: <code>${esc(py)}</code></div></li>`);
  $("#log").lastElementChild.scrollIntoView({ block: "nearest" });
}

function construct() {
  const caps = $$('input[name="grant"]:checked').map((c) => c.value);
  play.model = new Model(7);
  play.grid = new Grid(5, 5);
  const agent = new Agent("a1");
  play.grid.place(agent, [2, 2]);
  const grant = {};
  if (caps.includes("rng")) grant.rng = play.model.rngSubstream("a1");
  if (caps.includes("locale")) grant.locale = play.grid.localeFor(agent);
  if (caps.includes("model")) grant.model = makeStandInModelAccess();
  agent.endowment = play.model.endow(grant);
  play.agent = agent;
  const names = agent.endowment.names();
  $("#end-state").textContent = `Agent a1 holds ${names.length ? names.join(", ") : "no capabilities"}.`;
  for (const id of ["#reach", "#augment", "#peek"]) $(id).disabled = false;
  $("#augment").disabled = names.includes("model");
  logEntry(`agent.endowment = model.endow({ ${caps.join(", ")} })`, PY.construct(caps), true,
    `Constructed. <code>agent.endowment.names()</code> → <code>${esc(JSON.stringify(names))}</code>`);
}

function reach() {
  const name = $("#capname").value;
  try {
    const cap = play.agent.cap(name);
    let extra = "";
    if (name === "rng") extra = ` A draw: <code>cap.random()</code> → <code>${cap.random().toFixed(6)}</code>.`;
    if (name === "locale") extra = ` <code>cap.here()</code> → <code>${esc(JSON.stringify(cap.here()))}</code>; empty neighbour cells: ${cap.emptyCells().length}.`;
    if (name === "model") extra = ` <code>cap.ask("hello")</code> → <code>${esc(cap.ask("hello").value)}</code>.`;
    logEntry(`agent.cap(${JSON.stringify(name)})`, PY.reach(name), true,
      `Returned a capability with methods <code>${esc(Object.keys(cap).join(", "))}</code>.${extra}`);
  } catch (e) {
    const kind = e instanceof CapabilityError ? "CapabilityError" : e.name;
    logEntry(`agent.cap(${JSON.stringify(name)})`, PY.reach(name), false, `Throws <code>${esc(kind)}</code>: ${esc(e.message)}`);
  }
}

function augment() {
  const before = play.agent.endowment;
  const richer = before.augmented({ model: makeStandInModelAccess() });
  play.agent.endowment = richer;
  $("#augment").disabled = true;
  $("#end-state").textContent = `Agent a1 holds ${richer.names().join(", ")}.`;
  logEntry(`agent.endowment = agent.endowment.augmented({ model })`, PY.augment(), true,
    `A new endowment: <code>${esc(JSON.stringify(richer.names()))}</code>. The original is unchanged: <code>${esc(JSON.stringify(before.names()))}</code>.`);
}

function peek() {
  const keys = Object.keys(play.agent.endowment);
  logEntry(`Object.keys(agent.endowment)`, PY.peek(), true,
    `<code>${esc(JSON.stringify(keys))}</code>. Only ${keys.length} methods are visible. No property of the endowment exposes the granted map, which lives in a closure. This page has not called SES <code>lockdown()</code>, so code that tampers with built-ins could still observe it; <code>lockdown()</code> closes that path.`);
}

$("#construct").addEventListener("click", construct);
$("#reach").addEventListener("click", reach);
$("#augment").addEventListener("click", augment);
$("#peek").addEventListener("click", peek);
$("#clearlog").addEventListener("click", () => {
  $("#log").innerHTML = ""; $("#log-empty").hidden = false; $("#clearlog").disabled = true; $("#construct").focus();
});

// ---------------------------------------------------------------------------------------------- Schelling
const DEFAULTS = { size: "30", density: "0.8", threshold: "0.55", groups: "2", seed: "42" };
const MAX_TICKS = 500;
const schelling = { model: null, rects: [], states: [], series: [], timer: null, selected: null, hoverTick: null, converged: false };
const groupColor = (k) => cssVar(`--series-${k + 1}`);

function params() {
  const seed = Math.max(0, Math.min(4294967295, Math.floor(Number($("#seed").value) || 0)));
  return {
    width: Number($("#size").value), height: Number($("#size").value),
    density: Number($("#density").value), threshold: Number($("#threshold").value),
    numTypes: Number($("#groups").value), seed,
  };
}

function rebuild() {
  pause();
  const p = params();
  schelling.model = new SchellingModel(p);
  schelling.series = [];
  schelling.converged = false;
  schelling.hoverTick = null;
  record();
  buildGridSVG(p.width, p.height);
  drawLegend();
  drawGrid();
  drawChart();
  inspect(Math.min(Number($("#aid").value) || 0, schelling.model.agents.length - 1), false);
  $("#aid").max = String(schelling.model.agents.length - 1);
  updateStatus();
  $("#sch-reset").disabled = Object.entries(DEFAULTS).every(([k, v]) => $(`#${k}`).value === v);
}

function record() {
  const m = schelling.model;
  schelling.states = m.agentStates();
  const n = schelling.states.length;
  const satisfied = schelling.states.reduce((a, s) => a + (s.satisfied ? 1 : 0), 0);
  schelling.series.push({ t: m.ticks, segregation: m.meanSameKindFraction(), satisfied: n ? satisfied / n : 0, unhappy: n - satisfied });
  if (n - satisfied === 0) schelling.converged = true;
}

function step() {
  if (schelling.converged || schelling.model.ticks >= MAX_TICKS) { pause(); return; }
  schelling.model.step();
  record();
  drawGrid();
  drawChart();
  if (schelling.selected !== null) inspect(schelling.selected, false);
  updateStatus();
  if (schelling.converged || schelling.model.ticks >= MAX_TICKS) pause();
}

function play_() {
  if (schelling.timer) { pause(); return; }
  if (schelling.converged || schelling.model.ticks >= MAX_TICKS) return;
  schelling.timer = setInterval(step, 120);
  $("#play").textContent = "Pause";
  $("#play").setAttribute("aria-pressed", "true");
}
function pause() {
  if (schelling.timer) clearInterval(schelling.timer);
  schelling.timer = null;
  const b = $("#play");
  b.textContent = "Play";
  b.setAttribute("aria-pressed", "false");
  syncButtons();
}
function syncButtons() {
  const done = !!schelling.model && (schelling.converged || schelling.model.ticks >= MAX_TICKS);
  $("#play").disabled = done;
  $("#step").disabled = done;
}

function updateStatus() {
  const last = schelling.series[schelling.series.length - 1];
  const n = schelling.states.length;
  let s = `Tick ${last.t} · ${fmtInt(n)} agents · ${pct(last.satisfied)} satisfied (${fmtInt(last.unhappy)} not) · segregation ${pct(last.segregation)}`;
  if (schelling.converged) s += ` · Converged: every agent is satisfied, so nobody moves again. Change a setting to start a new run.`;
  else if (schelling.model.ticks >= MAX_TICKS) s += ` · Stopped at this page's ${MAX_TICKS}-tick limit; not every agent is satisfied. Change a setting to start a new run.`;
  $("#sch-status").textContent = s;
  syncButtons();
}

// grid -------------------------------------------------------------------------------------------
const SVGNS = "http://www.w3.org/2000/svg";
function buildGridSVG(w, h) {
  const svg = $("#gridsvg");
  svg.setAttribute("viewBox", `0 0 ${w * 10} ${h * 10}`);
  for (const el of [...svg.children]) if (el.tagName !== "title") el.remove();
  const bg = document.createElementNS(SVGNS, "rect");
  bg.setAttribute("width", w * 10); bg.setAttribute("height", h * 10); bg.setAttribute("class", "bg");
  svg.appendChild(bg);
  const gCells = document.createElementNS(SVGNS, "g");
  const gDots = document.createElementNS(SVGNS, "g");
  gDots.setAttribute("pointer-events", "none");
  schelling.rects = schelling.model.agents.map((a, i) => {
    const r = document.createElementNS(SVGNS, "rect");
    r.setAttribute("width", 9); r.setAttribute("height", 9); r.setAttribute("rx", 1.5);
    r.setAttribute("class", "cell"); r.dataset.aid = String(i);
    gCells.appendChild(r);
    const c = document.createElementNS(SVGNS, "circle");
    c.setAttribute("r", 1.8);
    gDots.appendChild(c);
    return { r, c };
  });
  const ring = document.createElementNS(SVGNS, "rect");
  ring.setAttribute("width", 11); ring.setAttribute("height", 11); ring.setAttribute("rx", 2);
  ring.setAttribute("fill", "none"); ring.setAttribute("stroke-width", 1.6); ring.setAttribute("id", "sel-ring");
  ring.style.display = "none";
  svg.append(gCells, gDots, ring);
}

function drawGrid() {
  const m = schelling.model;
  if (!m) return;
  const svg = $("#gridsvg");
  svg.querySelector("rect.bg").setAttribute("fill", cssVar("--empty-cell"));
  const dot = cssVar("--mark-dot");
  const colors = [0, 1, 2].map(groupColor);
  schelling.states.forEach((s, i) => {
    const { r, c } = schelling.rects[i];
    r.setAttribute("x", s.x * 10 + 0.5); r.setAttribute("y", s.y * 10 + 0.5);
    r.setAttribute("fill", colors[s.kind]);
    c.setAttribute("cx", s.x * 10 + 5); c.setAttribute("cy", s.y * 10 + 5);
    c.setAttribute("fill", dot);
    c.style.display = s.satisfied ? "none" : "";
  });
  const ring = $("#sel-ring");
  if (schelling.selected !== null && schelling.states[schelling.selected]) {
    const s = schelling.states[schelling.selected];
    ring.setAttribute("x", s.x * 10 - 0.5); ring.setAttribute("y", s.y * 10 - 0.5);
    ring.setAttribute("stroke", cssVar("--text")); ring.style.display = "";
  } else ring.style.display = "none";
  const last = schelling.series[schelling.series.length - 1];
  $("#grid-desc").textContent = `Schelling grid, ${m._width} by ${m._height}, tick ${last.t}: ${fmtInt(schelling.states.length)} agents in ${m.numTypes} groups; ${fmtInt(last.unhappy)} not satisfied. The agent inspector gives each agent's details.`;
}

function drawLegend() {
  const n = schelling.model.numTypes;
  $("#grid-legend").innerHTML = Array.from({ length: n }, (_, k) =>
    `<span><span class="sw" style="background:var(--series-${k + 1})"></span>Group ${k + 1}</span>`).join("") +
    `<span><span class="dot"></span>Not satisfied</span><span><span class="sw" style="background:var(--empty-cell);border:1px solid var(--border)"></span>Empty cell</span>`;
}

function cellTip(i) {
  const s = schelling.states[i];
  const same = s.percentSame === null ? "no occupied neighbours" : `${Math.round(100 * s.percentSame)}% of neighbours in its group`;
  return `<strong>Agent ${i} · group ${s.kind + 1}</strong>${s.satisfied ? "Satisfied" : "Not satisfied"}, ${same}<br>Cell (${s.x}, ${s.y})`;
}

{
  const svg = $("#gridsvg");
  svg.addEventListener("mousemove", (e) => {
    const r = e.target.closest("rect.cell");
    if (r) showTip(cellTip(Number(r.dataset.aid)), e.clientX, e.clientY); else hideTip();
  });
  svg.addEventListener("mouseleave", hideTip);
  svg.addEventListener("click", (e) => {
    const r = e.target.closest("rect.cell");
    if (r) { $("#aid").value = r.dataset.aid; inspect(Number(r.dataset.aid), true); }
  });
}

// chart ------------------------------------------------------------------------------------------
function drawChart() {
  const svg = $("#chartsvg");
  const series = schelling.series;
  if (!series.length) return;
  const W = Math.max(280, svg.clientWidth || 480), H = 240;
  const M = { l: 44, r: 14, t: 10, b: 30 };
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const xMax = Math.max(10, series[series.length - 1].t);
  const x = (t) => M.l + (t / xMax) * (W - M.l - M.r);
  const y = (v) => M.t + (1 - v) * (H - M.t - M.b);
  const parts = [];
  for (const v of [0, 0.25, 0.5, 0.75, 1]) {
    parts.push(`<line class="gridline" x1="${M.l}" x2="${W - M.r}" y1="${y(v)}" y2="${y(v)}"/>`);
    parts.push(`<g class="axis"><text x="${M.l - 6}" y="${y(v) + 4}" text-anchor="end">${v * 100}%</text></g>`);
  }
  parts.push(`<line x1="${M.l}" x2="${W - M.r}" y1="${y(series[0].segregation)}" y2="${y(series[0].segregation)}" stroke="${cssVar("--muted")}" stroke-width="1" stroke-dasharray="2 3"/>`);   // tick-0 segregation (UX-004)
  const step = xMax <= 10 ? 2 : xMax <= 50 ? 10 : xMax <= 200 ? 50 : 100;
  for (let t = 0; t <= xMax; t += step) parts.push(`<g class="axis"><text x="${x(t)}" y="${H - M.b + 16}" text-anchor="middle">${t}</text></g>`);
  parts.push(`<g class="axis"><text x="${(M.l + W - M.r) / 2}" y="${H - 2}" text-anchor="middle">tick</text></g>`);
  const keys = [["segregation", "--text", ""], ["satisfied", "--text-2", "6 4"]];   // neutral: group colours mean groups only (UX-005)
  for (const [k, col, dash] of keys) {
    const d = series.map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)},${y(p[k]).toFixed(1)}`).join("");
    parts.push(`<path d="${d}" fill="none" stroke="${cssVar(col)}" stroke-width="2" stroke-dasharray="${dash}" stroke-linejoin="round" stroke-linecap="round"/>`);
    if (series.length === 1) parts.push(`<circle cx="${x(series[0].t)}" cy="${y(series[0][k])}" r="4" fill="${cssVar(col)}"/>`);
  }
  const ht = schelling.hoverTick;
  if (ht !== null && series[ht]) {
    const p = series[ht];
    parts.push(`<line class="crosshair" x1="${x(p.t)}" x2="${x(p.t)}" y1="${M.t}" y2="${H - M.b}"/>`);
    for (const [k, col] of keys) parts.push(`<circle cx="${x(p.t)}" cy="${y(p[k])}" r="4" fill="${cssVar(col)}" stroke="${cssVar("--surface")}" stroke-width="2"/>`);
  }
  for (const el of [...svg.children]) if (el.tagName !== "title") el.remove();
  svg.insertAdjacentHTML("beforeend", parts.join(""));
  const first = series[0], last = series[series.length - 1];
  $("#chart-desc").textContent = `Line chart over ${last.t} ticks: segregation from ${pct(first.segregation)} to ${pct(last.segregation)}; agents satisfied from ${pct(first.satisfied)} to ${pct(last.satisfied)}. The table under the chart lists every tick.`;
  svg._geom = { x, M, W, xMax };
  $("#chart-legend").innerHTML =
    `<span><span class="ln" style="background:var(--text)"></span>${pct(last.segregation)} segregation</span>` +
    `<span><span class="ln dashed"></span>${pct(last.satisfied)} satisfied</span>` +
    `<span><span class="ln ref"></span>tick 0 (random placement)</span>`;
  const tb = $("#series-table tbody");
  tb.innerHTML = series.map((p) => `<tr><td>${p.t}</td><td>${pct(p.segregation)}</td><td>${pct(p.satisfied)}</td><td>${fmtInt(p.unhappy)}</td></tr>`).join("");
}

function chartTip(i, cx, cy) {
  const p = schelling.series[i];
  const html = `<strong>Tick ${p.t}</strong>${pct(p.segregation)} segregation<br>${pct(p.satisfied)} satisfied (${fmtInt(p.unhappy)} not)`;
  showTip(html, cx, cy);
  $("#chart-live").textContent = `Tick ${p.t}: ${pct(p.segregation)} segregation, ${pct(p.satisfied)} satisfied.`;   // UX-008
}
{
  const svg = $("#chartsvg");
  svg.addEventListener("mousemove", (e) => {
    const g = svg._geom; if (!g) return;
    const rect = svg.getBoundingClientRect();
    const sx = ((e.clientX - rect.left) / rect.width) * g.W;
    const t = Math.round(((sx - g.M.l) / (g.W - g.M.l - g.M.r)) * g.xMax);
    const i = Math.max(0, Math.min(schelling.series.length - 1, t));
    schelling.hoverTick = i; drawChart(); chartTip(i, e.clientX, e.clientY);
  });
  svg.addEventListener("mouseleave", () => { schelling.hoverTick = null; drawChart(); hideTip(); });
  svg.addEventListener("keydown", (e) => {
    const n = schelling.series.length;
    let i = schelling.hoverTick ?? n - 1;
    if (e.key === "ArrowLeft") i = Math.max(0, i - 1);
    else if (e.key === "ArrowRight") i = Math.min(n - 1, i + 1);
    else if (e.key === "Home") i = 0;
    else if (e.key === "End") i = n - 1;
    else if (e.key === "Escape") { schelling.hoverTick = null; drawChart(); hideTip(); return; }
    else return;
    e.preventDefault();
    schelling.hoverTick = i; drawChart();
    const r = svg.getBoundingClientRect(), g = svg._geom;
    chartTip(i, r.left + (g.x(schelling.series[i].t) / g.W) * r.width - 240, r.top + 20);
  });
  svg.addEventListener("focus", () => {
    schelling.hoverTick = schelling.series.length - 1; drawChart();
    const r = svg.getBoundingClientRect();
    const g = svg._geom;
    chartTip(schelling.hoverTick, r.left + (g.x(schelling.series[schelling.hoverTick].t) / g.W) * r.width - 240, r.top + 20);   // left of the crosshair (UX-009)
  });
  svg.addEventListener("blur", () => { schelling.hoverTick = null; drawChart(); hideTip(); });
  window.addEventListener("resize", () => { if (schelling.model) drawChart(); });
}

// inspector --------------------------------------------------------------------------------------
function inspect(i, announce) {
  const n = schelling.model.agents.length;
  const out = $("#inspector");
  if (!Number.isInteger(i) || i < 0 || i >= n) {
    out.innerHTML = `<p class="empty">No agent ${esc(String(i))}. Agent ids run from 0 to ${n - 1}.</p>`;
    return;
  }
  schelling.selected = i;
  drawGrid();
  const agent = schelling.model.agents[i];
  const s = schelling.states[i];
  let reachGrid;
  try { agent.cap("grid"); reachGrid = "returned a capability (unexpected)"; }
  catch (e) { reachGrid = `throws ${e.name}: ${e.message}`; }
  const [same, other] = agent.cap("census").sameOtherCounts();
  out.innerHTML = `<dl>
    <dt>Agent</dt><dd>${i}, group ${s.kind + 1}, cell (${s.x}, ${s.y})</dd>
    <dt>Satisfied</dt><dd>${s.satisfied ? "yes" : "no"} (threshold ${schelling.model.threshold})</dd>
    <dt>Neighbours</dt><dd>${same} in its group, ${other} not${same + other ? ` (${Math.round((100 * same) / (same + other))}% same)` : ""}</dd>
    <dt>Endowment</dt><dd><code>${esc(JSON.stringify(agent.endowment.names()))}</code></dd>
    <dt><code>census</code> methods</dt><dd><code>${esc(Object.keys(agent.cap("census")).join(", "))}</code></dd>
    <dt><code>agent.cap("grid")</code></dt><dd>${esc(reachGrid)}</dd>
  </dl><p class="hint">The neighbour counts come from the agent's own <code>census</code> capability, the same call it makes in <code>step()</code>. It never receives neighbour objects.</p>`;
  if (announce) out.scrollIntoView({ block: "nearest" });
}

// controls ---------------------------------------------------------------------------------------
for (const id of ["size", "groups", "seed"]) $(`#${id}`).addEventListener("change", rebuild);
for (const id of ["density", "threshold"]) {
  $(`#${id}`).addEventListener("input", (e) => { $(`#${id}-out`).textContent = Number(e.target.value).toFixed(2); });
  $(`#${id}`).addEventListener("change", rebuild);
}
$("#step").addEventListener("click", step);
$("#play").addEventListener("click", play_);
$("#sch-reset").addEventListener("click", () => {
  for (const [k, v] of Object.entries(DEFAULTS)) $(`#${k}`).value = v;
  $("#density-out").textContent = "0.80"; $("#threshold-out").textContent = "0.55";
  rebuild();
  $("#step").focus();
});
$("#sch-form").addEventListener("submit", (e) => e.preventDefault());
$("#inspect").addEventListener("click", () => inspect(Math.floor(Number($("#aid").value)), true));
$("#aid").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("#inspect").click(); } });

// test hook (read-only): lets the end-to-end harness compare the page's run with the port's own figures.
window.__explorer = Object.freeze({ series: () => schelling.series.map((p) => ({ ...p })), ticks: () => schelling.model?.ticks ?? null });

// ---------------------------------------------------------------------------------------------- boot
fetch("api.json")
  .then((r) => { if (!r.ok) throw new Error(`api.json: HTTP ${r.status}`); return r.json(); })
  .then((ref) => { api.init(ref); route(); })
  .catch((e) => {
    const el = $("#load-error");
    el.hidden = false;
    el.textContent = `The API index could not be loaded (${e.message}). The API browser needs api.json next to this page; the playgrounds still work. Serve the site over HTTP rather than opening the file directly.`;
    $("#version").textContent = "";
    route();
  });
