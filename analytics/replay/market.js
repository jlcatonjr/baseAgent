// The market view (metaplan P6), shared by the replay and one-run pages: a run's prices by period against the
// competitive interval and CE price, its quotes and trades in order, and the book. Drawn from the run's trace (events
// kind "quote", "trade" and "book", with market fields) and its reference values; every chart has a table twin.
// Reference values come from the run record (contract C1 `reference`) when it has them, else from the trace's
// `metadata.reference`; the caption says which. Nothing here is computed beyond counting and averaging the events.
import { lineChart, marketScatter } from "../lib/charts.js";
import { cssVar, el, fmt, plural, tableTwin } from "../lib/ui.js";

const num = (v) => (typeof v === "number" && Number.isFinite(v) ? v : null);
const isObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);

// A declaration's portrayal says "market"; a lone trace is a market trace when it has priced quotes and trades.
export function isMarketPortrayal(rawManifest) {
  return isObj(rawManifest?.declaration?.portrayal) && rawManifest.declaration.portrayal.kind === "market";
}
export function isMarketTrace(tr) {
  const priced = (k) => tr.events.some((e) => e.kind === k && num(e.price) !== null);
  return priced("quote") && priced("trade");
}

// {ce_price, ce_quantity, lo, hi, source} or null.
export function referenceOf(runReference, rawTrace) {
  const pick = (o, source) => {
    if (!isObj(o)) return null;
    const band = Array.isArray(o.price_band) ? o.price_band.map(num) : [null, null];
    const r = { ce_price: num(o.ce_price), ce_quantity: num(o.ce_quantity), lo: band[0] ?? null, hi: band[1] ?? null,
      c_min: num(o.c_min), v_max: num(o.v_max), source };
    return r.ce_price === null && r.lo === null ? null : r;
  };
  return pick(runReference, "the run record") ?? pick(rawTrace?.metadata?.reference, "the trace's metadata");
}

// The trace's market events, in order: x counts quotes across the run; a trade sits at its crossing quote.
export function marketData(tr) {
  const evs = tr.events.filter((e) => ["quote", "trade", "book"].includes(e.kind))
    .map((e, i) => ({ e, i })).sort((a, b) => a.e.t - b.e.t || (num(a.e.seq) ?? 0) - (num(b.e.seq) ?? 0) || a.i - b.i).map((x) => x.e);
  const quotes = [], trades = [], books = [], periods = new Map();
  let x = 0;
  for (const e of evs) {
    if (!periods.has(e.t)) periods.set(e.t, { t: e.t, x0: null, x1: null });
    const p = periods.get(e.t);
    if (e.kind === "quote" && num(e.price) !== null) {
      x += 1;
      if (p.x0 === null) p.x0 = x;
      p.x1 = x;
      quotes.push({ x, t: e.t, turn: num(e.turn), price: e.price, side: e.side === "ask" ? "ask" : "bid", who: num(e.who),
        outcome: typeof e.outcome === "string" ? e.outcome : null, bid: num(e.bid), ask: num(e.ask) });
    } else if (e.kind === "trade" && num(e.price) !== null) {
      trades.push({ x, t: e.t, turn: num(e.turn), price: e.price, buyer: num(e.buyer), seller: num(e.seller) });
    } else if (e.kind === "book") {
      books.push({ t: e.t, bid: num(e.bid), ask: num(e.ask), depth_bid: num(e.depth_bid), depth_ask: num(e.depth_ask) });
    }
  }
  return { quotes, trades, books, periods: [...periods.values()].sort((a, b) => a.t - b.t) };
}

const fig = (id, caption) => {
  const chart = el("div", { class: "chart", id: `${id}-chart` });
  const twins = el("div", { id: `${id}-twins` });
  return { node: el("figure", { id }, chart, el("figcaption", { text: caption }), twins), chart, twins };
};

