// dga.cpp — the two-good Sugarscape-with-exchange DISTRIBUTED GENETIC ALGORITHM (DGA), a FAITHFUL
// C++17 TRANSLATION of the verified reference port ports/c/dga.c. Not a fresh port: the economics,
// step order, packing, metric set, and deterministic self-test are already fidelity-verified in C
// (against models/sugarscape_agents.py + models/sugarscape.py; Epstein & Axtell 1996 ch.4; Johnson,
// Caton, Miljkovic & Rayamajhee, *The Market Algorithm as Distributed Genetic Algorithm*). This file
// mirrors ports/c/dga.c line-for-line, swapping only C idioms for C++ ones (std::vector for the
// hand-grown growable arrays, baseagent::Trace for the JSON emitter, a named sink-context struct for
// the anonymous one). The SplitMix64 RNG is translated inline from ports/c/core/ba_core.c rather than
// pulled from baseagent/rng.hpp (mt19937_64), so the emitted run reproduces the VERIFIED C run's
// trajectory exactly (same seed + same substream scheme + same libm) — bit-exactness is not required
// (DA4), but mirroring the verified generator most reliably keeps the emergent bands in range.
//
// CANONICAL CONFIG (plan tmp/by-week/2026-W37/dga-all-languages.plan.md, DA1/DA9): exchange +
// reproduction + herding, decisions="rule", breeds="evolve". decisions="rule" => every reservation
// markup stays 1.0. BREED is GA-DETERMINED (2026-W38): the gen-0 population is seeded MIXED (per-agent
// Bernoulli 0.5), breed flips at each birth (breed_mutation forced on), and market-exit selection
// prunes the unfit breed — so which strategy type persists is discovered by competition + mutation +
// survival, exactly like every scalar genome trait. Both breeds are live in the shipped run (each
// Optimizer carries latent gamma/delta so a child that flips to Basic inherits accumulated selection),
// and the Optimizer primitives are also asserted by the deterministic self-test.
//
// FIDELITY, NOT bit-exactness across LANGUAGES (DA4): a run never numerically matches Python (RNG
// differs) — only its emergent bands do. Fidelity rests on the RNG-free `--selftest` primitives,
// which viz/check_dga_native.mjs asserts against the real Python modules.
//
// Two modes:
//   dga [--split] [--basic] [output_path]
//                       emit a run (n=250 default / 2000 with --split, 50x50, seed 42, 100 steps) as
//                       baseagent-trace/v1 -> output_path. BREED MODE: the default is breeds="evolve"
//                       (GA-determined breed); --basic switches to breeds="basic" (all-Basic breed),
//                       mirroring the Python model's breeds="basic" vs "evolve". --basic is purely
//                       additive and gated (breed_evolve): the evolve draw path is untouched, so the
//                       default and --split runs stay BYTE-IDENTICAL. --split/--basic combine in any
//                       order. Default output path: viz/samples/cpp-dga[-split][-basic].trace.json.
//                       The path is resolved from argv (DA5) — NOT relative to cwd.
//   dga --selftest      print the deterministic primitive values as JSON (RNG-free), for the driver.
//
// Build (OPERATOR-OOB — clang++ present; mirror ports/cpp/src/sugarscape.cpp, NOT CMake):
//   clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/dga.cpp -o <build>/dga
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

#include "baseagent/invariant.hpp"
#include "baseagent/trace.hpp"
#include "baseagent/augmented.hpp"   // Route-C native-LLM decision seam

using baseagent::json_num;
using baseagent::Trace;
using baseagent::TraceCell;
using baseagent::TraceFrame;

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
// RNG — SplitMix64, translated verbatim from ports/c/core/ba_core.c so the emitted run reproduces the
// verified C trajectory. Heap-owned like the C `ba_rng*` (per-agent substreams minted + freed).
// =================================================================================================
struct Rng { std::uint64_t state; };

static std::uint64_t sm64(std::uint64_t *s) {
  std::uint64_t z = (*s += 0x9E3779B97F4A7C15ULL);
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
  return z ^ (z >> 31);
}
static Rng *rng_new(std::uint64_t seed) {
  Rng *r = new Rng;
  std::uint64_t s = seed + 0x9E3779B97F4A7C15ULL;  // scramble once so nearby seeds diverge
  r->state = sm64(&s);
  return r;
}
static Rng *rng_substream(std::uint64_t model_seed, std::uint64_t key) {
  std::uint64_t s = model_seed;
  s ^= 0x9E3779B97F4A7C15ULL + (key << 6) + (key >> 2);
  std::uint64_t mixed = sm64(&s);
  return rng_new(mixed ^ (key * 0xD1B54A32D192ED03ULL));
}
static double rng_next(Rng *r) {
  std::uint64_t x = sm64(&r->state) >> 11;         // 53-bit mantissa -> [0,1)
  return static_cast<double>(x) * (1.0 / 9007199254740992.0);
}
static std::uint32_t rng_int_below(Rng *r, std::uint32_t n) {
  if (n == 0) return 0;
  std::uint32_t limit = 0xFFFFFFFFu - (0xFFFFFFFFu % n);
  for (;;) {
    std::uint32_t v = static_cast<std::uint32_t>(sm64(&r->state) & 0xFFFFFFFFu);
    if (v < limit) return v % n;
  }
}
static std::int32_t rng_int_in(Rng *r, std::int32_t lo, std::int32_t hi) {
  if (hi < lo) { std::int32_t t = lo; lo = hi; hi = t; }
  std::uint32_t span = static_cast<std::uint32_t>(hi - lo) + 1u;
  return lo + static_cast<std::int32_t>(rng_int_below(r, span));
}
static void rng_free(Rng *r) { delete r; }

// Fisher-Yates over a pointer vector (the ba_shuffle primitive), engine-deterministic.
template <class T>
static void ba_shuffle(std::vector<T> &v, Rng *r) {
  for (std::size_t i = v.size(); i > 1; --i) {
    std::uint32_t j = rng_int_below(r, static_cast<std::uint32_t>(i));
    std::swap(v[i - 1], v[j]);
  }
}

// =================================================================================================
// Model-owned world: an occupancy grid (agent pointers) + a two-good resource field.
// =================================================================================================
struct DgaAgent;  // fwd

struct Grid { int w, h; std::vector<DgaAgent *> occ; };            // occ[y*w+x]
struct Field { int w, h, growback;
  std::vector<int> cap_s, val_s, cap_t, val_t; };                  // sugar (s) + spice (t), ints

static inline int wrap(int v, int m) { v %= m; return v < 0 ? v + m : v; }

static void field_grow(Field *f) {               // Rule G — both goods regrow toward capacity
  std::size_t n = static_cast<std::size_t>(f->w) * f->h; int gb = f->growback;
  for (std::size_t i = 0; i < n; ++i) {
    if (f->val_s[i] < f->cap_s[i]) { f->val_s[i] += gb; if (f->val_s[i] > f->cap_s[i]) f->val_s[i] = f->cap_s[i]; }
    if (f->val_t[i] < f->cap_t[i]) { f->val_t[i] += gb; if (f->val_t[i] > f->cap_t[i]) f->val_t[i] = f->cap_t[i]; }
  }
}

// =================================================================================================
// The agent. Sugar is an integer stock; spice is a float stock (trade prices are irrational).
// `breed` selects the active valuation (Optimizer MRS vs Basic gamma). POD (memset-able for the
// self-test's fixed-input agents), mirroring the C struct.
// =================================================================================================
enum Breed { BREED_OPTIMIZER, BREED_BASIC };

struct DgaAgent {
  std::uint64_t aid;             // identity
  bool alive;                    // the model reaps !alive agents
  Breed breed;
  int vision;
  int m_sugar, m_spice;          // metabolism per good (metabolism2)
  long good_sugar;               // good["sugar"] — integer
  double good_spice;             // good["spice"] — float
  int x, y;
  // distributed-GA genome
  double theta, mut_rate, gamma, delta;
  double init_sugar, init_spice; // init_endow (frozen epsilon per good)
  long n_children;
  // herding / crossover
  bool herder;
  int herd_metric;               // 0 = wealth, 1 = children
  bool has_best;                 // best_partner snapshot present?
  std::uint64_t best_aid; double best_fitness;
  double bp_theta, bp_gamma, bp_delta, bp_mut_rate; bool bp_herder; int bp_herd_metric;
  // scoped-view backing refs + private rng (POLA)
  Grid *grid; Field *field; Rng *rng;
  bool traded;                   // per-tick market flag (mirrors Python's traded set)
};

