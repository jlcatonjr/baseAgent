// wasm/demo/model-hosts.mjs — the Capability-Manager host for the wasm-component ABMs, with the
// MODEL POLICY (Schelling / Sugarscape / ZI / Axtell) and its LIVE PARAMETERS owned here (the authority
// root, doc 01 §3). The confined wasm guest is a generic ACTUATOR: it asks `model.ask()` for an
// action and executes it through its capabilities. `Model.ask` returns the action for the current
// agent per the model policy; the guest never sees the world or the backend.
//
// Action protocol (guest ⇄ host): "m X Y" move, "b P"/"a P" post bid/ask (int price), "d" die, "s" stay.
// Shared by the node driver and the in-browser viewer. Browser-safe (no node built-ins).
import { wasiImports } from "../harness/wasi-stub.mjs";
import { scoreDecision } from "./decision-accuracy.mjs";

export function mulberry32(s) {
  return () => { s |= 0; s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
function shuffle(a, r) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } }
const round = (v) => Math.round(v * 1e4) / 1e4;

// ================================================================================================
// DGA (two-good Sugarscape-with-exchange) pure economics — VERBATIM from ports/c/dga.c, itself
// VERBATIM from models/sugarscape_agents.py. RNG-free primitives, so both the live `dga()` host and
// the deterministic self-check (viz/check_dga_native.mjs constants) call the SAME code. An "agent"
// here is any object with { breed, m_sugar, m_spice, good_sugar, good_spice, gamma } as needed.
// Sugar is an integer stock; spice is a float stock (trade prices are irrational).
export const BREED_OPTIMIZER = 0, BREED_BASIC = 1;
// Cobb-Douglas welfare over the two goods, weighted by per-good metabolism (mirrors cobb_douglas_welfare).
export function cobbDouglasWelfare(sugar, spice, mSugar, mSpice) {
  const mt = mSugar + mSpice;
  const ws = mSugar ? sugar / mSugar : sugar;
  const wt = mSpice ? spice / mSpice : spice;
  if (ws <= 0 || wt <= 0) return 0;
  return Math.pow(ws, mSugar / mt) * Math.pow(wt, mSpice / mt);
}
// MRS of spice for sugar (agent_mrs): out of sugar → +inf (maximal buyer); out of spice → ~0 (seller).
export function agentMrs(a) {
  if (a.good_sugar <= 0) return Infinity;
  if (a.good_spice <= 0) return 1e-9;
  return (a.good_spice / a.m_spice) / (a.good_sugar / a.m_sugar);
}
// Optimizer reservation price for sugar — markup fixed 1.0 (decisions="rule"), floored at 1e-6.
export function reservationMrs(a) {
  const base = agentMrs(a);
  if (!Number.isFinite(base)) return base;
  const v = base * 1.0;
  return v > 1e-6 ? v : 1e-6;
}
// Direction indicator: reservation price for sugar in spice (higher ⇒ more eager to buy sugar).
// Basic: HOLDINGS-SENSITIVE (spice/sugar)/gamma — analogous to the Optimizer's MRS with the target
// ratio gamma in place of the metabolism ratio. It varies within the retrade loop, so Basic trades
// SELF-LIMIT at the target instead of running to depletion (fixes the whipsaw the old constant
// 1/gamma caused). Matches sugar_reservation() in models/sugarscape_agents.py / the endojs port.
export function sugarReservation(a) {
  if (a.breed === BREED_BASIC) {
    const s = a.good_sugar, t = a.good_spice;
    if (s <= 0) return Infinity;                 // out of sugar — maximal willingness to buy it
    if (t <= 0) return 1e-6;                      // out of spice — nothing to pay
    const g = a.gamma > 0 ? a.gamma : 1e-6;
    return (t / s) / g;
  }
  return reservationMrs(a);
}
// Per-breed satiation stop. Optimizer: none. Basic: refuse a unit that would cross its gamma target.
export function wouldCrossTarget(a, afterSugar, afterSpice) {
  if (a.breed !== BREED_BASIC) return false;
  if (afterSugar <= 0 || afterSpice <= 0) return true;   // undefined post-trade ratio
  if (a.good_sugar <= 0) return false;                   // was zero (ratio ≫ gamma) → helps
  const before = a.good_spice / a.good_sugar;
  const after = afterSpice / afterSugar;
  return (before - a.gamma) * (after - a.gamma) < 0.0;
}
// Bilateral exchange (Market._trade_pair): retrade one sugar unit at a time at the geometric-mean price
// until reservations cross, the mutual-benefit gate binds, holdings bind, or a breed's satiation fires.
// `sink(price)` records each unit price. Returns whether any unit traded. VERBATIM from trade_pair().
export function tradePair(a, b, maxUnits, sink) {
  let did = false;
  for (let u = 0; u < maxUnits; u++) {
    const ra = sugarReservation(a), rb = sugarReservation(b);
    if (!(ra > rb || rb > ra)) break;                    // equal → no gains
    const buyer = (ra > rb) ? a : b;
    const seller = (ra > rb) ? b : a;
    const vb = sugarReservation(buyer), vs = sugarReservation(seller);
    const price = Math.sqrt(vb * vs);                    // geometric mean (one scale)
    if (!(vs < price && price < vb)) break;              // mutual-benefit gate
    if (seller.good_sugar < 1 || buyer.good_spice < price) break;   // legality
    if (wouldCrossTarget(buyer, buyer.good_sugar + 1, buyer.good_spice - price)
      || wouldCrossTarget(seller, seller.good_sugar - 1, seller.good_spice + price)) break;
    buyer.good_sugar += 1; buyer.good_spice -= price;
    seller.good_sugar -= 1; seller.good_spice += price;
    sink(price);
    did = true;
  }
  return did;
}
// reservation_check: NO-OP by design. gamma is DETERMINED BY COMPETITION via the distributed GA
// (heritable/mutable/herded/selected), not by any hand-coded within-life update. The former per-period
// gamma-nudge (paper Eqs. 9–10) was removed — with the Basic whipsaw fixed in sugarReservation, a
// GA-only gamma is stable and clamp-free. Kept (not deleted) so the export/call site stays uniform.
// See models/sugarscape_agents.py::reservation_check and the DGA audit doc §5i.
export function reservationCheck(_a) { /* intentionally no-op */ }
// Distributed-GA mutation operators (VERBATIM from models/sugarscape_genetics.py / dga.c).
function mutateContinuous(value, r, rng) {
  if (r <= 0.0 || value <= 0.0) return value;
  if (rng() < r) { const phi = (rng() < 0.5) ? 1.0 : -1.0; value = value * Math.pow(1.0 + r, phi); }
  return value;
}
function mutateBoolean(value, r, rng) {
  if (r <= 0.0) return value;
  return (rng() < r) ? !value : value;
}
export const _dgaInternals = { BREED_OPTIMIZER, BREED_BASIC, cobbDouglasWelfare, agentMrs,
  reservationMrs, sugarReservation, wouldCrossTarget, tradePair, reservationCheck };

// ================================================================================================
// Model registry: kind -> builder. The builders are hoisted function declarations, so this map may
// sit here even though they are defined below. Adding a model is one entry (same style as the
// viewer's MATRIX/ENGINES tables) rather than another branch in a dispatch chain. A NULL-prototype
// map so a crafted kind ("toString", "constructor", …) can't resolve an inherited Object member —
// it stays a clean "unknown model" throw, exactly as the former if-chain behaved.
const WORLDS = Object.assign(Object.create(null), { schelling, sugarscape, zi, axtell, dga, compute,
  cda: cdaWorld, call: callWorld });
// v1-strict UNIFIED index parser — IDENTICAL rule to native_augmented_host.mjs::parseIndexStrict and
// augment/llm_choice.py (canonical fixtures: experiments/battery/tests/parse_index_ref.mjs, 24/24).
// Inlined (D4) to keep this module browser-safe (no cross-dir import). Returns "" on reject | "<idx>".
// This REPLACES the old first-int-anywhere regex that harvested the digit from "## Step 1:" preambles.
export function parseIndexStrict(raw, n) {
  if (raw == null) return "";
  let s = String(raw);
  if (s === "") return "";
  s = s.replace(/<think(?:ing)?>[\s\S]*?<\/think(?:ing)?>/i, "");
  s = s.replace(/```[a-zA-Z]*\n?/g, "").replace(/```/g, "");
  s = s.trim();
  if (s === "") return "";
  const TOK = /^-?\d+$/;
  let tok;
  if (TOK.test(s)) tok = s;
  else { const first = s.split(/\s+/)[0]; if (TOK.test(first)) tok = first; else return ""; }
  const idx = parseInt(tok, 10);
  if (!Number.isInteger(idx) || idx < 0 || idx >= n) return "";
  return String(idx);
}

// v1-strict integer-in-[lo,hi] parser (the zi PRICE seam) — SAME token rule as parseIndexStrict but
// range-checked to [lo,hi] inclusive, mirroring python augment.llm_choice.parse_int_in_range. Returns
// the integer, or null on any parse/range failure (caller fails closed to the rule). Value seam only.
export function parseIntInRangeStrict(raw, lo, hi) {
  if (raw == null) return null;
  let s = String(raw);
  if (s === "") return null;
  s = s.replace(/<think(?:ing)?>[\s\S]*?<\/think(?:ing)?>/i, "");
  s = s.replace(/```[a-zA-Z]*\n?/g, "").replace(/```/g, "");
  s = s.trim();
  if (s === "") return null;
  const TOK = /^-?\d+$/;
  let tok;
  if (TOK.test(s)) tok = s;
  else { const first = s.split(/\s+/)[0]; if (TOK.test(first)) tok = first; else return null; }
  const v = parseInt(tok, 10);
  if (!Number.isInteger(v) || v < lo || v > hi) return null;
  return v;
}

// The double-auction PRICE prompt (value seam) shared by `zi` and `cda` — byte-identical to the python-native
// prompt (models/zi_traders.py LLMTrader._choose_price context + augment.llm_choice.request_value's range line).
// `bestBid`/`bestAsk` are the public book (undefined/null print as Python's "None").
export function auctionPricePrompt(role, bestBid, bestAsk, ceiling, lo, hi) {
  const fmtQ = (x) => (x === undefined || x === null ? "None" : String(x));
  return `You are a ${role} in a continuous double auction. Public state: `
    + `best bid=${fmtQ(bestBid)}, best ask=${fmtQ(bestAsk)}, ceiling=${ceiling}.\n`
    + `Reply with ONLY a single integer between ${lo} and ${hi} (inclusive).`;
}

// Build a decide() for seams whose native ports emit a plain "ASK n" (no per-option features) — the
// prompt is the bare-count (minimal) form, identical on native and WASM (rich == minimal for the seam).
// `candsFor(i)` returns the ordered candidate ACTION strings the guest actuates; ruleIndex locates the
// rule's action. Matches native_augmented_host + buildSchellingPrompt(n, [], mode).
function seamDecideMinimal(candsFor) {
  return (i, ruleAction) => {
    const candidates = candsFor(i);
    if (!candidates || !candidates.length) return null;
    const n = candidates.length;
    return { prompt: `Choose one of ${n} legal options; reply ONLY an integer index in [0,${n - 1}].`,
             candidates, ruleIndex: candidates.indexOf(ruleAction) };
  };
}

