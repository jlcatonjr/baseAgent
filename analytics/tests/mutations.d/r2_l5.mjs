// Mutations for round 2, lane L5 (UX-232): each restores one defect, and the e2e harness must catch it.
export function register({ edit }) {
  return [
    { name: "Enter on a dot does nothing (UX-232)", only: "r2-l5-run-links", expect: "Enter on a dot opens its run",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('if (e.key === "Enter") { e.preventDefault(); location.href = runHref(d); }', "")) },
    { name: "the dots are not marked as links (UX-232)", only: "r2-l5-run-links", expect: "every dot is a link that names the run it opens",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('dots.attr("role", "link")', "dots")) },
    { name: "data from disk is given dead run links (UX-232)", only: "r2-l5-run-links", expect: "data from disk: the dots are no links, and their tooltip offers none",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace("  if (state.url) {\n    // Data opened by link", "  if (true) {\n    // Data opened by link")
        .replace('(state.url ? `; open run ${d.run.run_id}` : "")', '`; open run ${d.run.run_id}`')) },
  ];
}
