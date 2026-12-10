// Throwaway MIS-WIRED consumer — the NEGATIVE CONTROL for the attenuation prototype
// (05 §4 target 2; 05 §3 COMPOSITION residual "complete mediation depends on composition").
//
// This NON-JS (Rust) component imports the RAW, underlying capability DIRECTLY (world
// `consumer-miswired` -> import `raw-model`). The Capability-Manager is ABSENT from this wiring, so
// there is no budget and no revoke: the consumer can ask without limit. This is the "looks
// confined, enforces nothing" false-assurance residual (cf. 03 §6.4/T5) made observable.
//
// The lesson (05 §F5 second scope): naming the enforcement SITE is not enough — complete mediation
// is a COMPOSITION property. A wiring that hands any consumer a direct import of the underlying
// capability loses enforcement. PASS for the whole prototype REQUIRES this control to show
// enforcement LOST while the mediated wiring shows it HELD. Authors no metalanguage (guardrail).
//
// Bindings generated OPERATOR-OOB by cargo-component from ../wit (world `consumer-miswired`).

#[allow(warnings)]
mod bindings;

use bindings::baseagent_sketch::capability_manager::raw_model::get;
use bindings::Guest;

struct Component;

impl Guest for Component {
    // Returns true iff enforcement is LOST here (the expected negative-control outcome):
    // the raw handle has NO budget and NO revoke, so many asks all succeed.
    fn run() -> bool {
        let m = get(); // DIRECT raw handle — no manager interposed

        // Fire far more calls than any budget the mediated consumer was given. All should succeed,
        // because nothing is attenuating this path.
        let mut successes = 0u32;
        for i in 0..100 {
            if m.ask(format!("unbounded call {i}")).is_ok() {
                successes += 1;
            }
        }

        // There is no `revoke` and no `remaining_budget` on the raw resource — the type itself
        // carries no attenuation. Enforcement is structurally absent on this wiring.
        let enforcement_lost = successes == 100;

        // Interpreted by run.sh: for the NEGATIVE CONTROL, true == "enforcement lost as expected".
        enforcement_lost
    }
}

bindings::export!(Component with_types_in bindings);