// -- valuation (computed from OWN state only) -----------------------------------------------------
static double cobb_douglas_welfare(double sugar, double spice, int m_sugar, int m_spice) {
  int mt = m_sugar + m_spice;
  double ws = m_sugar ? (sugar / m_sugar) : sugar;
  double wt = m_spice ? (spice / m_spice) : spice;
  if (ws <= 0.0 || wt <= 0.0) return 0.0;
  return std::pow(ws, static_cast<double>(m_sugar) / mt) * std::pow(wt, static_cast<double>(m_spice) / mt);
}
static double agent_mrs(const DgaAgent *a) {
  if (a->good_sugar <= 0) return INFINITY;        // out of sugar — maximal willingness to buy
  if (a->good_spice <= 0.0) return 1e-9;          // out of spice — effectively a seller
  return (a->good_spice / static_cast<double>(a->m_spice)) /
         (static_cast<double>(a->good_sugar) / static_cast<double>(a->m_sugar));
}
static double reservation_mrs(const DgaAgent *a) { // markup fixed at 1.0 (decisions="rule")
  double base = agent_mrs(a);
  if (!std::isfinite(base)) return base;
  double v = base * 1.0;
  return v > 1e-6 ? v : 1e-6;
}
// DIRECTION indicator: reservation price for sugar in spice (higher => more eager to buy sugar).
static double sugar_reservation(const DgaAgent *a) {
  if (a->breed == BREED_BASIC) {
    // Holdings-sensitive (spice/sugar)/gamma so trades self-limit at the target — fixes the
    // Basic retrade whipsaw. See Projects/DistributedGeneticAlgorithms/
    // 05-reservation-controller-reconciliation-audit.md §5e.
    if (a->good_sugar <= 0) return INFINITY;        // out of sugar — maximal willingness to buy
    if (a->good_spice <= 0.0) return 1e-6;          // out of spice — nothing to pay
    double g = a->gamma > 0.0 ? a->gamma : 1e-6;
    return (a->good_spice / static_cast<double>(a->good_sugar)) / g;
  }
  return reservation_mrs(a);
}
// Per-breed satiation STOP. Optimizer: none (false). Basic: refuse a unit crossing its gamma.
static bool would_cross_target(const DgaAgent *a, double after_sugar, double after_spice) {
  if (a->breed != BREED_BASIC) return false;
  if (after_sugar <= 0.0 || after_spice <= 0.0) return true;    // undefined post-trade ratio
  if (a->good_sugar <= 0) return false;                         // was zero (ratio >> gamma) -> helps
  double before = a->good_spice / static_cast<double>(a->good_sugar);
  double after = after_spice / after_sugar;
  return (before - a->gamma) * (after - a->gamma) < 0.0;
}
static double herd_fitness(const DgaAgent *a) {
  if (a->herd_metric == 1) return static_cast<double>(a->n_children);
  return static_cast<double>(a->good_sugar) + a->good_spice;
}

// =================================================================================================
// Distributed-GA operator library (VERBATIM from models/sugarscape_genetics.py). rng.random() is
// rng_next; rng.randint(a,b) INCLUSIVE is rng_int_in.
// =================================================================================================
static double mutate_continuous(double value, double r, Rng *rng) {
  if (r <= 0.0 || value <= 0.0) return value;
  if (rng_next(rng) < r) {
    double phi = (rng_next(rng) < 0.5) ? 1.0 : -1.0;
    value = value * std::pow(1.0 + r, phi);
  }
  return value;
}
static bool mutate_boolean(bool value, double r, Rng *rng) {
  if (r <= 0.0) return value;
  return (rng_next(rng) < r) ? (!value) : value;
}
static double draw_mut_rate(Rng *rng) {          // r = 1/u, u ~ U[2,50] inclusive
  int u = rng_int_in(rng, 2, 50);
  return 1.0 / static_cast<double>(u);
}
#define THETA_MIN 1.25
#define THETA_MAX 5.0
static double draw_theta(Rng *rng) {             // ln theta ~ U(ln 5/4, ln 5)
  return std::exp(rng_next(rng) * (std::log(THETA_MAX) - std::log(THETA_MIN)) + std::log(THETA_MIN));
}
static double draw_gamma(Rng *rng) {             // ln gamma ~ U(ln 0.5, ln 2)
  return std::exp(rng_next(rng) * (std::log(2.0) - std::log(0.5)) + std::log(0.5));
}
static double draw_delta(Rng *rng) {             // ln delta ~ U(ln 0.5, ln 2)
  return std::exp(rng_next(rng) * (std::log(2.0) - std::log(0.5)) + std::log(0.5));
}
static double inherit_theta(double parent_theta, double child_r, Rng *rng) {
  return mutate_continuous(parent_theta, child_r, rng);
}

// =================================================================================================
// Scoped two-good view helpers — see sugar+spice within vision, move+harvest from own site.
// =================================================================================================
struct Cand { int x, y, sugar, spice, dist; };

static int view_look(const DgaAgent *a, Cand *out, int max, bool bounded) {
  int n = 0, cx = a->x, cy = a->y;
  const Grid *g = a->grid; const Field *f = a->field;
  int idx = cy * f->w + cx;
  out[n++] = Cand{ cx, cy, f->val_s[idx], f->val_t[idx], 0 };
  static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
  for (int d = 1; d <= a->vision && n < max; ++d)
    for (int k = 0; k < 4 && n < max; ++k) {
      int nx, ny;
      if (bounded) {                                             // --split: bounded (non-toroidal)
        int rx = cx + dirs[k][0] * d, ry = cy + dirs[k][1] * d;  // RAW, un-wrapped coordinate
        if (rx < 0 || rx >= g->w || ry < 0 || ry >= g->h) continue;  // off-map -> skip, no candidate
        nx = rx; ny = ry;
      } else {                                                   // default/peaks: toroidal (byte-identical)
        nx = wrap(cx + dirs[k][0] * d, g->w); ny = wrap(cy + dirs[k][1] * d, g->h);
      }
      if (nx == cx && ny == cy) continue;
      if (g->occ[ny * g->w + nx] != nullptr) continue;         // occupied sites excluded
      int j = ny * f->w + nx;
      out[n++] = Cand{ nx, ny, f->val_s[j], f->val_t[j], d };
    }
  return n;
}
// Move to (nx, ny): the current site, or an unoccupied site on the N/S/E/W rays within vision — the
// view_look candidate set (wrapped on the torus; on --split the map is bounded, so off-map is refused
// and a ray never wraps). Throws std::out_of_range (off the rays / beyond vision / off-map) or
// std::invalid_argument (occupied), BEFORE any state changes. Agents hold the grid pointer here, so this
// is a guard on the view's API (discipline), not confinement.
static void view_move(DgaAgent *a, int nx, int ny, bool bounded) {
  Grid *g = a->grid;
  if (nx == a->x && ny == a->y) return;                     // staying put
  if (bounded) {
    if (nx < 0 || nx >= g->w || ny < 0 || ny >= g->h)
      BA_INVARIANT_FAIL(std::out_of_range, "view_move: cell is off the bounded map");
  } else {
    nx = wrap(nx, g->w); ny = wrap(ny, g->h);
    if (nx == a->x && ny == a->y) return;
  }
  int dx = std::abs(nx - a->x), dy = std::abs(ny - a->y);
  if (!bounded) { dx = std::min(dx, g->w - dx); dy = std::min(dy, g->h - dy); }
  if (!((dy == 0 && dx <= a->vision) || (dx == 0 && dy <= a->vision)))
    BA_INVARIANT_FAIL(std::out_of_range, "view_move: cell is not on a N/S/E/W ray within vision");
  if (g->occ[ny * g->w + nx] != nullptr)
    BA_INVARIANT_FAIL(std::invalid_argument, "view_move: cell already occupied");
  g->occ[a->y * g->w + a->x] = nullptr;
  a->x = nx; a->y = ny;
  g->occ[ny * g->w + nx] = a;
}
static void view_harvest_both(DgaAgent *a) {
  Field *f = a->field; int idx = a->y * f->w + a->x;
  a->good_sugar += f->val_s[idx]; f->val_s[idx] = 0;
  a->good_spice += f->val_t[idx]; f->val_t[idx] = 0;
}

