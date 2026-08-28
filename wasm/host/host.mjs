// wasm/host/host.mjs — the Phase-0 SHARED host (main-owned). Provides ALL FOUR WIT imports to a
// guest and mediates `model-access`. One host serves the Rust, C/C++, and Endo.js guests (audit B2:
// no guest owns the host). This is a JS re-implementation of the mediation SEMANTICS in
// `augment/manager.py` (audit B3/B5: manager.py is Python and covers only model-access, so it is the
// spec, not the literal host); the three non-adversarial providers (locale/rng/market) are here too.
//
// The imports object is shaped like a jco-transpiled component's import namespace, so the SAME host
// wires a real (operator-built, jco-transpiled) component and the in-session mock guest identically.
// Accessor functions (getView/getStream/getHandle/getModel) mirror the WIT accessors added in
// Phase 0 (audit B4) — the host MINTS each scoped handle; a guest cannot fabricate one.
//
// CONFINEMENT (proven, not asserted — audit O1): the model backend lives ONLY in a closure inside
// `getModel`. No import exposes it; there is no property path from the imports object to the backend.
// `wasm/harness/conformance.mjs` asserts that reachability failure, and asserts revocation/budget
// mediation — that is the confinement *behaviour* test, run in `node`.

function splitmix32(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x9e3779b9) >>> 0;
    let z = s;
    z = Math.imul(z ^ (z >>> 16), 0x21f0aaad);
    z = Math.imul(z ^ (z >>> 15), 0x735a2d97);
    return ((z ^ (z >>> 15)) >>> 0) / 4294967296;
  };
}

/**
 * @param {object} o
 * @param {{answer:(p:string)=>string}} o.backend  the model backend — HOST-ONLY, never in the guest's world
 * @param {number|null} o.budget                    per-agent ask budget (null = unlimited)
 * @param {object} o.world                          minimal grid/market state the non-adversarial caps read
 * @param {number} o.seed
 */
export function makeHost({ backend, budget = null, world = {}, seed = 0 } = {}) {
  // ---- model-access mediation (mirrors augment/manager.py: revocation, budget, fail-closed) -------
  let revoked = false, calls = 0, denied = 0, remaining = budget;
  const model = {
    ask(prompt) {
      if (revoked) { denied++; return { tag: "err", val: { tag: "refused", val: "revoked" } }; }
      if (remaining !== null && remaining <= 0) { denied++; return { tag: "err", val: { tag: "rate-limited" } }; }
      let out;
      try { out = backend.answer(prompt); }
      catch { denied++; return { tag: "err", val: { tag: "backend-unavailable" } }; }
      if (remaining !== null) remaining--;
      calls++;
      return { tag: "ok", val: out };            // WIT result<string, ask-error>
    },
  };

  // ---- non-adversarial providers (locale / rng / market): scoped, host-owned state ---------------
  const g = world.grid || { here: () => ({ x: 0, y: 0 }), census: () => [0, 0], emptyCells: () => [],
    resourceAt: () => 0, moveTo: () => {} };
  const view = {
    here: () => g.here(), census: (tag) => g.census(tag), emptyCells: () => g.emptyCells(),
    resourceAt: (c) => g.resourceAt(c), moveTo: (c) => g.moveTo(c),
  };
  const rnd = splitmix32(seed);
  const stream = { next: () => rnd(), intBelow: (n) => Math.floor(rnd() * n) >>> 0 };
  const mk = world.market || { postBid: () => {}, postAsk: () => {}, bestBid: () => null,
    bestAsk: () => null, myFill: () => null };
  const handle = {
    postBid: (p) => mk.postBid(p), postAsk: (p) => mk.postAsk(p),
    bestBid: () => mk.bestBid(), bestAsk: () => mk.bestAsk(), myFill: () => mk.myFill(),
  };

  // ---- the import namespace handed to the guest (jco-shaped). NOTE: no reference to `backend`. ----
  const imports = {
    "baseagent:abm/locale": { getView: () => view },
    "baseagent:abm/rng": { getStream: () => stream },
    "baseagent:abm/market": { getHandle: () => handle },
    "baseagent:abm/model-access": { getModel: () => model },
  };

  // host-side control + observability (NOT given to the guest)
  const control = {
    revoke: () => { revoked = true; },
    stats: () => ({ calls, denied, remaining }),
  };
  return { imports, control };
}
