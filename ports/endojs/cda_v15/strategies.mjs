// strategies.mjs — the five non-LLM v15 strategies (spec §6): ZI-C, ZI-U, TAKE, ZIP, GD.
//
// Mirrors baseagent/markets/cda/strategies.py (itself a port of Experiment 1's ac_sim.py). Arithmetic is IEEE-754
// binary64 in the order the reference writes it (JavaScript never contracts a*b+c into a fused multiply-add), and
// every draw comes from the trader's own CPython-semantics substream (mt19937.mjs), in the reference's order.
//
// A strategy sees its trader's private state (valuation, legal range, menu) and the capabilities the model granted
// the trader: `market` (marketHandle), `rng` (its substream), and for ZIP and GD `feed` (shoutFeed). Learning state
// lives in the strategy's closure; the model reads it only through `snapshot()` (the v15 `st`, spec §6.3-6.4).

import { createHash } from "node:crypto";
import { maybeHarden } from "../core/harden.mjs";
import { pyFloat } from "./pyjson.mjs";

export const ZIP_PARAM_KEYS = Object.freeze(["beta_lo", "beta_hi", "gamma_lo", "gamma_hi", "m_lo", "m_hi", "cr", "ca"]);

/** Grid points `low + k*step` inside [lo, hi] (Kevin's grid_menu; spec §3). */
export function gridMenu(lo, hi, low, step) {
  const k0 = Math.ceil((lo - low) / step);
  const k1 = Math.floor((hi - low) / step);
  const out = [];
  for (let k = k0; k <= k1; k++) out.push(low + k * step);
  return out;
}

/** ZI (spec §6.1): a uniform menu index from the trader's substream. */
function ziQuote(trader) {
  const opts = trader.menu;
  return opts[trader.caps.rng.randint(0, opts.length - 1)];
}

export function makeZI(unconstrained) {
  return maybeHarden({
    name: unconstrained ? "ZI-U" : "ZI-C",
    unconstrained,
    needsFeed: false,
    bind() {},
    quote: ziQuote,
    snapshot: () => null,
  });
}

/** TAKE (spec §6.2): take a strictly profitable standing quote (no draw), else ZI. */
export function makeTake() {
  return maybeHarden({
    name: "TAKE",
    unconstrained: false,
    needsFeed: false,
    bind() {},
    quote(trader) {
      const m = trader.caps.market;
      const bb = m.bestBid();
      const ba = m.bestAsk();
      if (trader.role === "buyer" && ba !== null && ba < trader.valuation) return ba;
      if (trader.role === "seller" && bb !== null && bb > trader.valuation) return bb;
      return ziQuote(trader);
    },
    snapshot: () => null,
  });
}

/** ZIP (spec §6.3). `params` has the eight ZIP_PARAM_KEYS; `learning` is "latent" or "posted". */
export function makeZIP(params, learning) {
  for (const k of ZIP_PARAM_KEYS) if (typeof params[k] !== "number") throw new Error(`ZIP parameter ${k} missing`);
  if (learning !== "latent" && learning !== "posted") throw new Error("ZIP learning must be 'latent' or 'posted'");
  const pz = { ...params };
  let margin = null;
  let beta = null;
  let gamma = null;
  let prev = 0.0;

  const latent = (tr) => tr.valuation * (1.0 + margin);

  function posted(tr) {
    const [lo, hi] = tr.legal;
    const p = Math.min(Math.max(latent(tr), lo), hi);
    let best = null;
    let bestD = Infinity;
    for (const x of tr.menu) {
      const d = Math.abs(x - p);
      if (d < bestD) {
        // menu is ascending: a later equal distance never wins (ties to the lower price)
        bestD = d;
        best = x;
      }
    }
    return best;
  }

  const price = (tr) => (learning === "latent" ? latent(tr) : posted(tr));

  function alter(tr, target) {
    const p = price(tr);
    const change = (1.0 - gamma) * beta * (target - p) + gamma * prev;
    prev = change;
    const nw = (p + change) / tr.valuation - 1.0;
    if (tr.role === "buyer") {
      if (-1.0 <= nw && nw < 0.0) margin = nw;
    } else if (nw > 0.0) margin = nw;
  }

  function react(tr, accepted, side, q) {
    const cr = pz.cr;
    const ca = pz.ca;
    const rng = tr.caps.rng;
    const up = (x) => {
      const r1 = rng.random();
      const a = x * (1.0 + cr * r1);
      return a + ca * rng.random();
    };
    const down = (x) => {
      const r1 = rng.random();
      const a = x * (1.0 - cr * r1);
      return a - ca * rng.random();
    };
    const p = price(tr);
    const avail = tr.active && tr.caps.market.myFill() === null;
    if (tr.role === "seller") {
      if (accepted) {
        if (p <= q) alter(tr, up(q));
        else if (side === "bid" && avail && p >= q) alter(tr, down(q));
      } else if (side === "ask" && avail && p >= q) alter(tr, down(q));
    } else if (accepted) {
      if (p >= q) alter(tr, down(q));
      else if (side === "ask" && avail && p <= q) alter(tr, up(q));
    } else if (side === "bid" && avail && p <= q) alter(tr, up(q));
  }

  return maybeHarden({
    name: "ZIP",
    unconstrained: false,
    needsFeed: true,
    bind(tr) {
      const r = tr.caps.rng;
      const mg = pz.m_lo + (pz.m_hi - pz.m_lo) * r.random();
      beta = pz.beta_lo + (pz.beta_hi - pz.beta_lo) * r.random();
      gamma = pz.gamma_lo + (pz.gamma_hi - pz.gamma_lo) * r.random();
      prev = 0.0;
      margin = tr.role === "buyer" ? -mg : mg;
      tr.caps.feed.subscribe((ev) => {
        if (ev.kind !== "shout") return;
        if (ev.outcome === "accepted") react(tr, true, ev.side === "bid" ? "ask" : "bid", ev.tradePrice);
        else if (ev.outcome === "standing") react(tr, false, ev.side, ev.price);
      });
    },
    quote: posted,
    snapshot: () => ({ margin: pyFloat(margin), prev: pyFloat(prev) }),
  });
}

