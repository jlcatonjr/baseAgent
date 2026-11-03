// Mutations for the market view (metaplan P6, lane L-E): the e2e harness must catch each one.
export function register({ edit }) {
  return [
    { name: "CE line missing", only: "market-run", expect: "CE line drawn on the price chart",
      apply: (r) => edit(r, "replay/market.js", (s) => s.replace("lines: [meanLine, ceLine]", "lines: [meanLine]")) },
    { name: "a trade not drawn", only: "market-replay", expect: "every trade is drawn",
      apply: (r) => edit(r, "replay/market.js", (s) => s.replace("trades: d.trades.map(", "trades: d.trades.slice(1).map(")) },
  ];
}
