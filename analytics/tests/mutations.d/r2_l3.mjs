// Round 2, lane L3: each restores one defect UX-241 or UX-243 fixed; tests/pages/r2_l3.mjs must catch it.
export function register({ edit }) {
  return [
    { name: "the Summary heading is nameless", only: "r2-l3-summary-name", expect: "the focused heading names the open experiment",
      apply: (r) => edit(r, "results/results.js", (s) => s.replace('$("detail-h").replaceChildren(el("span", { class: "skip", text: `${e.name}: ` }), "Summary");', '$("detail-h").textContent = "Summary";')) },
    { name: "Versions swaps an unknown folder silently", only: "r2-l3-versions-unknown", expect: "Versions names an unknown folder in the address",
      apply: (r) => edit(r, "versions/versions.js", (s) => s.replace("substituted(want !== null && !byParam ?", "substituted(false ?")) },
  ];
}
