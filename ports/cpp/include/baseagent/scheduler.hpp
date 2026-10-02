// baseagent/scheduler.hpp — capability-blind activation of agents (doc 01 §6).
//
// A scheduler decides the ORDER in which agents are activated each tick. It is deliberately blind to
// what capabilities agents hold: it treats a plain agent and an LLM-augmented agent identically as
// objects with `step()` (one scheduler, mixed populations). It borrows the population and the model's
// RNG stream; it owns nothing.
#ifndef BASEAGENT_SCHEDULER_HPP
#define BASEAGENT_SCHEDULER_HPP

#include <memory>
#include <vector>

#include "agent.hpp"
#include "rng.hpp"

#ifdef BA_TRANSPORT_DECIDER
// In-guest components only (augmented.hpp TRANSPORT SWITCH; wasm/inguest/common/decider_transport.c). Set before
// each activation, cleared after it: an ask outside a scheduled activation has no agent (the rule answers it).
extern "C" void ba_decider_set_agent(std::uint64_t aid);
extern "C" void ba_decider_clear_agent(void);
#endif

namespace baseagent {

/// Base scheduler. `step(agents, rng)` activates the population once.
class Scheduler {
 public:
  virtual ~Scheduler() = default;
  virtual void step(std::vector<std::unique_ptr<Agent>>& agents, RNGStream& rng) = 0;
};

/// Activate every agent once per tick, in a fresh random order (MESA's default regime). Shuffles a
/// vector of *borrowed* raw pointers — ownership stays with the model's `agents_`.
class RandomActivation : public Scheduler {
 public:
  void step(std::vector<std::unique_ptr<Agent>>& agents, RNGStream& rng) override {
    order_.clear();
    order_.reserve(agents.size());
    for (auto& a : agents) order_.push_back(a.get());
    rng.shuffle(order_);
#ifdef BA_TRANSPORT_DECIDER
    for (Agent* a : order_) { ba_decider_set_agent(a->aid()); a->step(); ba_decider_clear_agent(); }   // in-guest: asker id
#else
    for (Agent* a : order_) a->step();
#endif
  }

 private:
  std::vector<Agent*> order_;  // scratch, reused across ticks
};

/// Two-phase: every agent stages into a buffer via `step()`, then all commit via `advance()`. Used
/// where an agent must not see other agents' this-tick moves while deciding.
class SimultaneousActivation : public Scheduler {
 public:
  void step(std::vector<std::unique_ptr<Agent>>& agents, RNGStream& /*rng*/) override {
#ifdef BA_TRANSPORT_DECIDER
    for (auto& a : agents) { ba_decider_set_agent(a->aid()); a->step(); ba_decider_clear_agent(); }
    for (auto& a : agents) { ba_decider_set_agent(a->aid()); a->advance(); ba_decider_clear_agent(); }
#else
    for (auto& a : agents) a->step();
    for (auto& a : agents) a->advance();
#endif
  }
};

}  // namespace baseagent

#endif  // BASEAGENT_SCHEDULER_HPP
