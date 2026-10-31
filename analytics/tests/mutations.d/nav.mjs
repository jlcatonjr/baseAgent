// Mutations for the navigation redesign (UX navigation rounds 1 and 2): each breaks one way the pages carry the reader's
// place, and the e2e harness must catch it.
export function register({ edit }) {
  return [
    { name: "the experiment's views drop the open data", only: "ensemble", expect: "every view of this experiment keeps the open data",
      apply: (r) => edit(r, "lib/context.js", (s) => s.replace("const q = new URLSearchParams({ manifest: url });", "const q = new URLSearchParams();")) },
    { name: "no breadcrumb", only: "run", expect: "the breadcrumb shows where the page is",
      apply: (r) => edit(r, "lib/context.js", (s) => s.replace("  nav.replaceChildren(el(\"ol\", {}, ...crumbs.map(", "  if (false) nav.replaceChildren(el(\"ol\", {}, ...crumbs.map(")) },
    { name: "a status line shows the path", only: "accounting", expect: "the status line gives no path",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace('status($("status"), `Opened ${name}: ', 'status($("status"), `Opened ${label}: ')) },
    { name: "Back does not return to the list", only: "results", expect: "Back from an experiment returns to the list",
      // only the return: leaving an open experiment for the list does nothing (removing the hashchange listener instead
      // would break every move within the page, which earlier checks catch first)
      apply: (r) => edit(r, "results/results.js", (s) => s.replace("  if (e) return openExperiment(e).catch(fail);\n  showList();", "  if (e) return openExperiment(e).catch(fail);\n  if (!state.exp) showList();")) },
    { name: "Compare families ignores the families chosen on Results", only: "results", expect: "offers the chosen families",
      apply: (r) => edit(r, "families/families.js", (s) => s.replace("  if (b.length >= 2) {", "  if (false) {")) },
    { name: "the hub hides whether the results server runs", only: "hub", expect: "says whether the results server is running",
      apply: (r) => edit(r, "lib/hub.js", (s) => s.replace('fetch("api/roots"', 'fetch("api/nothing"')) },
    { name: "a link's accessible name drops its visible words", only: "results", expect: "every accessible name contains the visible label",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace("`Replay seeds of ${label}`", "`Replay the runs of ${label}`")) },
    { name: "an experiment's load error goes to a hidden node", only: "results", expect: "shows the error in its view",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace("  if (state.exp) {", "  if (false) {")) },
    { name: "a partial comparison claims all families", only: "families", expect: "marks no experiment tab current",
      apply: (r) => edit(r, "families/families.js", (s) => s.replace("current: all, runs: x.m.runs });", "current: true, runs: x.m.runs });")) },
  ];
}