// NODE-UP described-index decide (sugarscape / dga): the LLM sees each option's DATA-only features and
// picks an index — byte-identical to python augment.llm_choice.encode_choices + the seam's `describe`.
// `itemsFor(i)` returns ordered { action, desc } (desc = the exact python describe string). The index
// protocol is unchanged; only the prompt gains the described option list.
function seamDecideDescribed(itemsFor) {
  return (i, ruleAction) => {
    const items = itemsFor(i);
    if (!items || !items.length) return null;
    const candidates = items.map((it) => it.action);
    const lines = ["Choose ONE option. Reply with ONLY the integer index of your choice.", "index: description"];
    items.forEach((it, k) => lines.push(`${k}: ${it.desc}`));
    const ruleIndex = candidates.indexOf(ruleAction);
    // accuracy: the rule's tied winners are the options whose described features equal the rule pick's
    // (decision-accuracy.mjs). desc is a pure function of the features, so it serves as their key.
    return { prompt: lines.join("\n"), candidates, ruleIndex,
             accuracy: { kind: "described", n: candidates.length, ruleIndex, features: items.map((it) => it.desc) } };
  };
}

export function createWorld(kind, params = {}) {
  const build = WORLDS[kind];
  if (!build) throw new Error("unknown model: " + kind);
  const w = build(params);
  // NODE-DRIVER-ONLY LLM injection. The browser viewer never passes `backend`, so it keeps the
  // deterministic policy. `backend` is a ModelBackend {answer(prompt)->string}; `toolMode` ∈ {tool,notool}
  // (pre-compute vs compute-yourself ablation); `promptMode` ∈ {rich,minimal} is the cross-substrate
  // uniformity axis (rich = the pre-computed-fraction prompt every port mirrors; minimal = bare count).
  if (params.backend) {
    w.ctx.backend = params.backend;
    w.ctx.toolMode = params.toolMode || "tool";
    w.ctx.promptMode = params.promptMode || "rich";
    w.ctx.capture = !!params.capture;        // opt-in raw-completion capture (text only; see ask())
    w.ctx.contentless = !!params.contentless; // CONTENTLESS regime: force the bare-count prompt (see ask())
    w.ctx.captures = [];
  }
  return w;
}

// A benchmark world (see wasm/bench/bench-compute.mjs): the policy hands every agent a `y N` action,
// which the guest actuates by running an N-iteration 32-bit integer-mix loop IN ITS OWN LANGUAGE and
// posting the result as a bid. That `postBid` is a real capability call — a non-elidable sink, so no
// compiler can optimize the loop away — and the host records it. This is the ONLY host mode where the
// per-language guest compute (not the JS host) dominates the step, so C / Rust / SES diverge on it.
function compute({ width = 30, height = 30, seed = 42, density = 0.80, work = 0 } = {}) {
  const W = width, H = height, rng = mulberry32(seed >>> 0);
  const cells = []; for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) cells.push([x, y]); shuffle(cells, rng);
  const n = Math.round(W * H * density), agents = [];
  for (let i = 0; i < n; i++) { const [x, y] = cells[i]; agents.push({ x, y, rng: mulberry32((seed ^ (i * 2654435761)) >>> 0) }); }
  const market = { postBid(_i, p) { world.sink = (world.sink + (p | 0)) >>> 0; world.sinkCalls++; }, postAsk() {}, bestBid: () => undefined, bestAsk: () => undefined };
  const world = { W, H, sink: 0, sinkCalls: 0, census: () => [0, 0], emptyNear: () => [], moveTo() {}, market };
  const ctx = { cur: 0, backendCalls: 0, params: { work } };
  const policy = () => `y ${ctx.params.work}`;                 // every ask → "do N iterations of guest compute"
  return {
    kind: "compute", spatial: false, agents, ctx, imports: makeImports(ctx, agents, world, policy),
    setWork(w) { ctx.params.work = w; },
    tick(stepFn) { for (let i = 0; i < agents.length; i++) { ctx.cur = i; stepFn(); } return { sink: world.sink, sinkCalls: world.sinkCalls }; },
  };
}

// Per-run accuracy counters on ctx (accN / agree / chanceSum), scored only for VALID picks; a decision
// with no accuracy spec (or an undefined optimal set) is not counted. See decision-accuracy.mjs.
function scoreAccuracy(ctx, spec, choice) {
  if (!spec) return;
  if (ctx.accN === undefined) { ctx.accN = 0; ctx.agree = 0; ctx.chanceSum = 0; }
  scoreDecision(ctx, spec, choice);
}

// Whether cell c lies on one of agent a's N/S/E/W rays within its vision (or is its own cell): the sight and move
// candidates of the Sugarscape and DGA rules. Distance wraps on a torus, not on a bounded map.
function onVisionRay(a, c, W, H, bounded) {
  let dx = Math.abs(c.x - a.x), dy = Math.abs(c.y - a.y);
  if (!bounded) { dx = Math.min(dx, W - dx); dy = Math.min(dy, H - dy); }
  return (dy === 0 && dx <= a.vision) || (dx === 0 && dy <= a.vision);
}

// -- shared capability host (the guest binds these; Model.ask is the per-model policy) ------------
function makeImports(ctx, agents, world, policy) {
  // THE BOUNDARY (since 1.1; ABM audit KF-01; @security conditions C1-C3): a guest is possibly adversarial, so the
  // View checks every request before anything reaches the world. Activations are counted at every `ctx.cur`
  // assignment (one per stepFn call in every tick loop), so "at most one move per activation" holds even where agents
  // are activated with replacement. A refusal changes nothing, draws no RNG, never throws (a throwing jco import
  // traps the whole guest) and is counted host-side only (ctx.refusedMoves / ctx.refusedReads; not in frames).
  let cur = ctx.cur ?? 0;
  ctx.activation = 0; ctx.refusedMoves = 0; ctx.refusedReads = 0; ctx.movedAt = -1;
  Object.defineProperty(ctx, "cur", { get: () => cur, set: (v) => { cur = v; ctx.activation++; }, enumerable: true, configurable: true });
  // A cell is read ONCE into plain numbers (a getter cannot pass the check and then move elsewhere); null if invalid.
  const cellOf = (c) => {
    if (c === null || typeof c !== "object") return null;
    const x = c.x, y = c.y;
    return Number.isInteger(x) && Number.isInteger(y) && x >= 0 && y >= 0 && x < world.W && y < world.H ? { x, y } : null;
  };
  class View {
    here() { const a = agents[ctx.cur]; return { x: a.x, y: a.y }; }
    census(_t) { return world.census(agents[ctx.cur]); }
    emptyCells() { return world.emptyNear(agents[ctx.cur]); }
    resourceAt(raw) {                      // only cells the agent can see (rays within vision, or its own cell)
      const c = cellOf(raw);
      if (!c || (world.canSee && !world.canSee(ctx.cur, c))) { ctx.refusedReads++; return 0; }
      return world.sugarAt ? world.sugarAt(c.x, c.y) : 0;
    }
    moveTo(raw) {                          // the current cell, or ONE move per activation to a candidate cell
      const i = ctx.cur, a = agents[i], c = cellOf(raw);
      if (!a || a.alive === false || !c) { ctx.refusedMoves++; return; }
      if (c.x === a.x && c.y === a.y) return;
      if (ctx.movedAt === ctx.activation || !world.moveCandidate || !world.moveCandidate(i, c)) { ctx.refusedMoves++; return; }
      world.moveTo(i, c);
      ctx.movedAt = ctx.activation;
    }
  }
  class StreamHandle { next() { return agents[ctx.cur].rng(); } intBelow(n) { return Math.floor(agents[ctx.cur].rng() * n) >>> 0; } }
  class Handle {
    postBid(p) { world.market && world.market.postBid(ctx.cur, p); }
    postAsk(p) { world.market && world.market.postAsk(ctx.cur, p); }
    bestBid() { return world.market ? world.market.bestBid() : undefined; }
    bestAsk() { return world.market ? world.market.bestAsk() : undefined; }
    myFill() { return undefined; }
  }
  // The mediated model-access seam. Default (browser + any run with no injected backend) returns the
  // deterministic MODEL POLICY, byte-identical to before. When the NODE DRIVER injects `ctx.backend`
  // (a ModelBackend with answer(prompt)->string) AND the model provides `ctx.decide`, the seam routes
  // the decision through the backend: build a prompt (tool vs no-tool), parse the index with the unified
  // v1-strict rule (parseIndexStrict — whole-token integer, matching native/python; NOT the old
  // first-int-anywhere regex), select the candidate, and fail CLOSED to the rule on any parse/range/
  // backend failure. Nothing here imports node built-ins or does
  // egress — the backend is injected, so this module stays browser-safe (browser never sets ctx.backend).
  class Model {
    ask() {
      ctx.backendCalls++;
      const rule = policy(ctx.cur);
      if (!ctx.backend || typeof ctx.decide !== "function") return rule;
      let d;
      try { d = ctx.decide(ctx.cur, rule, ctx.toolMode || "tool", ctx.promptMode || "rich"); } catch { return rule; }
      if (!d) return rule;
      // VALUE seam (zi price): d = { prompt, valueRange:[lo,hi], actionFor(v), ruleAction }. The LLM
      // replies a RAW integer in [lo,hi] (node-parity with python's request_value role-framed prompt),
      // parsed strictly and mapped to the action; fail CLOSED to the rule on any parse/range failure.
      if (d.valueRange) {
        const [lo, hi] = d.valueRange;
        ctx.llmCalls = (ctx.llmCalls || 0) + 1;
        let vraw;
        try { vraw = ctx.backend.answer(d.prompt); } catch { ctx.fallbacks = (ctx.fallbacks || 0) + 1; return rule; }
        if (ctx.capture) (ctx.captures = ctx.captures || []).push({ raw: String(vraw == null ? "" : vraw).slice(0, 512), n: hi - lo + 1, lo, hi });
        const v = parseIntInRangeStrict(vraw, lo, hi);
        if (v == null) { ctx.fallbacks = (ctx.fallbacks || 0) + 1; return rule; }
        ctx.llmAccepted = (ctx.llmAccepted || 0) + 1;
        scoreAccuracy(ctx, d.accuracy, v);
        return d.actionFor(v);
      }
      if (!Array.isArray(d.candidates) || !d.candidates.length) return rule;
      ctx.llmCalls = (ctx.llmCalls || 0) + 1;
      const nOpt = d.candidates.length;
      // CONTENTLESS regime: override the described prompt with the bare-count form (uniform format-ability
      // reference); the candidate set + index actuation are unchanged. Value seams (zi) are unaffected.
      const askPrompt = ctx.contentless
        ? `Choose one of ${nOpt} legal options; reply ONLY an integer index in [0,${nOpt - 1}].`
        : d.prompt;
      let raw;
      try { raw = ctx.backend.answer(askPrompt); } catch { ctx.fallbacks = (ctx.fallbacks || 0) + 1; return rule; }
      if (ctx.capture) (ctx.captures = ctx.captures || []).push({ raw: String(raw == null ? "" : raw).slice(0, 512), n: nOpt });
      const p = parseIndexStrict(raw, nOpt);           // v1-strict (was first-int-anywhere regex)
      if (p === "") { ctx.fallbacks = (ctx.fallbacks || 0) + 1; return rule; }
      ctx.llmAccepted = (ctx.llmAccepted || 0) + 1;
      scoreAccuracy(ctx, d.accuracy, parseInt(p, 10));
      return d.candidates[parseInt(p, 10)];
    }
  }
  return { ...wasiImports,
    "baseagent:abm/locale": { View, getView: () => new View() },
    "baseagent:abm/rng": { StreamHandle, getStream: () => new StreamHandle() },
    "baseagent:abm/market": { Handle, getHandle: () => new Handle() },
    "baseagent:abm/model-access": { Model, getModel: () => new Model() } };
}

