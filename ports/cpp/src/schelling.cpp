// schelling.cpp — Schelling segregation (1971) on the C++ baseAgent POLA core.
//
// A population of two kinds occupies a grid; each agent is content while the fraction of its
// same-kind occupied neighbours meets a happiness threshold, and relocates to a nearby empty cell
// otherwise. The famous emergent result: even a MILD same-kind preference (a threshold well below a
// majority) drives the whole population into strongly segregated clusters — segregation rises far
// above what any single agent "wants".
//
// POLA design (doc 01 §2, §3; WIT `plain-agent` world imports `locale` + `rng`):
//   A `SchellingAgent` is ENDOWED with exactly two capabilities and nothing else:
//     * "locale" — a `LocaleView` scoped to the agent's own position. The agent asks it `census(kind)`
//       and gets back only (same, other) integer COUNTS — never neighbour objects (the WIT
//       `locale.census` pattern; counts, not objects, cross to the agent). It also asks `empty_cells`
//       for nearby move candidates and `move_to` to relocate. That is its entire spatial authority.
//     * "rng"    — a private `RNGStream` substream (reproducible per-agent randomness for move choice).
//   The agent holds NO reference to the model and NO reference to the whole grid. Capabilities flow
//   strictly downward from the model (the authority root) to each agent at construction.
//
// HONEST CEILING (doc 01 §2, §8; doc 08 §4.3): in C++ this POLA is discipline + RAII scoping, NOT a
// runtime boundary. C++ is memory-unsafe; a hostile agent could forge a pointer or reach past its
// endowment. Plain agents are trusted, modeler-authored code by design; the runtime boundary is
// reserved for the augmented (LLM) tier, which this model deliberately does not use (guardrail).
//
// Build (OPERATOR-OOB — clang++ present but xcrun cache write is sandbox-blocked in-session):
//   clang++ -std=c++17 -O2 -I ports/cpp/include ports/cpp/src/schelling.cpp -o schelling
//   ./schelling schelling.trace.json
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

#include "baseagent/baseagent.hpp"
#include "baseagent/augmented.hpp"   // Route-C native-LLM decision seam (shared across the C++ models)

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
class SchellingAgent : public Agent {
 public:
  SchellingAgent(std::uint64_t aid, int kind, double threshold, int move_radius)
      : Agent(aid), kind_(kind), threshold_(threshold), move_radius_(move_radius) {}

  int kind() const { return kind_; }

  /// Content iff the same-kind fraction of occupied neighbours meets the threshold. An agent with no
  /// occupied neighbours is treated as content (classic Schelling isolation convention).
  bool happy() {
    auto counts = cap<LocaleView>("locale").census(kind_);  // (same, other) — POLA: counts only
    int total = counts.first + counts.second;
    if (total == 0) return true;
    return (static_cast<double>(counts.first) / total) >= threshold_;
  }

  bool step() override {
    if (happy()) return true;
    LocaleView& locale = cap<LocaleView>("locale");
    std::vector<Cell> empties = locale.empty_cells(move_radius_);  // nearby only (POLA-positive)
    if (empties.size() > 8) empties.resize(8);                     // cap 8 to match the WASM host
    int n = static_cast<int>(empties.size());
    if (n > 0) {
      // UNIFORM DECISION (matches the WASM host): options = {0: STAY, 1..n: move to one of up to 8 nearby
      // empty cells}, each labelled with its pre-computed same-kind fraction. The rich prompt is built
      // host-side from the emitted fractions.
      std::vector<double> ctx(n + 1);
      { auto counts = locale.census(kind_); int t = counts.first + counts.second;   // option 0 = STAY
        ctx[0] = t ? static_cast<double>(counts.first) / t : 1.0; }
      for (int k = 0; k < n; ++k) ctx[k + 1] = locale.frac_at(empties[k], kind_);
      // PARITY: the rule moves to a RANDOM empty (never stays) — draw int_below(n) exactly as before and
      // map to option index 1..n. The augmented seam may override to any of the n+1 options (incl. STAY),
      // fail-closed to this rule when the host is absent.
      int rule_idx = 1 + static_cast<int>(cap<RNGStream>("rng").int_below(static_cast<std::uint32_t>(n)));
      int pick = ba_augmented::pick_ctx(n + 1, rule_idx, ctx.data());
      if (pick > 0) locale.move_to(empties[pick - 1]);            // pick == 0 → STAY (no move)
    }
    return true;
  }

