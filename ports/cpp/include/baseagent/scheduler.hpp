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
    for (Agent* a : order_) a->step();
  }

 private:
  std::vector<Agent*> order_;  // scratch, reused across ticks
};

/// Two-phase: every agent stages into a buffer via `step()`, then all commit via `advance()`. Used
/// where an agent must not see other agents' this-tick moves while deciding.
class SimultaneousActivation : public Scheduler {
 public:
  void step(std::vector<std::unique_ptr<Agent>>& agents, RNGStream& /*rng*/) override {
    for (auto& a : agents) a->step();
    for (auto& a : agents) a->advance();
  }
};

}  // namespace baseagent

#endif  // BASEAGENT_SCHEDULER_HPP
