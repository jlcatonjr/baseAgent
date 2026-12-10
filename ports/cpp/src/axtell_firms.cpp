// axtell_firms.cpp — Axtell firm-formation model (Axtell 1999/2018) on the C++ baseAgent POLA core.
//
// Reproduces the central Axtell result: firms EMERGE, GROW, and PERISH in a population of
// heterogeneous, self-interested agents with local increasing returns to effort and EQUAL profit
// sharing, and the aggregate firm-size distribution becomes RIGHT-SKEWED / heavy-tailed even though
// every firm is perpetually churning. The mechanism is free-riding: equal sharing makes a large
// firm's per-member payoff nearly insensitive to any one member's effort, so effort collapses and
// agents migrate away — the large firm declines while new singletons are founded.
//
//   Axtell, R. L. "The Emergence of Firms in a Population of Agents: Local Increasing Returns,
//   Unstable Nash Equilibria, and Power Law Size Distributions." (Brookings CSED / SFI working paper.)
//
// FAITHFUL port of John Schuler's continuous-effort semantic baseline (github.com/jsschuler/firmsAgents
// @ 9ec1b58) and a mirror of `models/axtell_firms.py` (the oracle) and `ports/c/axtell_firms.c`. Every
// primitive matches in meaning: production(E)=a·E+b·E^β; income=firm_output/|members| (EQUAL);
// U=(income)^θ·(1−e)^(1−θ); optimal_effort = golden-section on [0,1] then argmax over {0,interior,1};
// candidates = {own}∪{neighbours'}∪{one startup}; choose max welfare, ties (≤ util_tol) broken by a
// private draw.
//
// POLA (doc 01 §2/§3; WIT `interface firm`). An `AxtellAgent` is a PLAIN agent ENDOWED with EXACTLY a
// `FirmView` (enumerate candidate firms, read a candidate's aggregate conditions as COUNTS not
// objects, commit its chosen (effort, firm)) + a private `rng`; θ is private agent state. The
// `FirmRegistry` (authority root: membership index + firm-id minting) is MODEL-owned, kept out of the
// core exactly as zi_traders keeps its `Market` out — the view never surfaces the registry, another
// agent, or a neighbour's private θ.
//
// HONEST CEILING (doc 08 §4.3): C++ is memory-unsafe; the `FirmView` BORROWS the model-owned registry
// by raw pointer (WIT borrow), and a hostile agent could forge past it. Plain agents are trusted
// modeler code; no augmented/confined tier here (guardrail: no LLM/wasm). Exact numeric parity with
// the Python oracle is NOT claimed (per-port RNG); the emergent result + exact-primitive match are the
// cross-port bar. The nine agentic extension operators are present but INERT identities (faithful to
// upstream `Extensions.jl`), so the exact-pathwise-recovery invariant holds by construction.
//
// Build:
//   clang++ -std=c++17 -O2 -I ports/cpp/include ports/cpp/src/axtell_firms.cpp -o axtell_firms
//   ./axtell_firms axtell_firms.trace.json
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <vector>

#include "baseagent/baseagent.hpp"

using namespace baseagent;

// -- live-stream (--stream) NDJSON helpers (additive; used only in --stream mode) -----------------
namespace {
inline void stream_emit(const std::string& line) {
  std::fputs(line.c_str(), stdout);
  std::fputc('\n', stdout);
  std::fflush(stdout);
}
inline long long stream_now_us() {
  return std::chrono::duration_cast<std::chrono::microseconds>(
             std::chrono::steady_clock::now().time_since_epoch())
      .count();
}
}  // namespace

// =================================================================================================
// Parameters (mirror Schuler Params.jl). The nine feature flags (Config.jl) are all OFF = exact Axtell.
// =================================================================================================
struct Params {
  int n_max = 1000;
  double a = 1.0, b = 1.0, beta = 2.0;
  int neighbors_per_agent = 2;
  int activations_per_period = 0;   // <= 0 => default to n_max
  double initial_effort = 0.5;
  double optimization_tolerance = 1e-10;
  double utility_tolerance = 1e-12;
  int activations() const { return activations_per_period > 0 ? activations_per_period : n_max; }
};

