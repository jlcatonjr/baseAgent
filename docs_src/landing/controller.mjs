// Production controller for the unified baseAgent landing page (docs_src/landing/controller.mjs).

import {
  ENGINES, ENGINE_ORDER, describeEndowment, DOCS_NAV, AUDIENCES, GLOSSARY, KNOWN_BOUNDARY_TEXT, BASE_CONFIG,
  WASM_SCENARIOS, WASM_NODES, WASM_WALKTHROUGH, WASM_RECALL_QUIZ, MODEL_BIBLIOGRAPHIES, BIB_STANDARDS,
  loadApiData, realmStatus, esc, fmtNum, agentAtCell, describeCellAt,
  createSandboxAgent, augmentSandboxAgent, peekEndowment, reachCapability,
  drawSpatialModel, bindSpatialKeyboard, modelLegendHtml, renderNonSpatialHtml,
  renderSparklineSvg, renderSeriesTableHtml, renderSymbolDetailHtml, parseExplorerHash
} from "./runtime.mjs";
import { mountWhyView, CLUSTERS as WHY_CLUSTERS } from "./why-view.mjs";

export function mountLanding({ defaultTheme = "dark" } = {}) {
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => [...document.querySelectorAll(s)];

  const root = document.documentElement;
  if (!root.getAttribute("data-theme")) root.setAttribute("data-theme", defaultTheme);
  function isDark() { return root.getAttribute("data-theme") === "dark"; }

  const themeBtn = $("#theme-toggle");
  function syncThemeLabel() {
    if (!themeBtn) return;
    themeBtn.textContent = isDark() ? "Light" : "Dark";
    themeBtn.setAttribute("aria-label", `Switch to ${isDark() ? "light" : "dark"} mode`);
  }
  syncThemeLabel();
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      root.setAttribute("data-theme", isDark() ? "light" : "dark");
      syncThemeLabel();
      redrawAllModels();
    });
  }

  const ceilingEl = $("#a-ceiling-text");
  if (ceilingEl) ceilingEl.textContent = KNOWN_BOUNDARY_TEXT;
  const realmEl = $("#realm-pill");
  if (realmEl) realmEl.textContent = realmStatus();

  const sim = { id: "schelling", params: {}, run: null, history: {}, selectedAid: 0, cursor: null, timer: null };

  const VIEWS = ["overview", "why", "models", "endowments", "api", "manuscripts"];
  function showView(v, pushHash = true) {
    if (!VIEWS.includes(v)) v = "overview";
    VIEWS.forEach((id) => { const el = $(`#view-${id}`); if (el) el.hidden = id !== v; });
    const pageH1 = $("#page-h1"); if (pageH1) pageH1.hidden = v === "overview";
    if ($("#viz-tip")) $("#viz-tip").hidden = true;
    $$(".mode-nav button").forEach((b) => {
      if (b.dataset.view === v) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    if (v !== "overview" && v !== "models") stopPlay();
    if (v === "overview" || v === "models") redrawAllModels();
    if (v === "endowments") { const nm = $("#e-model-name"); if (nm) nm.textContent = ENGINES[sim.id].label; }
    if (pushHash) {
      const nextHash = `#/${v}${v === "models" ? "/" + sim.id : ""}`;
      if (location.hash !== nextHash) history.pushState(null, "", nextHash);
    }
    const h = $(`#view-${v} h1, #view-${v} h2`);
    if (h) h.focus({ preventScroll: true });
  }
  $$(".mode-nav button").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));
  // in-page jumps within Overview: a #fragment link would be read as a route, so these are buttons
  $$("[data-scroll-to]").forEach((el) => el.addEventListener("click", () => {
    const target = document.getElementById(el.dataset.scrollTo);
    if (!target) return;
    target.scrollIntoView({ behavior: "smooth", block: "start" });
    const h = target.querySelector("h2"); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
  }));
  $$("[data-go]").forEach((el) => el.addEventListener("click", (e) => {
    e.preventDefault();
    showView(el.dataset.go);
    window.scrollTo({ top: 0 });
  }));

  const copyBtn = $("#copy-install");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText("pip install -e ."); copyBtn.textContent = "Copied"; }
      catch { copyBtn.textContent = "pip install -e ."; }
      setTimeout(() => { copyBtn.textContent = "Copy"; }, 1400);
    });
  }

  // Hero SES Proof
  const heroSb = createSandboxAgent({ rng: true, locale: true, model: false });
  $$("[data-hero-cap]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const res = reachCapability(heroSb.agent, btn.dataset.heroCap);
      const out = $("#hero-proof-out");
      if (!out) return;
      out.className = "proof-out " + (res.ok ? "ok" : "err");
      out.textContent = res.ok
        ? `✓ agent.cap("${res.capName}") → ${res.message} · ${res.sample}`
        : `✕ ${res.errorName}: ${res.message}`;
    });
  });

  // 4-Audience Switcher
  const audTabs = $("#a-aud-tabs");
  if (audTabs) {
    Object.values(AUDIENCES).forEach((a) => {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = a.label; b.dataset.aud = a.id;
      b.addEventListener("click", () => selectAud(a.id));
      audTabs.appendChild(b);
    });
  }
  function selectAud(id) {
    const a = AUDIENCES[id]; if (!a) return;
    $$("#a-aud-tabs button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.aud === id)));
    $("#a-aud-title").textContent = `${a.label} — ${a.tagline}`;
    $("#a-aud-summary").textContent = a.summary;
    $("#a-aud-code").textContent = a.snippet;
    const appActions = a.nextLinks.filter((l) => !l.href);
    const docActions = a.nextLinks.filter((l) => l.href);
    $("#a-aud-links").innerHTML = `
      <div class="action-group-app" style="width:100%;">
        ${appActions.map((l) => `<button type="button" class="btn sm primary" data-aud-act="${esc(l.action)}">▶ ${esc(l.label)}</button>`).join("")}
      </div>
      ${docActions.length ? `<div class="action-group-docs" style="width:100%;"><span class="docs-label">Doc page</span>${docActions.map((l) => `<a class="doc-link" href="${esc(l.href)}">${esc(l.label)} ↗</a>`).join("")}</div>` : ""}
    `;
    $$("#a-aud-links [data-aud-act]").forEach((btn) => btn.addEventListener("click", () => {
      const [k, val] = btn.dataset.audAct.split(":");
      if (k === "model") { initModel(val); showView("models"); }
      else if (k === "view") showView(val);
      else if (k === "api") { jumpToApiQuery(val); }
    }));
  }
  selectAud("abm");

  // Shared Model Engine
  const heroTabs = $("#hero-model-tabs");
  const mSelect = $("#m-select");
  const shortLabels = { schelling: "Schelling", sugarscape: "Sugarscape", dga: "DGA Trade", zi: "ZI Traders", axtell: "Axtell Firms" };
  ENGINE_ORDER.forEach((id) => {
    if (heroTabs) {
      const btn = document.createElement("button");
      btn.type = "button"; btn.textContent = shortLabels[id] || ENGINES[id].label; btn.title = ENGINES[id].label; btn.dataset.eid = id;
      btn.addEventListener("click", () => initModel(id));
      heroTabs.appendChild(btn);
    }
    if (mSelect) {
      const opt = document.createElement("option");
      opt.value = id; opt.textContent = ENGINES[id].label;
      mSelect.appendChild(opt);
    }
  });
  if (mSelect) mSelect.addEventListener("change", () => {
    initModel(mSelect.value);
    if (!$("#view-models").hidden) history.replaceState(null, "", `#/models/${sim.id}`);
  });

  function stopPlay() {
    if (sim.timer) { clearInterval(sim.timer); sim.timer = null; }
    ["#hero-play", "#m-play"].forEach((s) => { const b = $(s); if (b) { b.setAttribute("aria-pressed", "false"); b.textContent = "Play"; } });
  }
  function togglePlay() {
    if (sim.timer) { stopPlay(); return; }
    ["#hero-play", "#m-play"].forEach((s) => { const b = $(s); if (b) { b.setAttribute("aria-pressed", "true"); b.textContent = "Pause"; } });
    sim.timer = setInterval(() => { if (sim.run.done()) { stopPlay(); return; } stepOnce(); }, 180);
  }
  function stepOnce() {
    if (sim.run.done()) return;
    sim.run.step();
    const vals = sim.run.values();
    for (const k of Object.keys(sim.history)) sim.history[k].push(vals[k]);
    redrawAllModels();
    inspectAgent(sim.selectedAid);
  }

  function initModel(id, overrideParams = null) {
    stopPlay();
    sim.id = ENGINES[id] ? id : "schelling";
    const eng = ENGINES[sim.id];
    const defaults = Object.fromEntries(eng.params.map((p) => [p.key, p.default]));
    if (sim.id === "dga") defaults.split = true;
    sim.params = overrideParams ? { ...defaults, ...overrideParams } : defaults;
    sim.run = eng.create(sim.params);
    sim.history = Object.fromEntries(eng.series.map((s) => [s.name, []]));
    const vals = sim.run.values();
    for (const k of Object.keys(sim.history)) sim.history[k].push(vals[k]);
    sim.selectedAid = sim.run.agentIds()[0] ?? 0;
    sim.cursor = null;

    if (mSelect) mSelect.value = sim.id;
    $$("#hero-model-tabs button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.eid === sim.id)));
    $("#hero-question").textContent = eng.question;
    $("#m-question").textContent = eng.question;
    $("#hero-legend").innerHTML = modelLegendHtml(sim.id);
    $("#m-legend").innerHTML = modelLegendHtml(sim.id);
    $("#m-aid").value = sim.selectedAid;
    $("#e-model-name").textContent = eng.label;
    const bib = MODEL_BIBLIOGRAPHIES[sim.id];
    const bibCount = bib ? bib.founding.length + bib.substantive.length : 0;
    if ($("#hero-bib-btn")) $("#hero-bib-btn").textContent = `Bibliography (${bibCount})`;
    if ($("#m-bib-btn")) $("#m-bib-btn").textContent = `Bibliography (${bibCount})`;
    if ($("#m-bib-hint") && bib) $("#m-bib-hint").textContent = `Founding: ${bib.shortFounding}`;

    renderParams(eng);
    redrawAllModels();
    inspectAgent(sim.selectedAid);
    if (activeSource === "model" && $("#e-from-aid")) {
      $("#e-from-aid").value = sim.selectedAid;
      loadModelAgentIntoEndowment();
    }
  }

  function renderParams(eng) {
    const box = $("#m-params"); box.innerHTML = "";
    eng.params.forEach((p) => {
      const f = document.createElement("div"); f.className = "field";
      const id = `mp-${p.key}`;
      if (p.type === "select") {
        f.innerHTML = `<label for="${id}">${esc(p.label)}</label><select id="${id}">${p.options.map((o) => `<option value="${o}" ${String(o)===String(sim.params[p.key])?"selected":""}>${o}</option>`).join("")}</select>`;
      } else if (p.type === "range") {
        f.innerHTML = `<label for="${id}">${esc(p.label)}: <span class="mono">${sim.params[p.key]}</span></label><input id="${id}" type="range" min="${p.min}" max="${p.max}" step="${p.step}" value="${sim.params[p.key]}">`;
      } else if (p.type === "checkbox") {
        f.innerHTML = `<label for="${id}" style="display:flex;align-items:center;gap:0.45rem;margin-top:0.3rem;"><input id="${id}" type="checkbox" ${sim.params[p.key] ? "checked" : ""}> ${esc(p.label)}</label>`;
      } else {
        f.innerHTML = `<label for="${id}">${esc(p.label)}</label><input id="${id}" type="number" value="${sim.params[p.key]}">`;
      }
      const inp = f.querySelector("select, input");
      inp.addEventListener("change", (e) => {
        const val = p.type === "checkbox" ? e.target.checked : Number(e.target.value);
        initModel(sim.id, { ...sim.params, [p.key]: val });
      });
      box.appendChild(f);
    });
  }

  const vizTip = $("#viz-tip");
  function showVizTip(clientX, clientY, title, body) {
    if (!vizTip) return;
    vizTip.innerHTML = `<b>${esc(title)}</b>${esc(body)}`;
    vizTip.hidden = false;
    const tw = vizTip.offsetWidth || 260;
    const th = vizTip.offsetHeight || 64;
    const left = Math.min(window.innerWidth - tw - 12, Math.max(12, clientX + 14));
    const top = clientY + 16 + th > window.innerHeight ? Math.max(12, clientY - th - 12) : clientY + 16;
    vizTip.style.left = `${left}px`;
    vizTip.style.top = `${top}px`;
  }
  function hideVizTip() { if (vizTip) vizTip.hidden = true; }

  function bindVizDelegation(container) {
    if (!container || container.dataset.vizBound) return;
    container.dataset.vizBound = "1";
    container.addEventListener("mousemove", (ev) => {
      const spark = ev.target.closest?.("svg[data-spark-vals]");
      if (spark) {
        const vals = spark.dataset.sparkVals.split(",").map(Number);
        if (vals.length >= 2) {
          const r = spark.getBoundingClientRect();
          const frac = Math.max(0, Math.min(1, (ev.clientX - r.left) / Math.max(1, r.width)));
          const idx = Math.round(frac * (vals.length - 1));
          const min = Math.min(...vals), max = Math.max(...vals);
          const u = spark.dataset.sparkUnit ? ` ${spark.dataset.sparkUnit}` : "";
          showVizTip(ev.clientX, ev.clientY,
            `${spark.dataset.sparkLabel} · ${spark.dataset.sparkTunit} ${idx}`,
            `Value: ${fmtNum(vals[idx], 3)}${u} (min ${fmtNum(min, 2)}, max ${fmtNum(max, 2)})`);
          return;
        }
      }
      const el = ev.target.closest?.("[data-viz-title]");
      if (el) {
        showVizTip(ev.clientX, ev.clientY, el.dataset.vizTitle, el.dataset.vizBody || "");
        return;
      }
      if (!ev.target.closest?.("canvas")) hideVizTip();
    });
    container.addEventListener("mouseleave", hideVizTip);
  }
  bindVizDelegation($("#hero-world-slot"));
  bindVizDelegation($("#m-world"));
  bindVizDelegation($("#m-series"));

  function renderWorldInto(slot, allowSelect) {
    if (!slot) return;
    if (sim.run.spatial) {
      let c = slot.querySelector("canvas");
      if (!c) {
        slot.innerHTML = `<canvas class="sim-canvas" style="cursor:${allowSelect ? "pointer" : "crosshair"};"></canvas>`;
        c = slot.querySelector("canvas");
        c.addEventListener("mousemove", (ev) => {
          if (!sim.run?.spatial) return;
          const r = c.getBoundingClientRect();
          const gx = Math.max(0, Math.min(sim.run.spatial.width - 1, Math.floor(((ev.clientX - r.left) / r.width) * sim.run.spatial.width)));
          const gy = Math.max(0, Math.min(sim.run.spatial.height - 1, Math.floor(((ev.clientY - r.top) / r.height) * sim.run.spatial.height)));
          const info = describeCellAt(sim.run, sim.id, gx, gy);
          if (info) {
            const hint = allowSelect && agentAtCell(sim.run, gx, gy) ? " · Click to inspect" : "";
            showVizTip(ev.clientX, ev.clientY, info.title, `${info.body}${hint}`);
          }
        });
        c.addEventListener("mouseleave", hideVizTip);
        if (allowSelect) {
          c.addEventListener("click", (ev) => {
            hideVizTip();
            const r = c.getBoundingClientRect();
            const gx = Math.floor(((ev.clientX - r.left) / r.width) * sim.run.spatial.width);
            const gy = Math.floor(((ev.clientY - r.top) / r.height) * sim.run.spatial.height);
            const hit = agentAtCell(sim.run, gx, gy);
            if (hit) { sim.selectedAid = hit.aid; $("#m-aid").value = hit.aid; redrawAllModels(); inspectAgent(hit.aid); }
          });
          bindSpatialKeyboard(c, () => sim.run, () => sim.cursor, (cur) => { sim.cursor = cur; }, (aid) => {
            sim.selectedAid = aid; $("#m-aid").value = aid; redrawAllModels(); inspectAgent(aid);
          }, redrawAllModels);
        } else {
          c.setAttribute("role", "img");
          c.setAttribute("aria-label", `${ENGINES[sim.id].label} live simulation canvas`);
        }
      }
      drawSpatialModel(c, sim.run, sim.id, allowSelect ? sim.selectedAid : null, isDark(), allowSelect ? sim.cursor : null);
    } else {
      slot.innerHTML = renderNonSpatialHtml(sim.run, sim.id);
    }
  }

  function redrawAllModels() {
    if (!sim.run) return;
    const eng = ENGINES[sim.id];
    const vals = sim.run.values();
    if (!$("#view-overview").hidden) {
      renderWorldInto($("#hero-world-slot"), false);
      $("#hero-kpis").innerHTML = `
        <div class="kpi"><small>${esc(eng.timeUnit)}</small><strong>${sim.run.t()}</strong></div>
        ${eng.series.slice(0, 3).map((s) => `<div class="kpi"><small>${esc(s.label)}</small><strong>${fmtNum(vals[s.name], 2)}</strong></div>`).join("")}
      `;
    }
    if (!$("#view-models").hidden) {
      renderWorldInto($("#m-world"), true);
      $("#m-status").textContent = `${eng.timeUnit} ${sim.run.t()}${sim.run.done() ? " · " + sim.run.doneText() : ""}`;
      const colors = ["var(--accent)", "var(--ok)", "var(--warn)", "var(--err)"];
      $("#m-series").innerHTML = eng.series.map((s, i) => {
        const arr = sim.history[s.name] || [];
        return `<div class="spark-card"><header><span>${esc(s.label)}</span><strong class="mono">${fmtNum(arr.at(-1), 3)}</strong></header>${renderSparklineSvg(arr, colors[i % colors.length], s.label, s.unit || "", eng.timeUnit)}</div>`;
      }).join("");
      $("#m-series-table").innerHTML = renderSeriesTableHtml(eng, sim.history);
    }
  }

  function inspectAgent(aid) {
    const info = sim.run.inspect(Number(aid));
    const out = $("#m-inspector");
    if (!info) { out.innerHTML = `<p style="color:var(--muted)">No agent with id ${esc(aid)}.</p>`; return; }
    const caps = describeEndowment(info.agent);
    const refused = reachCapability(info.agent, "grid", true);
    out.innerHTML = `
      <div style="display:grid;gap:0.28rem;margin-bottom:0.7rem;">
        ${info.rows.map(([k, v]) => `<div style="display:flex;justify-content:space-between;border-bottom:1px solid var(--border);padding:0.18rem 0;"><span style="color:var(--muted)">${esc(k)}</span><span class="mono">${esc(v)}</span></div>`).join("")}
      </div>
      ${info.note ? `<p style="font-size:0.8rem;color:var(--muted);margin:0 0 0.65rem;">${esc(info.note)}</p>` : ""}
      <h4 style="margin:0.45rem 0 0.35rem;font-size:0.82rem;color:var(--text-2);">Granted Capabilities (${caps.length})</h4>
      ${caps.map((c) => `<div style="background:var(--code-bg);border:1px solid var(--border);border-radius:6px;padding:0.45rem 0.65rem;margin-bottom:0.35rem;">
        <strong class="mono" style="color:var(--ok)">${esc(c.name)}</strong> <span class="mono" style="font-size:0.74rem;color:var(--muted)">[${esc(c.methods.join(", "))}]</span>
        ${c.reads.length ? `<div class="mono" style="font-size:0.75rem;color:var(--text-2);margin-top:0.2rem;">${c.reads.map((r) => `${esc(r.method)}() → ${esc(JSON.stringify(r.value).slice(0, 56))}`).join("<br>")}</div>` : ""}
      </div>`).join("")}
      <div style="background:var(--err-soft);border:1px solid color-mix(in srgb, var(--err) 45%, transparent);border-radius:6px;padding:0.45rem 0.65rem;font:0.78rem/1.4 var(--mono);color:var(--err);margin-top:0.45rem;">
        agent.cap("grid") → ${esc(refused.errorName)}: ${esc(refused.message)}
      </div>
    `;
  }

  $("#hero-step").addEventListener("click", stepOnce);
  $("#m-step").addEventListener("click", stepOnce);
  $("#hero-play").addEventListener("click", togglePlay);
  $("#m-play").addEventListener("click", togglePlay);
  $("#hero-reset").addEventListener("click", () => initModel(sim.id));
  $("#m-reset").addEventListener("click", () => initModel(sim.id));
  $("#m-inspect-btn").addEventListener("click", () => { sim.selectedAid = Number($("#m-aid").value); redrawAllModels(); inspectAgent(sim.selectedAid); });
  $("#m-open-endow").addEventListener("click", () => {
    $$('input[name="e-src"]').forEach((r) => { r.checked = r.value === "model"; });
    syncEndowSource();
    $("#e-from-aid").value = sim.selectedAid;
    loadModelAgentIntoEndowment();
    showView("endowments");
  });
  $("#m-copy-link").addEventListener("click", async () => {
    const qs = new URLSearchParams(sim.params).toString();
    const url = `${location.origin}${location.pathname}#/models/${sim.id}?${qs}`;
    try { await navigator.clipboard.writeText(url); $("#m-copy-link").textContent = "Copied"; } catch {}
    setTimeout(() => { $("#m-copy-link").textContent = "Copy link to run"; }, 1400);
  });

  // Endowments Lab
  let sb = null, activeAgent = null, activeSource = "sandbox";
  function logEndow(text, cls, py = "") {
    const li = document.createElement("li"); li.className = cls;
    li.innerHTML = `${esc(text)}${py ? `<span class="log-py">Python: ${esc(py)}</span>` : ""}`;
    $("#e-log").prepend(li);
  }
  function syncCapOptions(agent) {
    const names = [...new Set([...agent.endowment.names(), "rng", "locale", "model", "grid", "filesystem"])];
    $("#e-cap").innerHTML = names.map((n) => `<option value="${esc(n)}">${esc(n)}${agent.endowment.has(n) ? " (granted)" : " (ungranted)"}</option>`).join("");
  }
  function constructSandbox() {
    try {
      sb = createSandboxAgent({
        rng: $("#g-rng").checked, locale: $("#g-locale").checked,
        model: $("#g-model").checked, rawLocale: $("#g-raw-locale").checked
      });
      activeAgent = sb.agent;
      const names = activeAgent.endowment.names();
      $("#e-state").textContent = `Sandbox a1 endowment: { ${names.join(", ") || "empty"} } · ${realmStatus()}`;
      syncCapOptions(activeAgent);
      logEndow(`Constructed Agent("a1") with grants { ${names.join(", ") || "none"} }`, "ok", `a1 = Agent("a1", model.endow(...))`);
    } catch (err) {
      logEndow(`✕ Endowment refused (${err.name}): ${err.message}`, "err", "Endowment(...) refuses raw LocaleView + augmentation (1.1+)");
    }
  }
  function loadModelAgentIntoEndowment() {
    const aid = Number($("#e-from-aid").value);
    const info = sim.run.inspect(aid);
    if (!info) { logEndow(`✕ No agent ${aid} in ${ENGINES[sim.id].label}`, "err"); return; }
    activeAgent = info.agent;
    $("#e-state").textContent = `${ENGINES[sim.id].label} agent #${aid} (read-only): { ${activeAgent.endowment.names().join(", ")} }`;
    syncCapOptions(activeAgent);
    logEndow(`Loaded read-only agent #${aid} from running ${ENGINES[sim.id].label}`, "ok");
  }
  function syncEndowSource() {
    activeSource = document.querySelector('input[name="e-src"]:checked').value;
    $("#e-sandbox-opts").hidden = activeSource !== "sandbox";
    $("#e-model-opts").hidden = activeSource !== "model";
    $("#e-augment").disabled = activeSource !== "sandbox";
  }
  $$('input[name="e-src"]').forEach((r) => r.addEventListener("change", () => {
    syncEndowSource();
    if (activeSource === "sandbox") constructSandbox(); else loadModelAgentIntoEndowment();
  }));
  $("#e-construct").addEventListener("click", constructSandbox);
  $("#e-use-model").addEventListener("click", loadModelAgentIntoEndowment);
  $("#e-reach").addEventListener("click", () => {
    if (!activeAgent) constructSandbox();
    const res = reachCapability(activeAgent, $("#e-cap").value, activeSource === "model");
    logEndow(res.ok ? `✓ agent.cap("${res.capName}") → ${res.message} · ${res.sample}` : `✕ agent.cap("${res.capName}") → ${res.errorName}: ${res.message}`, res.ok ? "ok" : "err", res.pyEquiv);
  });
  $("#e-augment").addEventListener("click", () => {
    if (!sb || activeSource !== "sandbox") return;
    const res = augmentSandboxAgent(sb);
    if (res.ok) {
      sb.agent = res.nextAgent; sb.endowment = res.nextEndowment; activeAgent = sb.agent;
      $("#g-model").checked = true; syncCapOptions(activeAgent);
      $("#e-state").textContent = `Augmented a1: { ${res.afterNames.join(", ")} } · original { ${res.beforeNames.join(", ")} } unchanged=${res.originalStillUnchanged}`;
      logEndow(`✓ endowment.augmented({model}) → new { ${res.afterNames.join(", ")} }; original.has("model") === ${!res.originalStillUnchanged}`, "ok", res.pyEquiv);
    } else {
      logEndow(`✕ endowment.augmented({model}) refused (${res.errorName}): ${res.message}`, "err", res.pyEquiv);
    }
  });
  $("#e-peek").addEventListener("click", () => {
    if (!activeAgent) constructSandbox();
    const p = peekEndowment(activeAgent.endowment);
    logEndow(`🔍 peek(): ${p.summary}`, "ok", p.pyEquiv);
  });
  $("#e-clear").addEventListener("click", () => { $("#e-log").innerHTML = ""; });

  // API Browser + Command Palette (⌘K / /)
  let apiData = null, cmdHits = [], cmdIdx = 0, cmdPrevFocus = null;
  function jumpToApiQuery(q) {
    $("#api-q").value = q;
    $("#api-group").value = "";
    $$('input[name="api-kind"]').forEach((c) => { c.checked = true; });
    renderApiList();
    showView("api");
  }
  const baseCmdItems = [
    { label: "Why baseAgent: Feature Catalog & LLM-ABM Positioning", tag: "why", run: () => showView("why") },
    ...WHY_CLUSTERS.map((c) => ({
      label: `${c.fmId} → ${c.id}: ${c.title}`, tag: "cluster",
      run: () => { whyView.selectCluster(c.id); showView("why"); }
    })),
    ...ENGINE_ORDER.map((id) => ({ label: `Model: ${ENGINES[id].label}`, tag: "model", run: () => { initModel(id); showView("models"); } })),
    { label: "Endowment & CapabilityError Lab", tag: "SES", run: () => showView("endowments") },
    { label: "Overview", tag: "home", run: () => showView("overview") },
    { label: "Manuscripts & Docs", tag: "papers", run: () => showView("manuscripts") },
  ];
  let cmdItems = [...baseCmdItems];
  function showSymDetail(mod, sym) {
    $("#api-detail").innerHTML = renderSymbolDetailHtml(mod, sym, { onTryEndowmentId: "jump-endow" });
    const j = $("#jump-endow");
    if (j) j.addEventListener("click", () => showView("endowments"));
  }
  function renderApiList() {
    if (!apiData) return;
    const q = $("#api-q").value.trim().toLowerCase();
    const terms = q ? q.split(/\s+/) : [];
    const grp = $("#api-group").value;
    const kinds = new Set($$('input[name="api-kind"]:checked').map((c) => c.value));
    $("#api-reset").disabled = !q && !grp && kinds.size === 5;
    const ul = $("#api-list"); ul.innerHTML = "";
    let count = 0, first = null;
    for (const mod of apiData.modules) {
      if (grp && mod.group !== grp) continue;
      const matches = (mod.symbols || []).filter((s) => {
        if (!kinds.has(s.kind)) return false;
        if (!terms.length) return true;
        const hay = `${mod.module} ${s.name} ${s.summary || ""} ${s.doc || ""}`.toLowerCase();
        return terms.every((t) => hay.includes(t));
      });
      if (!matches.length) continue;
      const hdr = document.createElement("li"); hdr.className = "mod-hdr"; hdr.textContent = `${mod.module} (${matches.length})`;
      ul.appendChild(hdr);
      for (const sym of matches) {
        count++;
        const li = document.createElement("li");
        const b = document.createElement("button"); b.type = "button";
        b.innerHTML = `<span class="sym-kind">${esc(sym.kind)}</span><span class="mono">${esc(sym.name)}</span>`;
        b.addEventListener("click", () => {
          $$("#api-list button").forEach((x) => x.removeAttribute("aria-current"));
          b.setAttribute("aria-current", "true");
          showSymDetail(mod, sym);
        });
        li.appendChild(b); ul.appendChild(li);
        if (!first) first = { b, mod, sym };
      }
    }
    $("#api-count").textContent = `${count} symbol${count === 1 ? "" : "s"}`;
    if (first) { first.b.setAttribute("aria-current", "true"); showSymDetail(first.mod, first.sym); }
    else { $("#api-detail").innerHTML = `<p style="color:var(--muted)">No matching symbols.</p>`; }
  }
  $("#api-q").addEventListener("input", renderApiList);
  $("#api-group").addEventListener("change", renderApiList);
  $$('input[name="api-kind"]').forEach((c) => c.addEventListener("change", renderApiList));
  $("#api-reset").addEventListener("click", () => {
    $("#api-q").value = ""; $("#api-group").value = "";
    $$('input[name="api-kind"]').forEach((c) => { c.checked = true; });
    renderApiList();
  });

  // Accessible Command Palette
  const cmdBackdrop = $("#cmd-backdrop"), cmdInput = $("#cmd-input"), cmdList = $("#cmd-list");
  function openCmd() {
    if (!cmdBackdrop) return;
    cmdPrevFocus = document.activeElement;
    cmdBackdrop.hidden = false; cmdInput.value = ""; cmdIdx = 0;
    cmdInput.setAttribute("aria-expanded", "true");
    renderCmd(""); cmdInput.focus();
  }
  function closeCmd() {
    if (!cmdBackdrop || cmdBackdrop.hidden) return;
    cmdBackdrop.hidden = true;
    cmdInput.setAttribute("aria-expanded", "false");
    cmdInput.removeAttribute("aria-activedescendant");
    if (cmdPrevFocus && typeof cmdPrevFocus.focus === "function") cmdPrevFocus.focus();
  }
  function renderCmd(q) {
    if (!cmdList) return;
    const ql = q.trim().toLowerCase();
    cmdHits = cmdItems.filter((it) => !ql || it.label.toLowerCase().includes(ql) || it.tag.toLowerCase().includes(ql)).slice(0, 14);
    cmdIdx = Math.min(cmdIdx, Math.max(0, cmdHits.length - 1));
    cmdList.innerHTML = "";
    cmdHits.forEach((it, i) => {
      const li = document.createElement("li"); li.setAttribute("role", "none");
      const b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "option");
      b.id = `cmd-opt-${i}`;
      b.setAttribute("aria-selected", String(i === cmdIdx));
      b.innerHTML = `<span>${esc(it.label)}</span><span class="kbd">${esc(it.tag)}</span>`;
      b.addEventListener("click", () => { closeCmd(); it.run(); });
      li.appendChild(b); cmdList.appendChild(li);
    });
    if (cmdHits.length) cmdInput.setAttribute("aria-activedescendant", `cmd-opt-${cmdIdx}`);
    else cmdInput.removeAttribute("aria-activedescendant");
  }
  const openCmdBtn = $("#open-cmd");
  if (openCmdBtn) openCmdBtn.addEventListener("click", openCmd);
  if (cmdBackdrop) cmdBackdrop.addEventListener("click", (e) => { if (e.target === cmdBackdrop) closeCmd(); });
  if (cmdInput) {
    cmdInput.addEventListener("input", (e) => { cmdIdx = 0; renderCmd(e.target.value); });
    cmdInput.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); cmdIdx = (cmdIdx + 1) % Math.max(1, cmdHits.length); renderCmd(cmdInput.value); }
      else if (e.key === "ArrowUp") { e.preventDefault(); cmdIdx = (cmdIdx - 1 + Math.max(1, cmdHits.length)) % Math.max(1, cmdHits.length); renderCmd(cmdInput.value); }
      else if (e.key === "Enter" && cmdHits[cmdIdx]) { e.preventDefault(); const chosen = cmdHits[cmdIdx]; closeCmd(); chosen.run(); }
      else if (e.key === "Tab") { e.preventDefault(); cmdInput.focus(); }
    });
  }
  document.addEventListener("keydown", (e) => {
    if ((e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) {
      e.preventDefault(); openCmd();
    } else if (e.key === "Escape") closeCmd();
  });

  // WCAG 1.4.13 Hoverable <dfn> glossary tooltips
  const tip = $("#gloss-tip");
  if (tip) {
    let tipTimer = null, activeDfn = null;
    const showG = (el) => {
      clearTimeout(tipTimer);
      const def = GLOSSARY[el.dataset.term]; if (!def) return;
      activeDfn = el; el.setAttribute("aria-describedby", "gloss-tip");
      tip.innerHTML = `<b>${esc(el.dataset.term)}</b>${esc(def)}`; tip.hidden = false;
      const r = el.getBoundingClientRect();
      tip.style.left = Math.min(window.innerWidth - 340, Math.max(12, r.left)) + "px";
      tip.style.top = (r.bottom + 8 + 125 > window.innerHeight ? Math.max(12, r.top - tip.offsetHeight - 8) : r.bottom + 8) + "px";
    };
    const hideG = () => {
      clearTimeout(tipTimer);
      tipTimer = setTimeout(() => { tip.hidden = true; if (activeDfn) { activeDfn.removeAttribute("aria-describedby"); activeDfn = null; } }, 180);
    };
    tip.addEventListener("mouseenter", () => clearTimeout(tipTimer));
    tip.addEventListener("mouseleave", hideG);
    $$("dfn[data-term]").forEach((el) => {
      el.tabIndex = 0;
      el.addEventListener("mouseenter", () => showG(el));
      el.addEventListener("focus", () => showG(el));
      el.addEventListener("mouseleave", hideG);
      el.addEventListener("blur", hideG);
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        clearTimeout(tipTimer);
        tip.hidden = true;
        if (activeDfn) { activeDfn.removeAttribute("aria-describedby"); activeDfn = null; }
      }
    });

    // ==================== INTERACTIVE WASM SANDBOX & CONFINEMENT VISUALIZER ====================
    // UX informed by agentteams-at-work research:
    // - Information pacing (1 step at a time, ~4 chunks, pre-trained terms first, one highlighted action, Loewenstein teaser)
    // - Free-explore mode for developers/experts ("Explore freely" toggle)
    // - 1-tap recall check (Roediger/Bjork) without cartoon chrome or competing glowing buttons
    const wasmTabs = $("#wasm-scenario-tabs");
    const wasmSummary = $("#wasm-scenario-summary");
    const wasmDetail = $("#wasm-node-detail");
    const wasmModeGuided = $("#wasm-mode-guided");
    const wasmModeFree = $("#wasm-mode-free");
    const wasmGuidedBar = $("#wasm-guided-bar");
    const wasmFreeBar = $("#wasm-free-bar");
    const wasmRecallBox = $("#wasm-recall-box");
    let activeWasmNode = "endowment";
    let guidedStepIdx = 0;
    let wasmMode = "guided";

    function showNodeTip(el, nodeId) {
      const n = WASM_NODES[nodeId]; if (!n) return;
      clearTimeout(tipTimer);
      activeDfn = el; el.setAttribute("aria-describedby", "gloss-tip");
      tip.innerHTML = `<b>${esc(n.short)} · ${esc(n.tag)}</b>${esc(n.tip)}`;
      tip.hidden = false;
      const r = el.getBoundingClientRect();
      tip.style.left = Math.min(window.innerWidth - 345, Math.max(12, r.left + r.width / 2 - 150)) + "px";
      tip.style.top = (r.bottom + 10 + 130 > window.innerHeight ? Math.max(12, r.top - tip.offsetHeight - 10) : r.bottom + 10) + "px";
    }

    function bindDfnInside(container) {
      if (!container) return;
      container.querySelectorAll("dfn[data-term]").forEach((el) => {
        el.tabIndex = 0;
        el.addEventListener("mouseenter", () => showG(el));
        el.addEventListener("focus", () => showG(el));
        el.addEventListener("mouseleave", hideG);
        el.addEventListener("blur", hideG);
      });
    }

    function renderGuidedStep(idx) {
      guidedStepIdx = Math.max(0, Math.min(WASM_WALKTHROUGH.length - 1, idx));
      const s = WASM_WALKTHROUGH[guidedStepIdx];
      const isLast = guidedStepIdx === WASM_WALKTHROUGH.length - 1;
      selectWasmScenario(s.scenario);
      selectWasmNode(s.focusNode);
      if (wasmGuidedBar) {
        wasmGuidedBar.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;margin-bottom:0.55rem;">
            <span class="meta-label" style="margin:0;color:var(--accent);">STEP ${s.step} OF ${WASM_WALKTHROUGH.length}</span>
            <div style="display:flex;gap:0.4rem;flex-wrap:wrap;align-items:center;">
              <span class="meta-tag">Key terms</span>
              ${s.terms.map((t) => `<dfn data-term="${esc(t)}" style="font-size:0.82rem;">${esc(t)}</dfn>`).join(" · ")}
            </div>
          </div>
          <h3 style="margin:0 0 0.4rem;font-size:1.08rem;">${esc(s.title)}</h3>
          <p style="margin:0 0 0.75rem;color:var(--text-2);font-size:0.92rem;max-width:74ch;">${fmtInline(s.body)}</p>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;padding-top:0.6rem;border-top:1px solid var(--border);">
            <span style="font-size:0.82rem;color:var(--muted);">${esc(s.nextTeaser)}</span>
            <div style="display:flex;gap:0.45rem;">
              ${guidedStepIdx > 0 ? `<button type="button" class="btn sm" id="wasm-prev">← Back</button>` : ""}
              ${!isLast
                ? `<button type="button" class="btn sm primary" id="wasm-next">Step ${s.step + 1} →</button>`
                : `<button type="button" class="btn sm primary" id="wasm-to-recall">Open boundary check ↓</button>`}
            </div>
          </div>
        `;
        bindDfnInside(wasmGuidedBar);
        const prev = $("#wasm-prev"); if (prev) prev.addEventListener("click", () => renderGuidedStep(guidedStepIdx - 1));
        const next = $("#wasm-next"); if (next) next.addEventListener("click", () => renderGuidedStep(guidedStepIdx + 1));
        const rec = $("#wasm-to-recall"); if (rec && wasmRecallBox) rec.addEventListener("click", () => { wasmRecallBox.hidden = false; wasmRecallBox.scrollIntoView({ behavior: "smooth", block: "nearest" }); });
      }
      if (wasmRecallBox) wasmRecallBox.hidden = !isLast;
    }

    function setWasmMode(mode) {
      wasmMode = mode;
      if (wasmModeGuided) wasmModeGuided.setAttribute("aria-pressed", String(mode === "guided"));
      if (wasmModeFree) wasmModeFree.setAttribute("aria-pressed", String(mode === "free"));
      if (wasmGuidedBar) wasmGuidedBar.hidden = mode !== "guided";
      if (wasmFreeBar) wasmFreeBar.hidden = mode !== "free";
      if (mode === "guided") renderGuidedStep(guidedStepIdx);
      else if (wasmRecallBox) wasmRecallBox.hidden = false;
    }

    function renderRecallQuiz() {
      if (!wasmRecallBox) return;
      wasmRecallBox.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.5rem;">
          <span class="meta-label" style="margin:0;color:var(--accent);">BOUNDARY CHECK</span>
          <span class="meta-tag">Confinement and mediation</span>
        </div>
        <p style="margin:0 0 0.7rem;font-weight:500;font-size:0.92rem;">${esc(WASM_RECALL_QUIZ.question)}</p>
        <div style="display:grid;gap:0.45rem;" id="wasm-quiz-opts">
          ${WASM_RECALL_QUIZ.options.map((o) => `<button type="button" class="btn sm" style="justify-content:flex-start;text-align:left;border-radius:8px;padding:0.55rem 0.8rem;" data-qopt="${esc(o.id)}">${esc(o.label)}</button>`).join("")}
        </div>
        <div id="wasm-quiz-fb" role="status" aria-live="polite" style="margin-top:0.65rem;font-size:0.86rem;color:var(--text-2);" hidden></div>
      `;
      $$("#wasm-quiz-opts button").forEach((btn) => btn.addEventListener("click", () => {
        const opt = WASM_RECALL_QUIZ.options.find((o) => o.id === btn.dataset.qopt);
        if (!opt) return;
        $$("#wasm-quiz-opts button").forEach((x) => { x.style.borderColor = ""; x.style.color = ""; });
        btn.style.borderColor = opt.correct ? "var(--ok)" : "var(--err)";
        btn.style.color = opt.correct ? "var(--ok)" : "var(--err)";
        const fb = $("#wasm-quiz-fb");
        fb.hidden = false;
        fb.style.color = opt.correct ? "var(--ok)" : "var(--text-2)";
        fb.innerHTML = fmtInline(opt.feedback);
      }));
    }

    function selectWasmScenario(scId) {
      const sc = WASM_SCENARIOS[scId] || WASM_SCENARIOS.wasm;
      $$("#wasm-scenario-tabs button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.sc === sc.id)));
      if (wasmSummary) wasmSummary.textContent = sc.summary;
      const activeN = new Set(sc.activeNodes);
      const activeE = new Set(sc.activeEdges);
      const blockedE = new Set(sc.blockedEdges);
      $$("#wasm-svg [data-node]").forEach((g) => {
        g.classList.toggle("is-active", activeN.has(g.dataset.node));
        g.classList.toggle("is-dim", !activeN.has(g.dataset.node));
      });
      $$("#wasm-svg [data-edge]").forEach((e) => {
        const id = e.dataset.edge;
        const dim = !activeE.has(id) && !blockedE.has(id);
        e.classList.toggle("is-flow", activeE.has(id));
        e.classList.toggle("is-blocked", blockedE.has(id));
        e.classList.toggle("is-dim", dim);
      });
      $$("#wasm-svg [data-edge-label]").forEach((t) => {
        const id = t.dataset.edgeLabel;
        t.classList.toggle("is-dim", !activeE.has(id) && !blockedE.has(id));
      });
    }

    const fmtInline = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>");
    const DOCK_ORDER = ["model", "endowment", "wasm", "guest", "capmgr", "tools", "ports"];
    const DOCK_SHORT = {
      model: "Authority Root",
      endowment: "Endowment",
      wasm: "WASM Sandbox",
      guest: "Agent Guest",
      capmgr: "CapabilityManager",
      tools: "Tools & LLM",
      ports: "Multi-Port Stack"
    };
    const wasmDockRow = $("#wasm-dock-row");
    if (wasmDockRow) {
      DOCK_ORDER.forEach((id) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "dock-btn";
        b.dataset.dockNode = id;
        b.innerHTML = `<span class="rel-dot" aria-hidden="true"></span><span>${esc(DOCK_SHORT[id])}</span>`;
        b.addEventListener("click", () => {
          clearTimeout(tipTimer); tip.hidden = true;
          selectWasmNode(id);
        });
        b.addEventListener("mouseenter", () => showNodeTip(b, id));
        b.addEventListener("focus", () => { if (b.matches(":focus-visible")) showNodeTip(b, id); });
        b.addEventListener("mouseleave", hideG);
        b.addEventListener("blur", hideG);
        wasmDockRow.appendChild(b);
      });
    }

    function selectWasmNode(nodeId) {
      const n = WASM_NODES[nodeId]; if (!n || !wasmDetail) return;
      activeWasmNode = nodeId;
      const relSet = new Set(n.related || []);
      $$("#wasm-svg [data-node]").forEach((g) => {
        const isSel = g.dataset.node === nodeId;
        g.classList.toggle("is-selected", isSel);
        g.setAttribute("aria-pressed", String(isSel));
      });
      $$("#wasm-dock-row [data-dock-node]").forEach((b) => {
        const id = b.dataset.dockNode;
        const isSel = id === nodeId;
        b.setAttribute("aria-pressed", String(isSel));
        b.dataset.rel = String(!isSel && relSet.has(id));
      });

      const appExplore = n.explore.filter((ex) => !ex.href);
      const docExplore = n.explore.filter((ex) => ex.href);

      wasmDetail.innerHTML = `
        <span class="meta-label" style="margin-bottom:0.35rem;color:var(--accent);">${esc(n.tag)}</span>
        <h3 style="margin:0 0 0.5rem;font-size:1.1rem;">${esc(n.short)}</h3>
        <p style="margin:0 0 0.75rem;color:var(--text-2);font-size:0.9rem;white-space:pre-line;">${fmtInline(n.detail)}</p>
        <div style="margin-bottom:0.75rem;">
          <span class="meta-tag" style="display:block;margin-bottom:0.35rem;">Protocols &amp; Libraries</span>
          <div style="display:flex;flex-wrap:wrap;gap:0.35rem;">
            ${n.protocols.map((p) => `<code>${esc(p)}</code>`).join("")}
          </div>
        </div>
        <div style="background:var(--code-bg);border:1px solid var(--border);border-left:2px solid var(--accent);border-radius:6px;padding:0.55rem 0.75rem;font-size:0.82rem;color:var(--text-2);margin-bottom:0.85rem;">
          <strong class="mono" style="color:var(--text);font-size:0.74rem;">CEILING //</strong> ${fmtInline(n.ceiling)}
        </div>
        ${appExplore.length ? `
          <div>
            <span class="meta-tag" style="display:block;margin-bottom:0.35rem;">Open in this app</span>
            <div class="action-group-app">
              ${appExplore.map((ex) => `<button type="button" class="btn sm primary" data-wasm-act="${esc(ex.action)}">▶ ${esc(ex.label)}</button>`).join("")}
            </div>
          </div>` : ""}
        ${docExplore.length ? `
          <div class="action-group-docs">
            <span class="docs-label">Read doc page</span>
            ${docExplore.map((ex) => `<a class="doc-link" href="${esc(ex.href)}">${esc(ex.label)} ↗</a>`).join("")}
          </div>` : ""}
      `;
      $$("#wasm-node-detail [data-wasm-act]").forEach((b) => b.addEventListener("click", () => {
        const [k, val] = b.dataset.wasmAct.split(":");
        if (k === "model") { initModel(val); showView("models"); window.scrollTo({ top: 0 }); }
        else if (k === "view") { showView(val); window.scrollTo({ top: 0 }); }
        else if (k === "api") { jumpToApiQuery(val); window.scrollTo({ top: 0 }); }
      }));
    }

    if (wasmTabs) {
      Object.values(WASM_SCENARIOS).forEach((sc) => {
        const b = document.createElement("button");
        b.type = "button"; b.textContent = sc.label; b.dataset.sc = sc.id;
        b.addEventListener("click", () => selectWasmScenario(sc.id));
        wasmTabs.appendChild(b);
      });
      $$("#wasm-svg [data-node]").forEach((g) => {
        g.addEventListener("click", () => { clearTimeout(tipTimer); tip.hidden = true; selectWasmNode(g.dataset.node); });
        g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); clearTimeout(tipTimer); tip.hidden = true; selectWasmNode(g.dataset.node); } });
        g.addEventListener("mouseenter", () => showNodeTip(g, g.dataset.node));
        g.addEventListener("focus", () => { if (g.matches(":focus-visible")) showNodeTip(g, g.dataset.node); });
        g.addEventListener("mouseleave", hideG);
        g.addEventListener("blur", hideG);
      });
      if (wasmModeGuided) wasmModeGuided.addEventListener("click", () => setWasmMode("guided"));
      if (wasmModeFree) wasmModeFree.addEventListener("click", () => setWasmMode("free"));
      renderRecallQuiz();
      setWasmMode("guided");
    }
  }

  // Load api.json
  loadApiData().then((data) => {
    apiData = data;
    if ($("#ver-pill")) $("#ver-pill").textContent = `v${data.version}`;
    if ($("#foot-ver")) $("#foot-ver").textContent = `v${data.version}`;
    [...new Set(data.modules.map((m) => m.group))].forEach((g) => {
      const o = document.createElement("option"); o.value = g; o.textContent = g;
      $("#api-group").appendChild(o);
    });
    renderApiList();

    cmdItems = [
      ...baseCmdItems,
      ...data.modules.flatMap((mod) => (mod.symbols || []).map((sym) => ({
        label: `${mod.module}.${sym.name}`, tag: sym.kind,
        run: () => { jumpToApiQuery(sym.name); }
      })))
    ];

    $("#ms-cards").innerHTML = (data.manuscripts || []).map((m) => `
      <article class="card">
        <span class="meta-label">${esc(m.status || "manuscript")} // ${esc(m.date || "")}</span>
        <h3>${esc(m.title)}</h3>
        <p style="font-size:0.84rem;color:var(--muted);">${esc((m.authors || []).join(", "))}</p>
        <p>${esc(m.abstract)}</p>
        <div class="action-group-docs">
          <span class="docs-label">Read document</span>
          ${m.reader_path ? `<a class="doc-link" href="${BASE_CONFIG.siteRoot}${esc(m.reader_path)}">Interactive Reader ↗</a>` : ""}
          ${m.pdf_path ? `<a class="doc-link" href="${BASE_CONFIG.siteRoot}${esc(m.pdf_path)}">PDF ↗</a>` : ""}
          ${m.tex_path ? `<a class="doc-link" href="${BASE_CONFIG.siteRoot}${esc(m.tex_path)}">LaTeX ↗</a>` : ""}
        </div>
      </article>
    `).join("");

    $("#docs-grid").innerHTML = DOCS_NAV.map((g) => `
      <div class="card">
        <span class="meta-label">${esc(g.group)}</span>
        <div style="display:grid;gap:0.55rem;margin-top:0.25rem;">
          ${g.items.map((it) => `<div><a href="${esc(it.href)}" style="font-weight:600;">${esc(it.label)}</a><p style="font-size:0.83rem;color:var(--muted);">${esc(it.desc)}</p></div>`).join("")}
        </div>
      </div>
    `).join("");
  }).catch((err) => {
    const al = $("#global-alert");
    if (al) { al.hidden = false; al.textContent = `API index unavailable: ${err.message}`; }
  });

  // Model Bibliography Modal
  const bibBack = $("#bib-backdrop");
  const bibTabs = $("#bib-tabs");
  const bibBody = $("#bib-body");
  const bibTitle = $("#bib-title");
  let bibTrigger = null;

  function renderBibModal(engineId) {
    const id = MODEL_BIBLIOGRAPHIES[engineId] ? engineId : "schelling";
    const bib = MODEL_BIBLIOGRAPHIES[id];
    if (bibTitle) bibTitle.textContent = `${bib.title} — Literature & Sources`;
    if (bibTabs) {
      bibTabs.innerHTML = ENGINE_ORDER.map((eid) => {
        const b = MODEL_BIBLIOGRAPHIES[eid];
        return `<button type="button" data-bib-eid="${esc(eid)}" aria-pressed="${eid === id}">${esc(b.title)}</button>`;
      }).join("");
      $$("#bib-tabs button").forEach((btn) => btn.addEventListener("click", () => renderBibModal(btn.dataset.bibEid)));
    }
    const renderCard = (item, isFounding) => `
      <article class="bib-item${isFounding ? " founding" : ""}">
        <div class="bib-badges">
          <span class="bib-badge${isFounding ? " accent" : ""}">${esc(item.delta)}</span>
          <span class="bib-badge">${esc(item.tier)}</span>
        </div>
        <div class="bib-cite"><strong>${esc(item.authors)} (${esc(item.year)}).</strong> &ldquo;${esc(item.title)}.&rdquo; <em>${esc(item.venue)}</em>.</div>
        <p class="bib-note">${esc(item.note)}</p>
        <div style="margin-top:0.15rem;">
          <a class="doc-link" href="${esc(item.url)}" target="_blank" rel="noopener">${esc(item.linkLabel)} ↗</a>
        </div>
      </article>`;
    if (bibBody) {
      bibBody.innerHTML = `
        <section>
          <span class="meta-label" style="margin:0 0 0.5rem;color:var(--accent);">1 // Founding Work (${bib.founding.length})</span>
          <div style="display:grid;gap:0.65rem;">${bib.founding.map((x) => renderCard(x, true)).join("")}</div>
        </section>
        <section>
          <span class="meta-label" style="margin:0 0 0.5rem;">2 // Substantive Follow-On Literature (${bib.substantive.length})</span>
          <div style="display:grid;gap:0.65rem;">${bib.substantive.map((x) => renderCard(x, false)).join("")}</div>
        </section>
        <details class="table-twin" style="margin-top:0.2rem;">
          <summary>Literature Selection &amp; Quality Standards (${BIB_STANDARDS.length} criteria)</summary>
          <ol class="bib-std-list">${BIB_STANDARDS.map((s) => `<li>${esc(s)}</li>`).join("")}</ol>
        </details>
      `;
    }
  }
  function openBibModal(triggerEl) {
    bibTrigger = triggerEl || document.activeElement;
    hideVizTip();
    renderBibModal(sim.id);
    if (bibBack) {
      bibBack.hidden = false;
      $("#bib-close")?.focus();
    }
  }
  function closeBibModal() {
    if (!bibBack || bibBack.hidden) return;
    bibBack.hidden = true;
    if (bibTrigger && typeof bibTrigger.focus === "function") bibTrigger.focus();
  }
  $("#hero-bib-btn")?.addEventListener("click", (e) => openBibModal(e.currentTarget));
  $("#m-bib-btn")?.addEventListener("click", (e) => openBibModal(e.currentTarget));
  $("#bib-close")?.addEventListener("click", closeBibModal);
  bibBack?.addEventListener("click", (e) => { if (e.target === bibBack) closeBibModal(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && bibBack && !bibBack.hidden) closeBibModal(); });

  // Boot & Sanitized Hash Deep-Link Hydration
  const whyView = mountWhyView({
    $, $$, esc,
    onJumpApi: (q) => jumpToApiQuery(q),
    onJumpModel: (id) => { initModel(id); showView("models"); },
    onJumpView: (v) => showView(v),
  });
  initModel("schelling");
  constructSandbox();
  function applyHash() {
    const h = parseExplorerHash("overview");
    if (h.view === "why" && h.query) {
      whyView.applyQuery(h.query);
    }
    if (h.view === "models" && h.parts[1] && ENGINES[h.parts[1]]) {
      const paramDefs = Object.fromEntries(ENGINES[h.parts[1]].params.map((p) => [p.key, p]));
      const qp = {};
      for (const [k, v] of new URLSearchParams(h.query).entries()) {
        const def = paramDefs[k];
        if (!def || v.trim() === "") continue;
        if (def.type === "checkbox") qp[k] = v === "true" || v === "1";
        else { const n = Number(v); if (!Number.isNaN(n)) qp[k] = n; }
      }
      initModel(h.parts[1], Object.keys(qp).length ? qp : null);
    }
    showView(h.view, false);
  }
  window.addEventListener("hashchange", applyHash);
  if (location.hash) applyHash();
}
