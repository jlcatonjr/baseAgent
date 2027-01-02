// why.js: the classic explorer's "Why baseAgent" view: failure-mode diagnostic, 5 positioning clusters, the
// 42-feature inventory with stability-tier filters, and the honest-ceiling table. The catalogue itself lives in
// ./why-data.mjs, shared with the landing workbench; this file only renders it. Zero network beyond the explorer's
// own api.json (used to turn a bare symbol into its #/api/<module>/<name> route), SES-safe.

import { $, $$, esc, strip, statusLine } from "./ui.js";
import {
  TIERS, TIER_BY_ID, DOMAINS, DOMAIN_BY_ID, CLUSTERS, FEATURES, FEATURE_BY_ID, LIMITS, OP_RISKS,
} from "./why-data.mjs";

// symbol name -> module, filled from api.json; until it loads, an API action links to the API browser's index
const SYMBOL_MODULE = new Map();
const MODULES = new Set();
fetch("api.json").then((r) => r.json()).then((api) => {
  for (const m of api.modules) {
    MODULES.add(m.module);
    for (const s of m.symbols) if (!SYMBOL_MODULE.has(s.name)) SYMBOL_MODULE.set(s.name, m.module);
  }
  if (ready) { renderClusterDetail(); renderInventory(); }
}).catch(() => {});
let ready = false;

// views this page has; any other (the landing page's Overview) opens on the site root
const EXPLORER_VIEWS = new Set(["api", "endowments", "models", "manuscripts", "bus", "why"]);
function actionHref(a) {
  if (a.kind === "view") return EXPLORER_VIEWS.has(a.value) ? `#/${encodeURIComponent(a.value)}` : `../#/${encodeURIComponent(a.value)}`;
  if (a.kind === "model") return `#/models/${encodeURIComponent(a.value)}`;
  if (a.kind === "api") {
    if (MODULES.has(a.value)) return `#/api/${encodeURIComponent(a.value)}`;
    const mod = SYMBOL_MODULE.get(a.value);
    return mod ? `#/api/${encodeURIComponent(mod)}/${encodeURIComponent(a.value)}` : "#/api";
  }
  // landing-relative links (./explorer/index.html#/bus) become this page's own routes
  const hash = String(a.value).split("#")[1];
  return hash ? `#${hash}` : a.value;
}

const state = {
  cluster: "C-1",
  q: "",
  domain: "",
  clusterFilter: "",
  tiers: new Set(TIERS.map((t) => t.id)),
};

function tierBadge(id) {
  const t = TIER_BY_ID[id] ?? { id, cls: "tier-internal" };
  return `<span class="tier-badge ${esc(t.cls)}">${esc(t.id)}</span>`;
}

function renderClusterNav() {
  const nav = $("#why-fm-list");
  if (!nav) return;
  nav.innerHTML = CLUSTERS.map((c) => {
    const active = c.id === state.cluster;
    return `<button type="button" class="why-fm-btn${active ? " active" : ""}" data-cluster="${esc(c.id)}" aria-pressed="${active}">
      <span class="why-fm-code">${esc(c.fmId)} &rarr; ${esc(c.id)}</span>
      <span class="why-fm-title">${esc(c.fmTitle)}</span>
    </button>`;
  }).join("");
  for (const btn of $$(".why-fm-btn", nav)) {
    btn.addEventListener("click", () => {
      state.cluster = btn.dataset.cluster;
      renderClusterNav();
      renderClusterDetail();
      renderResiduals();
    });
  }
}

