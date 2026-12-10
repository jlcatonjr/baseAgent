// models.js — the Models view: pick a model, set its parameters, run it, read its series, inspect an agent.
// Runs the vendored Endo.js models through ./endojs/engines.mjs (a byte-identical copy of ports/endojs/engines.mjs).

import { ENGINES, ENGINE_ORDER, describeEndowment } from "./endojs/engines.mjs";
import { $, $$, esc, fmt, fmtInt, fmtRead, cssVar, showTip, hideTip, strip, statusLine, lineChart } from "./ui.js";

const TICK_MS = { schelling: 120, sugarscape: 120, dga: 140, zi: 400, axtell: 500 };
const GROUP_COLOURS = ["--series-1", "--series-2", "--series-3"];

export const state = { id: null, params: null, run: null, history: [], timer: null, cursor: null, selected: null };

const STRIPS = {
  schelling: { read: "Each square is an agent; colour is its group; a dot marks an agent that wants to move.",
    next: "Lower the threshold to 0.30, press Play, and compare segregation with its value at step 0." },
  sugarscape: { read: "Amber is sugar on the ground (darker holds more); dots are agents.",
    next: "Halve the agents and compare how many survive and how unequal their sugar is." },
  dga: { read: "Each cell shows how much sugar (amber) and spice (violet) it holds; dots are agents.",
    next: "Turn on the split map: sugar and spice sit apart, so agents must trade across the divide." },
  zi: { read: "Each dot is one trade's price; the line is the competitive-equilibrium (CE) price.",
    next: "Press Play until the last period and see where prices sit relative to the CE line." },
  axtell: { read: "The table lists the largest firms; the charts show how many firms there are and how hard people work.",
    next: "Inspect agent 1 after a few periods: see its firm, the firm's size, its effort and how many friends it has." },
};

// ---------------------------------------------------------------------------------------------- params + deep links
export function paramsFromQuery(id, query) {
  const E = ENGINES[id], q = new URLSearchParams(query || ""), p = {};
  for (const d of E.params) {
    const raw = q.get(d.key);
    const v = Number(raw);
    // a link's value is used only when the control could have produced it; anything else (e.g. n=1e7, which would
    // freeze the tab) falls back to the default
    if (raw === null) p[d.key] = d.default;
    else if (d.type === "checkbox") p[d.key] = raw === "1" || raw === "true";
    else if (d.type === "select") p[d.key] = d.options.includes(v) ? v : d.default;
    else if (d.type === "range") p[d.key] = Number.isFinite(v) && v >= d.min && v <= d.max ? v : d.default;
    else p[d.key] = Number.isSafeInteger(v) && v >= 0 ? v : d.default;
  }
  return p;
}
const queryOf = (id, p) => {
  const E = ENGINES[id], q = new URLSearchParams();
  for (const d of E.params) if (p[d.key] !== d.default) q.set(d.key, d.type === "checkbox" ? (p[d.key] ? "1" : "0") : String(p[d.key]));
  const s = q.toString();
  return `#/models/${id}${s ? "?" + s : ""}`;
};

/** Whether `query` names the settings of the current run (a bare #/models/<id> keeps whatever is running). */
export function sameSettings(id, query) {
  if (!query) return true;
  const want = paramsFromQuery(id, query);
  return ENGINES[id].params.every((d) => want[d.key] === state.params[d.key]);
}

