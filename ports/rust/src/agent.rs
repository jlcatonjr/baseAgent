//! The base `Agent` — a standard OOP ABM object, POLA-endowed (WIT `plain-agent.step`).
//!
//! Rust counterpart of `baseagent/agent.py`. An `Agent` is deliberately the same mental model as
//! NetLogo / MASON / MESA / Repast / Agents.jl: an object with state and a `step()` the scheduler
//! invokes each tick. What makes it POLA is that it reaches the world *only* through the capability
//! fields it OWNS — there is no `model` back-reference handing it ambient authority (see
//! `capability.rs`).
//!
//! The trait signature is exactly the one the WIT `plain-agent` world exports:
//!
//! ```wit
//! world plain-agent { import locale; import rng; import market; export step: func() -> bool; }
//! ```
//!
//! `step(&mut self) -> bool` returns *still-alive* (matching the WIT `-> bool` "returns still-alive"
//! contract used by Sugarscape's death rule; models where agents never die simply return `true`).
//!
//! An LLM-augmented agent (WIT `augmented-agent`) is *this same trait* implemented by a struct whose
//! fields additionally include a `model-access` handle — the augmentation changes the endowment
//! (the owned fields), not the trait. This crate ships only PLAIN agents (guardrail: no LLM/wasm).

/// The base agent contract: one activation, returning whether the agent is still alive.
///
/// `&mut self` is the point: an activation mutates the agent's own state and, through its owned
/// capability handles, the world it was endowed over — and *nothing else*, because those handles are
/// the agent's entire reachable authority.
pub trait Agent {
    /// One activation (one tick's worth of behaviour). Returns `true` if the agent survives the
    /// tick, `false` if it should be reaped by the model at end of tick.
    fn step(&mut self) -> bool;
}
