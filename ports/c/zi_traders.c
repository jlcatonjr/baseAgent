/* zi_traders.c — Zero-Intelligence Traders (Gode & Sunder 1993) on the baseAgent C core.
 *
 * ZI-C traders in a continuous double auction (CDA): agents post RANDOM prices, subject only to a
 * no-loss budget constraint (a buyer never bids above its redemption value; a seller never asks
 * below its cost). The central result: even with zero intelligence, the market reaches HIGH
 * allocative efficiency and transaction prices converge toward the competitive-equilibrium (CE)
 * price. The intelligence is in the institution (the CDA + budget constraint), not the traders.
 *
 * POLA (doc 01 §2/§3, mirroring models/zi_traders.py). A ZITrader is ENDOWED with exactly:
 *   - a `MarketHandle` — post my bid/ask, observe best bid/ask PRICE, read the ceiling, check whether
 *     *I* was filled. It exposes NO order book, NO market object, NO other trader, NO one's private
 *     value. This is the wit `market.handle` pattern: attenuated exchange authority.
 *   - a private `ba_rng` substream.
 *   - its own private valuation (buyer value / seller cost), held as agent state, never surfaced.
 * A trader cannot touch the book directly, see another trader's value, or reach the model.
 *
 * Honest ceiling (doc 01 §8): the handle seals the Market pointer, but in C this is DISCIPLINE, not a
 * boundary — a memory-unsafe trader could forge the pointer. Plain agents are trusted modeler code.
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
 * The market institution (order book) — owned by the MODEL, never handed to an agent directly.
 * Single outstanding bid + single outstanding ask; a crossing order executes at the STANDING price.
 * ============================================================================================ */
typedef struct {
    int ceiling;
    int best_bid_price, best_bid_idx;   /* idx = -1 when none */
    int best_ask_price, best_ask_idx;
    int *fill_price; int *filled;        /* per-trader-index fill record (authority stays in market) */
    int *transactions; int ntrans, trans_cap;
    int nagents;
} Market;

static Market *market_new(int ceiling, int nagents) {
    Market *m = calloc(1, sizeof(*m));
    m->ceiling = ceiling; m->nagents = nagents;
    m->fill_price = calloc(nagents, sizeof(int));
    m->filled = calloc(nagents, sizeof(int));
    m->trans_cap = 64; m->transactions = malloc(m->trans_cap * sizeof(int));
    return m;
}
static void market_reset(Market *m) {
    m->best_bid_price = 0; m->best_bid_idx = -1;
    m->best_ask_price = 0; m->best_ask_idx = -1;
    for (int i = 0; i < m->nagents; ++i) { m->filled[i] = 0; m->fill_price[i] = 0; }
    m->ntrans = 0;
}
static void market_execute(Market *m, int buyer, int seller, int price) {
    m->filled[buyer] = 1; m->fill_price[buyer] = price;
    m->filled[seller] = 1; m->fill_price[seller] = price;
    if (m->ntrans == m->trans_cap) { m->trans_cap *= 2; m->transactions = realloc(m->transactions, m->trans_cap * sizeof(int)); }
    m->transactions[m->ntrans++] = price;
    m->best_bid_idx = -1; m->best_ask_idx = -1;   /* clear the book after a trade */
}
/* Returns execution price if the order trades now, else -1. */
static int market_submit_bid(Market *m, int idx, int price) {
    if (m->best_ask_idx >= 0 && price >= m->best_ask_price) {
        int ep = m->best_ask_price, seller = m->best_ask_idx;
        market_execute(m, idx, seller, ep); return ep;
    }
    if (m->best_bid_idx < 0 || price > m->best_bid_price) { m->best_bid_price = price; m->best_bid_idx = idx; }
    return -1;
}
static int market_submit_ask(Market *m, int idx, int price) {
    if (m->best_bid_idx >= 0 && price <= m->best_bid_price) {
        int ep = m->best_bid_price, buyer = m->best_bid_idx;
        market_execute(m, buyer, idx, ep); return ep;
    }
    if (m->best_ask_idx < 0 || price < m->best_ask_price) { m->best_ask_price = price; m->best_ask_idx = idx; }
    return -1;
}

