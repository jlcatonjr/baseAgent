// wasm_cell.mjs — drive ONE seam through a string-ABI WASM guest component (jco-transpiled) under the node host
// (wasm/demo/model-hosts.mjs), with an injected ModelBackend. Split out of paid_cell.mjs so the same code path can
// be exercised OFFLINE with a stub backend (test_cda_failclosed.mjs): this module imports no backend and reads no
// key. The backend is closed over in the host (model-access seam); the guest never holds it.
import { readFile } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");

// Load a transpiled component dir as `(imports) => instance` (instance.step()).
export async function loadComponent(dir) {
  const d = resolve(ROOT, dir);
  const js = readdirSync(d).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  const mod = await import(pathToFileURL(resolve(d, js)).href);
  const getCore = (n) => readFile(resolve(d, n)).then((b) => WebAssembly.compile(b));
  return (imports) => mod.instantiate(getCore, imports);
}

// The LLM cda seam is defined for ZI-C traders only: P4's LLMTrader falls back to a (lazy) ZI-C draw and holds no
// ZIP feed, so an LLM price over a ZI-U / TAKE / ZIP / mixed population would be a hybrid with no Python
// counterpart. Throws (fail closed, before any backend call) for any other strategy.
export function assertCdaSeamStrategy(strategy) {
  const s = strategy ?? "ZI-C";
  if (s !== "ZI-C") throw new Error(`seam cda with a backend is defined for --strategy ZI-C only (got ${JSON.stringify(s)})`);
}

// Run `ticks` ticks of `seam` with `backend`. `dir` is a transpiled component dir; `instantiate` (optional)
// replaces it with any `(imports) => instance` factory (e.g. the Endo.js makeGuest source, for tests).
// `worldOpts` are passed through to createWorld (promptMode, capture, contentless, strategy, ...).
export async function runWasmCell({ dir, instantiate, seam, seed, ticks, backend, worldOpts = {} }) {
  if (seam === "cda" && backend) assertCdaSeamStrategy(worldOpts.strategy);
  const host = await import(pathToFileURL(resolve(ROOT, "wasm/demo/model-hosts.mjs")).href);
  // Fail closed: an error from buildWasiImports (preview2-shim missing, or the F1 refusal when the shim cannot strip
  // the host env/stdio) is re-thrown, never replaced by an empty WASI object that would hide it.
  let WASI;
  try { const w = await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-stub.mjs")).href);
        WASI = (await w.buildWasiImports({ full: true })).imports; }
  catch (e) { throw new Error(`wasm_cell: engine WASI unavailable (refusing to run with none): ${e && e.message ? e.message : e}`); }
  const world = host.createWorld(seam, { seed, backend, toolMode: "tool", ...worldOpts });
  const make = instantiate || (await loadComponent(dir));
  const inst = await make({ ...WASI, ...world.imports });
  let last;
  for (let t = 1; t <= ticks; t++) last = world.tick(() => inst.step());
  return { world, last };
}
