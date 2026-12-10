// sugarscape.cpp — Sugarscape (Epstein & Axtell 1996) on the C++ baseAgent POLA core.
//
// The two classic rules of the carrying-capacity "Animation II-2" model:
//   Rule G (growback): every site regrows sugar toward its fixed capacity by `growback` each tick.
//   Rule M (movement): each agent looks out to `vision` sites in the four principal (von Neumann)
//     directions, moves to the nearest UNOCCUPIED visible site holding the most sugar (staying put is
//     a candidate), harvests ALL the sugar there, then pays its `metabolism`. An agent whose sugar
//     stock falls below zero dies and is removed.
// With no replacement these reproduce the textbook emergent results: a population seeded ABOVE the
// environment's carrying capacity suffers a die-off and STABILIZES on a plateau, and the surviving
// wealth distribution is strongly SKEWED (a Gini well above zero) — inequality emerging from agents
// that differ only in vision/metabolism draws.
//
// POLA (doc 01 §2, §3; WIT `locale.resource-at`/`move-to` pattern). The agents are PLAIN — no LLM,
// native/fast. Each `SugarAgent` reaches the world through a per-agent `SugarView` capability, minted
// by the model and scoped to that agent's own position + vision, PLUS a private `RNGStream` substream
// (used only for the rule-M random tie-break). The agent never holds the `SugarField` (the per-cell
// value grid) nor the `Model`: it may SEE sugar+occupancy within its own vision, and MOVE+HARVEST from
// its own position — and nothing else. The whole field stays with the model. HONEST CEILING (doc 08
// §4.3): C++ is memory-unsafe; the `SugarView` BORROWS the grid+field
// by raw pointer (WIT borrow), valid only within the model's lifetime — a discipline RAII scopes but
// does not enforce. Plain agents are trusted modeler code; no augmented/confined tier here (guardrail).
//
// Build (OPERATOR-OOB — clang++ present, xcrun cache write sandbox-blocked in-session):
//   clang++ -std=c++17 -O2 -I ports/cpp/include ports/cpp/src/sugarscape.cpp -o sugarscape
//   ./sugarscape sugarscape.trace.json
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <memory>
#include <string>
#include <tuple>
#include <unordered_map>
#include <vector>

#include "baseagent/baseagent.hpp"
#include "baseagent/augmented.hpp"   // Route-C native-LLM decision seam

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

// -------------------------------------------------------------------------------------------------
// The environment the MODEL owns (never handed to an agent): a per-cell sugar value grid.
// -------------------------------------------------------------------------------------------------
class SugarField {
 public:
  explicit SugarField(int growback) : growback_(growback) {}

  void set_capacity(const Cell& c, int cap) {
    capacity_[cell_key(c)] = cap;
    sugar_[cell_key(c)] = cap;  // sites begin fully grown (classic initial condition)
  }
  int sugar_at(const Cell& c) const {
    auto it = sugar_.find(cell_key(c));
    return it == sugar_.end() ? 0 : it->second;
  }
  int harvest(const Cell& c) {  // remove and return ALL sugar at a cell (rule M's collection step)
    auto it = sugar_.find(cell_key(c));
    if (it == sugar_.end()) return 0;
    int amt = it->second;
    it->second = 0;
    return amt;
  }
  void grow() {  // Rule G: every site regrows toward capacity by `growback`, once per tick
    for (const auto& kv : capacity_) {
      int& s = sugar_[kv.first];
      if (s < kv.second) s = std::min(kv.second, s + growback_);
    }
  }
  int max_capacity() const {  // for the --stream legend (mirrors Python's max(capacity.values()))
    int m = 0;
    for (const auto& kv : capacity_) m = std::max(m, kv.second);
    return m;
  }

 private:
  int growback_;
  std::unordered_map<std::uint64_t, int> capacity_;
  std::unordered_map<std::uint64_t, int> sugar_;
};

// -------------------------------------------------------------------------------------------------
// The scoped capability an agent IS endowed with (its entire authority over the world).
// -------------------------------------------------------------------------------------------------
struct Sighting { Cell cell; int sugar; int dist; };

