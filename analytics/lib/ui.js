// Shared page plumbing: theme, status line, tooltip, table twins with CSV export, the "open data" panel, and a
// resize hook. Text from data files is always set with textContent, never as HTML.
import { experimentName, FileSource, LoadError, UrlSource, queryParam } from "./load.js";
import { scaleOf, SCALES, TIME } from "./xaxis.js";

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

// -- per-viewer storage (a convenience only: unavailable storage reads as null and writes nothing) ----------------
export const ROOT_KEY = "baseagent-analytics-root";   // the remembered results folder, shared by the results and versions pages
export function store(key, value) { try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch { /* per-viewer only */ } }
export function read(key) { try { return localStorage.getItem(key); } catch { return null; } }

// -- the families chosen for comparison (kept by Results, read by Compare families and the site nav) -----------------
export const BASKET_KEY = "baseagent-analytics-basket";
export function readBasket() {
  try { const b = JSON.parse(read(BASKET_KEY) ?? "[]"); return Array.isArray(b) ? b.filter((x) => x && x.manifest && x.config) : []; } catch { return []; }
}
// The site nav's "Compare families" link says how many are chosen (UX-005), and goes straight to them when 2 or more.
export function drawCompareNav(b = readBasket()) {
  const a = document.querySelector('header.app nav a[data-nav="compare-families"]');
  if (!a) return;
  a.textContent = b.length ? `Compare families (${b.length})` : "Compare families";
  const base = a.getAttribute("href").split("?")[0];
  a.setAttribute("href", b.length >= 2 ? `${base}?${b.map((x) => `f=${encodeURIComponent(`${x.manifest}|${x.config}`)}`).join("&")}` : base);
}

// The header on every page: the theme button and the nav's count of chosen families.
export function initHeader() {
  initTheme(document.getElementById("theme"));
  drawCompareNav();
  for (const n of document.querySelectorAll("[data-pin]")) pinOnScroll(n);   // the chart settings stay in view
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
  // An error interrupts in a role=alert node of its own, made fresh so it is announced; the status line keeps role
  // status (no role swap, UX-238), its text and kind, hidden while the alert shows. The next non-error status clears it.
  node.textContent = msg;
  node.dataset.kind = kind;
  const id = `${node.id || "status"}-alert`;
  document.getElementById(id)?.remove();
  node.hidden = kind === "error";
  if (kind !== "error") return;
  const alert = el("p", { id, class: "status", role: "alert", "data-kind": "error", text: msg });
  node.after(alert);
  // the next change of a choice clears it (UX-255): a working page never sits under an old error; a new error says so
  // attached after the event that caused the error has finished, so it can't clear its own alert
  setTimeout(() => document.querySelector("main")?.addEventListener("change", () => { if (alert.isConnected) { alert.remove(); node.hidden = false; } }, { once: true }), 0);
}

