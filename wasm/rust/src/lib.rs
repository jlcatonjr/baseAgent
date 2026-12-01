//! wasm/rust/src/lib.rs — the Rust GUEST for `world augmented-agent` (Route-W reference spoke).
//!
//! This is a *generic confined actuator*: it contains NO model logic. The model (world state, rules,
//! scheduling, prompt and reply parsing) runs in the HOST (`wasm/demo/model-hosts.mjs`), not in this
//! guest; the native Rust models in `ports/rust/` are not compiled in. Each `step()` asks the host-mediated
//! model for an action and executes it over the FROZEN WIT surface, acquiring each capability through the
//! host-minted accessor. (Corrected 2026-10-02; see LLMWorkflowReliabilityABM report #17.)
//!
//! ─────────────────────────────────────────────────────────────────────────────────────────────
//! THE doc-08 §4.1 DUAL AXIS — TWO DISTINCT GUARANTEES, KEPT DISTINCT
//! ─────────────────────────────────────────────────────────────────────────────────────────────
//!
//!  1. OWNERSHIP = COMPILE-TIME POLA (proven by SOURCE REVIEW of *this* file).
//!     The guest's entire authority is the world's IMPORTS. `cargo component` generates a `bindings`
//!     module containing exactly `locale`, `rng`, `market`, `model_access` — and NOTHING else. There
//!     is no symbol anywhere in this crate for "the backend", "the grid", "the order book", or any
//!     other trader's private value: the guest cannot even *name* un-imported authority, so no line
//!     of code — honest or hostile — can reach it. "No ambient authority" is here a property of the
//!     names the type system permits, checked when this crate compiles. This is the SAME claim
//!     `ports/rust/src/capability.rs` makes for owned struct fields, now lifted to the *component's*
//!     import surface (endowment = imports, wired at link time before `step` runs).
//!
//!  2. THE WASM SANDBOX = RUNTIME ISOLATION (proven by the HARNESS on the operator's ARTIFACT).
//!     Source review cannot prove the *binary* cannot escape — that is the wasm boundary's job, at
//!     run time, on a real `.wasm`. `wasm/harness/conformance.mjs` asserts, behaviourally, that the
//!     backend is unreachable from the guest's imports and that `model.ask` stays mediated
//!     (revoke → refused; past budget → rate-limited). That proof is the OPERATOR's, produced per
//!     `BUILD.md`; this source file cannot stand in for it.
//!
//!  Do not conflate them: (1) is what you can read here; (2) is what the harness must still show.
//!
//! ─────────────────────────────────────────────────────────────────────────────────────────────
//! BINDINGS (cargo-component / wit-bindgen) — version-fragile; see Cargo.toml + BUILD.md (audit O4)
//! ─────────────────────────────────────────────────────────────────────────────────────────────
//! `cargo component build` generates `src/bindings.rs` from `wit/` (world = `augmented-agent`) and
//! makes it available as the `bindings` module. Under the pinned wit-bindgen this yields:
//!   * `bindings::Guest`                       — trait with `fn step() -> bool` (the world export).
//!   * `bindings::baseagent::abm::locale`      — module with `get_view() -> View` and resource `View`
//!                                               ({ here, census(tag)->(u32,u32), empty_cells,
//!                                                 resource_at(Cell)->f64, move_to(Cell) }) + `Cell`.
//!   * `bindings::baseagent::abm::rng`         — `get_stream() -> Stream`; `Stream::{next, int_below}`.
//!   * `bindings::baseagent::abm::market`      — `get_handle() -> Handle`; post/observe methods.
//!   * `bindings::baseagent::abm::model_access`— `get_model() -> Model`; `Model::ask(&str)
//!                                               -> Result<String, AskError>`; `AskError` variant.
//! Exact module PATHS and method receiver/`&str`-vs-`String` conventions shift across wit-bindgen
//! releases — if any accessor or resource does not bind cleanly under the operator's pinned
//! toolchain, that is a CONTRACT-EXERCISER finding: report it to `main` (the Phase-0 owner) BEFORE
//! diverging. Do NOT fork the WIT.

// `cargo component build` writes src/bindings.rs; it is a generated artifact (git-ignored). This
// crate does not compile standalone with a plain `cargo build` — only through cargo-component, which
// injects `bindings` first. See BUILD.md.
#[allow(warnings)]
mod bindings;

