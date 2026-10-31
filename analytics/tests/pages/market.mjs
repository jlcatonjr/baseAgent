// Market view (metaplan P6, lane L-E): the replay and one-run pages on the plain-ZI CDA fixture
// (fixtures/cda-market, made by fixtures_gen/market.py). Checks the CE line and band, that every trade is drawn, the
// period wording, and the table twins against the fixture's own files.
export function register({ check, tooltipWorks, ROOT, fs, path }) {
  const DIR = "fixtures/cda-market";
  const man = JSON.parse(fs.readFileSync(path.join(ROOT, DIR, "manifest.json"), "utf8"));
  const traceOf = (r) => JSON.parse(fs.readFileSync(path.join(ROOT, DIR, r.files.trace.path), "utf8"));
  const tradesOf = (r) => traceOf(r).events.filter((e) => e.kind === "trade").length;
  const quotesOf = (r) => traceOf(r).events.filter((e) => e.kind === "quote").length;
  const first = man.runs.find((r) => r.config_index === 0);
  const ce = first.reference.ce_price;

  async function marketChecks(page, name, run, { wantRef = true } = {}) {
    const ceLine = await page.$$eval('#market-price-chart path[data-line="CE price"]', (ps) => ps.filter((p) => (p.getAttribute("d") ?? "").length > 2).length);
    check(name, "CE line drawn on the price chart", !wantRef || ceLine === 1, `${ceLine}`);
    const ceRule = await page.locator("#market-events-chart line.ce-line").count();
    check(name, "CE line drawn on the quotes and trades chart", !wantRef || ceRule === 1, `${ceRule}`);
    check(name, "competitive interval drawn", (await page.locator("#market-events-chart rect.ce-band").count()) === 1);
    const trades = await page.locator("#market-events-chart circle.trade").count();
    check(name, "every trade is drawn", trades === tradesOf(run) && trades > 0, `${trades} vs ${tradesOf(run)}`);
    const quotes = await page.locator("#market-events-chart .quote").count();
    // the side of a quote is a shape as well as a colour (WCAG 1.4.1)
    const asks = await page.locator("#market-events-chart .quote.ask").count();
    check(name, "asks and bids differ in shape, not colour alone", asks === 0 || (await page.locator("#market-events-chart rect.quote.ask").count()) === asks);
    check(name, "every quote is drawn", quotes === quotesOf(run), `${quotes} vs ${quotesOf(run)}`);
    const twins = await page.$$eval("#market details.twin", (ds) => ds.map((d) => [d.querySelector("summary").textContent, d.querySelectorAll("tbody tr").length]));
    check(name, "market table twins: prices, trades, quotes, book", twins.length === 4, JSON.stringify(twins.map((t) => t[0])));
    const tradeTwin = twins.find((t) => t[0].startsWith("Table: trades"));
    check(name, "the trades twin lists every trade", tradeTwin && tradeTwin[1] === tradesOf(run), JSON.stringify(tradeTwin));
    const ceCells = await page.$$eval("#market-price-twins tbody tr", (rs) => rs.map((r) => r.children[3].textContent));
    check(name, `the price twin shows the fixture's CE price (${ce})`, ceCells.length > 0 && ceCells.every((c) => c === String(ce)), JSON.stringify(ceCells));
    check(name, "the caption says where the reference values come from", (await page.textContent("#market")).includes(wantRef === "trace" ? "the trace's metadata" : "the run record"));
  }

  return {
    pages: {
      "market-replay": { url: `replay/index.html?manifest=../${DIR}/manifest.json` },
      "market-replay-file": { url: `replay/index.html?trace=../${DIR}/runs/r1/trace.json` },
      "market-run": { url: `run/index.html?manifest=../${DIR}/manifest.json&run=${first.run_id}` },
    },
    tests: {
      async "market-replay"(page) {
        check("market-replay", "no grid for a market", (await page.locator("#grids canvas").count()) === 0);
        check("market-replay", "the slider is labelled Period", (await page.textContent("#tick-word")) === "Period");
        await marketChecks(page, "market-replay", first);
        const before = await page.textContent("#tick-label");
        check("market-replay", "opens on the whole run (nothing faded)", (await page.$$eval("#market-events-chart circle.trade", (cs) => cs.filter((c) => c.getAttribute("opacity") !== "1").length)) === 0);
        await page.click("#back");
        const after = await page.textContent("#tick-label");
        check("market-replay", "Step back moves the period", after !== before && after.startsWith("Period"), after);
        const faded = await page.$$eval("#market-events-chart circle.trade", (cs) => cs.filter((c) => c.getAttribute("opacity") !== "1").length);
        check("market-replay", "trades after the current period are faded", faded > 0, `${faded}`);
        const runs0 = man.runs.filter((r) => r.config_index === 0);
        const opts = await page.$$eval("#mrun option", (os) => os.map((o) => o.value));
        check("market-replay", "one market per traced seed in the selector", opts.length === runs0.length, `${opts.length}`);
        await page.selectOption("#mrun", opts[1]);
        await page.waitForTimeout(200);
        const n = await page.locator("#market-events-chart circle.trade").count();
        check("market-replay", "choosing another seed draws its trades", n === tradesOf(runs0[1]), `${n} vs ${tradesOf(runs0[1])}`);
        await tooltipWorks("market-replay", page, "#market-events-chart circle.trade");
      },
      async "market-replay-file"(page) {
        check("market-replay-file", "warns that a lone trace has no run record", (await page.textContent("#notices")).includes("no run record"));
        await marketChecks(page, "market-replay-file", man.runs.find((r) => r.run_id === "r1"), { wantRef: "trace" });
      },
      async "market-run"(page) {
        check("market-run", "the market panel is shown", await page.isVisible("#market-panel"));
        check("market-run", "samples are described as end of period", (await page.textContent("#series-cap")).includes("end of each period"));
        await marketChecks(page, "market-run", first);
        await tooltipWorks("market-run", page, "#market-events-chart circle.trade");
      },
    },
  };
}
