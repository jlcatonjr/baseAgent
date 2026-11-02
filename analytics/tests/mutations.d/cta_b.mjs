// Expectations match the harness's JSON output, where a check name's quotes are escaped (\").
// Mutations for the path calls to action, implementer B (path map 2026-11-01 §4.9): each breaks one rule of the
// Summary's, the tray's, the tables' or Versions' next steps, and tests/pages/cta_b.mjs must catch it.
export function register({ edit }) {
  const R = "results/results.js", V = "versions/versions.js";
  return [
    { name: "runs not completed no longer lead to Run accounting", only: "cta-b-summary-runs", expect: 'the primary is \\"Open run accounting\\"',
      apply: (r) => edit(r, R, (s) => s.replace("const order = open ? [acc, fams, fam]", "const order = false ? [acc, fams, fam]")) },
    { name: "the reason line goes unsaid", only: "cta-b-summary-runs", expect: "the reason line names the counts",
      apply: (r) => edit(r, R, (s) => s.replace("const why = open && !tray ?", "const why = false ?")) },
    { name: "the bar moves away from the summary list", only: "cta-b-summary-runs", expect: "the bar sits directly under the summary list",
      apply: (r) => edit(r, "results/index.html", (s) => s.replace('    <div id="detail-next"></div>\n', "").replace('    <div id="runs"></div>\n', '    <div id="runs"></div>\n    <div id="detail-next"></div>\n')) },
    { name: "changed wording: the compare step", only: "cta-b-summary-compare", expect: 'the primary is \\"Compare its families\\"',
      apply: (r) => edit(r, R, (s) => s.replace('{ text: "Compare its families", href', '{ text: "Compare families", href')) },
    { name: "Open in Versions without a study or supersedes", only: "cta-b-summary-compare", expect: "the secondary steps are",
      apply: (r) => edit(r, R, (s) => s.replace("e.study || e.supersedes ? versions : null", "versions")) },
    { name: "a second primary: the tray does not demote the Summary's", only: "cta-b-summary-compare", expect: "at most one primary in main",
      apply: (r) => edit(r, R, (s) => s.replace("tray ? { secondary: steps }", "false ? { secondary: steps }")) },
    { name: "the family name is a plain link again", only: "cta-b-summary-compare", expect: "family names are row actions",
      apply: (r) => edit(r, R, (s) => s.replace('rowAction(label, viewHref("ensemble", state.manUrl, c.config_id))', 'el("a", { href: viewHref("ensemble", state.manUrl, c.config_id), text: label })')) },
    { name: "the run id is a plain link again", only: "cta-b-summary-compare", expect: "run ids are row actions",
      apply: (r) => edit(r, R, (s) => s.replace("rowAction(r.run_id, `../run/", "((t, h, l) => el(\"a\", { href: h, text: t, \"aria-label\": l }))(r.run_id, `../run/")) },
    { name: "a removed duplicate link restored: All experiments in", only: "cta-b-incomplete", expect: "every link in the Summary is a step or a row action",
      apply: (r) => edit(r, "results/index.html", (s) => s.replace('    <h2 id="detail-h"', '    <p><a href="#">All experiments in this folder</a></p>\n    <h2 id="detail-h"')) },
    { name: "a dead Compare with one family", only: "cta-b-summary-one", expect: "the secondary steps are",
      apply: (r) => edit(r, R, (s) => s.replace('m.configs.length > 1 ? { text: "Compare its families"', 'm.configs.length > 0 ? { text: "Compare its families"')) },
    { name: "Open in Versions dropped for an experiment with a study", only: "cta-b-summary-study", expect: "the secondary steps are",
      apply: (r) => edit(r, R, (s) => s.replace("e.study || e.supersedes ? versions : null", "null")) },
    { name: "an unfinished experiment offers a step forward", only: "cta-b-incomplete", expect: "the secondary steps are",
      apply: (r) => edit(r, R, (s) => s.replace("secondary: [e.study ? versions : null] });", "secondary: [versions] });")) },
    { name: "changed wording: the way back", only: "cta-b-withheld", expect: 'the primary is \\"Back to all experiments\\"',
      apply: (r) => edit(r, R, (s) => s.replace('text: "Back to all experiments"', 'text: "Back to the list"')) },
    { name: "the cap's step is a link in the sentence again", only: "cta-b-cap", expect: "the cap's step is a secondary",
      apply: (r) => edit(r, R, (s) => s.replace('el("a", { class: "cta secondary", href: viewHref("accounting", state.manUrl), "data-step": "all-runs"', 'el("a", { href: viewHref("accounting", state.manUrl), "data-step": "all-runs"')) },
    { name: "Versions opens a head that is not the latest shown first", only: "cta-b-versions", expect: "goes to its target",
      apply: (r) => edit(r, V, (s) => s.replace('String(e.started ?? "") > String(a.started ?? "")', 'String(e.started ?? "") >= String(a.started ?? "")')) },
    { name: "a Versions name is a plain link again", only: "cta-b-versions", expect: "experiment names are row actions",
      apply: (r) => edit(r, V, (s) => s.replace("rowAction(e.name, resultsHref(state.root.id, e.rel))", 'el("a", { href: resultsHref(state.root.id, e.rel), text: e.name })')) },
    { name: "the supersedes link dressed as a row action", only: "cta-b-versions", expect: "supersedes link stays a plain link",
      apply: (r) => edit(r, V, (s) => s.replace('el("a", { href: `#v-${expId(prev)}`', 'el("a", { class: "row-action", href: `#v-${expId(prev)}`')) },
    { name: "a results-list name is a plain link again", only: "cta-b-list", expect: "experiment names are row actions",
      apply: (r) => edit(r, R, (s) => s.replace("rowAction(e.name, `#${new URLSearchParams({ root: state.root.id, exp: e.rel })}`)", 'el("a", { href: `#${new URLSearchParams({ root: state.root.id, exp: e.rel })}`, text: e.name })')) },
  ];
}