class SugarView : public Capability {
 public:
  SugarView(Grid* grid, SugarField* field, Agent* agent, int vision)
      : grid_(grid), field_(field), agent_(agent), vision_(vision) {}

  Cell here() const { return grid_->position_of(agent_); }

  /// Rule-M candidate set: the agent's own site plus every UNOCCUPIED visible site along N/S/E/W out
  /// to `vision`, each as {cell, sugar, distance}. The own site (distance 0) is always a candidate so
  /// "stay put" competes with moving.
  std::vector<Sighting> look() const {
    Cell h = here();
    std::vector<Sighting> out;
    out.push_back({h, field_->sugar_at(h), 0});
    for (int d = 1; d <= vision_; ++d) {
      const int deltas[4][2] = {{d, 0}, {-d, 0}, {0, d}, {0, -d}};
      for (auto& dd : deltas) {
        auto w = grid_->wrap(h.x + dd[0], h.y + dd[1]);
        if (w && !(*w == h) && grid_->occupant(*w) == nullptr) {
          out.push_back({*w, field_->sugar_at(*w), d});
        }
      }
    }
    return out;
  }

  /// Move to `c`: the current site, or an unoccupied site on the N/S/E/W rays within vision (the
  /// rule-M candidate set; wrapped on the torus). Throws `std::out_of_range` (off the rays / beyond
  /// vision / off a bounded grid) or `std::invalid_argument` (occupied); nothing changes on a refusal.
  void move_to(const Cell& c) {
    Cell h = here();
    if (c == h) return;
    Cell target = grid_->cell(c);
    if (target == h) return;
    auto d = grid_->offset(h, target);
    if (!((d.second == 0 && d.first <= vision_) || (d.first == 0 && d.second <= vision_))) {
      BA_INVARIANT_FAIL(std::out_of_range, "move_to: cell is not on a N/S/E/W ray within vision");
    }
    grid_->move(agent_, target);
  }
  int harvest() { return field_->harvest(here()); }

 private:
  Grid* grid_;      // BORROW — model-owned occupancy grid
  SugarField* field_;  // BORROW — model-owned sugar field
  Agent* agent_;    // BORROW — the one agent this view is scoped to
  int vision_;
};

// -------------------------------------------------------------------------------------------------
// The plain agent (no LLM): state + rule-M step, acting only through its SugarView.
// -------------------------------------------------------------------------------------------------
class SugarAgent : public Agent {
 public:
  SugarAgent(std::uint64_t aid, int metabolism, int sugar)
      : Agent(aid), metabolism_(metabolism), sugar_(sugar) {}

  int sugar() const { return sugar_; }
  bool alive() const { return alive_; }

  bool step() override {
    if (!alive_) return false;
    SugarView& view = cap<SugarView>("sugar");
    RNGStream& rng = cap<RNGStream>("rng");

    // Rule M (Epstein & Axtell): the MOST sugar, the NEAREST among those, then — critically — a
    // RANDOM pick among the remaining ties. A deterministic (sugar, -dist, cell) tie-break instead
    // biases every ambiguous move one fixed way: on the concentric equal-sugar rings around each peak
    // many candidates tie on BOTH sugar and distance, so agents systematically drift toward one corner
    // (the up-left bias this replaces). A random tie-break keeps the population symmetric around the
    // peaks (still reproducible: the RNG is the agent's own seeded substream). Own site is distance 0,
    // so an agent still stays put unless a strictly-higher-sugar visible cell exists.
    std::vector<Sighting> cands = view.look();
    int max_sugar = cands[0].sugar;
    for (const Sighting& s : cands) max_sugar = std::max(max_sugar, s.sugar);
    int min_dist = std::numeric_limits<int>::max();
    for (const Sighting& s : cands)
      if (s.sugar == max_sugar) min_dist = std::min(min_dist, s.dist);
    std::vector<Cell> winners;  // candidates tying on BOTH max sugar and min distance
    for (const Sighting& s : cands)
      if (s.sugar == max_sugar && s.dist == min_dist) winners.push_back(s.cell);
    // PARITY: draw the rule's winner (argmax-sugar, nearest, rng tiebreak), then let the augmented seam
    // OVERRIDE the choice over ALL visible candidates (fail-closed to the rule).
    Cell rule_best = winners.size() == 1 ? winners[0] : rng.choice(winners);
    int rule_idx = 0;
    for (std::size_t i = 0; i < cands.size(); ++i) if (cands[i].cell == rule_best) { rule_idx = static_cast<int>(i); break; }
    // NODE-UP: emit each option's sugar/distance so the host builds python's described-index prompt.
    std::vector<int> feats; feats.reserve(cands.size() * 2);
    for (const Sighting& s : cands) { feats.push_back(s.sugar); feats.push_back(s.dist); }
    Cell best = cands[ba_augmented::pick_desc(static_cast<int>(cands.size()), rule_idx, "sugdesc", feats.data(), 2)].cell;

    if (!(best == view.here())) view.move_to(best);
    sugar_ += view.harvest();
    sugar_ -= metabolism_;
    if (sugar_ < 0) alive_ = false;  // starved — the model removes it at end of tick
    return alive_;
  }

