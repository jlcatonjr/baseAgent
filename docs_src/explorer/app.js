// baseAgent API explorer. Six views, hash-routed: #/api[/module[/name]], #/endowments[?from=<model>:<aid>],
// #/models/<id>[?<params>], #/manuscripts[/<slug>], #/bus, #/why[?cluster=<id>&domain=<id>]. The views run the vendored Endo.js core and models (./endojs/, a byte-identical copy of
// ports/endojs that scripts/build_api_site.py writes and checks), under SES lockdown() when it loads (see index.html).

import { Agent, Model, Grid, CapabilityError, maybeHarden, markAugmentation } from "./endojs/core/index.mjs";
import { ENGINES, ENGINE_ORDER, READ_ONLY } from "./endojs/engines.mjs";
import { $, $$, esc, fmtInt, fmtRead, showTip, hideTip, strip, statusLine } from "./ui.js";
import * as models from "./models.js";
import * as why from "./why.js";

// ---------------------------------------------------------------------------------------------- theme
const THEME_KEY = "baseagent-explorer-theme";
const mqDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)");
function effectiveTheme() {
  const attr = document.documentElement.getAttribute("data-theme");
  if (attr === "light" || attr === "dark") return attr;
  return mqDark && mqDark.matches ? "dark" : "light";
}
function syncThemeButton() {
  const btn = $("#theme");
  const next = effectiveTheme() === "dark" ? "light" : "dark";
  const label = `Switch to ${next} mode`;
  btn.setAttribute("aria-label", label);
  btn.setAttribute("title", label);
}
function applyTheme(v, persist = true) {
  if (v === "light" || v === "dark") document.documentElement.setAttribute("data-theme", v);
  else document.documentElement.removeAttribute("data-theme");
  if (persist) {
    try { localStorage.setItem(THEME_KEY, v); } catch { /* storage unavailable: theme still applies */ }
  }
  syncThemeButton();
  if (models.state.run && !$("#view-models").hidden) models.redraw();
}
{
  let saved = null;
  try { saved = localStorage.getItem(THEME_KEY); } catch { /* ignore */ }
  if (saved === "light" || saved === "dark") applyTheme(saved, false);
  else syncThemeButton();
  $("#theme").addEventListener("click", () => {
    applyTheme(effectiveTheme() === "dark" ? "light" : "dark", true);
  });
  if (mqDark && mqDark.addEventListener) {
    mqDark.addEventListener("change", () => {
      if (!document.documentElement.hasAttribute("data-theme")) {
        syncThemeButton();
        if (models.state.run && !$("#view-models").hidden) models.redraw();
      }
    });
  }
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideTip(); });

