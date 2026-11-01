// Mutations for round 3, plan P1 (UX-256): each restores one defect of the run links, and the e2e harness must catch it.
export function register({ edit }) {
  return [
    { name: "the dots link to the replay, not the run page", only: "r3-links-anchors", expect: "each dot is an <a> whose href is its run page",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('`${viewHref("run", state.url, r.config_id)}&run=', '`${viewHref("replay", state.url, r.config_id)}&run=')) },
    { name: "the dots are no links: a click handler opens the run instead", only: "r3-links-anchors", expect: "Ctrl/Cmd-click on a dot opens its run in a new page",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('.attr("class", "run").attr("href", runHref)',
        '.attr("class", "run").on("click", (e, d) => { location.href = runHref(d); })')) },
    { name: "a middle-click is swallowed", only: "r3-links-anchors", expect: "a middle-click on a dot opens its run in a new page",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('{ hint: "Enter opens the run", role: "link" });',
        '{ hint: "Enter opens the run", role: "link" });\n    links.on("auxclick", (e) => e.preventDefault());')) },
    { name: "Enter on the anchor is swallowed", only: "r3-links-anchors", expect: "Enter on the focused anchor opens its run",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('{ hint: "Enter opens the run", role: "link" });',
        '{ hint: "Enter opens the run", role: "link" });\n    links.on("keydown", (e) => { if (e.key === "Enter") e.preventDefault(); });')) },
    { name: "the circle carries the mark, not the anchor", only: "r3-links-anchors", expect: "the anchor carries the mark and the circle none of it",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace("circle(links.append(\"circle\"));\n    bindTip(links,", "bindTip(circle(links.append(\"circle\")),")) },
    { name: "no tooltip on the anchor's focus", only: "r3-links-anchors", expect: "the tooltip shows on the focused anchor",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("      showTip(lines(d), r.right, r.top);\n", "")) },
    { name: "data from disk is given anchors", only: "r3-links-disk", expect: "data from disk: plain dots, no anchors",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace("  if (state.url) {\n    // Data opened by link", "  if (true) {\n    // Data opened by link")) },
    { name: "the table's run ids are plain text", only: "r3-links-more", expect: "the run ids in the table link to the same runs as the dots",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('filename: "per-run.csv", link: (row, i) =>', 'filename: "per-run.csv", nolink: (row, i) =>')) },
    { name: "a focused run link has no ring of its own", only: "r3-links-more", expect: "a focused run link rings its own dot",
      apply: (r) => edit(r, "lib/theme.css", (s) => s.replace("svg a.run:focus-visible circle { stroke: var(--focus); stroke-width: 3; }", "")) },
  ];
}