// =================================================================================================
// Pure economic primitives — verbatim-equivalent to the Python oracle / Schuler's Julia.
// =================================================================================================
double production(double total_effort, const Params& p) {
  return p.a * total_effort + p.b * std::pow(total_effort, p.beta);
}

double utility(double theta, double effort, double others, int firm_size, const Params& p) {
  if (!(0.0 <= theta && theta <= 1.0)) return -INFINITY;
  if (!(0.0 <= effort && effort <= 1.0)) return -INFINITY;
  if (firm_size <= 0) return -INFINITY;
  double income = production(effort + others, p) / static_cast<double>(firm_size);
  if (income < 0) return -INFINITY;
  return std::pow(income, theta) * std::pow(1.0 - effort, 1.0 - theta);
}

// Golden-section search on [0,1] to `optimization_tolerance`, then argmax over {0, interior, 1}.
double optimal_effort(double theta, double others, int firm_size, const Params& p) {
  double left = 0.0, right = 1.0;
  const double ratio = (std::sqrt(5.0) - 1.0) / 2.0;
  double x1 = right - ratio * (right - left);
  double x2 = left + ratio * (right - left);
  while (right - left > p.optimization_tolerance) {
    if (utility(theta, x1, others, firm_size, p) < utility(theta, x2, others, firm_size, p)) {
      left = x1; x1 = x2; x2 = left + ratio * (right - left);
    } else {
      right = x2; x2 = x1; x1 = right - ratio * (right - left);
    }
  }
  double choices[3] = {0.0, (left + right) / 2.0, 1.0};
  double v[3] = {utility(theta, choices[0], others, firm_size, p),
                 utility(theta, choices[1], others, firm_size, p),
                 utility(theta, choices[2], others, firm_size, p)};
  int best = 0;
  if (v[1] > v[best]) best = 1;
  if (v[2] > v[best]) best = 2;
  return choices[best];
}

// =================================================================================================
// The world object (authority root): a firm registry over the population. MODEL-owned.
// Membership is canonical in the agent record (Schuler); firms are implicit (the set of firm_ids).
// =================================================================================================
struct AgentRecord {
  std::uint64_t aid;
  double theta;
  double effort;
  std::int64_t firm_id;
  std::vector<std::uint64_t> neighbors;
  double compute = 0.0;             // inert extension scaffolding
  std::int64_t parent = 0;          // inert extension scaffolding (0 = none)
  int specialization = 0;           // inert extension scaffolding
};

class FirmRegistry {
 public:
  FirmRegistry(std::vector<AgentRecord> records, std::int64_t next_firm_id)
      : records_(std::move(records)), next_firm_id_(next_firm_id) {}

  AgentRecord& record(std::uint64_t aid) { return records_[aid - 1]; }  // aids are 1..n

  int firm_members_count(std::int64_t firm_id) const {
    int c = 0;
    for (const auto& r : records_) if (r.firm_id == firm_id) ++c;
    return c;
  }
  // Sum of effort of firm members OTHER than `except_aid` (0 = none excluded).
  double others_effort(std::int64_t firm_id, std::uint64_t except_aid) const {
    double s = 0.0;
    for (const auto& r : records_)
      if (r.firm_id == firm_id && r.aid != except_aid) s += r.effort;
    return s;
  }
  double firm_effort(std::int64_t firm_id) const { return others_effort(firm_id, 0); }
  std::vector<std::int64_t> active_firm_ids() const {
    std::set<std::int64_t> ids;
    for (const auto& r : records_) ids.insert(r.firm_id);
    return std::vector<std::int64_t>(ids.begin(), ids.end());
  }
  std::int64_t peek_next_firm_id() const { return next_firm_id_; }

  void commit(std::uint64_t owner_aid, std::int64_t firm_id, double effort, bool startup) {
    AgentRecord& r = record(owner_aid);
    r.effort = effort;
    r.firm_id = firm_id;
    if (startup) ++next_firm_id_;
  }

  const std::vector<AgentRecord>& records() const { return records_; }

 private:
  std::vector<AgentRecord> records_;
  std::int64_t next_firm_id_;
};

struct FirmCandidate { std::int64_t firm_id; bool startup; };