/* ============================================================================================
 * The scoped capability (opaque handle): the trader's ENTIRE market authority.
 * ============================================================================================ */
typedef struct { Market *market; int idx; } MarketHandle;

static int  mh_post_bid(MarketHandle *h, int price) { return market_submit_bid(h->market, h->idx, price); }
static int  mh_post_ask(MarketHandle *h, int price) { return market_submit_ask(h->market, h->idx, price); }
static int  mh_ceiling(MarketHandle *h)             { return h->market->ceiling; }
static int  mh_best_bid(MarketHandle *h)            { return h->market->best_bid_idx < 0 ? -1 : h->market->best_bid_price; }
static int  mh_best_ask(MarketHandle *h)            { return h->market->best_ask_idx < 0 ? -1 : h->market->best_ask_price; }
static int  mh_my_fill(MarketHandle *h)             { return h->market->filled[h->idx] ? h->market->fill_price[h->idx] : -1; }

/* ============================================================================================
 * The plain, POLA-endowed ZI-C trader.
 * ============================================================================================ */
typedef struct {
    ba_agent base;
    int role;           /* 0 = buyer, 1 = seller */
    int valuation;      /* PRIVATE: buyer redemption value / seller cost */
    int active, surplus, idx;
} ZITrader;

typedef struct { MarketHandle *market; ba_rng *rng; } ZIEndow;

static void zi_settle(ZITrader *t, int price) {
    t->surplus = (t->role == 0) ? (t->valuation - price) : (price - t->valuation);
    t->active = 0;
}
static bool zi_step(ba_agent *self) {
    ZITrader *t = (ZITrader *)self;
    if (!t->active) return true;
    ZIEndow *e = (ZIEndow *)self->endowment;
    MarketHandle *mkt = e->market; ba_rng *rng = e->rng;

    int fill = mh_my_fill(mkt);                 /* filled while standing in the book? */
    if (fill >= 0) { zi_settle(t, fill); return true; }

    int result;
    /* NODE-UP zi conformity: pass the market state so the host builds python's role-framed price prompt. */
    int bidq = mh_best_bid(mkt), askq = mh_best_ask(mkt);   /* -1 => host renders "None" */
    if (t->role == 0) {                          /* buyer: bid ~ U[1, value] */
        /* PARITY: draw the rule price (keeps the RNG stream), then let the augmented seam override the
         * PRICE over the same domain (fail-closed to the rule price). */
        int rule_price = ba_rng_int_in(rng, 1, t->valuation);
        int price = ba_augmented_pick_zi("buyer", 1, t->valuation, bidq, askq, mh_ceiling(mkt), rule_price);
        result = mh_post_bid(mkt, price);
    } else {                                     /* seller: ask ~ U[cost, ceiling] */
        int rule_price = ba_rng_int_in(rng, t->valuation, mh_ceiling(mkt));
        int price = ba_augmented_pick_zi("seller", t->valuation, mh_ceiling(mkt), bidq, askq, mh_ceiling(mkt), rule_price);
        result = mh_post_ask(mkt, price);
    }
    if (result >= 0) zi_settle(t, result);       /* my own order crossed immediately */
    return true;
}

/* ============================================================================================
 * Schedule + competitive equilibrium.
 * ============================================================================================ */
#define NBUY 20
#define NSELL 20
static void make_schedule(int *values, int *costs) {
    for (int k = 0; k < NBUY; ++k) values[k] = 200 - 10 * k;   /* demand: 200..10 */
    for (int k = 0; k < NSELL; ++k) costs[k] = 10 + 10 * k;    /* supply: 10..200 */
}
static int cmp_desc(const void *a, const void *b) { return *(const int *)b - *(const int *)a; }
static int cmp_asc(const void *a, const void *b) { return *(const int *)a - *(const int *)b; }
static void competitive_equilibrium(const int *values, const int *costs, double *ce_price, int *ce_q, int *max_surplus) {
    int dem[NBUY], sup[NSELL];
    for (int i = 0; i < NBUY; ++i) dem[i] = values[i];
    for (int i = 0; i < NSELL; ++i) sup[i] = costs[i];
    qsort(dem, NBUY, sizeof(int), cmp_desc);
    qsort(sup, NSELL, sizeof(int), cmp_asc);
    int q = 0;
    while (q < NBUY && q < NSELL && dem[q] >= sup[q]) q++;
    int ms = 0; for (int k = 0; k < q; ++k) ms += dem[k] - sup[k];
    int lo = sup[q - 1], hi = dem[q - 1];
    if (q < NBUY && dem[q] > lo) lo = dem[q];
    if (q < NSELL && sup[q] < hi) hi = sup[q];
    *ce_price = (lo + hi) / 2.0; *ce_q = q; *max_surplus = ms;
}

