// zi_traders.cpp — Zero-Intelligence Traders (Gode & Sunder 1993) on the C++ baseAgent POLA core.
//
// Reproduces the central Gode-Sunder result: ZI-C (Zero-Intelligence-Constrained) traders in a
// continuous double auction (CDA) — agents posting RANDOM prices, subject only to a no-loss budget
// constraint (a buyer never bids above its redemption value; a seller never asks below its cost) —
// nonetheless drive the market to HIGH allocative efficiency and transaction prices that CONVERGE
// toward the competitive-equilibrium (CE) price. The intelligence lives in the market institution
// (the CDA + the budget constraint), not in the traders.
//
//   Gode, D. K., & Sunder, S. (1993). "Allocative Efficiency of Markets with Zero-Intelligence
//   Traders." Journal of Political Economy 101(1), 119-137.
//
// POLA (doc 01 §2, §3; WIT `market` interface — post orders + observe best quotes, but NOT the order
// book or other traders' private values). A `ZITrader` is a PLAIN agent, ENDOWED with exactly:
//   * "market" — a `MarketHandle`: post my own bid/ask, observe best bid/ask PRICE, read the ceiling,
//     check whether *I* was filled. It exposes no order book, no market object, no other trader, no
//     valuation. (WIT `market.handle`.)
//   * "rng"    — a private `RNGStream` (its randomness; reproducibility + POLA for stochasticity).
//   * its own private valuation (buyer's redemption value / seller's cost) — held as agent STATE,
//     never surfaced to the market or to other agents.
// A trader CANNOT touch the order book, see another trader's private value, or reach the model.
//
// HONEST CEILING (doc 08 §4.3): C++ is memory-unsafe; the `MarketHandle` BORROWS the model-owned
// `Market` by raw pointer (WIT borrow), and a hostile agent could forge past it. Plain agents are
// trusted modeler code; no augmented/confined tier here (guardrail: no LLM/wasm).
//
// Build (OPERATOR-OOB — clang++ present, xcrun cache write sandbox-blocked in-session):
//   clang++ -std=c++17 -O2 -I ports/cpp/include ports/cpp/src/zi_traders.cpp -o zi_traders
//   ./zi_traders zi_traders.trace.json
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <optional>
#include <string>
#include <unordered_map>
#include <utility>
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
// The market institution (order book) — owned by the MODEL, never handed to an agent directly.
// -------------------------------------------------------------------------------------------------
class Market {
 public:
  explicit Market(int ceiling) : ceiling_(ceiling) { reset_period(); }

  int ceiling() const { return ceiling_; }

  void reset_period() {
    has_bid_ = has_ask_ = false;
    fills_.clear();
    transactions_.clear();
  }

  std::optional<int> best_bid_price() const {
    return has_bid_ ? std::optional<int>(bid_price_) : std::nullopt;
  }
  std::optional<int> best_ask_price() const {
    return has_ask_ ? std::optional<int>(ask_price_) : std::nullopt;
  }
  std::optional<int> fill_for(const Agent* a) const {
    auto it = fills_.find(a);
    return it == fills_.end() ? std::nullopt : std::optional<int>(it->second);
  }
  const std::vector<int>& transactions() const { return transactions_; }
  bool book_empty() const { return !has_bid_ && !has_ask_; }

  /// Post a buyer's bid. Returns the execution price if it trades now, else nullopt.
  std::optional<int> submit_bid(Agent* agent, int price) {
    if (has_ask_ && price >= ask_price_) {
      int exec = ask_price_;                 // execute at the STANDING ask
      execute(agent, ask_agent_, exec);
      return exec;
    }
    if (!has_bid_ || price > bid_price_) { has_bid_ = true; bid_price_ = price; bid_agent_ = agent; }
    return std::nullopt;
  }
  /// Post a seller's ask. Returns the execution price if it trades now, else nullopt.
  std::optional<int> submit_ask(Agent* agent, int price) {
    if (has_bid_ && price <= bid_price_) {
      int exec = bid_price_;                 // execute at the STANDING bid
      execute(bid_agent_, agent, exec);
      return exec;
    }
    if (!has_ask_ || price < ask_price_) { has_ask_ = true; ask_price_ = price; ask_agent_ = agent; }
    return std::nullopt;
  }

 private:
  void execute(Agent* buyer, Agent* seller, int price) {
    fills_[buyer] = price;
    fills_[seller] = price;
    transactions_.push_back(price);
    has_bid_ = has_ask_ = false;             // clear the book after a trade
  }