// ================================================================================================
function schelling({ width = 30, height = 30, seed = 42, density = 0.80, threshold = 0.55, numTypes = 2 } = {}) {
  const W = width, H = height, rng = mulberry32(seed >>> 0);
  const nTypes = Math.max(2, Math.min(10, Math.round(numTypes)));
  const cells = []; for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) cells.push([x, y]); shuffle(cells, rng);
  const n = Math.round(W * H * density), agents = [], occ = new Map();
  // Kind assignment mirrors the endojs port (ports/endojs/models/schelling.mjs): 2-kind uses the
  // classic 50/50 minority split; N-kind (>2) assigns evenly across kinds over the shuffled cells.
  const nMinority = Math.round(n / 2);
  for (let i = 0; i < n; i++) { const [x, y] = cells[i];
    const kind = nTypes === 2 ? (i < nMinority ? 0 : 1) : (i % nTypes);
    agents.push({ kind, x, y, rng: mulberry32((seed ^ (i * 2654435761)) >>> 0) }); occ.set(x + "," + y, i); }
  // HSL legend matching schellingLegend(numTypes): key 0 = empty; keys 1..nTypes = the 0-based types.
  const legend = { 0: { label: "empty", color: "#1a1d26" } };
  for (let k = 1; k <= nTypes; k++) legend[k] = { label: `type ${k - 1}`, color: `hsl(${Math.round(((k - 1) / nTypes) * 360)},70%,50%)` };
  const ctx = { cur: 0, backendCalls: 0, params: { threshold } };
  const wrap = (v, m) => ((v % m) + m) % m;
  const world = { W, H,
    census(a) { let s = 0, o = 0; for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) { if (!dx && !dy) continue; const j = occ.get(wrap(a.x + dx, W) + "," + wrap(a.y + dy, H)); if (j === undefined) continue; if (agents[j].kind === a.kind) s++; else o++; } return [s, o]; },
    emptyNear(a, r = 6) { const out = []; for (let dx = -r; dx <= r; dx++) for (let dy = -r; dy <= r; dy++) { const x = wrap(a.x + dx, W), y = wrap(a.y + dy, H); if (!occ.has(x + "," + y)) out.push({ x, y }); } return out; },
    moveTo(i, c) { const a = agents[i]; occ.delete(a.x + "," + a.y); a.x = c.x; a.y = c.y; occ.set(a.x + "," + a.y, i); },
    // the policy's own candidate set (emptyNear, r = 6): wrapped Chebyshev distance <= 6 and empty. O(1).
    moveCandidate(i, c) { const a = agents[i], dx = Math.abs(c.x - a.x), dy = Math.abs(c.y - a.y);
      return Math.max(Math.min(dx, W - dx), Math.min(dy, H - dy)) <= 6 && !occ.has(c.x + "," + c.y); } };
  const policy = (i) => {                       // Schelling rule M with the LIVE tolerance
    const a = agents[i], [s, o] = world.census(a), tot = s + o;
    const happy = tot === 0 || s / tot >= ctx.params.threshold;
    if (happy) return "s";
    const e = world.emptyNear(a); if (!e.length) return "s";
    const pick = e[Math.floor(a.rng() * e.length)];
    return `m ${pick.x} ${pick.y}`;
  };
  // LLM decision seam (used only when the node driver injects a backend; browser stays on policy()).
  // Candidates = STAY + up to 8 nearest empty cells. tool mode (C2) PRE-COMPUTES each cell's same-kind
  // fraction (model only selects the argmax); no-tool mode (C1) hands raw neighbour counts + the
  // threshold and asks the model to COMPUTE the maximizer. Faithful to the Schelling relocation rule.
  ctx.decide = (i, ruleAction, toolMode, promptMode = "rich") => {
    const a = agents[i], [s, o] = world.census(a), tot = s + o;
    const empties = world.emptyNear(a).slice(0, 8);
    const candidates = ["s", ...empties.map((c) => `m ${c.x} ${c.y}`)];
    const fracAt = (cell) => { const [ss, oo] = world.census({ kind: a.kind, x: cell.x, y: cell.y }); const t = ss + oo; return t ? ss / t : 1; };
    let prompt;
    if (promptMode === "minimal") {
      // Cross-substrate MINIMAL prompt — byte-identical to buildSchellingPrompt(...,"minimal") in
      // experiments/battery/native_augmented_host.mjs and models/schelling.py::build_schelling_prompt.
      const n = candidates.length;
      prompt = `Choose one of ${n} legal options; reply ONLY an integer index in [0,${n - 1}].`;
    } else if (toolMode === "notool") {
      prompt = `Schelling agent kind=${a.kind}, threshold=${ctx.params.threshold}. Current same/other=${s}/${o}. `
        + `Options:\n0: STAY\n`
        + empties.map((c, k) => `${k + 1}: move to (${c.x},${c.y})`).join("\n")
        + `\nCompute the same-kind fraction each option yields and reply with ONLY the index that maximizes it.`;
    } else {
      // Cross-substrate RICH prompt (the canonical origin every native/endojs/python port mirrors).
      prompt = `Pick the option with the highest same-kind fraction (pre-computed). Reply with ONLY the integer index.\n`
        + `0: STAY (fraction ${tot ? (s / tot).toFixed(2) : "1.00"})\n`
        + empties.map((c, k) => `${k + 1}: move (fraction ${fracAt(c).toFixed(2)})`).join("\n");
    }
    const ruleIndex = candidates.indexOf(ruleAction);
    // accuracy: the rule stays iff happy (ruleIndex 0), else moves to a random empty (any move option;
    // ruleIndex -1 when its cell is beyond the 8 listed). See decision-accuracy.mjs.
    return { prompt, candidates, ruleIndex, accuracy: { kind: "schelling", n: candidates.length, ruleIndex } };
  };
  const segregation = () => { let sum = 0, c = 0; for (const a of agents) { const [s, o] = world.census(a); if (s + o) { sum += s / (s + o); c++; } } return round(c ? sum / c : 0); };
  return spatial({ kind: "schelling", W, H, agents, ctx, world, policy, seed,
    scalars: () => ({ segregation: segregation() }), legend });
}

// ================================================================================================
function sugarscape({ width = 50, height = 50, seed = 42, n = 400 } = {}) {
  const W = width, H = height, rng = mulberry32(seed >>> 0);
  const cap = new Int16Array(W * H), sugar = new Int16Array(W * H);
  const RINGS = [[6, 4], [12, 3], [18, 2], [24, 1]];
  const peaks = [[Math.round(0.7 * W), Math.round(0.3 * H)], [Math.round(0.3 * W), Math.round(0.7 * H)]];
  for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) { let c = 0; for (const [px, py] of peaks) { const d = Math.hypot(x - px, y - py); for (const [r, rc] of RINGS) if (d <= r) { c = Math.max(c, rc); break; } } cap[y * W + x] = c; sugar[y * W + x] = c; }
  const scells = []; for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) scells.push([x, y]); shuffle(scells, rng);
  const agents = [], occ = new Map();
  for (let i = 0; i < n; i++) { const [x, y] = scells[i]; agents.push({ x, y, alive: true, vision: 1 + Math.floor(rng() * 6), metabolism: 1 + Math.floor(rng() * 4), sugar: 5 + Math.floor(rng() * 21), rng: mulberry32((seed ^ (i * 40503)) >>> 0) }); occ.set(x + "," + y, i); }
  const ctx = { cur: 0, backendCalls: 0, params: {} };
  const wrap = (v, m) => ((v % m) + m) % m;
  const sugarAt = (x, y) => sugar[wrap(y, H) * W + wrap(x, W)];
  const onRay = (a, c) => onVisionRay(a, c, W, H, false);   // rule M's sight on the torus (the policy's candidates)
  const world = { W, H, sugarAt,
    census: () => [0, 0], emptyNear: () => [],
    moveTo(i, c) { const a = agents[i]; occ.delete(a.x + "," + a.y); a.x = c.x; a.y = c.y; occ.set(a.x + "," + a.y, i); },
    moveCandidate(i, c) { const a = agents[i]; return onRay(a, c) && !occ.has(c.x + "," + c.y); },
    canSee(i, c) { return onRay(agents[i], c); } };
  const policy = (i) => {                       // Rule M (Epstein & Axtell): most sugar, nearest, RANDOM tie-break
    // Collect the current cell (stay) plus every unoccupied visible site along the 4 axes out to
    // vision, then choose the MAX sugar, NEAREST among those, and — critically — a RANDOM cell among
    // the remaining ties (via the agent's own rng stream), exactly as the Endo.js model does. A fixed
    // scan-order tie-break (the previous "[E,W,S,N], keep first" form) resolves every ambiguous move
    // one way; on sugarscape's concentric equal-sugar rings that drifts the whole population East.
    const a = agents[i];
    const cands = [[a.x, a.y, sugarAt(a.x, a.y), 0]];
    for (let d = 1; d <= a.vision; d++) for (const [dx, dy] of [[d, 0], [-d, 0], [0, d], [0, -d]]) {
      const x = wrap(a.x + dx, W), y = wrap(a.y + dy, H);
      if (!occ.has(x + "," + y)) cands.push([x, y, sugarAt(x, y), d]);
    }
    let best = -Infinity; for (const c of cands) if (c[2] > best) best = c[2];
    let near = Infinity; for (const c of cands) if (c[2] === best && c[3] < near) near = c[3];
    const winners = cands.filter((c) => c[2] === best && c[3] === near);
    const w = winners.length === 1 ? winners[0] : winners[Math.floor(a.rng() * winners.length)];
    return (w[0] === a.x && w[1] === a.y) ? "s" : `m ${w[0]} ${w[1]}`;
  };
  // LLM decision seam (node driver only). Candidates = own cell (STAY) + unoccupied visible cardinal
  // sites out to vision — the SAME set policy() scores (Rule M). NODE-UP: the LLM sees each option's
  // sugar/distance (DATA only), byte-identical to the python-native describe (models/sugarscape_agents.py
  // one-good: f"sugar={s} distance={d}"). Guest actuates the chosen "s"/"m x y" string.
  ctx.decide = seamDecideDescribed((i) => {
    const a = agents[i];
    const items = [{ action: "s", desc: `sugar=${sugarAt(a.x, a.y)} distance=0` }];
    for (let d = 1; d <= a.vision; d++) for (const [dx, dy] of [[d, 0], [-d, 0], [0, d], [0, -d]]) {
      const x = wrap(a.x + dx, W), y = wrap(a.y + dy, H);
      if (!occ.has(x + "," + y)) items.push({ action: `m ${x} ${y}`, desc: `sugar=${sugarAt(x, y)} distance=${d}` });
    }
    return items;
  });
  const growback = () => { for (let k = 0; k < cap.length; k++) if (sugar[k] < cap[k]) sugar[k]++; };
  const afterStep = (i) => { const a = agents[i]; if (!a.alive) return; const k = a.y * W + a.x; a.sugar += sugar[k]; sugar[k] = 0; a.sugar -= a.metabolism; if (a.sugar < 0) { a.alive = false; occ.delete(a.x + "," + a.y); } };
  const gini = () => { const xs = agents.filter((a) => a.alive).map((a) => a.sugar).sort((p, q) => p - q); const N = xs.length, t = xs.reduce((p, q) => p + q, 0); if (!N || !t) return 0; let cu = 0; for (let j = 0; j < N; j++) cu += (j + 1) * xs[j]; return round(2 * cu / (N * t) - (N + 1) / N); };
  return spatial({ kind: "sugarscape", W, H, agents, ctx, world, policy, seed, growback, afterStep, reap: true,
    cellKind: "scalar", legend: { max: { label: "sugar", color: "4" } }, sugar, cap,
    scalars: () => ({ population: agents.filter((a) => a.alive).length, gini: gini() }),
    // `cells` is the sugar HEATMAP; the agents ride on top in their own marker layer (as in the Endo.js
    // and native-trace sugarscape). Without this the viewer has no agent overlay for the wasm run and
    // would show only harvested-cell holes / stale markers from a previously-viewed engine.
    agentMarkers: () => agents.filter((a) => a.alive).map((a) => [a.x, a.y]),
    frameCells: () => { const out = []; for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) { const v = sugar[y * W + x]; if (v > 0) out.push([x, y, v]); } return out; } });
}

