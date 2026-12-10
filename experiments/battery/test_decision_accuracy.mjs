// test_decision_accuracy.mjs — validity tests for the battery's ACCURACY measure (zero-spend, no key).
//
// accuracy is scored host-side by wasm/demo/decision-accuracy.mjs (see its header for the definition). This test
// pins the four things that make it valid:
//   1. the scorer's optimal sets on hand-worked cases;
//   2. the native wire format: every rich/described ASK line from every native port ends with " rule <k>", and
//      k is a genuine rule winner (schelling: a move, since the ports ask only unhappy agents; sugarscape: max
//      sugar then nearest; dga: not beaten on every feature by another option);
//   3. dga feature-match validity on the WASM host: the options whose (sugar, spice, distance) equal the rule
//      pick's are compared with the rule's tied winners, recomputed here from the agent's own state (basic,
//      optimizer and evolving breeds; split and two-peak maps). Basic: always equal. Optimizer: Cobb-Douglas
//      welfare is flat at 0 when the agent holds none of one good, so sites with DIFFERENT goods can tie and
//      the feature-match set misses them (measured ~0.07% of optimizer decisions). The set is then a strict
//      SUBSET of the true one, so accuracy can only be understated. Asserted: always a subset; gap <= 0.5%.
//   4. end to end through every host: an ORACLE backend scores 1.0 on schelling, sugarscape and zi on all 11 battery
//      substrates. It answers the optimum from the prompt (sugarscape: Rule M; zi: TAKE), except that for
//      schelling it also applies the rule's happiness threshold (0.55), which the rich prompt does not show.
// Run: node experiments/battery/test_decision_accuracy.mjs        (native ports must be built; see ports/*/)
import { existsSync } from "node:fs";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { optimalSet, scoreDecision, newAccuracy } from "../../wasm/demo/decision-accuracy.mjs";
import { NATIVE_AUGMENTED, runNativeAugmented } from "./native_augmented_host.mjs";
import { runWasmCell, loadComponent } from "./wasm_cell.mjs";
import { runJuliaWasm } from "./julia_wasm_host.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };
const host = await import(pathToFileURL(resolve(ROOT, "wasm/demo/model-hosts.mjs")).href);

// --- 1. scorer unit cases -----------------------------------------------------------------------
console.log("1. scorer");
{
  const s = (spec) => optimalSet(spec);
  let o = s({ kind: "schelling", n: 5, ruleIndex: 0 });
  ok(o.size === 1 && o.isOpt(0) && !o.isOpt(1), "schelling: rule stays -> {0}");
  o = s({ kind: "schelling", n: 5, ruleIndex: 3 });
  ok(o.size === 4 && !o.isOpt(0) && o.isOpt(1) && o.isOpt(4), "schelling: rule moves -> every move option");
  o = s({ kind: "schelling", n: 5, ruleIndex: -1 });
  ok(o.size === 4 && !o.isOpt(0), "schelling: rule moves beyond the listed cells (-1) -> every move option");
  ok(s({ kind: "schelling", n: 5 }) === null, "schelling: no rule index -> undefined");
  o = s({ kind: "described", n: 4, ruleIndex: 1, features: ["4,1", "4,2", "4,2", "3,1"] });
  ok(o.size === 2 && o.isOpt(1) && o.isOpt(2) && !o.isOpt(0), "described: ties = equal features");
  ok(s({ kind: "described", n: 3, ruleIndex: 3, features: ["a", "b", "c"] }) === null, "described: rule index out of range -> undefined");
  o = s({ kind: "take", role: "buyer", lo: 1, hi: 150, bestBid: null, bestAsk: 120 });
  ok(o.size === 31 && o.isOpt(120) && o.isOpt(150) && !o.isOpt(119) && o.n === 150, "take: buyer, profitable ask 120 < value 150 -> [120,150]");
  ok(s({ kind: "take", role: "buyer", lo: 1, hi: 150, bestAsk: 150 }) === null, "take: ask == value is not strictly profitable -> undefined");
  ok(s({ kind: "take", role: "buyer", lo: 1, hi: 150, bestAsk: -1 }) === null, "take: no ask (native -1) -> undefined");
  o = s({ kind: "take", role: "seller", lo: 60, hi: 200, bestBid: 90, bestAsk: null });
  ok(o.size === 31 && o.isOpt(60) && o.isOpt(90) && !o.isOpt(91), "take: seller, profitable bid 90 > cost 60 -> [60,90]");
  const acc = newAccuracy();
  scoreDecision(acc, { kind: "schelling", n: 3, ruleIndex: 0 }, 0);
  scoreDecision(acc, { kind: "schelling", n: 3, ruleIndex: 2 }, 0);
  scoreDecision(acc, { kind: "schelling", n: 3 }, 0);   // undefined: not counted
  ok(acc.accN === 2 && acc.agree === 1 && Math.abs(acc.chanceSum - (1 / 3 + 2 / 3)) < 1e-12, "accumulator: counts only defined decisions; chance = |opt|/n");
}

