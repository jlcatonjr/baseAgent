//! The canonical baseAgent models, as library modules so that every build links the same code: the native
//! binaries (`src/bin/*.rs`, thin entry points) and in-guest WebAssembly builds. Each model defines its own
//! model-specific capability (a neighbour census, a sugar view, a market handle) on top of the frozen core.
//! Each exposes `main_with_args` (the binary's full command line) and `run_augmented` (the `--augmented`
//! entry; `--no-ask` runs it with the decision seam disarmed, so the rule decides everything).

pub mod dga;
pub mod schelling;
pub mod sugarscape;
pub mod zi_traders;
