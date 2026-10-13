// v15.mjs — Experiment 1's v15 market (docs/specs/cda-v15.spec.md), natively in JavaScript (plan item T4-7).
//
// `run(world, arm, Q, seed, gridStep)` returns the run's event stream (spec §8) with `start.code` null, event for
// event the stream of the Python reference `baseagent.markets.cda.v15.run` (CDAMarketModel, institution
// "kevin_cda": `_period_kevin` and `_observed_step`). `streamText` / `hashes` give the canonical text and the two
// hashes of conformance/PROTOCOL.md.
//
// Authority (POLA). The run function is the authority root: it holds the market, the model stream and every
// trader's record. Each trader is endowed with exactly three capabilities: `market` (post its own quote, read best
// prices, read its own fill), `rng` (its own substream) and, for ZIP and GD, `feed` (public shout events). Nothing
// else is reachable from a trader or its strategy. The event recorder is model-side observation only.

import { createHash } from "node:crypto";
import { maybeHarden } from "../core/harden.mjs";
import { makeMarket, marketHandle, shoutFeed } from "./market.mjs";
import { makeRandom, substreamSeed } from "./mt19937.mjs";
import { encode, pyFloat, rawJSON } from "./pyjson.mjs";
import { gridMenu, makeGD, makeTake, makeZI, makeZIP, ZIP_PARAM_KEYS } from "./strategies.mjs";

export const PERIODS = 5;
export const TURNS = 20;
export const QUIESCENCE = 8;
export const GRID_LOW = 10;
export const INITIAL_WEALTH = 100;

