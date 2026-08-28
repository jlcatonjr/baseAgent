//! wasm/rust/src/lib.rs — the Rust GUEST for `world augmented-agent` (Route-W reference spoke).
//!
//! This is the *component binding* of the Schelling/ZI behaviour that already lives — as plain,
//! trusted, native Rust — in `ports/rust/` (`bin/schelling.rs`, `bin/zi_traders.rs`, `space.rs`,
//! `rng.rs`). It is NOT new model logic: it re-expresses one augmented agent's `step()` over the
//! FROZEN WIT surface, acquiring each capability through the host-minted accessor.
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

use bindings::baseagent::abm::{locale, market, model_access, rng};
use bindings::Guest;

/// The augmented agent's Schelling same-kind comfort threshold (from `ports/rust/bin/schelling.rs`:
/// content while the same-kind fraction of *occupied* neighbours meets this; isolated ⇒ content).
const THRESHOLD: f64 = 0.55;

/// The unit struct the world export is implemented on. It holds NO fields: an augmented agent's
/// endowment is the world's imports, not any captured state — the strongest possible statement of
/// "authority = imports, nothing ambient".
struct Component;

impl Guest for Component {
    /// One activation of the LLM-augmented Schelling agent. Returns still-alive (Schelling agents
    /// never die, so this is always `true`; the `bool` honours the WIT `step -> bool` contract and
    /// the fail-closed convention that a *refused* augmentation must never silently look like a good
    /// step — it degrades to the private-RNG fallback, it does not fabricate an answer).
    fn step() -> bool {
        // ── ACQUIRE each capability via its ACCESSOR — the HOST mints every scoped handle ──────────
        // A guest cannot fabricate a handle; `get_*` is the only door, and the host owns what is
        // behind it. This is the link-time endowment (doc 15 §4, Route-W).
        let view = locale::get_view(); // scoped to THIS agent's cell — never the whole grid
        let stream = rng::get_stream(); // this agent's PRIVATE reproducible stream
        let market_handle = market::get_handle(); // attenuated: post/observe, never the order book
        let model = model_access::get_model(); // MEDIATED model handle — the backend is NOT in scope

        // ── SCHELLING CENSUS — counts, not neighbour objects (POLA; ports/rust/space.rs) ──────────
        // `census` returns (same, other): neighbour identities/states never cross to the guest.
        let (same, other) = view.census(0);
        let total = same + other;
        let happy = total == 0 || (same as f64) / (total as f64) >= THRESHOLD;

        // ── RELOCATION, AUGMENTED (doc 01 §4: the ONE added authority is `model-access`) ──────────
        if !happy {
            // Bounded by move-radius; never arbitrary cells. `mut` so we can move a chosen `Cell`
            // out by value (swap_remove) — robust whether or not the generated `Cell` derives `Copy`.
            let mut empties = view.empty_cells();
            if !empties.is_empty() {
                let n = empties.len();
                // The augmentation: consult the model for a relocation choice. The ONLY path to the
                // model is `ask`, and it is mediated by the host (revocation + budget + fail-closed).
                // We NEVER hold the backend — there is no name for it in this world.
                let prompt = format!(
                    "Schelling: unhappy (same={same}, other={other}); choose 0..{n} of the empty cells"
                );
                let choice = match model.ask(&prompt) {
                    // Advice is DATA (C-4): we bound it into the valid index range; a compromised or
                    // adversarial model can never move us outside our own empty-cell endowment.
                    Ok(answer) => parse_bounded_index(&answer, n),
                    // FAIL-CLOSED: a refused / rate-limited / unavailable augmentation degrades to the
                    // agent's private randomness — the plain-agent behaviour — never to a wild move.
                    Err(_) => stream.int_below(n as u32) as usize,
                };
                let target = empties.swap_remove(choice); // move the endowed cell out by value
                view.move_to(target);
            }
        }

        // ── A ZI-flavoured market gesture — exercises the `market` capability (ports/rust/zi_traders)
        // Post a random no-loss-style bid; observe best quote. This never reveals the book or another
        // trader's private value — the handle is attenuated to exactly these operations.
        let _best = market_handle.best_bid();
        market_handle.post_bid(stream.next() * 100.0);

        true // Schelling agents never die (WIT `step -> bool` = still-alive)
    }
}

/// Interpret the model's free-text answer as a cell index, clamped into `[0, len)`.
///
/// The model's reply is untrusted CONTENT (Constitutional C-4): we parse the first integer we find
/// and clamp it, so no answer — malformed, hostile, or huge — can drive `move_to` outside the
/// agent's own empty-cell endowment. If nothing parses, fall back to index 0 (still a valid, endowed
/// cell). This keeps the augmentation's authority strictly inside the endowment the host minted.
fn parse_bounded_index(answer: &str, len: usize) -> usize {
    debug_assert!(len > 0, "caller guarantees a non-empty empty-cell list");
    let parsed = answer
        .split(|c: char| !c.is_ascii_digit())
        .find(|s| !s.is_empty())
        .and_then(|s| s.parse::<usize>().ok())
        .unwrap_or(0);
    parsed % len
}

// Wire the world export. `export!` registers `Component` as the implementation of `world
// augmented-agent`'s `step`. `with_types_in bindings` is the current cargo-component idiom (older
// wit-bindgen used a bare `export!(Component)` — see BUILD.md if the macro form differs under the
// operator's pinned version).
bindings::export!(Component with_types_in bindings);
