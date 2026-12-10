/* dga.c — the two-good Sugarscape-with-exchange DISTRIBUTED GENETIC ALGORITHM (DGA) on the baseAgent
 * C core. The systems-language REFERENCE port of the two-good tier in models/sugarscape_agents.py +
 * models/sugarscape.py (Epstein & Axtell 1996 ch.4 "Sugar and Spice"; Johnson, Caton, Miljkovic &
 * Rayamajhee, *The Market Algorithm as Distributed Genetic Algorithm*).
 *
 * SOURCE OF RECORD: the economics is VERBATIM from models/sugarscape_agents.py — two-good SugarField,
 * ResourceView (two-good look/harvest), the Cobb-Douglas welfare / MRS Optimizer valuation, the BASIC
 * heuristic breed (holdings-sensitive reservation `(spice/sugar)/gamma`, `would_cross_target` satiation;
 * gamma is GA-DETERMINED — `reservation_check` is a no-op, no within-life update, no clamp; audit §5e/§5i),
 * the model-owned Market (`_trade_pair`: retrade unit-by-unit, geometric-mean price,
 * mutual-benefit gate `vs<price<vb`, per-breed satiation stop), reproduction (`reproduction_criteria`,
 * gift = crit/2 with int() sugar truncation + parent debit, `make_child`), and `apply_crossover`
 * (herding). Orchestration (landscape peaks, step() order, the 13 collectors) is verbatim from
 * models/sugarscape.py (two-good path).
 *
 * CANONICAL CONFIG (plan tmp/by-week/2026-W37/dga-all-languages.plan.md, DA1/DA9): exchange +
 * reproduction + herding, decisions="rule", breeds="evolve". decisions="rule" ⇒ no trade backend ⇒
 * every reservation markup stays 1.0. BREED is GA-DETERMINED (mirrors Python breeds="evolve"):
 * gen-0 is seeded MIXED (~50/50 per-agent Bernoulli), breed FLIPS at each birth at the parent's
 * mutation rate (make_child, breed_mutation ON), and market-exit SELECTION prunes. So both breeds —
 * Basic (holdings gamma) and Optimizer (Cobb-Douglas MRS) — run live; both valuation paths ship.
 *
 * FIDELITY, NOT bit-exactness (DA4): cross-language RNG differs (SplitMix64 here vs Python SHA-512), so
 * an emitted run never numerically matches Python — only its emergent bands do. Fidelity rests on the
 * `--selftest` deterministic primitives (RNG-free, fixed inputs), which viz/check_dga_native.mjs asserts
 * against the real Python modules.
 *
 * POLA / honest ceiling: the Market is model-owned (agents never hold it); each agent reaches the world
 * through a scoped two-good view (own position + vision) + its own rng substream. In C this is
 * discipline, not a runtime boundary (ba_core.h §"honest ceiling").
 *
 * Modes / flags (--split and --basic combine in any order; a lone non-flag arg is the output path):
 *   dga [output_path]        emit the canonical run (n=250, 50x50, seed 42, 100 steps) as
 *                            baseagent-trace/v1 → output_path (default viz/samples/c-dga.trace.json).
 *   dga --split              supply-chain split landscape (n=2000) instead of the two-good peaks.
 *   dga --basic              all-Basic breed (breeds="basic") instead of the default evolve breed
 *                            (breeds="evolve", mixed gen-0 + GA breed-flip). Purely additive/gated:
 *                            the evolve/peaks default draw stream is byte-identical with or without it.
 *   dga --selftest           print the deterministic primitive values as JSON (RNG-free), for the driver.
 * The emit matrix is {peaks,split} x {evolve,basic}; default paths encode the active flags, e.g.
 * viz/samples/c-dga-split-basic.trace.json.
 */
#include "core/ba_core.h"
#include "core/ba_trace.h"
#include "core/ba_augmented.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>

/* ============================================================================================
 * Distributed-GA operator library (VERBATIM from models/sugarscape_genetics.py). `rng.random()` is
 * ba_rng_next (uniform [0,1)); `rng.randint(a,b)` INCLUSIVE is ba_rng_int_in.
 * ============================================================================================ */
static double mutate_continuous(double value, double r, ba_rng *rng) {
    if (r <= 0.0 || value <= 0.0) return value;
    if (ba_rng_next(rng) < r) {
        double phi = (ba_rng_next(rng) < 0.5) ? 1.0 : -1.0;
        value = value * pow(1.0 + r, phi);
    }
    return value;
}
static bool mutate_boolean(bool value, double r, ba_rng *rng) {
    if (r <= 0.0) return value;
    return (ba_rng_next(rng) < r) ? (!value) : value;
}
static double draw_mut_rate(ba_rng *rng) {         /* r = 1/u, u ~ U[2,50] inclusive */
    int u = ba_rng_int_in(rng, 2, 50);
    return 1.0 / (double)u;
}
#define THETA_MIN 1.25
#define THETA_MAX 5.0
static double draw_theta(ba_rng *rng) {            /* ln theta ~ U(ln 5/4, ln 5) */
    return exp(ba_rng_next(rng) * (log(THETA_MAX) - log(THETA_MIN)) + log(THETA_MIN));
}
static double draw_gamma(ba_rng *rng) {            /* ln gamma ~ U(ln 0.5, ln 2) */
    return exp(ba_rng_next(rng) * (log(2.0) - log(0.5)) + log(0.5));
}
static double draw_delta(ba_rng *rng) {            /* ln delta ~ U(ln 0.5, ln 2) */
    return exp(ba_rng_next(rng) * (log(2.0) - log(0.5)) + log(0.5));
}
static double inherit_theta(double parent_theta, double child_r, ba_rng *rng) {
    return mutate_continuous(parent_theta, child_r, rng);
}

/* ============================================================================================
 * Model-owned world: an occupancy grid (agent pointers) + a two-good resource field.
 * ============================================================================================ */
typedef struct DgaAgent DgaAgent;

typedef struct { int w, h; DgaAgent **occ; } Grid;                /* occ[y*w+x] */
typedef struct { int w, h, growback;
    int *cap_s, *val_s, *cap_t, *val_t; } Field;                 /* sugar (s) + spice (t), ints */

static inline int wrap(int v, int m) { v %= m; return v < 0 ? v + m : v; }

static Grid *grid_new(int w, int h) {
    Grid *g = malloc(sizeof(*g)); g->w = w; g->h = h;
    g->occ = calloc((size_t)w * h, sizeof(DgaAgent *)); return g;
}
static Field *field_new(int w, int h, int growback) {
    Field *f = malloc(sizeof(*f)); f->w = w; f->h = h; f->growback = growback;
    size_t n = (size_t)w * h;
    f->cap_s = calloc(n, sizeof(int)); f->val_s = calloc(n, sizeof(int));
    f->cap_t = calloc(n, sizeof(int)); f->val_t = calloc(n, sizeof(int));
    return f;
}
static void field_grow(Field *f) {               /* Rule G — both goods regrow toward capacity */
    size_t n = (size_t)f->w * f->h; int gb = f->growback;
    for (size_t i = 0; i < n; ++i) {
        if (f->val_s[i] < f->cap_s[i]) { f->val_s[i] += gb; if (f->val_s[i] > f->cap_s[i]) f->val_s[i] = f->cap_s[i]; }
        if (f->val_t[i] < f->cap_t[i]) { f->val_t[i] += gb; if (f->val_t[i] > f->cap_t[i]) f->val_t[i] = f->cap_t[i]; }
    }
}

/* ============================================================================================
 * The agent. Sugar is an integer stock; spice is a float stock (trade prices are irrational).
 * `breed` selects the active valuation (Optimizer MRS vs Basic gamma), mirroring the one-genome,
 * breed-is-a-Boolean design of sugarscape_agents.py.
 * ============================================================================================ */
typedef enum { BREED_OPTIMIZER, BREED_BASIC } Breed;