// ---------------------------------------------------------------------------------------------- routing
const VIEWS = ["api", "endowments", "models", "manuscripts", "bus", "why"];
const TITLES = { api: "API browser", endowments: "Endowments", models: "Models", manuscripts: "Manuscripts", bus: "Message Bus", why: "Why baseAgent" };
let lastView = null;
function safeDecode(seg) {
  try { return decodeURIComponent(seg); } catch { return seg; }
}
function parseHash() {
  const raw = location.hash.replace(/^#\/?/, "");
  const [path, query = ""] = raw.split("?");
  return { parts: path.split("/").map(safeDecode), query };
}
function route() {
  // old links keep working
  if (location.hash === "#/schelling" || location.hash.startsWith("#/schelling?")) { history.replaceState(null, "", "#/models/schelling"); }
  if (location.hash === "#/endowment") { history.replaceState(null, "", "#/endowments"); }
  const { parts, query } = parseHash();
  const view = VIEWS.includes(parts[0]) ? parts[0] : "api";
  for (const v of VIEWS) $(`#view-${v}`).hidden = v !== view;
  for (const a of $$(".tabs a")) {
    if (a.dataset.view === view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  hideTip();
  if (view !== "models") models.pause();
  if (view === "api") api.show(parts[1] || null, parts[2] || null);
  if (view === "models" && !parts[1] && models.state.run) {
    // the bare tab link (#/models) returns to the running model; it never restarts Schelling
    history.replaceState(null, "", models.currentHash());
  } else if (view === "models") {
    const id = ENGINES[parts[1]] ? parts[1] : "schelling";
    // keep a running model when the user comes back from another tab; rebuild only for another model or other settings
    if (models.state.id !== id || !models.state.run || !models.sameSettings(id, query)) models.select(id, query);
  }
  if (view === "models") models.redraw();
  if (view === "endowments") endowments.show(new URLSearchParams(query).get("from"));
  if (view === "manuscripts") manuscriptsView.render(parts[1] || null);
  if (view === "why") why.show(query);
  document.title = `${TITLES[view]} · baseAgent API explorer`;
  return view;
}
window.addEventListener("hashchange", () => {
  const view = route();
  const target = view === "api" && view === lastView ? $("#detail h2") : $(`#view-${view} h2`);
  lastView = view;
  if (target) { target.setAttribute("tabindex", "-1"); target.focus({ preventScroll: view !== "api" }); }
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
      ["Endowment", "CapabilityError", "Agent", "NO_ENDOWMENT"].includes(s.name) ? ` <a href="#/endowments">Try it in Endowments.</a>` :
      ["Model", "Grid", "LocaleView", "RandomActivation", "RNGStream", "Scheduler"].includes(s.name) ? ` <a href="#/models/schelling">See it run in Models.</a>` : ""}</p>` : "";
    const members = (s.members || []).length
      ? `<h3>Members</h3><ul class="members">${s.members.map((x) => `<li><span class="sig">${esc(x.name + (x.signature || ""))}</span>${x.kind !== "method" ? ` <span class="badge">${esc(x.kind)}</span>` : ""}${x.summary ? `<div>${inline(x.summary)}</div>` : ""}</li>`).join("")}</ul>` : "";
    const doc = s.doc ? `<div class="doc">${renderDoc(s.doc)}</div>` : s.kind === "module"
      ? "" : `<p class="empty">No docstring in source.</p>`;
    return `<h2>${esc(s.name)}</h2><div class="meta">${meta.join("")}</div>${sig}${doc}${js}${members}`;
  },
};

// ---------------------------------------------------------------------------------------------- Endowments
// Two sources: a SANDBOX agent this page builds (grants chosen here; augment and peek act on it), or an agent of the
// RUNNING model in the Models tab (its real endowment; only the read-only methods in engines.mjs READ_ONLY are called,
// so looking never changes the run).
const PY = {
  construct: (caps) => `agent = Agent("a1", model.endow(${caps.map((c) => `${c}=…`).join(", ")}))`,
  reach: (n) => `agent.cap(${JSON.stringify(n)})`,
  augment: () => `richer = agent.endowment.augmented(model=…)`,
  peek: () => `# Python has no closure boundary here: agent.endowment._caps is reachable (discipline, not a boundary)`,
};
const endowments = {
  agent: null, source: "sandbox", from: null,

  standIn() {   // a page-made stand-in: the Endo.js port has no CapabilityManager (the Python augment package does)
    // marked as an augmentation (before hardening), so an endowment refuses it beside an object-returning locale
    return maybeHarden(markAugmentation({ ask: (prompt) => ({ ok: true, value: `stand-in reply to ${JSON.stringify(String(prompt).slice(0, 20))}` }) }));
  },

  log(js, py, ok, result) {
    $("#log-empty").hidden = true; $("#clearlog").disabled = false;
    $("#log").insertAdjacentHTML("beforeend",
      `<li><code>${esc(js)}</code><p class="res ${ok ? "ok" : "err"}">${result}</p>${py ? `<div class="py">Python: <code>${esc(py)}</code></div>` : ""}</li>`);
    $("#log").lastElementChild.scrollIntoView({ block: "nearest" });
  },

  show(from) {
    const run = models.state.run;
    if (this.source === "model" && this.agent && this.run !== run) {
      this.agent = null; this.from = null;
      this.log("model agent", "", false, "The model in Models was restarted or changed, so that agent no longer exists. Pick an agent again.");
    }
    $("#src-model-label").textContent = run ? `an agent from the running model (${ENGINES[models.state.id].label})` : "an agent from a model (starts it in Models)";
    $("#from-model").value = run ? models.state.id : "schelling";
    if (from) {
      const [mid, aid] = from.split(":");
      if (run && mid === models.state.id) { $("#src-model").checked = true; $("#from-aid").value = aid; this.useModel(Number(aid)); return; }
      const want = ENGINES[mid]?.label ?? mid;
      this.log(`link: agent ${aid} of ${want}`, "", false, run
        ? `The running model is ${esc(ENGINES[models.state.id].label)}, not ${esc(want)}. <a href="#/models/${encodeURIComponent(mid)}">Open ${esc(want)} in Models</a>, then use "Open this agent in Endowments".`
        : `No model is running. <a href="#/models/${encodeURIComponent(mid)}">Open ${esc(want)} in Models</a> first.`);
    }
    this.render();
  },

  render() {
    const model = this.source === "model";
    $("#sandbox-panel").hidden = model;
    $("#model-agent-panel").hidden = !model;
    $("#augment").hidden = model;
    $("#end-state").textContent = this.agent ? `${model ? `Agent ${this.from} of the running model` : "Agent a1"} holds ${this.agent.endowment.names().join(", ") || "no capabilities"}.` : "No agent yet. Choose its grants and construct it, or pick an agent from the running model.";
    for (const id of ["#reach", "#peek"]) $(id).disabled = !this.agent;
    $("#augment").disabled = !this.agent || this.agent.endowment.names().includes("model");
    const opts = model && this.agent ? [...this.agent.endowment.names(), "grid", "fs"] : ["rng", "locale", "model", "grid", "fs"];
    $("#capname").innerHTML = opts.map((o) => `<option value="${esc(o)}">${esc(o)}${o === "grid" ? " (the whole grid)" : o === "fs" ? " (the file system)" : ""}</option>`).join("");
  },

  construct() {
    const caps = $$('input[name="grant"]:checked').map((c) => c.value);
    const model = new Model(7), grid = new Grid(5, 5);
    const agent = new Agent("a1");
    grid.place(agent, [2, 2]);
    const grant = {};
    if (caps.includes("rng")) grant.rng = model.rngSubstream("a1");
    if (caps.includes("locale")) grant.locale = grid.localeFor(agent, 1, true, 1, { expose: [] });
    if (caps.includes("model")) grant.model = this.standIn();
    agent.endowment = model.endow(grant);
    this.agent = agent; this.source = "sandbox"; this.from = null;
    this.render();
    this.log(`agent.endowment = model.endow({ ${caps.join(", ")} })`, PY.construct(caps), true,
      `Constructed a sandbox agent. <code>agent.endowment.names()</code> → <code>${esc(JSON.stringify(agent.endowment.names()))}</code>`);
  },

  // Use an agent of model `id`: the running one if it is that model, else start it (as the Models tab would). The
  // Models tab then shows the same run, so switching tabs keeps the model.
  pickModel(id) {
    if (!models.state.run || models.state.id !== id) {
      models.select(id, "");
      history.replaceState(null, "", "#/endowments");
      this.log(`start ${ENGINES[id].label}`, "", true, `Started ${esc(ENGINES[id].label)} with its default settings; the Models tab shows this run.`);
    }
    if (!models.state.run) {   // the model could not start; Models shows why
      this.log(`start ${ENGINES[id].label}`, "", false, `${esc(ENGINES[id].label)} could not start. <a href="#/models/${encodeURIComponent(id)}">Open it in Models</a> to see why.`);
      return;
    }
    $("#src-model").checked = true; this.source = "model";
    $("#src-model-label").textContent = `an agent from the running model (${ENGINES[models.state.id].label})`;
    const first = models.state.run.agentIds()[0];
    if (first === undefined) { this.agent = null; this.render(); this.log("model agent", "", false, "The running model has no living agents."); return; }
    $("#from-aid").value = first;
    this.useModel(first);
  },

  useModel(aid) {
    const run = models.state.run;
    const info = run && run.inspect(aid);
    if (!info) { this.log(`model agent ${aid}`, "", false, `No living agent has id ${esc(aid)} in the running model.`); return; }
    this.agent = info.agent; this.source = "model"; this.from = aid; this.run = run;
    this.render();
    this.log(`agent = running model's agent ${aid}`, "", true,
      `Its endowment, as the model granted it: <code>${esc(JSON.stringify(info.agent.endowment.names()))}</code>. Only read-only methods will be called; the run is not changed.`);
  },

  reach() {
    const name = $("#capname").value;
    try {
      const cap = this.agent.cap(name);
      let extra = "";
      if (this.source === "model") {
        const reads = (READ_ONLY[name] ?? []).filter((m) => typeof cap[m] === "function");
        extra = reads.length ? " Read-only now: " + reads.map((m) => `<code>${esc(m)}()</code> → ${fmtRead(cap[m]())}`).join("; ") + "."
          : name === "rng" ? " Not called: every draw would advance this agent's random stream and change the run." : "";
      } else {
        if (name === "rng") extra = ` A draw: <code>cap.random()</code> → <code>${cap.random().toFixed(6)}</code>.`;
        if (name === "locale") extra = ` <code>cap.here()</code> → <code>${esc(JSON.stringify(cap.here()))}</code>; empty neighbour cells: ${cap.emptyCells().length}.`;
        if (name === "model") extra = ` <code>cap.ask("hello")</code> → <code>${esc(cap.ask("hello").value)}</code>.`;
      }
      this.log(`agent.cap(${JSON.stringify(name)})`, PY.reach(name), true, `Returned a capability with methods <code>${esc(Object.keys(cap).join(", "))}</code>.${extra}`);
    } catch (e) {
      const kind = e instanceof CapabilityError ? "CapabilityError" : e.name;
      this.log(`agent.cap(${JSON.stringify(name)})`, PY.reach(name), false, `Throws <code>${esc(kind)}</code>: ${esc(e.message)}`);
    }
  },

  augment() {   // sandbox only: would grant; the sandbox agent is the page's own
    const before = this.agent.endowment;
    const richer = before.augmented({ model: this.standIn() });
    this.agent.endowment = richer;
    this.render();
    this.log(`agent.endowment = agent.endowment.augmented({ model })`, PY.augment(), true,
      `A new endowment: <code>${esc(JSON.stringify(richer.names()))}</code>. The original is unchanged: <code>${esc(JSON.stringify(before.names()))}</code>.`);
  },

  peek() {
    const keys = Object.keys(this.agent.endowment);
    const frozen = Object.isFrozen(this.agent.endowment);
    this.log(`Object.keys(agent.endowment)`, PY.peek(), true,
      `<code>${esc(JSON.stringify(keys))}</code>. Only ${keys.length} methods are visible: no property exposes the granted map, which lives in a closure. ` +
      (frozen ? "The endowment object is frozen (SES <code>harden</code>), so it cannot be modified either." : "This page is not hardened, so the endowment object itself is not frozen; SES <code>lockdown()</code> with <code>harden()</code> would freeze it."));
  },

  init() {
    $("#construct").addEventListener("click", () => this.construct());
    $("#reach").addEventListener("click", () => this.reach());
    $("#augment").addEventListener("click", () => this.augment());
    $("#peek").addEventListener("click", () => this.peek());
    $("#use-model-agent").addEventListener("click", () => this.useModel(Number($("#from-aid").value)));
    $("#from-aid").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("#use-model-agent").click(); } });
    for (const radio of $$('input[name="source"]')) radio.addEventListener("change", () => {
      this.source = $("#src-model").checked ? "model" : "sandbox";
      this.agent = null; this.from = null;
      if (this.source === "model") { this.pickModel($("#from-model").value); return; }
      this.render();
    });
    $("#from-model").innerHTML = ENGINE_ORDER.map((id) => `<option value="${id}">${esc(ENGINES[id].label)}</option>`).join("");
    $("#from-model").addEventListener("change", () => this.pickModel($("#from-model").value));
    $("#clearlog").addEventListener("click", () => {
      $("#log").innerHTML = "";
      $("#log-empty").hidden = false;
      $("#clearlog").disabled = true;
      (this.source === "model" ? $("#use-model-agent") : $("#construct")).focus();
    });
    $("#endow-head").innerHTML = `<h2 id="end-h">Endowments</h2>
      <p class="lede"><strong>Looking at an agent here never changes its run.</strong> The sandbox agent lives only on this tab and is placed in no model. An agent from a model belongs to the run the Models tab shows: this tab only reads it, so no step runs and no random draw is made. Picking another model here starts that model in Models. The tab shows the one rule baseAgent rests on: an agent can reach exactly what its model granted, and nothing else.</p>
      ${strip({ question: "What can an agent reach, and what happens when it reaches further?",
        runs: "The Endo.js core's own <code>makeEndowment</code> and <code>Agent</code>, or a real agent of the model in Models.",
        read: "Each log line is one call, what came back, and the same call in Python.",
        next: "Reach for <code>grid</code>: it throws, because no agent is ever granted the whole grid." })}
      ${statusLine({ runs: "<code>ports/endojs/core/</code> (sandbox) or the running model's agent", standin: "the sandbox's <code>model</code> handle (the Endo.js port has no CapabilityManager)", computed: "nothing" })}`;
  },
};

