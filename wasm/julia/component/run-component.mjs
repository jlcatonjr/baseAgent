// run-component.mjs -- fidelity gate for the GENUINE Component-Model Julia DGA-actuator component.
//
// Instantiates wasm/wasm-artifacts/julia-dga-augmented-transpiled/ (jco --instantiation async output)
// with the eight $root scalar imports wired to a stub host, drives `step()` across every action the
// DGA guest⇄host protocol defines, and asserts the actuator dispatches correctly. This is the Route-W
// Julia analogue of run-julia.mjs (which gates the Route-J1b WasmGC guest): it proves the component's
// ABI round-trips and its confined-actuator logic matches wasm/julia/guest.jl branch-for-branch.
//
//   node wasm/julia/component/run-component.mjs      # from the repo root
//
// Honest ceiling (wasm/julia/FEASIBILITY.md §7.4): the world is SCALAR-decomposed (opcode + int args
// as s32, prices as f64). The host computes the model policy string and serves its parsed parts through
// ask-code / ask-arg1 / ask-arg2; the guest only actuates -- identical confinement contract to the
// other wasm columns, over a scalar ABI instead of the string/resource one.
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ART = path.resolve(HERE, "../../wasm-artifacts/julia-dga-augmented-transpiled");
const ENTRY = path.join(ART, "julia-dga-augmented.js");

// A stub host: holds the "current answer" (opcode + args) and records what the guest actuated.
const host = { code: 0x73, a1: 0, a2: 0, hx: 0, hy: 0, acted: null };
const imports = {
  "here-x":  { default: () => host.hx },
  "here-y":  { default: () => host.hy },
  // ask-code is called before the arg getters each step; it "reads the policy" (here returns the staged opcode).
  "ask-code": { default: () => host.code },
  "ask-arg1": { default: () => host.a1 },
  "ask-arg2": { default: () => host.a2 },
  "move-to":  { default: (x, y) => { host.acted = ["move", x, y]; } },
  "post-bid": { default: (p) => { host.acted = ["bid", p]; } },
  "post-ask": { default: (p) => { host.acted = ["ask", p]; } },
};

async function main() {
  let mod;
  try {
    mod = await import(ENTRY);
  } catch {
    console.error(
      "Julia DGA component not built -- run `bash wasm/scripts/build-julia-component.sh` " +
      "(needs Julia 1.12.x + wasi-sdk clang-18 + wasm-tools + jco), then serve from the repo root.");
    process.exit(2);
  }
  const getCore = (name) => readFile(path.join(ART, name)).then((b) => WebAssembly.compile(b));
  const inst = await mod.instantiate(getCore, imports);

  const run = (h) => {
    Object.assign(host, { hx: 5, hy: 7, a1: 0, a2: 0, acted: null }, h);
    const alive = inst.step();
    return [alive, JSON.stringify(host.acted)];
  };

  const cases = [
    ["move  'm 34 12'", { code: 0x6d, a1: 34, a2: 12 }, [1, '["move",34,12]']],
    ["bid   'b 3'",     { code: 0x62, a1: 3 },           [1, '["bid",3]']],
    ["ask   'a 5'",     { code: 0x61, a1: 5 },           [1, '["ask",5]']],
    ["die   'd'",       { code: 0x64 },                   [0, "null"]],
    ["stay  's'",       { code: 0x73 },                   [1, "null"]],
    ["stay  unknown",   { code: 0x3f },                   [1, "null"]],
  ];
  let ok = true;
  for (const [name, h, exp] of cases) {
    const [alive, acted] = run(h);
    const pass = alive === exp[0] && acted === exp[1];
    ok = ok && pass;
    console.log(`${pass ? "ok  " : "FAIL"} ${name}: step()=${alive} acted=${acted}  (expect ${exp[0]} / ${exp[1]})`);
  }
  console.log(ok
    ? "GATE PASS: genuine Julia Component-Model DGA actuator -- all branches round-trip the Canonical ABI."
    : "GATE FAIL: actuator dispatch mismatch.");
  process.exit(ok ? 0 : 1);
}
main();
