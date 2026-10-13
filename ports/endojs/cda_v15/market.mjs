// market.mjs — the v15 order book with its quote-lifecycle mirror and public shout feed (spec §4, §5.1).
//
// Mirrors the Python reference: baseagent/markets/zi_traders.py `Market` (matching) and
// baseagent/markets/cda/market.py `ObservedMarket` (quote mirror, trades, public events, expiry).
//
// POLA. `makeMarket()` returns the model-side authority object (book, quotes, trades). Traders never hold it: the
// model mints, per trader, a `marketHandle` (post my own quote, read best bid/ask PRICES, read my own fill) and a
// `shoutFeed` (subscribe one listener to public events, which carry no identity and no valuation). Both are closures
// over the market, passed through `maybeHarden`.

import { maybeHarden } from "../core/harden.mjs";

export function makeMarket() {
  // Book: at most one standing bid and one standing ask, each {price, aid}.
  let bestBid = null;
  let bestAsk = null;
  let fills = new Map(); // aid -> execution price (this period)
  let transactions = []; // execution prices this period
  const quotes = []; // run-wide: {qid, aid, side, price, status}
  const trades = []; // run-wide: {tid, standing_qid, crossing_qid, buyer, seller, price}
  let bookQid = { bid: null, ask: null };
  const listeners = [];

  function publish(kind, qid, outcome, tradePrice = null) {
    const q = quotes[qid];
    const ev = Object.freeze({ kind, qid, side: q.side, price: q.price, outcome, tradePrice });
    for (const fn of listeners) fn(ev);
  }

  /** Mark standing quotes expired (bid, then ask); with clearBook also empty the book (spec §5 step 4). */
  function expireStanding(clearBook) {
    const expired = [];
    for (const side of ["bid", "ask"]) {
      const qid = bookQid[side];
      if (qid !== null) {
        quotes[qid].status = "expired";
        expired.push(qid);
      }
    }
    bookQid = { bid: null, ask: null };
    if (clearBook) {
      bestBid = null;
      bestAsk = null;
    }
    for (const qid of expired) publish("resolve", qid, "rejected");
    return expired;
  }

  function resetPeriod() {
    expireStanding(false);
    bestBid = null;
    bestAsk = null;
    fills = new Map();
    transactions = [];
  }

  /** Submit a quote for trader `aid` on `side`; returns the execution price, or null (spec §4, §5.1). */
  function submit(side, aid, price) {
    const preBid = bestBid;
    const preAsk = bestAsk;
    let res = null;
    let improved = false;
    // Market.submit_bid / submit_ask (zi_traders.py), unchanged matching.
    if (side === "bid") {
      if (bestAsk !== null && price >= bestAsk.price) {
        res = bestAsk.price;
        execute(aid, bestAsk.aid, res);
      } else if (bestBid === null || price > bestBid.price) {
        bestBid = { price, aid };
        improved = true;
      }
    } else if (bestBid !== null && price <= bestBid.price) {
      res = bestBid.price;
      execute(bestBid.aid, aid, res);
    } else if (bestAsk === null || price < bestAsk.price) {
      bestAsk = { price, aid };
      improved = true;
    }
    // ObservedMarket._observe
    const other = side === "bid" ? "ask" : "bid";
    const qid = quotes.length;
    const q = { qid, aid, side, price, status: null };
    quotes.push(q);
    if (res !== null) {
      const oppQid = bookQid[other];
      const sameQid = bookQid[side];
      const cpAid = (side === "bid" ? preAsk : preBid).aid;
      q.status = "crossed";
      if (oppQid !== null) quotes[oppQid].status = "taken";
      if (sameQid !== null) quotes[sameQid].status = "cleared";
      trades.push({
        tid: trades.length,
        standing_qid: oppQid,
        crossing_qid: qid,
        buyer: side === "bid" ? aid : cpAid,
        seller: side === "bid" ? cpAid : aid,
        price: res,
      });
      bookQid = { bid: null, ask: null };
      if (oppQid !== null) publish("resolve", oppQid, "accepted", res);
      if (sameQid !== null) publish("resolve", sameQid, "rejected");
      publish("shout", qid, "accepted", res);
      return res;
    }
    if (improved) {
      const sameQid = bookQid[side];
      q.status = "standing";
      bookQid[side] = qid;
      if (sameQid !== null) {
        quotes[sameQid].status = "displaced";
        publish("resolve", sameQid, "displaced");
      }
      publish("shout", qid, "standing");
    } else {
      q.status = "ignored";
      publish("shout", qid, "rejected");
    }
    return null;
  }

  function execute(buyerAid, sellerAid, price) {
    fills.set(buyerAid, price);
    fills.set(sellerAid, price);
    transactions.push(price);
    bestBid = null;
    bestAsk = null;
  }

  // Model-side authority object (never given to a trader).
  return maybeHarden({
    resetPeriod,
    expireStanding,
    submit,
    subscribe: (fn) => listeners.push(fn),
    fillFor: (aid) => (fills.has(aid) ? fills.get(aid) : null),
    nTransactions: () => transactions.length,
    bookEmpty: () => bestBid === null && bestAsk === null,
    standingQid: (side) => bookQid[side],
    nQuotes: () => quotes.length,
    quote: (qid) => quotes[qid],
    lastTrade: () => trades[trades.length - 1],
    /** [bid price, bid owner, ask price, ask owner] (nulls when a side is empty) — the v15 `bk`. */
    nativeBook: () => [
      bestBid ? bestBid.price : null,
      bestBid ? bestBid.aid : null,
      bestAsk ? bestAsk.price : null,
      bestAsk ? bestAsk.aid : null,
    ],
    bestBidPrice: () => (bestBid ? bestBid.price : null),
    bestAskPrice: () => (bestAsk ? bestAsk.price : null),
  });
}

/** The single market capability a trader holds: post its own quote, read best prices, read its own fill. */
export function marketHandle(market, aid, side) {
  return maybeHarden({
    post: (price) => market.submit(side, aid, price),
    bestBid: () => market.bestBidPrice(),
    bestAsk: () => market.bestAskPrice(),
    myFill: () => market.fillFor(aid),
  });
}

/** Public shout events, attenuated to one subscription. Events carry no identity and no valuation. */
export function shoutFeed(market) {
  let subscribed = false;
  return maybeHarden({
    subscribe(listener) {
      if (subscribed) throw new Error("this ShoutFeed grant already has a listener");
      subscribed = true;
      market.subscribe(listener);
    },
  });
}