 private:
  int metabolism_, sugar_;
  bool alive_ = true;
};

// -------------------------------------------------------------------------------------------------
double gini(std::vector<double> xs) {
  std::sort(xs.begin(), xs.end());
  std::size_t n = xs.size();
  double total = 0.0;
  for (double x : xs) total += x;
  if (n == 0 || total == 0.0) return 0.0;
  double cum = 0.0;
  for (std::size_t i = 0; i < n; ++i) cum += static_cast<double>(i + 1) * xs[i];
  return (2.0 * cum) / (static_cast<double>(n) * total) - static_cast<double>(n + 1) / n;
}

// -------------------------------------------------------------------------------------------------
class SugarscapeModel : public Model {
 public:
  SugarscapeModel(int n = 400, int width = 50, int height = 50, int growback = 1,
                  int vision_max = 6, int metabolism_max = 4, int sugar_min = 5, int sugar_max = 25,
                  std::uint64_t seed = 42)
      : Model(seed), grid_(width, height, /*torus=*/true), field_(growback), trace_("sugarscape") {
    trace_.set_seed(static_cast<std::int64_t>(seed)).set_grid(width, height).set_cell_kind("scalar");
    build_landscape(width, height);

    std::vector<Cell> cells;
    cells.reserve(static_cast<std::size_t>(width) * height);
    for (int x = 0; x < width; ++x)
      for (int y = 0; y < height; ++y) cells.push_back(Cell{x, y});
    rng_.shuffle(cells);
    if (n > static_cast<int>(cells.size())) BA_INVARIANT_FAIL(std::runtime_error, "more agents than cells");

    for (int i = 0; i < n; ++i) {
      int vision = rng_.randint(1, vision_max);
      int metabolism = rng_.randint(1, metabolism_max);
      int sugar = rng_.randint(sugar_min, sugar_max);
      auto a = std::make_unique<SugarAgent>(static_cast<std::uint64_t>(i), metabolism, sugar);
      Agent* raw = a.get();
      grid_.place(raw, cells[static_cast<std::size_t>(i)]);
      Endowment e;
      e.grant("sugar", std::make_unique<SugarView>(&grid_, &field_, raw, vision));  // scoped view ...
      e.grant("rng", rng_substream(static_cast<std::uint64_t>(i)));  // ... + private RNG substream (POLA)
      raw->set_endowment(std::move(e));
      add(std::move(a));
    }

    collect("population", [](Model& m) { return static_cast<double>(m.agents().size()); });
    collect("total_sugar", [this](Model&) { return static_cast<double>(total_sugar()); });
    snapshot();  // baseline frame at t=0
  }

  ~SugarscapeModel() override { clear_agents(); }  // borrowers die before grid_/field_

  void step() override {
    advance();
    if (ticks_ % 2 == 0) snapshot();     // subsample frames to bound trace size
  }

  // The simulation step WITHOUT the trace snapshot — factored out so --stream can time it alone.
  // step() = advance() + snapshot; the non-stream run is byte-for-byte unchanged.
  void advance() {
    field_.grow();                       // Rule G
    scheduler_->step(agents_, rng_);     // Rule M (per agent)
    reap();                              // remove the starved
    ++ticks_;
    record();
  }