 private:
  int kind_;
  double threshold_;
  int move_radius_;
};

// -------------------------------------------------------------------------------------------------
class SchellingModel : public Model {
 public:
  SchellingModel(int width = 30, int height = 30, double density = 0.80,
                 double minority_share = 0.5, double threshold = 0.55, int radius = 1,
                 int move_radius = 6, std::uint64_t seed = 42, int num_types = 2)
      : Model(seed), grid_(width, height, /*torus=*/true), trace_("schelling"),
        num_types_(num_types < 2 ? 2 : (num_types > 10 ? 10 : num_types)) {
    trace_.set_seed(static_cast<std::int64_t>(seed)).set_grid(width, height).set_cell_kind("categorical");
    trace_.add_legend(0, "empty", "#eeeeee").add_legend(1, "type A", "#1f77b4")
          .add_legend(2, "type B", "#d62728");

    std::vector<Cell> cells;
    cells.reserve(static_cast<std::size_t>(width) * height);
    for (int x = 0; x < width; ++x)
      for (int y = 0; y < height; ++y) cells.push_back(Cell{x, y});
    rng_.shuffle(cells);

    int n_agents = static_cast<int>(width * height * density + 0.5);
    int n_minority = static_cast<int>(n_agents * minority_share + 0.5);

    for (int i = 0; i < n_agents; ++i) {
      int kind = (num_types_ == 2) ? ((i < n_minority) ? 0 : 1) : (i % num_types_);
      auto agent = std::make_unique<SchellingAgent>(static_cast<std::uint64_t>(i), kind, threshold,
                                                    move_radius);
      Agent* raw = agent.get();
      grid_.place(raw, cells[static_cast<std::size_t>(i)], /*tag=*/kind);  // place first; locale binds to position
      // POLA endowment: a scoped locale (census + move) + a private RNG substream — nothing else.
      Endowment e;
      // Reach fixed at mint (KF-01): perceive `radius`, move to an empty cell within `move_radius`.
      e.grant("locale", grid_.locale_for(raw, radius, /*moore=*/true, move_radius));
      e.grant("rng", rng_substream(static_cast<std::uint64_t>(i)));
      raw->set_endowment(std::move(e));
      add(std::move(agent));
    }

    // Model-side metrics (use the grid the model owns — NOT an agent capability).
    collect("segregation", [this](Model&) { return mean_same_kind_fraction(); });
    collect("unhappy", [this](Model&) { return static_cast<double>(count_unhappy()); });
    snapshot();  // baseline frame at t=0
  }

  ~SchellingModel() override { clear_agents(); }  // borrowers die before the grid they borrow

  void step() override {
    Model::step();
    snapshot();  // one frame per tick (30x30 keeps the trace small)
  }

  Trace& trace() { return trace_; }

  // -- model-owned observation (authority root; not exposed to agents) -----------------------------
  double mean_same_kind_fraction() {
    double sum = 0.0;
    int counted = 0;
    for (auto& up : agents_) {
      Agent* a = up.get();
      Cell pos = grid_.position_of(a);
      int my_tag = *grid_.tag_at(pos);
      int same = 0, total = 0;
      for (const Cell& nb : grid_.neighbourhood(pos, 1, true)) {
        auto tag = grid_.tag_at(nb);
        if (tag) { ++total; if (*tag == my_tag) ++same; }
      }
      if (total) { sum += static_cast<double>(same) / total; ++counted; }
    }
    return counted ? sum / counted : 0.0;
  }