function renderClusterDetail() {
  const box = $("#why-cluster-detail");
  if (!box) return;
  const c = CLUSTERS.find((x) => x.id === state.cluster) ?? CLUSTERS[0];
  box.innerHTML = `
    <div class="why-cd-head">
      <div>
        <p class="why-kicker">${esc(c.fmId)}: ${esc(c.fmTitle)}</p>
        <h4>${esc(c.id)}: ${esc(c.title)}</h4>
      </div>
      <div class="why-badges">${c.tiers.map(tierBadge).join("")}</div>
    </div>
    <p class="why-fm-problem"><strong>Failure mode diagnosed:</strong> ${esc(c.fmDesc)}</p>
    <p class="why-standout"><strong>Standout mechanism:</strong> ${esc(c.standout)}</p>
    <p>${esc(c.distinctive)}</p>
    <div class="why-cd-cols">
      <div>
        <h5>Core features</h5>
        <ul class="bus-list">${c.coreFeatures.map((fid) => `<li><code>${esc(fid)}</code> ${esc(FEATURE_BY_ID[fid]?.name ?? "")}</li>`).join("")}</ul>
      </div>
      <div>
        <h5>Design contrast</h5>
        <dl class="kv why-cmp">
          <dt>General ABM frameworks</dt><dd>${esc(c.compareAbm)}</dd>
          <dt>General LLM-agent frameworks</dt><dd>${esc(c.compareLlm)}</dd>
          <dt>baseAgent</dt><dd>${esc(c.compareBase)}</dd>
        </dl>
        <p class="hint">What each kind of framework builds in and what it leaves to the modeller. Not a benchmark.</p>
      </div>
    </div>
    <div class="why-cd-foot">
      <div class="why-meta-tags">
        <span><strong>Domains:</strong> ${c.domains.map((d) => `<code>${esc(d)}</code>`).join(", ")}</span>
        <span><strong>Known limits:</strong> ${c.limits.map((r) => `<code>${esc(r)}</code>`).join(", ")}</span>
      </div>
      <div class="btn-row">
        <button type="button" id="why-filter-by-cluster" class="primary">Filter inventory to ${esc(c.id)} features</button>
        ${c.actions.map((a) => `<a class="why-link-btn" href="${esc(actionHref(a))}">${esc(a.label)}</a>`).join("")}
      </div>
    </div>`;
  $("#why-filter-by-cluster", box).addEventListener("click", () => {
    state.clusterFilter = c.id;
    $("#why-cluster-sel").value = c.id;
    renderInventory();
    $("#why-inv-h").scrollIntoView({ behavior: "smooth", block: "start" });
  });
}

function isDefaultFilters() {
  return !state.q && !state.domain && !state.clusterFilter && state.tiers.size === TIERS.length;
}