// =================================================================================================
// The capability: a trader's-eye view of firm formation, bound to ONE owner agent (POLA).
// =================================================================================================
class FirmView : public Capability {
 public:
  FirmView(FirmRegistry* registry, std::uint64_t owner) : registry_(registry), owner_(owner) {}

  // Current firm + each distinct neighbour's firm + one fresh startup (Candidates.jl).
  std::vector<FirmCandidate> candidate_firms() const {
    AgentRecord& me = registry_->record(owner_);
    std::vector<FirmCandidate> cands{{me.firm_id, false}};
    std::set<std::int64_t> seen{me.firm_id};
    for (std::uint64_t nb : me.neighbors) {
      std::int64_t nb_firm = registry_->record(nb).firm_id;
      if (seen.insert(nb_firm).second) cands.push_back({nb_firm, false});
    }
    cands.push_back({registry_->peek_next_firm_id(), true});
    return cands;
  }

  // (others_effort, size): startup => (0,1); else others excludes me, size = members (+1 if joining).
  std::pair<double, int> conditions(const FirmCandidate& c) const {
    if (c.startup) return {0.0, 1};
    AgentRecord& me = registry_->record(owner_);
    double others = registry_->others_effort(c.firm_id, owner_);
    int size = registry_->firm_members_count(c.firm_id) + (me.firm_id == c.firm_id ? 0 : 1);
    return {others, size};
  }

  void commit(const FirmCandidate& c, double effort) {
    registry_->commit(owner_, c.firm_id, effort, c.startup);
  }

 private:
  FirmRegistry* registry_;   // BORROW — model-owned registry
  std::uint64_t owner_;      // the one agent this view is bound to
};

// =================================================================================================
// The agent: a plain, POLA-endowed Axtell agent.
// =================================================================================================
class AxtellAgent : public Agent {
 public:
  AxtellAgent(std::uint64_t aid, double theta, Params params)
      : Agent(aid), theta_(theta), params_(params) {}

  bool step() override {
    FirmView& view = cap<FirmView>("firm");   // POLA by name — throws if not endowed
    RNGStream& rng = cap<RNGStream>("rng");
    const Params& p = params_;

    std::vector<FirmCandidate> cands = view.candidate_firms();
    std::vector<double> best_effort(cands.size()), welfare(cands.size());
    for (std::size_t i = 0; i < cands.size(); ++i) {
      auto [others, size] = view.conditions(cands[i]);
      double e = optimal_effort(theta_, others, size, p);
      best_effort[i] = e;
      welfare[i] = utility(theta_, e, others, size, p);
    }
    double max_w = *std::max_element(welfare.begin(), welfare.end());
    std::vector<std::size_t> tied;
    for (std::size_t i = 0; i < welfare.size(); ++i)
      if (max_w - welfare[i] <= p.utility_tolerance) tied.push_back(i);
    std::size_t pick = tied[rng.int_below(static_cast<std::uint32_t>(tied.size()))];  // private draw
    view.commit(cands[pick], best_effort[pick]);
    return true;
  }

 private:
  double theta_;
  Params params_;
};

// =================================================================================================
// The model (authority root): owns the registry + population; event-based asynchronous activation;
// the nine inert extension operators; the trace.
// =================================================================================================
class AxtellModel : public Model {
 public:
  explicit AxtellModel(std::uint64_t seed = 0, Params params = Params())
      : Model(seed), params_(params) {
    int n = params_.n_max;
    // -- initialize: every agent a singleton firm; ν distinct random fixed neighbours (sample WITHOUT
    //    replacement); θ ~ U[0,1]; effort = initial_effort (Initialization.jl) --------------------
    std::vector<AgentRecord> records;
    records.reserve(n);
    for (int aid = 1; aid <= n; ++aid) {
      std::vector<std::uint64_t> pool;
      pool.reserve(n - 1);
      for (int i = 1; i <= n; ++i) if (i != aid) pool.push_back(static_cast<std::uint64_t>(i));
      std::vector<std::uint64_t> neighbors;
      for (int k = 0; k < params_.neighbors_per_agent; ++k) {
        std::uint32_t idx = rng_.int_below(static_cast<std::uint32_t>(pool.size()));
        neighbors.push_back(pool[idx]);
        pool.erase(pool.begin() + idx);
      }
      records.push_back(AgentRecord{static_cast<std::uint64_t>(aid), rng_.next(),
                                    params_.initial_effort, aid, std::move(neighbors)});
    }
    registry_ = std::make_unique<FirmRegistry>(std::move(records), n + 1);

    for (int aid = 1; aid <= n; ++aid) {
      double theta = registry_->record(aid).theta;
      auto agent = std::make_unique<AxtellAgent>(static_cast<std::uint64_t>(aid), theta, params_);
      Agent* raw = agent.get();
      Endowment e;
      e.grant("firm", std::make_unique<FirmView>(registry_.get(), static_cast<std::uint64_t>(aid)));
      e.grant("rng", rng_substream(static_cast<std::uint64_t>(aid)));
      raw->set_endowment(std::move(e));
      by_id_[aid] = raw;
      add(std::move(agent));
    }
  }

