// Mutations for report 07 P0: the choice budget and the depth from the hub to a run must each catch a regression.
export function register({ edit }) {
  return [
    { name: "the hub gains a link", only: "hub", expect: "within its choice budget",
      apply: (r) => edit(r, "index.html", (s) => s.replace('      <li><a href="versions/index.html">Versions</a></li>\n',
        '      <li><a href="versions/index.html">Versions</a></li>\n      <li><a href="versions/index.html#all">All versions</a></li>\n')) },
    { name: "a run moves a level deeper (no direct link from the experiment)", only: "depth", expect: "the experiment links straight to its runs",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace(
        'el("th", { scope: "row" }, el("a", { href: `../run/index.html?${new URLSearchParams({ manifest: state.manUrl, run: r.run_id })}`, "aria-label": `Open run ${r.run_id}`, text: r.run_id })),',
        'el("th", { scope: "row", text: r.run_id }),')) },
  ];
}