function filteredFeatures() {
  const q = state.q.trim().toLowerCase();
  return FEATURES.filter((f) => {
    if (state.domain && f.domain !== state.domain) return false;
    if (state.clusterFilter && !f.clusters.includes(state.clusterFilter)) return false;
    if (!state.tiers.has(f.stability)) return false;
    if (q) {
      const hay = `${f.id} ${f.domain} ${f.name} ${f.modules} ${f.stability} ${f.qualifier} ${f.substance} ${f.value} ${f.clusters.join(" ")}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderInventory() {
  const list = filteredFeatures();
  $("#why-count").textContent = `Showing ${list.length} of ${FEATURES.length} features`;
  $("#why-reset").disabled = isDefaultFilters();

  const cards = $("#why-cards");
  if (!list.length) {
    cards.innerHTML = `<p class="empty">No features match the current filters. Try clearing the search box or enabling more stability tiers.</p>`;
  } else {
    cards.innerHTML = list.map((f) => {
      const dom = DOMAIN_BY_ID[f.domain];
      const qual = f.qualifier ? `<span class="why-qual">(${esc(f.qualifier)})</span>` : "";
      const cTags = f.clusters.length
        ? f.clusters.map((cid) => `<span class="why-ctag">${esc(cid)}</span>`).join("")
        : `<span class="why-ctag why-ctag-muted">Governance / Aux</span>`;
      const links = f.actions.length
        ? `<div class="why-card-links">${f.actions.map((a) => `<a href="${esc(actionHref(a))}">${esc(a.label)}</a>`).join("")}</div>`
        : "";
      return `<article class="why-card">
        <div class="why-card-top">
          <span class="why-dom-tag" title="${esc(dom.label)}">${esc(f.domain)} &middot; ${esc(dom.label)}</span>
          <div class="why-card-badges">${tierBadge(f.stability)} ${cTags}</div>
        </div>
        <h4>${esc(f.name)} ${qual}</h4>
        <p class="why-mods"><code>${esc(f.modules)}</code></p>
        <p class="why-sum">${esc(f.substance)}</p>
        <p class="why-sum why-val"><strong>Why it matters:</strong> ${esc(f.value)}</p>
        ${links}
      </article>`;
    }).join("");
  }

  const tbody = $("#why-table tbody");
  tbody.innerHTML = list.map((f) => `<tr>
    <td><code>${esc(f.domain)}</code></td>
    <td><strong>${esc(f.name)}</strong></td>
    <td>${esc(f.stability)}${f.qualifier ? ` (${esc(f.qualifier)})` : ""}</td>
    <td>${f.clusters.length ? f.clusters.map((c) => `<code>${esc(c)}</code>`).join(", ") : "—"}</td>
    <td><code>${esc(f.modules)}</code></td>
    <td>${esc(f.substance)} ${esc(f.value)}</td>
  </tr>`).join("");
}

function renderResiduals() {
  const c = CLUSTERS.find((x) => x.id === state.cluster) ?? CLUSTERS[0];
  const linked = new Set(c.limits);
  $("#why-res-note").innerHTML = `Highlighted rows (<code>${c.limits.map(esc).join("</code>, <code>")}</code>) are the known limits tied to the selected cluster <strong>${esc(c.id)}</strong>.`;
  $("#why-res-body").innerHTML = LIMITS.map((r) => `<tr class="${linked.has(r.id) ? "why-res-hit" : ""}">
    <td><code>${esc(r.id)}</code></td>
    <td><strong>${esc(r.layer)}</strong></td>
    <td>${esc(r.enforces)}</td>
    <td>${esc(r.ceiling)}</td>
  </tr>`).join("");
}

export function show(query = "") {
  const p = new URLSearchParams(query);
  const cid = p.get("cluster");
  const did = p.get("domain");
  if (cid && CLUSTERS.some((c) => c.id === cid)) {
    state.cluster = cid;
    renderClusterNav();
    renderClusterDetail();
    renderResiduals();
  }
  if (did && DOMAIN_BY_ID[did]) {
    state.domain = did;
    $("#why-dom-sel").value = did;
    renderInventory();
  }
}

export function init() {
  const head = $("#why-head");
  if (!head) return;
  head.innerHTML = `<h2 id="why-h">Why baseAgent</h2>
    <p class="lede">Every agent in baseAgent is first a fast, POLA-bounded ABM object; LLM access is an optional, revocable, budgeted, code-grounded, falsifiable capability. Explore all ${FEATURES.length} features across 8 domains, see which feature clusters address five recurring LLM-ABM failure modes, and review the honest ceiling.</p>
    ${strip({
      question: "What features does baseAgent ship, and which of them address the recurring failure modes of LLM-integrated ABMs?",
      runs: "Nothing in the browser: an interactive, audited feature catalog and failure-mode diagnostic grounded in <code>STABILITY.md</code> and the source tree.",
      read: "Pick an LLM-ABM failure mode (<code>FM-1</code>–<code>FM-5</code>) to inspect its cluster, filter the 42-feature inventory by domain or stability tier, and check the honest-ceiling table below.",
      next: "Click <strong>FM-1 &rarr; C-1</strong> then follow <em>Try Endowment Lab</em> into <a href=\"#/endowments\">Endowments</a>, or filter the inventory to <code>Experimental</code> to inspect the Script Harness.",
    })}
    ${statusLine({ runs: "audited static catalog (<code>STABILITY.md</code> &amp; source tree; zero network)", standin: "none", computed: "client-side filtering and cross-highlighting" })}`;

  const domSel = $("#why-dom-sel");
  domSel.innerHTML = `<option value="">All 8 domains</option>` + DOMAINS.map((d) =>
    `<option value="${esc(d.id)}">${esc(d.id)}: ${esc(d.label)}</option>`).join("");

  const cSel = $("#why-cluster-sel");
  cSel.innerHTML = `<option value="">All clusters</option>` + CLUSTERS.map((c) =>
    `<option value="${esc(c.id)}">${esc(c.id)}: ${esc(c.title)}</option>`).join("");

  const tiersEl = $("#why-tiers");
  tiersEl.innerHTML = `<legend>Stability tier</legend>` + TIERS.map((t) =>
    `<label title="${esc(t.desc)}"><input type="checkbox" name="why-tier" value="${esc(t.id)}" checked> ${tierBadge(t.id)}</label>`).join("");

  $("#why-q").addEventListener("input", (e) => { state.q = e.target.value; renderInventory(); });
  domSel.addEventListener("change", (e) => { state.domain = e.target.value; renderInventory(); });
  cSel.addEventListener("change", (e) => { state.clusterFilter = e.target.value; renderInventory(); });
  for (const cb of $$('input[name="why-tier"]', tiersEl)) {
    cb.addEventListener("change", () => {
      if (cb.checked) state.tiers.add(cb.value); else state.tiers.delete(cb.value);
      renderInventory();
    });
  }
  $("#why-reset").addEventListener("click", () => {
    state.q = "";
    state.domain = "";
    state.clusterFilter = "";
    state.tiers = new Set(TIERS.map((t) => t.id));
    $("#why-q").value = "";
    domSel.value = "";
    cSel.value = "";
    for (const cb of $$('input[name="why-tier"]', tiersEl)) cb.checked = true;
    renderInventory();
  });

  $("#why-op-risks").innerHTML = OP_RISKS.map((r) =>
    `<li><strong>${esc(r.title)}:</strong> ${esc(r.detail)}</li>`).join("");

  renderClusterNav();
  renderClusterDetail();
  renderInventory();
  renderResiduals();
  ready = true;
}