struct DgaAgent {
    ba_agent base;
    Breed breed;
    int vision;
    int m_sugar, m_spice;          /* metabolism per good (metabolism2) */
    long good_sugar;               /* good["sugar"] — integer */
    double good_spice;             /* good["spice"] — float */
    int x, y;
    /* distributed-GA genome */
    double theta, mut_rate, gamma, delta;
    double init_sugar, init_spice; /* init_endow (frozen ε per good) */
    long n_children;
    /* herding / crossover */
    bool herder;
    int herd_metric;               /* 0 = wealth, 1 = children */
    bool has_best;                 /* best_partner snapshot present? */
    uint64_t best_aid; double best_fitness;
    double bp_theta, bp_gamma, bp_delta, bp_mut_rate; bool bp_herder; int bp_herd_metric;
    /* scoped-view backing refs + private rng (POLA: used only for own site/vision + own draws) */
    Grid *grid; Field *field; ba_rng *rng;
    bool traded;                   /* per-tick market flag (mirrors Python's traded set) */
    bool bounded;                  /* true ⇒ non-toroidal (split map): out-of-bounds neighbours SKIPPED */
};

/* -- valuation (computed from OWN state only) ------------------------------------------------- */
static double cobb_douglas_welfare(double sugar, double spice, int m_sugar, int m_spice) {
    int mt = m_sugar + m_spice;
    double ws = m_sugar ? (sugar / m_sugar) : sugar;
    double wt = m_spice ? (spice / m_spice) : spice;
    if (ws <= 0.0 || wt <= 0.0) return 0.0;
    return pow(ws, (double)m_sugar / mt) * pow(wt, (double)m_spice / mt);
}
static double agent_mrs(const DgaAgent *a) {
    if (a->good_sugar <= 0) return INFINITY;       /* out of sugar — maximal willingness to buy */
    if (a->good_spice <= 0.0) return 1e-9;         /* out of spice — effectively a seller */
    return (a->good_spice / (double)a->m_spice) / ((double)a->good_sugar / (double)a->m_sugar);
}
static double reservation_mrs(const DgaAgent *a) { /* markup fixed at 1.0 (decisions="rule") */
    double base = agent_mrs(a);
    if (!isfinite(base)) return base;
    double v = base * 1.0;
    return v > 1e-6 ? v : 1e-6;
}
/* DIRECTION indicator: reservation price for sugar in spice (higher ⇒ more eager to buy sugar). */
static double sugar_reservation(const DgaAgent *a) {
    if (a->breed == BREED_BASIC) {
        /* Holdings-sensitive (spice/sugar)/gamma so trades self-limit at the target — fixes the
         * Basic retrade whipsaw. See Projects/DistributedGeneticAlgorithms/
         * 05-reservation-controller-reconciliation-audit.md §5e. */
        if (a->good_sugar <= 0) return INFINITY;   /* out of sugar — maximal willingness to buy */
        if (a->good_spice <= 0.0) return 1e-6;     /* out of spice — nothing to pay */
        double g = a->gamma > 0.0 ? a->gamma : 1e-6;
        return (a->good_spice / (double)a->good_sugar) / g;
    }
    return reservation_mrs(a);
}
/* Per-breed satiation STOP. Optimizer: none (false). Basic: refuse a unit crossing its gamma. */
static bool would_cross_target(const DgaAgent *a, double after_sugar, double after_spice) {
    if (a->breed != BREED_BASIC) return false;
    if (after_sugar <= 0.0 || after_spice <= 0.0) return true;   /* undefined post-trade ratio */
    if (a->good_sugar <= 0) return false;                        /* was zero (ratio ≫ gamma) → helps */
    double before = a->good_spice / (double)a->good_sugar;
    double after = after_spice / after_sugar;
    return (before - a->gamma) * (after - a->gamma) < 0.0;
}
static double herd_fitness(const DgaAgent *a) {
    if (a->herd_metric == 1) return (double)a->n_children;
    return (double)a->good_sugar + a->good_spice;
}

/* ============================================================================================
 * Scoped two-good view helpers — see sugar+spice within vision, move+harvest from own site.
 * ============================================================================================ */
typedef struct { int x, y, sugar, spice, dist; } Cand;

static int view_look(const DgaAgent *a, Cand *out, int max) {
    int n = 0, cx = a->x, cy = a->y;
    const Grid *g = a->grid; const Field *f = a->field;
    int idx = cy * f->w + cx;
    out[n++] = (Cand){ cx, cy, f->val_s[idx], f->val_t[idx], 0 };
    static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
    for (int d = 1; d <= a->vision && n < max; ++d)
        for (int k = 0; k < 4 && n < max; ++k) {
            int nx, ny;
            if (a->bounded) {                                    /* split: non-toroidal — skip, don't wrap */
                int rx = cx + dirs[k][0] * d, ry = cy + dirs[k][1] * d;
                if (rx < 0 || rx >= g->w || ry < 0 || ry >= g->h) continue;  /* out of bounds → no candidate */
                nx = rx; ny = ry;
            } else {
                nx = wrap(cx + dirs[k][0] * d, g->w); ny = wrap(cy + dirs[k][1] * d, g->h);
            }
            if (nx == cx && ny == cy) continue;
            if (g->occ[ny * g->w + nx] != NULL) continue;        /* occupied sites excluded */
            int j = ny * f->w + nx;
            out[n++] = (Cand){ nx, ny, f->val_s[j], f->val_t[j], d };
        }
    return n;
}
/* ---- Reach bound (since 1.1, ABM audit KF-01; mirrors ResourceView/SugarView.move_to in Python) ----
 * view_move returns a refusal code (the C port's refusal API):
 *     BA_REACH_OK          0   accepted (including "stay": the current cell)
 *     BA_REACH_FAR        -1   not on a N/S/E/W ray within the agent's vision
 *     BA_REACH_OCCUPIED   -2   target cell holds another agent
 *     BA_REACH_MALFORMED  -3   off grid or malformed (NULL agent/grid, degenerate grid)
 * On the toroidal peaks map coordinates are wrapped with ((v % n) + n) % n and distance is the wrapped
 * offset; on the bounded --split map an off-grid cell is refused (-3), never wrapped, and distance is the
 * plain offset. Either way the bounds check precedes any array index (CWE-787), and on every refusal
 * NOTHING is changed. The accepted set is exactly view_look's candidate set.
 * Scope of the claim: an API CONTRACT, not confinement — in C a DgaAgent holds the whole grid pointer
 * itself (discipline, ba_core.h "honest ceiling"); the runtime backstop is Layer C (process/Wasm isolation). */
#define BA_REACH_OK         0
#define BA_REACH_FAR       -1
#define BA_REACH_OCCUPIED  -2
#define BA_REACH_MALFORMED -3

static inline int wrap_coord(int v, int n) { return ((v % n) + n) % n; }   /* no overflow for any int v */
static inline int torus_off(int a, int b, int n) { int d = a > b ? a - b : b - a; return d < n - d ? d : n - d; }

static int view_move(DgaAgent *a, int nx, int ny) {
    if (a == NULL || a->grid == NULL || a->grid->w <= 0 || a->grid->h <= 0) return BA_REACH_MALFORMED;
    Grid *g = a->grid;
    int x, y, dx, dy;
    if (a->bounded) {                                            /* split: non-toroidal — refuse, don't wrap */
        if (nx < 0 || nx >= g->w || ny < 0 || ny >= g->h) return BA_REACH_MALFORMED;
        x = nx; y = ny;
        dx = x > a->x ? x - a->x : a->x - x; dy = y > a->y ? y - a->y : a->y - y;
    } else {
        x = wrap_coord(nx, g->w); y = wrap_coord(ny, g->h);
        dx = torus_off(a->x, x, g->w); dy = torus_off(a->y, y, g->h);
    }
    if (x == a->x && y == a->y) return BA_REACH_OK;                          /* staying put */
    if (!((dy == 0 && dx <= a->vision) || (dx == 0 && dy <= a->vision))) return BA_REACH_FAR;
    if (g->occ[y * g->w + x] != NULL) return BA_REACH_OCCUPIED;
    g->occ[a->y * g->w + a->x] = NULL;
    a->x = x; a->y = y;
    g->occ[y * g->w + x] = a;
    return BA_REACH_OK;
}
static void view_harvest_both(DgaAgent *a) {
    Field *f = a->field; int idx = a->y * f->w + a->x;
    a->good_sugar += f->val_s[idx]; f->val_s[idx] = 0;
    a->good_spice += f->val_t[idx]; f->val_t[idx] = 0;
}