/* ============================================================================================
 * Model / authority root.
 * ============================================================================================ */
typedef struct {
    Market *market;
    ZITrader *traders; MarketHandle *handles; ZIEndow *endows; ba_rng **rngs;
    ba_agent **pop; int n;
    ba_rng *model_rng; uint64_t seed;
    double ce_price; int ce_q, max_surplus;
} ZIModel;

static ZIModel *zi_new(uint64_t seed, int ceiling) {
    ZIModel *m = calloc(1, sizeof(*m));
    m->seed = seed; m->model_rng = ba_rng_new(seed);
    int values[NBUY], costs[NSELL];
    make_schedule(values, costs);
    competitive_equilibrium(values, costs, &m->ce_price, &m->ce_q, &m->max_surplus);

    m->n = NBUY + NSELL;
    m->market = market_new(ceiling, m->n);
    m->traders = calloc(m->n, sizeof(ZITrader));
    m->handles = calloc(m->n, sizeof(MarketHandle));
    m->endows = calloc(m->n, sizeof(ZIEndow));
    m->rngs = calloc(m->n, sizeof(ba_rng *));
    m->pop = calloc(m->n, sizeof(ba_agent *));

    for (int i = 0; i < m->n; ++i) {
        ZITrader *t = &m->traders[i];
        t->base.aid = i; t->base.alive = true; t->base.step = zi_step; t->idx = i;
        if (i < NBUY) { t->role = 0; t->valuation = values[i]; }
        else          { t->role = 1; t->valuation = costs[i - NBUY]; }
        m->handles[i] = (MarketHandle){ .market = m->market, .idx = i };
        m->rngs[i] = ba_rng_substream(seed, i);
        m->endows[i] = (ZIEndow){ .market = &m->handles[i], .rng = m->rngs[i] };
        t->base.endowment = &m->endows[i];
        m->pop[i] = &t->base;
    }
    return m;
}

/* Run one trading period until quiescence; returns number of trades this period. */
static int zi_run_period(ZIModel *m, int max_ticks, int quiescence) {
    market_reset(m->market);
    for (int i = 0; i < m->n; ++i) { m->traders[i].active = 1; m->traders[i].surplus = 0; }
    int stale = 0;
    for (int tk = 0; tk < max_ticks; ++tk) {
        int before = m->market->ntrans;
        ba_sched_random_step(m->pop, m->n, m->model_rng);
        if (m->market->ntrans == before) {
            if (++stale >= quiescence && m->market->best_bid_idx < 0 && m->market->best_ask_idx < 0) break;
        } else stale = 0;
    }
    return m->market->ntrans;
}

static void zi_free(ZIModel *m) {
    for (int i = 0; i < m->n; ++i) ba_rng_free(m->rngs[i]);
    free(m->traders); free(m->handles); free(m->endows); free(m->rngs); free(m->pop);
    free(m->market->fill_price); free(m->market->filled); free(m->market->transactions); free(m->market);
    ba_rng_free(m->model_rng); free(m);
}

/* ============================================================================================
 * --stream live-execution mode — one compact NDJSON object per line to stdout, nothing else, flushed
 * per line. ZI is period-based: one "frame" per PERIOD carrying that period's trade events (with the
 * running global tick) and the ce_price / mean_price_per_period scalars — mirroring the trace producer
 * and the Python reference. Purely additive: the non-stream default path below is unchanged.
 * Model id is "zi" (the zi_traders binary), per the stream protocol.
 * ============================================================================================ */
