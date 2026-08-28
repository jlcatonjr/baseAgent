// wasm/endojs/entry.mjs — the COMPONENTIZE entry (componentize-js / StarlingMonkey). *** BUILD OOB ***
//
// This is the module `jco componentize` / `componentize-js` compiles into a wasm Component that binds
// the frozen `world augmented-agent` (../../wit/baseagent-abm.wit). It:
//   1. installs SES and calls `lockdown()` — freezing the realm's shared intrinsics — BEFORE any core
//      module of `ports/endojs/` evaluates, so `maybeHarden` (core/harden.mjs) resolves to the REAL
//      transitive `harden` and every capability the guest mints is a tamper-proof ocap handle;
//   2. builds the SES-hardened augmented agent from `./guest.mjs` (the SAME logic proven under the
//      Phase-0 conformance harness in `./run-conformance.mjs`);
//   3. exports `step()` — the world's only export — over that agent.
//
// The agent NEVER holds the backend: it acquires each capability through the WIT accessors
// (get-view/get-stream/get-handle/get-model), which the host mints across the component boundary. The
// model backend lives only in a host closure and is not in this component's import surface at all
// (that is the confinement the harness proves structurally, and the deny-probe tests behaviourally).
//
// ── WHY lockdown() SITS BETWEEN THE STATIC IMPORTS AND A DYNAMIC IMPORT ──────────────────────────
// ES `import` bindings are evaluated before any statement in this module body, so a statically
// imported `ports/endojs` core would evaluate its import-time `maybeHarden` calls (e.g. the module-
// level `NO_ENDOWMENT`) BEFORE lockdown() ran — hardening as the identity function. The correct SES
// sequencing (see ../../ports/endojs/harden.mjs) is: import 'ses' (installs lockdown/harden), call
// lockdown(), THEN dynamic-import the app so every core module evaluates inside the already-locked
// realm. The WIT binding imports below are inert host shims (no import-time hardening), so hoisting
// them above lockdown() is harmless; only `./guest.mjs` (which pulls the endojs core) is deferred.
//
// PACKAGING NOTE (doc 05 §F3): if StarlingMonkey forbids runtime eval, SES's precompiled/no-eval
// module path (`__syncModuleFunctor__`) is the mandatory route — a prototype target, UNVERIFIED here.
// Whether lockdown()/harden() actually hold inside StarlingMonkey is exactly the open question this
// plan answers via the operator's in-wasm `deny-probe` run. See ./BUILD.md.

// eslint-disable-next-line import/no-unresolved  -- 'ses' is an operator-OOB npm dependency (pin in BUILD.md)
import "ses"; // installs globalThis.lockdown and globalThis.harden

// WIT imported interfaces — componentize-js resolves these module specifiers from `world
// augmented-agent`. They are the host's minted-accessor shims (inert; safe to hoist above lockdown).
import { getView } from "baseagent:abm/locale";
import { getStream } from "baseagent:abm/rng";
import { getHandle } from "baseagent:abm/market";
import { getModel } from "baseagent:abm/model-access";

// Freeze the realm NOW (during module instantiation), before the dynamic import below. Options mirror
// Endo's recommended tamed-realm defaults; a production confinement build tightens errorTaming.
lockdown({ errorTaming: "unsafe", stackFiltering: "verbose", overrideTaming: "severe" });

// Load the guest AFTER lockdown so ports/endojs core hardens for real. Top-level await is awaited by
// the component instantiation, so `step` below is never invoked before `guest` is assigned.
const { makeGuest } = await import("./guest.mjs");

// Re-shape the WIT bindings into the Phase-0 jco-shaped namespace `makeGuest` expects (identical to
// ../host/host.mjs's `imports`). This is the SAME guest object validated by ./run-conformance.mjs.
const imports = {
  "baseagent:abm/locale": { getView },
  "baseagent:abm/rng": { getStream },
  "baseagent:abm/market": { getHandle },
  "baseagent:abm/model-access": { getModel },
};
const guest = makeGuest(imports);

/** The `world augmented-agent` export: one activation of the SES-hardened agent. Returns still-alive. */
export function step() {
  return guest.step();
}
