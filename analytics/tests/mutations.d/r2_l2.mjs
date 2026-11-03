// Mutations for round 2, lane L2 (replay): each restores one defect, and the e2e harness must catch it.
export function register({ edit }) {
  return [
    { name: "a run's replay gives no status in its intro (UX-240)", only: "r2-l2-market-status", expect: "the intro line gives the run's status",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace("frame by frame. Status: `, badge(one.status), \". \");", "frame by frame. `);")) },
    { name: "a run's replay shows no run notice (UX-240)", only: "r2-l2-run-status", expect: "the run's notice reads as on its run page",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace("  if (only) n.push(...runNotes(shown[0])", "  if (false) n.push(...runNotes(shown[0])")) },
    { name: "the no-trace text points above (UX-242)", only: "r2-l2-no-trace", expect: "the no-trace text says family and names the Family (setting) chooser",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace('"Choose another family in the Family (setting) chooser, or see"', '"Choose another family above, or see"')) },
    { name: "one family is offered another (UX-242)", only: "r2-l2-no-trace", expect: "with one family, the text offers no other family",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace("&& m.configs.length > 1;", ";")) },
  ];
}