// ---------------------------------------------------------------------------------------------- render shell
function renderShell(id) {
  const E = ENGINES[id];
  const st = STRIPS[id];
  const computed = E.series.filter((s) => s.computed).map((s) => s.label);
  $("#models-head").innerHTML = `<h2 id="models-h">Models: ${esc(E.label)}</h2>
    ${strip({ question: esc(E.question), runs: `The model's own code: <code>${esc(E.file)}</code>, stepped in your browser.`, read: esc(st.read), next: esc(st.next) })}
    ${statusLine({ runs: `<code>${esc(E.file)}</code> via <code>ports/endojs/engines.mjs</code>`, standin: "nothing: every value comes from the model",
      computed: computed.length ? esc(computed.join(", ")) : "nothing" })}`;
  const form = $("#model-params");
  form.innerHTML = E.params.map((d) => {
    const v = state.params[d.key], fid = `p-${d.key}`;
    if (d.type === "select") return `<div class="field"><label for="${fid}">${esc(d.label)}</label><select id="${fid}" data-key="${d.key}">${d.options.map((o) => `<option value="${o}"${o === v ? " selected" : ""}>${o}</option>`).join("")}</select></div>`;
    if (d.type === "range") return `<div class="field"><label for="${fid}">${esc(d.label)} <output for="${fid}">${v}</output></label><input id="${fid}" data-key="${d.key}" type="range" min="${d.min}" max="${d.max}" step="${d.step}" value="${v}"></div>`;
    if (d.type === "checkbox") return `<div class="field check"><label><input id="${fid}" data-key="${d.key}" type="checkbox"${v ? " checked" : ""}> ${esc(d.label)}</label></div>`;
    return `<div class="field"><label for="${fid}">${esc(d.label)}</label><input id="${fid}" data-key="${d.key}" type="number" min="0" step="1" value="${v}" inputmode="numeric"></div>`;
  }).join("") + `<p class="hint params-hint">Changing a setting starts a new run from ${esc(E.timeUnit)} 0. Settings change every panel below.</p>`;
  for (const el of $$("[data-key]", form)) {
    const d = E.params.find((x) => x.key === el.dataset.key);
    const value = () => (d.type === "checkbox" ? el.checked : Number(el.value));
    if (d.type === "range") el.addEventListener("input", () => { el.labels[0].querySelector("output").textContent = el.value; });
    el.addEventListener("change", () => { state.params[d.key] = value(); rebuild(true); });
  }
  $("#step-label").textContent = `Step (one ${E.timeUnit})`;

}

// ---------------------------------------------------------------------------------------------- run control
export function select(id, query) {
  if (!ENGINES[id]) id = "schelling";
  pause();
  state.id = id;
  state.params = paramsFromQuery(id, query);
  $("#model-select").value = id;
  renderShell(id);
  rebuild(false);
}

function rebuild(updateHash) {
  pause();
  const E = ENGINES[state.id];
  $("#models-status").textContent = `Loading ${E.label}…`;
  try {
    state.run = E.create(state.params);
    state.history = [{ t: state.run.t(), ...state.run.values() }];
  } catch (e) {
    state.run = null;
    $("#models-status").textContent = "";
    $("#models-error").hidden = false;
    $("#models-error").textContent = `This model could not start: ${e.message}. Reset the settings, or open the viz app.`;
    pause();
    return;
  }
  $("#models-error").hidden = true;
  state.selected = null; state.cursor = null;
  if (updateHash) history.replaceState(null, "", queryOf(state.id, state.params));
  buildMain();
  draw();
  inspect(state.run.agentIds()[0], false);
  $("#models-reset").disabled = E.params.every((d) => state.params[d.key] === d.default);
  pause();   // again, now for the new run: the pause() above saw the old run, which may have finished
}

function stepOnce() {
  const r = state.run;
  if (!r || r.done()) { pause(); return; }
  r.step();
  state.history.push({ t: r.t(), ...r.values() });
  draw();
  if (state.selected !== null) inspect(state.selected, false);
  if (r.done()) pause();
}

function play() {
  if (state.timer) { pause(); return; }
  if (!state.run || state.run.done()) return;
  state.timer = setInterval(stepOnce, TICK_MS[state.id]);
  $("#models-play").textContent = "Pause"; $("#models-play").setAttribute("aria-pressed", "true");
}
export function pause() {
  const wasPlaying = !!state.timer;
  if (state.timer) clearInterval(state.timer);
  state.timer = null;
  const b = $("#models-play");
  if (!b) return;
  b.textContent = "Play"; b.setAttribute("aria-pressed", "false");
  const done = !state.run || state.run.done();
  b.disabled = done; $("#models-step").disabled = done;
  if (wasPlaying && state.run) draw();   // the status was held during Play; write it once now
}

// ---------------------------------------------------------------------------------------------- main view
const SVGNS = "http://www.w3.org/2000/svg";
function buildMain() {
  const r = state.run, wrap = $("#model-main");
  wrap.innerHTML = "";
  $("#model-legend").innerHTML = legendHTML();
  $("#model-main-h").textContent = r.spatial ? "The world" : state.id === "zi" ? "Trade prices by period" : "Largest firms";
  const inspHint = $("#insp-hint");
  if (inspHint) {
    inspHint.textContent = r.spatial
      ? "Click an agent, or move the cursor with the arrow keys on the world and press Enter, or enter an id."
      : "Enter an agent id below to inspect its state and endowment.";
  }
  if (r.spatial) {
    const { width: w, height: h } = r.spatial;
    const svg = document.createElementNS(SVGNS, "svg");
    svg.id = "world"; svg.setAttribute("viewBox", `0 0 ${w * 10} ${h * 10}`);
    svg.setAttribute("tabindex", "0"); svg.setAttribute("role", "application");
    svg.setAttribute("aria-roledescription", "world map"); svg.setAttribute("aria-describedby", "insp-hint");
    svg.setAttribute("aria-label", "The world. Arrow keys move the cursor; Enter inspects the agent under it.");
    svg.innerHTML = `<rect class="bg" width="${w * 10}" height="${h * 10}"/><g class="cells"></g><g class="markers"></g><rect id="cursor" width="10" height="10" fill="none" stroke-width="1.6" style="display:none"/><rect id="sel" width="11" height="11" rx="2" fill="none" stroke-width="1.6" style="display:none"/>`;
    wrap.appendChild(svg);
    wireWorld(svg);
  } else if (state.id === "zi") {
    wrap.innerHTML = `<svg id="trades" role="img"><title>Trade prices</title></svg>
      <details class="table-twin" id="trades-twin"><summary>Show every trade as a table</summary>
        <div class="table-scroll trades-table" tabindex="0" role="region" aria-label="Every trade, scrollable">
          <table id="trades-table"><caption id="trades-caption">Every trade</caption>
            <thead><tr><th scope="col">Period</th><th scope="col">Trade</th><th scope="col">Price</th><th scope="col">Price − CE</th></tr></thead>
            <tbody></tbody></table></div></details>`;
  } else {
    wrap.innerHTML = `<div class="table-scroll firms" tabindex="0" role="region" aria-label="Largest firms, scrollable"><table id="firm-table"><caption id="firm-caption">Largest firms</caption><thead><tr><th scope="col">Firm</th><th scope="col">Members</th></tr></thead><tbody></tbody></table></div>`;
  }
  // series: small multiples grouped by unit
  const E = ENGINES[state.id];
  $("#model-series").innerHTML = E.series.map((s, i) => `<figure class="mini"><figcaption>${esc(s.label)} <span class="unit">(${esc(s.unit)})</span>${s.computed ? ' <span class="badge">computed by this page</span>' : ""}</figcaption><svg id="series-${i}" tabindex="0" role="img"></svg></figure>`).join("");
  $("#series-table thead").innerHTML = `<tr><th scope="col">${esc(E.timeUnit)}</th>${E.series.map((s) => `<th scope="col">${esc(s.label)}</th>`).join("")}</tr>`;
}

function legendHTML() {
  const r = state.run;
  if (!r.spatial) return state.id === "zi" ? `<span><span class="dot-sw"></span>one trade</span><span><span class="ln"></span>competitive-equilibrium price (${r.ce.price})</span><span><span class="ln dashed"></span>period boundary</span>` : "";
  if (r.spatial.kind === "categorical") {
    return Array.from({ length: r.spatial.groups }, (_, k) => `<span><span class="sw" style="background:var(${GROUP_COLOURS[k]})"></span>Group ${k + 1}</span>`).join("") +
      `<span><span class="dot"></span>Wants to move</span><span><span class="sw empty"></span>Empty cell</span>`;
  }
  if (r.spatial.kind === "sugar") return `<span><span class="sw" style="background:var(--sugar)"></span>Sugar (darker = more, up to 4)</span><span><span class="dot"></span>Agent</span>`;
  return `<span><span class="sw" style="background:var(--sugar)"></span>Sugar</span><span><span class="sw" style="background:var(--spice)"></span>Spice</span><span><span class="dot"></span>Agent</span>`;
}

function mix(a, b, t) {   // hex colours a->b by t in [0, 1]
  const pa = a.match(/\w\w/g).map((h) => parseInt(h, 16)), pb = b.match(/\w\w/g).map((h) => parseInt(h, 16));
  return `#${pa.map((v, i) => Math.round(v + (pb[i] - v) * t).toString(16).padStart(2, "0")).join("")}`;
}

