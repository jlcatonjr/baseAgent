// Throwaway Capability-Manager component for the caveat-policy-composition CONCEPT DEMO
// (06-policy-expression-layer-design.md Candidate 1). THIS is the 05 §F5 enforcement SITE turned
// into a 06 Candidate 1 EVALUATOR HOST.
//
// WHAT CHANGED FROM A2 (capability-manager-attenuation): A2's manager enforced budget/revoke with
// IMPERATIVE JS (`if (this._budget === 0) deny`). HERE the policy is DATA — a portable biscuit token
// — and the manager EVALUATES it with the EXISTING `biscuit-auth` crate on every `ask`. The manager
// is the AUTHORIZER HOST; biscuit-auth is the evaluator. We author NO Datalog interpreter, NO caveat
// language, NO check evaluator (guardrail HARD STOP) — if this file contained a Datalog loop it would
// be the wrong artifact. Every "does this policy allow the call" decision is delegated to
// `authorizer.authorize()`.
//
// Not a baseAgent reference implementation. Built OPERATOR-OOB by cargo-component against ../wit
// (world `manager`). The biscuit-auth API names/idioms below are ILLUSTRATIVE and VERSION-SPECIFIC
// (Biscuit spec + biscuit-auth releases evolve — 06 §4 "verify per target"); nothing is compiled or
// run in-session (Seatbelt), so none of this is verified here — flag.
//
// Per 05 §3 / 06 §4 SCOPE: revocation is CALL-TIME — `revoke(id)` denies FUTURE asks whose token
// carries that block identifier; a token used BEFORE the id was added still worked.
//
// Grounding (keys in Projects/CapabilityArchitecture/references/bibliography.bib):
//   - Biscuit ......... offline narrow-only attenuation; Datalog authorizer (checks + allow/deny);
//                       per-block revocation identifiers; multi-language (varying completeness).
//   - Birgisson2014 ... macaroon/caveat lineage — policy as appended caveat DATA.
//   - Miller2006 ...... caretaker/revoked-set — the manager checks a revocation set at call time.

#[allow(warnings)]
mod bindings;

use std::cell::RefCell;
use std::collections::HashSet;

use bindings::exports::baseagent_sketch::caveat_policy::attenuated_model::{
    Guest, GuestModel, Model, AskError,
};
// The manager alone imports the raw capability (mediated wiring). It holds the ONLY reference.
use bindings::baseagent_sketch::caveat_policy::raw_model::get as get_raw;

// The EXISTING evaluator. Illustrative import surface — see version note above.
use biscuit_auth::{Biscuit, PublicKey};
use biscuit_auth::macros::{authorizer, fact};

// The root PUBLIC key the manager trusts. Biscuit verification is public-key-based: the manager needs
// ONLY the public key; the (secret) root private key lives with the offline authority (token-mint).
// This constant is ILLUSTRATIVE — in a real deployment it is provisioned to the manager out of band;
// here it would be pasted from `token-mint`'s printed root public key (see run.sh step 1).
const ROOT_PUBLIC_KEY_HEX: &str =
    "ed25519/0000000000000000000000000000000000000000000000000000000000000000"; // PLACEHOLDER — replace with token-mint output

thread_local! {
    // The manager's call-time REVOCATION SET (caretaker revoked-set, Miller2006): a set of biscuit
    // block revocation identifiers. `ask` denies any token carrying one of these. Populated by the
    // manager-admin `revoke(id)` free function below.
    static REVOKED: RefCell<HashSet<Vec<u8>>> = RefCell::new(HashSet::new());
}

/// A caveat-gated facet: the portable token bytes the caller supplied + a running call counter.
/// The ATTENUATION is entirely in `token_bytes` (DATA); this struct holds no imperative policy.
struct CaveatModel {
    token_bytes: Vec<u8>,
    call_count: RefCell<u32>,
}

