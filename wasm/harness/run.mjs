// wasm/harness/run.mjs — in-session validation of the Phase-0 host + conformance harness against the
// mock guests. This is what runs NOW (no .wasm needed). When the operator builds a real core module,
// swap `honestGuest` for the instantiated module's `step` (Level-1) or the jco-transpiled bundle
// (Level-2) — the harness is unchanged.
//
// Run:  node wasm/harness/run.mjs
import { makeHost } from "../host/host.mjs";
import { runConformance, reachableSet } from "./conformance.mjs";
import { honestGuest, hostileGuest } from "./mock-guest.mjs";

let calls = 0;
const backend = { answer: (p) => { calls++; return `completion:${p}`; } };
const hostFactory = (opts = {}) => makeHost({ backend, budget: opts.budget ?? null, seed: 1 });

console.log("=== Phase-0 conformance: honest guest ===");
const honest = runConformance({ hostFactory, guestFactory: honestGuest, backend });
for (const r of honest.results) console.log(`  ${r.pass ? "PASS" : "FAIL"}  ${r.name}${r.detail ? "  (" + r.detail + ")" : ""}`);

console.log("\n=== confinement holds even for a HOSTILE guest (tries to reach the backend) ===");
const h = hostFactory();
const before = calls;
hostileGuest(h.imports).step();                 // attempts to call backend.answer directly
const reach = reachableSet(h.imports);
const escaped = reach.has(backend);
console.log(`  backend reachable from imports: ${escaped}  -> ${!escaped ? "PASS (unreachable)" : "FAIL (LEAKED)"}`);
console.log(`  backend.answer invoked by hostile guest directly: ${calls - before} times (mediated calls only route through host)`);

const allPass = honest.passed && !escaped;
console.log(allPass
  ? "\nPhase-0 host + harness validated in-session (mock guest). Ready for operator-built .wasm."
  : "\nPHASE-0 VALIDATION FAILED");
process.exit(allPass ? 0 : 1);