let cellIndex = new Map();   // "x,y" -> description for tooltips / grid cursor
function drawWorld() {
  const r = state.run, svg = $("#world");
  if (!svg) return;
  svg.querySelector(".bg").setAttribute("fill", cssVar("--empty-cell"));
  const cells = r.cells(), kind = r.spatial.kind, g = svg.querySelector(".cells"), mk = svg.querySelector(".markers");
  cellIndex = new Map();
  const surface = cssVar("--empty-cell");
  let html = "";
  if (kind === "categorical") {
    for (const c of cells) {
      html += `<rect x="${c.x * 10 + 0.5}" y="${c.y * 10 + 0.5}" width="9" height="9" rx="1.5" fill="${cssVar(GROUP_COLOURS[c.group])}" data-aid="${c.aid}"/>`;
      cellIndex.set(`${c.x},${c.y}`, { aid: c.aid, text: `Agent ${c.aid} · group ${c.group + 1}${c.flag ? " · wants to move" : " · satisfied"}` });
    }
    mk.innerHTML = cells.filter((c) => c.flag).map((c) => `<circle cx="${c.x * 10 + 5}" cy="${c.y * 10 + 5}" r="1.8" fill="${cssVar("--mark-dot")}"/>`).join("");
  } else if (kind === "sugar") {
    const sugar = cssVar("--sugar");
    for (const c of cells) {
      html += `<rect x="${c.x * 10}" y="${c.y * 10}" width="10" height="10" fill="${mix(surface.replace("#", ""), sugar.replace("#", ""), Math.min(1, c.sugar / 4))}"/>`;
      cellIndex.set(`${c.x},${c.y}`, { text: `Cell (${c.x}, ${c.y}) · sugar ${c.sugar}` });
    }
    mk.innerHTML = r.markers().map((m) => { const k = `${m.x},${m.y}`; const prev = cellIndex.get(k); cellIndex.set(k, { aid: m.aid, text: `Agent ${m.aid}${prev ? " · " + prev.text.replace(/^Cell \(.*?\) · /, "cell ") : ""}` }); return `<circle cx="${m.x * 10 + 5}" cy="${m.y * 10 + 5}" r="2.6" fill="${cssVar("--mark-dot")}" data-aid="${m.aid}"/>`; }).join("");
  } else {
    const sugarC = cssVar("--sugar").replace("#", ""), spiceC = cssVar("--spice").replace("#", "");
    for (const c of cells) {
      const total = c.sugar + c.spice, hue = mix(sugarC, spiceC, total ? c.spice / total : 0);
      html += `<rect x="${c.x * 10}" y="${c.y * 10}" width="10" height="10" fill="${mix(surface.replace("#", ""), hue.replace("#", ""), Math.min(1, total / 4))}"/>`;
      cellIndex.set(`${c.x},${c.y}`, { text: `Cell (${c.x}, ${c.y}) · sugar ${c.sugar} · spice ${c.spice}` });
    }
    mk.innerHTML = r.markers().map((m) => { const k = `${m.x},${m.y}`; const prev = cellIndex.get(k); cellIndex.set(k, { aid: m.aid, text: `Agent ${m.aid}${prev ? " · " + prev.text.replace(/^Cell \(.*?\) · /, "cell ") : ""}` }); return `<circle cx="${m.x * 10 + 5}" cy="${m.y * 10 + 5}" r="2.6" fill="${cssVar("--mark-dot")}" data-aid="${m.aid}"/>`; }).join("");
  }
  g.innerHTML = html;
  const cur = $("#cursor"), sel = $("#sel");
  if (state.cursor) { cur.setAttribute("x", state.cursor[0] * 10); cur.setAttribute("y", state.cursor[1] * 10); cur.setAttribute("stroke", cssVar("--focus")); cur.style.display = ""; }
  else cur.style.display = "none";
  const s = state.selected !== null ? findAgentCell(state.selected) : null;
  if (s) { sel.setAttribute("x", s[0] * 10 - 0.5); sel.setAttribute("y", s[1] * 10 - 0.5); sel.setAttribute("stroke", cssVar("--text")); sel.style.display = ""; }
  else sel.style.display = "none";
}
function findAgentCell(aid) {
  for (const [k, v] of cellIndex) if (v.aid === aid) return k.split(",").map(Number);
  return null;
}