// When the address asks for something the data doesn't hold (an experiment, a run, a family, a reporter), the page
// shows something else: it says so rather than substitute silently (UX-217). `null` clears. The notice sits right after
// the context bar (top of <main> without one), is announced (role status), and goes when one of the choosers below
// changes, when it no longer describes what is shown (UX-244, UX-253).
// The choosers whose change makes a notice stale (UX-253): what was asked for is then no longer what is shown. Other
// controls (a tick, the speed, a band) leave it, since it is still true.
const NAMED = new Set(["config", "run", "run-config", "root", "reporter"]);
let clearOnChange = null;
export function substituted(text) {
  const main = document.querySelector("main");
  document.getElementById("substituted")?.remove();
  if (clearOnChange) main?.removeEventListener("change", clearOnChange);
  clearOnChange = null;
  if (!text || !main) return;
  // made empty at the top of <main> (the fallback), moved after the context bar, then filled: a live region announces
  // text added to it, not text it was born with (UX-254)
  const n = el("p", { id: "substituted", class: "notice", role: "status" });
  main.prepend(n);
  document.getElementById("context")?.after(n);
  setTimeout(() => { n.textContent = text; }, 30);
  clearOnChange = (e) => { if (NAMED.has(e.target?.id)) { n.remove(); main.removeEventListener("change", clearOnChange); clearOnChange = null; } };
  main.addEventListener("change", clearOnChange);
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
// A chart is one tab stop (UX-226: a mark per stop flooded the tab order): Tab reaches its first mark, or the last one
// visited, and the arrow keys, Home and End move among its marks.
// `opts.hint`: what Enter does on these marks (UX-232, e.g. "Enter opens the run"), added to the keyboard instruction.
export function bindTip(sel, lines, opts = {}) {
  if (opts.hint) sel.attr("data-hint", opts.hint);
  sel.attr("tabindex", -1).attr("role", "img").attr("data-mark", "")
    .on("pointerenter pointermove", (e, d) => showTip(lines(d), e.clientX, e.clientY))
    .on("pointerleave blur", hideTip)
    .on("focus", function (e, d) {
      roveTo(this);
      const r = this.getBoundingClientRect();
      showTip(lines(d), r.right, r.top);
    });
  // opts.role: what the mark is to assistive technology, "img" by default; "link" for a mark that is an <a href> (UX-256)
  if (opts.role) sel.attr("role", opts.role);
  const svg = sel.node()?.ownerSVGElement;
  if (svg) {
    // UX-239/257: the chart group carries the keys' instruction once (with what Enter does, where it does something)
    svg.setAttribute("aria-describedby", keysNote(opts.hint ?? null));
    rove(svg);
  }
}
const marksOf = (svg) => [...svg.querySelectorAll("[data-mark]")];
function roveTo(mark) {
  const svg = mark.ownerSVGElement;
  if (svg) for (const m of marksOf(svg)) m.setAttribute("tabindex", m === mark ? 0 : -1);
}
// The keyboard instruction, visually hidden, one node per hint (UX-239): its id, for aria-describedby.
const KEYS = "Arrow keys move between points; Home and End go to the first and last.";
const keysNotes = new Map();
let chartNames = 0;
function keysNote(hint) {
  const text = hint ? `${KEYS} ${/[.!?]$/.test(hint) ? hint : `${hint}.`}` : KEYS;
  if (!keysNotes.has(text)) keysNotes.set(text, `chart-keys${keysNotes.size ? `-${keysNotes.size}` : ""}`);
  const id = keysNotes.get(text);
  // hidden: read only as a description, never on its own in browse mode (UX-257)
  if (!document.getElementById(id)) (document.querySelector("main") ?? document.body).append(el("p", { id, hidden: true, text }));
  return id;
}
function rove(svg) {
  // UX-239: the chart is a named group, so its marks are heard as one chart (named by its caption or section heading).
  if (!svg.hasAttribute("role")) svg.setAttribute("role", "group");
  if (!svg.hasAttribute("aria-label") && !svg.hasAttribute("aria-labelledby")) {
    // named by reference to its caption or section heading, so the name follows the caption (UX-259)
    const head = svg.closest("figure")?.querySelector("figcaption") ?? svg.closest("section")?.querySelector("h2");
    if (head) {
      if (!head.id) head.id = `chart-name-${++chartNames}`;
      svg.setAttribute("aria-labelledby", head.id);
    }
  }
  const ms = marksOf(svg);
  if (!ms.some((m) => m.getAttribute("tabindex") === "0") && ms.length) ms[0].setAttribute("tabindex", 0);
  if (svg.dataset.rove) return;
  svg.dataset.rove = "1";
  svg.addEventListener("keydown", (e) => {
    const all = marksOf(svg), i = all.indexOf(document.activeElement);
    if (i < 0) return;
    const j = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: all.length - 1 }[e.key];
    if (j === undefined) return;
    e.preventDefault();
    all[Math.max(0, Math.min(all.length - 1, j))].focus();
  });
}

// -- table twin -------------------------------------------------------------------------------------------------
const fmtCell = (v) => (v === null || v === undefined ? "" : typeof v === "number" ? fmt(v) : String(v));
// `group`: integers with thousands separators ("44,000"), for counts in prose and on cards (UX-113). Table cells stay
// ungrouped, so they read back as numbers.
export function fmt(v, digits = 4, group = false) {
  if (v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v))) return "–";
  if (typeof v !== "number") return String(v);
  if (Number.isInteger(v)) return group ? v.toLocaleString("en-US") : String(v);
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
// `link(row, i)`: an address for column i of a row, or null; that cell becomes a link (UX-265: a larger target than a dot).
export function tableTwin({ caption, columns, rows, numeric = [], filename, maxRows = 1000, link = null }) {
  const head = el("tr", {}, ...columns.map((c, i) => el("th", { scope: "col", class: numeric.includes(i) ? "num" : null, text: c })));
  // At most `maxRows` rows on screen (a 44,000-run table would stall the page); the CSV always has every row.
  const shown = rows.length > maxRows ? rows.slice(0, maxRows) : rows;
  const cell = (r, v, i) => { const href = link?.(r, i); return href ? el("a", { class: "row-action", href, text: fmtCell(v) }) : fmtCell(v); };
  const body = shown.map((r) => el("tr", {}, ...r.map((v, i) => el("td", { class: numeric.includes(i) ? "num" : null }, cell(r, v, i)))));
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
  const note = rows.length > maxRows ? el("p", { class: "lede", text: `Showing the first ${fmt(maxRows, 4, true)} of ${fmt(rows.length, 4, true)} rows; the CSV has every row.` }) : null;
  return el("details", { class: "twin" }, el("summary", { text: `Table: ${caption} (${plural(rows.length, "row")})` }),
    note, el("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": `table: ${caption}` }, table), btn);
}