  // -- live-execution stream (--stream): NDJSON, one frame per tick, dt_us = advance() only ---------
  void stream(int steps) {
    stream_emit("{\"kind\":\"meta\",\"model\":\"sugarscape\",\"grid\":{\"width\":" +
                std::to_string(grid_.width()) + ",\"height\":" + std::to_string(grid_.height()) +
                "},\"cell_kind\":\"scalar\",\"legend\":{\"max\":[\"sugar\",\"" +
                std::to_string(field_.max_capacity() ? field_.max_capacity() : 1) + "\"]}}");
    long long total = 0;
    stream_frame(0, 0);
    for (int t = 1; t <= steps; ++t) {
      long long t0 = stream_now_us();
      advance();
      long long dt = stream_now_us() - t0;
      total += dt;
      stream_frame(t, dt);
    }
    stream_emit("{\"kind\":\"done\",\"ticks\":" + std::to_string(steps) +
                ",\"total_us\":" + std::to_string(total) + "}");
  }

  Trace& trace() { return trace_; }

  long total_sugar() {
    long s = 0;
    for (auto& up : agents_) s += static_cast<SugarAgent*>(up.get())->sugar();
    return s;
  }
  std::vector<double> surviving_wealth() {
    std::vector<double> w;
    for (auto& up : agents_) w.push_back(static_cast<SugarAgent*>(up.get())->sugar());
    return w;
  }

 private:
  static constexpr int RINGS[4][2] = {{6, 4}, {12, 3}, {18, 2}, {24, 1}};

  void build_landscape(int width, int height) {
    const int peaks[2][2] = {{(int)std::lround(0.70 * width), (int)std::lround(0.30 * height)},
                             {(int)std::lround(0.30 * width), (int)std::lround(0.70 * height)}};
    for (int x = 0; x < width; ++x) {
      for (int y = 0; y < height; ++y) {
        int cap = 0;
        for (auto& p : peaks) {
          double d = std::sqrt(double((x - p[0]) * (x - p[0]) + (y - p[1]) * (y - p[1])));
          for (auto& r : RINGS) {
            if (d <= r[0]) { cap = std::max(cap, r[1]); break; }
          }
        }
        field_.set_capacity(Cell{x, y}, cap);
      }
    }
  }

  void reap() {
    std::vector<std::unique_ptr<Agent>> survivors;
    survivors.reserve(agents_.size());
    for (auto& up : agents_) {
      if (static_cast<SugarAgent*>(up.get())->alive()) {
        survivors.push_back(std::move(up));
      } else {
        grid_.remove(up.get());  // capability dies with the agent below
      }
    }
    agents_.swap(survivors);
  }

  void stream_frame(long t, long long dt) {
    std::string line = "{\"kind\":\"frame\",\"t\":" + std::to_string(t) +
                       ",\"dt_us\":" + std::to_string(dt) + ",\"cells\":[";
    bool first = true;
    for (int x = 0; x < grid_.width(); ++x)
      for (int y = 0; y < grid_.height(); ++y) {
        int s = field_.sugar_at(Cell{x, y});
        if (s > 0) {
          if (!first) line += ",";
          first = false;
          line += "[" + std::to_string(x) + "," + std::to_string(y) + "," + std::to_string(s) + "]";
        }
      }
    line += "],\"agents\":[";
    first = true;
    for (auto& up : agents_) {
      Cell pos = grid_.position_of(up.get());
      if (!first) line += ",";
      first = false;
      line += "[" + std::to_string(pos.x) + "," + std::to_string(pos.y) + "]";
    }
    std::vector<double> w = surviving_wealth();
    line += "],\"scalars\":{\"population\":" + std::to_string(agents_.size()) +
            ",\"total_sugar_held\":" + json_num(static_cast<double>(total_sugar())) +
            ",\"gini\":" + json_num(gini(w)) + "}}";
    stream_emit(line);
  }