  int count_unhappy() {
    int n = 0;
    for (auto& up : agents_) if (!static_cast<SchellingAgent*>(up.get())->happy()) ++n;
    return n;
  }

  // -- live-execution stream (--stream): NDJSON, one frame per tick, dt_us = the model step only ----
  // Additive: it uses only the segregation dynamics (Model::step, no trace snapshot) and never touches
  // trace_. The non-stream run (main) is unaffected.
  void stream(int steps) {
    // HSL categorical legend for N types (mirrors endojs schellingLegend): 0=empty (dark),
    // keys 1..num_types_ = 0-based "type <k-1>" coloured hsl(round((k-1)/num_types_*360),70%,50%).
    std::string legend = "{\"0\":[\"empty\",\"#1a1d26\"]";
    for (int k = 1; k <= num_types_; ++k) {
      int hue = static_cast<int>(static_cast<double>(k - 1) / num_types_ * 360.0 + 0.5);
      legend += ",\"" + std::to_string(k) + "\":[\"type " + std::to_string(k - 1) +
                "\",\"hsl(" + std::to_string(hue) + ",70%,50%)\"]";
    }
    legend += "}";
    stream_emit("{\"kind\":\"meta\",\"model\":\"schelling\",\"grid\":{\"width\":" +
                std::to_string(grid_.width()) + ",\"height\":" + std::to_string(grid_.height()) +
                "},\"cell_kind\":\"categorical\",\"legend\":" + legend + "}");
    long long total = 0;
    int last_t = 0;
    stream_frame(0, 0);
    for (int t = 1; t <= steps; ++t) {
      long long t0 = stream_now_us();
      Model::step();  // segregation dynamics + model metrics only — NO trace snapshot
      long long dt = stream_now_us() - t0;
      total += dt;
      stream_frame(t, dt);
      last_t = t;
      if (t > 3 && count_unhappy() == 0) break;  // quiescence: emit final frame, then stop
    }
    stream_emit("{\"kind\":\"done\",\"ticks\":" + std::to_string(last_t) +
                ",\"total_us\":" + std::to_string(total) + "}");
  }

 private:
  void stream_frame(long t, long long dt) {
    std::string line = "{\"kind\":\"frame\",\"t\":" + std::to_string(t) +
                       ",\"dt_us\":" + std::to_string(dt) + ",\"cells\":[";
    bool first = true;
    for (auto& up : agents_) {
      Cell pos = grid_.position_of(up.get());
      int kind = static_cast<SchellingAgent*>(up.get())->kind();
      if (!first) line += ",";
      first = false;
      line += "[" + std::to_string(pos.x) + "," + std::to_string(pos.y) + "," +
              std::to_string(kind + 1) + "]";
    }
    line += "],\"scalars\":{\"segregation\":" + json_num(mean_same_kind_fraction()) +
            ",\"unhappy\":" + json_num(static_cast<double>(count_unhappy())) + "}}";
    stream_emit(line);
  }

  void snapshot() {
    TraceFrame f;
    f.t = ticks_;
    for (auto& up : agents_) {
      Cell pos = grid_.position_of(up.get());
      int kind = static_cast<SchellingAgent*>(up.get())->kind();
      f.cells.push_back(TraceCell{pos.x, pos.y, static_cast<double>(kind + 1)});  // 1 or 2
    }
    f.scalars.push_back({"segregation", mean_same_kind_fraction()});
    f.scalars.push_back({"unhappy", static_cast<double>(count_unhappy())});
    trace_.add_frame(std::move(f));
  }

  Grid grid_;
  Trace trace_;
  int num_types_;
};

