// harden.mjs — the SES seam, degrading gracefully on the plain-node path.
//
// This is the ONE place the two run modes diverge. Under SES (`import 'ses'; lockdown()`),
// `globalThis.harden` is installed by lockdown() and makes an object transitively immutable
// (frozen own+inherited state), which — together with a locked-down realm whose intrinsics are
// frozen — is what turns a capability object into a genuinely tamper-proof ocap handle. On the
// plain-node path there is no SES, so `globalThis.harden` is undefined and this shim is the
// IDENTITY function.
//
// HONEST CEILING (doc 01 §2, doc 05 §F2/F3): on the plain-node path POLA rests on JS *closure
// capture* (a capability's private state lives in a closure variable that no reflection can reach —
// genuinely stronger than Python's slot sealing, which `gc`/`__dict__` can still pierce) PLUS
// language discipline. It is NOT the SES runtime boundary: without lockdown() the shared
// intrinsics/prototypes remain mutable (prototype pollution) and ambient host globals
// (globalThis, fetch, process) remain reachable. Closing that is exactly what the OPERATOR-OOB
// `harden.mjs` entry does — and SES-on-StarlingMonkey is UNVERIFIED per doc 05 §F3.
//
// Because `maybeHarden` reads `globalThis.harden` at CALL time (not import time), the same core
// modules harden for real when loaded AFTER lockdown() and are pass-through otherwise.

/** Transitively freeze `obj` iff SES lockdown() has installed a real `harden`; else return it as-is. */
export function maybeHarden(obj) {
  const h = globalThis.harden;
  return typeof h === "function" ? h(obj) : obj;
}

/** True when running inside a locked-down SES realm (real harden present). */
export function sesActive() {
  return typeof globalThis.harden === "function" && typeof globalThis.lockdown === "function";
}
