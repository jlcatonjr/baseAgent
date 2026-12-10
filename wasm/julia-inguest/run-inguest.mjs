// run-inguest.mjs — equivalence check for the in-guest Julia-subset cores (wasm/julia-inguest/<model>_subset.jl)
// against NATIVE Julia (ports/julia/models/<model>.jl --augmented), the model each one restates. Zero spend: stub
// answers only.
//
// Both legs see the same decisions through the same canonical native ASK line:
//   zi        "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>"
//   schelling "ASK <n> <v0> ... <v_{n-1}> rule <k>"   (values "%.4f"; wire 0 = STAY)
//   sugarscape "ASK <n> sugdesc <sugar0> <dist0> ... rule <k>"
// The native leg prints the line on stdout. The wasm leg's seam import rebuilds it from its scalar arguments and,
// for schelling and sugarscape, from the option values the guest left in its arena. A stub answers each line, and both legs
// must then report the same END line, byte for byte, and the same number of decisions. Stubs:
//   empty -> -1 (every decision falls back to the rule)
//   last  -> n-1 (the last option / the highest price)
//   hash  -> sha256(line) mod n (a valid answer keyed on the exact line, so any difference in a decision's inputs
//            changes the trajectory)
//   oob   -> n on every third decision, else as hash (out of range: both legs must fall back to the rule)
// The END line is formatted from the guest's values as Julia prints a Float64 (jfmt below).
// Schelling's ctx values are rendered with toFixed(4), which breaks exact decimal ties differently from C's %.4f;
// that is safe because every value is a same-kind fraction s/t with t <= 8, and none lands on a 4-decimal tie.
// Platform: schelling's END line depends on the order of a vectorised sum. The port restates the order native Julia
// uses on aarch64 (schelling_subset.jl, sum_like_base); against native Julia on x86-64 a cell can differ in the last
// digit of segF or seg0 without any modelling difference.
//
// Usage: node wasm/julia-inguest/run-inguest.mjs --model zi|schelling|sugarscape [--seeds 0,...,9] [--steps N]
//          [--stubs empty,last,hash,oob]     The native leg runs $JULIA (default: julia).
// Build first: bash wasm/scripts/build-inguest-julia.sh (the scalar cores <model>.scalar.wasm)
import { readFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { createHash } from "node:crypto";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const JULIA = process.env.JULIA || "julia";
// Julia's Float64 repr: the shortest round-trip digits; plain when 1e-4 <= |x| < 1e6 (or x == 0), else "d.ddde±N".
function jfmt(x) {
  if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
  if (!Number.isFinite(x)) return Number.isNaN(x) ? "NaN" : x > 0 ? "Inf" : "-Inf";
  const a = Math.abs(x);
  if (a >= 1e-4 && a < 1e6) { const s = String(x); return /[.e]/.test(s) ? s : s + ".0"; }
  const [m, e] = x.toExponential().split("e");             // shortest digits, as String(x)
  return `${m.includes(".") ? m : m + ".0"}e${+e}`;
}

// Per model: native script, default steps, the seam import (rebuilds the native line; returns the stub's answer),
// and the END line from the guest's result slots. Slot offsets mirror the .jl arena layouts.
const MODELS = {
  zi: {
    script: "ports/julia/models/zi_traders.jl", steps: 25,
    imports: (ask) => ({ "ask-zi": (_agent, role, lo, hi, bid, askq, ceil) => {
      const n = hi - lo + 1;
      return ask(`ASK ${n} zi ${role === 0 ? "buyer" : "seller"} ${lo} ${hi} ${bid} ${askq} ${ceil}`, n);
    } }),
    end: (f) => `END ce_price=${jfmt(f(300))} mean_price=${jfmt(f(301))} efficiency=${jfmt(f(302))} trades=${jfmt(f(303))}`,
  },
  schelling: {
    script: "ports/julia/models/schelling.jl", steps: 40,
    imports: (ask, f) => ({ "ask-ctx": (_agent, n, rule) => {
      const v = []; for (let k = 0; k < n; k++) v.push(f(16 + k).toFixed(4));   // S_CTX = 16
      return ask(`ASK ${n} ${v.join(" ")} rule ${rule}`, n);
    } }),
    end: (f) => `END seg0=${jfmt(f(8))} segF=${jfmt(f(9))}`,                        // M_OUT = 8
  },
  sugarscape: {
    script: "ports/julia/models/sugarscape.jl", steps: 40,
    imports: (ask, _f, i) => ({ "ask-desc": (_agent, n, rule) => {
      const v = []; for (let k = 0; k < 2 * n; k++) v.push(String(i(16 + k)));    // S_FEAT = 16
      return ask(`ASK ${n} sugdesc ${v.join(" ")} rule ${rule}`, n);
    } }),
    end: (f, i) => `END population=${i(8)} gini=${jfmt(f(9))}`,                    // M_OUT = 8
  },
};

const MODEL = flag("model", null);
const spec = MODELS[MODEL];
if (!spec) { console.error(`usage: run-inguest.mjs --model ${Object.keys(MODELS).join("|")} [...]`); process.exit(2); }
const SEEDS = flag("seeds", "0,1,2,3,4,5,6,7,8,9").split(",").map(Number);
const STEPS = +flag("steps", String(spec.steps));
const STUBS = flag("stubs", "empty,last,hash,oob").split(",");

const hashIdx = (line, n) => Number(BigInt("0x" + createHash("sha256").update(line).digest("hex").slice(0, 15)) % BigInt(n));
const answer = (stub, line, n, k) => stub === "empty" ? -1 : stub === "last" ? n - 1
  : stub === "oob" && k % 3 === 0 ? n : hashIdx(line, n);

function wasmLeg(seed, stub) {
  const mod = new WebAssembly.Module(readFileSync(resolve(ROOT, `wasm/wasm-artifacts/inguest/julia/${MODEL}.scalar.wasm`)));
  let asks = 0, inst = null;
  const f = (slot) => new Float64Array(inst.exports.memory.buffer, inst.exports.arena_base() + 8 * slot, 1)[0];
  const i = (slot) => new BigInt64Array(inst.exports.memory.buffer, inst.exports.arena_base() + 8 * slot, 1)[0];
  inst = new WebAssembly.Instance(mod, { $root: spec.imports((line, n) => answer(stub, line, n, ++asks), f, i) });
  inst.exports.run(seed, STEPS);
  return { asks, end: spec.end(f, i) };
}

function nativeLeg(seed, stub) {
  return new Promise((res, rej) => {
    const ch = spawn(JULIA, ["--startup-file=no", resolve(ROOT, spec.script),
      "--augmented", "--seed", String(seed), "--steps", String(STEPS)], { stdio: ["pipe", "pipe", "inherit"] });
    let asks = 0, end = null;
    createInterface({ input: ch.stdout }).on("line", (line) => {
      if (line.startsWith("ASK ")) { asks++; ch.stdin.write(answer(stub, line, +line.split(" ")[1], asks) + "\n"); }
      else if (line.startsWith("END ")) end = line;
    });
    ch.stdin.on("error", () => {});              // EPIPE if the child exits first; its END line decides
    ch.on("error", rej);
    ch.on("close", () => res({ asks, end }));
  });
}

let fail = 0;
for (const seed of SEEDS) for (const stub of STUBS) {
  const [w, n] = [wasmLeg(seed, stub), await nativeLeg(seed, stub)];
  const ok = w.end === n.end && w.asks === n.asks;
  if (!ok) fail++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${MODEL} seed=${seed} stub=${stub.padEnd(5)} asks=${w.asks}/${n.asks}  ${w.end}${ok ? "" : `\n      native: ${n.end}`}`);
}
console.log(`\n${MODEL}: ${fail === 0 ? "ALL PASS" : `${fail} FAILED`} (${SEEDS.length * STUBS.length} cells, ${STEPS} steps)`);
process.exit(fail ? 1 : 0);