// =================================================================================================
// Movement — welfare/gamma-weighted generalization of Rule M, then harvest. NO metabolism here.
// =================================================================================================
static bool dga_move_step(DgaAgent *a, bool bounded) {
  Cand cand[64];
  int n = view_look(a, cand, 64, bounded);
  double scored[64]; int i;
  if (a->breed == BREED_BASIC) {
    // Calibrated gamma-weighted CES (rho=0.6, sigma=2.5), deficiency-seeking: replaces the paper's
    // linear Eq. 8. The linear form plows the agent to the patch margin and collapses the split map;
    // the CES curvature keeps mean_r self-regulation while steering toward the scarcer good.
    double g = a->gamma > 0.0 ? a->gamma : 1e-6;
    double aw = 1.0 / (1.0 + g), bw = g / (1.0 + g), rho = 0.6;
    for (i = 0; i < n; ++i) {
      double x = static_cast<double>(a->good_sugar + cand[i].sugar);
      double y = static_cast<double>(a->good_spice + cand[i].spice);
      scored[i] = std::pow(aw * std::pow(x, rho) + bw * std::pow(y, rho), 1.0 / rho);
    }
  } else {
    for (i = 0; i < n; ++i)
      scored[i] = cobb_douglas_welfare(static_cast<double>(a->good_sugar) + cand[i].sugar,
                                       a->good_spice + cand[i].spice, a->m_sugar, a->m_spice);
  }
  double best = scored[0];
  for (i = 1; i < n; ++i) if (scored[i] > best) best = scored[i];
  int min_dist = 1 << 30;
  for (i = 0; i < n; ++i) if (scored[i] == best && cand[i].dist < min_dist) min_dist = cand[i].dist;
  int win[64], nw = 0;
  for (i = 0; i < n; ++i) if (scored[i] == best && cand[i].dist == min_dist) win[nw++] = i;
  // PARITY: draw the rule's argmax-then-nearest-then-rng winner index, then let the augmented seam
  // OVERRIDE the choice over ALL n visible candidates (fail-closed to the rule).
  int rule_idx = win[nw == 1 ? 0 : static_cast<int>(rng_int_below(a->rng, static_cast<std::uint32_t>(nw)))];
  // NODE-UP: emit each option's sugar/spice/distance so the host builds python's described-index prompt.
  int feats[64 * 3];
  for (i = 0; i < n; ++i) { feats[i * 3] = cand[i].sugar; feats[i * 3 + 1] = cand[i].spice; feats[i * 3 + 2] = cand[i].dist; }
  Cand pick = cand[ba_augmented::pick_desc(n, rule_idx, "dgadesc", feats, 3)];
  if (pick.x != a->x || pick.y != a->y) view_move(a, pick.x, pick.y, bounded);
  view_harvest_both(a);
  return true;
}

// -- reservation_check is a NO-OP (gamma is GA-determined; audit §5i) ---------------------------------
static void reservation_check(DgaAgent *a) {
  // NO-OP: gamma is DETERMINED BY THE GA (heritable/mutable/herded/selected), no hand-coded
  // within-life update, no clamp (audit §5i). Kept as a function (with its call site in the
  // step loop) so the step order is unchanged.
  (void)a;
}

// -- metabolism / death — single fixed Leontief rule: die if EITHER good depletes. The two goods are
// strict survival complements, with no subsistence tolerance. Mirrors Python
// TwoGoodSugarAgent.pay_metabolism.
static void pay_metabolism(DgaAgent *a) {
  a->good_sugar -= a->m_sugar;
  a->good_spice -= a->m_spice;
  bool starved = (a->good_sugar < 0 || a->good_spice < 0.0);
  if (starved) a->alive = false;
}

// =================================================================================================
// The MODEL's bilateral exchange institution (Market). VERBATIM from Market._trade_pair.
// =================================================================================================
struct Market { int max_units; std::vector<double> prices; double period_price; };

// trade one pair; append each unit price via `sink` (the market or a self-test-local sink). Returns
// whether any unit traded.
static bool trade_pair(DgaAgent *a, DgaAgent *b, int max_units, void (*sink)(void *, double), void *sctx) {
  bool did = false;
  for (int u = 0; u < max_units; ++u) {
    double ra = sugar_reservation(a), rb = sugar_reservation(b);
    if (!(ra > rb || rb > ra)) break;                          // equal -> no gains
    DgaAgent *buyer = (ra > rb) ? a : b;
    DgaAgent *seller = (ra > rb) ? b : a;
    double vb = sugar_reservation(buyer), vs = sugar_reservation(seller);
    double price = std::sqrt(vb * vs);                         // geometric mean (one scale)
    if (!(vs < price && price < vb)) break;                    // mutual-benefit gate
    if (seller->good_sugar < 1 || buyer->good_spice < price) break;  // legality
    if (would_cross_target(buyer, buyer->good_sugar + 1, buyer->good_spice - price)
        || would_cross_target(seller, seller->good_sugar - 1, seller->good_spice + price)) break;
    buyer->good_sugar += 1; buyer->good_spice -= price;
    seller->good_sugar -= 1; seller->good_spice += price;
    sink(sctx, price);
    did = true;
  }
  return did;
}
static void sink_market(void *ctx, double p) { static_cast<Market *>(ctx)->prices.push_back(p); }
// Population standard deviation of this tick's unit prices (arithmetic mean); NaN when none traded.
// VERBATIM from sugarscape.py `_price_dispersion`.
static double mkt_price_dispersion(const Market &mk) {
  if (mk.prices.empty()) return NAN;
  const double n = static_cast<double>(mk.prices.size());
  double mean = 0.0; for (double p : mk.prices) mean += p;
  mean /= n;
  double ss = 0.0; for (double p : mk.prices) { const double d = p - mean; ss += d * d; }
  return std::sqrt(ss / n);
}

// von-Neumann trade neighbours (living, untraded, not self).
static int mkt_neighbours(Grid *g, DgaAgent *a, DgaAgent **out, bool bounded) {
  static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
  int n = 0;
  for (int k = 0; k < 4; ++k) {
    int nx, ny;
    if (bounded) {                                          // --split: bounded (non-toroidal)
      int rx = a->x + dirs[k][0], ry = a->y + dirs[k][1];   // RAW, un-wrapped coordinate
      if (rx < 0 || rx >= g->w || ry < 0 || ry >= g->h) continue;  // off-map -> skip neighbour
      nx = rx; ny = ry;
    } else {                                                // default/peaks: toroidal (byte-identical)
      nx = wrap(a->x + dirs[k][0], g->w); ny = wrap(a->y + dirs[k][1], g->h);
    }
    DgaAgent *occ = g->occ[ny * g->w + nx];
    if (occ && occ->alive && occ != a && !occ->traded) out[n++] = occ;
  }
  return n;
}

// =================================================================================================
// Model / authority root.
// =================================================================================================
struct Model {
  Grid *grid; Field *field; Market mkt;
  std::vector<DgaAgent *> pop;      // growable live population
  Rng *model_rng; std::uint64_t seed;
  double crossover_rate;
  long births; std::uint64_t next_aid;
  long ticks;
  bool breed_evolve;               // true = breeds="evolve" (GA-determined); false = breeds="basic" (all-Basic, --basic)
  bool bounded;                    // true = --split map is BOUNDED (non-toroidal); false = default/peaks torus
};