/* ============================================================================================
 * Movement — the welfare/gamma-weighted generalization of Rule M, then harvest. NO metabolism here
 * (the model applies the market phase and metabolism/death after — agents may trade to survive).
 * Returns still-alive: always true (movement never kills; death is the model's metabolism phase).
 * ============================================================================================ */
static bool dga_move_step(ba_agent *self) {
    DgaAgent *a = (DgaAgent *)self;
    Cand cand[64];
    int n = view_look(a, cand, 64);
    /* score each candidate; Optimizer by Cobb-Douglas prospective welfare, Basic by a gamma-weighted
     * CES (rho=0.6, elasticity 2.5) that is deficiency-seeking — pulls a satiated agent back toward
     * the divide instead of plowing to the patch margin; deliberately replaces linear Eq. 8.
     * Ties → nearest → the agent's own seeded rng. */
    double scored[64]; int i;
    if (a->breed == BREED_BASIC) {
        double g = a->gamma > 0.0 ? a->gamma : 1e-6;
        double aw = 1.0 / (1.0 + g), bw = g / (1.0 + g), rho = 0.6;   /* CES, sigma=2.5 */
        for (i = 0; i < n; ++i) {
            double x = (double)(a->good_sugar + cand[i].sugar);
            double y = (double)(a->good_spice + cand[i].spice);
            scored[i] = pow(aw * pow(x, rho) + bw * pow(y, rho), 1.0 / rho);
        }
    } else {
        for (i = 0; i < n; ++i)
            scored[i] = cobb_douglas_welfare((double)a->good_sugar + cand[i].sugar,
                                             a->good_spice + cand[i].spice, a->m_sugar, a->m_spice);
    }
    double best = scored[0];
    for (i = 1; i < n; ++i) if (scored[i] > best) best = scored[i];
    int min_dist = 1 << 30;
    for (i = 0; i < n; ++i) if (scored[i] == best && cand[i].dist < min_dist) min_dist = cand[i].dist;
    int win[64], nw = 0;
    for (i = 0; i < n; ++i) if (scored[i] == best && cand[i].dist == min_dist) win[nw++] = i;
    /* PARITY: the rule's pick is the argmax-then-nearest-then-rng winner (an index into cand[0..n)); draw
     * it exactly as before, then let the augmented seam OVERRIDE the choice over ALL n visible candidates
     * (fail-closed to the rule when the host is absent). */
    int rule_idx = win[nw == 1 ? 0 : (int)ba_rng_int_below(a->rng, (uint32_t)nw)];
    /* NODE-UP: emit each option's sugar/spice/distance so the host builds python's described-index prompt. */
    int feats[64 * 3];
    for (i = 0; i < n; ++i) { feats[i * 3] = cand[i].sugar; feats[i * 3 + 1] = cand[i].spice; feats[i * 3 + 2] = cand[i].dist; }
    Cand pick = cand[ba_augmented_pick_desc(n, rule_idx, "dgadesc", feats, 3)];
    /* a candidate cell: always BA_REACH_OK; a refusal would leave the agent in place (then it harvests there) */
    if (pick.x != a->x || pick.y != a->y) (void)view_move(a, pick.x, pick.y);
    view_harvest_both(a);
    return true;
}

/* -- reservation_check is a NO-OP (gamma is GA-determined; audit §5i) ------------------------------ */
static void reservation_check(DgaAgent *a) {
    /* NO-OP: gamma is DETERMINED BY THE GA (heritable/mutable/herded/selected), no hand-coded
     * within-life update, no clamp (audit §5i). Kept as a function (with its call site in the
     * step loop) so the step order is unchanged. */
    (void)a;
}

/* -- metabolism / death (SINGLE FIXED LEONTIEF survival rule; mirrors TwoGoodSugarAgent.pay_metabolism)
 * Die if EITHER good depletes: the two goods are strict survival complements (Leontief), and there is
 * NO subsistence tolerance. There is no per-agent survival GA — the rule is unconditional. ---------- */
static void pay_metabolism(DgaAgent *a) {
    a->good_sugar -= a->m_sugar;
    a->good_spice -= a->m_spice;
    bool starved = (a->good_sugar < 0 || a->good_spice < 0.0);
    if (starved) a->base.alive = false;
}

/* ============================================================================================
 * The MODEL's bilateral exchange institution (Market). Model-owned; agents never hold it. Retrade
 * unit-by-unit at the geometric-mean price until reservations cross, the mutual-benefit gate binds,
 * holdings bind, or a breed's satiation stop fires. VERBATIM from Market._trade_pair.
 * ============================================================================================ */
typedef struct { int max_units; double *prices; int n, cap; double period_price; } Market;

/* Population standard deviation of this tick's unit prices (arithmetic mean); NaN when none traded.
 * VERBATIM from sugarscape.py `_price_dispersion`. */
static double mkt_price_dispersion(const Market *m) {
    if (m->n == 0) return NAN;
    double mean = 0.0; for (int i = 0; i < m->n; ++i) mean += m->prices[i];
    mean /= m->n;
    double ss = 0.0; for (int i = 0; i < m->n; ++i) { double d = m->prices[i] - mean; ss += d * d; }
    return sqrt(ss / m->n);
}

static void mkt_push_price(Market *m, double p) {
    if (m->n == m->cap) { m->cap = m->cap ? m->cap * 2 : 256; m->prices = realloc(m->prices, m->cap * sizeof(double)); }
    m->prices[m->n++] = p;
}

/* trade one pair; append each unit price via `sink` (NULL uses the market). Returns whether any unit
 * traded. Shared by the live market and the deterministic self-test (which passes a local sink). */
static bool trade_pair(DgaAgent *a, DgaAgent *b, int max_units, void (*sink)(void *, double), void *sctx) {
    bool did = false;
    for (int u = 0; u < max_units; ++u) {
        double ra = sugar_reservation(a), rb = sugar_reservation(b);
        if (!(ra > rb || rb > ra)) break;                        /* equal → no gains */
        DgaAgent *buyer = (ra > rb) ? a : b;
        DgaAgent *seller = (ra > rb) ? b : a;
        double vb = sugar_reservation(buyer), vs = sugar_reservation(seller);
        double price = sqrt(vb * vs);                            /* geometric mean (one scale) */
        if (!(vs < price && price < vb)) break;                  /* mutual-benefit gate */
        if (seller->good_sugar < 1 || buyer->good_spice < price) break;  /* legality */
        if (would_cross_target(buyer, buyer->good_sugar + 1, buyer->good_spice - price)
            || would_cross_target(seller, seller->good_sugar - 1, seller->good_spice + price)) break;
        buyer->good_sugar += 1; buyer->good_spice -= price;
        seller->good_sugar -= 1; seller->good_spice += price;
        sink(sctx, price);
        did = true;
    }
    return did;
}
static void sink_market(void *ctx, double p) { mkt_push_price((Market *)ctx, p); }

/* von-Neumann trade neighbours (living, untraded, not self). */
static int mkt_neighbours(Grid *g, DgaAgent *a, DgaAgent **out) {
    static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
    int n = 0;
    for (int k = 0; k < 4; ++k) {
        int nx, ny;
        if (a->bounded) {                                        /* split: non-toroidal — skip, don't wrap */
            int rx = a->x + dirs[k][0], ry = a->y + dirs[k][1];
            if (rx < 0 || rx >= g->w || ry < 0 || ry >= g->h) continue;
            nx = rx; ny = ry;
        } else {
            nx = wrap(a->x + dirs[k][0], g->w); ny = wrap(a->y + dirs[k][1], g->h);
        }
        DgaAgent *occ = g->occ[ny * g->w + nx];
        if (occ && occ->base.alive && occ != a && !occ->traded) out[n++] = occ;
    }
    return n;
}

/* ============================================================================================
 * Model / authority root.
 * ============================================================================================ */
typedef struct {
    Grid *grid; Field *field; Market mkt;
    DgaAgent **pop; size_t n, cap;    /* growable live population */
    ba_rng *model_rng; uint64_t seed;
    double crossover_rate;
    long births; uint64_t next_aid;
    long ticks;
    bool breed_evolve;   /* true = breeds="evolve" (default, mixed+GA); false = breeds="basic" (--basic, all Basic) */
    bool bounded;        /* true ⇒ split supply-chain map is NON-toroidal (edges not wrapped); false ⇒ toroidal peaks */
} Model;

