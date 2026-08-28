// wasm/endojs/run-conformance.mjs — RUN the real Endo.js guest through the Phase-0 conformance
// harness, in-session, under `node`. This is the in-session prize the plan calls out: because the
// guest is JS, we can execute the ACTUAL framework-backed `step()` (not the mock) against the SAME
// main-owned host + harness the Rust/C guests will bind, and prove it PASSES:
//   1. LIVENESS    — step() returns a bool and actually calls its imported capabilities.
//   2. MEDIATION   — model-access fails closed (refused after revoke, rate-limited past budget).
//   3. CONFINEMENT — the model backend is structurally UNREACHABLE from the guest's import surface.
//
// Run:  node wasm/endojs/run-conformance.mjs
//
// SCOPE: this runs under plain `node` (V8, no Component Model). It validates confinement BEHAVIOUR of
// the real guest — a cross-language conformance point (same host as Rust/C). It does NOT exercise the
// SES boundary (that is `deny-probe.mjs`) and it is NOT the packaged wasm run (that is the operator's,
// per BUILD.md). `maybeHarden` is identity here; the harness assertions hold regardless of SES.

import { makeHost } from "../host/host.mjs";
import { runConformance } from "../harness/conformance.mjs";
import { makeGuest } from "./guest.mjs";

// The backend sentinel — the object the confinement check must NOT be able to reach from `imports`.
let calls = 0;
const backend = { answer: (p) => { calls++; return `completion:${p}`; } };
const hostFactory = (opts = {}) =>
  makeHost({ backend, budget: opts.budget ?? null, seed: 1 });

console.log("=== W-endojs conformance: REAL framework-backed SES-agent guest (ports/endojs core) ===");
const res = runConformance({ hostFactory, guestFactory: makeGuest, backend });
for (const r of res.results) {
  console.log(`  ${r.pass ? "PASS" : "FAIL"}  ${r.name}${r.detail ? "  (" + r.detail + ")" : ""}`);
}

console.log(
  res.passed
    ? "\nCONFORMANCE PASS — the real Endo.js guest is live, mediated, and confined against the Phase-0 host."
    : "\nCONFORMANCE FAIL — see failing assertions above.",
);
console.log(
  "NOTE: node/V8 validates behaviour only. World-binding is a build-time `wasm-tools validate`\n" +
  "result (operator, BUILD.md); the SES boundary is `deny-probe.mjs`; the in-wasm verdict is §F3.",
);
process.exit(res.passed ? 0 : 1);