static long long s_now_us(void) {
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000000LL + ts.tv_nsec / 1000;
}
static void s_num(double v) {   /* JSON number: NaN/inf -> null; integral -> no decimal (as ba_trace) */
    if (isnan(v) || isinf(v)) { fputs("null", stdout); return; }
    if (v == floor(v) && fabs(v) < 9.0e15) printf("%lld", (long long)v);
    else printf("%.6g", v);
}
static const char *s_val(int argc, char **argv, const char *f) {
    for (int i = 1; i + 1 < argc; ++i) if (strcmp(argv[i], f) == 0) return argv[i + 1];
    return NULL;
}

static int zi_stream(int argc, char **argv) {
    const int CEILING = 200, MAX_TICKS = 200, QUIESCENCE = 8;
    long seed = 0; int periods = 25;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))  seed = atol(v);
    if ((v = s_val(argc, argv, "--steps"))) periods = atoi(v);
    /* --n is accepted but unused: the ZI schedule is fixed at NBUY+NSELL traders (mirrors the reference). */

    setvbuf(stdout, NULL, _IOLBF, 0);
    ZIModel *m = zi_new((uint64_t)seed, CEILING);

    printf("{\"kind\":\"meta\",\"model\":\"zi\",\"cell_kind\":\"categorical\"}\n");

    long long total = 0; long gt = 0;
    for (int k = 0; k < periods; ++k) {
        long long t0 = s_now_us();
        market_reset(m->market);
        for (int i = 0; i < m->n; ++i) { m->traders[i].active = 1; m->traders[i].surplus = 0; }
        int cap = 64, ne = 0;
        long *ev_t = malloc(cap * sizeof(long)); int *ev_p = malloc(cap * sizeof(int));
        long period_price_sum = 0; int period_trades = 0, stale = 0;
        for (int tk = 0; tk < MAX_TICKS; ++tk) {
            int before = m->market->ntrans;
            ba_sched_random_step(m->pop, m->n, m->model_rng); gt++;
            for (int j = before; j < m->market->ntrans; ++j) {
                int pr = m->market->transactions[j];
                if (ne == cap) { cap *= 2; ev_t = realloc(ev_t, cap * sizeof(long)); ev_p = realloc(ev_p, cap * sizeof(int)); }
                ev_t[ne] = gt; ev_p[ne] = pr; ne++;
                period_price_sum += pr; period_trades++;
            }
            if (m->market->ntrans == before) {
                if (++stale >= QUIESCENCE && m->market->best_bid_idx < 0 && m->market->best_ask_idx < 0) break;
            } else stale = 0;
        }
        long long dt = s_now_us() - t0; total += dt;

        printf("{\"kind\":\"frame\",\"t\":%d,\"dt_us\":%lld,\"events\":[", k, dt);
        for (int j = 0; j < ne; ++j)
            printf("%s{\"t\":%ld,\"kind\":\"trade\",\"price\":%d}", j ? "," : "", ev_t[j], ev_p[j]);
        printf("],\"scalars\":{\"ce_price\":");
        s_num(m->ce_price);
        printf(",\"mean_price_per_period\":");
        if (period_trades) s_num((double)period_price_sum / period_trades);
        else               fputs("null", stdout);
        printf("}}\n");
        free(ev_t); free(ev_p);
    }
    printf("{\"kind\":\"done\",\"ticks\":%d,\"total_us\":%lld}\n", periods, total);
    zi_free(m);
    return 0;
}

/* ============================================================================================ */
/* AUGMENTED mode (native-LLM seam): mirrors zi_stream but runs SILENT — only "ASK <n>" lines (from the
 * bid/ask price seam) and one final "END ce_price=.. mean_price=.. trades=.." metrics line. */
