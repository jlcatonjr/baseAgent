// wasm/demo/model-hosts.mjs — the Capability-Manager host for the wasm-component ABMs, with the
// MODEL POLICY (Schelling / Sugarscape / ZI / Axtell) and its LIVE PARAMETERS owned here (the authority
// root, doc 01 §3). The confined wasm guest is a generic ACTUATOR: it asks `model.ask()` for an
// action and executes it through its capabilities. `Model.ask` returns the action for the current
// agent per the model policy; the guest never sees the world or the backend.
//
// Action protocol (guest ⇄ host): "m X Y" move, "b P"/"a P" post bid/ask (int price), "d" die, "s" stay.
// Shared by the node driver and the in-browser viewer. Browser-safe (no node built-ins).
import { wasiImports } from "../harness/wasi-stub.mjs";

export function mulberry32(s) {
  return () => { s |= 0; s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
function shuffle(a, r) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } }
const round = (v) => Math.round(v * 1e4) / 1e4;

// ================================================================================================
// Model registry: kind -> builder. The builders are hoisted function declarations, so this map may
// sit here even though they are defined below. Adding a model is one entry (same style as the
// viewer's MATRIX/ENGINES tables) rather than another branch in a dispatch chain. A NULL-prototype
// map so a crafted kind ("toString", "constructor", …) can't resolve an inherited Object member —
// it stays a clean "unknown model" throw, exactly as the former if-chain behaved.
const WORLDS = Object.assign(Object.create(null), { schelling, sugarscape, zi, axtell, compute });
export function createWorld(kind, params = {}) {
  const build = WORLDS[kind];
  if (!build) throw new Error("unknown model: " + kind);
  return build(params);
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

// -- shared capability host (the guest binds these; Model.ask is the per-model policy) ------------
function makeImports(ctx, agents, world, policy) {
  const wrap = (v, n) => ((v % n) + n) % n;
  class View {
    here() { const a = agents[ctx.cur]; return { x: a.x, y: a.y }; }
    census(_t) { return world.census(agents[ctx.cur]); }
    emptyCells() { return world.emptyNear(agents[ctx.cur]); }
    resourceAt(c) { return world.sugarAt ? world.sugarAt(c.x, c.y) : 0; }
    moveTo(c) { world.moveTo(ctx.cur, { x: wrap(c.x, world.W), y: wrap(c.y, world.H) }); }
  }
  class StreamHandle { next() { return agents[ctx.cur].rng(); } intBelow(n) { return Math.floor(agents[ctx.cur].rng() * n) >>> 0; } }
  class Handle {
    postBid(p) { world.market && world.market.postBid(ctx.cur, p); }
    postAsk(p) { world.market && world.market.postAsk(ctx.cur, p); }
    bestBid() { return world.market ? world.market.bestBid() : undefined; }
    bestAsk() { return world.market ? world.market.bestAsk() : undefined; }
    myFill() { return undefined; }
  }
  class Model { ask() { ctx.backendCalls++; return policy(ctx.cur); } }  // the MODEL POLICY (mediated)
  return { ...wasiImports,
    "baseagent:abm/locale": { View, getView: () => new View() },
    "baseagent:abm/rng": { StreamHandle, getStream: () => new StreamHandle() },
    "baseagent:abm/market": { Handle, getHandle: () => new Handle() },
    "baseagent:abm/model-access": { Model, getModel: () => new Model() } };
}

// ================================================================================================
function schelling({ width = 30, height = 30, seed = 42, density = 0.80, threshold = 0.55 } = {}) {
  const W = width, H = height, rng = mulberry32(seed >>> 0);
  const cells = []; for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) cells.push([x, y]); shuffle(cells, rng);
  const n = Math.round(W * H * density), agents = [], occ = new Map();
  for (let i = 0; i < n; i++) { const [x, y] = cells[i]; agents.push({ kind: i < n / 2 ? 0 : 1, x, y, rng: mulberry32((seed ^ (i * 2654435761)) >>> 0) }); occ.set(x + "," + y, i); }
  const ctx = { cur: 0, backendCalls: 0, params: { threshold } };
  const wrap = (v, m) => ((v % m) + m) % m;
  const world = { W, H,
    census(a) { let s = 0, o = 0; for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) { if (!dx && !dy) continue; const j = occ.get(wrap(a.x + dx, W) + "," + wrap(a.y + dy, H)); if (j === undefined) continue; if (agents[j].kind === a.kind) s++; else o++; } return [s, o]; },
    emptyNear(a, r = 6) { const out = []; for (let dx = -r; dx <= r; dx++) for (let dy = -r; dy <= r; dy++) { const x = wrap(a.x + dx, W), y = wrap(a.y + dy, H); if (!occ.has(x + "," + y)) out.push({ x, y }); } return out; },
    moveTo(i, c) { const a = agents[i]; occ.delete(a.x + "," + a.y); a.x = c.x; a.y = c.y; occ.set(a.x + "," + a.y, i); } };
  const policy = (i) => {                       // Schelling rule M with the LIVE tolerance
    const a = agents[i], [s, o] = world.census(a), tot = s + o;
    const happy = tot === 0 || s / tot >= ctx.params.threshold;
    if (happy) return "s";
    const e = world.emptyNear(a); if (!e.length) return "s";
    const pick = e[Math.floor(a.rng() * e.length)];
    return `m ${pick.x} ${pick.y}`;
  };
  const segregation = () => { let sum = 0, c = 0; for (const a of agents) { const [s, o] = world.census(a); if (s + o) { sum += s / (s + o); c++; } } return round(c ? sum / c : 0); };
  return spatial({ kind: "schelling", W, H, agents, ctx, world, policy, seed,
    scalars: () => ({ segregation: segregation() }), legend: KIND_LEGEND });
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
  const world = { W, H, sugarAt,
    census: () => [0, 0], emptyNear: () => [],
    moveTo(i, c) { const a = agents[i]; occ.delete(a.x + "," + a.y); a.x = c.x; a.y = c.y; occ.set(a.x + "," + a.y, i); } };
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
  const market = {
    postBid(i, p) { if (book.ask !== null && p >= book.ask.p) { rec(book.ask.p); book.ask = null; return; } if (book.bid === null || p > book.bid.p) book.bid = { i, p }; },
    postAsk(i, p) { if (book.bid !== null && p <= book.bid.p) { rec(book.bid.p); book.bid = null; return; } if (book.ask === null || p < book.ask.p) book.ask = { i, p }; },
    bestBid() { return book.bid ? book.bid.p : undefined; }, bestAsk() { return book.ask ? book.ask.p : undefined; } };
  function rec(price) { transactions.push(price); allPrices.push(price); events.push({ t, kind: "trade", price }); book.bid = null; book.ask = null; }
  function startPeriod() { book.bid = null; book.ask = null; stale = 0; ptick = 0; }
  const world = { W: 0, H: 0, census: () => [0, 0], emptyNear: () => [], moveTo: () => {}, market };
  const policy = (i) => {                        // ZI-C: random price within the no-loss bound
    const a = agents[i];
    if (a.role === "buyer") { const p = Math.max(1, Math.round(1 + a.rng() * (a.val - 1))); return `b ${p}`; }
    const p = Math.min(ceiling, Math.round(a.val + a.rng() * (ceiling - a.val))); return `a ${p}`;
  };
  const mean = (arr) => (arr.length ? arr.reduce((p, q) => p + q, 0) / arr.length : NaN);
  return {
    kind: "zi", spatial: false, agents, ctx, imports: makeImports(ctx, agents, world, policy),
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
      return { cells: frameCells(), scalars: scalars(), moved, ...(agentMarkers ? { agents: agentMarkers() } : {}) };
    },
  };
}
