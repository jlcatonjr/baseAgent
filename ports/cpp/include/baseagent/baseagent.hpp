// baseagent/baseagent.hpp — umbrella include for the C++ port of the baseAgent POLA core.
//
// This header-only core is the C++ realization of the plain base `Agent` + the capability/endowment
// model (docs 01, 08 §4.3), binding to the WIT contract (wit/baseagent-abm.wit) and emitting the
// language-neutral trace (viz/trace-schema.md). It authors the PLAIN tier only — no LLM `model-access`
// capability, no wasm confinement (guardrail). POLA here is discipline + RAII scoping, NOT a runtime
// boundary; C++ is memory-unsafe and Route-C handles are forgeable (doc 08 §4.3, §7).
//
// Public API (the core contract the example models bind to):
//   Capability, CapabilityError, Endowment, make_capability   (the POLA model)
//   Agent                                                      (the base agent, virtual bool step())
//   RNGStream, splitmix64, derive_seed                         (private randomness capability)
//   Scheduler, RandomActivation, SimultaneousActivation        (capability-blind activation)
//   Cell, Grid, LocaleView                                     (scoped spatial capability)
//   Model                                                      (the authority root + run loop)
//   Trace, TraceFrame, TraceCell, TraceEvent                   (baseagent-trace/v1 emitter)
#ifndef BASEAGENT_BASEAGENT_HPP
#define BASEAGENT_BASEAGENT_HPP

#include "agent.hpp"
#include "capability.hpp"
#include "model.hpp"
#include "rng.hpp"
#include "scheduler.hpp"
#include "space.hpp"
#include "trace.hpp"

#endif  // BASEAGENT_BASEAGENT_HPP
