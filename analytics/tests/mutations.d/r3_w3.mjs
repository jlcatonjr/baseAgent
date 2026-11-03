// Mutations for round 2's W3 fixes: each restores one defect UX-253, 255, 261 or 263 named; pages/r3_w3.mjs must catch it.
export function register({ edit }) {
  return [
    { name: "any change clears the notice", only: "r3-notice-stays", expect: "a speed change leaves the notice",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace("if (NAMED.has(e.target?.id)) {", "if (true) {")) },
    { name: "an alert outlives the reader's recovery", only: "r3-alert-recovers", expect: "a good choice after an error clears the alert",
      apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('if (alert.isConnected) { alert.remove(); node.hidden = false; }', "")) },
    { name: "the run's replay is titled by its file", only: "r3-replay-title", expect: "the run's replay is titled by its run",
      apply: (r) => edit(r, "lib/context.js", (s) => s.replace("setTitle(run ? `run ${run}` : null,", "setTitle(null,")) },
    { name: "the CE price legend is dashes", only: "r3-market-legend", expect: "the CE price legend says it in words",
      apply: (r) => edit(r, "replay/market.js", (s) => s.replace('legend.append(el("span", {}, ce, "CE price (dashed line)"));', 'legend.append(el("span", { text: "- - - CE price" }));')) },
  ];
}