// ================================================================================================
function zi({ seed = 0, ceiling = 200, periodTicks = 200, quiescence = 8 } = {}) {
  // Symmetric linear schedule (Gode–Sunder): CE price 105, q*=10.
  const values = [], costs = []; for (let i = 0; i < 20; i++) { values.push(200 - i * 10); costs.push(10 + i * 10); }
  const agents = [];
  values.forEach((v, k) => agents.push({ role: "buyer", val: v, rng: mulberry32((seed ^ (k * 2654435761)) >>> 0) }));
  costs.forEach((c, k) => agents.push({ role: "seller", val: c, rng: mulberry32((seed ^ ((100 + k) * 2654435761)) >>> 0) }));
  const ctx = { cur: 0, backendCalls: 0, params: {} };
  const book = { bid: null, ask: null }, transactions = [], events = []; let t = 0, stale = 0, ptick = 0, allPrices = [];
  // A post must be an integer in the poster's no-loss band (buyer bids [1, val]; seller asks [val, ceiling]), the
  // only prices the rule or the LLM seam produce; anything else is refused and counted (the boundary, as View).
  let rejectedPosts = 0;
  const legal = (i, p, role, lo, hi) => { const a = agents[i]; if (!a || a.role !== role || !Number.isInteger(p) || p < lo(a) || p > hi(a)) { rejectedPosts++; return false; } return true; };
  const market = {
    postBid(i, p) { if (!legal(i, p, "buyer", () => 1, (a) => a.val)) return; if (book.ask !== null && p >= book.ask.p) { rec(book.ask.p); book.ask = null; return; } if (book.bid === null || p > book.bid.p) book.bid = { i, p }; },
    postAsk(i, p) { if (!legal(i, p, "seller", (a) => a.val, () => ceiling)) return; if (book.bid !== null && p <= book.bid.p) { rec(book.bid.p); book.bid = null; return; } if (book.ask === null || p < book.ask.p) book.ask = { i, p }; },
    bestBid() { return book.bid ? book.bid.p : undefined; }, bestAsk() { return book.ask ? book.ask.p : undefined; } };
  function rec(price) { transactions.push(price); allPrices.push(price); events.push({ t, kind: "trade", price }); book.bid = null; book.ask = null; }
  function startPeriod() { book.bid = null; book.ask = null; stale = 0; ptick = 0; }
  const world = { W: 0, H: 0, census: () => [0, 0], emptyNear: () => [], moveTo: () => {}, market };
  const policy = (i) => {                        // ZI-C: random price within the no-loss bound
    const a = agents[i];
    if (a.role === "buyer") { const p = Math.max(1, Math.round(1 + a.rng() * (a.val - 1))); return `b ${p}`; }
    const p = Math.min(ceiling, Math.round(a.val + a.rng() * (ceiling - a.val))); return `a ${p}`;
  };
  // LLM decision seam (node driver only) — NODE-UP CONFORMITY: the LLM sees the real market state and
  // names a PRICE in the no-loss range (buyer [1,val], seller [val,ceiling]), byte-identical to the
  // python-native prompt (models/zi_traders.py::_choose_price + augment.llm_choice.request_value). The
  // answer is a raw integer price (value seam), mapped to the "b p"/"a p" action; fail-closed to ZI-C.
  ctx.decide = (i, ruleAction) => {
    const a = agents[i];
    const lo = a.role === "buyer" ? 1 : a.val;
    const hi = a.role === "buyer" ? a.val : ceiling;
    const side = a.role === "buyer" ? "b" : "a";
    const prompt = auctionPricePrompt(a.role, market.bestBid(), market.bestAsk(), ceiling, lo, hi);
    // accuracy: TAKE agreement (decision-accuracy.mjs) — defined only when a strictly profitable quote stands.
    return { prompt, valueRange: [lo, hi], actionFor: (v) => `${side} ${v}`, ruleAction,
             accuracy: { kind: "take", role: a.role, lo, hi, bestBid: market.bestBid(), bestAsk: market.bestAsk() } };
  };
  const mean = (arr) => (arr.length ? arr.reduce((p, q) => p + q, 0) / arr.length : NaN);
  return {
    kind: "zi", spatial: false, agents, ctx, imports: makeImports(ctx, agents, world, policy),
    rejectedPosts: () => rejectedPosts,
    meta: () => ({ model: "zi_traders", cell_kind: "categorical" }),
    tick(stepFn) {
      const before = transactions.length;
      const order = agents.map((_, i) => i); shuffle(order, mulberry32((seed ^ (++t * 7919)) >>> 0));
      for (const i of order) { ctx.cur = i; stepFn(); } ptick++;
      if (transactions.length === before) { stale++; if ((stale >= quiescence && book.bid === null && book.ask === null) || ptick >= periodTicks) startPeriod(); }
      else stale = 0;
      return { t, events: events.splice(0), scalars: { ce_price: 105, mean_price: round(mean(allPrices)) } };
    },
    snapshot: () => ({ t, events: [], scalars: { ce_price: 105, mean_price: round(mean(allPrices)) } }),
  };
}

// ================================================================================================
// CDA + CALL (P5) — host worlds mirroring Kevin Vallier's market models as ported to Python in
// models/cda (P4: model.py, market.py, strategies.py, institutions.py; Kevin's ac_sim.py, commit 84042e9).
// Additive: `zi()` above is unchanged (it has no unit or efficiency accounting).
//
// As in every host world, the confined guest is a generic ACTUATOR: it asks `model.ask()` for an action
// and posts the returned integer price through its market capability. ALL state lives here, host-side:
// the order book, each trader's single unit and done-for-period flag, surplus and efficiency, and the ZIP
// learners' margins (updated in the market.postBid/postAsk handlers on PUBLIC shout events). Prices are
// integer ticks: the actuator protocol carries non-negative integers only (1 tick = 1 price unit of the
// schedule). The JS RNG (mulberry32 streams) and the activation order differ from the Python model's, so
// a run matches Python in distribution only, never draw for draw.
//
// Deferred (P5 plan): GD, posted offer, steep/lopsided schedules, the information treatment.
export const CDA_STRATEGIES = ["ZI-C", "ZI-U", "TAKE", "ZIP"];
// Kevin's `zip_published` parameters (models/cda/strategies.py ZIP_PUBLISHED; "BSE reference parameters [verify]").
export const ZIP_PUBLISHED = { beta_lo: 0.1, beta_hi: 0.5, gamma_lo: 0.0, gamma_hi: 0.1, m_lo: 0.05, m_hi: 0.35, cr: 0.05, ca: 0.05 };
// models/zi_traders.make_schedule(): buyer k value 200-10k, seller k cost 10+10k, k = 0..19 (CE 105, q* 10, surplus 1000).
export function symmetricSchedule() {
  const values = [], costs = [];
  for (let k = 0; k < 20; k++) { values.push(200 - 10 * k); costs.push(10 + 10 * k); }
  return { values, costs };
}
// models/zi_traders.competitive_equilibrium, verbatim: (CE price, CE quantity, max surplus).
export function competitiveEquilibrium(values, costs) {
  const dem = [...values].sort((a, b) => b - a), sup = [...costs].sort((a, b) => a - b);
  let q = 0;
  while (q < dem.length && q < sup.length && dem[q] >= sup[q]) q++;
  let maxSurplus = 0; for (let k = 0; k < q; k++) maxSurplus += dem[k] - sup[k];
  let lo = sup[q - 1], hi = dem[q - 1];
  if (q < dem.length) lo = Math.max(lo, dem[q]);
  if (q < sup.length) hi = Math.min(hi, sup[q]);
  return { cePrice: (lo + hi) / 2, ceQuantity: q, maxSurplus };
}
// models/cda/strategies.grid_menu: grid points low + k*step inside [lo, hi].
export function gridMenu(lo, hi, low, step) {
  const out = []; for (let k = Math.ceil((lo - low) / step); k <= Math.floor((hi - low) / step); k++) out.push(low + k * step);
  return out;
}
// models/cda/institutions.clear_call (breakeven prefix, Q truncation, k-price on the UNTRUNCATED marginal pair,
// owners carried through the sort, population-order ties). bids/asks: [price, owner]. k: a number in [0,1].
// Only the default price_pair="breakeven" (Lean `pstar`) is ported; P4's price_pair="cleared" is not.
export function clearCall(bids, asks, { Q = null, k = 0.5 } = {}) {
  if (!(k >= 0 && k <= 1)) throw new Error("k must lie in [0, 1]");
  if (Q !== null && Q !== undefined && !(Number.isInteger(Q) && Q >= 0)) throw new Error("Q must be None or an integer >= 0");
  const b = [...bids].sort((x, y) => (y[0] - x[0]) || (x[1] - y[1]));
  const a = [...asks].sort((x, y) => (x[0] - y[0]) || (x[1] - y[1]));
  let mStar = 0;
  for (let j = 0; j < Math.min(b.length, a.length); j++) { if (a[j][0] <= b[j][0]) mStar++; else break; }
  const m = Q == null ? mStar : Math.min(mStar, Q);
  if (mStar === 0 || m === 0) return { mStar, cleared: 0, price: null, buyers: [], sellers: [] };
  const price = k * b[mStar - 1][0] + (1 - k) * a[mStar - 1][0];
  return { mStar, cleared: m, price, buyers: b.slice(0, m).map((o) => o[1]), sellers: a.slice(0, m).map((o) => o[1]) };
}
// One name for every trader, "mix" (the four strategies cycled over population order), or an explicit list.
function strategyNames(strategy, n) {
  if (Array.isArray(strategy)) { if (strategy.length !== n) throw new Error(`strategies: need ${n} names`); return strategy.slice(); }
  if (strategy === "mix") return Array.from({ length: n }, (_, i) => CDA_STRATEGIES[i % CDA_STRATEGIES.length]);
  return Array(n).fill(strategy);
}
// Traders in population order, buyers first (aid 0..nb-1), then sellers — as models/cda/model.py.
function cdaTraders(values, costs, names, seed) {
  const roles = [...values.map((v) => ["buyer", v]), ...costs.map((c) => ["seller", c])];
  return roles.map(([role, val], aid) => {
    const s = names[aid];
    if (!CDA_STRATEGIES.includes(s)) throw new Error(`unknown or deferred strategy ${s}; expected one of ${CDA_STRATEGIES.join(", ")}`);
    return { aid, role, val, strategy: s, x: 0, y: 0, active: true, surplus: 0,
             rng: mulberry32((seed ^ ((aid + 1) * 2654435761)) >>> 0) };
  });
}
const uniformInt = (rng, lo, hi) => lo + Math.floor(rng() * (hi - lo + 1));
const meanOf = (xs) => (xs.length ? xs.reduce((p, q) => p + q, 0) / xs.length : null);