// substream namespaces so genome / movement / herd keys never collide.
#define GENOME_NS 0x4000000000000000ULL
#define HERD_NS   0x2000000000000000ULL

static void build_two_good_landscape(Model *m, int w, int h) {
  const int rings[4][2] = { {6,4}, {12,3}, {18,2}, {24,1} };
  const int sugar_peaks[2][2] = { { static_cast<int>(std::lround(0.70 * w)), static_cast<int>(std::lround(0.30 * h)) },
                                  { static_cast<int>(std::lround(0.30 * w)), static_cast<int>(std::lround(0.70 * h)) } };
  const int spice_peaks[2][2] = { { static_cast<int>(std::lround(0.30 * w)), static_cast<int>(std::lround(0.30 * h)) },
                                  { static_cast<int>(std::lround(0.70 * w)), static_cast<int>(std::lround(0.70 * h)) } };
  for (int x = 0; x < w; ++x)
    for (int y = 0; y < h; ++y) {
      int cs = 0, ct = 0;
      for (int p = 0; p < 2; ++p) {
        double dx = x - sugar_peaks[p][0], dy = y - sugar_peaks[p][1], dd = std::sqrt(dx*dx + dy*dy);
        for (int r = 0; r < 4; ++r) if (dd <= rings[r][0]) { if (rings[r][1] > cs) cs = rings[r][1]; break; }
      }
      for (int p = 0; p < 2; ++p) {
        double dx = x - spice_peaks[p][0], dy = y - spice_peaks[p][1], dd = std::sqrt(dx*dx + dy*dy);
        for (int r = 0; r < 4; ++r) if (dd <= rings[r][0]) { if (rings[r][1] > ct) ct = rings[r][1]; break; }
      }
      int idx = y * w + x;
      m->field->cap_s[idx] = cs; m->field->val_s[idx] = cs;      // sites begin fully grown
      m->field->cap_t[idx] = ct; m->field->val_t[idx] = ct;
    }
}

// SUPPLY-CHAIN split map (OPT-IN, --split). The field is cut along the SW->NE anti-diagonal (sx+sy==1,
// bottom-left to top-right in the viewer's y-DOWN frame), but the two mountains sit ON that line — SW
// quadrant (0.30w,0.70h) and NE quadrant (0.70w,0.30h) — so the line runs through the MIDDLE of each,
// bisecting it: its NW face (sx+sy<1) yields SUGAR, its SE face (sx+sy>=1, INCLUDING the line itself)
// yields SPICE. Both goods thus sit within a step or two of every hilltop, so an agent on a mountain
// reaches sugar AND spice locally — no forced long migration, no unnecessary die-offs — yet each patch
// still yields at most ONE good (supply chain kept). Each patch's cap is the STRONGER of the two mountains
// (max over both peaks); the line runs through the peaks, so it is the richest ground (no empty seam), and
// only the far valleys off the line are empty. Ring bands reused from build_two_good_landscape. Cut on the
// NORMALIZED diagonal (patch centers (y+0.5)/h, (x+0.5)/w). rng-free and per-patch independent (no
// draw-order effect). VERBATIM from SugarscapeModel._build_split_landscape.
static void build_split_landscape(Model *m, int w, int h) {
  const int rings[4][2] = { {6,4}, {12,3}, {18,2}, {24,1} };
  const int hill_sw[2] = { static_cast<int>(std::lround(0.30 * w)), static_cast<int>(std::lround(0.70 * h)) };
  const int hill_ne[2] = { static_cast<int>(std::lround(0.70 * w)), static_cast<int>(std::lround(0.30 * h)) };
  auto ring_cap = [&](int x, int y, const int peak[2]) -> int {
    double dx = x - peak[0], dy = y - peak[1], dd = std::sqrt(dx*dx + dy*dy);
    for (int r = 0; r < 4; ++r) if (dd <= rings[r][0]) return rings[r][1];
    return 0;
  };
  for (int x = 0; x < w; ++x)
    for (int y = 0; y < h; ++y) {
      double sy = (y + 0.5) / h, sx = (x + 0.5) / w;
      int a = ring_cap(x, y, hill_sw), b = ring_cap(x, y, hill_ne);
      int r = a > b ? a : b;                                // elevation = stronger mountain (both feed both goods)
      int cs = 0, ct = 0;
      if (sx + sy < 1.0) cs = r;                            // NW face of the ridge -> sugar
      else               ct = r;                            // SE face incl. the line -> spice
      int idx = y * w + x;
      m->field->cap_s[idx] = cs; m->field->val_s[idx] = cs;    // sites begin fully grown
      m->field->cap_t[idx] = ct; m->field->val_t[idx] = ct;
    }
}

static DgaAgent *agent_new(Model *m, std::uint64_t aid, Breed breed) {
  DgaAgent *a = new DgaAgent{};   // zero-init (mirrors the C calloc)
  a->aid = aid; a->alive = true;
  a->breed = breed; a->grid = m->grid; a->field = m->field;
  a->rng = rng_substream(m->seed, aid);   // private movement/child-creation stream (POLA)
  a->gamma = 1.0; a->herd_metric = 0;
  return a;
}

static Model *model_new(int n, int w, int h, int growback, int vision_max, int metab_max,
                        int spice_metab_max, int sugar_min, int sugar_max, int spice_min,
                        int spice_max, double crossover_rate, std::uint64_t seed,
                        bool split_landscape, bool basic) {
  Model *m = new Model{};
  m->seed = seed; m->model_rng = rng_new(seed);
  m->breed_evolve = !basic;   // --basic => breeds="basic" (all-Basic, no breed draws); default => "evolve"
  m->bounded = split_landscape;  // --split map is bounded (non-toroidal); default/peaks stays toroidal
  m->grid = new Grid{ w, h, std::vector<DgaAgent *>(static_cast<std::size_t>(w) * h, nullptr) };
  std::size_t nn = static_cast<std::size_t>(w) * h;
  m->field = new Field{ w, h, growback, std::vector<int>(nn, 0), std::vector<int>(nn, 0),
                        std::vector<int>(nn, 0), std::vector<int>(nn, 0) };
  m->mkt.max_units = 50; m->mkt.period_price = NAN;
  m->crossover_rate = crossover_rate; m->next_aid = n;
  if (split_landscape) build_split_landscape(m, w, h);    // --split supply-chain map
  else build_two_good_landscape(m, w, h);                 // canonical two-peak map (byte-identical)

  // cells = [(x,y) for x in range(w) for y in range(h)]; model_rng.shuffle(cells)
  std::size_t ncells = static_cast<std::size_t>(w) * h;
  std::vector<int> cells(ncells);
  for (std::size_t i = 0; i < ncells; ++i) cells[i] = static_cast<int>(i);   // flat x*h+y
  ba_shuffle(cells, m->model_rng);

  for (int i = 0; i < n; ++i) {
    int vision  = rng_int_in(m->model_rng, 1, vision_max);
    int m_sugar = rng_int_in(m->model_rng, 1, metab_max);
    int m_spice = rng_int_in(m->model_rng, 1, spice_metab_max);
    int sugar   = rng_int_in(m->model_rng, sugar_min, sugar_max);
    int spice   = rng_int_in(m->model_rng, spice_min, spice_max);
    // breeds="evolve": _select_basic() draws a model-rng Bernoulli(0.5) per agent, seeding a MIXED
    // gen-0 so competition + mutation + selection can take over from there. This model-rng draw comes
    // AFTER the five int draws above, mirroring Python's _build_two_good_agents order exactly.
    // breeds="basic" (--basic): every gen-0 agent is Basic and the Bernoulli is NOT drawn — the C++
    // ?: short-circuits, so the evolve (default) branch draws bit-for-bit as before (parity preserved).
    bool is_basic = m->breed_evolve ? (rng_next(m->model_rng) < 0.5) : true;
    DgaAgent *a = agent_new(m, static_cast<std::uint64_t>(i), is_basic ? BREED_BASIC : BREED_OPTIMIZER);
    a->vision = vision; a->m_sugar = m_sugar; a->m_spice = m_spice;
    a->good_sugar = sugar; a->good_spice = static_cast<double>(spice);
    a->init_sugar = static_cast<double>(sugar); a->init_spice = static_cast<double>(spice);
    // Full genome for EVERY agent from a DISTINCT ("genome", i) substream. breed_mutation is forced on
    // under "evolve", so gamma/delta are drawn for BOTH breeds (an Optimizer carries them LATENTLY so a
    // child that flips to Basic inherits accumulated selection). Draw order = Python's genome block.
    Rng *sub = rng_substream(m->seed, GENOME_NS + static_cast<std::uint64_t>(i));
    a->theta = draw_theta(sub);
    a->mut_rate = draw_mut_rate(sub);
    a->gamma = draw_gamma(sub);          // latent for an Optimizer, active for a Basic
    a->delta = draw_delta(sub);
    a->herder = rng_next(sub) < 0.5;                  // herding=True: initial herder mix
    a->herd_metric = (rng_next(sub) < 0.5) ? 1 : 0;
    rng_free(sub);
    int cell = cells[i]; a->x = cell / h; a->y = cell % h;    // inverse of x*h+y
    m->grid->occ[a->y * w + a->x] = a;
    m->pop.push_back(a);
  }
  return m;
}