// The generic actuator uses locale + market + model-access; the world also imports `rng`, but all
// randomness lives in the host's model policy, so `rng` is intentionally not brought into scope
// (the linker drops the unused import — the built component imports only what it calls).
use bindings::baseagent::abm::{locale, market, model_access};
use bindings::Guest;

/// "y N" benchmark cap, the same in the C, C++, Rust and Endo.js guests (tests/test_guest_y_cap.py).
const Y_MAX_ITERS: u32 = 1_000_000;

/// The unit struct the world export is implemented on. It holds NO fields: an augmented agent's
/// endowment is the world's imports, not any captured state — the strongest possible statement of
/// "authority = imports, nothing ambient".
struct Component;

impl Guest for Component {
    /// One activation of the generic CONFINED ACTUATOR (doc 01 §4): the agent delegates its decision
    /// to the mediated model (the host is the model policy — Schelling / Sugarscape / ZI, with the
    /// LIVE parameters) and ACTUATES the result through its capabilities. It reads its own position
    /// (a POLA locale read), asks the model for an ACTION, and executes it. The intelligence lives in
    /// the model; the agent is the hands. Fail-closed: a refused ask → stay.
    ///
    /// Action protocol: "m X Y" move · "b P"/"a P" post bid/ask (int price) · "d" die · else stay.
    fn step() -> bool {
        let view = locale::get_view(); // scoped to THIS agent's cell — never the whole grid
        let here = view.here();
        let prompt = format!("act {} {}", here.x, here.y);
        let model = model_access::get_model(); // MEDIATED — the backend is NOT nameable in this world
        let ans = match model.ask(&prompt) {
            Ok(a) => a,
            Err(_) => return true, // fail-closed: stay
        };
        // The reply is untrusted DATA (C-4): parse the action + its integer args, bounded by capability.
        let mut nums = ans
            .split(|c: char| !c.is_ascii_digit())
            .filter(|s| !s.is_empty())
            .filter_map(|s| s.parse::<u32>().ok());
        match ans.trim_start().chars().next().unwrap_or('s') {
            'm' => {
                if let (Some(x), Some(y)) = (nums.next(), nums.next()) {
                    view.move_to(locale::Cell { x, y }); // move ONLY within the endowed locale
                }
                true
            }
            'b' => {
                if let Some(p) = nums.next() {
                    market::get_handle().post_bid(p as f64); // attenuated: post only, never the book
                }
                true
            }
            'a' => {
                if let Some(p) = nums.next() {
                    market::get_handle().post_ask(p as f64);
                }
                true
            }
            'y' => {
                // BENCHMARK action "y N": run N iterations of a 32-bit integer-mix loop IN RUST, then
                // post the result as a bid — a non-elidable capability sink (wasm/bench/bench-compute.mjs).
                // Same 4 ops as the C and Endo.js guests, so the sweep's slope isolates raw compute.
                // The reply is untrusted, so N is capped at Y_MAX_ITERS (1,000,000 = 50x bench-compute.mjs's W = 20,000) in all four
                // guests alike: an out-of-range N cannot spin the guest (a liveness bound; tests/test_guest_y_cap.py checks parity).
                let n = nums.next().unwrap_or(0).min(Y_MAX_ITERS);
                let mut h: u32 = here.x.wrapping_mul(73856093) ^ here.y.wrapping_mul(19349663) ^ 0x9e37_79b9;
                for _ in 0..n {
                    h ^= h << 13;
                    h ^= h >> 17;
                    h ^= h << 5;
                    h = h.wrapping_mul(0x9e37_79b1);
                }
                market::get_handle().post_bid((h % 1000) as f64);
                true
            }
            'd' => false, // died (e.g. Sugarscape starvation) — the host reaps
            _ => true,    // "s" / unknown → stay
        }
    }
}

// Wire the world export. `export!` registers `Component` as the implementation of `world
// augmented-agent`'s `step`. `with_types_in bindings` is the current cargo-component idiom (older
// wit-bindgen used a bare `export!(Component)` — see BUILD.md if the macro form differs under the
// operator's pinned version).
bindings::export!(Component with_types_in bindings);