function wireWorld(svg) {
  const at = (e) => {
    const r = svg.getBoundingClientRect(), { width: w, height: h } = state.run.spatial;
    return [Math.floor(((e.clientX - r.left) / r.width) * w), Math.floor(((e.clientY - r.top) / r.height) * h)];
  };
  svg.addEventListener("mousemove", (e) => {
    const [x, y] = at(e), c = cellIndex.get(`${x},${y}`);
    if (c) showTip(esc(c.text), e.clientX, e.clientY); else showTip(`Cell (${x}, ${y}) · empty`, e.clientX, e.clientY);
  });
  svg.addEventListener("mouseleave", hideTip);
  svg.addEventListener("click", (e) => {
    const [x, y] = at(e), c = cellIndex.get(`${x},${y}`);
    if (c && c.aid !== undefined) inspect(c.aid, true);
  });
  svg.addEventListener("keydown", (e) => {
    const { width: w, height: h } = state.run.spatial;
    let [x, y] = state.cursor ?? [0, 0];
    const moves = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    if (moves[e.key]) { x = (x + moves[e.key][0] + w) % w; y = (y + moves[e.key][1] + h) % h; }
    else if (e.key === "Enter") { const c = cellIndex.get(`${x},${y}`); if (c && c.aid !== undefined) inspect(c.aid, true); else $("#models-live").textContent = `Cell (${x}, ${y}) holds no agent.`; e.preventDefault(); return; }
    else if (e.key === "Escape") { state.cursor = null; drawWorld(); return; }
    else return;
    e.preventDefault();
    state.cursor = [x, y]; drawWorld();
    const c = cellIndex.get(`${x},${y}`);
    $("#models-live").textContent = c ? c.text : `Cell (${x}, ${y}): empty`;
  });
}

