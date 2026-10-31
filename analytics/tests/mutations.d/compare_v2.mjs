// Mutations of the Analysis file page's v2 rendering (metaplan lane L-C, plan P3); see analytics/tests/mutations.mjs.
export function register({ edit }) {
  return [
    { name: "the panel draws one interval only", only: "compare-v2", expect: "every interval in the file is drawn",
      apply: (r) => edit(r, "compare/compare.js", (s) => s.replace("c.ivs.forEach((v, j) => {", "c.ivs.slice(0, 1).forEach((v, j) => {")) },
    { name: "the panel infers a level the file does not state", only: "compare-v2", expect: "carries the file's level",
      apply: (r) => edit(r, "compare/compare.js", (s) => s.replace('.attr("data-level", v.level === null ? "not stated" : v.level)', '.attr("data-level", v.level ?? 0.99)')) },
    { name: "two interval kinds share a line style", only: "compare-v2", expect: "its own line style",
      apply: (r) => edit(r, "compare/compare.js", (s) => s.replace('{ width: 1.5, dash: null, name: "thin line" }', '{ width: 4, dash: null, name: "thin line" }')) },
    { name: "a comparison's details are not shown", only: "compare-v2", expect: "a details table for each comparison",
      apply: (r) => edit(r, "compare/compare.js", (s) => s.replace("if (c.details) sec.append(", "if (false) sec.append(")) },
    { name: "a nested detail is flattened instead of shown as JSON", only: "compare-v2-levels", expect: "every field and value as written",
      apply: (r) => edit(r, "compare/compare.js", (s) => s.replace("JSON.stringify(v, null, 1) }))", "String(v) }))")) },
    { name: "the outside flag on every interval kind", only: "compare-v2", expect: "never flags an equivalence or a generic interval",
      apply: (r) => edit(r, "compare/compare.js", (s) => s.replace('const directional = (v) => typeof v.kind === "string" && v.kind.includes("directional");', "const directional = () => true;")) },
    { name: "the v2 panel invents a label", only: "compare-v2-levels", expect: "prints no label the file lacks",
      apply: (r) => edit(r, "compare/compare.js", (s) => s.replace('"no label in the file"}; estimate', '"“equivalent”"}; estimate')) },
  ];
}
