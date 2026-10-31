// Mutations for the UX audit round 1 revisions (see tests/pages/ux1.mjs, release.mjs, accounting_llm.mjs): each breaks
// one revision in a copy of analytics/, and the e2e harness must catch it.
export function register({ edit }) {
  return [
    { name: "the banner shows only the last release", only: "release-families", expect: "names every release on the page",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("releases.set(id, terms);", "{ releases.clear(); releases.set(id, terms); }")) },
    { name: "the not-independent note is removed", only: "accounting-llm", expect: "says attempts within a run are not independent",
      apply: (r) => edit(r, "accounting/index.html", (s) => s.replace(/ *<p class="notice" id="llm-independence"[\s\S]*?<\/p>\n/, "")) },
    { name: "cost summed without its label", only: "accounting-llm", expect: "labelled an accounting sum",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace('"Recorded cost, accounting sum across the settings counted here (not a comparison)"', '"Total recorded cost"')) },
    { name: "the reasons lose their phase", only: "ux-reasons", expect: "every reason row has a phase",
      apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace(".map((g) => [g.reason, g.phase, g.runs.length,", ".map((g) => [g.reason, \"\", g.runs.length,")) },
    { name: "period data described in ticks", only: "ux-period", expect: "the warm-up is set in periods",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace('$("warmup-unit").textContent = state.unit;', '$("warmup-unit").textContent = "tick";')) },
    { name: "the nav loses its groups", only: "hub", expect: "the nav groups",
      apply: (r) => edit(r, "index.html", (s) => s.replace('<ul aria-labelledby="nav-files">', "<ul>")) },
  ];
}
