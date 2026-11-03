// Mutations for the Average line (tmp/by-week/2026-W45/run-marks/, revision 5): each breaks one part of the median /
// mean choice, and the checks in pages/avg_line.mjs must catch it.
export function register({ edit }) {
  const E = "ensemble/ensemble.js", F = "families/families.js", EH = "ensemble/index.html", FH = "families/index.html";
  return [
    { name: "One family: no Average line dropdown", only: "avg-one-family", expect: "an Average line dropdown",
      apply: (r) => edit(r, EH, (s) => s.replace('<label>Average line<select id="avg"><option value="median">median</option><option value="mean">mean</option></select></label>', '<select id="avg" hidden><option value="median">median</option><option value="mean">mean</option></select>')) },
    { name: "One family: the mean drawn as the median", only: "avg-one-family", expect: "the mean: the thick line is the mean",
      apply: (r) => edit(r, E, (s) => s.replace('avgOf = (b) => (avg === "mean" ? b.mean : b["q0.5"]);', 'avgOf = (b) => b["q0.5"];')) },
    { name: "One family: the median drawn as the mean", only: "avg-one-family", expect: "by default the thick line is the median",
      apply: (r) => edit(r, E, (s) => s.replace('avgOf = (b) => (avg === "mean" ? b.mean : b["q0.5"]);', 'avgOf = (b) => b.mean;')) },
    { name: "One family: the tooltip still says median", only: "avg-one-family", expect: "the mean: the thick line is the mean",
      apply: (r) => edit(r, E, (s) => s.replace("`${avg} ${fmt(avgOf(b))}`, `${Math.round(p * 100)}th–", "`median ${fmt(avgOf(b))}`, `${Math.round(p * 100)}th–")) },
    { name: "One family: the caption still says median", only: "avg-one-family", expect: "the caption names the mean",
      apply: (r) => edit(r, E, (s) => s.replace("`Thick line: the ${avg} of the ${plural(N, ", "`Thick line: the median of the ${plural(N, ")) },
    { name: "One family: the caption doesn't say which runs the mean covers", only: "avg-one-family", expect: "and says which runs it covers",
      apply: (r) => edit(r, E, (s) => s.replace("censored runs included up to their cut-off; the means below", "the means below")) },
    { name: "One family: the choice is not kept in the address", only: "avg-one-family", expect: "the address keeps the mean",
      apply: (r) => edit(r, E, (s) => s.replace('avg: $("avg").value === "median" ? null : $("avg").value });', "avg: null });")) },
    { name: "One family: the address's choice is not read back", only: "avg-one-family", expect: "a reload keeps the mean",
      apply: (r) => edit(r, E, (s) => s.replace('  pick("avg", queryParam("avg"));\n', "")) },
    { name: "One family: the table has no mean", only: "avg-one-family", expect: "the table gives each sample's median and mean",
      apply: (r) => edit(r, E, (s) => s.replace('`q${1 - p}`, "mean"],', '`q${1 - p}`],').replace("b[`q${1 - p}`], b.mean]), numeric: [0, 1, 2, 3, 4, 5]", "b[`q${1 - p}`]]), numeric: [0, 1, 2, 3, 4]")) },
    { name: "Compare families: no Average line dropdown", only: "avg-compare", expect: "an Average line dropdown",
      apply: (r) => edit(r, FH, (s) => s.replace('<label>Average line<select id="avg"><option value="median">median</option><option value="mean">mean</option></select></label>', '<select id="avg" hidden><option value="median">median</option><option value="mean">mean</option></select>')) },
    { name: "Compare families: the mean drawn as the median", only: "avg-compare", expect: "the mean: each family's thick line is its mean",
      apply: (r) => edit(r, F, (s) => s.replace('avgOf = (b) => (avg === "mean" ? b.mean : b["q0.5"]);', 'avgOf = (b) => b["q0.5"];')) },
    { name: "Compare families: the caption still says median", only: "avg-compare", expect: "the caption names the mean",
      apply: (r) => edit(r, F, (s) => s.replace("`Each family's ${avg} ${rep} (thick line)", "`Each family's median ${rep} (thick line)")) },
    { name: "Compare families: the caption keeps saying the means use completed runs only", only: "avg-compare", expect: "says it includes censored runs",
      apply: (r) => edit(r, F, (s) => s.replace('(avg === "mean" ? "Bands and mean lines include', '(false ? "Bands and mean lines include')) },
    { name: "Compare families: the choice is not kept in the address", only: "avg-compare", expect: "the address keeps the mean",
      apply: (r) => edit(r, F, (s) => s.replace('  avg: $("avg").value === "median" ? null : $("avg").value });', "  avg: null });")) },
    { name: "Compare families: the table has no mean", only: "avg-compare", expect: "the table gives each family's median and mean",
      apply: (r) => edit(r, F, (s) => s.replace('"q0.1", "median", "q0.9", "mean"],', '"q0.1", "median", "q0.9"],').replace('b["q0.9"], b.mean])), numeric: [6, 7, 8, 9, 10, 11]', 'b["q0.9"]])), numeric: [6, 7, 8, 9, 10]')) },
  ];
}
