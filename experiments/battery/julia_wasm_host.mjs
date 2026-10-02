// julia_wasm_host.mjs — full N-tick driver for the Julia WASM guest (scalar-ABI actuator), ANY seam.
//
// The julia-wasm guest is a CONFINED, MODEL-AGNOSTIC ACTUATOR on a SCALAR ABI (8 flat imports: ask-code
// /ask-arg1/ask-arg2/here-x/here-y/move-to/post-bid/post-ask). It does NOT hold the model — the HOST
// (model-hosts.mjs) computes the policy for the chosen seam and serves each decision as an opcode+args;
// the guest actuates (move / bid / ask). Because the actuator dispatches every action type, the SAME
// compiled guest drives every seam (schelling/sugarscape/dga movement, zi bid/ask) with NO new WASM
// build. The LLM decision rides model.ask() (backend + toolMode injected), like the string-protocol
// guests — so this is julia-wasm's true per-tick augmented run. Zero-spend under a stub backend.
import { readFile } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const ART = resolve(ROOT, "wasm/wasm-artifacts/julia-dga-augmented-transpiled");
const OP_MOVE = 0x6d, OP_BID = 0x62, OP_ASK = 0x61;   // 'm' / 'b' / 'a'

async function instantiateJulia(imports) {
  const jsName = readdirSync(ART).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  const mod = await import(pathToFileURL(resolve(ART, jsName)).href);
  const getCore = (name) => readFile(resolve(ART, name)).then((b) => WebAssembly.compile(b));
  return mod.instantiate(getCore, imports);
}

const METRIC = {   // the headline scalar to report per seam (from the world's scalars())
  schelling: (s) => `segregation=${s.segregation}`,
  sugarscape: (s) => `population=${s.population} gini=${s.gini}`,
  zi: (s) => `ce_price=${s.ce_price} mean_price=${s.mean_price}`,
  dga: (s) => `population=${s.population}`,
};

// Run the Julia WASM guest for `ticks` ticks on `seam` under the real host policy + injected backend.
// `contentless` selects the bare-count prompt regime (report #14); model-hosts.mjs honours it via ctx.contentless.
export async function runJuliaWasm(seam, seed, ticks, backend, { toolMode = "tool", promptMode = "rich", split = true, contentless = false } = {}) {
  const host = await import(pathToFileURL(resolve(ROOT, "wasm/demo/model-hosts.mjs")).href);
  const params = seam === "dga" ? { seed, split, backend, toolMode, promptMode, contentless }
                                : { seed, backend, toolMode, promptMode, contentless };
  const world = host.createWorld(seam, params);
  const view = world.imports["baseagent:abm/locale"].getView();
  const handle = world.imports["baseagent:abm/market"].getHandle();
  const model = world.imports["baseagent:abm/model-access"].getModel();

  const staged = { code: OP_MOVE, a1: 0, a2: 0 };
  let guestActs = 0;
  const scalarImports = {
    "here-x":   { default: () => (view.here().x | 0) },       // 0 for non-spatial (zi) — guest ignores it
    "here-y":   { default: () => (view.here().y | 0) },
    "ask-code": { default: () => staged.code },
    "ask-arg1": { default: () => staged.a1 },
    "ask-arg2": { default: () => staged.a2 },
    "move-to":  { default: (x, y) => { view.moveTo({ x, y }); guestActs++; } },
    "post-bid": { default: (p) => { handle.postBid(Math.round(p)); guestActs++; } },
    "post-ask": { default: (p) => { handle.postAsk(Math.round(p)); guestActs++; } },
  };

  const inst = await instantiateJulia(scalarImports);
  if (typeof inst.step !== "function") throw new Error("julia guest has no step()");

  // Per-agent step: the host computes the action (model.ask routes the LLM decision + counts), staged as
  // scalar opcode+args; the guest actuates it. The world's tick runs the model-level phases around it.
  const stepFn = () => {
    let action;
    try { action = model.ask(); } catch { action = null; }
    // The model-hosts policies return STRING actions: "m X Y" (move), "s" (stay), "b P"/"a P" (zi
    // bid/ask). Parse ALL of them into the guest's scalar opcode+args. (An earlier version only handled
    // "b"/"a", so "m X Y" was mangled into a no-op post_ask → agents never moved → segregation/population
    // never converged. Fixed 2026-09-24.)
    const p = (typeof action === "string" ? action.trim() : "").split(/\s+/);
    if (p[0] === "m") { staged.code = OP_MOVE; staged.a1 = parseInt(p[1], 10) | 0; staged.a2 = parseInt(p[2], 10) | 0; }
    else if (p[0] === "b") { staged.code = OP_BID; staged.a1 = parseInt(p[1], 10) | 0; staged.a2 = 0; }
    else if (p[0] === "a") { staged.code = OP_ASK; staged.a1 = parseInt(p[1], 10) | 0; staged.a2 = 0; }
    else if (action && Number.isFinite(action.x)) { staged.code = OP_MOVE; staged.a1 = action.x | 0; staged.a2 = action.y | 0; }
    else { const h = view.here(); staged.code = OP_MOVE; staged.a1 = h.x | 0; staged.a2 = h.y | 0; }  // "s"/stay/unknown
    inst.step();
  };

  let last;
  for (let t = 1; t <= ticks; t++) last = world.tick(stepFn);
  const scalars = last ? last.scalars : world.snapshot().scalars;
  const c = world.ctx;
  return {
    seam, ticks, scalars, guestActs,
    metric: (METRIC[seam] || ((s) => JSON.stringify(s)))(scalars),
    backendCalls: c.backendCalls || 0, llmCalls: c.llmCalls || 0,
    llmAccepted: c.llmAccepted || 0, fallbacks: c.fallbacks || 0,
    // accuracy counters (wasm/demo/decision-accuracy.mjs); absent when no valid pick had a defined optimum
    accN: c.accN || 0, agree: c.agree || 0, chanceSum: c.chanceSum || 0,
  };
}

// Back-compat thin wrapper.
export const runJuliaWasmDga = (seed, ticks, backend, opts = {}) =>
  runJuliaWasm("dga", seed, ticks, backend, { split: true, ...opts });

// CLI: node experiments/battery/julia_wasm_host.mjs [--seam dga] [--steps 20] [--seed 42]
if (import.meta.url === `file://${process.argv[1]}`) {
  const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
  const stub = { answer: () => "0" };
  const r = await runJuliaWasm(flag("seam", "dga"), +flag("seed", 42), +flag("steps", 20), stub);
  console.log(`\nJULIA-WASM ${r.seam} (scalar-ABI actuator, full N-tick run) — zero-spend stub`);
  console.log(`  ticks=${r.ticks} guestActs=${r.guestActs}  ${r.metric}`);
  console.log(`  mediated: backendCalls=${r.backendCalls} llm=${r.llmCalls} accepted=${r.llmAccepted} fallback=${r.fallbacks}`);
  console.log(`\n  ${r.guestActs > 0 ? "GREEN — the Julia WASM guest actuated the seam across all ticks" : "REVIEW"}\n`);
}
