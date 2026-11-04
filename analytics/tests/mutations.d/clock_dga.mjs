// Mutations for the DGA's transactions clock (gap C): pages/clock_dga.mjs must catch each.
export function register({ edit }) {
  const X = "lib/xaxis.js";
  return [
    { name: "the DGA's clock not offered", only: "clock-dga", expect: "the DGA's clock is offered",
      apply: (r) => edit(r, "lib/load.js", (s) => s.replace('cumulative: x.cumulative === true && x.level === "model"', "cumulative: false")) },
    { name: "the clock is the count, on the DGA", only: "clock-dga", expect: "the smallest run's total",
      apply: (r) => edit(r, X, (s) => s.replace("  return col.map((v) => (s += finite(v) ? v : 0));", "  return col.map((v) => (finite(v) ? v : 0));")) },
    { name: "Replay doesn't offer the DGA's clock", only: "clock-dga-replay", expect: "Replay offers the DGA's clock",
      apply: (r) => edit(r, "replay/replay.js", (s) => s.replace("const choices = m ? traceChoices(names, m.reporters, m.design.every, { timeWord: state.unit }) : names;", "const choices = names;")) },
    { name: "the no-grid hint fills one narrow cell", only: "clock-dga-replay", expect: "the hint spans the strip",
      apply: (r) => edit(r, "lib/theme.css", (s) => s.replace(".strip .hint { grid-column: 1 / -1; margin: 0; }", "")) },
  ];
}
