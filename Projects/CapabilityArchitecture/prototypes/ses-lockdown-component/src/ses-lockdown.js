// Throwaway JS module for the SES-lockdown-in-a-component prototype (05 §4 target 1).
//
// Question it settles (05 §F2 PARTIAL, §F3 UNVERIFIED-1): does SES `lockdown()` run inside a
// componentize-js / StarlingMonkey WASM component, does it freeze the intrinsics (including
// StarlingMonkey's added host builtins), and does a `Compartment` (eval path) work — OR must the
// no-eval precompiled path be used because the packaged engine forbids runtime eval?
//
// It is NOT a baseAgent component and authors no metalanguage or reference implementation
// (guardrail HARD STOP). It exists only to make the SES-in-component mechanism observable.
//
// Packaging: `import 'ses'` is bundled into the component by componentize-js. `lockdown()` and
// `harden()` DO NOT themselves require runtime eval; only `Compartment.prototype.evaluate` does.
// So this module probes BOTH: the always-available lockdown/harden path, and the eval-dependent
// Compartment path (in a try/catch), which tells the operator WHICH SES packaging route applies.

import 'ses';

// componentize-js maps the WIT export `run: func() -> bool` to a named export `run`.
export function run() {
  const log = (...a) => console.error('[ses-lockdown]', ...a); // stderr: transcript diagnostics

  // ---- (1) lockdown(): the load-bearing call. Must not throw. --------------------------------
  let lockdownOk = false;
  try {
    // eslint-disable-next-line no-undef  (SES installs `lockdown` as a global)
    lockdown();
    lockdownOk = true;
    log('lockdown() returned normally');
  } catch (e) {
    log('lockdown() THREW:', e && e.message ? e.message : String(e));
  }

  // ---- (2) Are the core intrinsics frozen? SES freezes the primordials on lockdown. ----------
  // If lockdown ran but these are NOT frozen, SES did not actually tame this engine.
  const intrinsicsFrozen =
    Object.isFrozen(Object) &&
    Object.isFrozen(Object.prototype) &&
    Object.isFrozen(Function.prototype) &&
    Object.isFrozen(Array.prototype);
  log('intrinsics frozen (Object/Object.proto/Function.proto/Array.proto):', intrinsicsFrozen);

  // ---- (3) harden() a sample object. After harden the transitive graph must be frozen. -------
  let hardenOk = false;
  try {
    // eslint-disable-next-line no-undef  (SES installs `harden` as a global)
    const sample = harden({ a: 1, nested: { b: 2 } });
    hardenOk = Object.isFrozen(sample) && Object.isFrozen(sample.nested);
    // Prove tamper-resistance: writing a hardened prop must throw in strict mode.
    let tamperRejected = false;
    try { sample.a = 99; } catch (_) { tamperRejected = true; }
    log('harden() froze sample transitively:', hardenOk, '| tamper rejected:', tamperRejected);
  } catch (e) {
    log('harden() THREW:', e && e.message ? e.message : String(e));
  }

  // ---- (4) EVAL PATH probe: does Compartment.evaluate work in this component? -----------------
  // If StarlingMonkey/componentize-js forbids runtime eval, this throws — which is NOT a failure
  // of the prototype: it just means the NO-EVAL precompiled route (step 5) is the one to use.
  let compartmentEvalWorks = false;
  try {
    // eslint-disable-next-line no-undef  (SES installs `Compartment` as a global)
    const c = new Compartment();
    compartmentEvalWorks = c.evaluate('1 + 1') === 2;
    log('Compartment.evaluate (EVAL path) works:', compartmentEvalWorks);
  } catch (e) {
    log('Compartment.evaluate (EVAL path) unavailable:', e && e.message ? e.message : String(e),
        '=> use the NO-EVAL precompiled route (see README step 5 / 05 §F3).');
  }

  // ---- (5) NO-EVAL path note (settled at PACKAGING time, not here) ----------------------------
  // SES runs eval-restricted engines via a precompiled module functor: `__syncModuleFunctor__`
  // is "used instead of the evaluation of the __syncModuleProgram__ string ... intended to be
  // used in environments where eval is not available" (Ses, VERIFIED). Demonstrating that route
  // requires bundling a submodule ahead-of-time (@endo/bundle-source / importBundle) rather than
  // calling eval at runtime — the run.sh README documents the two packaging routes. This module
  // does NOT depend on eval for its PASS verdict; lockdown()+harden() are the load-bearing checks.

  // ---- verdict: SES is viable IN-COMPONENT iff lockdown ran AND intrinsics are frozen. --------
  const pass = lockdownOk && intrinsicsFrozen && hardenOk;
  log('VERDICT (lockdownOk && intrinsicsFrozen && hardenOk):', pass,
      '| Compartment/eval available:', compartmentEvalWorks,
      '(eval availability does NOT gate PASS — no-eval route exists)');
  return pass;
}