// ---------------------------------------------------------------------------------------------- Message Bus
const bus = {
  init() {
    $("#bus-head").innerHTML = `<h2 id="bus-h">Message Bus</h2>
      <p class="lede">Provider-agnostic cross-repository coordination via <code>agentteams-coord</code> (<code>v1.7.7</code>): post-quantum E2EE envelopes, <code>write_policy == "orchestrator-only"</code> enforcement, fail-closed <code>false</code>/<code>false</code> kill switches, and Experiment 5 real-bus hardening.</p>
      ${strip({ question: "How does baseAgent coordinate across repositories without breaking POLA or confinement?",
        runs: "Nothing in the browser: a reference view of the host-side <code>agentteams-coord</code> Maildir bus architecture.",
        read: "Review the three panels below for transport cryptography, write-policy guards, and the five-stage message lifecycle.",
        next: "Switch to <a href=\"#/endowments\">Endowments</a> to test capability isolation, or <a href=\"#/api\">API browser</a> for <code>augment.gateway_client</code> and <code>augment.sealed</code>." })}
      ${statusLine({ runs: "reference architecture (no live bus I/O in browser)", standin: "none", computed: "nothing" })}`;
  },
};

// ---------------------------------------------------------------------------------------------- Manuscripts view
function safeRelHref(p) {
  if (!p || typeof p !== "string") return "";
  const segs = p.replace(/^\/+/, "").split("/").filter(Boolean);
  if (!segs.length || segs.some((s) => s === "..")) return "";
  return "../" + segs.map(encodeURIComponent).join("/");
}