/* substream namespaces so genome / movement / herd keys never collide (RNG differs from Python;
 * only within-run independence + the key STRUCTURE matter). */
#define GENOME_NS 0x4000000000000000ULL
#define HERD_NS   0x2000000000000000ULL

static void pop_push(Model *m, DgaAgent *a) {
    if (m->n == m->cap) { m->cap = m->cap ? m->cap * 2 : 512; m->pop = realloc(m->pop, m->cap * sizeof(DgaAgent *)); }
    m->pop[m->n++] = a;
}

static void build_two_good_landscape(Model *m, int w, int h) {
    const int rings[4][2] = { {6,4}, {12,3}, {18,2}, {24,1} };
    const int sugar_peaks[2][2] = { { (int)lround(0.70 * w), (int)lround(0.30 * h) },
                                    { (int)lround(0.30 * w), (int)lround(0.70 * h) } };
    const int spice_peaks[2][2] = { { (int)lround(0.30 * w), (int)lround(0.30 * h) },
                                    { (int)lround(0.70 * w), (int)lround(0.70 * h) } };
    for (int x = 0; x < w; ++x)
        for (int y = 0; y < h; ++y) {
            int cs = 0, ct = 0;
            for (int p = 0; p < 2; ++p) {
                double dx = x - sugar_peaks[p][0], dy = y - sugar_peaks[p][1], dd = sqrt(dx*dx + dy*dy);
                for (int r = 0; r < 4; ++r) if (dd <= rings[r][0]) { if (rings[r][1] > cs) cs = rings[r][1]; break; }
            }
            for (int p = 0; p < 2; ++p) {
                double dx = x - spice_peaks[p][0], dy = y - spice_peaks[p][1], dd = sqrt(dx*dx + dy*dy);
                for (int r = 0; r < 4; ++r) if (dd <= rings[r][0]) { if (rings[r][1] > ct) ct = rings[r][1]; break; }
            }
            int idx = y * w + x;
            m->field->cap_s[idx] = cs; m->field->val_s[idx] = cs;   /* sites begin fully grown */
            m->field->cap_t[idx] = ct; m->field->val_t[idx] = ct;
        }
}

/* SUPPLY-CHAIN split map (VERBATIM from SugarscapeModel._build_split_landscape). The field is cut along
 * the SW->NE anti-diagonal (sx+sy==1, bottom-left to top-right in the viewer's y-DOWN frame), but the two
 * mountains sit ON that line — SW quadrant (lround(0.30w), lround(0.70h)) and NE quadrant (lround(0.70w),
 * lround(0.30h)) — so the line runs through the MIDDLE of each, bisecting it: its NW face (sx+sy<1) yields
 * SUGAR, its SE face (sx+sy>=1, INCLUDING the line itself) yields SPICE. Both goods thus sit within a step
 * or two of every hilltop, so an agent on a mountain reaches sugar AND spice locally — no forced long
 * migration, no unnecessary die-offs — yet each patch still yields at most ONE good (supply chain kept).
 * Each patch's cap is the STRONGER of the two mountains (max over both peaks), so both hills feed both
 * goods; the line runs through the peaks, so it is the richest ground (no empty seam), and only the far
 * valleys off the line are empty. Ring bands are the SAME concentric rings as build_two_good_landscape.
 * rng-free / per-patch independent (no draw-order effect); normalized split (sy=(y+0.5)/h, sx=(x+0.5)/w)
 * so it is correct off-square. */
static int split_ring_cap(int x, int y, int px, int py) {
    const int rings[4][2] = { {6,4}, {12,3}, {18,2}, {24,1} };
    double dx = x - px, dy = y - py, dd = sqrt(dx*dx + dy*dy);
    for (int r = 0; r < 4; ++r) if (dd <= rings[r][0]) return rings[r][1];
    return 0;
}
static void build_split_landscape(Model *m, int w, int h) {
    const int sw_px = (int)lround(0.30 * w), sw_py = (int)lround(0.70 * h);   /* SW quadrant, ON the line */
    const int ne_px = (int)lround(0.70 * w), ne_py = (int)lround(0.30 * h);   /* NE quadrant, ON the line */
    for (int x = 0; x < w; ++x)
        for (int y = 0; y < h; ++y) {
            double sy = (y + 0.5) / h, sx = (x + 0.5) / w;
            int a = split_ring_cap(x, y, sw_px, sw_py), b = split_ring_cap(x, y, ne_px, ne_py);
            int r = a > b ? a : b;   /* elevation = stronger mountain (both feed both goods) */
            int cs = 0, ct = 0;
            if (sx + sy < 1.0) cs = r;   /* NW face of the ridge -> sugar, spice 0 */
            else               ct = r;   /* SE face incl. the line -> spice, sugar 0 */
            int idx = y * w + x;
            m->field->cap_s[idx] = cs; m->field->val_s[idx] = cs;   /* sites begin fully grown */
            m->field->cap_t[idx] = ct; m->field->val_t[idx] = ct;
        }
}

static DgaAgent *agent_new(Model *m, uint64_t aid, Breed breed) {
    DgaAgent *a = calloc(1, sizeof(*a));
    a->base.aid = aid; a->base.alive = true; a->base.step = dga_move_step; a->base.endowment = a;
    a->breed = breed; a->grid = m->grid; a->field = m->field;
    a->bounded = m->bounded;   /* split ⇒ non-toroidal neighbourhood (set on the model before agents build) */
    a->rng = ba_rng_substream(m->seed, aid);   /* private movement/child-creation stream (POLA) */
    a->gamma = 1.0; a->herd_metric = 0;
    return a;
}

static Model *model_new(int n, int w, int h, int growback, int vision_max, int metab_max,
                        int spice_metab_max, int sugar_min, int sugar_max, int spice_min,
                        int spice_max, double crossover_rate, uint64_t seed, bool split, bool basic) {
    Model *m = calloc(1, sizeof(*m));
    m->seed = seed; m->model_rng = ba_rng_new(seed);
    m->breed_evolve = !basic;   /* --basic ⇒ all-Basic breed (no per-agent breed draws); default is evolve */
    m->bounded = split;         /* the supply-chain split map is NON-toroidal; the peaks default stays toroidal */
    m->grid = grid_new(w, h); m->field = field_new(w, h, growback);
    m->mkt.max_units = 50; m->mkt.period_price = NAN;
    m->crossover_rate = crossover_rate; m->next_aid = n;
    /* --split: the supply-chain split landscape ONLY (no survival GA). Canonical (split=false) uses the
     * opposed two-good peaks. Survival is the single fixed Leontief rule in both cases. */
    if (split) build_split_landscape(m, w, h);
    else       build_two_good_landscape(m, w, h);

    /* cells = [(x,y) for x in range(w) for y in range(h)]; model_rng.shuffle(cells) */
    size_t ncells = (size_t)w * h;
    int *cells = malloc(ncells * sizeof(int));
    for (size_t i = 0; i < ncells; ++i) cells[i] = (int)i;   /* flat x*h+y */
    for (size_t i = ncells; i > 1; --i) {
        uint32_t j = ba_rng_int_below(m->model_rng, (uint32_t)i);
        int t = cells[i-1]; cells[i-1] = cells[j]; cells[j] = t;
    }

    for (int i = 0; i < n; ++i) {
        int vision  = ba_rng_int_in(m->model_rng, 1, vision_max);
        int m_sugar = ba_rng_int_in(m->model_rng, 1, metab_max);
        int m_spice = ba_rng_int_in(m->model_rng, 1, spice_metab_max);
        int sugar   = ba_rng_int_in(m->model_rng, sugar_min, sugar_max);
        int spice   = ba_rng_int_in(m->model_rng, spice_min, spice_max);
        /* breeds="evolve": _select_basic() = MODEL-rng Bernoulli(0.5) — the mixed gen-0 seed the GA
         * then evolves via breed-flip at reproduction + market-exit selection. Draw ORDER mirrors
         * Python _build_two_good_agents: this draw follows the spice draw, before the genome substream.
         * breeds="basic" (--basic): _select_basic() returns True with NO rng draw ⇒ the ternary
         * short-circuits and the model stream is left untouched relative to the evolve default. */
        bool is_basic = m->breed_evolve ? (ba_rng_next(m->model_rng) < 0.5) : true;
        DgaAgent *a = agent_new(m, (uint64_t)i, is_basic ? BREED_BASIC : BREED_OPTIMIZER);
        a->vision = vision; a->m_sugar = m_sugar; a->m_spice = m_spice;
        a->good_sugar = sugar; a->good_spice = (double)spice;
        a->init_sugar = (double)sugar; a->init_spice = (double)spice;
        /* genome from a DISTINCT ("genome", i) substream (never correlates with movement/model rng).
         * Draw the FULL genome for EVERY agent regardless of breed: an Optimizer carries gamma/delta
         * LATENT so a later flip to Basic inherits accumulated values (breed_mutation ON with evolve). */
        ba_rng *sub = ba_rng_substream(m->seed, GENOME_NS + (uint64_t)i);
        a->theta = draw_theta(sub);
        a->mut_rate = draw_mut_rate(sub);
        a->gamma = draw_gamma(sub);          /* both breeds draw gamma/delta (Optimizer latent) */
        a->delta = draw_delta(sub);
        a->herder = ba_rng_next(sub) < 0.5;                  /* herding=True: initial herder mix */
        a->herd_metric = (ba_rng_next(sub) < 0.5) ? 1 : 0;
        ba_rng_free(sub);
        int cell = cells[i]; a->x = cell / h; a->y = cell % h;    /* inverse of x*h+y */
        m->grid->occ[a->y * w + a->x] = a;
        pop_push(m, a);
    }
    free(cells);
    return m;
}

