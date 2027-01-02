// why-view.mjs — Interactive 3-tab "Why baseAgent" workbench for the unified Obsidian Signal landing app.
// Tab 1: Failure Modes (FM-1..FM-5 -> C-1..C-5) with inline feature preview
// Tab 2: Feature Explorer (42 features, 8 domains) master-detail split pane
// Tab 3: Honest Ceiling (9 known limits, 5 operational risks) with cluster filter
// Zero network, zero external dependencies, SES-safe.

import {
  TIERS, TIER_BY_ID, DOMAINS, DOMAIN_BY_ID, CLUSTERS, CLUSTER_BY_ID, FEATURES, FEATURE_BY_ID, LIMITS, OP_RISKS
} from "../explorer/why-data.mjs";
export { TIERS, DOMAINS, CLUSTERS, FEATURES, LIMITS, OP_RISKS } from "../explorer/why-data.mjs";

const SUBTABS = ["modes", "catalog", "ceiling"];

export function mountWhyView({ $, $$, esc, onJumpApi, onJumpModel, onJumpView }) {
  const root = $("#view-why");
  if (!root) return { selectCluster() {}, applyQuery() {} };

  const state = {
    subtab: "modes",
    cluster: "C-1",
    inlineFid: "F-02",
    returnCluster: null,
    selectedFid: "F-02",
    q: "",
    domain: "",
    clusterFilter: "",
    tiers: new Set(TIERS.map((t) => t.id)),
    ceilingFilter: "all",
    focusLimit: null,
  };

  function tierCode(id) {
    const t = TIER_BY_ID[id] ?? { glyph: "○", code: "INT", cls: "tier-internal" };
    return `<span class="why-tcode ${esc(t.cls)}" aria-label="${esc(id)}">${t.glyph} ${esc(t.code)}</span>`;
  }

  function runAction(kind, value) {
    if (kind === "api") onJumpApi(value);
    else if (kind === "model") onJumpModel(value);
    else if (kind === "view") onJumpView(value);
  }

  function wireActions(container) {
    $$("[data-why-act]", container).forEach((btn) => {
      btn.addEventListener("click", () => runAction(btn.dataset.whyKind, btn.dataset.whyAct));
    });
  }

  // ---- Top 3-tab switcher (WAI-ARIA tablist + roving tabindex) ----
  const tabBtns = $$("#why-subtabs [role='tab']");
  function switchSubtab(tab, focusTab = false) {
    if (!SUBTABS.includes(tab)) tab = "modes";
    state.subtab = tab;
    tabBtns.forEach((b) => {
      const sel = b.dataset.subtab === tab;
      b.setAttribute("aria-selected", String(sel));
      b.tabIndex = sel ? 0 : -1;
      if (sel && focusTab) b.focus();
    });
    SUBTABS.forEach((id) => {
      const panel = $(`#why-panel-${id}`);
      if (panel) panel.hidden = id !== tab;
    });
  }
  tabBtns.forEach((b, i) => {
    b.addEventListener("click", () => {
      if (b.dataset.subtab !== "catalog") state.returnCluster = null;
      switchSubtab(b.dataset.subtab);
    });
    b.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") { e.preventDefault(); switchSubtab(SUBTABS[(i + 1) % SUBTABS.length], true); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); switchSubtab(SUBTABS[(i - 1 + SUBTABS.length) % SUBTABS.length], true); }
      else if (e.key === "Home") { e.preventDefault(); switchSubtab(SUBTABS[0], true); }
      else if (e.key === "End") { e.preventDefault(); switchSubtab(SUBTABS[SUBTABS.length - 1], true); }
    });
  });

  // ---- Helper: drill into Tab 2 preserving cluster scope & return breadcrumb ----
  function drillIntoCatalog({ clusterId = null, featureId = null }) {
    state.returnCluster = clusterId;
    state.clusterFilter = clusterId || "";
    state.domain = "";
    state.q = "";
    state.tiers = new Set(TIERS.map((t) => t.id));
    syncFilterControls();
    const list = filteredFeatures();
    state.selectedFid = (featureId && list.some((f) => f.id === featureId)) ? featureId : (list[0]?.id ?? null);
    renderCatalog();
    switchSubtab("catalog");
    if (state.selectedFid) {
      $(`#why-opt-${state.selectedFid}`)?.scrollIntoView({ block: "nearest" });
    }
    const h = $("#why-feat-detail h3");
    if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
  }

  // ---- Tab 1: Failure Modes diagnostic workbench with inline feature preview ----
  function renderClusterRail() {
    const rail = $("#why-fm-list");
    rail.innerHTML = CLUSTERS.map((c) => {
      const sel = c.id === state.cluster;
      const nFeat = FEATURES.filter((f) => f.clusters.includes(c.id)).length;
      return `<button type="button" role="tab" id="why-tab-${esc(c.id)}" aria-controls="why-cluster-detail" aria-selected="${sel}" tabindex="${sel ? 0 : -1}" class="why-fm-btn${sel ? " active" : ""}" data-cluster="${esc(c.id)}">
        <span class="why-fm-top"><span class="why-fm-code">${esc(c.fmId)} &rarr; ${esc(c.id)}</span><span class="why-fm-cnt">${nFeat} features</span></span>
        <span class="why-fm-title">${esc(c.fmTitle)}</span>
      </button>`;
    }).join("");
    const btns = $$(".why-fm-btn", rail);
    btns.forEach((btn, idx) => {
      btn.addEventListener("click", () => {
        state.cluster = btn.dataset.cluster;
        const c = CLUSTER_BY_ID[state.cluster];
        state.inlineFid = c.coreFeatures[0];
        renderClusterRail();
        renderClusterDetail();
      });
      btn.addEventListener("keydown", (e) => {
        let next = null;
        if (e.key === "ArrowDown") next = (idx + 1) % btns.length;
        else if (e.key === "ArrowUp") next = (idx - 1 + btns.length) % btns.length;
        else if (e.key === "Home") next = 0;
        else if (e.key === "End") next = btns.length - 1;
        if (next !== null) {
          e.preventDefault();
          state.cluster = CLUSTERS[next].id;
          state.inlineFid = CLUSTERS[next].coreFeatures[0];
          renderClusterRail();
          renderClusterDetail();
          $(`#why-tab-${state.cluster}`)?.focus();
        }
      });
    });
  }

  function renderInlineFeaturePreview(c) {
    const box = $("#why-inline-preview");
    if (!box) return;
    const f = FEATURE_BY_ID[state.inlineFid] ?? FEATURE_BY_ID[c.coreFeatures[0]];
    if (!f) return;
    const dom = DOMAIN_BY_ID[f.domain];
    const firstAct = f.actions[0];
    box.innerHTML = `
      <div class="why-ip-head">
        <div>
          <span class="meta-label" style="margin-bottom:0.15rem;">${esc(f.id)} · ${esc(f.domain)} // ${esc(dom.label)}</span>
          <h4>${esc(f.name)}</h4>
        </div>
        ${tierCode(f.stability)}
      </div>
      <div class="why-ip-body">
        <p class="why-fd-substance"><strong>What it does:</strong> ${esc(f.substance)}</p>
        <p class="why-fd-value"><strong>Why it matters:</strong> ${esc(f.value)}</p>
      </div>
      <div class="why-ip-foot">
        <button type="button" class="btn sm primary" id="why-ip-open">Open full spec &amp; modules in Explorer &rarr;</button>
        ${firstAct
          ? (firstAct.kind === "href"
            ? `<a class="btn sm" href="${esc(firstAct.value)}">${esc(firstAct.label)} ↗</a>`
            : `<button type="button" class="btn sm" data-why-kind="${esc(firstAct.kind)}" data-why-act="${esc(firstAct.value)}">${esc(firstAct.label)}</button>`)
          : ""}
      </div>`;
    $("#why-ip-open", box).addEventListener("click", () => {
      drillIntoCatalog({ clusterId: c.id, featureId: f.id });
    });
    wireActions(box);
  }

  function renderClusterDetail() {
    const box = $("#why-cluster-detail");
    const c = CLUSTER_BY_ID[state.cluster] ?? CLUSTERS[0];
    if (!c.coreFeatures.includes(state.inlineFid)) state.inlineFid = c.coreFeatures[0];
    const nFeat = FEATURES.filter((f) => f.clusters.includes(c.id)).length;
    box.setAttribute("aria-labelledby", `why-tab-${c.id}`);
    box.innerHTML = `
      <div class="why-cd-head">
        <div>
          <span class="meta-label" style="margin-bottom:0.25rem;">${esc(c.fmId)} // ${esc(c.fmTitle)} · Domains ${c.domains.join(", ")}</span>
          <h3>${esc(c.id)}: ${esc(c.title)}</h3>
        </div>
        <div class="why-tier-inline">${c.tiers.map(tierCode).join("")}</div>
      </div>
      <p class="why-problem"><strong>The problem:</strong> ${esc(c.fmDesc)}</p>
      <p class="why-standout"><strong>Key mechanism:</strong> ${esc(c.standout)}</p>
      <p class="why-prose">${esc(c.distinctive)}</p>

      <div class="why-cmp-grid">
        <div class="why-cmp-cell">
          <span class="meta-label">General ABM frameworks</span>
          <p>${esc(c.compareAbm)}</p>
        </div>
        <div class="why-cmp-cell">
          <span class="meta-label">General LLM-agent frameworks</span>
          <p>${esc(c.compareLlm)}</p>
        </div>
        <div class="why-cmp-cell why-cmp-base">
          <span class="meta-label">baseAgent</span>
          <p>${esc(c.compareBase)}</p>
        </div>
      </div>
      <p class="why-cmp-note">Design contrasts: what each kind of framework builds in and what it leaves to the modeller. Not a benchmark.</p>

      <div class="why-inline-sec">
        <div class="why-inline-hdr">
          <span class="meta-label" style="margin:0;">Core features (select one to preview)</span>
          <button type="button" class="btn sm" id="why-open-cluster-catalog">Browse all ${nFeat} ${esc(c.id)} features &rarr;</button>
        </div>
        <div class="why-ip-tabs" role="group" aria-label="Core features in ${esc(c.id)}">
          ${c.coreFeatures.map((fid) => {
            const f = FEATURE_BY_ID[fid];
            const active = fid === state.inlineFid;
            return `<button type="button" class="why-ip-pill${active ? " active" : ""}" data-ip-fid="${esc(fid)}" aria-pressed="${active}"><span class="mono">${esc(fid)}</span> ${esc(f.name)}</button>`;
          }).join("")}
        </div>
        <div id="why-inline-preview" class="why-inline-feat"></div>
      </div>

      <div class="why-res-strip">
        <span class="meta-label" style="margin:0;">Known limits:</span>
        <div class="why-chip-list">
          ${c.limits.map((rid) => `<button type="button" class="why-jump-chip why-res-chip" data-jump-res="${esc(rid)}">${esc(rid)} &rarr;</button>`).join("")}
        </div>
      </div>

      <div class="why-cd-foot">
        ${c.actions.map((a) => `<button type="button" class="btn sm${a.primary ? " primary" : ""}" data-why-kind="${esc(a.kind)}" data-why-act="${esc(a.value)}">${esc(a.label)}</button>`).join("")}
      </div>`;

    $$("[data-ip-fid]", box).forEach((b) => {
      b.addEventListener("click", () => {
        state.inlineFid = b.dataset.ipFid;
        $$("[data-ip-fid]", box).forEach((x) => {
          const a = x === b;
          x.classList.toggle("active", a);
          x.setAttribute("aria-pressed", String(a));
        });
        renderInlineFeaturePreview(c);
      });
    });

    $("#why-open-cluster-catalog", box).addEventListener("click", () => {
      drillIntoCatalog({ clusterId: c.id, featureId: state.inlineFid });
    });
    $$("[data-jump-res]", box).forEach((b) => {
      b.addEventListener("click", () => {
        state.ceilingFilter = c.id;
        state.focusLimit = b.dataset.jumpRes;
        renderCeiling();
        switchSubtab("ceiling");
      });
    });
    wireActions(box);
    renderInlineFeaturePreview(c);
  }

  // ---- Tab 2: Feature Explorer (master-detail split pane + context banner) ----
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

  function syncFilterControls() {
    $("#why-q").value = state.q;
    $("#why-dom-sel").value = state.domain;
    $("#why-cluster-sel").value = state.clusterFilter;
    $$("#why-tiers button[data-tier]").forEach((b) => {
      b.setAttribute("aria-pressed", String(state.tiers.has(b.dataset.tier)));
    });
  }

  function renderContextBanner(listLen) {
    const banner = $("#why-cat-banner");
    const activeCluster = state.returnCluster || state.clusterFilter;
    if (!activeCluster || !CLUSTER_BY_ID[activeCluster]) {
      banner.hidden = true;
      return;
    }
    const c = CLUSTER_BY_ID[activeCluster];
    banner.hidden = false;
    banner.innerHTML = `
      <button type="button" class="btn sm" id="why-back-cluster">&larr; Back to ${esc(c.fmId)} &middot; ${esc(c.id)}: ${esc(c.fmTitle)}</button>
      <span class="why-banner-msg">Showing <strong>${listLen}</strong> of ${FEATURES.length} features addressing <strong>${esc(c.id)}</strong></span>
      <button type="button" class="btn sm" id="why-show-all-42">Show all ${FEATURES.length} features</button>`;
    $("#why-back-cluster", banner).addEventListener("click", () => {
      state.cluster = c.id;
      state.returnCluster = null;
      renderClusterRail();
      renderClusterDetail();
      switchSubtab("modes");
    });
    $("#why-show-all-42", banner).addEventListener("click", () => {
      state.returnCluster = null;
      state.clusterFilter = "";
      state.domain = "";
      state.q = "";
      state.tiers = new Set(TIERS.map((t) => t.id));
      syncFilterControls();
      renderCatalog();
    });
  }

  function renderFeatureDetail(f) {
    const pane = $("#why-feat-detail");
    if (!f) {
      pane.innerHTML = `<p class="why-prose">No features match the current filters. Clear the search box or enable another stability tier.</p>`;
      return;
    }
    const dom = DOMAIN_BY_ID[f.domain];
    const tier = TIER_BY_ID[f.stability];
    const linkedClusters = f.clusters.map((cid) => CLUSTER_BY_ID[cid]).filter(Boolean);
    const linkedLimits = [...new Set(linkedClusters.flatMap((c) => c.limits))];
    if (!linkedLimits.length && f.domain === "D-8") linkedLimits.push("R-9");

    pane.innerHTML = `
      <div class="why-fd-head">
        <span class="meta-label" style="margin:0;">${esc(f.domain)} // ${esc(dom.label)}</span>
        <span class="mono" style="font-size:0.84rem;color:var(--muted);">${esc(f.id)}</span>
      </div>
      <h3>${esc(f.name)}</h3>
      ${f.qualifier ? `<p class="why-fd-qual">${esc(f.qualifier)}</p>` : ""}

      <div class="why-contract-strip">
        ${tierCode(f.stability)}
        <span><strong>${esc(f.stability)}:</strong> ${esc(tier.desc)}</span>
      </div>

      <div class="why-fd-meaning">
        <div class="why-fd-section">
          <span class="meta-label">What it does</span>
          <p class="why-fd-substance">${esc(f.substance)}</p>
        </div>
        <div class="why-fd-value-box">
          <span class="meta-label" style="color:var(--accent-text);">Why it matters</span>
          <p class="why-fd-value">${esc(f.value)}</p>
        </div>
      </div>

      <div class="why-fd-arch">
        <div>
          <span class="meta-label">Failure mode${linkedClusters.length === 1 ? "" : "s"} addressed</span>
          <div class="why-chip-list">
            ${linkedClusters.length
              ? linkedClusters.map((c) => `<button type="button" class="why-jump-chip" data-open-cluster="${esc(c.id)}">${esc(c.id)}: ${esc(c.fmTitle)} &rarr;</button>`).join("")
              : `<span style="font-size:0.87rem;color:var(--muted);">Cross-repo governance and visualization (outside C-1..C-5)</span>`}
          </div>
        </div>
        <div>
          <span class="meta-label">Related known limits</span>
          <div class="why-chip-list">
            ${linkedLimits.map((rid) => `<button type="button" class="why-jump-chip why-res-chip" data-open-res="${esc(rid)}">${esc(rid)} &rarr;</button>`).join("")}
          </div>
        </div>
      </div>

      <div class="why-fd-block">
        <span class="meta-label">Technical reference · Modules &amp; symbols (${esc(dom.path)})</span>
        <pre><code>${esc(f.modules)}</code></pre>
      </div>

      <div class="why-cd-foot">
        ${f.actions.length
          ? f.actions.map((a, i) =>
              a.kind === "href"
                ? `<a class="btn sm${i === 0 ? " primary" : ""}" href="${esc(a.value)}">${esc(a.label)} ↗</a>`
                : `<button type="button" class="btn sm${i === 0 ? " primary" : ""}" data-why-kind="${esc(a.kind)}" data-why-act="${esc(a.value)}">${esc(a.label)}</button>`
            ).join("")
          : `<span style="font-size:0.87rem;color:var(--muted);">Repository or experimental subsystem. Use the linked failure modes or limits above to see where it fits.</span>`}
      </div>`;

    $$("[data-open-cluster]", pane).forEach((b) => {
      b.addEventListener("click", () => {
        state.cluster = b.dataset.openCluster;
        state.returnCluster = null;
        renderClusterRail();
        renderClusterDetail();
        switchSubtab("modes");
      });
    });
    $$("[data-open-res]", pane).forEach((b) => {
      b.addEventListener("click", () => {
        state.ceilingFilter = "all";
        state.focusLimit = b.dataset.openRes;
        renderCeiling();
        switchSubtab("ceiling");
      });
    });
    wireActions(pane);
  }

  function renderTableTwin(list) {
    const tbody = $("#why-table-body");
    if (!tbody) return;
    tbody.innerHTML = list.map((f) => `<tr>
      <td><code>${esc(f.domain)}</code></td>
      <td><strong>${esc(f.name)}</strong></td>
      <td>${esc(f.stability)}${f.qualifier ? ` (${esc(f.qualifier)})` : ""}</td>
      <td>${f.clusters.length ? f.clusters.map((c) => `<code>${esc(c)}</code>`).join(", ") : "none"}</td>
      <td>${esc(f.substance)}</td>
      <td>${esc(f.value)}</td>
    </tr>`).join("");
  }

  function renderCatalog() {
    const list = filteredFeatures();
    $("#why-count").textContent = `${list.length} of ${FEATURES.length} features`;
    $("#why-reset").disabled = isDefaultFilters();
    renderContextBanner(list.length);

    if (!list.some((f) => f.id === state.selectedFid)) {
      state.selectedFid = list[0]?.id ?? null;
    }

    const ul = $("#why-index-list");
    if (!list.length) {
      ul.innerHTML = `<li class="why-idx-empty">No matching features.</li>`;
    } else {
      const grouped = new Map();
      for (const f of list) {
        if (!grouped.has(f.domain)) grouped.set(f.domain, []);
        grouped.get(f.domain).push(f);
      }
      const parts = [];
      for (const [did, items] of grouped.entries()) {
        const dom = DOMAIN_BY_ID[did];
        parts.push(`<li class="mod-hdr" role="presentation">${esc(did)} // ${esc(dom.label)} (${items.length})</li>`);
        for (const f of items) {
          const sel = f.id === state.selectedFid;
          parts.push(`<li role="none"><button type="button" role="option" id="why-opt-${esc(f.id)}" aria-selected="${sel}" tabindex="${sel ? 0 : -1}" class="why-idx-btn" data-fid="${esc(f.id)}">
            <span class="why-idx-name"><span class="why-idx-id">${esc(f.id)}</span> ${esc(f.name)}</span>
            ${tierCode(f.stability)}
          </button></li>`);
        }
      }
      ul.innerHTML = parts.join("");
      const optBtns = $$(".why-idx-btn", ul);
      optBtns.forEach((btn, idx) => {
        btn.addEventListener("click", () => {
          state.selectedFid = btn.dataset.fid;
          optBtns.forEach((x) => { const s = x === btn; x.setAttribute("aria-selected", String(s)); x.tabIndex = s ? 0 : -1; });
          renderFeatureDetail(FEATURE_BY_ID[state.selectedFid]);
        });
        btn.addEventListener("keydown", (e) => {
          let next = null;
          if (e.key === "ArrowDown") next = Math.min(optBtns.length - 1, idx + 1);
          else if (e.key === "ArrowUp") next = Math.max(0, idx - 1);
          else if (e.key === "Home") next = 0;
          else if (e.key === "End") next = optBtns.length - 1;
          if (next !== null && next !== idx) {
            e.preventDefault();
            const target = optBtns[next];
            state.selectedFid = target.dataset.fid;
            optBtns.forEach((x) => { const s = x === target; x.setAttribute("aria-selected", String(s)); x.tabIndex = s ? 0 : -1; });
            target.focus();
            renderFeatureDetail(FEATURE_BY_ID[state.selectedFid]);
          }
        });
      });
    }

    renderFeatureDetail(state.selectedFid ? FEATURE_BY_ID[state.selectedFid] : null);
    if ($("#why-table-details")?.open) renderTableTwin(list);
  }

  // ---- Tab 3: Honest Ceiling (known limits + operational risks) ----
  function renderCeiling() {
    const bar = $("#why-ceil-filters");
    const opts = [{ id: "all", label: `All (${LIMITS.length})` }, ...CLUSTERS.map((c) => ({ id: c.id, label: `${c.id} (${c.limits.length})` }))];
    bar.innerHTML = opts.map((o) =>
      `<button type="button" class="why-ceil-pill" data-cfilter="${esc(o.id)}" aria-pressed="${state.ceilingFilter === o.id}">${esc(o.label)}</button>`).join("");
    $$(".why-ceil-pill", bar).forEach((b) => {
      b.addEventListener("click", () => {
        state.ceilingFilter = b.dataset.cfilter;
        state.focusLimit = null;
        renderCeiling();
      });
    });

    const allowed = state.ceilingFilter === "all"
      ? null
      : new Set((CLUSTER_BY_ID[state.ceilingFilter]?.limits) ?? []);
    const rows = allowed ? LIMITS.filter((r) => allowed.has(r.id)) : LIMITS;

    $("#why-res-list").innerHTML = rows.map((r) => {
      const hit = state.focusLimit === r.id;
      return `<article class="why-res-item${hit ? " why-res-hit" : ""}" id="why-res-${esc(r.id)}">
        <div class="why-res-top">
          <code class="why-res-id">${esc(r.id)}</code>
          <h3>${esc(r.layer)}</h3>
        </div>
        <div class="why-res-cols">
          <div><span class="why-res-lbl why-res-ok">Enforces</span><p>${esc(r.enforces)}</p></div>
          <div><span class="why-res-lbl why-res-warn">Known limit</span><p>${esc(r.ceiling)}</p></div>
        </div>
      </article>`;
    }).join("");
  }

  // ---- Wire static controls ----
  const domSel = $("#why-dom-sel");
  domSel.innerHTML = `<option value="">All 8 domains</option>` + DOMAINS.map((d) =>
    `<option value="${esc(d.id)}">${esc(d.id)}: ${esc(d.label)}</option>`).join("");

  const cSel = $("#why-cluster-sel");
  cSel.innerHTML = `<option value="">All failure modes</option>` + CLUSTERS.map((c) =>
    `<option value="${esc(c.id)}">${esc(c.id)}: ${esc(c.fmTitle)}</option>`).join("");

  const tiersEl = $("#why-tiers");
  tiersEl.innerHTML = TIERS.map((t) =>
    `<button type="button" class="why-tier-chip" data-tier="${esc(t.id)}" aria-pressed="true"><span class="why-tcode ${esc(t.cls)}">${t.glyph} ${esc(t.code)}</span> ${esc(t.short)}</button>`).join("");
  $$("button[data-tier]", tiersEl).forEach((b) => {
    b.addEventListener("click", () => {
      const tid = b.dataset.tier;
      if (state.tiers.has(tid)) state.tiers.delete(tid); else state.tiers.add(tid);
      b.setAttribute("aria-pressed", String(state.tiers.has(tid)));
      renderCatalog();
    });
  });

  $("#why-q").addEventListener("input", (e) => { state.q = e.target.value; renderCatalog(); });
  domSel.addEventListener("change", (e) => { state.domain = e.target.value; renderCatalog(); });
  cSel.addEventListener("change", (e) => {
    state.clusterFilter = e.target.value;
    if (!e.target.value) state.returnCluster = null;
    renderCatalog();
  });
  $("#why-reset").addEventListener("click", () => {
    state.q = ""; state.domain = ""; state.clusterFilter = ""; state.returnCluster = null;
    state.tiers = new Set(TIERS.map((t) => t.id));
    syncFilterControls();
    renderCatalog();
  });
  $("#why-table-details").addEventListener("toggle", (e) => {
    if (e.target.open) renderTableTwin(filteredFeatures());
  });

  $("#why-op-risks").innerHTML = OP_RISKS.map((r) =>
    `<li><strong>${esc(r.title)}</strong><span>${esc(r.detail)}</span></li>`).join("");

  renderClusterRail();
  renderClusterDetail();
  renderCatalog();
  renderCeiling();
  switchSubtab("modes");

  return {
    selectCluster(cid) {
      if (!CLUSTER_BY_ID[cid]) return;
      state.cluster = cid;
      state.inlineFid = CLUSTER_BY_ID[cid].coreFeatures[0];
      renderClusterRail();
      renderClusterDetail();
      switchSubtab("modes");
    },
    applyQuery(query) {
      const p = new URLSearchParams(query || "");
      const tab = p.get("tab");
      const cid = p.get("cluster");
      const did = p.get("domain");
      const fid = p.get("feature");
      const rid = p.get("residual") || p.get("limit");
      if (cid && CLUSTER_BY_ID[cid]) {
        state.cluster = cid;
        state.inlineFid = CLUSTER_BY_ID[cid].coreFeatures[0];
        renderClusterRail();
        renderClusterDetail();
      }
      if (did && DOMAIN_BY_ID[did]) {
        state.domain = did;
        domSel.value = did;
        renderCatalog();
        switchSubtab("catalog");
      }
      if (fid && FEATURE_BY_ID[fid]) {
        state.selectedFid = fid;
        renderCatalog();
        switchSubtab("catalog");
      }
      if (rid) {
        state.ceilingFilter = "all";
        state.focusLimit = rid;
        renderCeiling();
        switchSubtab("ceiling");
      }
      if (tab && SUBTABS.includes(tab)) switchSubtab(tab);
    },
  };
}
