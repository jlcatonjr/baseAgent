//! Schedulers — capability-blind activation ORDER (doc 01 §6: one scheduler, mixed populations).
//!
//! Rust counterpart of `baseagent/scheduler.py`. A scheduler decides only the ORDER in which agents
//! are activated each tick; it is deliberately blind to what capabilities agents hold (a plain agent
//! and an LLM-augmented agent are both just "a thing with `step()`").
//!
//! Rust-specific shape: rather than owning the population, the scheduler produces a **permutation of
//! indices** into the model's own `Vec` of agents. This keeps the agents owned by the model (the
//! authority root) and sidesteps the aliasing that would arise if the scheduler borrowed the whole
//! population mutably while each agent also reached shared world state. The model then drives:
//!
//! ```ignore
//! let order = sched.order(agents.len(), &mut rng);
//! for i in order { let alive = agents[i].step(); /* ... */ }
//! ```
//!
//! Because activation is by index, a heterogeneous `Vec<Box<dyn Agent>>` (plain + augmented mixed)
//! schedules identically to a homogeneous `Vec<ConcreteAgent>` — the "one scheduler, mixed
//! populations" property, at zero cost.

use crate::rng::Rng;

/// Activation regime: given a population size, yield the order of indices to activate.
pub trait Scheduler {
    fn order(&self, n: usize, rng: &mut Rng) -> Vec<usize>;
}

/// Activate every agent once per tick, in a fresh uniformly-random order (MESA's default regime).
#[derive(Clone, Copy, Debug, Default)]
pub struct RandomActivation;

impl Scheduler for RandomActivation {
    fn order(&self, n: usize, rng: &mut Rng) -> Vec<usize> {
        let mut idx: Vec<usize> = (0..n).collect();
        rng.shuffle(&mut idx);
        idx
    }
}

/// Activate in fixed ascending order (deterministic; used where order must not vary tick-to-tick).
#[derive(Clone, Copy, Debug, Default)]
pub struct SequentialActivation;

impl Scheduler for SequentialActivation {
    fn order(&self, n: usize, _rng: &mut Rng) -> Vec<usize> {
        (0..n).collect()
    }
}