function drawTrades() {
  const r = state.run, svg = $("#trades"), trades = r.trades();
  const W = Math.max(300, svg.clientWidth || 560), H = 260, M = { l: 44, r: 16, t: 12, b: 28 };
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const n = Math.max(1, trades.length), prices = trades.map((t) => t.price);
  const lo = Math.min(r.ce.price - 20, ...prices), hi = Math.max(r.ce.price + 20, ...prices);
  const x = (i) => M.l + ((i + 0.5) / n) * (W - M.l - M.r), y = (v) => M.t + (1 - (v - lo) / (hi - lo)) * (H - M.t - M.b);
  const parts = [`<line x1="${M.l}" x2="${W - M.r}" y1="${y(r.ce.price)}" y2="${y(r.ce.price)}" stroke="${cssVar("--text-2")}" stroke-width="1.5"/>`,
    `<text class="end-label" x="${W - M.r}" y="${y(r.ce.price) - 4}" text-anchor="end">CE price ${r.ce.price}</text>`];
  let prev = null;
  trades.forEach((t, i) => { if (t.period !== prev && i > 0) parts.push(`<line class="crosshair" x1="${x(i) - (W - M.l - M.r) / n / 2}" x2="${x(i) - (W - M.l - M.r) / n / 2}" y1="${M.t}" y2="${H - M.b}"/>`); prev = t.period; });
  trades.forEach((t, i) => parts.push(`<circle cx="${x(i).toFixed(1)}" cy="${y(t.price).toFixed(1)}" r="2.6" fill="${cssVar("--text")}"><title>period ${t.period}, trade ${t.k + 1}: price ${t.price}</title></circle>`));
  for (const v of [lo, hi]) parts.push(`<g class="axis"><text x="${M.l - 6}" y="${y(v) + 4}" text-anchor="end">${Math.round(v)}</text></g>`);
  parts.push(`<g class="axis"><text x="${M.l}" y="${H - 8}">trades in order, ${trades.length ? `periods 1–${trades.at(-1).period}` : "none yet"}</text></g>`);
  svg.innerHTML = `<title>Trade prices</title>` + (trades.length ? parts.join("") : `<text x="${W / 2}" y="${H / 2}" text-anchor="middle" class="empty-text">No trades yet. Press Step to run one period.</text>`);
  svg.setAttribute("aria-label", trades.length ? `${trades.length} trades over ${trades.at(-1).period} periods; competitive-equilibrium price ${r.ce.price}. The table below lists every trade.` : "No trades yet.");
  // the chart's text twin: every trade, newest period first (a 25-period run has a few hundred rows; it scrolls)
  $("#trades-caption").textContent = trades.length ? `All ${fmtInt(trades.length)} trades, newest first; CE price ${r.ce.price}` : "No trades yet";
  if ($("#trades-twin").open || !trades.length) {
    $("#trades-table tbody").innerHTML = [...trades].reverse().map((t) => `<tr><td>${t.period}</td><td>${t.k + 1}</td><td>${fmtInt(t.price)}</td><td>${t.price - r.ce.price > 0 ? "+" : t.price - r.ce.price < 0 ? "\u2212" : ""}${fmtInt(Math.abs(t.price - r.ce.price))}</td></tr>`).join("");
  }
}

