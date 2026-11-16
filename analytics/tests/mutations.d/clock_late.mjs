// Mutations for what a clock's caption says (gap A): each breaks one rule, and pages/clock_late.mjs must catch it.
export function register({ edit }) {
  const X = "lib/xaxis.js";
  return [
    { name: "a late start not said", only: "clock-late-run-start", expect: "says it counts only from there",
      apply: (r) => edit(r, X, (s) => s.replace("late: ts[0] > 1 ? ts[0] : null", "late: null")) },
    { name: "a run from t = 0 called late", only: "clock-late-run-none", expect: "a run that misses nothing has no note",
      apply: (r) => edit(r, X, (s) => s.replace("late: ts[0] > 1 ? ts[0] : null", "late: ts[0]")) },
    { name: "ticks before the first row called missing samples", only: "clock-late-run-start", expect: "not that samples are missing",
      apply: (r) => edit(r, X, (s) => s.replace("  let n = 0, last = ts[0];", "  let n = Math.max(0, (ts[0] ?? 0) - 1), last = ts[0];")) },
    { name: "a skipped tick not counted", only: "clock-late-run-skip", expect: "a run that skips a tick counts it",
      apply: (r) => edit(r, X, (s) => s.replace("    n += Math.max(0, ts[i] - last - 1);\n", "")) },
    { name: "the band's shift not said", only: "clock-late", expect: "what that does to the band",
      apply: (r) => edit(r, X, (s) => s.replace("    if (band && !one) out.push(", "    if (false) out.push(")) },
    { name: "One family leaves the band out of the note", only: "clock-late", expect: "what that does to the band",
      apply: (r) => edit(r, "ensemble/ensemble.js", (s) => s.replace("{ timeWord: U, band: noBand ? null : avg });", "{ timeWord: U, band: null });")) },
  ];
}
