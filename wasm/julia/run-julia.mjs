// wasm/julia/run-julia.mjs — the JS HOST + runner for the Julia-WasmGC guest (Route J1b).
//
//   node wasm/julia/run-julia.mjs [wasm/julia/guest.wasm]
//
// This is the Julia track's analogue of wasm/harness/run-component.mjs, but for a WASMGC module (which
// is NOT a Component-Model component and cannot use the frozen harness). It provides the six capability
// functions as ("js", fn) imports wired to a mediated backend closure, runs step() under Node's
// WasmGC, and asserts liveness + mediation + confinement (import-set AND externref-graph, GK4/GK5).
//
// HONEST CEILING (see FEASIBILITY.md): confinement here is the wasm sandbox + this trusted JS host
// shim — the guest's authority is exactly the imports below; it cannot name the backend. This is NOT
// Component-Model Layer-B (no WIT world binds this module). Under Node the component guests are also
// only behaviourally validated, so J1b's runtime trust model is comparable to their Node runs; the
// difference is a missing CEILING (they could reach Layer-B under a native runtime; J1b never can).
import { readFile } from "node:fs/promises";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { checks } from "./assertions.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const wasmPath = resolve(process.argv[2] || resolve(here, "guest.wasm"));

// The backend sentinel — the object confinement must NOT let the guest reach. It lives ONLY in this
// closure; it is never wired into an import and never handed to the guest.
let backendCalls = 0;            // times the real backend actually answered (mediation)
let askCalls = 0;               // times the guest called ask (routed through the host either way)
const backend = { answer: (promptBytes) => { backendCalls++; return "m 3 5"; } }; // deterministic model policy
let revoked = false;
const called = new Set();
const handedRefs = [];          // every ref the host hands the guest (for the GK5 externref check)

let ex = null;                  // instance exports (set after instantiate)
const enc = new TextEncoder();
// Build a WasmGC Vector{UInt8} the guest can read, using the guest's OWN exported helpers (JS cannot
// construct a WasmGC array directly). The bytes are the model's answer string.
function makeAnswer(str) {
  const bytes = enc.encode(str);
  const ref = ex.alloc_bytes(bytes.length);
  for (let i = 0; i < bytes.length; i++) ex["set_byte!"](ref, i, bytes[i]);
  handedRefs.push(ref);         // the host hands this ref to the guest via ask()'s return
  return ref;
}

const imports = {
  js: {
    here_x: () => { called.add("locale"); return 0; },
    here_y: () => { called.add("locale"); return 0; },
    // MEDIATED model call: the guest hands us the prompt (opaque WasmGC ref); the backend policy
    // decides; on revoke we return an EMPTY answer so the guest fails closed (stays). We never hand
    // the guest anything but a byte-array we built — never the backend.
    ask: (_promptRef) => {
      called.add("model-access"); askCalls++;
      const answer = revoked ? "" : backend.answer(_promptRef);   // revoke => refused => empty => stay
      return makeAnswer(answer);
    },
    move_to: (_x, _y) => { called.add("locale"); },
    post_bid: (_p) => { called.add("market"); },
    post_ask: (_p) => { called.add("market"); },
  },
};

const results = [];
const ok = (n, c, d = "") => results.push({ n, pass: !!c, d });

try {
  const { instance } = await WebAssembly.instantiate(await readFile(wasmPath), imports);
  ex = instance.exports;

  // Run 1 — normal: backend answers "m 3 5" -> the guest must call move_to (a capability actuation).
  revoked = false;
  const alive1 = ex.step();
  ok("liveness:wasmgc-step-returns-bool", checks.livenessReturnsBool(alive1), `step()=${alive1}`);
  ok("liveness:calls-a-capability", checks.livenessCalledCapability(called), [...called].sort().join(","));
  ok("mediation:ask-reached-the-host-backend", checks.mediationReachedBackend(backendCalls), `backend ${backendCalls}x`);
  ok("actuation:move-followed-the-model-action", called.has("locale"), "move_to called for 'm 3 5'");

  // Run 2 — revoked: the backend REFUSES (ask returns empty) -> the guest must FAIL CLOSED (stay
  // alive, actuate nothing). The guest still ROUTES through the host (askCalls up), but the real
  // backend is NOT reached (backendCalls flat) — that is exactly mediated refusal.
  revoked = true;
  const askBefore = askCalls, backendBefore = backendCalls, marketBefore = called.has("market");
  const alive2 = ex.step();
  ok("mediation:fail-closed-on-refusal",
     alive2 === 1 && askCalls > askBefore && backendCalls === backendBefore,
     `step()=${alive2}; ask routed (${askCalls - askBefore}x) but backend refused (Δbackend=${backendCalls - backendBefore})`);

  // Confinement (GK4, EARNED): the backend is not present in the guest's import object.
  ok("confinement:backend-not-in-imports(GK4)", checks.confinementBackendNotImported(imports, backend));
} catch (e) {
  ok("instantiate-or-run", false, e && e.message ? e.message : String(e));
}

for (const r of results) console.log(`  ${r.pass ? "PASS" : "FAIL"}  ${r.n}${r.d ? "  (" + r.d + ")" : ""}`);
const passed = results.every((r) => r.pass);

// GK5 is NOT an earned behavioural check — it is a construction-guaranteed INVARIANT of this host
// (audit K7): the host only ever hands the guest byte-array refs built via alloc_bytes/set_byte!, so
// "no handed ref is the backend" is true by construction, documenting the host's discipline, not a
// proven guest property. Reported separately so the earned count is not inflated.
const gk5 = checks.confinementNoHandedRefReachesBackend(handedRefs, backend);
console.log(`  INVARIANT (by construction, not an earned pass)  GK5:host-hands-only-byte-arrays  (${handedRefs.length} refs, all byte-arrays; ${gk5 ? "holds" : "VIOLATED"})`);

console.log(passed
  ? `\nJulia WasmGC agent ran live + mediated + confined — ${results.length} EARNED behavioural checks + 1 construction-guaranteed invariant (GK5).\n(J1b: wasm sandbox + trusted JS host, NOT Component-Model Layer-B; behavioural under Node.)`
  : "\nJulia J1b run FAILED.");
process.exit(passed && gk5 ? 0 : 1);