// the trade table is filled when opened (and on each draw while open), so Play does not rebuild hundreds of rows unseen
document.addEventListener("toggle", (e) => { if (e.target.id === "trades-twin" && e.target.open && state.run && state.id === "zi") drawTrades(); }, true);

function drawFirms() {
  const all = state.run.firms(), rows = all.slice(0, 20);
  $("#firm-caption").textContent = `The ${fmtInt(rows.length)} largest of ${fmtInt(all.length)} firms, by members`;
  $("#firm-table tbody").innerHTML = rows.map((f) => `<tr><td>${f.firm}</td><td>${fmtInt(f.size)}</td></tr>`).join("");
}

function draw() {
  const r = state.run, E = ENGINES[state.id];
  if (r.spatial) drawWorld(); else if (state.id === "zi") drawTrades(); else drawFirms();
  E.series.forEach((s, i) => {
    const svg = $(`#series-${i}`);
    const opts = { points: state.history.map((h) => ({ t: h.t, v: h[s.name] })), label: s.label, unit: s.unit, timeUnit: E.timeUnit, live: $("#models-live") };
    svg._redraw = () => lineChart(svg, opts);
    lineChart(svg, opts);
  });
  $("#series-table tbody").innerHTML = state.history.map((h) => `<tr><td>${h.t}</td>${E.series.map((s) => `<td>${esc(fmt(h[s.name], s.unit))}</td>`).join("")}</tr>`).join("");
  const last = state.history.at(-1);
  let text = `${E.timeUnit[0].toUpperCase() + E.timeUnit.slice(1)} ${last.t} · ` + E.series.map((s) => `${s.label} ${fmt(last[s.name], s.unit)}`).join(" · ");
  if (r.done()) text += ` · Finished: ${r.doneText()}`;
  if (!state.timer) $("#models-status").textContent = text;   // not during Play: a status every tick floods screen readers
}

