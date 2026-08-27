// Throwaway raw-backend component for the cross-language attenuation prototype (05 §4 target 2).
//
// It EXPORTS the UNDERLYING, unattenuated `raw-model`: an `ask` with NO budget and NO revoke. This
// is the authority the Capability-Manager is meant to wrap. In the mediated wiring only the manager
// imports this; in the mis-wired negative control the consumer imports it directly (enforcement
// lost). It is NOT a real model and authors no metalanguage (guardrail HARD STOP) — `ask` returns
// a canned echo so the boundary behavior, not the "model," is what is observable.
//
// Bindings are generated OPERATOR-OOB by cargo-component from ../wit (world `raw-backend`). The
// module paths below follow cargo-component's generated `bindings` layout and are ILLUSTRATIVE;
// exact names depend on the wit-bindgen version (see run.sh notes).

#[allow(warnings)]
mod bindings;

use bindings::exports::baseagent_sketch::capability_manager::raw_model::{
    Guest, GuestModel, Model, AskError,
};

/// The raw model handle. No state beyond identity — deliberately UNLIMITED authority.
struct RawModel;

impl GuestModel for RawModel {
    fn ask(&self, prompt: String) -> Result<String, AskError> {
        if prompt.is_empty() {
            return Err(AskError::Refused("empty prompt".to_string()));
        }
        // Canned "completion" — the point is that ask ALWAYS succeeds here (no budget, no revoke).
        Ok(format!("[raw-model] completion for: {prompt}"))
    }
}

struct Component;

impl Guest for Component {
    type Model = RawModel;

    fn get() -> Model {
        Model::new(RawModel)
    }
}

bindings::export!(Component with_types_in bindings);