  int ceiling_;
  bool has_bid_ = false, has_ask_ = false;
  int bid_price_ = 0, ask_price_ = 0;
  Agent* bid_agent_ = nullptr;
  Agent* ask_agent_ = nullptr;
  std::unordered_map<const Agent*, int> fills_;
  std::vector<int> transactions_;
};

// -------------------------------------------------------------------------------------------------
// The capability: a narrow, per-trader handle onto the market (POLA — the only market authority).
// -------------------------------------------------------------------------------------------------
class MarketHandle : public Capability {
 public:
  MarketHandle(Market* market, Agent* owner) : market_(market), owner_(owner) {}

  std::optional<int> post_bid(int price) { return market_->submit_bid(owner_, price); }
  std::optional<int> post_ask(int price) { return market_->submit_ask(owner_, price); }
  std::optional<int> best_bid() const { return market_->best_bid_price(); }
  std::optional<int> best_ask() const { return market_->best_ask_price(); }
  int ceiling() const { return market_->ceiling(); }
  std::optional<int> my_fill() const { return market_->fill_for(owner_); }

 private:
  Market* market_;  // BORROW — model-owned order book
  Agent* owner_;    // BORROW — the one trader this handle is bound to
};

// -------------------------------------------------------------------------------------------------
// The agent: a plain, POLA-endowed Zero-Intelligence-Constrained trader.
// -------------------------------------------------------------------------------------------------
class ZITrader : public Agent {
 public:
  ZITrader(std::uint64_t aid, bool is_buyer, int valuation)
      : Agent(aid), is_buyer_(is_buyer), valuation_(valuation) {}

  double surplus() const { return surplus_; }
  void reset_period() { active_ = true; surplus_ = 0; }

  bool step() override {
    if (!active_) return true;
    MarketHandle& market = cap<MarketHandle>("market");  // POLA by name — throws if not endowed
    RNGStream& rng = cap<RNGStream>("rng");

    // Was I filled while standing in the book (by someone else's crossing order)?
    if (auto fill = market.my_fill()) { settle(*fill); return true; }

    // ZI-C: post a RANDOM price inside the no-loss budget constraint.
    std::optional<int> result;
    // NODE-UP zi conformity: pass the market state so the host builds python's role-framed price prompt.
    int bidq = market.best_bid().value_or(-1), askq = market.best_ask().value_or(-1);  // -1 => host "None"
    if (is_buyer_) {
      int rule_price = rng.randint(1, valuation_);            // PARITY: draw the rule price first
      int price = ba_augmented::pick_zi("buyer", 1, valuation_, bidq, askq, market.ceiling(), rule_price);
      result = market.post_bid(price);
    } else {
      int rule_price = rng.randint(valuation_, market.ceiling());
      int price = ba_augmented::pick_zi("seller", valuation_, market.ceiling(), bidq, askq, market.ceiling(), rule_price);
      result = market.post_ask(price);
    }
    if (result) settle(*result);  // my own order crossed and executed immediately
    return true;
  }

 private:
  void settle(int price) {
    surplus_ = is_buyer_ ? (valuation_ - price) : (price - valuation_);
    active_ = false;
  }

  bool is_buyer_;
  int valuation_;   // PRIVATE: buyer value or seller cost — never passed to the market
  bool active_ = true;
  double surplus_ = 0;
};

// -------------------------------------------------------------------------------------------------
// Demand/supply schedule + competitive equilibrium.
// -------------------------------------------------------------------------------------------------
struct Schedule { std::vector<int> values, costs; };

Schedule make_schedule() {
  Schedule s;
  for (int k = 0; k < 20; ++k) { s.values.push_back(200 - 10 * k); s.costs.push_back(10 + 10 * k); }
  return s;  // demand 200..10, supply 10..200; CE price 105, CE quantity 10, max surplus 1000
}

struct Equilibrium { double ce_price; int quantity; int max_surplus; };

Equilibrium competitive_equilibrium(std::vector<int> values, std::vector<int> costs) {
  std::sort(values.rbegin(), values.rend());  // demand descending
  std::sort(costs.begin(), costs.end());       // supply ascending
  int q = 0;
  while (q < (int)values.size() && q < (int)costs.size() && values[q] >= costs[q]) ++q;
  int max_surplus = 0;
  for (int k = 0; k < q; ++k) max_surplus += values[k] - costs[k];
  int lo = costs[q - 1], hi = values[q - 1];
  if (q < (int)values.size()) lo = std::max(lo, values[q]);
  if (q < (int)costs.size()) hi = std::min(hi, costs[q]);
  return {(lo + hi) / 2.0, q, max_surplus};
}