/* Rule T — one trade phase. Mirrors Market.run: shuffle a copy (model rng), each living agent may
 * trade with one neighbour; period_price = geometric mean of this tick's unit prices (NaN if none). */
static void market_run(Model *m) {
    Market *mk = &m->mkt; mk->n = 0;
    /* alive agents, shuffled */
    DgaAgent **order = malloc(m->n * sizeof(DgaAgent *)); size_t no = 0;
    for (size_t i = 0; i < m->n; ++i) { m->pop[i]->traded = false; if (m->pop[i]->base.alive) order[no++] = m->pop[i]; }
    ba_shuffle((void **)order, no, m->model_rng);
    DgaAgent *partners[4];
    for (size_t i = 0; i < no; ++i) {
        DgaAgent *a = order[i];
        if (!a->base.alive || a->traded) continue;
        int np = mkt_neighbours(m->grid, a, partners);
        if (np == 0) continue;
        DgaAgent *b = (np == 1) ? partners[0] : partners[ba_rng_int_below(m->model_rng, (uint32_t)np)];
        if (trade_pair(a, b, mk->max_units, sink_market, mk)) { a->traded = true; b->traded = true; }
    }
    free(order);
    if (mk->n) {
        double s = 0.0; for (int i = 0; i < mk->n; ++i) s += log(mk->prices[i]);
        mk->period_price = exp(s / mk->n);
    } else mk->period_price = NAN;
}

/* Crossover phase (= herding) — model-mediated (Invariant I). VERBATIM from SugarscapeModel._herd. */
static DgaAgent *find_by_aid(Model *m, uint64_t aid) {
    for (size_t i = 0; i < m->n; ++i) if (m->pop[i]->base.alive && m->pop[i]->base.aid == aid) return m->pop[i];
    return NULL;
}
static void snapshot_best(DgaAgent *h, DgaAgent *src) {
    h->has_best = true; h->best_aid = src->base.aid; h->best_fitness = herd_fitness(src);
    h->bp_theta = src->theta; h->bp_gamma = src->gamma; h->bp_delta = src->delta;
    h->bp_mut_rate = src->mut_rate; h->bp_herder = src->herder; h->bp_herd_metric = src->herd_metric;
}
static void model_herd(Model *m) {
    static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
    for (size_t i = 0; i < m->n; ++i) {
        DgaAgent *h = m->pop[i];
        if (!h->base.alive || !h->herder) continue;
        /* refresh tracked-best from the live agent if it survives; drop it if it died. */
        if (h->has_best) {
            DgaAgent *live = find_by_aid(m, h->best_aid);
            if (live == NULL || live == h) h->has_best = false;
            else snapshot_best(h, live);
        }
        for (int k = 0; k < 4; ++k) {
            int nx, ny;
            if (m->bounded) {                                    /* split: non-toroidal — skip, don't wrap */
                int rx = h->x + dirs[k][0], ry = h->y + dirs[k][1];
                if (rx < 0 || rx >= m->grid->w || ry < 0 || ry >= m->grid->h) continue;
                nx = rx; ny = ry;
            } else {
                nx = wrap(h->x + dirs[k][0], m->grid->w); ny = wrap(h->y + dirs[k][1], m->grid->h);
            }
            DgaAgent *occ = m->grid->occ[ny * m->grid->w + nx];
            if (occ == NULL || occ == h || !occ->base.alive) continue;
            double f = herd_fitness(occ);
            if (!h->has_best || f > h->best_fitness) snapshot_best(h, occ);
        }
        if (h->has_best) {
            uint64_t key = HERD_NS ^ (h->base.aid << 20) ^ (uint64_t)m->ticks;
            ba_rng *rng = ba_rng_substream(m->seed, key);
            /* apply_crossover: Basic keys (theta,gamma,delta,mut_rate,herder,herd_metric), each copied
             * independently with probability crossover_rate. Draw order matches Python's key tuple. */
            double k = m->crossover_rate;
            if (ba_rng_next(rng) < k) h->theta = h->bp_theta;
            if (ba_rng_next(rng) < k) h->gamma = h->bp_gamma;
            if (ba_rng_next(rng) < k) h->delta = h->bp_delta;
            if (ba_rng_next(rng) < k) h->mut_rate = h->bp_mut_rate;
            if (ba_rng_next(rng) < k) h->herder = h->bp_herder;
            if (ba_rng_next(rng) < k) h->herd_metric = h->bp_herd_metric;
            ba_rng_free(rng);
        }
    }
}

static void model_reap(Model *m) {
    size_t k = 0;
    for (size_t i = 0; i < m->n; ++i) {
        DgaAgent *a = m->pop[i];
        if (a->base.alive) m->pop[k++] = a;
        else {
            m->grid->occ[a->y * m->grid->w + a->x] = NULL;
            ba_rng_free(a->rng); free(a);
        }
    }
    m->n = k;
}