// ---------------------------------------------------------------------------------------------- inspector
export function inspect(aid, announce) {
  const r = state.run, out = $("#model-inspector");
  if (aid === undefined || aid === null || Number.isNaN(aid)) { out.innerHTML = `<p class="empty">No agent selected. Click one in the world, or enter its id.</p>`; return; }
  const info = r.inspect(aid);
  if (!info) {
    out.innerHTML = `<p class="empty">No living agent has id ${esc(aid)}. Ids in this run: ${esc(r.agentIds().slice(0, 3).join(", "))}… (${fmtInt(r.agentIds().length)} agents).</p>`;
    return;
  }
  state.selected = aid;
  $("#model-aid").value = aid;
  const endow = describeEndowment(info.agent);
  let refused;
  try { info.agent.cap("grid"); refused = "returned a capability (unexpected)"; } catch (e) { refused = `${e.name}: ${e.message}`; }
  out.innerHTML = `<dl class="kv">${info.rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(typeof v === "number" ? fmt(v) : v)}</dd>`).join("")}</dl>
    ${info.note ? `<p class="note" role="note">${esc(info.note)}</p>` : ""}
    <h4>Endowment: what this agent was granted</h4>
    <ul class="caps">${endow.map((c) => `<li><code>${esc(c.name)}</code>: methods ${c.methods.map((m) => `<code>${esc(m)}</code>`).join(", ")}${c.reads.length ? `<br><span class="hint">read-only now:</span> ${c.reads.map((x) => `<code>${esc(x.method)}()</code> → ${fmtRead(x.value)}`).join("; ")}` : `<br><span class="hint">${c.name === "rng" ? "not called: every draw would advance this agent's random stream and change the run" : "no read-only method to show"}</span>`}</li>`).join("")}</ul>
    <p><code>agent.cap("grid")</code> ${esc(refused)}</p>
    <p><a href="#/endowments?from=${encodeURIComponent(state.id)}:${encodeURIComponent(aid)}">Open this agent in Endowments</a></p>`;
  if (r.spatial) drawWorld();
  if (announce) { $("#models-live").textContent = `Inspecting agent ${aid}.`; out.scrollIntoView({ block: "nearest" }); }
}

// ---------------------------------------------------------------------------------------------- wiring
export function init() {
  const sel = $("#model-select");
  sel.innerHTML = ENGINE_ORDER.map((id) => `<option value="${id}">${esc(ENGINES[id].label)}</option>`).join("");
  sel.addEventListener("change", () => { location.hash = `#/models/${sel.value}`; });
  $("#models-step").addEventListener("click", stepOnce);
  $("#models-play").addEventListener("click", play);
  $("#models-reset").addEventListener("click", () => { state.params = paramsFromQuery(state.id, ""); renderShell(state.id); rebuild(true); $("#models-step").focus(); });
  $("#models-copy").addEventListener("click", async () => {
    const btn = $("#models-copy"), orig = "Copy link to this run";
    const url = location.href;
    try {
      await navigator.clipboard.writeText(url);
      $("#models-live").textContent = "Link copied.";
      btn.textContent = "Link copied";
      setTimeout(() => { btn.textContent = orig; }, 2000);
    } catch {
      $("#models-live").textContent = `Copy this link: ${url}`;
    }
  });
  $("#model-inspect").addEventListener("click", () => inspect(Number($("#model-aid").value), true));
  $("#model-aid").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("#model-inspect").click(); } });
  window.addEventListener("resize", () => { if (state.run) draw(); });
}

/** Redraw the current run: it may have been built while the Models view was hidden (from Endowments), at no width. */
export function redraw() { if (state.run) draw(); }

/** The hash of the current run (model and any non-default setting), or null when nothing runs. */
export const currentHash = () => (state.run ? queryOf(state.id, state.params) : null);

/** Read-only test hook: the browser's series, for comparison with a Node run of the same module. */
export const testHook = Object.freeze({
  id: () => state.id, t: () => state.run?.t() ?? null, history: () => state.history.map((h) => ({ ...h })),
  step: () => stepOnce(), done: () => !!state.run?.done(), agentIds: () => state.run?.agentIds().slice(0, 20) ?? [],
});
