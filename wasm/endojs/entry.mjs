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
// ── STATIC IMPORTS + lockdown() BEFORE makeGuest() (componentize-js / StarlingMonkey) ────────────
// StarlingMonkey's Wizer pre-initializer does NOT support top-level await or dynamic `import()` (it
// parse-errors: "expected expression, got '.'" — confirmed on the operator's first componentize run),
// so the guest is a STATIC import. The SES sequencing still holds where it matters: all static
// imports evaluate first, THEN this module body runs `lockdown()` and only AFTER that calls
// `makeGuest(imports)` — so the agent and every capability it mints are built inside the already-
// locked realm and harden for real. The one honest caveat: module-LEVEL constants in the statically
// imported `ports/endojs` core (e.g. `NO_ENDOWMENT`) evaluate their `maybeHarden` before lockdown, so
// those specific shared constants are not transitively frozen. The per-agent runtime capabilities —
// the ones that carry authority — are hardened. `maybeHarden` reads `globalThis.harden` at CALL time
// (see ../../ports/endojs/harden.mjs), which is what makes the post-lockdown `makeGuest()` call work.
//
// PACKAGING NOTE (doc 05 §F3): if StarlingMonkey forbids runtime eval, SES's precompiled/no-eval
// module path (`__syncModuleFunctor__`) is the mandatory route — UNVERIFIED here. Whether
// lockdown()/harden() actually hold inside StarlingMonkey is the open question the operator's in-wasm
// `deny-probe` run answers. See ./BUILD.md.

// eslint-disable-next-line import/no-unresolved  -- 'ses' is an operator-OOB npm dependency (pin in BUILD.md)
import "ses"; // installs globalThis.lockdown and globalThis.harden

// WIT imported interfaces — componentize-js resolves these module specifiers from `world
// augmented-agent`. They are the host's minted-accessor shims (inert; safe to hoist above lockdown).
import { getView } from "baseagent:abm/locale@0.1.0";
import { getStream } from "baseagent:abm/rng@0.1.0";
import { getHandle } from "baseagent:abm/market@0.1.0";
import { getModel } from "baseagent:abm/model-access@0.1.0";

// The guest factory — STATIC import (no dynamic import; StarlingMonkey pre-init forbids it). Its
// module body only DEFINES makeGuest; it does not mint agent capabilities at import time.
import { makeGuest } from "./guest.mjs";

// Freeze the realm NOW, before makeGuest() runs below. Options mirror Endo's tamed-realm defaults; a
// production confinement build tightens errorTaming.
lockdown({ errorTaming: "unsafe", stackFiltering: "verbose", overrideTaming: "severe" });

// Re-shape the WIT bindings into the Phase-0 jco-shaped namespace `makeGuest` expects (identical to
// ../host/host.mjs's `imports`). This is the SAME guest object validated by ./run-conformance.mjs.
const imports = {
  "baseagent:abm/locale": { getView },
  "baseagent:abm/rng": { getStream },
  "baseagent:abm/market": { getHandle },
  "baseagent:abm/model-access": { getModel },
};

// LAZY construction (componentize-js / Wizer constraint): imported functions may NOT be called during
// Wizer pre-initialization — `makeGuest` calls the host accessors (get-view/…), so it must run at
// RUNTIME, not at module top level. Build the guest on the first `step()` call. `lockdown()` already
// ran at pre-init (it calls no imports), so `maybeHarden` is real by the time this runs.
let guest = null;

/** The `world augmented-agent` export: one activation of the SES-hardened agent. Returns still-alive. */
export function step() {
  if (guest === null) guest = makeGuest(imports);
  return guest.step();
}
