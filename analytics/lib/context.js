// The context bar at the top of <main> (UX round 1, UX-002/003/007/021/022): where the reader is (a breadcrumb:
// Results › folder › experiment › family › run) and the other views of the open experiment ("This experiment"), every
// link carrying the open data in its address. The address is the only carrier of context: nothing new is stored.
// Data opened from disk can't follow a link, so the bar names it and offers no links that would lose it.
import { el } from "./ui.js";

export const VIEWS = [
  ["overview", "Summary"], ["ensemble", "One family"], ["run", "One run"], ["accounting", "Run accounting"],
  ["replay", "Replay seeds"], ["families", "Compare its families"],
];
const VIEW_TITLE = { overview: "Results", ensemble: "One family", run: "One run", accounting: "Run accounting", replay: "Replay seeds", families: "Compare families" };

// A results-server manifest address ("../api/file/<root>/<rel>/manifest.json") as {root, rel}; null for any other.
export function serverPlace(url) {
  const m = typeof url === "string" ? url.match(/(?:^|\/)api\/file\/([0-9a-f]+)\/(?:(.*)\/)?manifest\.json$/) : null;
  return m ? { root: m[1], rel: m[2] ?? "." } : null;
}
// Results opened at one experiment (or, with no rel, at one folder's list).
export function resultsHref(root, rel = null) {
  const h = new URLSearchParams({ root });
  if (rel !== null) h.set("exp", rel);
  return `../results/index.html#${h}`;
}
// A view of the open experiment, at a family when one is given.
export function viewHref(view, url, config = null, configs = []) {
  const place = serverPlace(url);
  if (view === "overview") return place ? resultsHref(place.root, place.rel) : null;
  if (view === "families") {
    return configs.length > 1 ? `../families/index.html?${configs.map((c) => `f=${encodeURIComponent(`${url}|${c.config_id}`)}`).join("&")}` : null;
  }
  const q = new URLSearchParams({ manifest: url });
  if (config) q.set("config", config);
  return `../${view}/index.html?${q}`;
}

let rootLabels = null;   // the registered folders' labels, read once from the results server
async function folderLabel(root) {
  if (!rootLabels) {
    try {
      const r = await fetch("../api/roots", { cache: "no-store" });
      rootLabels = r.ok ? new Map((await r.json()).roots.map((x) => [x.id, x.label])) : new Map();
    } catch { rootLabels = new Map(); }
  }
  return rootLabels.get(root) || null;   // a folder the server can't name has no label
}

