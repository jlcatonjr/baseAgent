// test_failclosed.mjs — conformance test for the FAIL-CLOSED MEDIATION CONTRACT (zero-spend).
//
// The long-term remediation for the native-crash bug: fail-closed is an INVARIANT of the backend seam,
// not each driver's responsibility. This test pins that invariant so it cannot regress:
//   1. the backend's answer() is TOTAL — it never throws (cap / error -> "" + denial accounting);
//   2. every substrate DRIVER completes a cell (degrading to the rule) even when the backend returns ""
//      AND, defense-in-depth, even when a (contract-violating) backend throws.
// Any new driver added to the matrix must be added here. Run: node experiments/battery/test_failclosed.mjs
import { readFile } from "node:fs/promises";
import { readdirSync, existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { makeLedger, makeChatBackend } from "./openrouter_backend.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };

// --- 1. Backend contract: answer() is total (never throws) under cap ------------------------------
{
  const L = makeLedger({ capUSD: 0, perCellCap: 5 });     // capUSD 0 => already tripped
  const b = makeChatBackend("x", 1, 1, L);
  let threw = false, r;
  try { r = b.answer("0: a\n1: b"); } catch { threw = true; }
  ok(!threw && r === "", "chat backend never throws when global cap tripped (returns '')");
  ok(L.deniedKind["global-cap"] === 1, "global-cap denial recorded");

  const L2 = makeLedger({ capUSD: 30, perCellCap: 0 });   // per-cell cap 0 => every call denied
  const b2 = makeChatBackend("x", 1, 1, L2);
  let threw2 = false, r2;
  try { r2 = b2.answer("0: a"); } catch { threw2 = true; }
  ok(!threw2 && r2 === "", "chat backend never throws when per-cell cap hit (returns '')");
  ok(L2.deniedKind["per-cell-cap"] === 1, "per-cell-cap denial recorded");
}

// --- 2. Driver conformance: each driver completes with a backend that returns "" and one that throws
const mockEmpty = { answer: () => "" };                    // the fail-closed sentinel the contract emits
const mockThrow = { answer: () => { throw new Error("boom"); } };  // a contract-violating backend

// native (c-native) via the stdio mediation host
async function nativeDriver(backend) {
  const na = await import(pathToFileURL(resolve(HERE, "native_augmented_host.mjs")).href);
  const bin = resolve(ROOT, "ports/c/build/schelling");
  if (!existsSync(bin)) return "skip";
  const r = await na.runNativeAugmented(bin, ["--steps", "8", "--seed", "1"], backend);
  return r.code === 0 && r.metrics && Number.isFinite(r.metrics.segF);
}
// julia-wasm via the scalar driver
async function juliaDriver(backend) {
  const { runJuliaWasm } = await import(pathToFileURL(resolve(HERE, "julia_wasm_host.mjs")).href);
  const r = await runJuliaWasm("schelling", 1, 6, backend);
  return r.guestActs > 0 && Number.isFinite(r.scalars.segregation);
}
// WASM string guest (c-wasm / ccpp) via the node host
async function wasmDriver(backend) {
  const host = await import(pathToFileURL(resolve(ROOT, "wasm/demo/model-hosts.mjs")).href);
  const dir = resolve(ROOT, "wasm/wasm-artifacts/ccpp-augmented-transpiled");
  if (!existsSync(dir)) return "skip";
  const world = host.createWorld("schelling", { seed: 1, backend, toolMode: "tool" });
  const js = readdirSync(dir).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  const mod = await import(pathToFileURL(resolve(dir, js)).href);
  const inst = await mod.instantiate((n) => readFile(resolve(dir, n)).then((b) => WebAssembly.compile(b)), world.imports);
  let last; for (let t = 1; t <= 6; t++) last = world.tick(() => inst.step());
  return last && Number.isFinite(last.scalars.segregation);
}

for (const [name, drv] of [["native", nativeDriver], ["julia-wasm", juliaDriver], ["wasm", wasmDriver]]) {
  for (const [mk, mb] of [["empty-''", mockEmpty], ["throwing", mockThrow]]) {
    let res;
    try { res = await drv(mb); } catch (e) { res = "CRASH:" + String(e).slice(0, 50); }
    if (res === "skip") { console.log(`  skip ${name} (${mk}) — artifact absent`); continue; }
    ok(res === true, `${name} driver completes + degrades to rule with a ${mk} backend`);
  }
}

console.log(`\nFAIL-CLOSED CONFORMANCE: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