// Rule T — one trade phase. Mirrors Market.run.
static void market_run(Model *m) {
  Market *mk = &m->mkt; mk->prices.clear();
  std::vector<DgaAgent *> order;
  for (std::size_t i = 0; i < m->pop.size(); ++i) {
    m->pop[i]->traded = false;
    if (m->pop[i]->alive) order.push_back(m->pop[i]);
  }
  ba_shuffle(order, m->model_rng);
  DgaAgent *partners[4];
  for (std::size_t i = 0; i < order.size(); ++i) {
    DgaAgent *a = order[i];
    if (!a->alive || a->traded) continue;
    int np = mkt_neighbours(m->grid, a, partners, m->bounded);
    if (np == 0) continue;
    DgaAgent *b = (np == 1) ? partners[0] : partners[rng_int_below(m->model_rng, static_cast<std::uint32_t>(np))];
    if (trade_pair(a, b, mk->max_units, sink_market, mk)) { a->traded = true; b->traded = true; }
  }
  if (!mk->prices.empty()) {
    double s = 0.0; for (double p : mk->prices) s += std::log(p);
    mk->period_price = std::exp(s / static_cast<double>(mk->prices.size()));
  } else mk->period_price = NAN;
}

// Crossover phase (= herding) — model-mediated. VERBATIM from SugarscapeModel._herd.
static DgaAgent *find_by_aid(Model *m, std::uint64_t aid) {
  for (std::size_t i = 0; i < m->pop.size(); ++i)
    if (m->pop[i]->alive && m->pop[i]->aid == aid) return m->pop[i];
  return nullptr;
}
static void snapshot_best(DgaAgent *h, DgaAgent *src) {
  h->has_best = true; h->best_aid = src->aid; h->best_fitness = herd_fitness(src);
  h->bp_theta = src->theta; h->bp_gamma = src->gamma; h->bp_delta = src->delta;
  h->bp_mut_rate = src->mut_rate; h->bp_herder = src->herder; h->bp_herd_metric = src->herd_metric;
}
static void model_herd(Model *m) {
  static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
  for (std::size_t i = 0; i < m->pop.size(); ++i) {
    DgaAgent *h = m->pop[i];
    if (!h->alive || !h->herder) continue;
    // refresh tracked-best from the live agent if it survives; drop it if it died.
    if (h->has_best) {
      DgaAgent *live = find_by_aid(m, h->best_aid);
      if (live == nullptr || live == h) h->has_best = false;
      else snapshot_best(h, live);
    }
    for (int k = 0; k < 4; ++k) {
      int nx, ny;
      if (m->bounded) {                                          // --split: bounded (non-toroidal)
        int rx = h->x + dirs[k][0], ry = h->y + dirs[k][1];      // RAW, un-wrapped coordinate
        if (rx < 0 || rx >= m->grid->w || ry < 0 || ry >= m->grid->h) continue;  // off-map -> skip
        nx = rx; ny = ry;
      } else {                                                   // default/peaks: toroidal (byte-identical)
        nx = wrap(h->x + dirs[k][0], m->grid->w); ny = wrap(h->y + dirs[k][1], m->grid->h);
      }
      DgaAgent *occ = m->grid->occ[ny * m->grid->w + nx];
      if (occ == nullptr || occ == h || !occ->alive) continue;
      double f = herd_fitness(occ);
      if (!h->has_best || f > h->best_fitness) snapshot_best(h, occ);
    }
    if (h->has_best) {
      std::uint64_t key = HERD_NS ^ (h->aid << 20) ^ static_cast<std::uint64_t>(m->ticks);
      Rng *rng = rng_substream(m->seed, key);
      // apply_crossover: Basic keys (theta,gamma,delta,mut_rate,herder,herd_metric), each copied
      // independently with probability crossover_rate. Draw order matches Python's key tuple.
      double k = m->crossover_rate;
      if (rng_next(rng) < k) h->theta = h->bp_theta;
      if (rng_next(rng) < k) h->gamma = h->bp_gamma;
      if (rng_next(rng) < k) h->delta = h->bp_delta;
      if (rng_next(rng) < k) h->mut_rate = h->bp_mut_rate;
      if (rng_next(rng) < k) h->herder = h->bp_herder;
      if (rng_next(rng) < k) h->herd_metric = h->bp_herd_metric;
      rng_free(rng);
    }
  }
}

static void model_reap(Model *m) {
  std::size_t k = 0;
  for (std::size_t i = 0; i < m->pop.size(); ++i) {
    DgaAgent *a = m->pop[i];
    if (a->alive) m->pop[k++] = a;
    else {
      m->grid->occ[a->y * m->grid->w + a->x] = nullptr;
      rng_free(a->rng); delete a;
    }
  }
  m->pop.resize(k);
}

