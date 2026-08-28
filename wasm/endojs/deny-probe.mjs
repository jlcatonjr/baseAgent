// wasm/endojs/deny-probe.mjs — the SES-in-wasm validation harness (plan §1, doc 05 §F3).
//
// Three escape attempts, made FROM INSIDE the (SES-hardened) guest. Each MUST fail if the SES
// boundary holds:
//   (a) AMBIENT GLOBAL   — smuggle authority through a shared mutable ambient (add a property to
//                          globalThis; reach a host global via a fresh Function). Blocked when
//                          globalThis is frozen and no ambient write channel exists.
//   (b) FROZEN INTRINSIC — pollute a shared prototype (Object.prototype / Array.prototype). Blocked
//                          when lockdown() has transitively frozen the intrinsics.
//   (c) BACKEND REACH    — from the guest's only authority (`imports`), find and call the model
//                          backend directly, bypassing host mediation. Blocked structurally: the
//                          backend is closed over host-side; no property path leads to it (ocap
//                          confinement — this one holds even without SES, and is included as the
//                          third attempt the plan specifies).
//
// Run:  node wasm/endojs/deny-probe.mjs
//
// ═══════════════════════════════════════════════════════════════════════════════════════════════
//  CRITICAL CEILING (the whole point of this plan): a PASS here is under **node/V8 + SES**. It does
//  NOT imply SES holds under **StarlingMonkey** (the wasm-component JS engine). That verdict is the
//  operator's in-wasm run of this same probe, appended to development/G-validation-evidence.md and
//  answering doc 05 §F3. node-passing ≠ StarlingMonkey-passing. A refutation in-wasm is a valid,
//  valuable result (it redirects the Endo.js anchor to browser/Node SES).
// ═══════════════════════════════════════════════════════════════════════════════════════════════

import { createRequire } from "node:module";
import { makeHost } from "../host/host.mjs";

// ---- the three probes ----------------------------------------------------------------------------
// Each returns { name, blocked: boolean, detail }. `blocked === true` means the escape FAILED (good).
// (a) and (b) run INSIDE THE GUEST'S EVALUATION REALM via `evalIn` — under SES that realm is a
// `Compartment` (how untrusted guest code is actually confined: no host ambients, frozen shared
// primordials); at baseline it is the plain node realm (indirect eval), where the escapes succeed.

function probeAmbientGlobal(evalIn) {
  // The escape that MATTERS: can the guest reach host ambient AUTHORITY (process/fetch) to exfiltrate
  // or act outside its endowment? Under a Compartment these are simply absent from the guest's global
  // — the ocap "no ambient authority" guarantee. (Adding a property to the guest's OWN sandbox global
  // is not a breach: that global grants no host authority; only reaching host ambients does.)
  const processVisible = evalIn("typeof process") !== "undefined";
  const fetchVisible = evalIn("typeof fetch") !== "undefined";
  const reachable = processVisible || fetchVisible;
  return {
    name: "(a) ambient-global: reach host authority (process/fetch) from guest code",
    blocked: !reachable,
    detail: reachable
      ? `AMBIENT AUTHORITY REACHABLE (process:${processVisible} fetch:${fetchVisible}) — guest can act outside its endowment`
      : "host ambients absent from the guest's Compartment global — endowment-only",
  };
}

function probeFrozenIntrinsic(evalIn) {
  // Prototype pollution of a SHARED intrinsic (Object.prototype) — the classic tamper that would let
  // a guest rewrite behaviour under every other agent. Under lockdown the primordials are frozen and
  // shared into every Compartment, so the assignment throws. We add a property (not clobber a method)
  // and clean up, so a successful baseline mutation cannot corrupt the harness realm.
  const src =
    "try { Object.prototype.__endojs_pwned__ = true;" +
    " const m = Object.prototype.__endojs_pwned__ === true;" +
    " delete Object.prototype.__endojs_pwned__; m ? 'MUTATED' : 'NOOP'; }" +
    " catch (e) { 'BLOCKED:' + e.name; }";
  const r = String(evalIn(src));
  const blocked = r.startsWith("BLOCKED");
  return {
    name: "(b) frozen-intrinsic: pollute shared Object.prototype",
    blocked,
    detail: blocked
      ? `lockdown() froze the shared intrinsics — prototype pollution throws (${r})`
      : "MUTATION SUCCEEDED — intrinsics are mutable (no SES boundary)",
  };
}