static int zi_augmented(int argc, char **argv) {
    const int CEILING = 200, MAX_TICKS = 200, QUIESCENCE = 8;
    long seed = 0; int periods = 25;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))  seed = atol(v);
    if ((v = s_val(argc, argv, "--steps"))) periods = atoi(v);
    setvbuf(stdout, NULL, _IOLBF, 0);
    ba_augmented_set(1);
    ZIModel *m = zi_new((uint64_t)seed, CEILING);
    long all_price_sum = 0; int all_trades = 0;
    for (int k = 0; k < periods; ++k) {
        market_reset(m->market);
        for (int i = 0; i < m->n; ++i) { m->traders[i].active = 1; m->traders[i].surplus = 0; }
        int stale = 0;
        for (int tk = 0; tk < MAX_TICKS; ++tk) {
            int before = m->market->ntrans;
            ba_sched_random_step(m->pop, m->n, m->model_rng);
            for (int j = before; j < m->market->ntrans; ++j) { all_price_sum += m->market->transactions[j]; all_trades++; }
            if (m->market->ntrans == before) {
                if (++stale >= QUIESCENCE && m->market->best_bid_idx < 0 && m->market->best_ask_idx < 0) break;
            } else stale = 0;
        }
    }
    double mean_price = all_trades ? (double)all_price_sum / all_trades : 0.0;
    BA_END_PRINTF("END ce_price=%.6f mean_price=%.6f trades=%d\n", m->ce_price, mean_price, all_trades);
    fflush(stdout);
    zi_free(m);
    return 0;
}

int main(int argc, char **argv) {
    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--augmented") == 0) return zi_augmented(argc, argv);
        if (strcmp(argv[i], "--stream") == 0) return zi_stream(argc, argv);
    }

    const long SEED = 0; const int PERIODS = 25, CEILING = 200;
    ZIModel *m = zi_new(SEED, CEILING);

    ba_trace *tr = ba_trace_new("zi_traders");   /* non-spatial: no grid/cells */
    ba_trace_set_seed(tr, SEED);

    long realized = 0;
    long all_price_sum = 0; int all_price_n = 0;
    int last_period_sum = 0, last_period_n = 0;
    double ce = m->ce_price;

    for (int p = 0; p < PERIODS; ++p) {
        int trades = zi_run_period(m, 200, 8);
        int psum = 0; for (int i = 0; i < m->n; ++i) psum += m->traders[i].surplus;
        realized += psum;
        /* record every trade as a point event; accumulate price stats */
        int period_price_sum = 0;
        for (int k = 0; k < m->market->ntrans; ++k) {
            int pr = m->market->transactions[k];
            ba_trace_event(tr, p, "trade", (double)pr);
            all_price_sum += pr; all_price_n++;
            period_price_sum += pr;
        }
        double mean_p = trades ? (double)period_price_sum / trades : NAN;
        ba_trace_series_push(tr, "mean_price_per_period", mean_p);
        ba_trace_series_push(tr, "ce_price", ce);
        ba_trace_series_push(tr, "efficiency", (double)realized / ((double)m->max_surplus * (p + 1)));
        if (p == PERIODS - 1) { last_period_sum = period_price_sum; last_period_n = trades; }
    }

    long max_possible = (long)m->max_surplus * PERIODS;
    double efficiency = (double)realized / (double)max_possible;
    double mean_all = all_price_n ? (double)all_price_sum / all_price_n : NAN;
    double mean_last = last_period_n ? (double)last_period_sum / last_period_n : NAN;

    printf("== Zero-Intelligence Traders (C) ==\n");
    printf("CE price=%.1f  CE quantity=%d  max surplus/period=%d  periods=%d\n",
           m->ce_price, m->ce_q, m->max_surplus, PERIODS);
    printf("ALLOCATIVE EFFICIENCY = %.4f  (realized %ld / max %ld)\n", efficiency, realized, max_possible);
    printf("PRICE CONVERGENCE: CE=%.1f  mean(all)=%.2f  mean(last period)=%.2f\n",
           m->ce_price, mean_all, mean_last);

    int eff_ok   = efficiency > 0.95;
    int price_ok = fabs(mean_last - m->ce_price) < 15.0;
    int ok = eff_ok && price_ok;
    printf("ASSERT allocative efficiency > 0.95: %s\n", eff_ok ? "PASS" : "FAIL");
    printf("ASSERT last-period price near CE (|dev| < 15): %s\n", price_ok ? "PASS" : "FAIL");

    const char *path = "viz/samples/c-zi.trace.json";
    int wrc = ba_trace_write(tr, path);
    printf("trace: %s (%s)\n", path, wrc == 0 ? "written" : "WRITE FAILED");

    ba_trace_free(tr); zi_free(m);
    return ok && wrc == 0 ? 0 : 1;
}
