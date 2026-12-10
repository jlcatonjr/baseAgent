// Mutations for the UX audit round 2 revisions (see tests/pages/ux2.mjs, ux1.mjs's ux-running, release.mjs and the shared
// checks in e2e.mjs): each breaks one revision in a copy of analytics/, and the e2e harness must catch it.
export function register({ edit }) {
  return [
    { name: "Compare families compares commits only", only: "ux2-families-identity", expect: "the mismatch note compares code identities",
      apply: (r) => edit(r, "families/families.js", (s) => s.replace('  differ("code identity",', '  if (false) differ("code identity",')) },
    { name: "the [hidden] rule is removed", only: "ensemble", expect: "every element with the hidden attribute is not displayed",
      apply: (r) => edit(r, "lib/theme.css", (s) => s.replace("[hidden] { display: none !important; }", "")) },
    { name: "the running mean's y-axis fits the means only", only: "ux-running", expect: "the y-axis holds the means and bands",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace(".flatMap((r) => [r.mean, r.lo, r.hi])", ".map((r) => r.mean)")) },
    { name: "a release without terms is shown as stated terms", only: "release-default", expect: "never presents the default as the release's own terms",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("releases.get(id) === null ? `${lead} ${NO_TERMS}`",
        "releases.get(id) === null ? `${lead}. Terms: collaborators only; not for publication.`")) },
    { name: "\"band\" wording back on the comparison heading", only: "ux-compare-none", expect: "are headed as such",
      apply: (r) => edit(r, "compare/compare.js", (s) => s.replace('none: "Comparisons the file does not rank as primary or secondary"', 'none: "Comparisons the file gives no band for"')) },
    { name: "the Data line shows the path", only: "ensemble", expect: "names the data, not its path",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("label: p, name: await nameOf(p)", "label: p, name: p")) },
    { name: "dot-and-interval labels cut short at narrow widths", only: "ux2-narrow", expect: "every row label is shown in full",
      apply: (r) => edit(r, "lib/charts.js", (s) => s.replace("(narrow ? wrapText(r.label, ", "(narrow ? wrapText(r.label.slice(0, 20) + \"…\", ")) },
  ];
}
