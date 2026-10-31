// Mutations for round 2, lane L4: each restores one defect UX-245, UX-246 or UX-247 named, and the e2e harness must
// catch it (pages/r2_l4.mjs).
export function register({ edit }) {
  return [
    { name: "shortened labels collide again", only: "r2-l4-families", expect: "row labels within each chart stay distinct after fitting",
      apply: (r) => edit(r, "lib/charts.js", (s) => s
        .replace("`${head.slice(0, k)}…${head.slice(-k)}`", "`${head.slice(0, 2 * k)}…`")
        .replace("const clashes = () => shown.map((s, i) => i).filter(", "const clashes = () => [].filter(")) },
    { name: "families are numbered again", only: "r2-l4-families", expect: "families read 'the only setting', with no number",
      apply: (r) => edit(r, "families/families.js", (s) => s.replace("f.label = several ? `${f.name}: ${twin ? labels.get(i) : plain(i)}`", "f.label = several ? `${f.name}: ${labels.get(i)}`")) },
    { name: "the legend draws squares for every mark", only: "r2-l4-market", expect: "the legend draws each mark's own shape",
      apply: (r) => edit(r, "replay/market.js", (s) => s.replace('mark === "ask" ? "rect" : "circle"', '"rect"')) },
  ];
}
