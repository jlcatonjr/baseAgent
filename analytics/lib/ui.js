// Shared page plumbing: theme, status line, tooltip, table twins with CSV export, the "open data" panel, and a
// resize hook. Text from data files is always set with textContent, never as HTML.
import { FileSource, LoadError, UrlSource, queryParam } from "./load.js";

export function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") e.textContent = v;
    else if (k === "class") e.className = v;
    else e.setAttribute(k, v === true ? "" : String(v));
  }
  for (const k of kids) if (k !== null && k !== undefined) e.append(k);
  return e;
}

// -- theme ------------------------------------------------------------------------------------------------------
const THEME_KEY = "baseagent-analytics-theme";
export function initTheme(button) {
  const apply = (v) => {
    if (v === "light" || v === "dark") document.documentElement.setAttribute("data-theme", v);
    else document.documentElement.removeAttribute("data-theme");
    button.textContent = `Theme: ${v === "light" ? "light" : v === "dark" ? "dark" : "system"}`;
  };
  let cur = null;
  try { cur = localStorage.getItem(THEME_KEY); } catch { /* storage unavailable: system theme */ }
  apply(cur);
  button.addEventListener("click", () => {
    cur = cur === null ? "light" : cur === "light" ? "dark" : null;
    try { cur === null ? localStorage.removeItem(THEME_KEY) : localStorage.setItem(THEME_KEY, cur); } catch { /* ignore */ }
    apply(cur);
    document.dispatchEvent(new CustomEvent("themechange"));
  });
}

export function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

// -- status -----------------------------------------------------------------------------------------------------
export function status(node, msg, kind = "info") {
  node.textContent = msg;
  node.dataset.kind = kind;
}

// -- tooltip ----------------------------------------------------------------------------------------------------
let tipNode = null;
export function tooltip() {
  if (!tipNode) {
    tipNode = el("div", { class: "tooltip", role: "tooltip", id: "tooltip" });
    document.body.append(tipNode);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideTip(); });
  }
  return tipNode;
}
// `lines` is a list of strings; shown beside the pointer, or beside the focused mark.
export function showTip(lines, x, y) {
  const t = tooltip();
  t.replaceChildren(...lines.map((s, i) => el(i === 0 ? "strong" : "div", { text: s })));
  t.style.display = "block";
  const w = t.offsetWidth, h = t.offsetHeight;
  t.style.left = `${Math.max(4, Math.min(x + 12, innerWidth - w - 4))}px`;
  t.style.top = `${Math.max(4, Math.min(y + 12, innerHeight - h - 4))}px`;
}
export function hideTip() { if (tipNode) tipNode.style.display = "none"; }
// Pointer and keyboard tooltips for a D3 selection of marks; `lines(d)` gives the text.
export function bindTip(sel, lines) {
  sel.attr("tabindex", 0).attr("role", "img")
    .on("pointerenter pointermove", (e, d) => showTip(lines(d), e.clientX, e.clientY))
    .on("pointerleave blur", hideTip)
    .on("focus", function (e, d) {
      const r = this.getBoundingClientRect();
      showTip(lines(d), r.right, r.top);
    });
}