// Draw the bar. `view`: this page's key in VIEWS. `url`: the manifest's address (null when opened from disk).
// `name`: the experiment's name. `configs`, `config`, `configLabel`: the families and the one in view, if any.
// `run`: the run in view, if any.
// `current`: false when the page shows only part of what its tab names (Compare families with some of the families).
export async function contextBar({ view, url = null, name, configs = [], config = null, configLabel = null, run = null, current = true, runs = null }) {
  const place = serverPlace(url);
  const crumbs = [];
  // UX-249: a folder without a label reads "folder (unnamed)", never "folder folder".
  if (place) {
    crumbs.push(["Results", "../results/index.html"], [`folder ${(await folderLabel(place.root)) ?? "(unnamed)"}`, resultsHref(place.root)]);
  }
  const overview = viewHref("overview", url);
  crumbs.push([name, overview]);
  if (config && configLabel) crumbs.push([`family ${configLabel}`, url && view !== "ensemble" ? viewHref("ensemble", url, config) : null]);
  if (run) crumbs.push([`run ${run}`, url && view !== "run" ? `${viewHref("run", url, config)}&run=${encodeURIComponent(run)}` : null]);
  const last = crumbs.length - 1;
  const nav = document.getElementById("crumbs");
  nav.replaceChildren(el("ol", {}, ...crumbs.map(([text, href], i) => el("li", {},
    href && i !== last ? el("a", { href, text }) : el("span", { "aria-current": i === last ? "page" : null, text })))));
  nav.hidden = false;
  const tabs = document.getElementById("exp-nav");
  if (url) {
    // Replay is offered for what it can show (UX-216/227): it opens a family with a saved trace, and says so when the
    // family in view (or, with none in view, the whole experiment) has none.
    const traced = (r) => r.files?.trace;
    const replayAt = config ?? (runs?.find(traced)?.config_id ?? null);
    const noTrace = runs ? !runs.some((r) => traced(r) && (!config || r.config_id === config)) : false;
    const items = VIEWS.map(([key, text]) => [key, key === "replay" && noTrace ? `${text} (no traces)` : text,
      viewHref(key, url, key === "families" || key === "accounting" ? null : key === "replay" ? replayAt : config, configs)])
      .filter(([, , href]) => href);
    tabs.replaceChildren(el("span", { class: "nav-label", text: "This experiment" }), el("ul", {}, ...items.map(([key, text, href]) =>
      el("li", {}, key === view && current ? el("a", { href, "aria-current": "page", text }) : el("a", { href, text })))));
    requestAnimationFrame(() => stripEdges(tabs.querySelector("ul")));   // measured once the bar is shown
  } else {
    tabs.replaceChildren(el("p", { class: "lede", text: "Opened from your disk: to see this experiment's other views, open the same folder on those pages." }));
  }
  tabs.hidden = false;
  // The site nav: an experiment view lies under Results (UX-001), so Results is marked as the current section.
  // Compare families is a site-nav page of its own, and keeps its marker (UX-028).
  if (view !== "overview" && view !== "families") {
    for (const a of document.querySelectorAll("header.app nav a[aria-current]")) a.removeAttribute("aria-current");
    document.querySelector('header.app nav a[href$="results/index.html"]')?.setAttribute("aria-current", "true");
  }
  setTitle(run ? `run ${run}` : null, name, VIEW_TITLE[view]);
}

// A tab strip wider than its box (a narrow screen): the current tab is scrolled into view, and the edges with more
// tabs beyond them fade (UX-268), updated as the strip scrolls or the window resizes.
function stripEdges(ul) {
  if (!ul) return;
  const cur = ul.querySelector('[aria-current="page"]');
  const mark = () => {
    ul.classList.toggle("more-left", ul.scrollLeft > 1);
    ul.classList.toggle("more-right", ul.scrollLeft + ul.clientWidth < ul.scrollWidth - 1);
  };
  if (cur) {
    const l = cur.offsetLeft - ul.offsetLeft, r = l + cur.offsetWidth;
    if (r > ul.scrollLeft + ul.clientWidth || l < ul.scrollLeft) ul.scrollLeft = Math.max(0, r - ul.clientWidth + 24);
  }
  mark();
  ul.addEventListener("scroll", mark, { passive: true });
  addEventListener("resize", mark);
}

// Keep the address in step with the page's choices (UX-007), without a new history entry: reload and a shared link
// then show the same family, run or measure. `params` maps names to values; null removes one.
export function syncAddress(params) {
  const q = new URLSearchParams(location.search);
  for (const [k, v] of Object.entries(params)) (v === null || v === undefined || v === "" ? q.delete(k) : q.set(k, v));
  history.replaceState(history.state, "", `${location.pathname}?${q}${location.hash}`);
}

// A trail with no experiment behind it (a comparison across experiments): [[text, href|null], ...], the last current.
export function crumbsOnly(items) {
  const nav = document.getElementById("crumbs");
  nav.replaceChildren(el("ol", {}, ...items.map(([text, href], i) => el("li", {},
    href && i < items.length - 1 ? el("a", { href, text }) : el("span", { "aria-current": i === items.length - 1 ? "page" : null, text })))));
  nav.hidden = false;
}

// The tab's title: the most specific part first (UX-022), e.g. "run r09 · Threshold sweep · One run · baseAgent analytics".
export function setTitle(...parts) {
  document.title = `${parts.filter(Boolean).join(" · ")} · baseAgent analytics`;
}
