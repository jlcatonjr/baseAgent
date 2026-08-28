//! # baseAgent — Rust port (the dual-axis anchor, doc 08 §4.1)
//!
//! A POLA-structured agent-based-modeling core, in std-only, dependency-free Rust, binding to the
//! same language-neutral contracts every port binds to:
//!
//! * the **interface spine** — `wit/baseagent-abm.wit` (the `plain-agent` world: `locale`, `rng`,
//!   `market`, and `export step: func() -> bool`); and
//! * the **data spine** — `viz/trace-schema.md` (`baseagent-trace/v1`), emitted by [`trace::Trace`].
//!
//! ## Why Rust is the reference anchor (doc 08 §4.1)
//!
//! doc 08 §4.1 names Rust the *dual-axis maximum*: it is the one target where **POLA fidelity** and
//! **low-level performance** coincide, because Rust's ownership model maps directly onto the WIT
//! capability model —
//!
//! | WIT            | Rust                        | POLA meaning                                            |
//! |----------------|-----------------------------|--------------------------------------------------------|
//! | `own<T>`       | move / by-value `T`         | authority is *held*; granting it is a visible transfer |
//! | `borrow<T>`    | `&T` / `&mut T`             | authority is *lent* for a bounded scope, then returns  |
//! | resource       | a struct with private fields| the handle, never the underlying world object          |
//! | no ambient auth| no globals; owned fields only| unreachable-by-construction, checked at compile time  |
//!
//! In the Python and C anchors, "an agent acts only on what it was handed" is *asserted* — the
//! process still contains the model, the grid, and a global RNG, reachable by reflection (Python) or
//! pointer arithmetic (C). In **safe** Rust the agent's reachable authority is *exactly* the set of
//! fields it owns, and the compiler rejects any attempt to name more. See [`capability`] for where
//! `&mut`/move mechanically enforce the endowment discipline the other anchors only assert — and for
//! the two honest ceilings that remain (Route-C FFI forgeability; interior-sharing runtime checks).
//!
//! ## Guardrail
//!
//! Plain-agent models ONLY — no LLM `model-access` capability, no wasm component build. The
//! augmentation seam (doc 01 §4) is documented in [`capability`] but not exercised.
//!
//! ## Layout
//!
//! - [`agent`]      — the base `Agent` trait (`step(&mut self) -> bool`).
//! - [`capability`] — the endowment-as-ownership model; the POLA core; honest ceilings.
//! - [`rng`]        — the private randomness capability (WIT `rng`).
//! - [`space`]      — the model-owned `Grid` + the scoped `Locale` capability (WIT `locale`).
//! - [`scheduler`]  — capability-blind activation order.
//! - [`trace`]      — the `baseagent-trace/v1` JSON emitter (hand-rolled; no serde).
//!
//! The three models live in `src/bin/{schelling,sugarscape,zi_traders}.rs`. Each defines its *own*
//! model-specific capability (a neighbour census, a sugar view, a market handle) on top of this
//! frozen core — exactly as the Python `models/` build on `baseagent/` without editing it.

pub mod agent;
pub mod capability;
pub mod rng;
pub mod scheduler;
pub mod space;
pub mod trace;

pub use agent::Agent;
pub use capability::{Capability, Endowment, NoEndowment};
pub use rng::Rng;
pub use scheduler::{RandomActivation, Scheduler, SequentialActivation};
pub use space::{Cell, Grid, Locale, Occupant};
pub use trace::{Event, Frame, Trace};