// -------------------------------------------------------------------------------------------------
class ZIMarketModel : public Model {
 public:
  explicit ZIMarketModel(std::uint64_t seed = 0, int ceiling = 200)
      : Model(seed), market_(ceiling) {
    Schedule sched = make_schedule();
    Equilibrium eq = competitive_equilibrium(sched.values, sched.costs);
    ce_price_ = eq.ce_price;
    ce_quantity_ = eq.quantity;
    max_surplus_ = eq.max_surplus;

    for (std::size_t k = 0; k < sched.values.size(); ++k)
      make_trader(k, /*is_buyer=*/true, sched.values[k]);
    for (std::size_t k = 0; k < sched.costs.size(); ++k)
      make_trader(sched.values.size() + k, /*is_buyer=*/false, sched.costs[k]);
  }

  ~ZIMarketModel() override { clear_agents(); }  // handles die before market_

  double ce_price() const { return ce_price_; }
  int ce_quantity() const { return ce_quantity_; }
  int max_surplus() const { return max_surplus_; }

  /// Run one trading period until the market goes quiet (no trade for `quiescence` ticks with an
  /// empty book). Returns the transaction prices in order; logs each trade as a trace event.
  std::vector<int> run_period(int max_ticks = 200, int quiescence = 8,
                              std::vector<std::pair<long, int>>* stream_sink = nullptr) {
    market_.reset_period();
    for (auto& up : agents_) static_cast<ZITrader*>(up.get())->reset_period();
    int stale = 0;
    for (int i = 0; i < max_ticks; ++i) {
      std::size_t before = market_.transactions().size();
      scheduler_->step(agents_, rng_);
      ++cumulative_tick_;
      const auto& tx = market_.transactions();
      for (std::size_t j = before; j < tx.size(); ++j) {  // log new trades at this tick
        TraceEvent e; e.t = cumulative_tick_; e.kind = "trade";
        e.fields.push_back({"price", static_cast<double>(tx[j])});
        trace_.add_event(std::move(e));
        if (stream_sink) stream_sink->push_back({cumulative_tick_, tx[j]});  // --stream: per-trade tick+price
      }
      if (tx.size() == before) {
        if (++stale >= quiescence && market_.book_empty()) break;
      } else {
        stale = 0;
      }
    }
    return std::vector<int>(market_.transactions());
  }

  double period_surplus() {
    double s = 0;
    for (auto& up : agents_) s += static_cast<ZITrader*>(up.get())->surplus();
    return s;
  }

  // -- live-execution stream (--stream): one frame per PERIOD; dt_us = the period's market run only.
  // Mirrors viz/stream_model.py run_zi. Additive — trace_ is untouched by the emit path (run_period
  // still logs its trade events as before, harmlessly).
  void stream(int periods) {
    stream_emit("{\"kind\":\"meta\",\"model\":\"zi\",\"cell_kind\":\"categorical\"}");
    long long total = 0;
    for (int k = 0; k < periods; ++k) {
      std::vector<std::pair<long, int>> trades;  // (global_tick, price) for each trade this period
      long long t0 = stream_now_us();
      run_period(200, 8, &trades);
      long long dt = stream_now_us() - t0;
      total += dt;

      std::string line = "{\"kind\":\"frame\",\"t\":" + std::to_string(k) +
                         ",\"dt_us\":" + std::to_string(dt) + ",\"events\":[";
      long sum = 0;
      for (std::size_t j = 0; j < trades.size(); ++j) {
        if (j) line += ",";
        line += "{\"t\":" + std::to_string(trades[j].first) + ",\"kind\":\"trade\",\"price\":" +
                json_num(static_cast<double>(trades[j].second)) + "}";
        sum += trades[j].second;
      }
      line += "],\"scalars\":{\"ce_price\":" + json_num(ce_price()) + ",\"mean_price_per_period\":" +
              (trades.empty() ? std::string("null")
                              : json_num(static_cast<double>(sum) / trades.size())) +
              "}}";
      stream_emit(line);
    }
    stream_emit("{\"kind\":\"done\",\"ticks\":" + std::to_string(periods) +
                ",\"total_us\":" + std::to_string(total) + "}");
  }

  Trace& trace() { return trace_; }

 private:
  void make_trader(std::uint64_t aid, bool is_buyer, int valuation) {
    auto t = std::make_unique<ZITrader>(aid, is_buyer, valuation);
    Agent* raw = t.get();
    // POLA endowment: ONLY a market handle (bound to this trader) + a private RNG substream.
    Endowment e;
    e.grant("market", std::make_unique<MarketHandle>(&market_, raw));
    e.grant("rng", rng_substream(aid));
    raw->set_endowment(std::move(e));
    add(std::move(t));
  }

  Market market_;
  double ce_price_ = 0;
  int ce_quantity_ = 0, max_surplus_ = 0;
  long cumulative_tick_ = 0;
  Trace trace_{"zi_traders"};
};