// The cda world: the P4 `harness` institution (ZIMarketModel.run_period step for step): each tick every
// trader is activated once in a random order; a trader holds ONE unit per period; a trader whose standing
// quote was hit books the fill on its next turn and is then DONE for the period (inactive); a trader whose
// own quote crosses books at once. A period ends after `quiescence` trade-less ticks with an empty book, or
// after `maxTicks` ticks (no end-of-period booking, as the harness). Efficiency = realized surplus / the
// schedule's maximum surplus, per period. One `tick` = one activation round.
function cdaWorld({ seed = 0, strategy = "ZI-C", values, costs, ceiling = 200, quiescence = 8, maxTicks = 200,
                    zipParams = ZIP_PUBLISHED, zipLearning = "latent" } = {}) {
  if (!values || !costs) ({ values, costs } = symmetricSchedule());
  if (!["latent", "posted"].includes(zipLearning)) throw new Error("zipLearning must be latent or posted");
  const n = values.length + costs.length;
  const agents = cdaTraders(values, costs, strategyNames(strategy, n), seed);
  const { cePrice, ceQuantity, maxSurplus } = competitiveEquilibrium(values, costs);
  const sched = mulberry32((seed ^ 0x5eedcda) >>> 0);   // activation-order stream (the model's, not a trader's)
  // Legal range (models/cda/model.py _legal, harness institution): no-loss [1,v] / [c,ceiling]; ZI-U [1,ceiling].
  for (const a of agents) a.legal = a.strategy === "ZI-U" ? [1, ceiling] : a.role === "buyer" ? [1, a.val] : [a.val, ceiling];
  // ZIP initialization (strategies.ZIP.bind): margin, beta, gamma from the trader's own stream, in that order.
  const P = zipParams;
  for (const a of agents) if (a.strategy === "ZIP") {
    const r = a.rng;
    const mg = P.m_lo + (P.m_hi - P.m_lo) * r();
    a.zip = { beta: P.beta_lo + (P.beta_hi - P.beta_lo) * r(), gamma: P.gamma_lo + (P.gamma_hi - P.gamma_lo) * r(), prev: 0 };
    a.zip.margin = a.role === "buyer" ? -mg : mg;
  }
  const zipTraders = agents.filter((a) => a.strategy === "ZIP");   // subscription order = population order

  const book = { bid: null, ask: null }, fills = new Map();
  let transactions = [], stale = 0, pticks = 0, t = 0, pend = -1;
  const records = [], allPrices = [], events = [];
  let rejectedPosts = 0;

  // ZIP pricing + learning (strategies.ZIP latent/posted/_alter/react, same branches and draw order).
  const zipLatent = (a) => a.val * (1 + a.zip.margin);
  const zipPosted = (a) => {                      // nearest integer tick in the legal range, ties to the lower
    const [lo, hi] = a.legal, p = Math.min(Math.max(zipLatent(a), lo), hi);
    const f = Math.floor(p), c = Math.ceil(p);
    return (c - p) < (p - f) ? c : f;
  };
  const zipPrice = (a) => (zipLearning === "latent" ? zipLatent(a) : zipPosted(a));
  const zipAlter = (a, target) => {
    const z = a.zip, p = zipPrice(a);
    const change = (1 - z.gamma) * z.beta * (target - p) + z.gamma * z.prev;
    z.prev = change;
    const nw = (p + change) / a.val - 1;
    if (a.role === "buyer") { if (nw >= -1 && nw < 0) z.margin = nw; } else if (nw > 0) z.margin = nw;
  };
  const zipReact = (a, accepted, side, q) => {
    const r = a.rng, cr = P.cr, ca = P.ca;
    const up = (x) => x * (1 + cr * r()) + ca * r(), down = (x) => x * (1 - cr * r()) - ca * r();
    const p = zipPrice(a), avail = a.active && !fills.has(a.aid);
    if (a.role === "seller") {
      if (accepted) { if (p <= q) zipAlter(a, up(q)); else if (side === "bid" && avail && p >= q) zipAlter(a, down(q)); }
      else if (side === "ask" && avail && p >= q) zipAlter(a, down(q));
    } else {
      if (accepted) { if (p >= q) zipAlter(a, down(q)); else if (side === "ask" && avail && p <= q) zipAlter(a, up(q)); }
      else if (side === "bid" && avail && p <= q) zipAlter(a, up(q));
    }
  };
  // Public shout event: side of the new submission, its price, outcome, trade price. No identity, no valuation.
  const publishShout = (side, price, outcome, tradePrice) => {
    for (const a of zipTraders) {
      if (outcome === "accepted") zipReact(a, true, side === "bid" ? "ask" : "bid", tradePrice);
      else if (outcome === "standing") zipReact(a, false, side, price);
    }
  };
  const settle = (a, price) => { a.surplus = a.role === "buyer" ? a.val - price : price - a.val; a.active = false; };
  const execute = (buyerAid, sellerAid, price) => {
    fills.set(buyerAid, price); fills.set(sellerAid, price);
    transactions.push(price); allPrices.push(price); events.push({ t, kind: "trade", price });
    book.bid = null; book.ask = null;
  };
  // The market capability's post handlers (models/zi_traders.Market.submit_bid/submit_ask, unchanged rule). The
  // host accepts ONE post per activation, from the trader it just quoted for, at an integer price inside that
  // trader's legal range; anything else is refused (a faithful guest never triggers this).
  const accept = (i, p) => {
    const a = agents[i];
    if (pend !== i || !a || !a.active || !Number.isInteger(p) || p < a.legal[0] || p > a.legal[1]) { rejectedPosts++; return null; }
    pend = -1; return a;
  };
  const market = {
    postBid(i, p) {
      const a = accept(i, p); if (!a || a.role !== "buyer") return;
      if (book.ask !== null && p >= book.ask.p) {
        const px = book.ask.p; execute(a.aid, book.ask.i, px); publishShout("bid", p, "accepted", px); settle(a, px); return;
      }
      if (book.bid === null || p > book.bid.p) { book.bid = { i: a.aid, p }; publishShout("bid", p, "standing"); }
      else publishShout("bid", p, "rejected");
    },
    postAsk(i, p) {
      const a = accept(i, p); if (!a || a.role !== "seller") return;
      if (book.bid !== null && p <= book.bid.p) {
        const px = book.bid.p; execute(book.bid.i, a.aid, px); publishShout("ask", p, "accepted", px); settle(a, px); return;
      }
      if (book.ask === null || p < book.ask.p) { book.ask = { i: a.aid, p }; publishShout("ask", p, "standing"); }
      else publishShout("ask", p, "rejected");
    },
    bestBid() { return book.bid ? book.bid.p : undefined; }, bestAsk() { return book.ask ? book.ask.p : undefined; } };
  const world = { W: 0, H: 0, census: () => [0, 0], emptyNear: () => [], moveTo: () => {}, market };

  const quote = (a) => {
    const [lo, hi] = a.legal;
    if (a.strategy === "ZIP") return zipPosted(a);
    if (a.strategy === "TAKE") {                   // take a strictly profitable standing quote, else ZI-C
      if (a.role === "buyer" && book.ask !== null && book.ask.p < a.val) return book.ask.p;
      if (a.role === "seller" && book.bid !== null && book.bid.p > a.val) return book.bid.p;
    }
    return uniformInt(a.rng, lo, hi);             // ZI-C / ZI-U: uniform over the integer menu of the legal range
  };
  // The turn (CDATrader.step / ZITrader.step): done -> stay; a standing quote was hit -> book it, stay; else quote.
  const policy = (i) => {
    const a = agents[i];
    if (!a.active) return "s";
    if (fills.has(a.aid)) { settle(a, fills.get(a.aid)); return "s"; }
    pend = i;
    return `${a.role === "buyer" ? "b" : "a"} ${quote(a)}`;
  };
  // LLM value seam (node driver only; default OFF). Mirrors models/zi_traders.LLMTrader: the price is asked over
  // the model-owned NO-LOSS range [1,v] / [c,ceiling] with the same public-state prompt as `zi`; an out-of-range
  // or unparsable answer fails closed to the strategy's own quote. Turns that do not quote make no call.
  // Declared difference from P4's LLMTrader: here the rule quote is drawn BEFORE the ask (the host computes the
  // rule, then consults the backend), whereas LLMTrader draws its ZI-C fallback only when the answer fails. So an
  // accepted answer still consumes the trader's rule draw. The paid seam is restricted to ZI-C traders
  // (experiments/battery/wasm_cell.mjs), the only strategy whose fallback matches LLMTrader's.
  const ctx = { cur: 0, backendCalls: 0, params: {} };
  ctx.decide = (i, ruleAction) => {
    if (typeof ruleAction !== "string" || !/^[ba] /.test(ruleAction)) return null;
    const a = agents[i];
    const lo = a.role === "buyer" ? 1 : a.val, hi = a.role === "buyer" ? a.val : ceiling;
    const side = a.role === "buyer" ? "b" : "a";
    const prompt = auctionPricePrompt(a.role, market.bestBid(), market.bestAsk(), ceiling, lo, hi);
    // accuracy: TAKE agreement (decision-accuracy.mjs) — defined only when a strictly profitable quote stands.
    return { prompt, valueRange: [lo, hi], actionFor: (v) => `${side} ${v}`, ruleAction,
             accuracy: { kind: "take", role: a.role, lo, hi, bestBid: market.bestBid(), bestAsk: market.bestAsk() } };
  };

  const endPeriod = (stop) => {
    const gains = agents.reduce((s, a) => s + a.surplus, 0);
    records.push({ period: records.length, trades: transactions.length, prices: transactions.slice(),
      gains, efficiency: maxSurplus ? gains / maxSurplus : null, stop, ticks: pticks });
    book.bid = null; book.ask = null; fills.clear(); transactions = []; stale = 0; pticks = 0;
    for (const a of agents) { a.active = true; a.surplus = 0; }
  };
  const scalars = () => {
    const last = records[records.length - 1];
    return { period: records.length, efficiency: last ? round(last.efficiency) : null,
      mean_efficiency: records.length ? round(meanOf(records.map((r) => r.efficiency))) : null,
      trades: last ? last.trades : null, mean_price: last && last.trades ? round(meanOf(last.prices)) : null,
      ce_price: cePrice };
  };
  return {
    kind: "cda", spatial: false, agents, ctx, imports: makeImports(ctx, agents, world, policy),
    meta: () => ({ model: "cda", institution: "harness", cell_kind: "categorical", ce_price: cePrice,
      ce_quantity: ceQuantity, max_surplus: maxSurplus, strategies: agents.map((a) => a.strategy) }),
    records: () => records.map((r) => ({ ...r, prices: r.prices.slice() })),
    allPrices: () => allPrices.slice(),
    rejectedPosts: () => rejectedPosts,
    snapshot: () => ({ t, events: [], scalars: scalars() }),
    tick(stepFn) {
      t++;
      const before = transactions.length;
      const order = agents.map((_, i) => i); shuffle(order, sched);
      for (const i of order) { ctx.cur = i; stepFn(); pend = -1; }
      pticks++;
      if (transactions.length === before) {
        stale++;
        if (stale >= quiescence && book.bid === null && book.ask === null) endPeriod("quiet");
        else if (pticks >= maxTicks) endPeriod("max_ticks");
      } else { stale = 0; if (pticks >= maxTicks) endPeriod("max_ticks"); }
      return { t, events: events.splice(0), scalars: scalars() };
    },
  };
}

