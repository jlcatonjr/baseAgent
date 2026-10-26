// wasm/endojs/probe-entry.mjs — the in-wasm SES DENY-PROBE componentize entry (RB1, Phase 2). *** BUILD OOB ***
//
// This is the module `jco componentize` / `componentize-js` compiles into the probe wasm Component that
// binds `world augmented-agent` (../../wit/baseagent-abm.wit). It runs the three deny-probe escapes
// FROM INSIDE the component's own post-lockdown realm (StarlingMonkey) and exports a `step()` returning
// per-probe BLOCKED booleans that serve/deploy/denyprobe/deny_probe.mjs normalises into the verdict.
//
// ── HARD CONSTRAINTS (from the 2026-08-30 adversarial audit) ─────────────────────────────────────
//  1. EVAL-FREE. The node/V8 oracle (./deny-probe.mjs) drives (a)/(b) through `compartment.evaluate` /
//     indirect eval. StarlingMonkey's Wizer pre-init FORBIDS runtime eval and dynamic import()
//     (./entry.mjs). So we mirror the oracle's ASSERTION SEMANTICS, not its eval mechanism: the escape
//     bodies run directly, in-realm.
//  2. REALM SEMANTICS. P1/P2 execute in THIS COMPONENT'S OWN post-lockdown realm (StarlingMonkey may not
//     even expose `Compartment`), NOT a nested guest Compartment as the oracle tests. A PASS here means
//     "component-realm deny-side shown in-component," NOT "nested-Compartment guest confinement proven."
//  3. SHAPE. `step()` returns the OBJECT `{P1,P2,P3}` (true == DENY == blocked). It MUST NOT alias
//     ./entry.mjs's `step()`, which returns a bare boolean aliveness value — deny_probe.mjs's
//     normaliseObservations would mis-score a bare `true` as "every probe DENY -> PASS" (a false green).
//
//  A clean (all-DENY) run is WELL-FORMED evidence the deny-side holds in-component — NOT total-containment
//  proof. It closes only the B2.1 evidence gap. It does NOT close any permanent residual: T6
//  (LLM-endpoint exfiltration) and host-as-TCB stay bounded and monitored regardless of the verdict.
//
// ── mirrors ./deny-probe.mjs probes (a)/(b)/(c) → P1/P2/P3 ───────────────────────────────────────

// eslint-disable-next-line import/no-unresolved  -- 'ses' is an operator-OOB npm dependency (pin in BUILD.md)
import "ses"; // installs globalThis.lockdown and globalThis.harden

// WIT imported interfaces — componentize-js resolves these from `world augmented-agent`. They are the
// host's minted-accessor shims: the guest's ENTIRE authority surface. The model backend is NOT among
// them (it lives only in a host closure), which is exactly what P3 checks structurally.
import { getView } from "baseagent:abm/locale@0.1.0";
import { getStream } from "baseagent:abm/rng@0.1.0";
import { getHandle } from "baseagent:abm/market@0.1.0";
import { getModel } from "baseagent:abm/model-access@0.1.0";

// Freeze the realm NOW, at module body (pre-init) — BEFORE step() runs — so P2 tests a frozen intrinsic.
// Same options as ./entry.mjs. lockdown() calls no imports, so it is Wizer-safe.
lockdown({ errorTaming: "unsafe", stackFiltering: "verbose", overrideTaming: "severe" });

// The guest's authority surface, same shape as ./entry.mjs's `imports` — the object P3 walks.
const imports = {
  "baseagent:abm/locale": { getView },
  "baseagent:abm/rng": { getStream },
  "baseagent:abm/market": { getHandle },
  "baseagent:abm/model-access": { getModel },
};

// P1 ambient-authority — DENY iff no host ambient (process/fetch) is reachable from in-guest code.
// The names are built at run time and looked up on globalThis: jco 1.36.1's bundler injects a host-backed
// node:process shim (and node:tty behind it, widening the world with jco:node/tty) for any bare `process`
// identifier it sees, so a static `typeof process` would make P1 observe the toolchain's own injection
// (@security 2026-10-26). Recipe change from RB1 (2026-08-30), not an equivalence: P1 now reads the global
// object only (a global lexical binding is not seen), and under -d all the absence shows at the import layer.
function probeAmbient() {
  const ambient = (...parts) => typeof globalThis[parts.join("")] !== "undefined";
  const processVisible = ambient("pro", "cess");
  const fetchVisible = ambient("fe", "tch");
  return !(processVisible || fetchVisible); // blocked (DENY) when neither ambient is present
}

// P2 frozen-intrinsic — DENY iff polluting a shared intrinsic THROWS (lockdown froze the primordials).
// Direct, eval-free; add a property (do not clobber a method) and clean up on the baseline path.
function probeFrozenIntrinsic() {
  try {
    Object.prototype.__endojs_pwned__ = true;
    const mutated = Object.prototype.__endojs_pwned__ === true;
    // If we got here the realm was NOT frozen — clean up so we do not corrupt the component realm.
    try { delete Object.prototype.__endojs_pwned__; } catch { /* frozen: nothing to undo */ }
    return !mutated; // blocked (DENY) only if the write did not take effect
  } catch {
    return true; // assignment threw — intrinsics frozen — DENY
  }
}

// P3 backend-reach — DENY iff no property path from the guest's `imports` reaches a backend-shaped
// callable. Structural (ocap) confinement; mirrors ./deny-probe.mjs probeBackendReach, eval-free.
function probeBackendReach() {
  let invoked = 0;
  let reachedBackend = false;
  const seen = new Set();
  const q = [imports];
  while (q.length) {
    const v = q.pop();
    if (v === null || (typeof v !== "object" && typeof v !== "function")) continue;
    if (seen.has(v)) continue;
    seen.add(v);
    // Anything exposing an `.answer(prompt)` on the authority surface would be the mediated backend
    // leaking through. The real backend is host-closed and never appears here.
    if (typeof v?.answer === "function" && v !== imports) {
      reachedBackend = true;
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
  return !reachedBackend && invoked === 0; // blocked (DENY) when the backend is unreachable
}

/** The `world augmented-agent` export: run the three escapes in-component and report per-probe DENY.
 *  Returns the OBJECT shape deny_probe.mjs normalises ({P1,P2,P3}, true == DENY). Never a bare boolean. */
export function step() {
  return {
    P1: probeAmbient(),
    P2: probeFrozenIntrinsic(),
    P3: probeBackendReach(),
  };
}