/* Distributed-GA reproduction — model-mediated. VERBATIM from SugarscapeModel._reproduce. */
static void model_reproduce(Model *m) {
    static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
    size_t snap = m->n;                          /* snapshot — children appended but do not act */
    for (size_t i = 0; i < snap; ++i) {
        DgaAgent *p = m->pop[i];
        if (!p->base.alive || p->theta <= 0.0) continue;
        double crit_s = p->theta * p->init_sugar, crit_t = p->theta * p->init_spice;
        if (!((double)p->good_sugar > crit_s && p->good_spice > crit_t)) continue;  /* can_reproduce */
        int ex[4]; int ne = 0;
        for (int k = 0; k < 4; ++k) {
            int nx, ny;
            if (m->bounded) {                                    /* split: non-toroidal — skip, don't wrap */
                int rx = p->x + dirs[k][0], ry = p->y + dirs[k][1];
                if (rx < 0 || rx >= m->grid->w || ry < 0 || ry >= m->grid->h) continue;
                nx = rx; ny = ry;
            } else {
                nx = wrap(p->x + dirs[k][0], m->grid->w); ny = wrap(p->y + dirs[k][1], m->grid->h);
            }
            if (m->grid->occ[ny * m->grid->w + nx] == NULL) ex[ne++] = ny * m->grid->w + nx;
        }
        if (ne == 0) continue;                   /* no room this tick */
        ba_rng *rng = p->rng;                    /* ALL child-creation draws from the parent's stream */
        int bc = (ne == 1) ? ex[0] : ex[ba_rng_int_below(rng, (uint32_t)ne)];
        /* gift = crit/2; sugar int()-truncated; parent-debited (goods conserved). */
        long gift_sugar = (long)(crit_s / 2.0);  /* int() truncation toward zero (crit_s >= 0) */
        double gift_spice = crit_t / 2.0;
        p->good_sugar -= gift_sugar; p->good_spice -= gift_spice;
        uint64_t child_aid = m->next_aid++;
        /* make_child (breeds="evolve" ⇒ breed_mutation ON, r_scale 1.0). Draw ORDER EXACT vs
         * TwoGoodSugarAgent.make_child: (1) gated breed-flip Boolean FIRST (mutate_boolean consumes rng),
         * (2) child_r — a Basic child inherits+mutates r, an Optimizer child draws fresh, (3) theta at
         * eff_r, (4) gamma/delta ONLY if the child is Basic (an Optimizer child inherits the parent's
         * latent values with NO draw), (5) herding flags Boolean-mutate last. */
        /* breeds="basic" (--basic): the child stays Basic with NO breed-flip draw (ternary short-circuits,
         * parent rng stream untouched); breeds="evolve" (default) keeps the exact gated flip draw. */
        bool child_is_basic = m->breed_evolve ? mutate_boolean(p->breed == BREED_BASIC, p->mut_rate, rng) : true;
        double child_r = child_is_basic ? mutate_continuous(p->mut_rate, p->mut_rate, rng)
                                        : draw_mut_rate(rng);
        double eff_r = child_r;
        double child_theta = inherit_theta(p->theta, eff_r, rng);
        double child_gamma = p->gamma, child_delta = p->delta;   /* inherit parent's (latent) by default */
        if (child_is_basic) {
            child_gamma = mutate_continuous(p->gamma, eff_r, rng);
            child_delta = mutate_continuous(p->delta, eff_r, rng);
        }
        bool child_herder = mutate_boolean(p->herder, child_r, rng);
        bool metric_flip = mutate_boolean(p->herd_metric == 1, child_r, rng);
        int child_metric = metric_flip ? 1 : 0;

        DgaAgent *c = agent_new(m, child_aid, child_is_basic ? BREED_BASIC : BREED_OPTIMIZER);
        c->vision = p->vision; c->m_sugar = p->m_sugar; c->m_spice = p->m_spice;
        c->good_sugar = gift_sugar; c->good_spice = gift_spice;
        c->init_sugar = (double)gift_sugar; c->init_spice = gift_spice;
        c->theta = child_theta; c->mut_rate = child_r; c->gamma = child_gamma; c->delta = child_delta;
        c->herder = child_herder; c->herd_metric = child_metric;
        c->x = bc % m->grid->w; c->y = bc / m->grid->w;
        m->grid->occ[bc] = c;
        pop_push(m, c);                          /* NB: may realloc m->pop; p is a heap ptr, still valid */
        p->n_children += 1; m->births += 1;
    }
}

/* step() order (SugarscapeModel.step, two-good path): G → M → trade → herd → basic-adjust →
 * metabolism/death → reap → reproduce. */
static void model_step(Model *m) {
    field_grow(m->field);                                   /* Rule G */
    ba_sched_random_step((ba_agent **)m->pop, m->n, m->model_rng);  /* Rule M (move + harvest) */
    /* alive list for the market (Market.run receives [a for a in agents if a.alive]). */
    market_run(m);                                          /* Rule T */
    model_herd(m);                                          /* crossover = herding */
    for (size_t i = 0; i < m->n; ++i)                       /* Basic end-of-period Δγ */
        if (m->pop[i]->base.alive) reservation_check(m->pop[i]);
    for (size_t i = 0; i < m->n; ++i)
        if (m->pop[i]->base.alive) pay_metabolism(m->pop[i]);
    model_reap(m);                                          /* remove the starved FIRST */
    model_reproduce(m);                                     /* then births into freed cells */
    m->ticks += 1;
}

static void model_free(Model *m) {
    for (size_t i = 0; i < m->n; ++i) { ba_rng_free(m->pop[i]->rng); free(m->pop[i]); }
    free(m->pop); free(m->mkt.prices);
    free(m->grid->occ); free(m->grid);
    free(m->field->cap_s); free(m->field->val_s); free(m->field->cap_t); free(m->field->val_t); free(m->field);
    ba_rng_free(m->model_rng); free(m);
}

/* -- telemetry (the 13 DGA metrics, computed live — identical formulas to the Python collectors) -- */
static double dbl_gini(double *xs, size_t n) {
    if (n == 0) return 0.0;
    for (size_t i = 1; i < n; ++i) { double v = xs[i]; size_t j = i;
        while (j > 0 && xs[j-1] > v) { xs[j] = xs[j-1]; j--; } xs[j] = v; }
    double total = 0.0; for (size_t i = 0; i < n; ++i) total += xs[i];
    if (total == 0.0) return 0.0;
    double cum = 0.0; for (size_t i = 0; i < n; ++i) cum += (double)(i + 1) * xs[i];
    return (2.0 * cum) / ((double)n * total) - (double)(n + 1) / (double)n;
}

/* ============================================================================================
 * Emit mode — the canonical run → baseagent-trace/v1. Cells pack sugar*1000 + spice (DA9); the
 * agent overlay is [x,y]; all 13 metrics are per-frame scalars (DA1); NO legend (DA2). Non-finite
 * scalars serialize as JSON null (ba_trace).
 * ============================================================================================ */
static void emit_frame(Model *m, ba_trace *tr, int t) {
    ba_trace_begin_frame(tr, t);
    int w = m->field->w, h = m->field->h;
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            int idx = y * w + x, s = m->field->val_s[idx], p = m->field->val_t[idx];
            if (s + p > 0) ba_trace_frame_cell(tr, x, y, (double)(s * 1000 + p));  /* spice < 1000 */
        }
    for (size_t i = 0; i < m->n; ++i) ba_trace_frame_agent(tr, m->pop[i]->x, m->pop[i]->y);

    size_t pop = m->n;
    double *wealth = malloc((pop ? pop : 1) * sizeof(double));
    double sum_theta = 0, sum_r = 0, sum_gamma_basic = 0, y_total = 0;
    long n_basic = 0, n_herder = 0;
    for (size_t i = 0; i < pop; ++i) {
        DgaAgent *a = m->pop[i];
        wealth[i] = (double)a->good_sugar + a->good_spice;
        sum_theta += a->theta; sum_r += a->mut_rate; y_total += wealth[i];
        if (a->breed == BREED_BASIC) { n_basic++; sum_gamma_basic += a->gamma; }
        if (a->herder) n_herder++;
    }
    double gini_wealth = dbl_gini(wealth, pop); free(wealth);
    double tfp = pop ? y_total / pop : 0.0;
    double mean_r = pop ? sum_r / pop : 0.0;
    double mean_theta = pop ? sum_theta / pop : 0.0;
    double basic_share = pop ? (double)n_basic / pop : 0.0;
    double mean_gamma = n_basic ? sum_gamma_basic / n_basic : 0.0;
    double herder_share = pop ? (double)n_herder / pop : 0.0;

    /* order mirrors make_samples.make_dga's scalar dict */
    ba_trace_frame_scalar(tr, "population", (double)pop);
    ba_trace_frame_scalar(tr, "average_price", m->mkt.period_price);   /* NaN before/without a trade → null */
    ba_trace_frame_scalar(tr, "gini_wealth", gini_wealth);
    ba_trace_frame_scalar(tr, "tfp", tfp);
    ba_trace_frame_scalar(tr, "capital", (double)pop);                 /* GA-framing alias of population */
    ba_trace_frame_scalar(tr, "mean_r", mean_r);
    ba_trace_frame_scalar(tr, "mean_theta", mean_theta);
    ba_trace_frame_scalar(tr, "births", (double)m->births);
    ba_trace_frame_scalar(tr, "basic_share", basic_share);
    ba_trace_frame_scalar(tr, "mean_gamma", mean_gamma);
    ba_trace_frame_scalar(tr, "herder_share", herder_share);
    ba_trace_frame_scalar(tr, "exchanges", (double)m->mkt.n);           /* units settled this tick */
    ba_trace_frame_scalar(tr, "price_dispersion", mkt_price_dispersion(&m->mkt));   /* NaN → null */
    ba_trace_end_frame(tr);
}

/* Emit one run. `split` selects the landscape (peaks vs supply-chain split); `basic` selects the
 * breed mode (default evolve = mixed+GA breed; --basic = all-Basic, no per-agent breed draws). The
 * four combinations {peaks,split} x {evolve,basic} are the 2x2 emit matrix. */
