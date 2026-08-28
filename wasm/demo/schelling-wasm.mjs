// wasm/demo/schelling-wasm.mjs — node driver for the capstone: a real Schelling ABM whose AGENT
// DECISION runs as a confined WASM component (the validated C/Rust augmented-agent), mediated by the
// Capability-Manager host. The world + host are shared with the in-browser capstone (schelling-host.mjs).
//
//   node wasm/demo/schelling-wasm.mjs <transpiled-component-dir> [--width 30 --height 30 --ticks 40]
import { resolve } from "node:path";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { createWorld } from "./schelling-host.mjs";

const arg = process.argv[2] || "wasm/wasm-artifacts/ccpp-augmented-transpiled";
const opt = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? Number(process.argv[i + 1]) : d; };
const W = opt("width", 30), H = opt("height", 30), TICKS = opt("ticks", 40), SEED = opt("seed", 42);

const world = createWorld({ width: W, height: H, seed: SEED });

// instantiate the real wasm component with the host imports
const dir = resolve(arg);
const jsName = readdirSync(dir).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
const mod = await import(pathToFileURL(resolve(dir, jsName)).href);
const getCore = async (name) => WebAssembly.compile(await readFile(resolve(dir, name)));
const inst = typeof mod.instantiate === "function" ? await mod.instantiate(getCore, world.imports) : mod;
if (typeof inst.step !== "function") { console.error("component has no step() export"); process.exit(2); }

const trace = { schema: "baseagent-trace/v1", model: "schelling-wasm", seed: SEED,
  grid: { width: W, height: H }, cell_kind: "categorical",
  legend: { 0: { label: "empty", color: "#1a1d26" }, 1: { label: "type A", color: "#4f9cf9" }, 2: { label: "type B", color: "#f97066" } },
  frames: [], series: { segregation: [] } };
function record(t) { const s = world.segregation(); trace.series.segregation.push(s);
  trace.frames.push({ t, cells: world.frameCells(), scalars: { segregation: s } }); }

record(0);
let lastMoved = 0;
for (let t = 1; t <= TICKS; t++) { lastMoved = world.tick(() => inst.step()); record(t); }

const outPath = "viz/samples/wasm-schelling.trace.json";
await mkdir("viz/samples", { recursive: true });
await writeFile(outPath, JSON.stringify(trace));
const seg = trace.series.segregation;
console.log(`agents=${world.nAgents} grid=${W}x${H} ticks=${TICKS}`);
console.log(`segregation: ${seg[0]} -> ${seg[seg.length - 1]}  (moves last tick: ${lastMoved})`);
console.log(`mediated model.ask() calls (through the host): ${world.ctx.backendCalls}`);
console.log(`trace -> ${outPath} (frames=${trace.frames.length})`);
const rose = seg[seg.length - 1] > seg[0] + 0.15;
console.log(rose ? "PASS — Schelling segregation emerged; agent decisions ran as a confined WASM component."
                 : "NOTE — segregation did not rise as expected; check params.");
process.exit(rose ? 0 : 1);