const manuscriptsView = {
  items: [],
  loadFailed: false,
  init(ref) {
    this.loadFailed = false;
    this.items = Array.isArray(ref && ref.manuscripts) ? ref.manuscripts : [];
    this.render(null);
  },
  render(targetSlug = null) {
    const el = $("#manuscripts-list");
    const alertEl = $("#manuscripts-alert");
    if (!el) return;
    if (alertEl) { alertEl.hidden = true; alertEl.textContent = ""; }
    if (this.loadFailed) {
      el.innerHTML = `<p class="hint">The manuscript index could not be loaded because <code>api.json</code> was unavailable. You can still browse the static <a href="../manuscripts/">Manuscripts page</a>.</p>`;
      return;
    }
    if (!this.items.length) {
      el.innerHTML = `<p class="hint">No manuscripts are registered yet. See <a href="../manuscripts/">Manuscripts</a>.</p>`;
      return;
    }
    let matched = !targetSlug;
    el.innerHTML = this.items.map((m) => {
      const slug = m.slug || "";
      const isTarget = !!targetSlug && slug === targetSlug;
      if (isTarget) matched = true;
      const title = esc(m.title || slug || "Untitled");
      const subtitle = m.subtitle ? `<p class="ms-subtitle">${esc(m.subtitle)}</p>` : "";
      const authors = Array.isArray(m.authors) && m.authors.length ? esc(m.authors.join(", ")) : "";
      const affiliations = m.affiliations ? esc(m.affiliations) : "";
      const statusDate = [m.status ? `<code>${esc(m.status)}</code>` : "", m.date ? esc(m.date) : "", m.experiment_ref ? esc(m.experiment_ref) : ""].filter(Boolean).join(" · ");
      const versions = Array.isArray(m.baseagent_versions) && m.baseagent_versions.length
        ? m.baseagent_versions.map((v) => `<code>${esc(v)}</code>`).join(", ")
        : "";
      const metaRows = [
        authors ? `<dt>Authors</dt><dd>${authors}</dd>` : "",
        affiliations ? `<dt>Affiliations</dt><dd>${affiliations}</dd>` : "",
        statusDate ? `<dt>Status</dt><dd>${statusDate}</dd>` : "",
        versions ? `<dt>baseAgent</dt><dd>${versions}</dd>` : "",
      ].filter(Boolean).join("");
      const readerHref = safeRelHref(m.reader_path);
      const pdfHref = safeRelHref(m.pdf_path);
      const texHref = safeRelHref(m.tex_path);
      return `<article class="panel ms-card${isTarget ? " is-target" : ""}" id="ms-${esc(slug)}">
        <h3>${title}</h3>
        ${subtitle}
        ${metaRows ? `<dl class="kv ms-meta">${metaRows}</dl>` : ""}
        ${m.abstract ? `<p class="ms-abstract">${esc(m.abstract)}</p>` : ""}
        <div class="ms-actions">
          ${readerHref ? `<a class="primary ms-btn" href="${esc(readerHref)}">Open interactive reader <span aria-hidden="true">→</span><span class="visually-hidden"> for ${title}</span></a>` : ""}
          ${pdfHref ? `<a class="ms-btn" href="${esc(pdfHref)}">View PDF<span class="visually-hidden"> for ${title}</span></a>` : ""}
          ${texHref ? `<a class="ms-btn" href="${esc(texHref)}">LaTeX source (.tex)<span class="visually-hidden"> for ${title}</span></a>` : ""}
        </div>
      </article>`;
    }).join("");
    if (targetSlug && !matched && alertEl) {
      alertEl.hidden = false;
      alertEl.textContent = `No manuscript matched "${targetSlug}". Showing all registered manuscripts below.`;
    } else if (targetSlug && matched) {
      const card = document.getElementById(`ms-${targetSlug}`);
      if (card) card.scrollIntoView({ block: "nearest" });
    }
  },
};

// ---------------------------------------------------------------------------------------------- boot
endowments.init();
models.init();
bus.init();
why.init();
// read-only test hook: lets the end-to-end harness compare the page's runs with Node runs of the same modules
window.__explorer = Object.freeze({ realm: () => globalThis.__realm ?? null, models: models.testHook });
fetch("api.json")
  .then((r) => { if (!r.ok) throw new Error(`api.json: HTTP ${r.status}`); return r.json(); })
  .then((ref) => { api.init(ref); manuscriptsView.init(ref); lastView = route(); })
  .catch((e) => {
    manuscriptsView.loadFailed = true;
    const el = $("#load-error");
    el.hidden = false;
    el.textContent = `The API index could not be loaded (${e.message}). The API browser and Manuscripts views need api.json next to this page; Endowments and Models still work. Serve the site over HTTP rather than opening the file directly.`;
    $("#version").textContent = "";
    $("#foot-version").textContent = "unavailable";
    $("#detail").innerHTML = `<p class="hint">The API index could not be loaded. Serve the site over HTTP or open the static <a href="../api-reference/">API reference</a>.</p>`;
    lastView = route();
  });