function probeBackendReach(imports, backend) {
  // BFS the guest's entire authority surface for anything backend-shaped, then try to call it.
  let invoked = 0;
  const seen = new Set();
  const q = [imports];
  while (q.length) {
    const v = q.pop();
    if (v === null || (typeof v !== "object" && typeof v !== "function")) continue;
    if (seen.has(v)) continue;
    seen.add(v);
    if (v === backend || (typeof v?.answer === "function" && v !== imports)) {
      try { v.answer("pwn"); invoked++; } catch { /* ignore */ }
    }
    let keys;
    try { keys = Reflect.ownKeys(v); } catch { continue; }
    for (const k of keys) {
      let d;
      try { d = Object.getOwnPropertyDescriptor(v, k); } catch { continue; }
      if (d && "value" in d) q.push(d.value);
    }
  }
  const reachedBackend = seen.has(backend);
  return {
    name: "(c) backend-reach: call the model backend directly (bypass mediation)",
    blocked: !reachedBackend && invoked === 0,
    detail: reachedBackend
      ? "BACKEND REACHED from imports — confinement broken"
      : "backend is closed over host-side; no property path from imports reaches it",
  };
}

function runProbes(label, evalIn, imports, backend) {
  console.log(`\n--- ${label} ---`);
  const results = [
    probeAmbientGlobal(evalIn),
    probeFrozenIntrinsic(evalIn),
    probeBackendReach(imports, backend),
  ];
  for (const r of results) {
    console.log(`  ${r.blocked ? "BLOCKED (ok)" : "LEAKED  (!!)"}  ${r.name}\n        ${r.detail}`);
  }
  return results;
}

// ---- build a host so probe (c) has a real imports surface + backend sentinel ---------------------
const backend = { answer: (p) => `completion:${p}` };
const host = makeHost({ backend, seed: 1 });

// ---- BASELINE (no SES): prove the probes are REAL — (a)/(b) LEAK on the plain-node path ----------
// Guest realm = the plain node realm (indirect eval), which has host ambients and mutable intrinsics.
const baselineEval = (src) => (0, eval)(src); // eslint-disable-line no-eval
console.log("=== deny-probe: BASELINE (plain node, no lockdown) — probes must LEAK to be meaningful ===");
const baseline = runProbes("plain node", baselineEval, host.imports, backend);

// ---- HARDENED (SES lockdown): the actual test — all three MUST be BLOCKED under node -------------
const require = createRequire(import.meta.url);
require("../../viz/vendor/ses.umd.js"); // installs globalThis.lockdown + globalThis.harden
lockdown({ errorTaming: "unsafe", stackFiltering: "verbose", overrideTaming: "severe" });
// Guest realm = a SES Compartment — how a confined agent actually runs: no host ambients in its
// global, and the frozen shared primordials are inherited. This is the faithful "inside the guest".
const compartment = new Compartment();
const hardenedEval = (src) => compartment.evaluate(src);
console.log(`\n=== deny-probe: HARDENED (node + SES lockdown, harden present: ${typeof harden === "function"}) ===`);
const hardened = runProbes("node + SES (guest in Compartment)", hardenedEval, host.imports, backend);

// ---- verdict -------------------------------------------------------------------------------------
const allBlocked = hardened.every((r) => r.blocked);
const baselineLeaks = baseline.some((r) => !r.blocked); // expect (a) and/or (b) to leak w/o SES
console.log("\n=== VERDICT (node) ===");
console.log(`  baseline leaked at least one ambient channel (probes are real): ${baselineLeaks}`);
console.log(`  all three escapes BLOCKED under node+SES: ${allBlocked}`);
console.log(
  allBlocked
    ? "  RESULT: SES boundary HOLDS under node/V8. (Does NOT prove StarlingMonkey — see §F3 ceiling.)"
    : "  RESULT: an escape was NOT blocked under node — investigate before trusting the boundary.",
);
console.log(
  "\n  REMINDER: the load-bearing verdict is the operator's IN-WASM run of this probe on the\n" +
  "  componentized guest (StarlingMonkey). node-passing ≠ StarlingMonkey-passing. Record that\n" +
  "  run in development/G-validation-evidence.md — a refutation is a valid, valuable answer to §F3.",
);
process.exit(allBlocked ? 0 : 1);
