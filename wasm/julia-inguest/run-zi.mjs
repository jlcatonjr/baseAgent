// run-zi.mjs — equivalence check for the in-guest Julia-subset zi core (wasm/julia-inguest/zi_subset.jl) against
// NATIVE Julia (ports/julia/models/zi_traders.jl --augmented), the model it restates. Zero spend: stub answers only.
//
// Both legs see the same decisions through the same canonical line, "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>":
// the native leg prints it on stdout, and the wasm leg's $root."ask-zi" import rebuilds it from its scalar arguments.
// A stub answers each line, and both legs must then print the same END line, byte for byte. Stubs:
//   empty -> -1 (every decision falls back to the rule)
//   last  -> n-1 (the highest price in range)
//   hash  -> sha256(line) mod n (a valid answer keyed on the exact line, so any difference in a decision's inputs
//            changes the trajectory)
//   oob   -> n on every third decision, else as hash (out of range: both legs must fall back to the rule)
// The END line is formatted from the guest's values as Julia prints a Float64: the shortest round-trip digits
// (what JavaScript's String(number) also produces) with ".0" appended to integral values.
//
// Usage: node wasm/julia-inguest/run-zi.mjs [--seeds 0,...,9] [--steps 25] [--stubs empty,last,hash,oob]
// The native leg runs $JULIA (default: julia).
// Build first: bash wasm/scripts/build-inguest-julia.sh
import { readFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { createHash } from "node:crypto";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const SEEDS = flag("seeds", "0,1,2,3,4,5,6,7,8,9").split(",").map(Number);
const STEPS = +flag("steps", "25");
const STUBS = flag("stubs", "empty,last,hash,oob").split(",");
const JULIA = process.env.JULIA || "julia";
const M_OUT = 300; // arena slot of the 4 Float64 results (zi_subset.jl)

const hashIdx = (line, n) => Number(BigInt("0x" + createHash("sha256").update(line).digest("hex").slice(0, 15)) % BigInt(n));
const answer = (stub, line, n, k) => stub === "empty" ? -1 : stub === "last" ? n - 1
  : stub === "oob" && k % 3 === 0 ? n : hashIdx(line, n);
const jfmt = (x) => { const s = String(x); return /[.eEn]/.test(s) ? s : s + ".0"; };  // Julia Float64 repr

async function wasmLeg(seed, stub) {
  const mod = new WebAssembly.Module(readFileSync(resolve(ROOT, "wasm/wasm-artifacts/inguest/julia/zi.core.wasm")));
  let asks = 0;
  const inst = new WebAssembly.Instance(mod, { $root: {
    "ask-zi": (role, lo, hi, bid, ask, ceil, _ruleIdx) => {
      asks++;
      const n = hi - lo + 1;
      return answer(stub, `ASK ${n} zi ${role === 0 ? "buyer" : "seller"} ${lo} ${hi} ${bid} ${ask} ${ceil}`, n, asks);
    } } });
  inst.exports.run(seed, STEPS);
  const f = new Float64Array(inst.exports.memory.buffer, inst.exports.arena_base() + 8 * M_OUT, 4);
  return { asks, end: `END ce_price=${jfmt(f[0])} mean_price=${jfmt(f[1])} efficiency=${jfmt(f[2])} trades=${jfmt(f[3])}` };
}

function nativeLeg(seed, stub) {
  return new Promise((res, rej) => {
    const ch = spawn(JULIA, ["--startup-file=no", resolve(ROOT, "ports/julia/models/zi_traders.jl"),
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
  const [w, n] = [await wasmLeg(seed, stub), await nativeLeg(seed, stub)];
  const ok = w.end === n.end && w.asks === n.asks;
  if (!ok) fail++;
  console.log(`${ok ? "PASS" : "FAIL"}  seed=${seed} stub=${stub.padEnd(5)} asks=${w.asks}/${n.asks}  ${w.end}${ok ? "" : `\n      native: ${n.end}`}`);
}
console.log(`\n${fail === 0 ? "ALL PASS" : `${fail} FAILED`} (${SEEDS.length * STUBS.length} cells, ${STEPS} periods)`);
process.exit(fail ? 1 : 0);