export const WORLDS = maybeHarden({
  symmetric: [
    [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
    [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108],
  ],
  steep: [
    [110, 95, 80, 65, 50, 47, 44, 41, 38, 35, 32, 29, 26, 23, 20],
    [10, 25, 40, 55, 70, 73, 76, 79, 82, 85, 88, 91, 94, 97, 100],
  ],
  lopsided: [
    [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
    [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38],
  ],
});

export const ZIP_PUBLISHED = maybeHarden({
  beta_lo: 0.1, beta_hi: 0.5, gamma_lo: 0.0, gamma_hi: 0.1, m_lo: 0.05, m_hi: 0.35, cr: 0.05, ca: 0.05,
});
export const ZIP_TUNED = maybeHarden({
  beta_lo: 0.09931934366455454, beta_hi: 0.15430917194595967, gamma_lo: 0.09410636327257658,
  gamma_hi: 0.1420406940239633, m_lo: 0.025620849224528078, m_hi: 0.11793171767758118,
  cr: 0.03461330719729248, ca: 4.2764120994758725,
});

/** The control arms as resolved in the record's start events (spec §2). */
export const ARMS = maybeHarden({
  "ZI-C": { policy: "zi", unconstrained: false },
  "ZI-U": { policy: "zi", unconstrained: true },
  TAKE: { policy: "take", unconstrained: false },
  ZIP: { policy: "zip", unconstrained: false, zip_params: ZIP_PUBLISHED, zip_learning: "latent" },
  "ZIP-posted": { policy: "zip", unconstrained: false, zip_params: ZIP_PUBLISHED, zip_learning: "posted" },
  "ZIP-tuned": { policy: "zip", unconstrained: false, zip_params: ZIP_TUNED, zip_learning: "latent" },
  GD: { policy: "gd", unconstrained: false },
});

function makeStrategy(spec) {
  switch (spec.policy) {
    case "zi":
      return makeZI(spec.unconstrained);
    case "take":
      return makeTake();
    case "zip":
      return makeZIP(spec.zip_params, spec.zip_learning);
    case "gd":
      return makeGD();
    default:
      throw new Error(`unknown policy ${spec.policy}`);
  }
}

/** The resolved arm as the start event records it, with ZIP's eight parameters as Python floats. */
function armRecord(label) {
  const spec = ARMS[label];
  const rec = { label, policy: spec.policy, unconstrained: spec.unconstrained };
  if (spec.zip_params) {
    rec.zip_params = {};
    for (const k of ZIP_PARAM_KEYS) rec.zip_params[k] = pyFloat(spec.zip_params[k]);
    rec.zip_learning = spec.zip_learning;
  }
  return rec;
}

/**
 * One v15 run. `seed` is a decimal string or a safe integer; `Q` is null or an integer. Returns the event list
 * (plain objects; floats wrapped by pyFloat; `start.code` null).
 */
export function run(world, arm, Q, seed, gridStep = 5) {
  if (!Object.hasOwn(WORLDS, world)) throw new Error(`unknown world ${world}`);
  if (!Object.hasOwn(ARMS, arm)) throw new Error(`unknown arm ${arm}`);
  const seedBig = BigInt(seed);
  const seedText = seedBig.toString();
  const [values, costs] = WORLDS[world];
  const cMin = Math.min(...costs);
  const vMax = Math.max(...values);
  const spec = ARMS[arm];

  const events = [];
  const emit = (k, fields) => {
    events.push({ e: events.length, k, ...fields });
  };

  // -- construction (CDAMarketModel.__init__ / _make_trader): ids 0-14 buyers, 15-29 sellers; no model draws.
  const modelRng = makeRandom(seedBig);
  const market = makeMarket();
  const roles = values.map((v) => ["buyer", v]).concat(costs.map((c) => ["seller", c]));
  const agents = roles.map(([role, valuation], aid) => {
    const strategy = makeStrategy(spec);
    const legal = strategy.unconstrained ? [cMin, vMax] : role === "buyer" ? [cMin, valuation] : [valuation, vMax];
    const menu = Object.freeze(gridMenu(legal[0], legal[1], GRID_LOW, gridStep));
    if (!menu.length) throw new Error(`trader ${aid}: empty price menu`);
    const caps = {
      market: marketHandle(market, aid, role === "buyer" ? "bid" : "ask"),
      rng: makeRandom(substreamSeed(seedText, aid)),
    };
    if (strategy.needsFeed) caps.feed = shoutFeed(market);
    // The trader record: private state (role, valuation, legal range, menu), per-period state, its endowment.
    const trader = { aid, role, valuation, legal: Object.freeze(legal), menu, active: true, surplus: 0, strategy,
      caps: maybeHarden(caps) };
    return trader;
  });
  // strategy.bind after every trader exists, in id order (ZIP's initial draws; feed subscription order).
  // The reference binds inside _make_trader, also in id order, and no trader draws from another's stream.
  for (const a of agents) a.strategy.bind(a);
  const wealth = agents.map(() => INITIAL_WEALTH);

  emit("start", {
    world, arm: armRecord(arm), Q, seed: Number.isSafeInteger(Number(seedText)) ? Number(seedText) : seedBig,
    periods: PERIODS, grid_step: gridStep, descending: false, code: null,
  });

  const settle = (a, price) => {
    a.surplus = a.role === "buyer" ? a.valuation - price : price - a.valuation;
    a.active = false;
  };

  let oid = 0;

  // One trader's slot (CDAMarketModel._observed_step + CDATrader.step).
  function observedStep(a, p, t, slot) {
    if (!a.active) return;
    const fill = market.fillFor(a.aid);
    if (fill !== null) {
      settle(a, fill);
      emit("book", { p, t, s: slot, a: a.aid, price: fill, when: "turn" });
      return;
    }
    oid += 1;
    const ctx = { oid, p, t, s: slot, a: a.aid, bk: market.nativeBook(), n: market.nTransactions() };
    const snap = a.strategy.snapshot();
    if (snap !== null) ctx.st = snap;
    const side = a.role === "buyer" ? "bid" : "ask";
    const samePre = market.standingQid(side);
    const q0 = market.nQuotes();
    const price = a.strategy.quote(a);
    if (price === null || price === undefined) {
      emit("opp", { ...ctx, d: null, who: "rule", r: null, q: null, o: null });
      return;
    }
    const result = a.caps.market.post(price);
    if (result !== null) settle(a, result);
    const q = market.quote(q0);
    const out = { d: q.price, who: "rule", r: null, q: q.qid };
    if (q.status === "crossed") {
      const tr = market.lastTrade();
      out.o = "trade";
      out.tr = { tid: tr.tid, sq: tr.standing_qid, cl: samePre, buyer: tr.buyer, seller: tr.seller, price: tr.price,
        booked_now: a.aid };
    } else if (q.status === "standing") {
      out.o = "stand";
      out.x = samePre;
    } else {
      out.o = "ignore";
    }
    emit("opp", { ...ctx, ...out });
  }

  for (let p = 0; p < PERIODS; p++) {
    emit("pstart", { p });
    // _period_kevin
    market.resetPeriod();
    for (const a of agents) {
      a.active = true;
      a.surplus = 0;
    }
    let stale = 0;
    let ticks = 0;
    let stop = "turn_limit";
    for (let t = 0; t < TURNS; t++) {
      const before = market.nTransactions();
      const order = modelRng.shuffle(agents.slice());
      emit("turn", { p, t, order: order.map((a) => a.aid) });
      let hitCap = false;
      for (let slot = 0; slot < order.length; slot++) {
        observedStep(order[slot], p, t, slot);
        if (Q !== null && market.nTransactions() >= Q) {
          hitCap = true;
          break;
        }
      }
      ticks += 1;
      if (hitCap) {
        stop = "capacity";
        break;
      }
      if (market.nTransactions() === before) {
        stale += 1;
        if (stale >= QUIESCENCE && market.bookEmpty()) {
          stop = "quiet";
          break;
        }
      } else {
        stale = 0;
      }
    }
    const pre = market.nativeBook();
    const expired = market.expireStanding(true);
    for (const a of agents) {
      const f = market.fillFor(a.aid);
      if (f !== null && a.active) {
        settle(a, f);
        emit("book", { p, t: null, s: null, a: a.aid, price: f, when: "end" });
      }
    }
    emit("pend", { p, stop, ticks, bk: pre, expired, trades: market.nTransactions() });
    for (const a of agents) wealth[a.aid] += a.surplus;
  }
  emit("end", { wealth: wealth.slice() });
  return events;
}

/**
 * The run's canonical text split around `start.code`: [prefix, suffix], so that prefix + codeText + suffix is the
 * stream encoded with `start.code` = codeText (spec §8).
 */
export function streamParts(events) {
  const MARK = "\u0000CODE\u0000"; // never produced by the encoder (it escapes NUL)
  const ev0 = { ...events[0], code: rawJSON(MARK) };
  const text = encode([ev0, ...events.slice(1)]);
  const i = text.indexOf(MARK);
  return [text.slice(0, i), text.slice(i + MARK.length)];
}

/** {canonical, recorded, n}: SHA-256 hex with start.code null and with the recorded identity text (PROTOCOL.md). */
export function hashes(events, recordedCodeText) {
  const [pre, post] = streamParts(events);
  const h = (code) => createHash("sha256").update(pre + code + post, "utf8").digest("hex");
  return { canonical: h("null"), recorded: h(recordedCodeText), n: events.length };
}