// -- the "open data" panel --------------------------------------------------------------------------------------
// kinds: "folder" (a batch directory), "file" (one JSON file). Calls onOpen({source, rel, label, name}): `label` is
// what was opened as given (a path, for the status line), `name` the batch's or file's name, for the Data line (UX-107).
// Before anything is open, the panel says what the page shows and the ways to open something (UX-008): Results, the
// reader's disk, or the example (`what`, `example`; `results: false` on pages that open a file, not an experiment).
// Once data is open its choosers fold into "Open other data" (UX-009), so the answer comes first.
export function openPanel(container, { kinds, params = [], onOpen, statusNode, accept = ".json", what = null, example = null, results = true }) {
  const row = el("div", { class: "controls" });
  if (kinds.includes("folder")) {
    const inp = el("input", { type: "file", webkitdirectory: true, multiple: true, id: "open-folder" });
    inp.addEventListener("change", () => inp.files.length && go(() => {
      const s = new FileSource(inp.files);
      if (!s.has("manifest.json")) throw new LoadError("that folder has no manifest.json at its top level");
      return { source: s, rel: "manifest.json", label: s.label, name: s.label };
    }));
    row.append(el("label", { for: "open-folder" }, "Open a batch folder", inp));
  }
  if (kinds.includes("file")) {
    const inp = el("input", { type: "file", accept, id: "open-file" });
    inp.addEventListener("change", () => inp.files.length && go(() => fileOpen(inp.files[0])));
    row.append(el("label", { for: "open-file" }, "Open a file", inp));
  }
  // The hint goes once data has loaded (UX-014); the drop zone stays, to open another file.
  const hint = kinds.includes("folder") ? el("p", { class: "hint", text: "Choose a batch folder (the one holding manifest.json)." }) : null;
  const drop = kinds.includes("file") ? el("div", { class: "drop", text: "…or drop a file here." }) : null;
  if (drop) {
    drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("over"));
    drop.addEventListener("drop", (e) => {
      e.preventDefault();
      drop.classList.remove("over");
      if (e.dataTransfer.files.length) go(() => fileOpen(e.dataTransfer.files[0]));
    });
  }
  // Nothing open: say what the page shows, and offer the next step as buttons (path map: empty states): your results
  // (where an experiment can be opened), else the example; your disk stays the native chooser below.
  const routes = what ? el("div", { class: "routes" },
    el("p", {}, el("strong", { text: results ? "No experiment is open. " : "No file is open. " }), `This page shows ${what}.`),
    nextSteps(null, results
      ? { primary: { text: "Open your results", href: "../results/index.html", id: "open-results" }, secondary: [example ? { text: "Try the example", href: example, id: "try-example" } : null] }
      : { primary: example ? { text: "Try the example", href: example, id: "try-example" } : null }),
    el("p", { class: "hint", text: kinds.includes("folder") ? "Or open a batch folder from your disk, below." : "Or open a file from your disk, below." })) : null;
  const summary = el("summary", { text: "Open from your disk" });
  const more = el("details", { class: "open-other", open: true }, summary, ...[row, hint, drop].filter(Boolean));
  container.append(...[routes, more].filter(Boolean));
  function fileOpen(f) {
    const s = new FileSource([f]);
    return { source: s, rel: f.name, label: f.name, name: f.name };
  }
  async function go(make) {
    try {
      status(statusNode, "Loading…");
      const opened = await make();
      // Data from the reader's disk has no address: drop the previous link's data and choices, so neither the page's
      // links nor a reload can name or reopen other data as this (UX-214).
      if (!(opened.source instanceof UrlSource) && location.search) history.replaceState(history.state, "", location.pathname + location.hash);
      clearReleases();   // a new file: the releases shown are only those of what it opens
      await onOpen(opened);
      if (hint) hint.hidden = true;
      if (routes) routes.hidden = true;
      more.open = false;
      summary.textContent = "Open other data";
      container.closest("section")?.classList.add("loaded");
    } catch (e) {
      status(statusNode, e instanceof LoadError ? e.message : `Could not open it: ${e.message}`, "error");
      if (!(e instanceof LoadError)) console.warn(e);
    }
  }
  if (routes) status(statusNode, "");
  // ?<param>=relative/path opens a same-origin file at load time (the first of `params` present wins).
  try {
    const p = params.map(queryParam).find((v) => v !== null) ?? null;
    if (p) go(async () => { const s = new UrlSource(p); return { source: s, rel: s.first, label: p, name: await nameOf(p) }; });
  } catch (e) {
    status(statusNode, e.message, "error");
  }
}

