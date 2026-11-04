// Mutations for a declared clock in Trace replay (gap B): pages/clock_replay.mjs must catch each.
export function register({ edit }) {
  const X = "lib/xaxis.js", R = "replay/replay.js";
  return [
    { name: "Replay offers no clock", only: "clock-replay", expect: "Replay offers the declared clock",
      apply: (r) => edit(r, R, (s) => s.replace("const choices = m ? traceChoices(names, m.reporters, m.design.every, { timeWord: state.unit }) : names;", "const choices = names;")) },
    { name: "a lone trace offered a clock", only: "clock-replay-lone", expect: "a lone trace declares no clock",
      apply: (r) => edit(r, R, (s) => s.replace("const choices = m ? traceChoices(names, m.reporters, m.design.every, { timeWord: state.unit }) : names;", 'const choices = m ? traceChoices(names, m.reporters, m.design.every, { timeWord: state.unit }) : ["cumulative trades", ...names];')) },
    { name: "Replay reads the clock's count, not its total", only: "clock-replay", expect: "the table's x is seed 1's running total",
      apply: (r) => edit(r, X, (s) => s.replace("return col && tab.every === 1 ? runningTotal(col) : null;", "return col && tab.every === 1 ? col : null;")) },
    { name: "a run lacking the scalar gets a false zero", only: "clock-replay", expect: "a run lacking the scalar has no x",
      apply: (r) => edit(r, R, (s) => s.replace("const xCols = byTime ? [] : state.runs.map((r) => xColumn(r.tab, xName));", "const xCols = byTime ? [] : state.runs.map((r) => xColumn(r.tab, xName) ?? r.tab.rows.map(() => 0));")) },
    { name: "the caption silent on a run lacking the x", only: "clock-replay", expect: "the caption says which run lacks it",
      apply: (r) => edit(r, R, (s) => s.replace("(lacking.length ? ` ${lacking.join", "(false ? ` ${lacking.join")) },
    { name: "the caption silent on missing samples", only: "clock-replay", expect: "the caption counts the missing sample",
      apply: (r) => edit(r, R, (s) => s.replace('    (gaps ? ` ${gaps}` : "") +\n', "")) },
    { name: "a failed run's line unexplained", only: "clock-replay", expect: "why a failed run's line ends",
      apply: (r) => edit(r, R, (s) => s.replace('`Runs end at different ${unit}s when the model\'s stop condition holds.` : "") + stopped.join("")', '`Runs end at different ${unit}s when the model\'s stop condition holds.` : "")')) },
    { name: "a stop condition blamed always", only: "clock-replay", expect: "doesn't blame a stop condition",
      apply: (r) => edit(r, R, (s) => s.replace("(endsDiffer ? `Runs end", "(true ? `Runs end")) },
    { name: "no grid: no statuses", only: "clock-replay", expect: "each run's label and status still show",
      apply: (r) => edit(r, R, (s) => s.replace("if (state.runs.some((r) => r.status)) box.append(", "if (false) box.append(")) },
    { name: "no grid: the empty stage unexplained", only: "clock-replay", expect: "the empty stage says why",
      apply: (r) => edit(r, R, (s) => s.replace('box.append(el("p", { class: "hint", id: "no-grid", text: "These traces record no grid, so playback moves only the current-tick mark on the series chart." }));', 'box.append(el("p", { class: "hint", id: "no-grid", text: "" }));')) },
    { name: "sparse traces offered the clock", only: "clock-replay-sparse", expect: "listed as unavailable",
      apply: (r) => edit(r, X, (s) => s.replace("    if (every === 1) return { value, text: text(value, r.unit), clock };", "    if (every >= 1) return { value, text: text(value, r.unit), clock };")) },
    { name: "the table's x left as the raw scalar", only: "clock-replay", expect: "the table's x is seed 1's running total",
      apply: (r) => edit(r, R, (s) => s.replace("xCols[k]?.[i] ?? null, f.scalars[state.series]", "f.scalars[xName] ?? null, f.scalars[state.series]")) },
  ];
}
