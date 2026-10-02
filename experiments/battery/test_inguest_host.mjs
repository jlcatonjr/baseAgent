// test_inguest_host.mjs — P0-HOST gate (zero spend, no key, no network).
//
// Exercises experiments/battery/inguest_cell.mjs two ways:
//   A. the REAL test component (wasm/inguest-test/, built by wasm/scripts/build-inguest-test.sh): WIT ->
//      wit-bindgen c -> wasi-sdk -> wasm-tools component new -> jco transpile -> host. Proves the import surface,
//      the typed request lowering (Float64Array lists, the zi record, option<u32>), the per-agent handles, the
//      mint cap, the per-guest budget, revocation, guest-side %.4f rounding and its host-side rejection when
//      skipped, PARITY (--no-ask == all-fallback) and fail-closed on a throwing backend.
//      A7: SINGLE-USE — a second run() on one instance returns err "single-use instance" (test component, and the
//      c-schelling model component when built).
//   B. a JS MOCK guest that replays recorded NATIVE transcripts (c-native schelling/sugarscape/zi) as typed asks:
//      the counters (asks, accepted, fallbacks, malformed, accN, agree, chanceSum), the prompt hash and the END
//      metrics must equal runNativeAugmented's on the same transcript (the P0-HOST row's gate).
//   C. JS MOCK guests that FAIL: finish() on a bad END, zero / two / truncated END lines, a guest err (jco
//      ComponentError payload), a trap, an instantiate failure. Each must give code 1, a guestError of the right
//      kind, no END notified to the observer and no metrics.
// What it does NOT show: that any MODEL runs in-guest (the test component is scripted), or any confinement
// beyond the import surface it reads (W1: node/V8, no Layer-4 bounds, one instance holds every agent).
// Run: bash wasm/scripts/build-inguest-test.sh && node experiments/battery/test_inguest_host.mjs
import { existsSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { runInGuestCell, makeDecideHost, loadModelGuest, DECIDE_IFACE } from "./inguest_cell.mjs";
import { NATIVE_AUGMENTED, runNativeAugmented, askLineToTyped } from "./native_augmented_host.mjs";
import { makeCompareStub, parseWorldWit, checkImports } from "./compare_common.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const ART = resolve(ROOT, "wasm/wasm-artifacts/inguest-test");
const DIR = resolve(ART, "transpiled", "inguest-test");
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };
const pick = (m) => [m.ctx, m.sug, m.dga, m.zi, m.sum].join(",");

if (!existsSync(DIR)) {
  console.log("test component not built: run  bash wasm/scripts/build-inguest-test.sh"); process.exit(2);
}