// The call world: models/cda's `call` institution. One tick = one period: every trader submits ONE sealed quote
// in POPULATION order (not shuffled), then the host clears the round at the round boundary (clearCall above) and
// pays the owners: a cleared buyer earns v - p*, a cleared seller p* - c. Quotes lie on Kevin's price grid
// (low = c_min, step 5) inside [c_min, v] / [c, v_max] (ZI-U: [c_min, v_max]); ZI-C/ZI-U draw a uniform menu
// index; TAKE finds the sealed book empty and draws as ZI-C. ZIP (a CDA shout learner) is refused, as in P4.
// p* may be a half tick (k = 1/2); it never crosses the actuator protocol — only the integer quotes do.
function callWorld({ seed = 0, strategy = "ZI-C", values, costs, gridStep = 5, gridLow, Q = null, k = 0.5 } = {}) {
  if (!values || !costs) ({ values, costs } = symmetricSchedule());
  if (!(k >= 0 && k <= 1)) throw new Error("k must lie in [0, 1]");
  const n = values.length + costs.length;
  const names = strategyNames(strategy, n);
  if (names.includes("ZIP")) throw new Error("strategy ZIP learns from CDA shout events and is not defined for the call market");
  const agents = cdaTraders(values, costs, names, seed);
  const cMin = Math.min(...costs), vMax = Math.max(...values), low = gridLow ?? cMin;
  const { cePrice, maxSurplus } = competitiveEquilibrium(values, costs);
  for (const a of agents) {
    a.legal = a.strategy === "ZI-U" ? [cMin, vMax] : a.role === "buyer" ? [cMin, a.val] : [a.val, vMax];
    a.menu = gridMenu(a.legal[0], a.legal[1], low, gridStep);
    if (!a.menu.length) throw new Error(`trader ${a.aid}: empty price menu for legal range ${a.legal}`);
  }
  let bids = [], asks = [], pend = -1, t = 0, rejectedPosts = 0;
  const records = [];
  const accept = (i, p) => {
    const a = agents[i];
    if (pend !== i || !a || !a.menu.includes(p)) { rejectedPosts++; return null; }
    pend = -1; return a;
  };
  const market = {
    postBid(i, p) { const a = accept(i, p); if (a && a.role === "buyer") bids.push([p, a.aid]); },
    postAsk(i, p) { const a = accept(i, p); if (a && a.role === "seller") asks.push([p, a.aid]); },
    bestBid: () => undefined, bestAsk: () => undefined,   // sealed: the book is never visible
  };
  const world = { W: 0, H: 0, census: () => [0, 0], emptyNear: () => [], moveTo: () => {}, market };
  const ctx = { cur: 0, backendCalls: 0, params: {} };   // no LLM seam: P4 refuses LLM traders in the call market
  const policy = (i) => {
    const a = agents[i];
    pend = i;
    return `${a.role === "buyer" ? "b" : "a"} ${a.menu[Math.floor(a.rng() * a.menu.length)]}`;
  };
  let last = null;
  const scalars = () => ({ period: records.length, efficiency: last ? round(last.efficiency) : null,
    mean_efficiency: records.length ? round(meanOf(records.map((r) => r.efficiency))) : null,
    cleared: last ? last.cleared : null, m_star: last ? last.mStar : null,
    price: last ? last.price : null, ce_price: cePrice });
  return {
    kind: "call", spatial: false, agents, ctx, imports: makeImports(ctx, agents, world, policy),
    meta: () => ({ model: "call", institution: "call", cell_kind: "categorical", ce_price: cePrice, max_surplus: maxSurplus,
      k, Q, grid: { low, step: gridStep }, strategies: agents.map((a) => a.strategy) }),
    records: () => records.map((r) => ({ ...r })),
    rejectedPosts: () => rejectedPosts,
    snapshot: () => ({ t, events: [], scalars: scalars() }),
    tick(stepFn) {
      t++;
      bids = []; asks = [];
      for (const a of agents) { a.active = true; a.surplus = 0; }
      for (let i = 0; i < agents.length; i++) { ctx.cur = i; stepFn(); pend = -1; }
      const res = clearCall(bids, asks, { Q, k });
      for (const aid of res.buyers) { const a = agents[aid]; a.surplus = a.val - res.price; a.active = false; }
      for (const aid of res.sellers) { const a = agents[aid]; a.surplus = res.price - a.val; a.active = false; }
      const gains = agents.reduce((s, a) => s + a.surplus, 0);
      last = { period: records.length, cleared: res.cleared, mStar: res.mStar, price: res.price, gains,
        efficiency: maxSurplus ? gains / maxSurplus : null };
      records.push(last);
      const events = res.cleared ? Array.from({ length: res.cleared }, () => ({ t, kind: "trade", price: res.price })) : [];
      return { t, events, scalars: scalars() };
    },
  };
}

// ================================================================================================
// Axtell firm-formation — a NON-spatial network model, mirror of ports/endojs/models/axtell_firms.mjs
// (itself a mirror of models/axtell_firms.py). Heterogeneous agents with local increasing returns to
// effort O(E)=aE+bE^β and EQUAL profit sharing; equal sharing makes a large firm's per-member payoff
// insensitive to any one member's effort, so effort collapses to free-riding, agents migrate, and
// large firms decline — a right-skewed firm-size distribution over perpetual micro-churn. Like zi, the
// confined guest is a pure actuator: each activation it asks the host for an action and posts the
// agent's chosen effort as a market `bid`; the HOST — the authority-root firm registry — commits the
// agent's (firm, effort) transition inside its `postBid` capability handler. Economics are verbatim-
// equivalent to the endojs/py oracle (production / utility / golden-section BestResponse / candidates).
function axtell({ seed = 42, n = 400 } = {}) {
  const P = { a: 1.0, b: 1.0, beta: 2.0, neighborsPerAgent: 2, initialEffort: 0.5,
              optTol: 1e-10, utilTol: 1e-12 };
  const MAX_PERIODS = 40;
  const setup = mulberry32(seed >>> 0);   // one stream for theta, neighbours, and activation order

  // pure economic primitives (Schuler / py oracle)
  const production = (E) => P.a * E + P.b * E ** P.beta;
  const utility = (theta, e, others, size) => {
    if (!(theta >= 0 && theta <= 1) || !(e >= 0 && e <= 1) || size <= 0) return -Infinity;
    const income = production(e + others) / size;
    if (income < 0) return -Infinity;
    return income ** theta * (1 - e) ** (1 - theta);
  };
  const optimalEffort = (theta, others, size) => {   // golden-section on [0,1], argmax over {0, interior, 1}
    let lo = 0, hi = 1; const g = (Math.sqrt(5) - 1) / 2;
    let x1 = hi - g * (hi - lo), x2 = lo + g * (hi - lo);
    const f = (e) => utility(theta, e, others, size);
    while (hi - lo > P.optTol) {
      if (f(x1) < f(x2)) { lo = x1; x1 = x2; x2 = lo + g * (hi - lo); }
      else { hi = x2; x2 = x1; x1 = hi - g * (hi - lo); }
    }
    const cs = [0, (lo + hi) / 2, 1], vs = cs.map(f); let b = 0; for (let i = 1; i < 3; i++) if (vs[i] > vs[b]) b = i; return cs[b];
  };

  // per-agent records + firm registry (aid 0..n-1). x/y are unused placeholders so View.here() works.
  const rec = [];
  for (let aid = 0; aid < n; aid++) {
    const pool = []; for (let i = 0; i < n; i++) if (i !== aid) pool.push(i);
    const neighbors = [];
    for (let k = 0; k < P.neighborsPerAgent && pool.length; k++) { const idx = Math.floor(setup() * pool.length); neighbors.push(pool[idx]); pool.splice(idx, 1); }
    rec.push({ x: 0, y: 0, theta: setup(), effort: P.initialEffort, firmId: aid, neighbors,
               rng: mulberry32((seed ^ ((aid + 1) * 40503)) >>> 0) });
  }
  let nextFirmId = n;
  const firmMembers = (fid) => { const out = []; for (let i = 0; i < n; i++) if (rec[i].firmId === fid) out.push(i); return out; };
  const firmEffort = (fid) => { let s = 0; for (let i = 0; i < n; i++) if (rec[i].firmId === fid) s += rec[i].effort; return s; };

  const ctx = { cur: 0, backendCalls: 0, params: {} };
  // The decision computed in policy(), COMMITTED in the market.postBid capability handler (mediated
  // actuation): sequential activation means `pend` is set and consumed within one agent's step.
  let pend = { firmId: 0, startup: false, effort: 0.5, done: true };
  const market = {
    // Idempotent per activation: one commit per agent even if a guest were to post more than once
    // (the reference C/Rust guests post exactly once), so `nextFirmId` can't double-increment.
    postBid(i, _p) { if (pend.done) return; const r = rec[i]; r.effort = pend.effort; r.firmId = pend.firmId; if (pend.startup) nextFirmId += 1; pend.done = true; },
    postAsk() {}, bestBid: () => undefined, bestAsk: () => undefined,
  };
  const world = { W: 0, H: 0, census: () => [0, 0], emptyNear: () => [], moveTo: () => {}, market };

  const policy = (i) => {                           // pick the (firm, effort) maximizing welfare; random tie-break
    const me = rec[i];
    const cands = [{ firmId: me.firmId, startup: false }]; const seen = new Set([me.firmId]);
    for (const nb of me.neighbors) { const f = rec[nb].firmId; if (!seen.has(f)) { cands.push({ firmId: f, startup: false }); seen.add(f); } }
    cands.push({ firmId: nextFirmId, startup: true });
    const alts = [];
    for (const c of cands) {
      let others = 0, size;
      if (c.startup) { size = 1; }
      else { const members = firmMembers(c.firmId); for (const m of members) if (m !== i) others += rec[m].effort; size = members.length + (me.firmId === c.firmId ? 0 : 1); }
      const eff = optimalEffort(me.theta, others, size), w = utility(me.theta, eff, others, size);
      alts.push({ c, eff, w });
    }
    let maxW = -Infinity; for (const a of alts) if (a.w > maxW) maxW = a.w;
    const tied = alts.filter((a) => maxW - a.w <= P.utilTol);
    const pick = tied.length === 1 ? tied[0] : tied[Math.floor(me.rng() * tied.length)];
    pend = { firmId: pick.c.firmId, startup: pick.c.startup, effort: pick.eff, done: false };
    return `b ${Math.max(1, Math.round(pick.eff * 1000))}`;   // actuate: post chosen effort as a bid
  };

  let period = 0;
  const firmSizes = () => { const m = new Map(); for (let i = 0; i < n; i++) m.set(rec[i].firmId, (m.get(rec[i].firmId) || 0) + 1); return m; };
  const scal = () => {
    const sizes = firmSizes(); const nF = sizes.size; let largest = 0; for (const v of sizes.values()) if (v > largest) largest = v;
    let se = 0, fr = 0; for (let i = 0; i < n; i++) { se += rec[i].effort; if (rec[i].effort <= 0.05) fr++; }
    let out = 0; for (const f of sizes.keys()) out += production(firmEffort(f));
    return { n_firms: nF, mean_firm_size: round(n / nF), largest_firm_size: largest,
             mean_effort: round(se / n), free_rider_share: round(fr / n), total_output: round(out) };
  };
  return {
    kind: "axtell", spatial: false, agents: rec, ctx, imports: makeImports(ctx, rec, world, policy),
    meta: () => ({ model: "axtell_firms", cell_kind: "categorical" }),
    snapshot: () => ({ t: 0, scalars: scal() }),
    tick(stepFn) {                                  // one reporting period = n asynchronous activations
      for (let a = 0; a < n; a++) { ctx.cur = Math.floor(setup() * n); stepFn(); }
      period += 1;
      return { t: period, events: [], scalars: scal(), done: period >= MAX_PERIODS };
    },
  };
}