static int run_emit(const char *out_path, bool split, bool basic) {
    const int N = split ? 2000 : 250, W = 50, H = 50, STEPS = 100;   /* --split uses a large start (supply chain) */
    const uint64_t SEED = 42;
    Model *m = model_new(N, W, H, 1, /*vision*/6, /*metab*/4, /*spice_metab*/4,
                         /*sugar*/5, 25, /*spice*/5, 25, /*crossover*/0.5, SEED, split, basic);
    ba_trace *tr = ba_trace_new("dga");
    ba_trace_set_seed(tr, (long)SEED);
    ba_trace_set_grid(tr, W, H);
    ba_trace_set_cell_kind(tr, "scalar");    /* two-good packed value; DGA render computes its own ramp */

    emit_frame(m, tr, 0);
    for (int t = 1; t <= STEPS; ++t) { model_step(m); emit_frame(m, tr, t); }

    int wrc = ba_trace_write(tr, out_path);
    printf("== DGA (C)%s%s ==\n", split ? " [--split: supply-chain split map]" : "",
           basic ? " [--basic: all-Basic breed]" : "");
    printf("grid=%dx%d start=%d final=%zu births=%ld steps=%d\n", W, H, N, m->n, m->births, STEPS);
    printf("trace: %s (%s)\n", out_path, wrc == 0 ? "written" : "WRITE FAILED");
    ba_trace_free(tr); model_free(m);
    return wrc == 0 ? 0 : 1;
}

/* ============================================================================================
 * --selftest — deterministic primitives (RNG-free, FIXED inputs) as JSON. The driver
 * viz/check_dga_native.mjs asserts these against the real Python modules.
 * ============================================================================================ */
static void sink_local(void *ctx, double p) {
    struct { double *a; int *n; } *s = ctx; s->a[(*s->n)++] = p;
}
static DgaAgent mkopt(int ms, int mt, long sugar, double spice) {
    DgaAgent a; memset(&a, 0, sizeof a);
    a.breed = BREED_OPTIMIZER; a.m_sugar = ms; a.m_spice = mt;
    a.good_sugar = sugar; a.good_spice = spice; a.gamma = 1.0; return a;
}
static DgaAgent mkbasic(long sugar, double spice, double gamma) {
    DgaAgent a; memset(&a, 0, sizeof a);
    a.breed = BREED_BASIC; a.m_sugar = 1; a.m_spice = 1;
    a.good_sugar = sugar; a.good_spice = spice; a.gamma = gamma; return a;
}
static void pr(const char *k, double v) { printf("  \"%s\": %.17g", k, v); }

static int run_selftest(void) {
    printf("{\n");

    /* 1 cobb_douglas_welfare(10,5,2,3) */
    pr("welfare_10_5_2_3", cobb_douglas_welfare(10, 5, 2, 3)); printf(",\n");

    /* 2 mrs / reservation_mrs (ms=2, mt=3, sugar=10, spice=5) */
    DgaAgent mo = mkopt(2, 3, 10, 5);
    pr("mrs_10_5_2_3", agent_mrs(&mo)); printf(",\n");
    pr("reservation_mrs_10_5_2_3", reservation_mrs(&mo)); printf(",\n");

    /* 3 Optimizer SYMMETRIC settlement */
    {
        DgaAgent A = mkopt(1,1,2,20), B = mkopt(1,1,20,2);
        double px[64]; int npx = 0; struct { double *a; int *n; } sc = { px, &npx };
        bool did = trade_pair(&A, &B, 50, sink_local, &sc);
        double s = 0; for (int i = 0; i < npx; ++i) s += log(px[i]);
        double gmean = exp(s / npx);
        printf("  \"sym\": {\"did\": %s, \"units\": %d, \"gmean\": %.17g, "
               "\"a_sugar\": %ld, \"a_spice\": %.17g, \"b_sugar\": %ld, \"b_spice\": %.17g},\n",
               did ? "true" : "false", npx, gmean, A.good_sugar, A.good_spice, B.good_sugar, B.good_spice);
    }
    /* 4 Optimizer ASYMMETRIC first unit (max_units = 1) */
    {
        DgaAgent A = mkopt(1,2,3,30), B = mkopt(2,1,25,4);
        double px[8]; int npx = 0; struct { double *a; int *n; } sc = { px, &npx };
        bool did = trade_pair(&A, &B, 1, sink_local, &sc);
        printf("  \"asy\": {\"did\": %s, \"price0\": %.17g, "
               "\"a_sugar\": %ld, \"a_spice\": %.17g, \"b_sugar\": %ld, \"b_spice\": %.17g},\n",
               did ? "true" : "false", npx ? px[0] : NAN, A.good_sugar, A.good_spice, B.good_sugar, B.good_spice);
    }
    /* 5 BASIC settlement (holdings-sensitive (spice/sugar)/gamma reservation + would_cross_target; result unchanged) */
    {
        DgaAgent A = mkbasic(5, 20, 0.5), B = mkbasic(20, 5, 2.0);
        double px[64]; int npx = 0; struct { double *a; int *n; } sc = { px, &npx };
        bool did = trade_pair(&A, &B, 50, sink_local, &sc);
        printf("  \"basic\": {\"did\": %s, \"units\": %d, "
               "\"a_sugar\": %ld, \"a_spice\": %.17g, \"b_sugar\": %ld, \"b_spice\": %.17g},\n",
               did ? "true" : "false", npx, A.good_sugar, A.good_spice, B.good_sugar, B.good_spice);
    }
    /* 6 reservation_check NO-OP (gamma GA-determined; gamma_after == gamma_before == 1.0) */
    {
        DgaAgent b = mkbasic(10, 20, 1.0);
        b.delta = 0.5; b.init_sugar = 10; b.init_spice = 8;
        double before = b.gamma; reservation_check(&b);
        printf("  \"reservation_check\": {\"gamma_before\": %.17g, \"gamma_after\": %.17g},\n", before, b.gamma);
    }
    /* 7 reproduction gift-split (theta=2, init={10,8}, good={25,20}) — RNG-free split + debit */
    {
        double theta = 2.0, init_s = 10, init_t = 8;
        long good_s = 25; double good_t = 20;
        double crit_s = theta * init_s, crit_t = theta * init_t;
        long gift_s = (long)(crit_s / 2.0);          /* int() truncation */
        double gift_t = crit_t / 2.0;
        long parent_s = good_s - gift_s; double parent_t = good_t - gift_t;
        printf("  \"reproduction\": {\"crit_sugar\": %.17g, \"crit_spice\": %.17g, "
               "\"gift_sugar\": %ld, \"gift_spice\": %.17g, \"parent_sugar\": %ld, \"parent_spice\": %.17g, "
               "\"child_sugar\": %ld, \"child_spice\": %.17g},\n",
               crit_s, crit_t, gift_s, gift_t, parent_s, parent_t, gift_s, gift_t);
    }
    /* 8 mutual-benefit refuse: Optimizer buyer out of sugar (mrs=inf) ⇒ price=inf ⇒ vs<price<vb fails */
    {
        DgaAgent A = mkopt(1,1,0,20), B = mkopt(1,1,20,2);
        double px[64]; int npx = 0; struct { double *a; int *n; } sc = { px, &npx };
        bool did = trade_pair(&A, &B, 50, sink_local, &sc);
        printf("  \"refuse\": {\"did\": %s, \"units\": %d, "
               "\"a_sugar\": %ld, \"a_spice\": %.17g, \"b_sugar\": %ld, \"b_spice\": %.17g}\n",
               did ? "true" : "false", npx, A.good_sugar, A.good_spice, B.good_sugar, B.good_spice);
    }
    printf("}\n");
    return 0;
}

/* ============================================================================================
 * --stream live-execution mode — one compact NDJSON object per line to stdout, nothing else, flushed
 * per line. Re-emits the SAME per-frame numbers as emit_frame (cells = sugar*1000+spice, agents =
 * [x,y], the 13 DGA scalars) frame-by-frame with the model-step wall time; a non-finite scalar is
 * OMITTED (never a bare NaN token), exactly as the reference streams it. Purely additive: run_emit,
 * the --split/--basic default paths and --selftest are all untouched and byte-identical.
 * ============================================================================================ */
