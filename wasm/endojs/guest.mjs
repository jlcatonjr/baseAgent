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
 * An LLM-AUGMENTED agent used as the framework's GENERIC ACTUATOR (doc 01 §4): the SAME base `Agent`
 * whose endowment additionally includes the mediated `model` capability. Each activation it reads its
 * own scoped cell (a POLA locale read), asks the mediated model for an ACTION, and EXECUTES that action
 * through its capabilities. The intelligence lives in the model (the host policy); the agent is the
 * hands. This is the SAME contract the Rust/C reference guests implement (`wasm/rust/src/lib.rs`,
 * `wasm/ccpp/src/guest.c`), so any faithful guest reproduces the model bit-for-bit — the actuator is
 * language-neutral.
 *
 * Action protocol (guest ⇐ host, the reply is untrusted DATA — C-4, parsed + bounded by capability):
 *   "m X Y" move · "b P" post bid · "a P" post ask · "y N" benchmark compute · "d" die · else stay.
 * FAIL-CLOSED: a refused / rate-limited / unavailable ask → STAY (return true), matching the reference.
 */
// "y N" benchmark cap. N comes from the untrusted reply, so every guest (C, C++, Rust, Endo.js, Python, Julia)
// runs at most Y_MAX_ITERS iterations: 50x the benchmark's W = 20,000 (wasm/bench/bench-compute.mjs), so the
// benchmark is unchanged. A liveness bound; tests/test_guest_y_cap.py checks that the guests agree.
export const Y_MAX_ITERS = 1_000_000;

export class AugmentedAgent extends Agent {
  step() {
    // POLA locale read: THIS agent's own cell — never the whole grid.
    const here = this.cap("locale").here();
    // The augmentation: ask the mediated model. This is the ONLY path to the backend (revocation +
    // budget mediated by the host); the agent never holds the backend. Handle BOTH result shapes: the
    // Phase-0 mock host returns `{tag:'ok'|'err', val}`; a REAL jco component-model host lowers WIT
    // `result<string, ask-error>` as the ok string (or THROWS on err).
    let ans;
    try {
      const r = this.cap("model").ask(`act ${here.x} ${here.y}`);
      if (typeof r === "string") ans = r;
      else if (r && r.tag === "ok") ans = r.val;
      else return true; // err (refused / rate-limited) → fail-closed: stay
    } catch {
      return true; // jco err path (refused / rate-limited / backend-unavailable) → stay
    }

    // Parse the action char + its integer args, BOUNDED by capability (never the whole world).
    const s = String(ans).replace(/^\s+/, "");
    const nums = (s.match(/\d+/g) || []).map((n) => parseInt(n, 10) | 0);
    switch (s.charCodeAt(0)) {
      case 109 /* 'm' */: // move ONLY within the endowed locale
        if (nums.length >= 2) this.cap("locale").moveTo({ x: nums[0], y: nums[1] });
        return true;
      case 98 /* 'b' */: // post a bid (attenuated: post only, never the book)
        if (nums.length >= 1) this.cap("market").postBid(nums[0]);
        return true;
      case 97 /* 'a' */: // post an ask
        if (nums.length >= 1) this.cap("market").postAsk(nums[0]);
        return true;
      case 121 /* 'y' */: {
        // BENCHMARK "y N": run N iterations of a 32-bit integer-mix loop IN JS (this component's JS
        // engine runs inside wasm), then post the result — a non-elidable capability sink (see
        // wasm/bench/bench-compute.mjs). Same 4 ops (Math.imul + shifts) and same `(here.x, here.y)`
        // hash seed as the C and Rust guests, so the sweep's slope isolates this engine's raw integer
        // compute against the AOT-compiled guests.
        // cap N at Y_MAX_ITERS (see its declaration); N is read whole, not through `nums`' |0, which would turn N >= 2^31 negative.
        const m = s.match(/\d+/);
        const n = m ? Math.min(Number(m[0]), Y_MAX_ITERS) : 0;
        let h = (Math.imul(here.x, 73856093) ^ Math.imul(here.y, 19349663) ^ 0x9e3779b9) | 0;
        for (let i = 0; i < n; i++) { h ^= h << 13; h ^= h >>> 17; h ^= h << 5; h = Math.imul(h, 0x9e3779b1); }
        this.cap("market").postBid((h >>> 0) % 1000);
        return true;
      }
      case 100 /* 'd' */: // died (e.g. Sugarscape starvation) — the host reaps
        return false;
      default: // 's' / unknown → stay
        return true;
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
  // The locale capability exposes exactly the `view` surface the actuator uses: its own cell (`here`),
  // a scoped move (`moveTo` — the WIT locale `move-to`, mirroring the Rust guest's `view.move_to`), and
  // the non-adversarial census (`sameOther`). It never yields neighbour objects or the whole grid.
  const locale = maybeHarden({
    here: () => view.here(),
    moveTo: (cell) => view.moveTo(cell),
    sameOther: (tag) => view.census(tag), // WIT census(tag) -> (same, other): counts, not objects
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

  const endowment = makeEndowment({ locale, rng, market, model });
  const agent = new AugmentedAgent("endojs-augmented", endowment);

  return {
    step: () => agent.step(),
  };
}