// ================================================================================================
// DGA — two-good Sugarscape-with-exchange = a Distributed Genetic Algorithm (Johnson, Caton, Miljkovic
// & Rayamajhee; Epstein & Axtell 1996 ch.4). The LIVE wasm host, faithful to ports/c/dga.c (itself
// verbatim from models/sugarscape_agents.py + models/sugarscape.py). Like the other spatial hosts the
// confined guest is a generic ACTUATOR: policy(i) returns the welfare/gamma-weighted best move ("m X Y"
// or "s") and the guest executes it; the model-level phases (bilateral Market, herding/crossover,
// Basic reservation nudge, metabolism/death, reap, reproduction) run ONCE per tick in `afterAll`, in
// the exact C step order. Canonical config: exchange + reproduction + herding, decisions="rule",
// breeds="basic" — so every reservation markup stays 1.0 and the whole shipped run is the BASIC breed.
// (RNG differs from the C/Python ports — SplitMix64/SHA-512 vs mulberry32 — so a run never numerically
// matches; only its emergent bands do. Fidelity rests on the RNG-free primitives above, which
// viz/check_dga_native.mjs pins against the real Python modules.)
function dga({ width = 50, height = 50, seed = 42, n = 250, split = false,
              crossoverRate = 0.5, breedsFrac = 1, evolveBreed = false } = {}) {
  // crossoverRate (herding copy prob), breedsFrac (% basic at gen-0), evolveBreed (GA-determined breed:
  // seed ~50/50, flip at each birth) now mirror the endojs live engine, so the wasm-live columns honour
  // the same DGA controls. Default (breedsFrac=1, evolveBreed=false, crossoverRate=0.5) is unchanged.
  const W = width, H = height, CROSSOVER = crossoverRate, MAX_UNITS = 50, GROWBACK = 1;
  const rng = mulberry32(seed >>> 0);            // model/setup stream (landscape shuffle, market/herd draws)
  const wrap = (v, m) => ((v % m) + m) % m;
  // The SPLIT supply-chain map is BOUNDED, not toroidal: on the DIAGONAL SW->NE divide a torus wrap
  // forms a 2nd, unintended sugar<->spice seam along the edges (edge agents teleport across it). `nb`
  // returns -1 for an out-of-bounds neighbour when bounded (caller skips it); peaks stays toroidal.
  const bounded = split;
  const nb = (v, dv, m) => { const r = v + dv; return bounded ? (r >= 0 && r < m ? r : -1) : ((r % m) + m) % m; };
  const key = (x, y) => x + "," + y;

  const capS = new Int16Array(W * H), valS = new Int16Array(W * H);
  const capT = new Int16Array(W * H), valT = new Int16Array(W * H);
  const RINGS = [[6, 4], [12, 3], [18, 2], [24, 1]];
  const ringCap = (x, y, peaks) => { let c = 0; for (const [px, py] of peaks) { const d = Math.hypot(x - px, y - py); for (const [r, rc] of RINGS) if (d <= r) { if (rc > c) c = rc; break; } } return c; };
  if (split) {
    // SUPPLY-CHAIN SPLIT map (mirrors SugarscapeModel._build_split_landscape). The field is cut along the
    // SW->NE anti-diagonal (sx+sy==1), but the two mountains sit ON that line — SW quadrant (0.3w,0.7h)
    // and NE quadrant (0.7w,0.3h) — so it bisects each: the NW face yields SUGAR, the SE face (incl. the
    // line) yields SPICE. Both goods sit within a step or two of every hilltop (no needless die-offs). Each
    // patch's cap is the STRONGER of the two mountains (max over both), and every patch yields at most one
    // good (the supply chain). Only the far valleys off the line are empty.
    const hills = [[Math.round(0.30 * W), Math.round(0.70 * H)], [Math.round(0.70 * W), Math.round(0.30 * H)]];
    for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) {
      const r = ringCap(x, y, hills);
      const nw = ((x + 0.5) / W + (y + 0.5) / H) < 1.0;   // NW face of the ridge -> sugar; else spice
      const k = y * W + x;
      capS[k] = nw ? r : 0; valS[k] = capS[k];
      capT[k] = nw ? 0 : r; valT[k] = capT[k];            // sites begin fully grown
    }
  } else {
    // Two-good landscape: sugar peaks NE/SW, spice peaks NW/SE (anti-correlated), same concentric RINGS.
    const sugarPeaks = [[Math.round(0.70 * W), Math.round(0.30 * H)], [Math.round(0.30 * W), Math.round(0.70 * H)]];
    const spicePeaks = [[Math.round(0.30 * W), Math.round(0.30 * H)], [Math.round(0.70 * W), Math.round(0.70 * H)]];
    for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) {
      const k = y * W + x;
      capS[k] = ringCap(x, y, sugarPeaks); valS[k] = capS[k];
      capT[k] = ringCap(x, y, spicePeaks); valT[k] = capT[k];   // sites begin fully grown
    }
  }

  // distributed-GA genome draws (VERBATIM from dga.c draw_*): log-uniform theta/gamma/delta; r = 1/u, u∈[2,50].
  const drawTheta = (r) => Math.exp(r() * (Math.log(5.0) - Math.log(1.25)) + Math.log(1.25));
  const drawGamma = (r) => Math.exp(r() * (Math.log(2.0) - Math.log(0.5)) + Math.log(0.5));
  const drawDelta = (r) => Math.exp(r() * (Math.log(2.0) - Math.log(0.5)) + Math.log(0.5));
  const drawMutRate = (r) => 1.0 / (2 + Math.floor(r() * 49));   // randint(2,50) inclusive

  const scells = []; for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) scells.push([x, y]); shuffle(scells, rng);
  const agents = [], occ = new Map();
  let nextAid = n, births = 0;
  // Gen-0 breed (mirrors _select_basic): evolveBreed → GA-determined, seed ~50/50; else Bernoulli on the
  // basic fraction. Guarded so the default (breedsFrac>=1, no evolve) draws NO extra rng → default run
  // stays exactly as before.
  const selectBasic = () => evolveBreed ? (rng() < 0.5) : (breedsFrac >= 1 ? true : (rng() < breedsFrac));
  for (let i = 0; i < n; i++) {
    const [x, y] = scells[i];
    const isBasic0 = selectBasic();
    const a = {
      aid: i, breed: isBasic0 ? BREED_BASIC : BREED_OPTIMIZER, alive: true, x, y,
      vision: 1 + Math.floor(rng() * 6), m_sugar: 1 + Math.floor(rng() * 4), m_spice: 1 + Math.floor(rng() * 4),
      good_sugar: 5 + Math.floor(rng() * 21), good_spice: 5 + Math.floor(rng() * 21),   // int_in(5,25)
      init_sugar: 0, init_spice: 0,
      theta: drawTheta(rng), mut_rate: drawMutRate(rng), gamma: drawGamma(rng), delta: drawDelta(rng),
      herder: rng() < 0.5, herd_metric: rng() < 0.5 ? 1 : 0,
      n_children: 0, traded: false,
      rng: mulberry32((seed ^ ((i + 1) * 40503)) >>> 0),    // private movement/child-creation stream (POLA)
      has_best: false, best_aid: 0, best_fitness: 0, bp: null,
    };
    a.init_sugar = a.good_sugar; a.init_spice = a.good_spice;   // frozen ε per good
    agents.push(a); occ.set(key(x, y), a);
  }

  const ctx = { cur: 0, backendCalls: 0, params: {} };
  const onRay = (a, c) => onVisionRay(a, c, W, H, bounded);   // the policy's sight; unwrapped on the split map
  const world = { W, H, sugarAt: (x, y) => valS[wrap(y, H) * W + wrap(x, W)],
    census: () => [0, 0], emptyNear: () => [],
    moveTo(i, c) { const a = agents[i]; occ.delete(key(a.x, a.y)); a.x = c.x; a.y = c.y; occ.set(key(c.x, c.y), a); },
    moveCandidate(i, c) { const a = agents[i]; return onRay(a, c) && !occ.has(key(c.x, c.y)); },
    canSee(i, c) { return onRay(agents[i], c); } };

  // policy(i) = Rule-M generalization: score reachable sites, take MAX → NEAREST → the agent's own rng
  //   tie-break. Per breed (as in dga_move_step): OPTIMIZER scores prospective Cobb-Douglas welfare;
  //   BASIC scores gamma-weighted holdings (s+cs)/g + (t+ct)*g. Harvest is afterStep.
  const policy = (i) => {
    const a = agents[i];
    const cands = [[a.x, a.y, valS[a.y * W + a.x], valT[a.y * W + a.x], 0]];
    for (let d = 1; d <= a.vision; d++) for (const [dx, dy] of [[d, 0], [-d, 0], [0, d], [0, -d]]) {
      const nx = nb(a.x, dx, W), ny = nb(a.y, dy, H);
      if (nx < 0 || ny < 0) continue;                   // bounded: out-of-bounds neighbour excluded
      if (nx === a.x && ny === a.y) continue;
      if (occ.has(key(nx, ny))) continue;               // occupied sites excluded
      cands.push([nx, ny, valS[ny * W + nx], valT[ny * W + nx], d]);
    }
    let scored;
    if (a.breed === BREED_OPTIMIZER) {                  // Optimizer: prospective Cobb-Douglas welfare
      scored = cands.map((c) => cobbDouglasWelfare(a.good_sugar + c[2], a.good_spice + c[3], a.m_sugar, a.m_spice));
    } else {                                            // Basic: DEFICIENCY-SEEKING gamma-weighted CES
      // V = (a*(s+cs)^rho + b*(t+ct)^rho)^(1/rho), a=1/(1+g), b=g/(1+g), rho=0.6 (elasticity 2.5). The
      // mild concavity pulls a satiated Basic back toward the divide instead of plowing to the patch
      // margin (which strands + collapses the split map under Leontief). Replaces the linear Eq. 8; the
      // rho=0.6 middle keeps the mean_r self-regulation the full Cobb-Douglas would weaken. Mirrors
      // BasicTwoGoodAgent._choose in models/sugarscape_agents.py (MOVE_RHO).
      const g = a.gamma > 0 ? a.gamma : 1e-6, aw = 1 / (1 + g), bw = g / (1 + g), rho = 0.6;
      scored = cands.map((c) => (aw * ((a.good_sugar + c[2]) ** rho) + bw * ((a.good_spice + c[3]) ** rho)) ** (1 / rho));
    }
    let best = -Infinity; for (const s of scored) if (s > best) best = s;
    let minDist = Infinity; for (let j = 0; j < cands.length; j++) if (scored[j] === best && cands[j][4] < minDist) minDist = cands[j][4];
    const win = []; for (let j = 0; j < cands.length; j++) if (scored[j] === best && cands[j][4] === minDist) win.push(j);
    const p = cands[win.length === 1 ? win[0] : win[Math.floor(a.rng() * win.length)]];
    return (p[0] === a.x && p[1] === a.y) ? "s" : `m ${p[0]} ${p[1]}`;
  };
  // LLM decision seam (node driver only) — movement, same candidate set as policy(). NODE-UP: the LLM
  // sees each option's sugar/spice/distance (DATA only), byte-identical to the python-native describe
  // (models/sugarscape_agents.py two-good: f"sugar={s} spice={t} distance={d}").
  ctx.decide = seamDecideDescribed((i) => {
    const a = agents[i];
    const items = [{ action: "s", desc: `sugar=${valS[a.y * W + a.x]} spice=${valT[a.y * W + a.x]} distance=0` }];
    for (let d = 1; d <= a.vision; d++) for (const [dx, dy] of [[d, 0], [-d, 0], [0, d], [0, -d]]) {
      const nx = nb(a.x, dx, W), ny = nb(a.y, dy, H);
      if (nx < 0 || ny < 0 || (nx === a.x && ny === a.y) || occ.has(key(nx, ny))) continue;
      items.push({ action: `m ${nx} ${ny}`, desc: `sugar=${valS[ny * W + nx]} spice=${valT[ny * W + nx]} distance=${d}` });
    }
    return items;
  });

  const growback = () => {                              // Rule G — both goods regrow toward capacity
    for (let k = 0; k < capS.length; k++) {
      if (valS[k] < capS[k]) { valS[k] += GROWBACK; if (valS[k] > capS[k]) valS[k] = capS[k]; }
      if (valT[k] < capT[k]) { valT[k] += GROWBACK; if (valT[k] > capT[k]) valT[k] = capT[k]; }
    }
  };
  const afterStep = (i) => {                            // harvest BOTH goods at the (post-move) site
    const a = agents[i]; if (!a.alive) return; const k = a.y * W + a.x;
    a.good_sugar += valS[k]; valS[k] = 0;
    a.good_spice += valT[k]; valT[k] = 0;
  };

  // -- model-level phases (afterAll), in the C step order --------------------------------------------
  let periodPrice = NaN, periodExchanges = 0, periodDispersion = NaN;   // + transactions time (units, price SD)
  const vonN = [[1, 0], [-1, 0], [0, 1], [0, -1]];
  const herdFitness = (a) => a.herd_metric === 1 ? a.n_children : a.good_sugar + a.good_spice;
  const marketRun = () => {                             // Rule T — one bilateral trade phase
    const prices = [];
    for (const a of agents) a.traded = false;
    const order = agents.filter((a) => a.alive); shuffle(order, rng);
    for (const a of order) {
      if (!a.alive || a.traded) continue;
      const partners = [];
      for (const [dx, dy] of vonN) { const nx = nb(a.x, dx, W), ny = nb(a.y, dy, H); if (nx < 0 || ny < 0) continue; const o = occ.get(key(nx, ny)); if (o && o.alive && o !== a && !o.traded) partners.push(o); }
      if (!partners.length) continue;
      const b = partners.length === 1 ? partners[0] : partners[Math.floor(rng() * partners.length)];
      if (tradePair(a, b, MAX_UNITS, (p) => prices.push(p))) { a.traded = true; b.traded = true; }
    }
    if (prices.length) { let s = 0; for (const p of prices) s += Math.log(p); periodPrice = Math.exp(s / prices.length); }
    else periodPrice = NaN;
    periodExchanges = prices.length;                    // units settled this tick
    if (prices.length) {                                // population SD of the unit prices (sugarscape.py _price_dispersion)
      const mean = prices.reduce((x, p) => x + p, 0) / prices.length;
      periodDispersion = Math.sqrt(prices.reduce((x, p) => x + (p - mean) ** 2, 0) / prices.length);
    } else periodDispersion = NaN;
  };
  const findByAid = (aid) => { for (const a of agents) if (a.alive && a.aid === aid) return a; return null; };
  const snapBest = (h, src) => { h.has_best = true; h.best_aid = src.aid; h.best_fitness = herdFitness(src);
    h.bp = { theta: src.theta, gamma: src.gamma, delta: src.delta, mut_rate: src.mut_rate, herder: src.herder, herd_metric: src.herd_metric }; };
  const modelHerd = () => {                             // crossover = herding (apply_crossover, Basic keys)
    for (const h of agents) {
      if (!h.alive || !h.herder) continue;
      if (h.has_best) { const live = findByAid(h.best_aid); if (!live || live === h) h.has_best = false; else snapBest(h, live); }
      for (const [dx, dy] of vonN) { const nx = nb(h.x, dx, W), ny = nb(h.y, dy, H); if (nx < 0 || ny < 0) continue; const o = occ.get(key(nx, ny)); if (!o || o === h || !o.alive) continue; const f = herdFitness(o); if (!h.has_best || f > h.best_fitness) snapBest(h, o); }
      if (h.has_best) { const bp = h.bp;
        if (rng() < CROSSOVER) h.theta = bp.theta;
        if (rng() < CROSSOVER) h.gamma = bp.gamma;
        if (rng() < CROSSOVER) h.delta = bp.delta;
        if (rng() < CROSSOVER) h.mut_rate = bp.mut_rate;
        if (rng() < CROSSOVER) h.herder = bp.herder;
        if (rng() < CROSSOVER) h.herd_metric = bp.herd_metric;
      }
    }
  };
  const payMetabolism = () => {                         // single fixed LEONTIEF rule: die if EITHER good depletes
    for (const a of agents) if (a.alive) { a.good_sugar -= a.m_sugar; a.good_spice -= a.m_spice; if (a.good_sugar < 0 || a.good_spice < 0) a.alive = false; }
  };
  const reap = () => {                                  // remove the starved (clears their cells first)
    for (let i = agents.length - 1; i >= 0; i--) { const a = agents[i]; if (!a.alive) { if (occ.get(key(a.x, a.y)) === a) occ.delete(key(a.x, a.y)); agents.splice(i, 1); } }
  };
  const modelReproduce = () => {                        // distributed-GA reproduction (children don't act this tick)
    const snap = agents.length;
    for (let i = 0; i < snap; i++) {
      const p = agents[i];
      if (!p.alive || p.theta <= 0) continue;
      const critS = p.theta * p.init_sugar, critT = p.theta * p.init_spice;
      if (!(p.good_sugar > critS && p.good_spice > critT)) continue;   // can_reproduce
      const ex = [];
      for (const [dx, dy] of vonN) { const nx = nb(p.x, dx, W), ny = nb(p.y, dy, H); if (nx < 0 || ny < 0) continue; if (!occ.has(key(nx, ny))) ex.push([nx, ny]); }
      if (!ex.length) continue;
      const pr = p.rng;                                 // ALL child-creation draws from the parent's stream
      const [bx, by] = ex.length === 1 ? ex[0] : ex[Math.floor(pr() * ex.length)];
      const giftS = Math.trunc(critS / 2.0);            // int() truncation toward zero (critS ≥ 0)
      const giftT = critT / 2.0;
      p.good_sugar -= giftS; p.good_spice -= giftT;
      const childAid = nextAid++;
      // breed flip FIRST (only when evolving), mirroring make_child's draw order. Default (no evolve):
      // childIsBasic = parent's breed with NO extra draw, so the default reproduction stream is unchanged.
      let childIsBasic = (p.breed === BREED_BASIC);
      if (evolveBreed) childIsBasic = mutateBoolean(childIsBasic, p.mut_rate, pr);
      const childR = mutateContinuous(p.mut_rate, p.mut_rate, pr);
      const effR = childR;
      const childTheta = mutateContinuous(p.theta, effR, pr);
      // gamma/delta: a Basic child mutates them; an Optimizer child inherits them LATENT (no draw).
      let childGamma = p.gamma, childDelta = p.delta;
      if (childIsBasic) {
        childGamma = mutateContinuous(p.gamma, effR, pr);
        childDelta = mutateContinuous(p.delta, effR, pr);
      }
      const childHerder = mutateBoolean(p.herder, childR, pr);
      const metricFlip = mutateBoolean(p.herd_metric === 1, childR, pr);
      const c = { aid: childAid, breed: childIsBasic ? BREED_BASIC : BREED_OPTIMIZER, alive: true, x: bx, y: by,
        vision: p.vision, m_sugar: p.m_sugar, m_spice: p.m_spice,
        good_sugar: giftS, good_spice: giftT, init_sugar: giftS, init_spice: giftT,
        theta: childTheta, mut_rate: childR, gamma: childGamma, delta: childDelta,
        herder: childHerder, herd_metric: metricFlip ? 1 : 0,
        n_children: 0, traded: false, rng: mulberry32((seed ^ ((childAid + 1) * 40503)) >>> 0),
        has_best: false, best_aid: 0, best_fitness: 0, bp: null };
      occ.set(key(bx, by), c); agents.push(c);
      p.n_children += 1; births += 1;
    }
  };
  const afterAll = () => {   // C step order: M+harvest (done) → T → herd → Basic Δγ (no-op) → metabolism → reap → reproduce
    marketRun();
    modelHerd();
    for (const a of agents) if (a.alive && a.breed === BREED_BASIC) reservationCheck(a);  // no-op (gamma is GA-determined)
    payMetabolism();
    reap();
    modelReproduce();
  };

  // -- telemetry: the 13 DGA metrics (identical formulas to the Python collectors); non-finite → null --
  const fin = (v) => Number.isFinite(v) ? v : null;
  const giniOf = (xsIn) => { const xs = xsIn.slice().sort((a, b) => a - b); const N = xs.length, t = xs.reduce((a, b) => a + b, 0); if (!N || t === 0) return 0; let cu = 0; for (let j = 0; j < N; j++) cu += (j + 1) * xs[j]; return 2 * cu / (N * t) - (N + 1) / N; };
  const scalars = () => {
    const live = agents.filter((a) => a.alive), pop = live.length;
    const wealth = live.map((a) => a.good_sugar + a.good_spice);
    let sumTheta = 0, sumR = 0, sumGammaBasic = 0, nBasic = 0, nHerder = 0, yTotal = 0;
    for (const a of live) { sumTheta += a.theta; sumR += a.mut_rate; yTotal += a.good_sugar + a.good_spice; if (a.breed === BREED_BASIC) { nBasic++; sumGammaBasic += a.gamma; } if (a.herder) nHerder++; }
    return {
      population: pop,
      average_price: fin(periodPrice),                  // NaN before/without a trade → JSON null
      gini_wealth: fin(round(giniOf(wealth))),
      tfp: fin(pop ? round(yTotal / pop) : 0),
      capital: pop,                                     // GA-framing alias of population
      mean_r: fin(pop ? round(sumR / pop) : 0),
      mean_theta: fin(pop ? round(sumTheta / pop) : 0),
      births,
      basic_share: fin(pop ? round(nBasic / pop) : 0),
      mean_gamma: fin(nBasic ? round(sumGammaBasic / nBasic) : 0),
      herder_share: fin(pop ? round(nHerder / pop) : 0),
      exchanges: periodExchanges,
      price_dispersion: fin(round(periodDispersion)),   // NaN when no unit traded → JSON null
    };
  };
  const frameCells = () => {                            // packed sugar*1000 + spice for sites with sugar+spice>0 (DA9; spice<1000)
    const out = []; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const k = y * W + x, s = valS[k], p = valT[k]; if (s + p > 0) out.push([x, y, s * 1000 + p]); } return out;
  };
  const agentMarkers = () => agents.filter((a) => a.alive).map((a) => [a.x, a.y]);

  // cellKind "scalar", NO legend (DA2 — the viewer's model==="dga" branch computes its own amber↔violet ramp).
  return spatial({ kind: "dga", W, H, agents, ctx, world, policy, seed,
    growback, afterStep, afterAll, cellKind: "scalar", legend: undefined,
    scalars, frameCells, agentMarkers });
}

