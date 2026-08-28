// wasm/demo/schelling-host.mjs — the Schelling world + Component-Model host, SHARED by the node
// driver (schelling-wasm.mjs) and the in-browser capstone (index.html). Browser-safe (no node
// built-ins). Builds the model-owned world and the jco-shaped import object (resource classes +
// accessors) that a real augmented-agent WASM component binds; the host mints each agent's scoped
// capabilities at call time via a `currentAgent` cursor (one component instance serves the population).
import { wasiImports } from "../harness/wasi-stub.mjs";

export function mulberry32(s) {
  return () => { s |= 0; s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
function shuffle(a, r) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } }
const round = (v) => Math.round(v * 1e4) / 1e4;

export function createWorld({ width = 30, height = 30, seed = 42, density = 0.80 } = {}) {
  const W = width, H = height;
  const rng = mulberry32(seed >>> 0);
  const cells = [];
  for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) cells.push([x, y]);
  shuffle(cells, rng);
  const nAgents = Math.round(W * H * density);
  const agents = [], occ = new Map();
  for (let i = 0; i < nAgents; i++) {
    const [x, y] = cells[i];
    agents.push({ kind: i < nAgents / 2 ? 0 : 1, x, y, rng: mulberry32((seed ^ (i * 2654435761)) >>> 0) });
    occ.set(x + "," + y, i);
  }
  const ctx = { cur: 0, backendCalls: 0 };
  const wrap = (v, n) => ((v % n) + n) % n;

  function censusFor(a) {
    let same = 0, other = 0;
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
      if (!dx && !dy) continue;
      const j = occ.get(wrap(a.x + dx, W) + "," + wrap(a.y + dy, H));
      if (j === undefined) continue;
      if (agents[j].kind === a.kind) same++; else other++;
    }
    return [same, other];
  }
  function emptyNear(a, radius = 6) {
    const out = [];
    for (let dx = -radius; dx <= radius; dx++) for (let dy = -radius; dy <= radius; dy++) {
      const x = wrap(a.x + dx, W), y = wrap(a.y + dy, H);
      if (!occ.has(x + "," + y)) out.push({ x, y });
    }
    return out;
  }
  function moveTo(ai, cell) { const a = agents[ai]; occ.delete(a.x + "," + a.y); a.x = cell.x; a.y = cell.y; occ.set(a.x + "," + a.y, ai); }

  // Component-Model host: resource classes + accessors, all bound to the CURRENT agent (ctx.cur).
  class View {
    here() { const a = agents[ctx.cur]; return { x: a.x, y: a.y }; }
    census() { return censusFor(agents[ctx.cur]); }           // host owns the kind (POLA); tag ignored
    emptyCells() { return emptyNear(agents[ctx.cur]); }
    resourceAt() { return 0; }
    moveTo(c) { moveTo(ctx.cur, c); }
  }
  class StreamHandle { next() { return agents[ctx.cur].rng(); } intBelow(n) { return Math.floor(agents[ctx.cur].rng() * n) >>> 0; } }
  class Handle { postBid() {} postAsk() {} bestBid() { return undefined; } bestAsk() { return undefined; } myFill() { return undefined; } }
  class Model { ask() { ctx.backendCalls++; return "stay"; } }  // mediated; HOST-only (never in the guest's world)

  const imports = {
    ...wasiImports,
    "baseagent:abm/locale": { View, getView: () => new View() },
    "baseagent:abm/rng": { StreamHandle, getStream: () => new StreamHandle() },
    "baseagent:abm/market": { Handle, getHandle: () => new Handle() },
    "baseagent:abm/model-access": { Model, getModel: () => new Model() },
  };

  function meanSameKindFraction() {
    let sum = 0, n = 0;
    for (const a of agents) { const [s, o] = censusFor(a); if (s + o) { sum += s / (s + o); n++; } }
    return n ? sum / n : 0;
  }
  const frameCells = () => agents.map((a) => [a.x, a.y, a.kind + 1]);

  // advance one tick: for each agent (shuffled), set cur, call the guest's step(); returns #moved.
  function tick(stepFn) {
    const order = agents.map((_, i) => i); shuffle(order, rng);
    let moved = 0;
    for (const ai of order) { ctx.cur = ai; const b = agents[ai].x + "," + agents[ai].y; stepFn(); if (b !== agents[ai].x + "," + agents[ai].y) moved++; }
    return moved;
  }

  return { width: W, height: H, seed, nAgents, agents, imports, ctx, tick, meanSameKindFraction, frameCells, segregation: () => round(meanSameKindFraction()) };
}
