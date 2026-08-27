// Throwaway MEDIATED consumer for the cross-language attenuation prototype (05 §4 target 2).
//
// A NON-JS (Rust) component that imports ONLY the attenuated `model` facet exported by the JS
// Capability-Manager. It deliberately tries to EXCEED the budget and to call AFTER revoke, then
// reports whether the manager's enforcement held ACROSS the language boundary (Rust caller,
// JS enforcer). PASS here = attenuation + revoke observed. It authors no metalanguage (guardrail).
//
// Bindings generated OPERATOR-OOB by cargo-component from ../wit (world `consumer-mediated`).
// Generated module/name paths are ILLUSTRATIVE (wit-bindgen-version specific; see run.sh notes).

#[allow(warnings)]
mod bindings;

use bindings::baseagent_sketch::capability_manager::attenuated_model::{mint, AskError};
use bindings::Guest;

struct Component;

impl Guest for Component {
    // Returns true iff the manager ENFORCED budget + revoke against this Rust caller.
    fn run() -> bool {
        // Mint an attenuated facet with a budget of exactly 2 calls.
        let m = mint(2);

        let budget_start = m.remaining_budget(); // expect 2
        let ok1 = m.ask("first".to_string()).is_ok(); // expect Ok, budget -> 1
        let ok2 = m.ask("second".to_string()).is_ok(); // expect Ok, budget -> 0
        let budget_after = m.remaining_budget(); // expect 0

        // Third call must be DENIED — budget exhausted (attenuation enforced).
        let third = m.ask("third-over-budget".to_string());
        let denied_over_budget = matches!(third, Err(AskError::Refused(_)));

        // Now revoke, then call again — must be DENIED (call-time revoke enforced).
        m.revoke();
        let after_revoke = m.ask("after-revoke".to_string());
        let denied_after_revoke = matches!(after_revoke, Err(AskError::Refused(_)));

        let pass = budget_start == 2
            && ok1
            && ok2
            && budget_after == 0
            && denied_over_budget
            && denied_after_revoke;

        // Diagnostics: in a real run these would print; kept as the returned verdict here since the
        // world export is just `run() -> bool`. run.sh interprets true/false as PASS/FAIL.
        pass
    }
}

bindings::export!(Component with_types_in bindings);