  ~AxtellModel() override { clear_agents(); }   // agents (holding FirmViews) die before registry_

  // The nine agentic extension operators (Transition.jl order): INERT identities (Extensions.jl:
  // "remain inert until their milestone is active"). Present for exact-pathwise recovery, NOT economics.
  void apply_extensions(int /*activated_aid*/) { /* nine inert placeholders */ }

  // One reporting period = `activations` uniform-WITH-replacement single-agent events (Draws.jl).
  void run_period() {
    for (int i = 0; i < params_.activations(); ++i) {
      int aid = rng_.randint(1, params_.n_max);
      by_id_[aid]->step();
      apply_extensions(aid);
    }
    ++ticks_;
  }

  // -- diagnostics (Diagnostics.jl) --------------------------------------------------------------
  std::map<std::int64_t, int> firm_sizes() const {
    std::map<std::int64_t, int> sizes;
    for (const auto& r : registry_->records()) ++sizes[r.firm_id];
    return sizes;
  }
  double total_output() const {
    double o = 0.0;
    for (std::int64_t fid : registry_->active_firm_ids())
      o += production(registry_->firm_effort(fid), params_);
    return o;
  }
  double mean_effort() const {
    double s = 0.0;
    for (const auto& r : registry_->records()) s += r.effort;
    return s / registry_->records().size();
  }
  double free_rider_share(double threshold = 0.05) const {
    int c = 0;
    for (const auto& r : registry_->records()) if (r.effort <= threshold) ++c;
    return static_cast<double>(c) / registry_->records().size();
  }
  int largest_firm_size() const {
    int m = 0;
    for (const auto& kv : firm_sizes()) m = std::max(m, kv.second);
    return m;
  }

  const Params& params() const { return params_; }
  Trace& trace() { return trace_; }

  // -- live-execution stream (--stream): one frame per PERIOD; dt_us = run_period() only, plus a
  // t=0 baseline frame (dt 0). Mirrors viz/stream_model.py run_axtell. Additive — trace_ untouched.
  void stream(int steps) {
    stream_emit("{\"kind\":\"meta\",\"model\":\"axtell\",\"cell_kind\":\"categorical\"}");
    long long total = 0;
    stream_frame(0, 0);
    for (int t = 1; t <= steps; ++t) {
      long long t0 = stream_now_us();
      run_period();
      long long dt = stream_now_us() - t0;
      total += dt;
      stream_frame(t, dt);
    }
    stream_emit("{\"kind\":\"done\",\"ticks\":" + std::to_string(steps) +
                ",\"total_us\":" + std::to_string(total) + "}");
  }

 private:
  void stream_frame(long t, long long dt) {
    auto sizes = firm_sizes();
    std::size_t nf = sizes.empty() ? 1 : sizes.size();  // guard div-by-zero (mirrors Python `or 1`)
    std::string line = "{\"kind\":\"frame\",\"t\":" + std::to_string(t) +
                       ",\"dt_us\":" + std::to_string(dt) + ",\"scalars\":{\"n_firms\":" +
                       std::to_string(sizes.size()) + ",\"mean_firm_size\":" +
                       json_num(static_cast<double>(params_.n_max) / static_cast<double>(nf)) +
                       ",\"largest_firm_size\":" + std::to_string(largest_firm_size()) +
                       ",\"mean_effort\":" + json_num(mean_effort()) + ",\"free_rider_share\":" +
                       json_num(free_rider_share()) + ",\"total_output\":" +
                       json_num(total_output()) + "}}";
    stream_emit(line);
  }

