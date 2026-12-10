// baseagent/model.hpp — the base Model: owns the world and endows the agents (the authority root).
//
// The `Model` holds the population, the scheduler, the RNG, and any shared world (a grid, a market).
// It is the authority root: it constructs each agent and grants it exactly the capabilities that
// agent needs (POLA — capabilities flow *down* from the model to the agents, never sideways or
// ambiently). An agent never holds the model.
//
// LIFETIME / RAII (doc 08 §4.3). The Model OWNS its agents as `std::vector<std::unique_ptr<Agent>>`
// and owns its world objects. Agents' capabilities BORROW those world objects by raw pointer, so the
// world must outlive the agents. Because a derived model's world members (grid, field, market) are
// destroyed *before* this base's `agents_`, each derived model MUST call `clear_agents()` at the top
// of its destructor, so borrowers die before what they borrow. That call is the own/borrow lifetime
// obligation made concrete — C++ will not check it for you (the honest ceiling: a missing
// `clear_agents()` is a latent use-after-free, not a caught confinement breach).
#ifndef BASEAGENT_MODEL_HPP
#define BASEAGENT_MODEL_HPP

#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "agent.hpp"
#include "capability.hpp"
#include "rng.hpp"
#include "scheduler.hpp"

namespace baseagent {

class Model {
 public:
  explicit Model(std::uint64_t seed = 0, std::unique_ptr<Scheduler> scheduler = nullptr)
      : seed_(seed),
        rng_(derive_seed(seed, 0)),
        scheduler_(scheduler ? std::move(scheduler) : std::make_unique<RandomActivation>()) {}
  virtual ~Model() = default;

  // -- construction / endowment --------------------------------------------------------------
  Agent* add(std::unique_ptr<Agent> agent) {
    Agent* raw = agent.get();
    agents_.push_back(std::move(agent));
    return raw;
  }

  /// A reproducible private RNG capability derived from the model seed + an integer key. Returned as
  /// an owned capability ready to `grant` into an endowment.
  std::unique_ptr<RNGStream> rng_substream(std::uint64_t key) {
    return std::make_unique<RNGStream>(derive_seed(seed_, key + 1));
  }

  std::uint64_t seed() const { return seed_; }
  long ticks() const { return ticks_; }
  std::vector<std::unique_ptr<Agent>>& agents() { return agents_; }

  // -- data collection ------------------------------------------------------------------------
  void collect(const std::string& name, std::function<double(Model&)> fn) {
    collectors_.push_back({name, std::move(fn)});
    series_[name];  // ensure the series exists
  }
  const std::vector<double>& data(const std::string& name) const { return series_.at(name); }

  // -- run loop -------------------------------------------------------------------------------
  virtual void step() {
    scheduler_->step(agents_, rng_);
    ++ticks_;
    record();
  }

  Model& run(int steps) {
    record();  // tick 0 baseline
    for (int i = 0; i < steps; ++i) step();
    return *this;
  }

 protected:
  void record() {
    for (auto& c : collectors_) series_[c.first].push_back(c.second(*this));
  }

  /// Destroy all agents (and their borrowing capabilities) NOW. Derived destructors call this first
  /// so borrowers die before the world objects they borrow. See the lifetime note above.
  void clear_agents() { agents_.clear(); }

  std::uint64_t seed_;
  RNGStream rng_;
  std::unique_ptr<Scheduler> scheduler_;
  std::vector<std::unique_ptr<Agent>> agents_;
  long ticks_ = 0;
  std::vector<std::pair<std::string, std::function<double(Model&)>>> collectors_;
  std::map<std::string, std::vector<double>> series_;
};

}  // namespace baseagent

#endif  // BASEAGENT_MODEL_HPP
