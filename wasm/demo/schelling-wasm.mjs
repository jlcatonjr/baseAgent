// wasm/demo/schelling-wasm.mjs — the capstone: a real Schelling ABM whose AGENT DECISION runs as a
// confined WASM component (the validated C augmented-agent), mediated by the Capability-Manager host.
//
// This is the whole thesis, running: a model owns the world (grid, RNG, a mediated model backend);
// each agent's step is the SAME wasm component, driven per-agent by the host, which mints that agent's
// scoped capabilities (locale/rng/market/model-access) at call time. The component reaches the world
// ONLY through those imports — it never holds the grid or the backend. The run emits a
// baseagent-trace/v1 trace the D3 viewer renders unchanged.
//
//   node wasm/demo/schelling-wasm.mjs <transpiled-component-dir> [--width 30 --height 30 --ticks 40]
//
// The component is the operator-built, jco-transpiled C component (WASI-free → only the 4 capability
// imports). Validated in-session against wasm/wasm-artifacts/ccpp-augmented-transpiled.
import { resolve } from "node:path";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { pathToFileURL } from "node:url";

const arg = process.argv[2] || "wasm/wasm-artifacts/ccpp-augmented-transpiled";
const opt = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? Number(process.argv[i + 1]) : d; };
const W = opt("width", 30), H = opt("height", 30), TICKS = opt("ticks", 40), SEED = opt("seed", 42);

// ---- the model-owned world (authority root; the component never sees this) ----------------------
const rng = mulberry32(SEED >>> 0);
const cells = [];
for (let x = 0; x < W; x++) for (let y = 0; y < H; y++) cells.push([x, y]);
shuffle(cells, rng);
const density = 0.80, nAgents = Math.round(W * H * density);
const agents = [];                       // {kind, x, y}
const occ = new Map();                   // "x,y" -> agent index
for (let i = 0; i < nAgents; i++) {
  const [x, y] = cells[i];
  const a = { kind: i < nAgents / 2 ? 0 : 1, x, y, rng: mulberry32((SEED ^ (i * 2654435761)) >>> 0) };
  agents.push(a); occ.set(x + "," + y, i);
}
let cur = 0;                             // the host's "current agent" — set before each component.step()
let backendCalls = 0;
const backend = { answer: () => { backendCalls++; return "stay"; } };  // mediated; HOST-only (never in the guest's world)

// ---- neighbourhood + grid ops the host-minted view exposes (POLA: counts, not neighbours) --------
const wrap = (v, n) => ((v % n) + n) % n;
function censusFor(a) {                   // same/other occupied Moore neighbours vs THIS agent's kind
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
function moveTo(a, ai, cell) {
  occ.delete(a.x + "," + a.y);
  a.x = cell.x; a.y = cell.y; occ.set(a.x + "," + a.y, ai);
}

// ---- the Component-Model host: resource classes + accessors, all bound to the CURRENT agent ------
class View {
  here() { const a = agents[cur]; return { x: a.x, y: a.y }; }
  census(_tag) { return censusFor(agents[cur]); }            // host owns the kind (POLA); tag ignored
  emptyCells() { return emptyNear(agents[cur]); }
  resourceAt() { return 0; }
  moveTo(c) { moveTo(agents[cur], cur, c); }
}
class StreamHandle { next() { return agents[cur].rng(); } intBelow(n) { return Math.floor(agents[cur].rng() * n) >>> 0; } }
class Handle { postBid() {} postAsk() {} bestBid() { return undefined; } bestAsk() { return undefined; } myFill() { return undefined; } }
class Model { ask() { return backend.answer(); } }           // mediated; throws would be the err path
// wasi stubs so this also drives a std-based component (Rust); the WASI-free C component ignores them.
const { wasiImports } = await import("../harness/wasi-stub.mjs");
const imports = {
  ...wasiImports,
  "baseagent:abm/locale": { View, getView: () => new View() },
  "baseagent:abm/rng": { StreamHandle, getStream: () => new StreamHandle() },
  "baseagent:abm/market": { Handle, getHandle: () => new Handle() },
  "baseagent:abm/model-access": { Model, getModel: () => new Model() },
};

// ---- instantiate the real wasm component + drive the population ----------------------------------
const dir = resolve(arg);
const jsName = readdirSync(dir).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
const mod = await import(pathToFileURL(resolve(dir, jsName)).href);
const getCore = async (name) => WebAssembly.compile(await readFile(resolve(dir, name)));
const inst = typeof mod.instantiate === "function" ? await mod.instantiate(getCore, imports) : mod;
if (typeof inst.step !== "function") { console.error("component has no step() export"); process.exit(2); }

function meanSameKindFraction() {
  let sum = 0, n = 0;
  for (const a of agents) { const [s, o] = censusFor(a); if (s + o) { sum += s / (s + o); n++; } }
  return n ? sum / n : 0;
}
function frameCells() { return agents.map((a) => [a.x, a.y, a.kind + 1]); }

const trace = { schema: "baseagent-trace/v1", model: "schelling-wasm", seed: SEED,
  grid: { width: W, height: H }, cell_kind: "categorical",
  legend: { 0: { label: "empty", color: "#1a1d26" }, 1: { label: "type A", color: "#4f9cf9" }, 2: { label: "type B", color: "#f97066" } },
  frames: [], series: {} };
const seg = [], moves = [];
function record(t) { const s = meanSameKindFraction(); seg.push(round(s));
  trace.frames.push({ t, cells: frameCells(), scalars: { segregation: round(s) } }); }

record(0);
for (let t = 1; t <= TICKS; t++) {
  const order = agents.map((_, i) => i); shuffle(order, rng);
  let moved = 0;
  for (const ai of order) { cur = ai; const before = agents[ai].x + "," + agents[ai].y;
    inst.step(); if (before !== agents[ai].x + "," + agents[ai].y) moved++; }
  moves.push(moved); record(t);
}
trace.series.segregation = seg;

const outPath = "viz/samples/wasm-schelling.trace.json";
await mkdir("viz/samples", { recursive: true });
await writeFile(outPath, JSON.stringify(trace));

console.log(`agents=${nAgents} grid=${W}x${H} ticks=${TICKS}`);
console.log(`segregation: ${seg[0]} -> ${seg[seg.length - 1]}  (moves last tick: ${moves[moves.length - 1]})`);
console.log(`mediated model.ask() calls (through the host): ${backendCalls}`);
console.log(`trace -> ${outPath} (frames=${trace.frames.length})`);
const rose = seg[seg.length - 1] > seg[0] + 0.15;
console.log(rose ? "PASS — Schelling segregation emerged; agent decisions ran as a confined WASM component."
                 : "NOTE — segregation did not rise as expected; check params.");
process.exit(rose ? 0 : 1);

function mulberry32(s) { return () => { s |= 0; s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function shuffle(a, r) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } }
function round(v) { return Math.round(v * 1e4) / 1e4; }