// A legend swatch: the mark's own shape, in its own colour and stroke, in a 12 px square.
const SVG = "http://www.w3.org/2000/svg";
function swatch(mark) {
  const svg = document.createElementNS(SVG, "svg");
  for (const [k, v] of Object.entries({ width: 12, height: 12, viewBox: "0 0 12 12", "aria-hidden": "true", class: "sw-mark" })) svg.setAttribute(k, v);
  svg.style.verticalAlign = "-1px";
  svg.style.marginRight = "4px";
  const shape = document.createElementNS(SVG, mark === "ask" ? "rect" : "circle");
  const attrs = mark === "ask" ? { x: 1.5, y: 1.5, width: 9, height: 9, fill: "none", stroke: cssVar("--series-2"), "stroke-width": 1.5 }
    : mark === "bid" ? { cx: 6, cy: 6, r: 4.5, fill: "none", stroke: cssVar("--series-1"), "stroke-width": 1.5 }
      : { cx: 6, cy: 6, r: 5, fill: cssVar("--series-3"), stroke: cssVar("--surface-1"), "stroke-width": 1 };
  for (const [k, v] of Object.entries(attrs)) shape.setAttribute(k, v);
  svg.append(shape);
  return svg;
}

// Draw the market of one run into `box`. `label` names the run; `upTo` fades the events after that period.
export function renderMarket(box, { label, trace, reference, upTo = null, file = "market" }) {
  const d = marketData(trace);
  const ref = reference ?? {};
  const refText = reference
    ? `The CE price${ref.ce_price !== null ? ` (${fmt(ref.ce_price)})` : ""} and the competitive interval` +
      `${ref.lo !== null ? ` (${fmt(ref.lo)} to ${fmt(ref.hi)})` : ""} are from ${reference.source}.`
    : "This run has no reference values, so no CE price or interval is drawn.";
  box.replaceChildren();
  // The legend draws each mark as the chart does (UX-247): a hollow circle for a bid, a hollow square for an ask, a
  // filled circle for a trade; the interval stays a band swatch.
  const legend = el("div", { class: "legend", "data-legend": "market" });
  for (const [mark, text] of [["bid", "bid (quote, hollow circle)"], ["ask", "ask (quote, hollow square)"], ["trade", "trade (filled circle)"]]) {
    legend.append(el("span", { "data-mark-kind": mark }, swatch(mark), text));
  }
  const bandSw = el("span", { class: "sw" });
  bandSw.style.background = cssVar("--band-strong");
  legend.append(el("span", {}, bandSw, "competitive interval"));
  // a dashed-line swatch, said in words (UX-261: "- - -" is read aloud as dashes)
  const ce = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  ce.setAttribute("width", "18"); ce.setAttribute("height", "10"); ce.setAttribute("aria-hidden", "true");
  const ln = document.createElementNS("http://www.w3.org/2000/svg", "line");
  for (const [k, v] of [["x1", 0], ["x2", 18], ["y1", 5], ["y2", 5], ["stroke", cssVar("--text-primary")], ["stroke-width", 1.5], ["stroke-dasharray", "4 3"]]) ln.setAttribute(k, v);
  ce.append(ln);
  legend.append(el("span", {}, ce, "CE price (dashed line)"));
  box.append(el("p", { class: "lede", text: `${label}: ${plural(d.quotes.length, "quote")} and ${plural(d.trades.length, "trade")} ` +
    `in ${plural(d.periods.length, "period")}. ${refText}` }), legend);

  if (!d.periods.length) {
    box.append(el("p", { class: "empty-state", text: "This trace has no market events to draw." }));
    return d;
  }
  // 1. prices by period
  const per = d.periods.map((p) => {
    const ps = d.trades.filter((t) => t.t === p.t).map((t) => t.price);
    return { t: p.t, n: ps.length, mean: ps.length ? ps.reduce((a, b) => a + b, 0) / ps.length : null };
  });
  const f1 = fig("market-price", "Mean trade price in each period (green dots, joined by a thin line), against the CE price (dashed) and the " +
    "competitive interval (band). A period with no trades has no mean price.");
  box.append(f1.node);
  const ts = per.map((p) => p.t);
  const t0 = Math.min(...ts), t1 = Math.max(...ts);
  const meanLine = { name: "mean trade price", t: ts, y: per.map((p) => p.mean), color: cssVar("--series-3"), width: 1, dots: true };
  const ceLine = { name: "CE price", t: [t0, t1], y: [ref.ce_price ?? null, ref.ce_price ?? null], color: cssVar("--text-primary"), width: 1.5, marks: false };
  const band = ref.lo !== null && ref.lo !== undefined ? [{ t: t0, lo: ref.lo, hi: ref.hi }, { t: t1, lo: ref.lo, hi: ref.hi }] : null;
  lineChart(f1.chart, { lines: [meanLine, ceLine], band, xLabel: "period", yLabel: "price", height: 220,
    tip: (l, i) => [l.name, `period ${l.t[i]}`, `price ${fmt(l.y[i])}`, `${per[i]?.n ?? 0} trades`] });
  f1.chart.querySelectorAll('path[data-line="CE price"]').forEach((p) => p.setAttribute("stroke-dasharray", "6 4"));
  f1.twins.append(tableTwin({ caption: "mean trade price by period", columns: ["period", "trades", "mean trade price", "CE price", "interval low", "interval high"],
    rows: per.map((p) => [p.t, p.n, p.mean, ref.ce_price ?? null, ref.lo ?? null, ref.hi ?? null]), numeric: [0, 1, 2, 3, 4, 5], filename: `${file}-prices.csv` }));

  // 2. quotes and trades
  const f2 = fig("market-events", "Every quote (hollow: bids as blue circles, asks as orange squares) and every trade (filled green), in the " +
    "order they were made; P marks each period's first quote. A trade is drawn at the quote that crossed." +
    (upTo !== null ? " Events after the current period are faded." : "") +
    (ref.c_min != null && ref.v_max != null ? ` Quotes come from the traders' price menus, which lie between ${fmt(ref.c_min)} (c_min) and ${fmt(ref.v_max)} ` +
      `(v_max) in ${reference.source}; the rows of quotes at those two prices are the market's bounds, not the chart cutting them off.` : ""));
  box.append(f2.node);
  marketScatter(f2.chart, { quotes: d.quotes, trades: d.trades.map((t) => ({ ...t, tip: ["trade", `period ${t.t}, turn ${fmt(t.turn)}`,
    `price ${fmt(t.price)}`, `buyer ${fmt(t.buyer)}, seller ${fmt(t.seller)}`] })), periods: d.periods, reference: ref, upTo });
  f2.twins.append(
    tableTwin({ caption: "trades", columns: ["period", "order", "turn", "price", "buyer", "seller"],
      rows: d.trades.map((t) => [t.t, t.x, t.turn, t.price, t.buyer, t.seller]), numeric: [0, 1, 2, 3, 4, 5], filename: `${file}-trades.csv` }),
    tableTwin({ caption: "quotes", columns: ["period", "order", "turn", "side", "price", "outcome", "best bid faced", "best ask faced"],
      rows: d.quotes.map((q) => [q.t, q.x, q.turn, q.side, q.price, q.outcome, q.bid, q.ask]), numeric: [0, 1, 2, 4, 6, 7], filename: `${file}-quotes.csv` }));

  // 3. the book
  if (d.quotes.some((q) => q.bid !== null || q.ask !== null) || d.books.length) {
    const f3 = fig("market-book", "The book each quote faced: the best standing bid (solid, labelled bid) and ask (dashed, " +
      "labelled ask), with a gap where a side was empty. This market's book holds at most one standing quote a side, so " +
      "its depth is 0 or 1 on each side; the table gives the book at each period's end, before expiry.");
    // Its own legend, in the quote chart's colours (UX-010); the ask line is also dashed and each line is labelled, so
    // the sides are told apart without colour.
    const bookLegend = el("div", { class: "legend", "data-legend": "book" });
    for (const [token, text] of [["--series-1", "best bid (solid)"], ["--series-2", "best ask (dashed)"]]) {
      const sw = el("span", { class: "sw" });
      sw.style.background = cssVar(token);
      bookLegend.append(el("span", {}, sw, text));
    }
    f3.node.prepend(bookLegend);
    box.append(f3.node);
    lineChart(f3.chart, { lines: [
      { name: "best bid", t: d.quotes.map((q) => q.x), y: d.quotes.map((q) => q.bid), color: cssVar("--series-1"), width: 1.5, label: "bid" },
      { name: "best ask", t: d.quotes.map((q) => q.x), y: d.quotes.map((q) => q.ask), color: cssVar("--series-2"), width: 1.5, label: "ask" }],
    xLabel: "quote order", yLabel: "price", height: 200, empty: "No quote faced a standing bid or ask." });
    f3.chart.querySelectorAll('path[data-line="best ask"]').forEach((p) => p.setAttribute("stroke-dasharray", "5 3"));
    if (d.books.length) f3.twins.append(tableTwin({ caption: "book at each period's end", columns: ["period", "best bid", "best ask", "bids standing", "asks standing"],
      rows: d.books.map((b) => [b.t, b.bid, b.ask, b.depth_bid, b.depth_ask]), numeric: [0, 1, 2, 3, 4], filename: `${file}-book.csv` }));
  }
  return d;
}