// --- 2. native wire format + rule-pick validity -------------------------------------------------
console.log("2. native ports: ' rule <k>' suffix and rule-pick validity");
function scanNative(sub, seam, seed = 4, steps = 6) {
  const reg = NATIVE_AUGMENTED[sub][seam];
  const cmd = reg.cmd.includes("/") ? resolve(ROOT, reg.cmd) : reg.cmd;
  const pre = reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p));
  return new Promise((res, rej) => {
    const child = spawn(cmd, [...pre, ...(reg.args || []), "--steps", String(steps), "--seed", String(seed), "--augmented"],
      { stdio: ["pipe", "pipe", "inherit"] });
    const st = { lines: 0, suffixed: 0, bad: [] };
    createInterface({ input: child.stdout }).on("line", (line) => {
      if (!line.startsWith("ASK ")) return;
      st.lines++;
      const p = line.trim().split(/\s+/);
      const n = +p[1];
      if (p[p.length - 2] === "rule") {
        st.suffixed++;
        const k = +p[p.length - 1], body = p.slice(0, -2);
        if (!(k >= 0 && k < n)) st.bad.push(`k=${k} n=${n}`);
        else if (seam === "schelling" && k < 1) st.bad.push(`schelling rule stays (k=0) on an unhappy-only seam`);
        else if (seam === "sugarscape" || seam === "dga") {
          const nf = seam === "dga" ? 3 : 2, f = body.slice(3).map(Number);
          const opt = (j) => f.slice(j * nf, j * nf + nf);
          const [sk, tk, dk] = nf === 3 ? opt(k) : [opt(k)[0], 0, opt(k)[1]];
          for (let j = 0; j < n; j++) {
            const [sj, tj, dj] = nf === 3 ? opt(j) : [opt(j)[0], 0, opt(j)[1]];
            const better = nf === 2
              ? (sj > sk || (sj === sk && dj < dk))                                          // Rule M, exactly
              : (sj >= sk && tj >= tk && dj <= dk && (sj > sk || tj > tk || dj < dk));      // dominated on every feature
            if (better) { st.bad.push(`option ${j} [${opt(j)}] beats rule pick ${k} [${opt(k)}]`); break; }
          }
        }
      }
      child.stdin.write("-1\n");   // fail closed: the run follows the rule exactly
    });
    child.on("error", rej);
    child.on("close", () => res(st));
  });
}
for (const sub of ["c-native", "cpp-native", "rust-native", "julia-native", "endojs-native"]) {
  for (const seam of ["schelling", "sugarscape", "dga"]) {
    const reg = NATIVE_AUGMENTED[sub][seam];
    if (reg.cmd.includes("/") && !existsSync(resolve(ROOT, reg.cmd))) { ok(false, `${sub} ${seam}: binary not built`); continue; }
    const st = await scanNative(sub, seam);
    ok(st.lines > 0 && st.suffixed === st.lines, `${sub} ${seam}: ${st.suffixed}/${st.lines} ASK lines carry ' rule <k>'`);
    ok(st.bad.length === 0, `${sub} ${seam}: every rule pick is a rule winner` + (st.bad.length ? ` (${st.bad.length} bad; first: ${st.bad[0]})` : ""));
  }
}

