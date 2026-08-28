// baseagent/agent.hpp — the base Agent (a standard OOP ABM object, POLA-endowed).
//
// An `Agent` is deliberately the same mental model as NetLogo/MASON/MESA/Repast/Agents.jl: an object
// with state and a `step()` the scheduler invokes each tick (doc 01 §2). What makes it POLA is that
// it reaches the world *only* through its `Endowment` — there is no `model_` back-reference handing
// it ambient authority. A plain agent holds no adversarial capability and runs native/fast (doc 01
// §2, the efficiency path); an LLM-augmented agent would be *this same base* whose endowment
// additionally includes a `model-access` capability (WIT `augmented-agent` world) — the augmentation
// changes the endowment, not the class. This port authors the PLAIN base only (guardrail: no
// LLM/wasm).
#ifndef BASEAGENT_AGENT_HPP
#define BASEAGENT_AGENT_HPP

#include <cstdint>

#include "capability.hpp"

namespace baseagent {

/// Base agent: an identity, an endowment (grant-only capabilities), and a `step()`.
///
/// Subclasses add state fields and implement `step()`. They obtain authority via `cap<T>(name)`
/// (which throws if not endowed) — never via a global or a back-reference to the model. `step()`
/// returns still-alive (the WIT `export step: func() -> bool`); an agent that returns false is reaped
/// by the model. The default `advance()` is a no-op, present so `SimultaneousActivation` can drive a
/// two-phase (stage/commit) update where a model needs one.
class Agent {
 public:
  explicit Agent(std::uint64_t aid) : aid_(aid) {}
  virtual ~Agent() = default;

  std::uint64_t aid() const { return aid_; }

  /// Install this agent's endowment. Models call this *after* placing the agent, so that a scoped
  /// capability (a LocaleView bound to a grid position) can be minted against the settled position.
  void set_endowment(Endowment&& e) { endowment_ = std::move(e); }
  Endowment& endowment() { return endowment_; }

  /// Fetch a granted capability by name and type (POLA by name — throws if not endowed).
  template <class T>
  T& cap(const std::string& name) {
    return endowment_.get_as<T>(name);
  }

  /// One activation. Returns still-alive. Override in subclasses.
  virtual bool step() = 0;

  /// Commit phase for SimultaneousActivation (default: nothing). Override where a staged update is
  /// needed (cellular-automaton-style ticks). The three canonical models use RandomActivation and do
  /// not override this.
  virtual void advance() {}

 private:
  std::uint64_t aid_;
  Endowment endowment_;
};

}  // namespace baseagent

#endif  // BASEAGENT_AGENT_HPP
