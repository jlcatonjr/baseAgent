// test_driver_convergence.mjs — driver-correctness regression test (zero-spend).
//
// The stub-based fail-closed tests always answered "stay" (index 0), so they never exercised a MOVE and
// missed a real bug: the julia-wasm scalar driver mangled the string action "m X Y" into a no-op post_ask,
// so agents never moved and schelling never converged (segregation stuck at ~0.5). This test drives each
// move-seam driver with a RULE-fallback backend (answer:""->model.ask falls back to the rule's best
// "m X Y" move) and asserts the emergent metric actually CONVERGES — catching any driver that fails to
// apply moves. Run: node experiments/battery/test_driver_convergence.mjs
import { readFile } from "node:fs/promises";
import { readdirSync, existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const RULE = { answer: () => "" };   // empty -> mediation falls back to the rule (the best move), not "stay"
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };

// julia-wasm schelling must converge (segregation well above the ~0.5 random baseline)
{
  const { runJuliaWasm } = await import(pathToFileURL(resolve(HERE, "julia_wasm_host.mjs")).href);
  const r = await runJuliaWasm("schelling", 42, 20, RULE);
  ok(r.scalars.segregation > 0.7, `julia-wasm schelling converges (segregation ${r.scalars.segregation} > 0.7)`);
  const rs = await runJuliaWasm("sugarscape", 42, 15, RULE);
  ok(rs.scalars.population > 0 && rs.scalars.population < 400,
     `julia-wasm sugarscape die-off to carrying capacity (pop ${rs.scalars.population})`);
}

// native c schelling must converge, and at the aligned threshold (0.55) reach the strongly-segregated band
{
  const na = await import(pathToFileURL(resolve(HERE, "native_augmented_host.mjs")).href);
  const bin = resolve(ROOT, "ports/c/build/schelling");
  if (existsSync(bin)) {
    const r = await na.runNativeAugmented(bin, ["--steps", "40", "--seed", "42"], RULE);
    ok(r.metrics.segF > 0.88, `c-native schelling converges at threshold 0.55 (segF ${r.metrics.segF} > 0.88)`);
  } else console.log("  skip c-native (binary absent)");
}

// a WASM string guest (c-wasm) schelling must converge (sanity that the shared path is correct)
{
  const host = await import(pathToFileURL(resolve(ROOT, "wasm/demo/model-hosts.mjs")).href);
  const dir = resolve(ROOT, "wasm/wasm-artifacts/ccpp-augmented-transpiled");
  if (existsSync(dir)) {
    const world = host.createWorld("schelling", { seed: 42, backend: RULE, toolMode: "tool" });
    const js = readdirSync(dir).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
    const mod = await import(pathToFileURL(resolve(dir, js)).href);
    const inst = await mod.instantiate((n) => readFile(resolve(dir, n)).then((b) => WebAssembly.compile(b)), world.imports);
    let last; for (let t = 1; t <= 40; t++) last = world.tick(() => inst.step());
    ok(last.scalars.segregation > 0.7, `c-wasm schelling converges (segregation ${last.scalars.segregation} > 0.7)`);
  } else console.log("  skip c-wasm (artifact absent)");
}

console.log(`\nDRIVER CONVERGENCE: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
