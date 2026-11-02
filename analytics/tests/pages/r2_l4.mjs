// e2e checks for round 2, lane L4 (tmp/by-week/2026-W44/round2/L4-charts-families-market.plan.md): chart row labels
// that stay distinct after fitting (UX-245), Compare families' setting wording (UX-246), and a market legend that
// draws the chart's own shapes (UX-247). mutations.d/r2_l4.mjs proves each check catches its defect.
export function register({ check }) {
  const fam = (dir) => `f=${encodeURIComponent(`../fixtures/results-versions/experiments/${dir}/manifest.json|263f4856f6743753`)}`;
  return {
    pages: {
      // Two experiments whose names share their start: "…-baseline" and "…-baseline-rerun", one family each.
      "r2-l4-families": { url: `families/index.html?${fam("20261030-000000-baseline")}&${fam("20261030-000000-baseline-rerun")}` },
      "r2-l4-market": { url: "run/index.html?manifest=../fixtures/cda-market/manifest.json&run=r1" },
    },
    tests: {
      async "r2-l4-families"(page) {
        const P = "r2-l4-families";
        // UX-245: in each chart, the shortened labels differ, and each starts as its full label does (never cut at the start).
        const charts = await page.$$eval("svg.dot-interval", (ss) => ss.map((s) => [...s.querySelectorAll("g.row")].map((g) => {
          const t = g.querySelector(".row-label"), b = t.getBoundingClientRect(), sb = s.getBoundingClientRect();
          return { text: t.textContent, full: (g.querySelector(":scope > circle")?.getAttribute("aria-label") ?? ""), left: b.left - sb.left };
        })).filter((rs) => rs.length > 1));
        const rows = charts.flat();
        // a leading timestamp counts as shortening (UX-258: it goes first)
        check(P, "chart row labels are shortened", rows.some((r) => r.text !== r.full), JSON.stringify(rows.map((r) => r.text)));
        check(P, "row labels within each chart stay distinct after fitting", charts.length > 0 && charts.every((rs) => new Set(rs.map((r) => r.text)).size === rs.length),
          JSON.stringify(charts.map((rs) => rs.map((r) => r.text))));
        check(P, "no row label is cut at its start", rows.length > 0 && rows.every((r) => r.left >= -1 && r.full.replace(/^\d{8}-\d{6}-/, "").startsWith(r.text.split("…")[0])),
          JSON.stringify(rows.map((r) => [r.text, r.full.slice(0, 40), Math.round(r.left)])));
        // UX-246: configLabels' wording: "the only setting" when nothing differs; no "setting N", "(setting N)" or "(N)".
        const names = await page.$$eval("#ref option", (os) => os.map((o) => o.textContent));
        check(P, "families read 'the only setting', with no number", names.length === 2 && names.every((n) => n.endsWith(": the only setting")) &&
          !names.some((n) => /setting \d|\(\d+\)/.test(n)), JSON.stringify(names));
      },
      async "r2-l4-market"(page) {
        const P = "r2-l4-market";
        // UX-247: the legend's swatch for each kind is the chart mark's own shape, hollow or filled as the mark is.
        const shapes = await page.evaluate(() => {
          const hollow = (e) => e && (e.getAttribute("fill") === "none");
          const out = {};
          for (const [k, sel] of [["bid", ".quote.bid"], ["ask", ".quote.ask"], ["trade", "circle.trade"]]) {
            const m = document.querySelector(`#market-events-chart ${sel}`);
            const s = document.querySelector(`[data-legend=market] [data-mark-kind=${k}] svg > *`);
            out[k] = { mark: m?.tagName ?? null, markHollow: hollow(m), swatch: s?.tagName ?? null, swatchHollow: hollow(s) };
          }
          return out;
        });
        check(P, "the legend draws each mark's own shape", Object.values(shapes).every((v) => v.mark && v.mark === v.swatch && v.markHollow === v.swatchHollow) &&
          shapes.bid.mark === "circle" && shapes.ask.mark === "rect" && shapes.bid.markHollow && shapes.ask.markHollow && !shapes.trade.markHollow, JSON.stringify(shapes));
        const size = await page.evaluate(() => ({ bid: +document.querySelector("#market-events-chart .quote.bid")?.getAttribute("r"),
          ask: +document.querySelector("#market-events-chart .quote.ask")?.getAttribute("width") }));
        check(P, "quote marks are large enough to read (bid r 3.5, ask 7 px)", size.bid >= 3.5 && size.ask >= 7, JSON.stringify(size));
      },
    },
  };
}
