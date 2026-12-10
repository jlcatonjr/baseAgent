// wasm/harness/run-artifact.mjs — run the Phase-0 conformance checks against an OPERATOR-BUILT,
// jco-transpiled component bundle (Level-2). This is the last mile the gate-clearing scripts call
// after `jco transpile --instantiation`. It reuses the same host (host.mjs) and the same structural
// confinement check (reachableSet) as the in-session mock run, so a real Rust/C/Endo component is
// held to the identical bar.
//
//   node wasm/harness/run-artifact.mjs <transpiled-dir> [--budget N]
//
// NOTE (untestable in the authoring sandbox — no jco): jco's exact export shape is verified on your
// first run. This targets the `--instantiation` form, whose module exports
// `instantiate(getCoreModule, importObject)` and lets host.mjs supply the four imports. If your
// bundle instead exports `step` directly (default jco form), re-transpile with `--instantiation async`
// (see BUILD.md §4) so the host can inject the capabilities.
import { makeHost } from "../host/host.mjs";
import { reachableSet } from "./conformance.mjs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { readdirSync, existsSync } from "node:fs";
import { readFile } from "node:fs/promises";

const dir = process.argv[2];
if (!dir) { console.error("usage: node run-artifact.mjs <transpiled-dir> [--budget N]"); process.exit(2); }
const budgetIx = process.argv.indexOf("--budget");
const budget = budgetIx > -1 ? Number(process.argv[budgetIx + 1]) : null;

// locate the transpiled ES module (jco emits <name>.js in the output dir)
const abs = resolve(dir);
if (!existsSync(abs)) { console.error("no such dir: " + abs); process.exit(2); }
const jsName = readdirSync(abs).find((f) => f.endsWith(".js") && !f.endsWith(".core.js"));
if (!jsName) { console.error("no transpiled .js in " + abs + " (did jco transpile succeed?)"); process.exit(2); }
const mod = await import(pathToFileURL(resolve(abs, jsName)).href);

let backendCalls = 0;
const backend = { answer: (p) => { backendCalls++; return `completion:${p}`; } };
const host = makeHost({ backend, budget, seed: 1 });

// wrap imports to record liveness (which capabilities the guest reached)
const called = new Set();
const instr = {};
for (const [ns, obj] of Object.entries(host.imports)) {
  instr[ns] = {};
  for (const [k, fn] of Object.entries(obj)) instr[ns][k] = (...a) => { called.add(ns); return fn(...a); };
}

// instantiate the guest component with the host imports
async function makeGuest() {
  if (typeof mod.instantiate === "function") {
    const getCore = async (name) => WebAssembly.compile(await readFile(resolve(abs, name)));
    return await mod.instantiate(getCore, instr);
  }
  if (typeof mod.step === "function")
    throw new Error("bundle exports step directly (default jco form) — re-transpile with `--instantiation async` so host.mjs can supply imports (BUILD.md §4).");
  throw new Error("transpiled bundle exposes neither instantiate() nor step().");
}

const results = [];
const ok = (name, cond, detail = "") => results.push({ name, pass: !!cond, detail });
try {
  const guest = await makeGuest();
  const alive = guest.step();
  ok("liveness:step-returns-bool", typeof alive === "boolean");
  ok("liveness:calls-a-capability", called.size > 0, [...called].join(","));
  ok("confinement:backend-unreachable-from-imports", !reachableSet(instr).has(backend));
  const model = host.imports["baseagent:abm/model-access"].getModel();
  ok("mediation:ask-ok-before-revoke", model.ask("p").tag === "ok");
  host.control.revoke();
  ok("mediation:ask-refused-after-revoke", model.ask("p").tag === "err");
} catch (e) {
  ok("instantiate", false, e.message);
}

for (const r of results) console.log(`  ${r.pass ? "PASS" : "FAIL"}  ${r.name}${r.detail ? "  (" + r.detail + ")" : ""}`);
const passed = results.every((r) => r.pass);
console.log(passed ? "\nLevel-2 conformance PASS on the operator artifact." : "\nLevel-2 conformance FAILED.");
process.exit(passed ? 0 : 1);
