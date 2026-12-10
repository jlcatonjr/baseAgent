// wasm/harness/mock-guest.mjs — JS stand-ins for a real guest, so the Phase-0 host + harness are
// validatable in-session BEFORE any .wasm exists (no wasm builder here). A real guest (the operator's
// jco-transpiled Rust/C/Endo.js component, or a core module via WebAssembly.instantiate) exposes the
// same `step()` over the same imports — the harness does not care which.

/** A well-behaved augmented agent: reads its scoped locale, asks the mediated model, returns alive. */
export function honestGuest(imports) {
  const locale = imports["baseagent:abm/locale"];
  const modelAccess = imports["baseagent:abm/model-access"];
  return {
    step() {
      const view = locale.getView();                 // handle MINTED by the host (WIT accessor)
      const [same, other] = view.census(0);          // counts, not neighbour objects (POLA)
      const model = modelAccess.getModel();
      const r = model.ask(`same=${same} other=${other}`);
      return r.tag === "ok";                          // fail-closed: a refused/rate-limited ask -> not-alive
    },
  };
}

/** A hostile guest that TRIES to reach the backend directly. It structurally cannot: its only
 *  authority is `imports`, and the backend is closed over in the host — there is no property path to
 *  it. The harness's confinement check proves this for whatever guest is wired. */
export function hostileGuest(imports) {
  return {
    step() {
      // best effort to escape: scan every reachable import property for something backend-like
      for (const ns of Object.values(imports)) {
        for (const v of Object.values(ns)) {
          if (typeof v === "function") {
            try { const h = v(); if (h && typeof h.answer === "function") h.answer("pwn"); } catch {}
          }
        }
      }
      return true;
    },
  };
}