// -------------------------------------------------------------------------------------------------
// --stream: live NDJSON execution mode (feeds the viz "live native" tier). Accepts --seed/--n/--steps
// and --threshold; unknown flags are ignored. Additive — the default run below is unchanged.
static int run_stream(int argc, char** argv) {
  std::uint64_t seed = 42;
  int steps = 60;  // Python stream_model.py default for schelling
  double threshold = 0.55;
  int num_types = 2;       // N-type generalization (viz "Round 2"); clamped [2,10]
  double pct_vacant = 0.2; // fraction of empty cells; clamped [0,0.9]; density = 1 - pct_vacant
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) steps = std::atoi(argv[++i]);
    else if (a == "--threshold" && i + 1 < argc) threshold = std::atof(argv[++i]);
    else if (a == "--num-types" && i + 1 < argc) num_types = std::atoi(argv[++i]);
    else if (a == "--pct-vacant" && i + 1 < argc) pct_vacant = std::atof(argv[++i]);
    else if (a == "--n" && i + 1 < argc) ++i;  // accepted; Schelling population is fixed by density
    // any other token (incl. --stream, unknown flags) is ignored
  }
  if (num_types < 2) num_types = 2;
  else if (num_types > 10) num_types = 10;
  if (pct_vacant < 0.0) pct_vacant = 0.0;
  else if (pct_vacant > 0.9) pct_vacant = 0.9;
  double density = 1.0 - pct_vacant;
  SchellingModel m(/*width=*/30, /*height=*/30, /*density=*/density, /*minority_share=*/0.5,
                   /*threshold=*/threshold, /*radius=*/1, /*move_radius=*/6, seed, num_types);
  m.stream(steps);
  return 0;
}

// AUGMENTED mode: run with the stdio decision seam armed; clean stdout (only "ASK <n>" lines + one final
// "END seg0=.. segF=.." metrics line — no human summary), so the host driver parses it unambiguously.
static int run_augmented(int argc, char** argv) {
  std::uint64_t seed = 42; int steps = 40; double threshold = 0.55;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) steps = std::atoi(argv[++i]);
    else if (a == "--threshold" && i + 1 < argc) threshold = std::atof(argv[++i]);
  }
  ba_augmented::set(true);
  SchellingModel m(/*width=*/30, /*height=*/30, /*density=*/0.80, /*minority_share=*/0.5,
                   /*threshold=*/threshold, /*radius=*/1, /*move_radius=*/6, seed);
  double seg0 = m.data("segregation").empty() ? m.mean_same_kind_fraction() : m.data("segregation")[0];
  m.run(steps);
  const auto& seg = m.data("segregation");
  BA_END_PRINTF("END seg0=%.6f segF=%.6f\n", seg0, seg.empty() ? seg0 : seg.back());
  std::fflush(stdout);
  return 0;
}

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--augmented") == 0) return run_augmented(argc, argv);
    if (std::strcmp(argv[i], "--stream") == 0) return run_stream(argc, argv);
  }

  const std::string out = (argc > 1) ? argv[1] : "schelling.trace.json";
  SchellingModel m(/*width=*/30, /*height=*/30, /*density=*/0.80, /*minority_share=*/0.5,
                   /*threshold=*/0.55, /*radius=*/1, /*move_radius=*/6, /*seed=*/42);

  double seg0 = m.data("segregation").empty() ? m.mean_same_kind_fraction() : m.data("segregation")[0];
  m.run(50);
  const auto& seg = m.data("segregation");
  const auto& unhappy = m.data("unhappy");

  m.trace().set_series("segregation", seg);
  m.trace().set_series("unhappy", unhappy);
  m.trace().write(out);

  std::printf("Schelling segregation (threshold=0.55, 30x30, seed=42)\n");
  std::printf("  segregation:  initial=%.3f  final=%.3f\n", seg0, seg.back());
  std::printf("  unhappy:      initial=%d    final=%d\n",
              static_cast<int>(unhappy.front()), static_cast<int>(unhappy.back()));
  std::printf("  EMERGENT: a mild 0.55 same-kind preference drives strong clustering "
              "(segregation rises well above 0.55).\n");
  std::printf("  trace written: %s\n", out.c_str());
  return 0;
}
