// wasm/demo/schelling-wasm.mjs — node driver for the wasm-component ABMs: runs a model (schelling /
// sugarscape / zi) whose AGENT DECISION executes inside the confined C/Rust augmented-agent component,
// with the model policy + live params owned by the shared host (model-hosts.mjs). Shared code path
// with the in-browser viewer. Emits a baseagent-trace/v1 trace for the D3 viewer.
//
//   node wasm/demo/schelling-wasm.mjs <transpiled-dir> [--model schelling|sugarscape|zi] [--threshold 0.55] [--ticks 40]
import { resolve } from "node:path";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { createWorld } from "./model-hosts.mjs";

const arg = process.argv[2] || "wasm/wasm-artifacts/ccpp-augmented-transpiled";
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const MODEL = flag("model", "schelling");
const TICKS = +flag("ticks", MODEL === "zi" ? 1500 : 60);
const SEED = +flag("seed", 42);
const params = { seed: SEED, threshold: +flag("threshold", 0.55), n: +flag("n", 400) };

const world = createWorld(MODEL, params);

// instantiate the real wasm component with the host imports
const dir = resolve(arg);
const jsName = readdirSync(dir).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
const mod = await import(pathToFileURL(resolve(dir, jsName)).href);
const getCore = async (name) => WebAssembly.compile(await readFile(resolve(dir, name)));
const inst = typeof mod.instantiate === "function" ? await mod.instantiate(getCore, world.imports) : mod;
if (typeof inst.step !== "function") { console.error("component has no step() export"); process.exit(2); }

const meta = world.meta();
const trace = { schema: "baseagent-trace/v1", model: `${MODEL}-wasm`, seed: SEED, cell_kind: meta.cell_kind,
  ...(meta.grid ? { grid: meta.grid } : {}), ...(meta.legend ? { legend: meta.legend } : {}),
  frames: [], series: {}, events: [] };
function record(delta) {
  if (delta.cells) trace.frames.push({ t: delta.t ?? trace.frames.length, cells: delta.cells, scalars: { ...delta.scalars } });
  for (const [k, v] of Object.entries(delta.scalars || {})) (trace.series[k] ||= []).push(v);
  if (delta.events && delta.events.length) trace.events.push(...delta.events);
}

record(world.snapshot());
let last = null;
for (let t = 1; t <= TICKS; t++) { last = world.tick(() => inst.step()); record(last); }
if (!trace.frames.length) delete trace.frames;
if (!trace.events.length) delete trace.events;

const outPath = `viz/samples/${MODEL}-wasm.trace.json`;
await mkdir("viz/samples", { recursive: true });
await writeFile(outPath, JSON.stringify(trace));
console.log(`model=${MODEL} lang=${arg.match(/(ccpp|rust)/)?.[1] || "?"} ticks=${TICKS}`);
for (const [k, v] of Object.entries(trace.series)) console.log(`  ${k}: ${v[0]} -> ${v[v.length - 1]}`);
console.log(`  mediated model.ask() calls: ${world.ctx.backendCalls}${last && last.moved != null ? `; moved last tick: ${last.moved}` : ""}`);
console.log(`  trace -> ${outPath}`);