// -- spatial-model wrapper (schelling, sugarscape): drive + optional growback/afterStep/reap ------
const KIND_LEGEND = { 0: { label: "empty", color: "#1a1d26" }, 1: { label: "type A", color: "#4f9cf9" }, 2: { label: "type B", color: "#f97066" } };
function spatial(o) {
  const { kind, W, H, agents, ctx, world, policy, seed, growback, afterStep, reap, cellKind = "categorical", legend, scalars } = o;
  const rng = mulberry32((seed ^ 0x9e37) >>> 0);
  const frameCells = o.frameCells || (() => agents.filter((a) => a.alive !== false).map((a) => [a.x, a.y, (a.kind ?? 0) + 1]));
  // Models whose `cells` are NOT the agents (sugarscape: cells are the sugar heatmap) supply
  // `agentMarkers` so the viewer can overlay agents on top. Models where agents ARE the cells
  // (schelling) supply none, and no agent layer is emitted.
  const agentMarkers = o.agentMarkers || null;
  return {
    kind, spatial: true, width: W, height: H, agents, ctx, imports: makeImports(ctx, agents, world, policy),
    meta: () => ({ model: kind, grid: { width: W, height: H }, cell_kind: cellKind, legend }),
    frameCells, segregation: kind === "schelling" ? scalars : undefined,
    snapshot: () => ({ t: 0, cells: frameCells(), scalars: scalars(), ...(agentMarkers ? { agents: agentMarkers() } : {}) }),
    tick(stepFn) {
      if (growback) growback();
      const order = agents.map((_, i) => i).filter((i) => agents[i].alive !== false); shuffle(order, rng);
      let moved = 0;
      for (const i of order) { if (agents[i].alive === false) continue; ctx.cur = i; const b = agents[i].x + "," + agents[i].y; stepFn(); if (afterStep) afterStep(i); if (agents[i].alive !== false && b !== agents[i].x + "," + agents[i].y) moved++; }
      if (o.afterAll) o.afterAll();   // one model-level phase after the per-agent loop (DGA market/herd/metabolism/reap/reproduce); other models pass none → unchanged
      return { cells: frameCells(), scalars: scalars(), moved, ...(agentMarkers ? { agents: agentMarkers() } : {}) };
    },
  };
}
