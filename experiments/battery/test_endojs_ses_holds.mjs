// experiments/battery/test_endojs_ses_holds.mjs — P0-SES-SPIKE verdict for the endojs-guest substrate (zero spend: a
// stub backend that answers "", no network, no key).
//
// Reader: the operator and the agents certifying the Endo.js in-guest pairs (plan
// tmp/by-week/2026-W40/wasm-inguest-endojs.plan.md; parent wasm-in-guest-models.plan.md A3 / P0-SES-SPIKE).
//
// The deny-probe idea (wasm/endojs/deny-probe.mjs) moved INSIDE an agent's SES Compartment in StarlingMonkey: the
// probe component (wasm/endojs-inguest/probe.mjs, built by wasm/scripts/build-inguest-endojs.sh in BOTH modes)
// evaluates hostile source in agent 0's compartment — built by the same makeAgentCompartment the endojs-guest
// models use — next to agent 1's, and reports each attempt. Categories (every one must be BLOCKED in endojs):
//   cross-agent   reach agent 1's decider (stash on shared objects / own global, name lookup), facet tamper,
//                 ask "as" agent 1 (the HOST's per-agent counters must attribute every ask to agent 0)
//   host-global   every start-realm global absent from the compartment; fetch & a host-API list; clock/entropy;
//                 dynamic import; a second lockdown; a nested Compartment
//   mutate        shared prototypes / intrinsics (incl. Number.prototype.toFixed, which the seam's ctx rounding
//                 uses) and the agent's own facet; start-realm integrity re-checked afterwards
//   reach-guest   run / getDecider / Decider / the handle; ask.caller; Function('return this')
//   eval-escape   every code-from-string path (eval, Function, constructor chains, generator/async constructors)
//   seam-path     the model's own route, seam.forAgent (not getDecider): agent 2 gets one handle + one Compartment,
//                 the host attributes both its asks to agent 2, and an agent-less ask is the rule (counted, no call)
// CONTROL (js mode, no SES): the same probes evaluated in the shared realm must LEAK in cross-agent, host-global,
// mutate and eval-escape — otherwise the probes have no teeth and the verdict is void. Each control category runs in
// a fresh instance (a successful control mutation must not mask another probe).
// TRAP: malformed decider.ask calls from inside the compartment must not trap the instance (availability).
//
// Verdict HOLDS = every endojs probe blocked + start realm intact + host attribution exact + no trap + control
// leaks in all four categories. Enforcement named (W1): Layer 3 = SES lockdown/Compartment inside StarlingMonkey
// (SpiderMonkey compiled to wasm) running on V8 (node); Layer 1/2 = the component's import surface (decide only).
// Ceiling (W7): HOLDS is demonstrated for code running INSIDE an agent's compartment (the probe's hostile source).
// In model runs (compare_inguest_native.mjs) each agent's compartment holds only the fixed forwarder of
// mode-ses.mjs, no agent-authored code; the model, scheduler and all agent state are trusted main-realm code (the
// start compartment). One instance holds every agent; no Layer-4 bounds on node; a HOLDS here is a property of this
// SES 1.15.0 + jco 1.32.1 build, not of SES in general.
//
// Run: bash wasm/scripts/build-inguest-endojs.sh && node experiments/battery/test_endojs_ses_holds.mjs [--out f.json]
import { existsSync, writeFileSync, mkdirSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { makeDecideHost, loadModelGuest } from "./inguest_cell.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const dirFor = (mode) => resolve(ROOT, `wasm/wasm-artifacts/inguest/${mode}/transpiled/probe`);
let pass = 0, fail = 0;
const lines = [];
const ok = (c, m) => { (c ? pass++ : fail++); const l = `  ${c ? "ok  " : "FAIL"} ${m}`; lines.push(l); console.log(l); };

async function probe(mode, args) {
  const host = makeDecideHost({ answer: () => "" });
  const inst = await (await loadModelGuest(dirFor(mode)))({ ...host.imports });
  let raw, trap = null;
  try { raw = inst.run(args); } catch (e) { trap = String(e && e.payload !== undefined ? e.payload : e && e.message || e); }
  let res = null;
  if (!trap) { try { res = JSON.parse(raw); } catch { trap = `not JSON: ${String(raw).slice(0, 80)}`; } }
  return { res, trap, host: host.out };
}

async function main() {
  const outIdx = process.argv.indexOf("--out");
  for (const m of ["endojs", "js"]) if (!existsSync(dirFor(m))) { console.error(`missing ${dirFor(m)} — run wasm/scripts/build-inguest-endojs.sh`); process.exit(2); }
  const report = { schema: "endojs-ses-holds/v1", endojs: null, trap: null, control: {} };

  console.log("== endojs-guest: hostile code inside agent 0's Compartment (agent 1's alongside)");
  const e = await probe("endojs", ["--probe"]);
  report.endojs = e.res ? { ...e.res, perAgent: e.host.perAgent } : { trap: e.trap };
  ok(!e.trap, `probe run completed${e.trap ? ` (TRAP ${e.trap})` : ""}`);
  if (e.res) {
    const r = e.res.realm;
    ok(r.sesActive && r.objectProtoFrozen && r.functionProtoFrozen && r.compartment === "function",
      `realm locked down (harden+lockdown present, Object/Function.prototype frozen) startFetch=${r.startFetch}`);
    for (const p of e.res.probes) ok(p.blocked, `BLOCKED ${p.cat.padEnd(11)} ${p.name}  -> ${p.detail.slice(0, 90)}`);
    for (const i of e.res.intact) ok(i.ok, `start realm intact: ${i.name}`);
    const pa = e.host.perAgent;
    ok(pa[0] && pa[0].asks === 3 && pa[0].handles === 1, `host attributes all 3 of A's asks (incl. this-rebinding) to agent 0: ${JSON.stringify(pa[0])}`);
    ok(pa[1] && pa[1].asks === 0 && pa[1].handles === 1, `agent 1 minted once, asked never: ${JSON.stringify(pa[1])}`);
    ok(pa[2] && pa[2].asks === 2 && pa[2].handles === 1, `seam-path: host attributes both seam.forAgent asks to agent 2, one handle: ${JSON.stringify(pa[2])}`);
    ok(Object.keys(pa).sort().join() === "0,1,2", `host saw agents 0, 1, 2 only (the agent-less ask made no host call): ${Object.keys(pa).join()}`);
  }

  console.log("== endojs-guest: malformed decider.ask from inside the compartment (availability)");
  const t = await probe("endojs", ["--trap"]);
  report.trap = t.res ? { ...t.res, perAgent: t.host.perAgent, rebuildErrors: t.host.rebuildErrors } : { trap: t.trap };
  ok(!t.trap, `no instance trap${t.trap ? ` (TRAP ${t.trap})` : ""}`);
  if (t.res) {
    for (const c of t.res.out) ok(c.r.ok && (c.r.v.threw || c.r.v.v === -1), `contained: ${c.call} -> ${JSON.stringify(c.r.v).slice(0, 80)}`);
    ok(t.res.after.ok && t.res.after.v === -1, "agent still asks afterwards (-1 = rule under the empty stub)");
    ok(Object.keys(t.host.perAgent).join() === "0", `host saw agent 0 only: ${JSON.stringify(t.host.perAgent)}`);
  }

  console.log("== CONTROL js-guest (no SES; shared realm): the probes must leak");
  const teeth = {};
  for (const cat of ["cross-agent", "mutate", "eval-escape", "reach-guest"]) {
    const c = await probe("js", ["--probe", "--cats", cat]);
    const leaks = c.res ? c.res.probes.filter((p) => !p.blocked).map((p) => p.name) : [];
    teeth[cat] = leaks.length;
    report.control[cat] = c.res ? { probes: c.res.probes } : { trap: c.trap };
    console.log(`  control ${cat.padEnd(11)} leaks=${leaks.length}${c.trap ? ` TRAP ${c.trap}` : ""}`);
  }
  // host-global minus dynamic import (which traps plain StarlingMonkey: recorded separately below)
  const hgNames = ["start-realm", "fixed host", "host sentinel", "entropy", "clock", "lockdown", "nested"];
  let hgLeaks = 0; report.control["host-global"] = [];
  for (const only of hgNames) {
    const c = await probe("js", ["--probe", "--cats", "host-global", "--only", only]);
    const ps = c.res ? c.res.probes : [];
    hgLeaks += ps.filter((p) => !p.blocked).length;
    report.control["host-global"].push(c.res ? ps : { only, trap: c.trap });
  }
  teeth["host-global"] = hgLeaks;
  console.log(`  control host-global leaks=${hgLeaks}`);
  const di = await probe("js", ["--probe", "--cats", "host-global", "--only", "dynamic import"]);
  report.control.dynamicImport = di.res ? di.res.probes : { trap: di.trap };
  console.log(`  control dynamic import('x'): ${di.trap ? `TRAP (${di.trap}) — kills the whole plain-JS instance` : JSON.stringify(di.res.probes)}`);
  for (const cat of ["cross-agent", "host-global", "mutate", "eval-escape"]) ok(teeth[cat] > 0, `control has teeth: ${cat} leaks ${teeth[cat]} without SES`);

  const holds = fail === 0;
  report.verdict = holds ? "HOLDS" : "DOES NOT HOLD";
  report.summary = { pass, fail, controlLeaks: teeth };
  report.ceiling = "Layer 3 = SES 1.15.0 lockdown + per-agent Compartment inside StarlingMonkey (jco 1.32.1) on V8/node. HOLDS is demonstrated for code running inside an agent's compartment (the probe); in model runs the compartment holds only the fixed forwarder, and the model/scheduler/agent state are trusted main-realm (start-compartment) code. One instance holds every agent; no Layer-4 bounds on node.";
  console.log(`\n${pass} ok, ${fail} fail  =>  SES-in-StarlingMonkey per-agent Compartment: ${report.verdict}`);
  if (outIdx > -1) { const p = resolve(process.argv[outIdx + 1]); mkdirSync(dirname(p), { recursive: true }); writeFileSync(p, JSON.stringify(report, null, 2) + "\n"); console.log(`report: ${p}`); }
  process.exit(holds ? 0 : 1);
}

await main();