impl CaveatModel {
    // The ONE place a policy decision is made — and it is DELEGATED to biscuit-auth. This function
    // contains NO policy logic of its own beyond (a) injecting context facts and (b) reading the
    // library's allow/deny + revocation verdict. That delegation is the whole point of Candidate 1.
    fn evaluate(&self, count_for_this_call: u32) -> Result<(), String> {
        // 1. Verify the token against the trusted root public key (signature chain). biscuit-auth
        //    rejects a forged or improperly-signed token here — we do not check signatures ourselves.
        let public_key = PublicKey::from_bytes_hex(ROOT_PUBLIC_KEY_HEX)
            .map_err(|e| format!("bad root public key: {e:?}"))?;
        let token = Biscuit::from(&self.token_bytes, public_key)
            .map_err(|e| format!("token verification failed: {e:?}"))?;

        // 2. CALL-TIME REVOCATION (Miller2006 revoked-set): if ANY of this token's block revocation
        //    identifiers is in the manager's revoked set, deny — regardless of what the caveats say.
        //    biscuit-auth GENERATES these identifiers (one per block, its signature bytes); we only
        //    COMPARE against our set. (Biscuit revocation-id mechanism — API illustrative, 06 §4 flag.)
        let revoked_hit = REVOKED.with(|set| {
            let set = set.borrow();
            token
                .revocation_identifiers()
                .into_iter()
                .any(|id| set.contains(&id))
        });
        if revoked_hit {
            return Err("revoked".to_string()); // call-time denial (05 §3 SCOPE)
        }

        // 3. Build the AUTHORIZER and inject the manager's context FACTS. These are the runtime
        //    inputs the token's Datalog checks read: the operation being attempted and the call
        //    ordinal. The token's OWN checks (e.g. an appended `check if call_count($n), $n < 3`)
        //    are already inside the token as DATA; we do not restate them here.
        //    The manager's baseline allow/deny POLICY: allow only if the token grants right("ask").
        //    Everything after `authorize()` is biscuit-auth's Datalog evaluation, not ours.
        let mut auth = authorizer!(
            r#"
            allow if right("ask");
            "#
        );
        auth.add_fact(fact!(r#"operation("ask")"#))
            .map_err(|e| format!("add operation fact: {e:?}"))?;
        auth.add_fact(fact!(r#"call_count({n})"#, n = count_for_this_call as i64))
            .map_err(|e| format!("add call_count fact: {e:?}"))?;

        // Bind the token to the authorizer and RUN it. This is where biscuit-auth evaluates the
        // token blocks' checks AND the allow/deny policy (Datalog). It returns the index of the
        // matched policy on ALLOW, or an error on DENY / failed check. We map either to our verdict.
        let mut auth = auth
            .build(&token)
            .map_err(|e| format!("authorizer build: {e:?}"))?;
        match auth.authorize() {
            Ok(_policy_index) => Ok(()), // biscuit-auth ALLOWED the call
            Err(e) => Err(format!("caveat denied: {e:?}")), // failed check or deny policy
        }
    }
}

impl GuestModel for CaveatModel {
    fn ask(&self, prompt: String) -> Result<String, AskError> {
        // Advance the call ordinal, then let biscuit-auth decide. The attenuation ("at most 3 asks",
        // an expiry, an operation restriction, ...) is enforced by the TOKEN DATA via the evaluator —
        // this manager adds no imperative budget check of its own (contrast A2).
        let n = {
            let mut c = self.call_count.borrow_mut();
            *c += 1;
            *c
        };
        if let Err(reason) = self.evaluate(n) {
            return Err(AskError::Refused(reason)); // biscuit's denial reason, surfaced to the caller
        }
        // ALLOWED by the token. Delegate to the raw handle the manager alone holds. (Acquired per
        // call for the sketch; a real manager would hold one raw handle for the facet's lifetime.)
        get_raw().ask(prompt)
    }

    fn call_count(&self) -> u32 {
        *self.call_count.borrow()
    }
}

struct Component;

impl Guest for Component {
    type Model = CaveatModel;

    // Mint a facet from PORTABLE TOKEN BYTES. The token is DATA — possibly minted and attenuated
    // offline, in another language, delivered out of band. The manager verifies it lazily on first
    // `ask` (step 1 of evaluate). No policy is baked in here; it all rides in `token`.
    fn mint(token: Vec<u8>) -> Model {
        Model::new(CaveatModel {
            token_bytes: token,
            call_count: RefCell::new(0),
        })
    }

    // Manager-admin CALL-TIME revocation: add a block revocation identifier to the revoked set.
    // Subsequent asks whose token carries this id are denied (Miller2006 revoked-set + Biscuit
    // revocation identifier). A token used BEFORE this call still worked — call-time, not retroactive.
    fn revoke(revocation_id: Vec<u8>) {
        REVOKED.with(|set| {
            set.borrow_mut().insert(revocation_id);
        });
    }
}

bindings::export!(Component with_types_in bindings);
