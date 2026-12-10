// pg.cpp: public-goods game [ZT §3.2.9] translated to baseAgent C++17 (SPEC.md, guide §7.3).
//
// Build (repo root):
//   g++ -std=c++17 -O2 -Wall -Wextra -Werror -ffp-contract=off -I ports/cpp/include
//       Projects/ZTreeTranslation/examples/public_goods/pg.cpp -o /tmp/pg_cpp   (one command)
// Run:  /tmp/pg_cpp [replay|rule]
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <vector>

#include "baseagent/model.hpp"

using baseagent::Agent;
using baseagent::Capability;
using baseagent::Endowment;
using baseagent::RNGStream;

namespace {
constexpr int kSubjects = 8, kGroupSize = 4, kPeriods = 10;
constexpr double kEndowment = 20.0, kEfficiency = 1.6;

// z-Tree round(x,y): std::round is ties-away-from-zero [ZT §9.1.11].
double zt_round(double x, double y) { return std::round(x / y) * y; }
double zt_rounddown(double x, double y) { return std::floor(x / y) * y; }
double zt_roundup(double x, double y) { return std::ceil(x / y) * y; }
// [UNSPECIFIED] sign for negative operands (01 U3); documented default: truncated (fmod).
double zt_mod(double x, double y) { return std::fmod(x, y); }

// Model-owned subjects table: 1-based, zero-initialized [ZT §3.2.2]. std::vector keeps table order.
struct Table {
  int period = 0;
  std::vector<double> group, contribution, profit, total_profit;
  Table() : group(kSubjects + 1), contribution(kSubjects + 1), profit(kSubjects + 1),
            total_profit(kSubjects + 1) {}
};

class Screen final : public Capability {  // read-only view of ONE subject's screen
 public:
  Screen(const Table& t, int s) : t_(t), s_(s) {}
  int period() const { return t_.period; }
  double endowment() const { return kEndowment; }
 private:
  const Table& t_;
  [[maybe_unused]] int s_;  // the view is bound to one subject even though no item reads it yet
};

class Act final : public Capability {  // the OK button; `:Subject` bound at mint time
 public:
  Act(Table& t, int s) : t_(t), s_(s) {}
  bool submit(double x) {
    if (!(x >= 0.0 && x <= kEndowment) || std::fabs(x - zt_round(x, 1.0)) > 1e-9) return false;
    t_.contribution[s_] = x;  // writes only the owner's own cell
    return true;
  }
 private:
  Table& t_;
  int s_;
};

class Subject final : public Agent {
 public:
  Subject(int sid, bool replay) : Agent(static_cast<std::uint64_t>(sid)), sid_(sid), replay_(replay) {}
  bool step() override {
    auto& screen = cap<Screen>("screen");
    auto& act = cap<Act>("act");
    double x = replay_ ? static_cast<double>((7 * sid_ + 3 * screen.period()) % 21)  // RNG-free
                       : static_cast<double>(cap<RNGStream>("rng").randint(0, static_cast<int>(screen.endowment())));
    if (!act.submit(x)) throw std::runtime_error("inadmissible input");
    return true;
  }
 private:
  int sid_;
  bool replay_;
};

class PublicGoods final : public baseagent::Model {
 public:
  explicit PublicGoods(bool replay) : Model(0) {
    for (int s = 1; s <= kSubjects; ++s) {
      auto agent = std::make_unique<Subject>(s, replay);
      Endowment e;
      e.grant("screen", baseagent::make_capability<Screen>(table_, s));
      e.grant("act", baseagent::make_capability<Act>(table_, s));
      if (!replay) e.grant("rng", rng_substream(1000 + s));
      agent->set_endowment(std::move(e));
      add(std::move(agent));
    }
  }
  void run_period() {
    table_.period += 1;
    for (int s = 1; s <= kSubjects; ++s) {  // period start: Group; Profit reset [ZT §3.1.6]
      table_.group[s] = zt_roundup(static_cast<double>(s) / kGroupSize, 1.0);
      table_.profit[s] = 0.0;
    }
    for (auto& a : agents()) a->step();  // Stage 1: Wait-for-all barrier, one submission each
    for (int s = 1; s <= kSubjects; ++s) {  // Stage 2 program, record by record [ZT §3.2.2]
      double sum_c = 0.0, n = 0.0;
      for (int r = 1; r <= kSubjects; ++r)
        if (table_.group[r] == table_.group[s]) { sum_c += table_.contribution[r]; n += 1.0; }
      table_.profit[s] = kEndowment - table_.contribution[s] + kEfficiency * sum_c / n;
      table_.total_profit[s] += table_.profit[s];
    }
  }
  const Table& table() const { return table_; }
 private:
  Table table_;
};
}  // namespace

int main(int argc, char** argv) {
  const bool replay = !(argc > 1 && std::strcmp(argv[1], "rule") == 0);
  if (!(zt_round(345.67, 20) == 340 && zt_round(2.5, 1) == 3 && zt_round(-2.5, 1) == -3 &&
        zt_rounddown(-3.6, 1) == -4 && zt_roundup(-3.6, 1) == -3 &&
        zt_mod(7, 3) == 1 && zt_mod(-7, 3) == -1)) { std::puts("numerics=FAIL"); return 1; }
  std::puts("numerics=PASS");
  PublicGoods m(replay);
  for (int p = 0; p < kPeriods; ++p) m.run_period();
  double checksum = 0.0;
  for (int s = 1; s <= kSubjects; ++s) {
    if (replay) std::printf("S%d group=%d TotalProfit=%.6f\n", s, static_cast<int>(m.table().group[s]),
                            m.table().total_profit[s]);
    checksum += m.table().total_profit[s];
  }
  if (replay) {
    std::uint64_t bits;
    std::memcpy(&bits, &checksum, sizeof bits);  // exact IEEE-754 bit pattern
    std::printf("checksum=%.6f\nchecksum_bits=0x%016llx\n", checksum, static_cast<unsigned long long>(bits));
  }
  else std::printf("rule_mean_TotalProfit=%.6f\n", checksum / kSubjects);
  return 0;
}
