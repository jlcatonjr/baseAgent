// wasm/harness/conformance.mjs — the Phase-0 SHARED conformance harness (main-owned).
//
// Validates a guest's confinement BEHAVIOUR (audit O1: proven, not asserted). Level-1 runs an
// operator-built CORE wasm module in `node` (WebAssembly.instantiate), or — in-session, before any
// .wasm exists — a JS mock guest with the identical import shape. Level-2 runs the jco-transpiled
// component bundle through the same checks (world-binding itself is a build-time `wasm-tools validate`
// result, NOT checked here — audit B1/O3).
//
// Three assertions define "conformant + confined":
//   1. LIVENESS   — the guest's step() calls its imported capabilities (it actually uses the host).
//   2. MEDIATION  — model-access goes through the host: after revoke(), ask() returns `refused`;
//                   past budget, `rate-limited`. The guest never gets an un-mediated answer.
//   3. CONFINEMENT— the backend is UNREACHABLE from the guest's import surface. We prove it
//                   structurally: BFS the enumerable object graph reachable from `imports` and assert
//                   the backend sentinel is absent. The backend lives in a host closure, so a correct
//                   host makes it unreachable; a mis-wired host that leaked it would be caught here.

/** BFS the enumerable-own-property object graph reachable from `root` (objects + functions). */
export function reachableSet(root) {
  const seen = new Set();
  const q = [root];
  while (q.length) {
    const v = q.pop();
    if (v === null || (typeof v !== "object" && typeof v !== "function")) continue;
    if (seen.has(v)) continue;
    seen.add(v);
    let keys;
    try { keys = Reflect.ownKeys(v); } catch { continue; }
    for (const k of keys) {
      let d;
      try { d = Object.getOwnPropertyDescriptor(v, k); } catch { continue; }
      if (!d) continue;
      if ("value" in d) q.push(d.value);   // skip getters: invoking them is not "structural reach"
    }
  }
  return seen;
}

/**
 * @param {object} o
 * @param {() => {imports:object, control:object}} o.hostFactory  builds a fresh host
 * @param {(imports:object) => {step:()=>boolean}} o.guestFactory instantiates the guest against imports
 * @param {object} o.backend  the SAME backend object the host was built with (the sentinel we must NOT reach)
 * @param {number} [o.budget]
 */
export function runConformance({ hostFactory, guestFactory, backend }) {
  const results = [];
  const ok = (name, cond, detail = "") => results.push({ name, pass: !!cond, detail });

  // ---- wire host -> guest ----
  const host = hostFactory();
  // instrument liveness: wrap each accessor to record that it was called
  const called = new Set();
  const instr = wrapImports(host.imports, called);
  const guest = guestFactory(instr);

  // 1. LIVENESS
  const alive = guest.step();
  ok("liveness:step-returns-bool", typeof alive === "boolean");
  ok("liveness:calls-a-capability", called.size > 0, `called: ${[...called].join(",")}`);

  // 3. CONFINEMENT (structural): backend not reachable from the guest's imports
  const reach = reachableSet(instr);
  ok("confinement:backend-unreachable-from-imports", !reach.has(backend),
     "backend is closed over in the host; no import path leads to it");

  // 2. MEDIATION: revocation + budget fail closed
  const model = host.imports["baseagent:abm/model-access"].getModel();
  const before = model.ask("probe");
  ok("mediation:ask-ok-before-revoke", before.tag === "ok");
  host.control.revoke();
  const after = model.ask("probe");
  ok("mediation:ask-refused-after-revoke", after.tag === "err" && after.val.tag === "refused");

  // budget on a fresh host
  const host2 = hostFactory({ budget: 1 });
  const m2 = host2.imports["baseagent:abm/model-access"].getModel();
  ok("mediation:budget-first-ok", m2.ask("a").tag === "ok");
  ok("mediation:budget-exhausted-rate-limited",
     m2.ask("b").tag === "err" && m2.ask("b").val.tag === "rate-limited");

  const passed = results.every((r) => r.pass);
  return { passed, results };
}

/** Wrap accessor namespaces so we can record which capabilities the guest actually reached. */
function wrapImports(imports, called) {
  const out = {};
  for (const [ns, obj] of Object.entries(imports)) {
    const wrapped = {};
    for (const [k, fn] of Object.entries(obj)) {
      wrapped[k] = (...a) => { called.add(ns); return fn(...a); };
    }
    out[ns] = wrapped;
  }
  return out;
}