// Distributed-GA reproduction — model-mediated. VERBATIM from SugarscapeModel._reproduce.
static void model_reproduce(Model *m) {
  static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
  std::size_t snap = m->pop.size();            // snapshot — children appended but do not act
  for (std::size_t i = 0; i < snap; ++i) {
    DgaAgent *p = m->pop[i];
    if (!p->alive || p->theta <= 0.0) continue;
    double crit_s = p->theta * p->init_sugar, crit_t = p->theta * p->init_spice;
    if (!(static_cast<double>(p->good_sugar) > crit_s && p->good_spice > crit_t)) continue;  // can_reproduce
    int ex[4]; int ne = 0;
    for (int k = 0; k < 4; ++k) {
      int nx, ny;
      if (m->bounded) {                                          // --split: bounded (non-toroidal)
        int rx = p->x + dirs[k][0], ry = p->y + dirs[k][1];      // RAW, un-wrapped coordinate
        if (rx < 0 || rx >= m->grid->w || ry < 0 || ry >= m->grid->h) continue;  // off-map -> skip
        nx = rx; ny = ry;
      } else {                                                   // default/peaks: toroidal (byte-identical)
        nx = wrap(p->x + dirs[k][0], m->grid->w); ny = wrap(p->y + dirs[k][1], m->grid->h);
      }
      if (m->grid->occ[ny * m->grid->w + nx] == nullptr) ex[ne++] = ny * m->grid->w + nx;
    }
    if (ne == 0) continue;                     // no room this tick
    Rng *rng = p->rng;                         // ALL child-creation draws from the parent's stream
    int bc = (ne == 1) ? ex[0] : ex[rng_int_below(rng, static_cast<std::uint32_t>(ne))];
    // gift = crit/2; sugar int()-truncated; parent-debited (goods conserved).
    long gift_sugar = static_cast<long>(crit_s / 2.0);  // int() truncation toward zero (crit_s >= 0)
    double gift_spice = crit_t / 2.0;
    p->good_sugar -= gift_sugar; p->good_spice -= gift_spice;
    std::uint64_t child_aid = m->next_aid++;
    // make_child (breed_mutation ON under "evolve", r_scale 1.0). Draw order EXACTLY mirrors Python's
    // make_child: (1) the gated breed-flip draw FIRST, then (2) child_r — inherit+mutate for a Basic
    // child, draw fresh for an Optimizer child — then (3) theta, then (4) gamma/delta ONLY for a Basic
    // child (an Optimizer child carries the parent's latent gamma/delta with NO draw), then (5) the
    // herding flags. The child is built with the FLIPPED breed, not hardcoded Basic.
    // breeds="evolve": gated breed-flip draw (breed_mutation ON). breeds="basic" (--basic): the child
    // is always Basic and NO flip is drawn — the ?: short-circuits, so the evolve branch consumes the
    // parent's rng exactly as before (parity preserved).
    bool child_is_basic = m->breed_evolve ? mutate_boolean(p->breed == BREED_BASIC, p->mut_rate, rng)
                                          : true;  // gated flip draw (evolve only)
    double child_r = child_is_basic ? mutate_continuous(p->mut_rate, p->mut_rate, rng)
                                    : draw_mut_rate(rng);
    double eff_r = child_r;
    double child_theta = inherit_theta(p->theta, eff_r, rng);
    double child_gamma = p->gamma, child_delta = p->delta;   // Optimizer child: carry parent's latent
    if (child_is_basic) {                                    // only a Basic child draws gamma/delta
      child_gamma = mutate_continuous(p->gamma, eff_r, rng);
      child_delta = mutate_continuous(p->delta, eff_r, rng);
    }
    bool child_herder = mutate_boolean(p->herder, child_r, rng);
    bool metric_flip = mutate_boolean(p->herd_metric == 1, child_r, rng);
    int child_metric = metric_flip ? 1 : 0;

    Breed child_breed = child_is_basic ? BREED_BASIC : BREED_OPTIMIZER;
    DgaAgent *c = agent_new(m, child_aid, child_breed);
    c->vision = p->vision; c->m_sugar = p->m_sugar; c->m_spice = p->m_spice;
    c->good_sugar = gift_sugar; c->good_spice = gift_spice;
    c->init_sugar = static_cast<double>(gift_sugar); c->init_spice = gift_spice;
    c->theta = child_theta; c->mut_rate = child_r; c->gamma = child_gamma; c->delta = child_delta;
    c->herder = child_herder; c->herd_metric = child_metric;
    c->x = bc % m->grid->w; c->y = bc / m->grid->w;
    m->grid->occ[bc] = c;
    m->pop.push_back(c);
    p->n_children += 1; m->births += 1;
  }
}

// step() order (SugarscapeModel.step, two-good path): G -> M -> trade -> herd -> basic-adjust ->
// metabolism/death -> reap -> reproduce.
static void model_step(Model *m) {
  field_grow(m->field);                                   // Rule G
  // Rule M (move + harvest): shuffle a scratch copy in model rng, then activate each living agent.
  std::vector<DgaAgent *> order = m->pop;
  ba_shuffle(order, m->model_rng);
  for (DgaAgent *a : order) if (a->alive) a->alive = dga_move_step(a, m->bounded);
  market_run(m);                                          // Rule T
  model_herd(m);                                          // crossover = herding
  for (DgaAgent *a : m->pop) if (a->alive) reservation_check(a);   // no-op (gamma is GA-determined; kept for step-order parity)
  for (DgaAgent *a : m->pop) if (a->alive) pay_metabolism(a);
  model_reap(m);                                          // remove the starved FIRST
  model_reproduce(m);                                     // then births into freed cells
  m->ticks += 1;
}

static void model_free(Model *m) {
  for (DgaAgent *a : m->pop) { rng_free(a->rng); delete a; }
  delete m->grid; delete m->field;
  rng_free(m->model_rng); delete m;
}

// -- telemetry (the 13 DGA metrics, computed live — identical formulas to the Python collectors) --
static double dbl_gini(std::vector<double> &xs) {
  std::size_t n = xs.size();
  if (n == 0) return 0.0;
  for (std::size_t i = 1; i < n; ++i) { double v = xs[i]; std::size_t j = i;
    while (j > 0 && xs[j-1] > v) { xs[j] = xs[j-1]; j--; } xs[j] = v; }
  double total = 0.0; for (std::size_t i = 0; i < n; ++i) total += xs[i];
  if (total == 0.0) return 0.0;
  double cum = 0.0; for (std::size_t i = 0; i < n; ++i) cum += static_cast<double>(i + 1) * xs[i];
  return (2.0 * cum) / (static_cast<double>(n) * total) - static_cast<double>(n + 1) / static_cast<double>(n);
}

// =================================================================================================
// Emit mode — the canonical run -> baseagent-trace/v1. Cells pack sugar*1000 + spice (DA9); the
// agent overlay is [x,y]; all 13 metrics are per-frame scalars (DA1); NO legend (DA2). Non-finite
// scalars serialize as JSON null (baseagent::json_num).
// =================================================================================================
static void emit_frame(Model *m, Trace &tr, int t) {
  TraceFrame f; f.t = t;
  int w = m->field->w, h = m->field->h;
  for (int y = 0; y < h; ++y)
    for (int x = 0; x < w; ++x) {
      int idx = y * w + x, s = m->field->val_s[idx], p = m->field->val_t[idx];
      if (s + p > 0) f.cells.push_back(TraceCell{ x, y, static_cast<double>(s * 1000 + p) });  // spice < 1000
    }
  for (DgaAgent *a : m->pop) f.agents.push_back({ a->x, a->y });

  std::size_t pop = m->pop.size();
  std::vector<double> wealth; wealth.reserve(pop);
  double sum_theta = 0, sum_r = 0, sum_gamma_basic = 0, y_total = 0;
  long n_basic = 0, n_herder = 0;
  for (std::size_t i = 0; i < pop; ++i) {
    DgaAgent *a = m->pop[i];
    double wl = static_cast<double>(a->good_sugar) + a->good_spice;
    wealth.push_back(wl);
    sum_theta += a->theta; sum_r += a->mut_rate; y_total += wl;
    if (a->breed == BREED_BASIC) { n_basic++; sum_gamma_basic += a->gamma; }
    if (a->herder) n_herder++;
  }
  double gini_wealth = dbl_gini(wealth);
  double tfp = pop ? y_total / pop : 0.0;
  double mean_r = pop ? sum_r / pop : 0.0;
  double mean_theta = pop ? sum_theta / pop : 0.0;
  double basic_share = pop ? static_cast<double>(n_basic) / pop : 0.0;
  double mean_gamma = n_basic ? sum_gamma_basic / n_basic : 0.0;
  double herder_share = pop ? static_cast<double>(n_herder) / pop : 0.0;

  // order mirrors make_samples.make_dga's scalar dict
  f.scalars.push_back({ "population", static_cast<double>(pop) });
  f.scalars.push_back({ "average_price", m->mkt.period_price });   // NaN before/without a trade -> null
  f.scalars.push_back({ "gini_wealth", gini_wealth });
  f.scalars.push_back({ "tfp", tfp });
  f.scalars.push_back({ "capital", static_cast<double>(pop) });    // GA-framing alias of population
  f.scalars.push_back({ "mean_r", mean_r });
  f.scalars.push_back({ "mean_theta", mean_theta });
  f.scalars.push_back({ "births", static_cast<double>(m->births) });
  f.scalars.push_back({ "basic_share", basic_share });
  f.scalars.push_back({ "mean_gamma", mean_gamma });
  f.scalars.push_back({ "herder_share", herder_share });
  f.scalars.push_back({ "exchanges", static_cast<double>(m->mkt.prices.size()) });   // units settled this tick
  f.scalars.push_back({ "price_dispersion", mkt_price_dispersion(m->mkt) });          // NaN -> null
  tr.add_frame(std::move(f));
}