// -- table twin -------------------------------------------------------------------------------------------------
const fmtCell = (v) => (v === null || v === undefined ? "" : typeof v === "number" ? fmt(v) : String(v));
export function fmt(v, digits = 4) {
  if (v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v))) return "–";
  if (typeof v !== "number") return String(v);
  if (Number.isInteger(v)) return String(v);
  return Number(v.toPrecision(digits)).toString();
}
function csvCell(v) {
  let s = v === null || v === undefined ? "" : String(v);
  if (typeof v === "string" && /^[=+\-@\t\r]/.test(s)) s = "'" + s;   // keep spreadsheets from running it as a formula
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}
export function toCSV(columns, rows) {
  return [columns.map(csvCell).join(","), ...rows.map((r) => r.map(csvCell).join(","))].join("\n") + "\n";
}
// A <details> with the data behind a chart as a table, and a CSV download of the same rows.
export function tableTwin({ caption, columns, rows, numeric = [], filename, maxRows = 1000 }) {
  const head = el("tr", {}, ...columns.map((c, i) => el("th", { scope: "col", class: numeric.includes(i) ? "num" : null, text: c })));
  // At most `maxRows` rows on screen (a 44,000-run table would stall the page); the CSV always has every row.
  const shown = rows.length > maxRows ? rows.slice(0, maxRows) : rows;
  const body = shown.map((r) => el("tr", {}, ...r.map((v, i) => el("td", { class: numeric.includes(i) ? "num" : null, text: fmtCell(v) }))));
  const table = el("table", {}, el("caption", { class: "skip", text: caption }), el("thead", {}, head), el("tbody", {}, ...body));
  const btn = el("button", { type: "button", text: "Download CSV" });
  btn.addEventListener("click", () => {
    const url = URL.createObjectURL(new Blob([toCSV(columns, rows)], { type: "text/csv" }));
    const a = el("a", { href: url, download: filename });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  const note = rows.length > maxRows ? el("p", { class: "lede", text: `Showing the first ${maxRows} of ${rows.length} rows; the CSV has every row.` }) : null;
  return el("details", { class: "twin" }, el("summary", { text: `Table: ${caption} (${plural(rows.length, "row")})` }),
    note, el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": `table: ${caption}` }, table), btn);
}

// -- the "open data" panel --------------------------------------------------------------------------------------
// kinds: "folder" (a batch directory), "file" (one JSON file). Calls onOpen({source, rel, label}).
export function openPanel(container, { kinds, params = [], onOpen, statusNode, accept = ".json" }) {
  const row = el("div", { class: "controls" });
  if (kinds.includes("folder")) {
    const inp = el("input", { type: "file", webkitdirectory: true, multiple: true, id: "open-folder" });
    inp.addEventListener("change", () => inp.files.length && go(() => {
      const s = new FileSource(inp.files);
      if (!s.has("manifest.json")) throw new LoadError("that folder has no manifest.json at its top level");
      return { source: s, rel: "manifest.json", label: s.label };
    }));
    row.append(el("label", { for: "open-folder" }, "Open a batch folder (with manifest.json)", inp));
  }
  if (kinds.includes("file")) {
    const inp = el("input", { type: "file", accept, id: "open-file" });
    inp.addEventListener("change", () => inp.files.length && go(() => fileOpen(inp.files[0])));
    row.append(el("label", { for: "open-file" }, "Open a file", inp));
  }
  const drop = el("div", { class: "drop", text: kinds.includes("file") ? "…or drop a file here." : "Use the folder picker in Open data." });
  if (kinds.includes("file")) {
    drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("over"));
    drop.addEventListener("drop", (e) => {
      e.preventDefault();
      drop.classList.remove("over");
      if (e.dataTransfer.files.length) go(() => fileOpen(e.dataTransfer.files[0]));
    });
  }
  container.append(row, drop);
  function fileOpen(f) {
    const s = new FileSource([f]);
    return { source: s, rel: f.name, label: f.name };
  }
  async function go(make) {
    try {
      status(statusNode, "Loading…");
      await onOpen(make());
    } catch (e) {
      status(statusNode, e instanceof LoadError ? e.message : `Could not open it: ${e.message}`, "error");
      if (!(e instanceof LoadError)) console.warn(e);
    }
  }
  // ?<param>=relative/path opens a same-origin file at load time (the first of `params` present wins).
  try {
    const p = params.map(queryParam).find((v) => v !== null) ?? null;
    if (p) go(() => { const s = new UrlSource(p); return { source: s, rel: s.first, label: p }; });
  } catch (e) {
    status(statusNode, e.message, "error");
  }
}

// Re-render on width changes (debounced), and on theme changes. A redraw replaces the marks, so keyboard focus on a
// mark is moved to the redrawn mark with the same label (else a scrollbar appearing would drop the reader's place).
export function keepFocus(fn) {
  const a = document.activeElement;
  const label = a && a.closest?.("svg") ? a.getAttribute("aria-label") : null;
  fn();
  if (label) {
    const again = [...document.querySelectorAll("svg [aria-label]")].find((e) => e.getAttribute("aria-label") === label);
    if (again) again.focus();
  }
}
export function onResize(node, fn) {
  let w = node.clientWidth, timer = null;
  const redraw = () => keepFocus(fn);
  new ResizeObserver(() => {
    if (node.clientWidth === w) return;
    w = node.clientWidth;
    clearTimeout(timer);
    timer = setTimeout(redraw, 80);
  }).observe(node);
  document.addEventListener("themechange", redraw);
}

// "1 run", "2 runs".
export function plural(n, one, many = `${one}s`) {
  return `${n} ${n === 1 ? one : many}`;
}

// The release banner (metaplan C2/C4): shown on every page that displays data a release governs. Inserted once, at
// the top of <main>. Lane L-B owns its wording: the release id and its publication terms, and the strictest terms
// ("collaborators only; not for publication") when the manifest states none.
export function showRelease(m) {
  document.getElementById("release-banner")?.remove();
  if (!m || !m.release) return;
  const id = String(m.release.id ?? "").trim() || "unnamed";
  const terms = String(m.release.publication ?? "").trim() || "collaborators only; not for publication";
  document.querySelector("main")?.prepend(el("p", { id: "release-banner", class: "notice", role: "note" },
    el("strong", { text: "Released data. " }), `Release ${id}. Terms: ${terms}${/[.!?]$/.test(terms) ? "" : "."}`));
}

export function badge(statusName) {
  const icon = { completed: "✓", censored: "◐", failed: "✕" }[statusName] ?? "?";
  return el("span", { class: "badge", "data-status": statusName }, el("span", { "aria-hidden": "true", text: icon }), statusName);
}