  void snapshot() {
    TraceFrame f;
    f.t = ticks_;
    // Canonical Sugarscape viz (matches the oracle): CELLS are the sugar HEATMAP (per-site level),
    // AGENTS are their own marker layer — not cells.
    for (int x = 0; x < grid_.width(); ++x)
      for (int y = 0; y < grid_.height(); ++y) {
        int s = field_.sugar_at(Cell{x, y});
        if (s > 0) f.cells.push_back(TraceCell{x, y, static_cast<double>(s)});
      }
    for (auto& up : agents_) {
      Cell pos = grid_.position_of(up.get());
      f.agents.push_back({pos.x, pos.y});
    }
    f.scalars.push_back({"population", static_cast<double>(agents_.size())});
    f.scalars.push_back({"total_sugar", static_cast<double>(total_sugar())});
    trace_.add_frame(std::move(f));
  }

  Grid grid_;
  SugarField field_;
  Trace trace_;
};

constexpr int SugarscapeModel::RINGS[4][2];

// -------------------------------------------------------------------------------------------------
// --stream: live NDJSON execution mode (feeds the viz "live native" tier). Accepts --seed/--n/--steps;
// unknown flags are ignored. Additive — the default run below is unchanged.
static int run_stream(int argc, char** argv) {
  std::uint64_t seed = 42;
  int steps = 60;  // Python stream_model.py default for sugarscape
  int n = 400;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) steps = std::atoi(argv[++i]);
    else if (a == "--n" && i + 1 < argc) n = std::atoi(argv[++i]);
    // any other token (incl. --stream, unknown flags) is ignored
  }
  SugarscapeModel m(n, /*width=*/50, /*height=*/50, /*growback=*/1, /*vision_max=*/6,
                    /*metabolism_max=*/4, /*sugar_min=*/5, /*sugar_max=*/25, seed);
  m.stream(steps);
  return 0;
}

// AUGMENTED mode: mirrors run_stream but runs SILENT — only "ASK <n>" lines + one final
// "END population=.. gini=.." metrics line.
static int run_augmented(int argc, char** argv) {
  std::uint64_t seed = 42; int steps = 60, n = 400;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) steps = std::atoi(argv[++i]);
    else if (a == "--n" && i + 1 < argc) n = std::atoi(argv[++i]);
  }
  ba_augmented::set(true);
  SugarscapeModel m(n, 50, 50, 1, 6, 4, 5, 25, seed);
  m.run(steps);
  const auto& pop = m.data("population");
  double g = gini(m.surviving_wealth());
  BA_END_PRINTF("END population=%d gini=%.6f\n", (int)pop.back(), g);
  std::fflush(stdout);
  return 0;
}

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--augmented") == 0) return run_augmented(argc, argv);
    if (std::strcmp(argv[i], "--stream") == 0) return run_stream(argc, argv);
  }

  const std::string out = (argc > 1) ? argv[1] : "sugarscape.trace.json";
  SugarscapeModel m(/*n=*/400, /*width=*/50, /*height=*/50, /*growback=*/1, /*vision_max=*/6,
                    /*metabolism_max=*/4, /*sugar_min=*/5, /*sugar_max=*/25, /*seed=*/42);
  m.run(150);

  const auto& pop = m.data("population");
  double peak = 0, minv = pop.front();
  for (double p : pop) { peak = std::max(peak, p); minv = std::min(minv, p); }
  double g = gini(m.surviving_wealth());

  m.trace().set_series("population", pop);
  m.trace().set_series("total_sugar", m.data("total_sugar"));
  m.trace().write(out);

  std::printf("Sugarscape (50x50, n=400, seed=42)\n");
  std::printf("  population:   start=%d  peak=%d  min_after_dieoff=%d  final=%d\n",
              (int)pop.front(), (int)peak, (int)minv, (int)pop.back());
  std::printf("  carrying capacity (final plateau) ~= %d\n", (int)pop.back());
  std::printf("  final Gini (surviving wealth) = %.3f\n", g);
  std::printf("  EMERGENT: seeded above carrying capacity, the population dies off to a plateau; "
              "surviving wealth is strongly skewed (Gini >> 0).\n");
  std::printf("  trace written: %s\n", out.c_str());
  return 0;
}