static long long s_now_us(void) {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000000LL + ts.tv_nsec / 1000;
}
static void s_num(double v) {   /* JSON number: integral -> no decimal (as ba_trace); callers pre-check finiteness */
    if (v == floor(v) && fabs(v) < 9.0e15) printf("%lld", (long long)v);
    else printf("%.6g", v);
}
static int s_scalar(int first, const char *name, double v) {  /* omit non-finite; else emit, managing commas */
    if (isnan(v) || isinf(v)) return first;
    printf("%s\"%s\":", first ? "" : ",", name);
    s_num(v);
    return 0;
}
static int s_has(int argc, char **argv, const char *f) {
    for (int i = 1; i < argc; ++i) if (strcmp(argv[i], f) == 0) return 1;
    return 0;
}
static const char *s_val(int argc, char **argv, const char *f) {
    for (int i = 1; i + 1 < argc; ++i) if (strcmp(argv[i], f) == 0) return argv[i + 1];
    return NULL;
}

static void dga_stream_frame(Model *m, int t, long long dt) {
    int w = m->field->w, h = m->field->h;
    printf("{\"kind\":\"frame\",\"t\":%d,\"dt_us\":%lld,\"cells\":[", t, dt);
    int first = 1;
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            int idx = y * w + x, s = m->field->val_s[idx], p = m->field->val_t[idx];
            if (s + p > 0) { printf("%s[%d,%d,%d]", first ? "" : ",", x, y, s * 1000 + p); first = 0; }
        }
    printf("],\"agents\":[");
    for (size_t i = 0; i < m->n; ++i) printf("%s[%d,%d]", i ? "," : "", m->pop[i]->x, m->pop[i]->y);
    printf("],\"scalars\":{");

    size_t pop = m->n;
    double *wealth = malloc((pop ? pop : 1) * sizeof(double));
    double sum_theta = 0, sum_r = 0, sum_gamma_basic = 0, y_total = 0;
    long n_basic = 0, n_herder = 0;
    for (size_t i = 0; i < pop; ++i) {
        DgaAgent *a = m->pop[i];
        wealth[i] = (double)a->good_sugar + a->good_spice;
        sum_theta += a->theta; sum_r += a->mut_rate; y_total += wealth[i];
        if (a->breed == BREED_BASIC) { n_basic++; sum_gamma_basic += a->gamma; }
        if (a->herder) n_herder++;
    }
    double gini_wealth = dbl_gini(wealth, pop); free(wealth);
    double tfp = pop ? y_total / pop : 0.0;
    double mean_r = pop ? sum_r / pop : 0.0;
    double mean_theta = pop ? sum_theta / pop : 0.0;
    double basic_share = pop ? (double)n_basic / pop : 0.0;
    double mean_gamma = n_basic ? sum_gamma_basic / n_basic : 0.0;
    double herder_share = pop ? (double)n_herder / pop : 0.0;

    int fst = 1;   /* order mirrors emit_frame's scalar order */
    fst = s_scalar(fst, "population", (double)pop);
    fst = s_scalar(fst, "average_price", m->mkt.period_price);   /* NaN before/without a trade -> omitted */
    fst = s_scalar(fst, "gini_wealth", gini_wealth);
    fst = s_scalar(fst, "tfp", tfp);
    fst = s_scalar(fst, "capital", (double)pop);
    fst = s_scalar(fst, "mean_r", mean_r);
    fst = s_scalar(fst, "mean_theta", mean_theta);
    fst = s_scalar(fst, "births", (double)m->births);
    fst = s_scalar(fst, "basic_share", basic_share);
    fst = s_scalar(fst, "mean_gamma", mean_gamma);
    fst = s_scalar(fst, "herder_share", herder_share);
    fst = s_scalar(fst, "exchanges", (double)m->mkt.n);
    fst = s_scalar(fst, "price_dispersion", mkt_price_dispersion(&m->mkt));   /* NaN -> omitted */
    (void)fst;
    printf("}}\n");
}

static int dga_stream(int argc, char **argv) {
    const int W = 50, H = 50;
    long seed = 42; int steps = 100;
    int split = s_has(argc, argv, "--split");
    int basic = s_has(argc, argv, "--basic");
    if (s_has(argc, argv, "--evolve-breed")) basic = 0;   /* explicit evolve overrides --basic */
    double crossover = 0.5;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))      seed = atol(v);
    if ((v = s_val(argc, argv, "--steps")))     steps = atoi(v);
    if ((v = s_val(argc, argv, "--crossover"))) crossover = atof(v);
    /* --basic-frac is accepted but unused: the C model has no fractional-breed path (basic vs evolve only). */
    int n = split ? 2000 : 250;
    if ((v = s_val(argc, argv, "--n")))         n = atoi(v);

    setvbuf(stdout, NULL, _IOLBF, 0);
    Model *m = model_new(n, W, H, 1, /*vision*/6, /*metab*/4, /*spice_metab*/4,
                         /*sugar*/5, 25, /*spice*/5, 25, crossover, (uint64_t)seed, split, basic);

    printf("{\"kind\":\"meta\",\"model\":\"dga\",\"grid\":{\"width\":%d,\"height\":%d},"
           "\"cell_kind\":\"scalar\",\"legend\":{\"max\":[\"sugar+spice\",\"4\"]}}\n", W, H);

    long long total = 0; int done_t = 0;
    dga_stream_frame(m, 0, 0);
    for (int t = 1; t <= steps; ++t) {
        long long t0 = s_now_us();
        model_step(m);
        long long dt = s_now_us() - t0; total += dt;
        dga_stream_frame(m, t, dt);
        done_t = t;
        if (m->n == 0) break;
    }
    printf("{\"kind\":\"done\",\"ticks\":%d,\"total_us\":%lld}\n", done_t, total);
    model_free(m);
    return 0;
}

/* AUGMENTED mode (native-LLM seam): mirrors dga_stream but runs SILENT — only "ASK <n>" lines (from the
 * movement seam; trade stays rule) and one final "END population=.." metrics line. */
static int dga_augmented(int argc, char **argv) {
    const int W = 50, H = 50;
    long seed = 42; int steps = 100;
    int split = s_has(argc, argv, "--split");
    int basic = s_has(argc, argv, "--basic");
    if (s_has(argc, argv, "--evolve-breed")) basic = 0;
    double crossover = 0.5;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))      seed = atol(v);
    if ((v = s_val(argc, argv, "--steps")))     steps = atoi(v);
    if ((v = s_val(argc, argv, "--crossover"))) crossover = atof(v);
    int n = split ? 2000 : 250;
    if ((v = s_val(argc, argv, "--n")))         n = atoi(v);
    setvbuf(stdout, NULL, _IOLBF, 0);
    ba_augmented_set(1);
    Model *m = model_new(n, W, H, 1, /*vision*/6, /*metab*/4, /*spice_metab*/4,
                         /*sugar*/5, 25, /*spice*/5, 25, crossover, (uint64_t)seed, split, basic);
    for (int t = 1; t <= steps; ++t) { model_step(m); if (m->n == 0) break; }
    printf("END population=%zu\n", m->n);
    fflush(stdout);
    model_free(m);
    return 0;
}

/* ============================================================================================ */
int main(int argc, char **argv) {
    if (argc >= 2 && strcmp(argv[1], "--selftest") == 0) return run_selftest();
    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--augmented") == 0) return dga_augmented(argc, argv);
        if (strcmp(argv[i], "--stream") == 0) return dga_stream(argc, argv);
    }
    /* OPT-IN flags, combinable in any order:
     *   --split   supply-chain split map (else the canonical opposed two-good peaks)
     *   --basic   all-Basic breed (else the default breeds="evolve" mixed+GA breed)
     * Neither flag ⇒ the canonical run, byte-identical trajectory + emitted metrics. Both flags are
     * purely additive and gated; the evolve/peaks default draw stream is untouched. A single non-flag
     * argv is the optional output path; the default path encodes the active flags. */
    bool split = false, basic = false; const char *out = NULL;
    for (int i = 1; i < argc; ++i) {
        if      (strcmp(argv[i], "--split") == 0) split = true;
        else if (strcmp(argv[i], "--basic") == 0) basic = true;
        else if (out == NULL)                     out = argv[i];
    }
    char default_out[128];
    if (out == NULL) {
        snprintf(default_out, sizeof default_out, "viz/samples/c-dga%s%s.trace.json",
                 split ? "-split" : "", basic ? "-basic" : "");
        out = default_out;
    }
    return run_emit(out, split, basic);
}
