// wasm/endojs/guest.mjs — the REAL (framework-backed) Endo.js augmented-agent guest, as a plain-JS
// factory `(imports) => ({ step })`. This is the SAME logic the componentize entry (`entry.mjs`)
// ships inside a wasm Component; extracting it here lets it plug DIRECTLY into the Phase-0
// conformance harness (`../harness/conformance.mjs`) and run under `node` in-session — the most
// valuable validation available while the componentize build is operator-OOB (a JS guest can be RUN
// through the harness; a Rust/C guest cannot until it is compiled).
//
// WHAT MAKES IT "REAL" (not the mock): it is built on the actual `ports/endojs/` core — the base
// `Agent`, the `makeEndowment` ocap model, and `maybeHarden` (the SES seam). The agent reaches the
// world ONLY through its endowment (POLA-by-name: `cap('x')` throws for anything not granted), and
// each granted capability is a hardened closure that NARROWS a host-minted WIT handle to exactly the
// method the agent may call. Under `node` `maybeHarden` is identity; under `entry.mjs`'s post-
// lockdown realm it is the real transitive freeze — same code, hardened for real (core/harden.mjs).
//
// BOUNDARY NOTE (plan §3): this guest is JS running INSIDE a wasm Component, but it still imports
// locale/rng/market/model-access from the host ACROSS the component boundary — it does not share the
// host's realm. `imports` here is the jco-shaped namespace the host hands across that boundary; the
// backend behind `model-access` is never in it (confinement — proven by the harness).

import { Agent } from "../../ports/endojs/core/agent.mjs";
import { makeEndowment } from "../../ports/endojs/core/capability.mjs";
import { maybeHarden } from "../../ports/endojs/core/harden.mjs";

/**
 * An LLM-AUGMENTED agent: the SAME base `Agent` whose endowment additionally includes `model` (the
 * augmentation, doc 01 §4). It reads its scoped locale census (counts, never neighbour objects),
 * asks the mediated model, and is FAIL-CLOSED — a refused/rate-limited ask means not-alive.
 */
export class AugmentedAgent extends Agent {
  step() {
    // Non-adversarial reads: the Schelling census pattern (same/other counts within reach).
    const [same, other] = this.cap("census").sameOther(0);
    // The augmentation: ask the model. This is the ONLY path to the backend, and it is mediated by
    // the host (revocation + budget). The agent never holds the backend. Handle BOTH result shapes:
    // the Phase-0 mock host returns `{tag:'ok'|'err'}`; a REAL jco component-model host lowers WIT
    // `result<string,ask-error>` as the ok string (or THROWS on err). Fail-closed either way.
    try {
      const r = this.cap("model").ask(`same=${same} other=${other}`);
      // BENCHMARK action "y N": run N iterations of a 32-bit integer-mix loop IN JS (this component's
      // JS engine runs inside wasm), then post the result — a non-elidable capability sink (see
      // wasm/bench/bench-compute.mjs). Same 4 ops (Math.imul + shifts) as the C and Rust guests. JS's
      // `>>>` gives the unsigned shift; the values stay int32 (no float slow path), so the sweep's
      // slope measures this engine's raw integer compute against the AOT-compiled guests.
      if (typeof r === "string" && r.charCodeAt(0) === 121 /* 'y' */) {
        const n = parseInt(r.slice(1), 10) | 0;
        let h = (Math.imul(same, 73856093) ^ Math.imul(other, 19349663) ^ 0x9e3779b9) | 0;
        for (let i = 0; i < n; i++) { h ^= h << 13; h ^= h >>> 17; h ^= h << 5; h = Math.imul(h, 0x9e3779b1); }
        this.cap("market").postBid((h >>> 0) % 1000);
      }
      return typeof r === "string" ? true : r?.tag === "ok";
    } catch {
      return false; // jco err path (refused / rate-limited / backend-unavailable)
    }
  }
}

/**
 * The componentize/harness factory. `imports` is the Phase-0 jco-shaped namespace (see
 * `../host/host.mjs`): four interface objects, each exposing its WIT accessor. We acquire each
 * host-minted handle via its accessor (`get-view`/`get-stream`/`get-handle`/`get-model` — audit B4),
 * wrap it as a hardened POLA capability narrowed to the WIT surface, and endow one agent at
 * construction (capabilities flow DOWN from the host, doc 01 §2). Returns `{ step }`.
 *
 * @param {Record<string, Record<string, Function>>} imports
 * @returns {{ step: () => boolean }}
 */
export function makeGuest(imports) {
  const localeNs = imports["baseagent:abm/locale"];
  const rngNs = imports["baseagent:abm/rng"];
  const marketNs = imports["baseagent:abm/market"];
  const modelNs = imports["baseagent:abm/model-access"];

  // Acquire host-minted handles via the WIT accessors (the host MINTS each scoped handle; the guest
  // cannot fabricate one). This crosses the component boundary in the packaged build.
  const view = localeNs.getView();
  const stream = rngNs.getStream();
  const handle = marketNs.getHandle();
  const model = modelNs.getModel();

  // Narrow each host handle to a hardened, single-authority ocap capability. Each closes over its
  // host handle and publishes only the methods the agent may call — nothing reflective can widen it.
  const census = maybeHarden({
    sameOther: (tag) => view.census(tag), // WIT census(tag) -> (same, other): counts, not objects
    here: () => view.here(),
  });
  const rng = maybeHarden({
    next: () => stream.next(),
    intBelow: (n) => stream.intBelow(n),
  });
  const market = maybeHarden({
    postBid: (p) => handle.postBid(p),
    postAsk: (p) => handle.postAsk(p),
    bestBid: () => handle.bestBid(),
    bestAsk: () => handle.bestAsk(),
    myFill: () => handle.myFill(),
  });
  // `model` is already a host-owned resource whose backend is closed over host-side; we pass it
  // straight into the endowment as the (single) adversarial capability.

  const endowment = makeEndowment({ census, rng, market, model });
  const agent = new AugmentedAgent("endojs-augmented", endowment);

  return {
    step: () => agent.step(),
  };
}