console.log("A0. import surface (read off the binary with wasm-tools; W5)");
{
  let wit = null;
  try { wit = execFileSync("wasm-tools", ["component", "wit", resolve(ART, "inguest-test.component.wasm")], { encoding: "utf8" }); } catch { /* tool absent */ }
  if (wit == null) console.log("  skip wasm-tools absent");
  else {
    const world = wit.slice(wit.indexOf("world root"), wit.indexOf("}", wit.indexOf("world root")));
    const imports = [...world.matchAll(/^\s*import ([^;]+);/gm)].map((m) => m[1]);
    ok(imports.includes("baseagent:model/decide@0.1.0"), `imports decide (${imports.length} imports)`);
    ok(!imports.some((i) => i.startsWith("baseagent:abm")), "no baseagent:abm world import (locale/rng/market/model-access)");
    ok(!imports.some((i) => /^wasi:(sockets|http)\//.test(i)), "no wasi:sockets / wasi:http import");
    ok(/export run: func\(args: list<string>\) -> result<string, string>;/.test(world), "exports run(args) -> result<string,string>");
    const pol = checkImports(parseWorldWit(wit), "c");
    ok(pol.ok && pol.mode === "pinned", `within wasm/allowlists/component-model-guest.json (c set)${pol.outside.length ? " OUTSIDE " + pol.outside.join(" ") : ""}`);
    console.log("    wasi imports: " + imports.filter((i) => i.startsWith("wasi:")).join(" "));
  }
}

const stubs = {};
const run = async (args, stub = "empty", opts = {}) => {
  const s = makeCompareStub(stub); stubs.last = s;
  const lines = [];
  const r = await runInGuestCell({ dir: DIR, args, backend: s.backend, capture: true,
    observe: { ask: (l, p, i, meta) => lines.push({ l, p, i, meta }) }, ...opts });
  return { r, rec: s.finish(), lines };
};

console.log("A1. one round, each request form, stub 'last'");
{
  const { r, rec, lines } = await run(["--rounds", "1"], "last");
  ok(r.code === 0 && r.guestError === null, `run() ok: ${r.endLine}`);
  ok(r.asks === 4 && r.accepted === 4 && r.fallbacks === 0 && rec.calls === 4, `asks=${r.asks} accepted=${r.accepted} backend=${rec.calls}`);
  const want = ["ASK 3 0.3333 0.2500 0.6667 rule 2", "ASK 2 sugdesc 4 1 3 2 rule 0", "ASK 2 dgadesc 4 1 2 3 0 1 rule 1",
    "ASK 150 zi buyer 1 150 -1 120 200"];
  ok(JSON.stringify(lines.map((x) => x.l)) === JSON.stringify(want), "rebuilt lines == the native forms (guest-rounded %.4f ctx)");
  ok(pick(r.metrics) === "2,1,1,150,154", `guest actuated the host's answers (ctx,sug,dga,zi,sum = ${pick(r.metrics)})`);
  // last: ctx 2 in {1,2} hit; sug 1 vs rule 0 (4,1 != 3,2) miss; dga 1 hit; zi 150 in [120,150] hit.
  ok(r.accN === 4 && r.agree === 3, `accuracy accN=${r.accN} agree=${r.agree}`);
  ok(r.accuracyProvenance === "guest-reported", "accuracy labelled guest-reported");
  ok(r.minted === 4 && r.perAgent[0].asks === 1 && r.perAgent[3].handles === 1, "one handle per agent, per-agent counters");
}

console.log("A2. PARITY: all-fallback ('empty') == --no-ask on the decisions");
{
  const e = await run(["--rounds", "3"], "empty");
  const d = await run(["--rounds", "3", "--no-ask"], "empty");
  ok(e.r.fallbacks === 12 && e.r.accepted === 0, `empty: fallbacks=${e.r.fallbacks}`);
  ok(pick(e.r.metrics) === pick(d.r.metrics) && d.r.asks === 0 && d.rec.calls === 0, `picks equal (${pick(d.r.metrics)}); --no-ask made no ask`);
}

console.log("A3. contract violation: unrounded ctx is REJECTED by the host (not rounded)");
{
  const { r, rec } = await run(["--no-round"], "last");
  ok(r.malformed === 1 && r.rebuildErrors["ctx-unrounded"] === 1 && rec.calls === 3, `malformed=${r.malformed} backend=${rec.calls}`);
  ok(r.metrics.ctx === 2 && r.charged === 3, "ctx fell back to the rule; rejected request not charged to the budget");
}

console.log("A4. mint cap (binding on handles), per-guest budget (binding on asks)");
{
  const c = await run(["--rounds", "2", "--agents", "6"], "last", { maxHandles: 3 });
  // round 0 agents 0,1,2,3; round 1 agents 4,5,0,1 -> agents 3,4,5 refused (guest caches the refusal).
  ok(c.r.minted === 3 && c.r.refusedMints === 3 && c.r.metrics.refused === 3, `minted=${c.r.minted} refused=${c.r.refusedMints}`);
  ok(c.r.asks === 5 && c.r.metrics.asked === 5, `only handle holders asked (${c.r.asks})`);
  const b = await run(["--rounds", "3"], "last", { budget: 5 });
  ok(b.r.asks === 12 && b.r.charged === 5 && b.r.budgetDenied === 7 && b.rec.calls === 5, `budget 5: charged=${b.r.charged} denied=${b.r.budgetDenied} backend=${b.rec.calls}`);
  const spread = await run(["--rounds", "3", "--agents", "12"], "last", { budget: 5 });
  ok(spread.r.minted === 12 && spread.rec.calls === 5, "spreading calls over 12 agent ids does not escape the per-guest budget");
}

console.log("A5. revocation");
{
  const pre = makeCompareStub("last");
  const h0 = await run(["--rounds", "2"], "last", { maxHandles: 99 });
  // whole-guest revocation before run: every mint refused, no backend call; picks = the rule (== --no-ask)
  const host = makeDecideHost(pre.backend, {});
  host.control.revoke();
  const make = await loadModelGuest(DIR);
  const w = await import(resolve(ROOT, "wasm/harness/wasi-stub.mjs"));
  const inst = await make({ ...w.wasiImports, ...host.imports });
  const r = host.finish({ ok: inst.run(["--rounds", "2"]) });
  ok(r.refusedMints === 4 && r.asks === 0 && pre.finish().calls === 0, `revoked: refusedMints=${r.refusedMints} asks=${r.asks}`);
  ok(pick(r.metrics) === "2,0,1,77,160", `rule picks (${pick(r.metrics)})`);
  // per-agent revocation mid-run: revoke agent 1 after the first ask
  const s2 = makeCompareStub("last");
  const host2 = makeDecideHost(s2.backend, { observe: { ask: () => host2.control.revokeAgent(1) } });
  const inst2 = await make({ ...w.wasiImports, ...host2.imports });
  const r2 = host2.finish({ ok: inst2.run(["--rounds", "2"]) });
  ok(r2.revokedDenied === 2 && r2.perAgent[1].fallbacks === 2 && r2.accepted === 6, `agent 1 revoked: denied=${r2.revokedDenied} accepted=${r2.accepted}`);
  ok(h0.r.accepted === 8, "control run without revocation accepts all 8");
}

console.log("A6. fail-closed: a throwing backend -> every decision the rule, guest completes");
{
  const r = await runInGuestCell({ dir: DIR, args: ["--rounds", "2"], backend: { answer: () => { throw new Error("boom"); } } });
  ok(r.code === 0 && r.fallbacks === 8 && pick(r.metrics) === "2,0,1,77,160", `code=${r.code} fallbacks=${r.fallbacks}`);
  const host = makeDecideHost({ answer: () => "0" }, {});
  ok(!Object.values(host.imports).some((ns) => Object.values(ns).some((v) => v && v.answer)), "no import exposes the backend");
}

console.log("A7. single-use: a second run() on one instance is refused");
{
  const w = await import(resolve(ROOT, "wasm/harness/wasi-stub.mjs"));
  const comps = [["inguest-test", DIR, ["--rounds", "1"]],
    ["c-schelling", resolve(ROOT, "wasm/wasm-artifacts/inguest/c/transpiled/schelling"), ["--steps", "2", "--seed", "1", "--no-ask"]]];
  for (const [name, dir, args] of comps) {
    if (!existsSync(dir)) { console.log(`  skip ${name} (not built)`); continue; }
    const make = await loadModelGuest(dir);
    const host = makeDecideHost(makeCompareStub("empty").backend, {});
    const inst = await make({ ...w.wasiImports, ...host.imports });
    const first = inst.run(args);
    let second = null;
    try { second = { ok: inst.run(args) }; } catch (e) { second = { err: e && e.payload !== undefined ? e.payload : String(e) }; }
    ok(typeof first === "string" && first.startsWith("END ") && second.err !== undefined && /single-use instance/.test(second.err),
      `${name}: first run ok, second run err ${JSON.stringify(second.err ?? second.ok)}`);
  }
}

console.log("B. mock-guest replay of native transcripts == runNativeAugmented counters");
for (const seam of ["schelling", "sugarscape", "zi"]) {
  const reg = NATIVE_AUGMENTED["c-native"][seam];
  const bin = resolve(ROOT, reg.cmd);
  if (!existsSync(bin)) { console.log(`  skip c-native/${seam} (binary absent)`); continue; }
  for (const stub of ["last", "hash"]) {
    const ns = makeCompareStub(stub);
    const asks = []; let end = null;
    const nat = await runNativeAugmented(bin, [...reg.args, "--steps", "6", "--seed", "3"], ns.backend,
      { observe: { ask: (l) => asks.push(l), end: (l) => { end = l; } } });
    const nrec = ns.finish();
    // The mock guest: replays each recorded line as the typed call a port would make (agent id = line index mod 50).
    const typed = asks.map(askLineToTyped);
    const mock = (imports) => ({
      run: () => {
        const { getDecider } = imports[DECIDE_IFACE];
        const handles = new Map();
        typed.forEach((t, i) => {
          const a = i % 50;
          if (!handles.has(a)) handles.set(a, getDecider(a));
          handles.get(a).ask(t.n, t.req, t.rule);
        });
        return end;
      },
    });
    const gs = makeCompareStub(stub);
    const g = await runInGuestCell({ instantiate: mock, backend: gs.backend });
    const grec = gs.finish();
    const keys = ["asks", "accepted", "fallbacks", "malformed", "accN", "agree", "chanceSum"];
    const diffs = keys.filter((k) => nat[k] !== g[k]);
    if (grec.promptSha !== nrec.promptSha) diffs.push("promptSha");
    if (JSON.stringify(nat.metrics) !== JSON.stringify(g.metrics)) diffs.push("metrics");
    ok(diffs.length === 0 && typed.every(Boolean), `c-native/${seam} ${stub}: ${nat.asks} asks, acc ${g.agree}/${g.accN}` + (diffs.length ? ` DIFF ${diffs}` : ""));
  }
}

console.log("C. mock-guest failures -> code 1, guestError, no END, no metrics");
{
  const failCase = async (name, instantiate, want) => {
    const ends = [];
    const r = await runInGuestCell({ instantiate, backend: makeCompareStub("empty").backend, observe: { end: (l) => ends.push(l) } });
    ok(r.code === 1 && typeof r.guestError === "string" && want.test(r.guestError) && r.endLine === null && ends.length === 0
      && Object.keys(r.metrics).length === 0, `${name}: code=${r.code} guestError=${JSON.stringify(r.guestError)}`);
  };
  const runs = (fn) => async () => ({ run: fn });
  await failCase("bad END (not an END line)", runs(() => "DONE k=1"), /^bad END line: DONE k=1$/);
  await failCase("zero END lines (empty string)", runs(() => ""), /^bad END line: $/);
  await failCase("two END lines", runs(() => "END a=1\nEND a=2"), /^bad END line: END a=1\nEND a=2$/);
  await failCase("END with trailing newline", runs(() => "END a=1\n"), /^bad END line: END a=1\n$/);
  await failCase('truncated END ("END", no fields)', runs(() => "END"), /^bad END line: END$/);
  await failCase('truncated END ("EN")', runs(() => "EN"), /^bad END line: EN$/);
  await failCase("non-string ok value", runs(() => 42), /^bad END line: 42$/);
  await failCase("guest err (ComponentError payload)", runs(() => { const e = new Error("component error"); e.payload = "guest: model entry returned 3"; throw e; }),
    /^guest: model entry returned 3$/);
  await failCase("guest err: single-use", runs(() => { const e = new Error("component error"); e.payload = "guest: single-use instance (run() already called; instantiate a fresh component)"; throw e; }),
    /single-use instance/);
  await failCase("trap (WebAssembly.RuntimeError)", runs(() => { throw new WebAssembly.RuntimeError("unreachable"); }), /^trap: unreachable$/);
  await failCase("instantiate failure (throws)", () => { throw new Error("link error: missing import"); }, /^instantiate: link error: missing import$/);
  await failCase("instantiate failure (rejects)", async () => { throw new Error("compile failed"); }, /^instantiate: compile failed$/);
  await failCase("missing transpiled dir", undefined, /^instantiate: /);
}

console.log(`\n${fail === 0 ? "PASS" : "FAIL"} — ${pass} ok, ${fail} failed`);
process.exit(fail === 0 ? 0 : 1);