/** GD (spec §6.4): belief-weighted expected surplus over the menu, from the public message history. */
export function makeGD() {
  const MEMORY = 5;
  const msgs = [];
  const byQid = new Map();
  let tradesSoFar = 0;

  function window() {
    const lo = tradesSoFar - MEMORY;
    return msgs.filter((r) => r.episode >= lo && r.status !== "pending");
  }

  function belief(role, x, W) {
    let num = 0;
    let rej = 0;
    if (role === "seller") {
      for (const r of W) {
        if ((r.side === "ask" && r.status === "accepted" && r.price >= x) || (r.side === "bid" && r.price >= x)) num++;
        if (r.side === "ask" && r.status === "rejected" && r.price <= x) rej++;
      }
    } else {
      for (const r of W) {
        if ((r.side === "bid" && r.status === "accepted" && r.price <= x) || (r.side === "ask" && r.price <= x)) num++;
        if (r.side === "bid" && r.status === "rejected" && r.price >= x) rej++;
      }
    }
    const den = num + rej;
    return den ? num / den : 0.0;
  }

  return maybeHarden({
    name: "GD",
    unconstrained: false,
    needsFeed: true,
    bind(tr) {
      tr.caps.feed.subscribe((ev) => {
        if (ev.kind === "resolve") {
          const rec = byQid.get(ev.qid);
          if (rec !== undefined) rec.status = ev.outcome === "accepted" ? "accepted" : "rejected";
        } else if (ev.outcome === "standing") {
          const rec = { side: ev.side, price: ev.price, status: "pending", episode: tradesSoFar };
          msgs.push(rec);
          byQid.set(ev.qid, rec);
        } else if (ev.outcome === "accepted") {
          tradesSoFar += 1;
        }
      });
    },
    quote(tr) {
      const m = tr.caps.market;
      const opts = tr.menu;
      const bb = m.bestBid();
      const ba = m.bestAsk();
      const W = window();
      const v = tr.valuation;
      const nonEmpty = W.length > 0;
      let evs = [];
      for (const x of opts) {
        if (tr.role === "buyer") {
          if (ba !== null && x >= ba) evs.push([x, v - ba, "cross"]);
          else if (bb !== null && x <= bb) evs.push([x, 0.0, "ignored"]);
          else evs.push([x, nonEmpty ? (v - x) * belief("buyer", x, W) : null, "stand"]);
        } else if (bb !== null && x <= bb) evs.push([x, bb - v, "cross"]);
        else if (ba !== null && x >= ba) evs.push([x, 0.0, "ignored"]);
        else evs.push([x, nonEmpty ? (x - v) * belief("seller", x, W) : null, "stand"]);
      }
      if (!nonEmpty) {
        const crosses = evs.filter((e) => e[2] === "cross" && e[1] > 0);
        if (!crosses.length) return ziQuote(tr);
        evs = crosses;
      }
      const order = tr.role === "buyer" ? evs.slice().reverse() : evs;
      let best = null;
      for (const [x, ev] of order) {
        if (ev === null) continue;
        if (best === null || ev > best[1] + 1e-12) best = [x, ev];
      }
      return best[0];
    },
    snapshot() {
      const W = window();
      const fp = W.map((r) => `${r.side[0]}${r.price}${r.status[0]}${r.episode}`).join(",");
      return { window: W.length, fp: createHash("sha1").update(fp, "utf8").digest("hex").slice(0, 16) };
    },
  });
}
