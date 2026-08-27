// Throwaway MEDIATED consumer for the caveat-policy-composition CONCEPT DEMO (06 Candidate 1).
//
// CROSS-LANGUAGE: this is a JS (componentize-js) component that HOLDS portable biscuit token bytes
// (opaque DATA — `list<u8>`) and drives the RUST manager's biscuit-auth evaluator across the WIT
// boundary. The JS holder does NOT evaluate, verify, attenuate, or even parse the token — it only
// CARRIES the bytes and passes them to `mint`. That is Candidate 1's core: policy is DATA; only the
// evaluator HOST needs a biscuit implementation. (Contrast A2, where the JS side was the enforcer;
// here enforcement moved into the token + the Rust evaluator, and JS is a mere holder.)
//
// It exercises the two policy-as-DATA demos the manager evaluates and reports whether the manager
// ENFORCED them across the language boundary. Authors no metalanguage/evaluator (guardrail HARD STOP).
//
// The token / revocation-id byte constants below are ILLUSTRATIVE PLACEHOLDERS — in a real run they
// are produced by `token-mint` (run.sh step 1) and delivered out of band. Nothing runs in-session
// (Seatbelt), so these are not real tokens and nothing is verified here — flag. Import specifiers and
// the result/throw idiom follow jco conventions and are VERSION-SPECIFIC.

import { mint, revoke } from 'baseagent-sketch:caveat-policy/attenuated-model';

// --- ILLUSTRATIVE token DATA (replace with token-mint output; delivered out of band) --------------
// In a real run these are the base64-decoded bytes of BASE_TOKEN_B64 / ATTENUATED_TOKEN_B64 and the
// hex-decoded REVOCATION_ID from token-mint. Kept as empty placeholders here: NOTHING RUNS in-session.
const ATTENUATED_TOKEN = new Uint8Array(/* base+`check if call_count($n), $n < 3` — from token-mint */);
const BASE_TOKEN       = new Uint8Array(/* base authority token granting right("ask") — from token-mint */);
const BASE_REVOCATION_ID = new Uint8Array(/* the base token block's revocation identifier — from token-mint */);

// jco surfaces `result<string, ask-error>` by THROWING on the err path. Treat a throw as "refused".
function asked(model, prompt) {
  try {
    model.ask(prompt);
    return true; // Ok — the manager's biscuit evaluator ALLOWED the call
  } catch (_e) {
    return false; // Err(ask-error) — biscuit DENIED (failed check / deny policy / revoked)
  }
}

export const run = () => {
  // ============================================================================================
  // DEMO 1 — MONOTONIC ATTENUATION (policy is DATA; biscuit enforces narrow-only at the evaluator).
  //   The attenuated token appended `check if call_count($n), $n < 3`. The manager injects
  //   call_count = 1,2,3,... so the FIRST TWO asks pass the check and the THIRD (call_count = 3)
  //   FAILS it → biscuit denies. The base token had NO such check, so it would allow all three.
  //   Denial here — WITHOUT the manager containing any budget code — is the whole demonstration.
  // ============================================================================================
  const att = mint(ATTENUATED_TOKEN);
  const a1 = asked(att, 'attenuated #1');            // expect Ok  (call_count 1 < 3)
  const a2 = asked(att, 'attenuated #2');            // expect Ok  (call_count 2 < 3)
  const a3 = asked(att, 'attenuated #3-over-cap');   // expect DENIED (call_count 3, fails `< 3`)
  const attenuation_enforced = a1 && a2 && !a3 && att.callCount() === 3;

  // ============================================================================================
  // DEMO 2 — CALL-TIME REVOCATION (Miller2006 revoked-set + biscuit revocation identifier).
  //   The BASE token would otherwise allow unbounded asks. First ask succeeds. Then the manager-admin
  //   `revoke(id)` adds the base token block's revocation identifier to the manager's revoked set.
  //   The NEXT ask is denied. Note: the first ask WORKED — revocation is CALL-TIME, not retroactive
  //   (05 §3 SCOPE): a token used BEFORE revocation propagates still succeeded.
  // ============================================================================================
  const base = mint(BASE_TOKEN);
  const before_revoke = asked(base, 'base #1 (pre-revoke)');   // expect Ok (unbounded base token)
  revoke(BASE_REVOCATION_ID);                                  // manager adds id to its revoked set
  const after_revoke = asked(base, 'base #2 (post-revoke)');   // expect DENIED (revoked)
  const revocation_enforced = before_revoke && !after_revoke;

  // PASS for the mediated half requires BOTH policy-as-DATA demos to have been ENFORCED by the
  // biscuit evaluator across the JS->Rust boundary.
  return attenuation_enforced && revocation_enforced;
};
