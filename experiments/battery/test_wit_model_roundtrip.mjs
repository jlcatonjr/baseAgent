// test_wit_model_roundtrip.mjs — P0-WIT / P0-MEDIATE round-trip gate (zero spend, no key, no network).
//
// Claim under test: a typed request (wit-model/baseagent-model.wit `request`, f64 lists + the zi record), carrying
// what an in-guest port would send, rebuilds (rebuildAskLine) to EXACTLY the bytes the native port prints
// (ports/c/core/ba_augmented.h: ctx %.4f, desc %d, zi ints, " rule <k>" on ctx/desc only). The guest-side
// rounding is emulated as strtod of the native %.4f token (Number(token)), i.e. the WIT contract "send the double
// nearest your own %.4f text". If this holds for every ASK line the native ports emit, the in-guest leg's prompts
// equal the native leg's byte for byte, because both go through the same mediateAskLine.
//
// 1. Unit edge cases of rebuildAskLine (-0, unrounded rejection, arity, zi rule, s32, tag).
// 2. Every ASK line from every built native port (c, cpp, rust, julia, endojs) x schelling/sugarscape/zi,
//    (+ c dga, for dgadesc), seeds 0-2, 6 steps, stubs empty + hash: parse -> typed -> rebuild == line (byte equality), and
//    mediateAskLine on the rebuilt line yields the same prompt as on the original.
// Run: node experiments/battery/test_wit_model_roundtrip.mjs           (ports must be built; absent ones skip)
import { existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { NATIVE_AUGMENTED, runNativeAugmented, rebuildAskLine, askLineToTyped, mediateAskLine } from "./native_augmented_host.mjs";
import { makeCompareStub } from "./compare_cmd_native.mjs";
import { newAccuracy } from "../../wasm/demo/decision-accuracy.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };

console.log("1. rebuildAskLine edge cases");
{
  const r = (n, tag, val, rule) => rebuildAskLine({ n, req: { tag, val }, rule });
  ok(r(3, "ctx", [0.5, 0.25, 1], 1).line === "ASK 3 0.5000 0.2500 1.0000 rule 1", "ctx renders %.4f + rule suffix");
  ok(r(2, "ctx", [-0, 0.1235], 0).line === "ASK 2 -0.0000 0.1235 rule 0", "-0 renders -0.0000 as C printf does");
  ok(r(2, "ctx", [0.12345, 0.1], 0).error === "ctx-unrounded", "an unrounded ctx value is rejected, not rounded");
  ok(r(2, "ctx", [1 / 3, 0.1], 0).error === "ctx-unrounded", "1/3 (guest forgot to round) is rejected");
  ok(r(2, "ctx", [NaN, 0.1], 0).error === "ctx-num" && r(2, "ctx", [Infinity, 0], 0).error === "ctx-num", "non-finite ctx rejected");
  ok(r(2, "ctx", [2 ** 47 + 0.03125, 0], 0).error === "ctx-num", "a tie-capable magnitude (>=1e9) is rejected");
  ok(r(3, "ctx", [0.5, 0.25], 1).error === "ctx-arity", "ctx arity must equal n");
  ok(r(3, "ctx", [0.5, 0.25, 1], 3).error === "rule-range", "rule must lie in [0,n)");
  ok(r(3, "ctx", [0.5, 0.25, 1], undefined).line === "ASK 3 0.5000 0.2500 1.0000", "rule none -> no suffix");
  ok(r(2, "sugdesc", [4, 1, 3, 2], 0).line === "ASK 2 sugdesc 4 1 3 2 rule 0", "sugdesc renders %d");
  ok(r(2, "sugdesc", [4, 1, 3, 2.5], 0).error === "desc-int", "non-integral descriptor rejected");
  ok(r(2, "dgadesc", [4, 1, 2, 3, 0, 1], 1).line === "ASK 2 dgadesc 4 1 2 3 0 1 rule 1", "dgadesc renders %d");
  ok(r(2, "dgadesc", [4, 1, 2, 3, 0], 1).error === "desc-arity", "dgadesc arity must equal 3n");
  const zq = { role: "buyer", lo: 1, hi: 150, bid: -1, ask: 120, ceiling: 200 };
  ok(r(150, "zi", zq, undefined).line === "ASK 150 zi buyer 1 150 -1 120 200", "zi renders the native line");
  ok(r(150, "zi", zq, 3).error === "zi-rule", "zi carries no rule suffix natively -> rejected");
  ok(r(149, "zi", zq, undefined).error === "zi-range", "zi n must equal hi-lo+1");
  ok(r(150, "zi", { ...zq, role: "admin" }, undefined).error === "zi-role", "zi role is the enum only");
  ok(r(150, "zi", { ...zq, ceiling: 2 ** 31 }, undefined).error === "zi-int", "zi fields are s32");
  ok(r(3, "plain", [], undefined).error === "req-tag", "no plain/unknown variant");
  ok(r(0, "ctx", [], undefined).error === "n-range" && r(5000, "ctx", [], undefined).error === "n-range", "n is host-capped [1,ASK_MAX_N]");
}

console.log("2. every native ASK line round-trips byte-for-byte");
const total = { lines: 0, mismatch: 0, untyped: 0, promptDiff: 0 };
const firstBad = [];
for (const cell of ["c-native", "cpp-native", "rust-native", "julia-native", "endojs-native"]) {
  // dga is deferred (plan, operator 2026-10-02) but c-native/dga is included so the dgadesc form is covered.
  for (const seam of cell === "c-native" ? ["schelling", "sugarscape", "zi", "dga"] : ["schelling", "sugarscape", "zi"]) {
    const reg = NATIVE_AUGMENTED[cell][seam];
    const cmd = reg.cmd.includes("/") ? resolve(ROOT, reg.cmd) : reg.cmd;
    if (reg.cmd.includes("/") && !existsSync(cmd)) { console.log(`  skip ${cell}/${seam} (binary absent)`); continue; }
    const pre = reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p));
    let lines = 0, mism = 0, untyped = 0, pdiff = 0;
    const lastBy = { ctx: null, sugdesc: null, dgadesc: null, zi: null };
    for (const seed of [0, 1, 2]) {
      for (const stub of ["empty", "hash"]) {
        const s = makeCompareStub(stub);
        const seen = [];
        await runNativeAugmented(cmd, [...pre, ...reg.args, "--steps", "6", "--seed", String(seed)], s.backend,
          { observe: { ask: (line, prompt) => seen.push([line, prompt]) } });
        for (const [line, prompt] of seen) {
          lines++;
          const typed = askLineToTyped(line);
          if (!typed) { untyped++; if (firstBad.length < 5) firstBad.push(`${cell}/${seam} untyped: ${line.slice(0, 80)}`); continue; }
          lastBy[typed.req.tag] = line;
          const rb = rebuildAskLine(typed);
          if (rb.line !== line) { mism++; if (firstBad.length < 5) firstBad.push(`${cell}/${seam}: ${line.slice(0, 60)} -> ${rb.line || rb.error}`); continue; }
          // Same prompt bytes through the shared mediator (no-op backend: answer "" -> fallback, nothing else).
          const p2 = mediateAskLine(rb.line, { answer: () => "" }, {}, { asks: 0, accepted: 0, fallbacks: 0, malformed: 0, captures: [], ...newAccuracy() }).prompt;
          if (p2 !== prompt) pdiff++;
        }
      }
    }
    total.lines += lines; total.mismatch += mism; total.untyped += untyped; total.promptDiff += pdiff;
    const tags = Object.entries(lastBy).filter(([, v]) => v).map(([k]) => k).join(",");
    ok(lines > 0 && mism === 0 && untyped === 0 && pdiff === 0, `${cell}/${seam}: ${lines} lines [${tags}] rebuild==native, prompt==native`);
  }
}
for (const b of firstBad) console.log("    " + b);
console.log(`  total: ${total.lines} ASK lines, mismatches=${total.mismatch} untyped=${total.untyped} promptDiff=${total.promptDiff}`);

console.log(`\n${fail === 0 ? "PASS" : "FAIL"} — ${pass} ok, ${fail} failed`);
process.exit(fail === 0 ? 0 : 1);