  Params params_;
  std::unique_ptr<FirmRegistry> registry_;
  std::map<int, Agent*> by_id_;
  long ticks_ = 0;
  Trace trace_{"axtell_firms"};
};

// =================================================================================================
// --stream: live NDJSON execution mode (feeds the viz "live native" tier). Accepts --seed/--n/--steps;
// unknown flags are ignored. Additive — the default run below is unchanged.
static int run_stream(int argc, char** argv) {
  std::uint64_t seed = 42;  // Python stream_model.py default seed
  int steps = 40;           // Python run_axtell default (a.steps or 40)
  int n = 1000;             // Python default (a.n or 1000)
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) steps = std::atoi(argv[++i]);
    else if (a == "--n" && i + 1 < argc) n = std::atoi(argv[++i]);
    // any other token (incl. --stream, unknown flags) is ignored
  }
  Params params; params.n_max = n;
  AxtellModel m(seed, params);
  m.stream(steps);
  return 0;
}

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i)
    if (std::strcmp(argv[i], "--stream") == 0) return run_stream(argc, argv);

  const std::string out = (argc > 1) ? argv[1] : "axtell_firms.trace.json";
  const int periods = 40;
  const int n_max = 1000;

  Params params; params.n_max = n_max;
  AxtellModel m(/*seed=*/0, params);
  m.trace().set_seed(0);

  std::vector<double> s_n_firms, s_mean_firm_size, s_largest, s_mean_effort, s_free_rider, s_output;
  auto snapshot = [&]() {
    auto sizes = m.firm_sizes();
    s_n_firms.push_back(static_cast<double>(sizes.size()));
    s_mean_firm_size.push_back(static_cast<double>(n_max) / sizes.size());
    s_largest.push_back(static_cast<double>(m.largest_firm_size()));
    s_mean_effort.push_back(m.mean_effort());
    s_free_rider.push_back(m.free_rider_share());
    s_output.push_back(m.total_output());
  };

  snapshot();
  for (int p = 0; p < periods; ++p) { m.run_period(); snapshot(); }

  m.trace().set_series("n_firms", s_n_firms);
  m.trace().set_series("mean_firm_size", s_mean_firm_size);
  m.trace().set_series("largest_firm_size", s_largest);
  m.trace().set_series("mean_effort", s_mean_effort);
  m.trace().set_series("free_rider_share", s_free_rider);
  m.trace().set_series("total_output", s_output);
  m.trace().write(out);

  std::vector<int> final_sizes;
  for (const auto& kv : m.firm_sizes()) final_sizes.push_back(kv.second);
  std::sort(final_sizes.rbegin(), final_sizes.rend());

  std::printf("==============================================================================\n");
  std::printf("Axtell firm-formation model (continuous-effort baseline) — baseAgent C++ port\n");
  std::printf("==============================================================================\n");
  std::printf("population = %d   periods = %d   seed = 0\n", n_max, periods);
  std::printf("firms at start: %d singletons  ->  firms at end: %d\n", n_max, (int)final_sizes.size());
  std::printf("largest firm (end): %d members\n", final_sizes.empty() ? 0 : final_sizes[0]);
  std::printf("mean effort (end):  %.3f    free-rider share (e<=0.05): %.3f\n",
              s_mean_effort.back(), s_free_rider.back());
  std::printf("top-10 firm sizes: ");
  for (std::size_t i = 0; i < final_sizes.size() && i < 10; ++i) std::printf("%d ", final_sizes[i]);
  std::printf("\n------------------------------------------------------------------------------\n");
  std::printf("EXPECT: many singletons + a right-skewed tail of larger firms (heavy-tailed size dist);\n");
  std::printf("        mean effort well below 1 and a non-trivial free-rider share (large-firm shirking).\n");
  std::printf("trace written: %s\n", out.c_str());
  return 0;
}