// --- 3. dga: feature-match set == the rule's exact tied winners (WASM host, agent state known) ----
console.log("3. dga feature-match set vs the rule's exact tie set (WASM host)");
const { cobbDouglasWelfare, BREED_OPTIMIZER } = host._dgaInternals;
const WASI = (await (await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-stub.mjs")).href)).buildWasiImports({ full: true })).imports;
function exactWinners(a, feats) {   // independent restatement of model-hosts.mjs dga policy() scoring
  const rows = feats.map((f) => f.match(/sugar=(-?\d+) spice=(-?\d+) distance=(\d+)/).slice(1).map(Number));
  let score;
  if (a.breed === BREED_OPTIMIZER) score = rows.map(([s, t]) => cobbDouglasWelfare(a.good_sugar + s, a.good_spice + t, a.m_sugar, a.m_spice));
  else {
    const g = a.gamma > 0 ? a.gamma : 1e-6, aw = 1 / (1 + g), bw = g / (1 + g), rho = 0.6;
    score = rows.map(([s, t]) => (aw * ((a.good_sugar + s) ** rho) + bw * ((a.good_spice + t) ** rho)) ** (1 / rho));
  }
  let best = -Infinity; for (const v of score) if (v > best) best = v;
  let near = Infinity; rows.forEach(([, , d], j) => { if (score[j] === best && d < near) near = d; });
  return new Set(rows.map((r, j) => j).filter((j) => score[j] === best && rows[j][2] === near));
}
for (const cfg of [
  { label: "basic, split", split: true },
  { label: "basic, two-peak", split: false },
  { label: "optimizer, split", split: true, breedsFrac: 0 },
  { label: "optimizer, two-peak", split: false, breedsFrac: 0 },
  { label: "evolving breeds, split", split: true, evolveBreed: true },
]) {
  let decisions = 0, mismatch = 0, notSubset = 0, ruleOutside = 0, first = null;
  for (const seed of [1, 2, 3]) {
    const backend = { answer: () => "x" };                      // always invalid: the run follows the rule
    const world = host.createWorld("dga", { seed, backend, split: cfg.split, breedsFrac: cfg.breedsFrac ?? 1, evolveBreed: !!cfg.evolveBreed });
    const decide = world.ctx.decide;
    world.ctx.decide = (i, ruleAction, ...rest) => {
      const d = decide(i, ruleAction, ...rest);
      if (d && d.accuracy) {
        decisions++;
        const fm = optimalSet(d.accuracy), ex = exactWinners(world.agents[i], d.accuracy.features);
        if (!ex.has(d.ruleIndex)) ruleOutside++;
        const idx = [...Array(d.accuracy.n).keys()];
        const same = fm && idx.every((j) => fm.isOpt(j) === ex.has(j));
        if (!fm || !idx.every((j) => !fm.isOpt(j) || ex.has(j))) notSubset++;
        if (!same) { mismatch++; if (!first) first = { feats: d.accuracy.features, rule: d.ruleIndex, exact: [...ex] }; }
      }
      return d;
    };
    const make = await loadComponent("wasm/wasm-artifacts/rust-augmented-transpiled");
    const inst = await make({ ...WASI, ...world.imports });
    for (let t = 0; t < 8; t++) world.tick(() => inst.step());
  }
  ok(decisions > 0 && ruleOutside === 0, `dga ${cfg.label}: rule pick is an exact winner in all ${decisions} decisions`);
  ok(notSubset === 0, `dga ${cfg.label}: feature-match set is always a subset of the exact tie set`);
  const gap = decisions ? mismatch / decisions : 1;
  ok(gap <= 0.005, `dga ${cfg.label}: feature-match set == exact tie set in ${decisions - mismatch}/${decisions} (gap ${(100 * gap).toFixed(3)}%)`
    + (first ? `; first gap: ${JSON.stringify(first).slice(0, 160)}` : ""));
}

// --- 4. oracle end to end: accuracy 1.0 where the prompt carries the optimum ----------------------
console.log("4. oracle backend through every host (11 substrates)");
function oracle(p) {
  let m;
  if ((m = p.match(/You are a (buyer|seller) in a continuous double auction\. Public state: best bid=(\S+), best ask=(\S+), ceiling=\d+\.\nReply with ONLY a single integer between (\d+) and (\d+)/))) {
    const [, role, bid, ask, lo, hi] = m;
    if (role === "buyer" && ask !== "None" && +ask < +hi) return String(Math.max(+lo, +ask));
    if (role === "seller" && bid !== "None" && +bid > +lo) return String(Math.min(+hi, +bid));
    return lo;
  }
  if (p.startsWith("Choose ONE option.") && !p.includes("spice=")) {        // sugarscape Rule M
    const rows = p.split("\n").slice(2).map((l) => ({ k: +l.split(":")[0], s: +/sugar=(-?\d+)/.exec(l)[1], d: +/distance=(\d+)/.exec(l)[1] }));
    let b = rows[0]; for (const r of rows) if (r.s > b.s || (r.s === b.s && r.d < b.d)) b = r; return String(b.k);
  }
  if (p.startsWith("Pick the option with the highest same-kind fraction")) { // schelling: stay iff happy (0.55)
    const f0 = +/0: STAY \(fraction ([\d.]+)\)/.exec(p)[1], n = p.split("\n").length - 1;
    return (f0 >= 0.55 || n === 1) ? "0" : "1";
  }
  return "0";
}
const backend = { answer: oracle };
const WASM_DIRS = { "python-wasm": "python-augmented-transpiled", "c-wasm": "ccpp-augmented-transpiled",
  "cpp-wasm": "cxx-augmented-transpiled", "rust-wasm": "rust-augmented-transpiled", "endojs-wasm": "endojs-augmented-transpiled" };
for (const seam of ["schelling", "sugarscape", "zi"]) {
  for (const [sub, dir] of Object.entries(WASM_DIRS)) {
    const { world } = await runWasmCell({ dir: "wasm/wasm-artifacts/" + dir, seam, seed: 5, ticks: 6, backend });
    const c = world.ctx;
    ok(c.accN > 0 && c.agree === c.accN, `${sub} ${seam}: oracle accuracy ${c.agree}/${c.accN}`);
  }
  const j = await runJuliaWasm(seam, 5, 6, backend);
  ok(j.accN > 0 && j.agree === j.accN, `julia-wasm ${seam}: oracle accuracy ${j.agree}/${j.accN}`);
  for (const sub of ["c-native", "cpp-native", "rust-native", "julia-native", "endojs-native"]) {
    const reg = NATIVE_AUGMENTED[sub][seam];
    const cmd = reg.cmd.includes("/") ? resolve(ROOT, reg.cmd) : reg.cmd;
    const pre = reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p));
    const r = await runNativeAugmented(cmd, [...pre, ...(reg.args || []), "--steps", "6", "--seed", "5"], backend);
    ok(r.accN > 0 && r.agree === r.accN, `${sub} ${seam}: oracle accuracy ${r.agree}/${r.accN}`);
  }
}

console.log(`\n${fail === 0 ? "PASS" : "FAIL"} — ${pass} ok, ${fail} failed`);
process.exit(fail === 0 ? 0 : 1);