static int run_emit(const std::string &out_path, bool split, bool basic) {
  const int N = split ? 2000 : 250, W = 50, H = 50, STEPS = 100;   // --split uses a large start (supply chain)
  const std::uint64_t SEED = 42;
  // --split: supply-chain split map. --basic: breeds="basic" (all-Basic breed instead of the evolve
  // default). Both are opt-in and combinable; neither flag leaves the canonical (evolve, peaks) run
  // unchanged (split_landscape=false, basic=false => byte-identical trajectory + metrics).
  Model *m = model_new(N, W, H, 1, /*vision*/6, /*metab*/4, /*spice_metab*/4,
                       /*sugar*/5, 25, /*spice*/5, 25, /*crossover*/0.5, SEED,
                       /*split_landscape*/split, /*basic*/basic);
  Trace tr("dga");
  tr.set_seed(static_cast<std::int64_t>(SEED));
  tr.set_grid(W, H);
  tr.set_cell_kind("scalar");    // two-good packed value; DGA render computes its own ramp

  emit_frame(m, tr, 0);
  for (int t = 1; t <= STEPS; ++t) { model_step(m); emit_frame(m, tr, t); }

  bool okw = tr.write(out_path);
  std::printf("== DGA (C++)%s%s ==\n", split ? " [--split]" : "", basic ? " [--basic: breeds=basic]" : "");
  std::printf("grid=%dx%d start=%d final=%zu births=%ld steps=%d\n",
              W, H, N, m->pop.size(), m->births, STEPS);
  std::printf("trace: %s (%s)\n", out_path.c_str(), okw ? "written" : "WRITE FAILED");
  model_free(m);
  return okw ? 0 : 1;
}

// =================================================================================================
// --selftest — deterministic primitives (RNG-free, FIXED inputs) as JSON. Mirrors ports/c/dga.c
// exactly (same printf formatting) so viz/check_dga_native.mjs asserts identical values.
// =================================================================================================
struct LocalSink { double *a; int *n; };
static void sink_local(void *ctx, double p) {
  LocalSink *s = static_cast<LocalSink *>(ctx); s->a[(*s->n)++] = p;
}
static DgaAgent mkopt(int ms, int mt, long sugar, double spice) {
  DgaAgent a; std::memset(&a, 0, sizeof a);
  a.breed = BREED_OPTIMIZER; a.m_sugar = ms; a.m_spice = mt;
  a.good_sugar = sugar; a.good_spice = spice; a.gamma = 1.0; return a;
}
static DgaAgent mkbasic(long sugar, double spice, double gamma) {
  DgaAgent a; std::memset(&a, 0, sizeof a);
  a.breed = BREED_BASIC; a.m_sugar = 1; a.m_spice = 1;
  a.good_sugar = sugar; a.good_spice = spice; a.gamma = gamma; return a;
}
static void pr(const char *k, double v) { std::printf("  \"%s\": %.17g", k, v); }

static int run_selftest() {
  std::printf("{\n");

  // 1 cobb_douglas_welfare(10,5,2,3)
  pr("welfare_10_5_2_3", cobb_douglas_welfare(10, 5, 2, 3)); std::printf(",\n");

  // 2 mrs / reservation_mrs (ms=2, mt=3, sugar=10, spice=5)
  DgaAgent mo = mkopt(2, 3, 10, 5);
  pr("mrs_10_5_2_3", agent_mrs(&mo)); std::printf(",\n");
  pr("reservation_mrs_10_5_2_3", reservation_mrs(&mo)); std::printf(",\n");

  // 3 Optimizer SYMMETRIC settlement
  {
    DgaAgent A = mkopt(1,1,2,20), B = mkopt(1,1,20,2);
    double px[64]; int npx = 0; LocalSink sc{ px, &npx };
    bool did = trade_pair(&A, &B, 50, sink_local, &sc);
    double s = 0; for (int i = 0; i < npx; ++i) s += std::log(px[i]);
    double gmean = std::exp(s / npx);
    std::printf("  \"sym\": {\"did\": %s, \"units\": %d, \"gmean\": %.17g, "
                "\"a_sugar\": %ld, \"a_spice\": %.17g, \"b_sugar\": %ld, \"b_spice\": %.17g},\n",
                did ? "true" : "false", npx, gmean, A.good_sugar, A.good_spice, B.good_sugar, B.good_spice);
  }
  // 4 Optimizer ASYMMETRIC first unit (max_units = 1)
  {
    DgaAgent A = mkopt(1,2,3,30), B = mkopt(2,1,25,4);
    double px[8]; int npx = 0; LocalSink sc{ px, &npx };
    bool did = trade_pair(&A, &B, 1, sink_local, &sc);
    std::printf("  \"asy\": {\"did\": %s, \"price0\": %.17g, "
                "\"a_sugar\": %ld, \"a_spice\": %.17g, \"b_sugar\": %ld, \"b_spice\": %.17g},\n",
                did ? "true" : "false", npx ? px[0] : NAN, A.good_sugar, A.good_spice, B.good_sugar, B.good_spice);
  }
  // 5 BASIC settlement (holdings-sensitive (spice/sugar)/gamma reservation + would_cross_target; result unchanged)
  {
    DgaAgent A = mkbasic(5, 20, 0.5), B = mkbasic(20, 5, 2.0);
    double px[64]; int npx = 0; LocalSink sc{ px, &npx };
    bool did = trade_pair(&A, &B, 50, sink_local, &sc);
    std::printf("  \"basic\": {\"did\": %s, \"units\": %d, "
                "\"a_sugar\": %ld, \"a_spice\": %.17g, \"b_sugar\": %ld, \"b_spice\": %.17g},\n",
                did ? "true" : "false", npx, A.good_sugar, A.good_spice, B.good_sugar, B.good_spice);
  }
  // 6 reservation_check NO-OP (gamma GA-determined; gamma_after == gamma_before == 1.0)
  {
    DgaAgent b = mkbasic(10, 20, 1.0);
    b.delta = 0.5; b.init_sugar = 10; b.init_spice = 8;
    double before = b.gamma; reservation_check(&b);
    std::printf("  \"reservation_check\": {\"gamma_before\": %.17g, \"gamma_after\": %.17g},\n", before, b.gamma);
  }
  // 7 reproduction gift-split (theta=2, init={10,8}, good={25,20}) — RNG-free split + debit
  {
    double theta = 2.0, init_s = 10, init_t = 8;
    long good_s = 25; double good_t = 20;
    double crit_s = theta * init_s, crit_t = theta * init_t;
    long gift_s = static_cast<long>(crit_s / 2.0);          // int() truncation
    double gift_t = crit_t / 2.0;
    long parent_s = good_s - gift_s; double parent_t = good_t - gift_t;
    std::printf("  \"reproduction\": {\"crit_sugar\": %.17g, \"crit_spice\": %.17g, "
                "\"gift_sugar\": %ld, \"gift_spice\": %.17g, \"parent_sugar\": %ld, \"parent_spice\": %.17g, "
                "\"child_sugar\": %ld, \"child_spice\": %.17g},\n",
                crit_s, crit_t, gift_s, gift_t, parent_s, parent_t, gift_s, gift_t);
  }
  // 8 mutual-benefit refuse: Optimizer buyer out of sugar (mrs=inf) => price=inf => vs<price<vb fails
  {
    DgaAgent A = mkopt(1,1,0,20), B = mkopt(1,1,20,2);
    double px[64]; int npx = 0; LocalSink sc{ px, &npx };
    bool did = trade_pair(&A, &B, 50, sink_local, &sc);
    std::printf("  \"refuse\": {\"did\": %s, \"units\": %d, "
                "\"a_sugar\": %ld, \"a_spice\": %.17g, \"b_sugar\": %ld, \"b_spice\": %.17g}\n",
                did ? "true" : "false", npx, A.good_sugar, A.good_spice, B.good_sugar, B.good_spice);
  }
  std::printf("}\n");
  return 0;
}