// -------------------------------------------------------------------------------------------------
// --stream: live NDJSON execution mode (feeds the viz "live native" tier). Accepts --seed/--n/--steps;
// unknown flags are ignored. Additive — the default run below is unchanged.
static int run_stream(int argc, char** argv) {
  std::uint64_t seed = 42;  // Python stream_model.py default seed
  int periods = 25;         // Python run_zi default (a.steps or 25)
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) periods = std::atoi(argv[++i]);
    else if (a == "--n" && i + 1 < argc) ++i;  // accepted; the ZI schedule is fixed
    // any other token (incl. --stream, unknown flags) is ignored
  }
  ZIMarketModel m(seed);
  m.stream(periods);
  return 0;
}

// AUGMENTED mode: mirrors the per-period loop but SILENT — only "ASK <n>" (bid/ask price seam) + one
// final "END ce_price=.. mean_price=.. efficiency=.. trades=.." line.
static int run_augmented(int argc, char** argv) {
  std::uint64_t seed = 0; int periods = 25;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) periods = std::atoi(argv[++i]);
  }
  ba_augmented::set(true);
  ZIMarketModel m(seed);
  std::vector<int> all_prices; double realized = 0;
  for (int p = 0; p < periods; ++p) {
    std::vector<int> prices = m.run_period();
    realized += m.period_surplus();
    for (int px : prices) all_prices.push_back(px);
  }
  double eff = realized / (double(m.max_surplus()) * periods);
  double mean_all = 0; for (int px : all_prices) mean_all += px;
  mean_all = all_prices.empty() ? 0.0 : mean_all / all_prices.size();
  BA_END_PRINTF("END ce_price=%.6f mean_price=%.6f efficiency=%.6f trades=%d\n",
              m.ce_price(), mean_all, eff, (int)all_prices.size());
  std::fflush(stdout);
  return 0;
}

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--augmented") == 0) return run_augmented(argc, argv);
    if (std::strcmp(argv[i], "--stream") == 0) return run_stream(argc, argv);
  }

  const std::string out = (argc > 1) ? argv[1] : "zi_traders.trace.json";
  const int periods = 25;
  ZIMarketModel m(/*seed=*/0);
  m.trace().set_seed(0);

  std::vector<double> period_mean_price;
  std::vector<int> all_prices;
  std::vector<int> last_prices;
  double realized = 0;
  int total_trades = 0;

  for (int p = 0; p < periods; ++p) {
    std::vector<int> prices = m.run_period();
    realized += m.period_surplus();
    total_trades += (int)prices.size();
    long sum = 0; for (int px : prices) { sum += px; all_prices.push_back(px); }
    period_mean_price.push_back(prices.empty() ? 0.0 : double(sum) / prices.size());
    if (!prices.empty()) last_prices = prices;
  }

  double max_possible = double(m.max_surplus()) * periods;
  double efficiency = realized / max_possible;
  double mean_all = 0; for (int px : all_prices) mean_all += px;
  mean_all = all_prices.empty() ? 0.0 : mean_all / all_prices.size();
  double mean_last = 0; for (int px : last_prices) mean_last += px;
  mean_last = last_prices.empty() ? 0.0 : mean_last / last_prices.size();

  // Consistent series names across ports (viz two-dropdown): the per-period mean and the CE reference.
  m.trace().set_series("mean_price_per_period", period_mean_price);
  m.trace().set_series("ce_price", std::vector<double>(period_mean_price.size(), m.ce_price()));
  m.trace().write(out);

  std::printf("========================================================================\n");
  std::printf("Zero-Intelligence Traders (Gode & Sunder 1993) — ZI-C in a CDA\n");
  std::printf("========================================================================\n");
  std::printf("Competitive equilibrium:  price = %.1f   quantity = %d   max surplus/period = %d\n",
              m.ce_price(), m.ce_quantity(), m.max_surplus());
  std::printf("Periods run: %d   mean trades/period: %.2f\n", periods, double(total_trades) / periods);
  std::printf("------------------------------------------------------------------------\n");
  std::printf("ALLOCATIVE EFFICIENCY  = %.4f   (realized %.0f / max %.0f)\n",
              efficiency, realized, max_possible);
  std::printf("PRICE CONVERGENCE      : CE = %.1f   mean(all) = %.2f   mean(last period) = %.2f\n",
              m.ce_price(), mean_all, mean_last);
  std::printf("EMERGENT: random-but-budget-constrained traders reach ~high efficiency and prices "
              "near CE.\n");
  std::printf("========================================================================\n");
  std::printf("trace written: %s\n", out.c_str());
  return 0;
}
