// e2e checks for a declared clock over tables that start late or skip a tick (fixtures/xaxis-clock-late; plan
// tmp/by-week/2026-W45/clock-gap-a-late-start-2026-11-04.plan.md). Seed 2's first row is t = 5 (4 samples before it) and
// seed 3 skips t = 9 (1 sample); seed 1 misses nothing. mutations.d/clock_late.mjs proves the caption's checks.
export function register({ check }) {
  const LATE = "../fixtures/xaxis-clock-late/manifest.json", CUM = "cumulative trades", cumQ = encodeURIComponent(CUM);
  const HOLE = (where) => `1 missing sample${where} adds nothing to ${CUM}: the total leaves out whatever happened at that tick.`;
  const run = (r) => `run/index.html?manifest=${LATE}&run=${r}&x=${cumQ}`;
  return {
    pages: {
      "clock-late": { url: `ensemble/index.html?manifest=${LATE}&reporter=price&x=${cumQ}` },
      "clock-late-run-none": { url: run("r1") },
      "clock-late-run-start": { url: run("r2") },
      "clock-late-run-skip": { url: run("r3") },
    },
    tests: {
      async "clock-late"(page) {
        const P = "clock-late";
        const cap = await page.textContent("#traj-cap");
        check(P, "over the family, the caption says who starts late, what that does to the band, and the skipped tick", cap.includes(`1 of 3 runs starts late, the latest at t = 5, so ${CUM} counts only from there.`) &&
          cap.includes("So at a given total that run may be at later ticks than the others, in the median and band too.") && cap.includes(HOLE(", in 1 of the 3 runs,")), cap);
        const rows = await page.$$eval("#traj-twin tbody tr", (rs) => rs.length);
        check(P, "the band is still drawn over the range every run reaches", rows > 0 && cap.includes("the range every run reaches"), `${rows} rows; ${cap}`);
      },
      async "clock-late-run-none"(page) {
        const cap = await page.textContent("#series-cap");
        check("clock-late-run-none", "a run that misses nothing has no note", !cap.includes("missing sample") && !cap.includes("start at"), cap);
      },
      async "clock-late-run-start"(page) {
        const cap = await page.textContent("#series-cap");
        check("clock-late-run-start", "a run whose first row is t = 5 says it counts only from there, not that samples are missing", cap.includes(`This run's samples start at t = 5, so ${CUM} counts only from there.`) && !cap.includes("missing sample"), cap);
      },
      async "clock-late-run-skip"(page) {
        const cap = await page.textContent("#series-cap");
        check("clock-late-run-skip", "a run that skips a tick counts it", cap.includes(HOLE("")), cap);
      },
    },
  };
}
