// Mutations for round 2, lane L5 (UX-232): each restores one defect, and the e2e harness must catch it.
// Retargeted in round 3 (P1, UX-256): a dot opened by link is an SVG <a href>, so Enter and click are the link's own.
export function register({ edit }) {
  return [
    { name: "Enter on a dot does nothing (UX-232): the dot has no href", only: "r2-l5-run-links", expect: "Enter on a dot opens its run",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('.attr("class", "run").attr("href", runHref)', '.attr("class", "run")')) },
    { name: "the dots are not marked as links (UX-232)", only: "r2-l5-run-links", expect: "every dot is a link that names the run it opens",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('{ hint: "Enter opens the run", role: "link" }', '{ hint: "Enter opens the run" }')) },
    { name: "data from disk is given dead run links (UX-232)", only: "r2-l5-run-links", expect: "data from disk: the dots are no links, and their tooltip offers none",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace("  if (state.url) {\n    // Data opened by link", "  if (true) {\n    // Data opened by link")) },
  ];
}