// A path's name for the Data line: a manifest's experiment name (the results server's, else its folder's name), or
// the file's own name. Never the path itself (UX-107).
export async function nameOf(p) {
  const clean = String(p).split(/[?#]/)[0];
  if (/(^|\/)manifest\.json$/.test(clean)) return (await experimentName(clean)).name;
  return clean.split("/").filter(Boolean).pop() ?? clean;
}

// A select with fewer than two options offers no choice (UX-101): it is hidden, and its one option, if any, is shown
// as text in its label instead. With no option at all the whole label is hidden (and shown again once it has some).
export function fitChoice(sel) {
  const label = sel.closest("label");
  const n = sel.options.length;
  sel.hidden = n < 2;
  if (!label) return;
  let only = label.querySelector(":scope > .only-choice");
  if (!only) { only = el("span", { class: "only-choice" }); sel.after(only); }
  only.hidden = n !== 1;
  only.textContent = n === 1 ? sel.options[0].textContent : "";
  if (n === 0) { label.hidden = true; label.dataset.empty = "1"; }
  else if (label.dataset.empty) { label.hidden = false; delete label.dataset.empty; }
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

// "1 run", "2 runs", "44,000 runs".
export function plural(n, one, many = `${one}s`) {
  return `${typeof n === "number" ? fmt(n, 4, true) : n} ${n === 1 ? one : many}`;
}

// The release banner (metaplan C2/C4): shown on every page that displays data a release governs, at the top of <main>.
// It names EVERY release behind the data on the page (UX-001), each with its own publication terms as the release
// states them. A release that states none is said to state none, with the default to follow (UX-104); the default is
// never presented as the release's own terms, and no terms are merged or guessed.
// showRelease(m) adds m's release to the page's set; clearReleases() empties it when the page opens other data.
const releases = new Map();   // release id -> its publication terms, or null when it states none
const NO_TERMS = "states no terms; treat it as collaborators only, not for publication.";
export function clearReleases() {
  releases.clear();
  drawRelease();
}
export function showRelease(m) {
  if (m && m.release) {
    const id = String(m.release.id ?? "").trim() || "unnamed";
    const terms = String(m.release.publication ?? "").trim() || null;
    if (!releases.has(id) || (releases.get(id) === null && terms)) releases.set(id, terms);
  }
  drawRelease();
}
function drawRelease() {
  document.getElementById("release-banner")?.remove();
  drawDataLine();
  if (!releases.size) return;
  const ids = [...releases.keys()];
  const stop = (t) => (/[.!?]$/.test(t) ? t : `${t}.`);
  // One sentence per release: its own terms as stated, or that it states none.
  const one = (id, lead) => (releases.get(id) === null ? `${lead} ${NO_TERMS}` : `${lead}. Terms: ${stop(releases.get(id))}`);
  const text = ids.length === 1 ? one(ids[0], `Release ${ids[0]}`)
    : `Releases ${ids.join(", ")}. ${ids.map((id) => one(id, `Release ${id}`)).join(" ")}`;
  document.querySelector("main")?.prepend(el("p", { id: "release-banner", class: "notice", role: "note" },
    el("strong", { text: "Released data. " }), text));
}

// The "Data:" line under the h1 (UX-015): the NAME of what is open (UX-107: never a path), the releases behind it, and
// the code it came from, said as what it is: "code identity <short>", "commit <short>" or "code unknown" (UX-103).
const dataInfo = { what: null, code: null };
export function dataLine(what, code) {
  dataInfo.what = what;
  dataInfo.code = code;
  drawDataLine();
}
function drawDataLine() {
  const node = document.getElementById("data-line");
  if (!node) return;
  node.hidden = dataInfo.what === null;
  if (node.hidden) return;
  const ids = [...releases.keys()];
  const rel = ids.length ? `${ids.length === 1 ? "release" : "releases"} ${ids.join(", ")}` : "no release";
  node.textContent = `Data: ${dataInfo.what} · ${rel} · ${dataInfo.code || "code unknown"}`;
}
// A manifest's code, short: the runs' code identities when recorded, else their commits, else "code unknown".
export function codeOf(...ms) {
  const runs = ms.flatMap((m) => m?.runs ?? []);
  const ids = [...new Set(runs.map((r) => r.code_identity).filter(Boolean))];
  if (ids.length) return `code identity ${ids.map((h) => h.slice(0, 12)).join(", ")}`;
  const commits = [...new Set(runs.map((r) => r.commit).filter(Boolean))];
  return commits.length ? `commit ${commits.map((c) => c.slice(0, 10)).join(", ")}` : "code unknown";
}

// Wall time as a reader would say it: "<1 ms", "340 ms", "2.31 s" (never a bare "0").
export function wallTime(s) {
  if (typeof s !== "number" || !Number.isFinite(s)) return "not recorded";
  if (s < 0.001) return "<1 ms";
  if (s < 1) return `${Math.round(s * 1000)} ms`;
  return `${fmt(s, 3)} s`;
}
// An ISO time as "30 Oct 2026 00:00 UTC"; text that isn't one is returned as it is.
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function utcDate(iso) {
  const m = typeof iso === "string" ? iso.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/) : null;
  if (!m) return iso ?? "not recorded";
  return `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}${m[4] ? ` ${m[4]}:${m[5]}` : ""} UTC`;
}

export function badge(statusName) {
  const icon = { completed: "✓", censored: "◐", failed: "✕" }[statusName] ?? "?";
  return el("span", { class: "badge", "data-status": statusName }, el("span", { "aria-hidden": "true", text: icon }), statusName);
}

// "On this page" (UX-018): on a page of four or more visible sections, a list of them in the context bar, linked to
// their headings. Call it after a render that adds, hides or renames sections.
export function pageContents() {
  const heads = [...document.querySelectorAll("main section h2[id]")]
    .filter((h) => h.id !== "open-h" && h.textContent.trim() && h.offsetParent !== null);
  document.getElementById("toc")?.remove();
  if (heads.length < 4) return;
  const nav = el("nav", { id: "toc", class: "toc", "aria-label": "On this page" }, el("span", { class: "nav-label", text: "On this page" }),
    el("ul", {}, ...heads.map((h) => el("li", {}, el("a", { href: `#${h.id}`, text: h.textContent.trim() })))));
  (document.getElementById("context") ?? document.querySelector("main"))?.append(nav);
}

// What a missing results folder says, wherever it is listed (UX-219): where it was, and the two ways on.
export const missingFolder = (r) => `Folder ${r.label} is missing at ${r.path}. Restore it there, or forget it with python -m baseagent.analytics.results roots remove ${r.label}.`;
// The same, as nodes: the command in code style (UX-248).
export const missingFolderNodes = (r) => [`Folder ${r.label} is missing at ${r.path}. Restore it there, or forget it with `,
  el("code", { text: `python -m baseagent.analytics.results roots remove ${r.label}` }), "."];

// -- the steps along a path (path map, 2026-11-01) ------------------------------------------------------------
// One primary step and up to three secondary ones, as a labelled "Next steps" bar after the answer. A step is
// {text, href} (a link styled as a button: a new tab and copying work) or {text, onClick} (a button, for an action on
// this page); `label` gives a fuller accessible name that keeps the visible words (WCAG 2.5.3). `why` says why the
// primary comes first, when that depends on the data.
let whyCount = 0;
export function nextSteps(container, { primary = null, secondary = [], why = null } = {}) {
  const make = (s, kind) => {
    const attrs = { class: `cta ${kind}`, text: s.text, "aria-label": s.label ?? null, "data-step": s.id ?? null };
    if (s.href) return el("a", { href: s.href, ...attrs });
    const b = el("button", { type: "button", ...attrs });
    b.addEventListener("click", s.onClick);
    return b;
  };
  const steps = [...(primary ? [make(primary, "primary")] : []), ...secondary.filter(Boolean).slice(0, 3).map((s) => make(s, "secondary"))];
  // the reason the primary comes first is its description, so it is heard with the choice (UX-274)
  const whyId = why ? `why-${++whyCount}` : null;
  if (whyId && primary) steps[0].setAttribute("aria-describedby", whyId);
  const bar = steps.length ? el("nav", { class: "next-steps", "aria-label": "Next steps" }, ...steps, ...(why ? [el("p", { class: "why", id: whyId, text: why })] : [])) : null;
  if (container) container.replaceChildren(...(bar ? [bar] : []));
  return bar;
}
// A step from one row of a table: its visible text, where it goes, and an accessible name that names the row.
export const rowAction = (text, href, label = null) => el("a", { class: "row-action", href, text, "aria-label": label });

// -- each run's value against the mean (Jim, 2026-11-02) -------------------------------------------------------
// A toggle that shows or hides the per-run marks (every `g.run-marks` under `scope`) and a slider for their opacity,
// so the mean can be read against the values it averages. The charts draw the marks; `apply()` puts the choice back
// on them after each redraw. Hidden marks leave the tab order (display none). `sync({runs, opacity})`, when given,
// keeps the choice in the address: runs=hidden, opacity=N (the default is left out). `onApply(state)` runs after each
// change, so a caption can say what is on screen (UX-283); `label(text)` renames the toggle for what the marks are
// (UX-284: a histogram's bars, above 400 runs).
let runMarksCount = 0;
// `note` says which charts it governs; it describes the toggle. `onStyle(style)`, when given, adds a "Runs drawn as"
// box (points, the default, or lines) for charts that draw each run over time; the page redraws them in that style
// (Jim, 2026-11-02), and the address keeps lines as runsas=lines.
export const RUN_STYLES = ["points", "lines"];
export function runMarks(container, scope, { opacity = 100, sync = null, onApply = null, note = null, onStyle = null } = {}) {
  const asked = Number(queryParam("opacity"));
  const state = { shown: queryParam("runs") !== "hidden", opacity: Number.isInteger(asked) && asked >= 10 && asked <= 100 ? asked : opacity,
    style: RUN_STYLES.includes(queryParam("runsas")) ? queryParam("runsas") : "points" };
  const id = `run-opacity-${++runMarksCount}`;
  const tick = el("span", { class: "tick", "aria-hidden": "true" });
  const name = el("span", { text: "Show each run" });
  const toggle = el("button", { type: "button", class: "toggle", "data-control": "runs" }, tick, name);
  const slider = el("input", { type: "range", id, min: 10, max: 100, step: 5, value: state.opacity, "data-control": "opacity" });
  const out = el("output", { for: id });
  const styleBox = onStyle ? el("select", { id: `${id}-style`, "data-control": "runsas" },
    ...RUN_STYLES.map((v) => el("option", { value: v, text: v, selected: v === state.style }))) : null;
  const apply = () => {
    toggle.setAttribute("aria-pressed", String(state.shown));
    tick.textContent = state.shown ? "✓" : "";
    slider.disabled = !state.shown;
    if (styleBox) { styleBox.disabled = !state.shown; styleBox.value = state.style; }
    // the disabled slider says why it is off (UX-288)
    const said = `${state.opacity}%${state.shown ? "" : " (runs hidden)"}`;
    slider.setAttribute("aria-valuetext", said);
    out.textContent = said;
    for (const g of scope.querySelectorAll("g.run-marks")) {
      g.setAttribute("opacity", state.opacity / 100);
      if (state.shown) g.removeAttribute("display"); else g.setAttribute("display", "none");
    }
    onApply?.(state);
  };
  const changed = () => {
    apply();
    sync?.({ runs: state.shown ? null : "hidden", opacity: state.opacity === opacity ? null : String(state.opacity),
      ...(styleBox ? { runsas: state.style === "points" ? null : state.style } : {}) });
  };
  toggle.addEventListener("click", () => { state.shown = !state.shown; hideTip(); changed(); });
  slider.addEventListener("input", () => { state.opacity = Number(slider.value); changed(); });
  styleBox?.addEventListener("change", () => { state.style = styleBox.value; changed(); onStyle(state.style); });
  const noteEl = note ? el("p", { class: "run-marks-note", id: `${id}-note`, text: note }) : null;
  if (noteEl) toggle.setAttribute("aria-describedby", noteEl.id);
  container.replaceChildren(el("div", { class: "controls run-marks-controls" }, toggle,
    el("span", { class: "inline" }, el("label", { for: id, text: "Run opacity" }), slider, out),
    styleBox ? el("span", { class: "inline" }, el("label", { for: styleBox.id, text: "Runs drawn as" }), styleBox) : null, noteEl));
  apply();
  return { apply, state, label: (text) => { name.textContent = text; } };
}

// -- a chosen x-axis (Jim, 2026-11-02) ------------------------------------------------------------------------
// Two choices for a page's over-time charts: what the x-axis is (time, the default, or any model-level reporter the
// data declare; lib/xaxis.js holds the math) and the axes' scale (linear, log y, log x, or both). Appended to
// `container` (the page's pinned controls), as labels like its other choices; `what` names the charts they govern
// (UX-004: "Trajectories" on One family, where other charts don't follow them). `sync({x, scale})` keeps them in the
// address (x=<reporter>, scale=logy|logx|loglog; the defaults are left out); `onChange(state)` redraws.
// `setOptions(names, timeWord)` fills the x choice: time first, named by the data's own unit (tick or period), then
// `names` (strings, or {value, text} to show a unit; `disabled: true` lists a choice the data can't offer, e.g. a clock
// for runs not sampled every tick, lib/xaxis.js xChoices, and its `why` is said in a note under the choice, UX-402).
// A choice the data don't offer (an address naming another experiment's reporter, or a disabled one) falls back to
// time, and `setOptions` returns the name it couldn't use, for the page to say so.
let axisCount = 0;
export function axisControls(container, { sync = null, onChange = null, what = null } = {}) {
  const id = `x-axis-${++axisCount}`;
  const xSel = el("select", { id, "data-control": "x" });
  const scaleSel = el("select", { id: `${id}-scale`, "data-control": "scale" },
    ...SCALES.map(([v, text]) => el("option", { value: v, text })));
  const state = { x: TIME, ...scaleOf(queryParam("scale")) };
  scaleSel.value = state.value;
  let asked = queryParam("x");   // the address's x, used once, when the options first arrive
  const changed = () => {
    state.x = xSel.value;
    Object.assign(state, scaleOf(scaleSel.value));
    sync?.({ x: state.x || null, scale: state.value === "linear" ? null : state.value });
    onChange?.(state);
  };
  xSel.addEventListener("change", changed);
  scaleSel.addEventListener("change", changed);
  const name = (t) => (what ? `${what}: ${t}` : `${t[0].toUpperCase()}${t.slice(1)}`);
  const hint = el("p", { id: `${id}-hint`, class: "hint x-hint", role: "note", hidden: true });
  container.append(el("label", { class: "x-axis" }, name("x-axis"), xSel), el("label", { class: "x-scale" }, name("scale"), scaleSel), hint);
  return {
    state,
    setOptions(names, timeWord = "tick") {
      const want = asked ?? state.x;
      const opts = names.map((n) => (typeof n === "string" ? { value: n, text: n } : n));
      xSel.replaceChildren(el("option", { value: TIME, text: `${timeWord} (time)` }),
        ...opts.map(({ value, text, disabled, why }) => el("option", { value, text, disabled, title: why })));
      const off = opts.filter((o) => o.disabled && o.why);
      hint.textContent = off.map((o) => `${o.value} is unavailable: ${o.why}.`).join(" ");
      hint.hidden = !off.length;
      if (off.length) xSel.setAttribute("aria-describedby", hint.id);
      else xSel.removeAttribute("aria-describedby");
      const missing = want && !opts.some((o) => o.value === want && !o.disabled) ? want : null;
      xSel.value = missing ? TIME : want;
      state.x = xSel.value;
      if (asked !== null && missing) sync?.({ x: null });
      asked = null;
      fitChoice(xSel);
      return missing;
    },
  };
}

// -- pinned chart settings (Jim, 2026-11-02) -------------------------------------------------------------------
// A block marked `data-pin` (a page's chart settings) stays at the top of the window once scrolling would take it out
// of view, so a change shows at once in the charts below. It is fixed in place, never moved or copied (focus, labels
// and ids stay), and a placeholder keeps its space so nothing below jumps. It pins only while it is at most a third of
// the window high: on a phone or a short window it scrolls away as before. `scroll-padding-top` follows its height, so
// a focused control or an in-page link is never left under it (WCAG 2.4.11). While pinned it is re-measured as it
// changes (UX-300); one that grows past a third of the window unpins, and stays unpinned until the window changes size,
// so it never flickers. It is a group named for what it governs (UX-301): `node.pinLabel()` when the page gives one,
// else its `data-pin-label`. The name is for assistive technology only; no line is shown above the settings (Jim,
// 2026-11-02: the visible line was excessive).
// Too tall to pin (a phone, 200% zoom, a short window; Jim, 2026-11-02): once the settings have scrolled away, a
// "Settings" button at the top opens them as a panel over the page, at most half the window high so the charts stay in
// view below, with focus moved in; "Close settings" or Escape closes it and puts focus back on the button.
const PIN_MAX = 1 / 3, PIN_PAD = 12;
let pinCount = 0;
export function pinOnScroll(node) {
  const holder = el("div", { class: "pin-holder", "aria-hidden": "true" });
  node.before(holder);
  node.setAttribute("role", "group");
  const name = () => { node.setAttribute("aria-label", node.pinLabel?.() ?? node.dataset.pinLabel ?? "Chart settings"); };
  name();
  if (!node.id) node.id = `pinned-settings-${++pinCount}`;
  const opener = el("button", { type: "button", class: "pin-open", "aria-expanded": "false", "aria-controls": node.id, text: "Settings", hidden: true });
  holder.after(opener);
  const closer = el("button", { type: "button", class: "pin-close", text: "Close settings" });
  node.prepend(closer);
  let pinned = false, natural = 0, blocked = null, open = false;
  const unpin = () => {
    pinned = false;
    node.classList.remove("pinned", "overlay");
    for (const k of ["left", "width"]) node.style.removeProperty(k);
    holder.style.removeProperty("height");
    document.documentElement.style.removeProperty("--pin-h");
  };
  const place = () => {
    name();
    const r = holder.getBoundingClientRect();
    node.style.left = `${r.left - PIN_PAD}px`;
    node.style.width = `${r.width + 2 * PIN_PAD}px`;
    document.documentElement.style.setProperty("--pin-h", `${node.offsetHeight}px`);
  };
  const openPanel = () => {
    natural = node.offsetHeight;
    holder.style.height = `${natural}px`;
    open = pinned = true;
    node.classList.add("pinned", "overlay");
    opener.hidden = true;
    opener.setAttribute("aria-expanded", "true");
    place();
    node.querySelector("select, input, button:not(.pin-close)")?.focus({ preventScroll: true });
  };
  const closePanel = (back = true) => {
    open = false;
    unpin();
    opener.setAttribute("aria-expanded", "false");
    update();
    if (back && !opener.hidden) opener.focus({ preventScroll: true });
  };
  opener.addEventListener("click", openPanel);
  closer.addEventListener("click", () => closePanel());
  node.addEventListener("keydown", (e) => { if (open && e.key === "Escape") { e.stopPropagation(); closePanel(); } });
  const update = () => {
    if (node.closest("[hidden]")) { if (open) closePanel(false); if (pinned) unpin(); opener.hidden = true; return; }
    if (open) { if (holder.getBoundingClientRect().top >= 0) closePanel(false); else place(); return; }
    if (blocked && (blocked[0] !== innerWidth || blocked[1] !== innerHeight)) blocked = null;
    if (pinned && node.offsetHeight > innerHeight * PIN_MAX) { blocked = [innerWidth, innerHeight]; unpin(); }
    if (!pinned) natural = node.offsetHeight;
    const top = (pinned ? holder : node).getBoundingClientRect().top;
    const want = top < 0 && natural > 0 && natural <= innerHeight * PIN_MAX && !blocked;
    opener.hidden = !(top < 0 && natural > 0 && !want);   // scrolled away but too tall to pin: offer the button
    if (!want) { if (pinned) unpin(); return; }
    if (!pinned) {
      holder.style.height = `${natural}px`;   // the space it leaves, so the page below stays where it was
      pinned = true;
      node.classList.add("pinned");
    }
    place();
  };
  addEventListener("scroll", update, { passive: true });
  addEventListener("resize", update);
  const ro = new ResizeObserver(update);
  ro.observe(document.body);
  ro.observe(node);   // a pinned bar is out of the flow, so its own changes don't resize the body
  update();
}