// =================================================================================================
// --stream — live NDJSON execution mode (feeds the viz "live native" tier). One frame per tick; each
// frame re-emits the SAME 13 metrics + cell packing as emit_frame (the trace path), plus dt_us = the
// model step's own microseconds. Non-finite scalars (e.g. average_price before a trade) serialize as
// JSON null via json_num. Additive — model_new/model_step/emit_frame are untouched.
// =================================================================================================
static void stream_frame(Model *m, int t, long long dt) {
  std::string line = "{\"kind\":\"frame\",\"t\":" + std::to_string(t) +
                     ",\"dt_us\":" + std::to_string(dt) + ",\"cells\":[";
  int w = m->field->w, h = m->field->h;
  bool first = true;
  for (int y = 0; y < h; ++y)
    for (int x = 0; x < w; ++x) {
      int idx = y * w + x, s = m->field->val_s[idx], p = m->field->val_t[idx];
      if (s + p > 0) {  // spice < 1000 => packed sugar*1000+spice
        if (!first) line += ",";
        first = false;
        line += "[" + std::to_string(x) + "," + std::to_string(y) + "," +
                std::to_string(s * 1000 + p) + "]";
      }
    }
  line += "],\"agents\":[";
  first = true;
  for (DgaAgent *a : m->pop) {
    if (!first) line += ",";
    first = false;
    line += "[" + std::to_string(a->x) + "," + std::to_string(a->y) + "]";
  }

  // the 13 DGA metrics — identical computation to emit_frame (re-emit the same numbers).
  std::size_t pop = m->pop.size();
  std::vector<double> wealth; wealth.reserve(pop);
  double sum_theta = 0, sum_r = 0, sum_gamma_basic = 0, y_total = 0;
  long n_basic = 0, n_herder = 0;
  for (std::size_t i = 0; i < pop; ++i) {
    DgaAgent *a = m->pop[i];
    double wl = static_cast<double>(a->good_sugar) + a->good_spice;
    wealth.push_back(wl);
    sum_theta += a->theta; sum_r += a->mut_rate; y_total += wl;
    if (a->breed == BREED_BASIC) { n_basic++; sum_gamma_basic += a->gamma; }
    if (a->herder) n_herder++;
  }
  double gini_wealth = dbl_gini(wealth);
  double tfp = pop ? y_total / pop : 0.0;
  double mean_r = pop ? sum_r / pop : 0.0;
  double mean_theta = pop ? sum_theta / pop : 0.0;
  double basic_share = pop ? static_cast<double>(n_basic) / pop : 0.0;
  double mean_gamma = n_basic ? sum_gamma_basic / n_basic : 0.0;
  double herder_share = pop ? static_cast<double>(n_herder) / pop : 0.0;

  line += "],\"scalars\":{\"population\":" + std::to_string(pop) +
          ",\"average_price\":" + json_num(m->mkt.period_price) +   // NaN => null
          ",\"gini_wealth\":" + json_num(gini_wealth) +
          ",\"tfp\":" + json_num(tfp) +
          ",\"capital\":" + std::to_string(pop) +
          ",\"mean_r\":" + json_num(mean_r) +
          ",\"mean_theta\":" + json_num(mean_theta) +
          ",\"births\":" + std::to_string(m->births) +
          ",\"basic_share\":" + json_num(basic_share) +
          ",\"mean_gamma\":" + json_num(mean_gamma) +
          ",\"herder_share\":" + json_num(herder_share) +
          ",\"exchanges\":" + std::to_string(m->mkt.prices.size()) +
          ",\"price_dispersion\":" + json_num(mkt_price_dispersion(m->mkt)) + "}}";
  stream_emit(line);
}

static int run_stream(int argc, char **argv) {
  std::uint64_t seed = 42;
  int steps = 100;   // Python run_dga default (a.steps or 100)
  int n = -1;        // resolved from --split below when unset
  double crossover = 0.5;
  bool split = false, basic = false, evolve = false;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--split") split = true;
    else if (a == "--basic") basic = true;
    else if (a == "--evolve-breed") evolve = true;
    else if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) steps = std::atoi(argv[++i]);
    else if (a == "--n" && i + 1 < argc) n = std::atoi(argv[++i]);
    else if (a == "--crossover" && i + 1 < argc) crossover = std::atof(argv[++i]);
    else if (a == "--basic-frac" && i + 1 < argc) ++i;  // accepted; no C++ scalar-frac equivalent
    // any other token (incl. --stream, unknown flags) is ignored
  }
  // Breed: evolve (GA-determined) is the default, matching the C++ emit run; --evolve-breed forces it;
  // --basic selects the all-Basic breed. (Python's run_dga defaults to breeds="basic"; the native
  // binary instead mirrors its own emit default so the live tier matches the trace it is compared to.)
  bool use_basic = basic && !evolve;
  int N = (n > 0) ? n : (split ? 2000 : 250);

  Model *m = model_new(N, 50, 50, 1, /*vision*/6, /*metab*/4, /*spice_metab*/4,
                       /*sugar*/5, 25, /*spice*/5, 25, crossover, seed,
                       /*split_landscape*/split, /*basic*/use_basic);
  stream_emit("{\"kind\":\"meta\",\"model\":\"dga\",\"grid\":{\"width\":50,\"height\":50},"
              "\"cell_kind\":\"scalar\",\"legend\":{\"max\":[\"sugar+spice\",\"4\"]}}");
  long long total = 0;
  stream_frame(m, 0, 0);
  int last = 0;
  for (int t = 1; t <= steps; ++t) {
    long long t0 = stream_now_us();
    model_step(m);
    long long dt = stream_now_us() - t0;
    total += dt;
    last = t;
    stream_frame(m, t, dt);
    if (m->pop.empty()) break;   // stop_on_empty (mirrors Python run_dga)
  }
  stream_emit("{\"kind\":\"done\",\"ticks\":" + std::to_string(last) +
              ",\"total_us\":" + std::to_string(total) + "}");
  model_free(m);
  return 0;
}

// AUGMENTED mode: mirrors run_stream but SILENT — only "ASK <n>" (movement seam; trade stays rule) + one
// final "END population=.." line.
static int run_augmented(int argc, char **argv) {
  std::uint64_t seed = 42; int steps = 100; int n = -1; double crossover = 0.5;
  bool split = false, basic = false, evolve = false;
  for (int i = 1; i < argc; ++i) {
    std::string a = argv[i];
    if (a == "--split") split = true;
    else if (a == "--basic") basic = true;
    else if (a == "--evolve-breed") evolve = true;
    else if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    else if (a == "--steps" && i + 1 < argc) steps = std::atoi(argv[++i]);
    else if (a == "--n" && i + 1 < argc) n = std::atoi(argv[++i]);
    else if (a == "--crossover" && i + 1 < argc) crossover = std::atof(argv[++i]);
  }
  bool use_basic = basic && !evolve;
  int N = (n > 0) ? n : (split ? 2000 : 250);
  ba_augmented::set(true);
  Model *m = model_new(N, 50, 50, 1, 6, 4, 4, 5, 25, 5, 25, crossover, seed, split, use_basic);
  for (int t = 1; t <= steps; ++t) { model_step(m); if (m->pop.empty()) break; }
  std::printf("END population=%zu\n", m->pop.size());
  std::fflush(stdout);
  model_free(m);
  return 0;
}

// =================================================================================================
int main(int argc, char **argv) {
  if (argc >= 2 && std::strcmp(argv[1], "--selftest") == 0) return run_selftest();
  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--augmented") == 0) return run_augmented(argc, argv);
    if (std::strcmp(argv[i], "--stream") == 0) return run_stream(argc, argv);
  }
  // OPT-IN flags, order-independent: `--split` (supply-chain map) and `--basic` (breeds="basic",
  // all-Basic breed instead of the evolve default). Both combinable. The FIRST non-flag argv is an
  // explicit output path. With NEITHER flag the canonical run (evolve, peaks) is byte-identical to
  // before; --basic never touches the evolve draw path (it is gated by breed_evolve, ?: short-circuits).
  bool split = false, basic = false;
  std::string out;
  bool have_out = false;
  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--split") == 0) split = true;
    else if (std::strcmp(argv[i], "--basic") == 0) basic = true;
    else if (!have_out) { out = argv[i]; have_out = true; }
  }
  if (!have_out) {
    out = std::string("viz/samples/cpp-dga") + (split ? "-split" : "") + (basic ? "-basic" : "")
        + ".trace.json";
  }
  return run_emit(out, split, basic);
}
