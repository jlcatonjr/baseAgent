/* axtell_firms.c — Axtell firm-formation model on the baseAgent bare-metal C core (the CANONICAL
 * plain/efficiency anchor). Faithful port of Schuler's continuous-effort semantic baseline
 * (github.com/jsschuler/firmsAgents) and a mirror of models/axtell_firms.py.
 *
 * Firms emerge among heterogeneous agents with local increasing returns to effort (O(E)=aE+bE^beta)
 * and EQUAL profit sharing; equal sharing makes a large firm's per-member payoff insensitive to any
 * one member's effort, so effort collapses to free-riding, agents migrate, and large firms decline —
 * yielding a right-skewed aggregate firm-size distribution over perpetual micro-churn. Economics
 * match Schuler line-for-line (Production/Utility/BestResponse/Candidates).
 *
 * POLA (wit `interface firm`, doc 01 §2/§3). An AxtellAgent is PLAIN and endowed with EXACTLY a
 * `FirmView` opaque handle (enumerate candidate firms = own U neighbours' U a fresh startup; read a
 * candidate's AGGREGATE conditions (others' effort, size) as counts-not-objects; commit its chosen
 * (effort, firm)) plus a private ba_rng. Its theta is private state. The FirmRegistry (authority
 * root) is model-owned and defined HERE, never in ba_core. Honest ceiling (doc 01 §8): in C this is
 * DISCIPLINE, not a boundary — the opaque `void* endowment` and the registry pointer inside the
 * handle are forgeable by a memory-unsafe agent (the exact Route-C ceiling). Plain agents are trusted
 * modeler code. Build: see ports/c/run.sh (clang -std=c11 -O2). */
#include "core/ba_core.h"
#include "core/ba_trace.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>

/* ============================================================================================
 * Parameters (Schuler Params.jl). Base case: a=1,b=1,beta=2, nu=2, e0=0.5.
 * ============================================================================================ */
typedef struct {
    int    n_max;
    double a, b, beta;
    int    neighbors_per_agent;
    double initial_effort;
    double optimization_tolerance;
    double utility_tolerance;
} Params;

static Params base_params(int n_max) {
    Params p;
    p.n_max = n_max; p.a = 1.0; p.b = 1.0; p.beta = 2.0;
    p.neighbors_per_agent = 2; p.initial_effort = 0.5;
    p.optimization_tolerance = 1e-10; p.utility_tolerance = 1e-12;
    return p;
}

/* ============================================================================================
 * Pure economic primitives (verbatim-equivalent to Schuler's Julia).
 * ============================================================================================ */
static double production(double total_effort, const Params *p) {
    return p->a * total_effort + p->b * pow(total_effort, p->beta);
}
static double utility(double theta, double effort, double others, int firm_size, const Params *p) {
    if (!(theta >= 0.0 && theta <= 1.0)) return -INFINITY;
    if (!(effort >= 0.0 && effort <= 1.0)) return -INFINITY;
    if (firm_size <= 0) return -INFINITY;
    double income = production(effort + others, p) / (double)firm_size;
    if (income < 0.0) return -INFINITY;
    return pow(income, theta) * pow(1.0 - effort, 1.0 - theta);
}
/* Golden-section search on [0,1] to tolerance, then argmax over {0, interior, 1} (BestResponse.jl). */
static double optimal_effort(double theta, double others, int firm_size, const Params *p) {
    double left = 0.0, right = 1.0;
    double ratio = (sqrt(5.0) - 1.0) / 2.0;
    double x1 = right - ratio * (right - left);
    double x2 = left + ratio * (right - left);
    while (right - left > p->optimization_tolerance) {
        if (utility(theta, x1, others, firm_size, p) < utility(theta, x2, others, firm_size, p)) {
            left = x1; x1 = x2; x2 = left + ratio * (right - left);
        } else {
            right = x2; x2 = x1; x1 = right - ratio * (right - left);
        }
    }
    double choices[3] = { 0.0, (left + right) / 2.0, 1.0 };
    double v0 = utility(theta, choices[0], others, firm_size, p);
    double v1 = utility(theta, choices[1], others, firm_size, p);
    double v2 = utility(theta, choices[2], others, firm_size, p);
    int best = 0; double bv = v0;
    if (v1 > bv) { best = 1; bv = v1; }
    if (v2 > bv) { best = 2; bv = v2; }
    return choices[best];
}

/* ============================================================================================
 * The world object (authority root): a firm registry over the population. MODEL-owned.
 * Membership is canonical in the agent record (Schuler); firms are implicit (the set of firm_ids).
 * ============================================================================================ */
typedef struct {
    int64_t aid;                 /* 1..n                                     */
    double  theta;
    double  effort;
    int64_t firm_id;
    int64_t neighbors[8];        /* neighbors_per_agent used (<=8)           */
    int     n_neighbors;
    double  compute;             /* inert extension scaffolding              */
    int64_t parent;              /* inert (-1 = none)                        */
    int     specialization;      /* inert                                    */
} AgentRecord;

typedef struct {
    AgentRecord *records;        /* indexed by aid-1                         */
    int          n;
    int64_t      next_firm_id;
} FirmRegistry;

static AgentRecord *reg_record(FirmRegistry *r, int64_t aid) { return &r->records[aid - 1]; }
static int reg_firm_members_count(FirmRegistry *r, int64_t firm_id) {
    int c = 0;
    for (int i = 0; i < r->n; ++i) if (r->records[i].firm_id == firm_id) ++c;
    return c;
}
static double reg_others_effort(FirmRegistry *r, int64_t firm_id, int64_t exclude_aid) {
    double s = 0.0;
    for (int i = 0; i < r->n; ++i)
        if (r->records[i].firm_id == firm_id && r->records[i].aid != exclude_aid) s += r->records[i].effort;
    return s;
}
static double reg_firm_effort(FirmRegistry *r, int64_t firm_id) {
    double s = 0.0;
    for (int i = 0; i < r->n; ++i) if (r->records[i].firm_id == firm_id) s += r->records[i].effort;
    return s;
}

/* ============================================================================================
 * The scoped capability (opaque handle): the agent's ENTIRE firm-formation authority.
 * ============================================================================================ */
typedef struct { FirmRegistry *registry; int64_t owner; } FirmView;

typedef struct { int64_t firm_id; bool startup; } FirmCandidate;

/* current firm + each distinct neighbour firm + one fresh startup (Candidates.jl). */
static int fv_candidate_firms(FirmView *v, FirmCandidate *out /*cap>=10*/) {
    AgentRecord *me = reg_record(v->registry, v->owner);
    int n = 0;
    out[n++] = (FirmCandidate){ me->firm_id, false };
    for (int k = 0; k < me->n_neighbors; ++k) {
        int64_t nb_firm = reg_record(v->registry, me->neighbors[k])->firm_id;
        bool seen = false;
        for (int j = 0; j < n; ++j) if (out[j].firm_id == nb_firm) { seen = true; break; }
        if (!seen) out[n++] = (FirmCandidate){ nb_firm, false };
    }
    out[n++] = (FirmCandidate){ v->registry->next_firm_id, true };
    return n;
}
/* startup => (0,1); else others excludes me, size = members (+1 if joining a different firm). */
static void fv_conditions(FirmView *v, FirmCandidate c, double *others, int *size) {
    if (c.startup) { *others = 0.0; *size = 1; return; }
    AgentRecord *me = reg_record(v->registry, v->owner);
    int members = reg_firm_members_count(v->registry, c.firm_id);
    *others = reg_others_effort(v->registry, c.firm_id, v->owner);
    *size = members + (me->firm_id == c.firm_id ? 0 : 1);
}
static void fv_commit(FirmView *v, FirmCandidate c, double effort) {
    AgentRecord *rec = reg_record(v->registry, v->owner);
    rec->effort = effort;
    rec->firm_id = c.firm_id;
    if (c.startup) v->registry->next_firm_id += 1;
}

/* ============================================================================================
 * The plain, POLA-endowed Axtell agent.
 * ============================================================================================ */
typedef struct {
    ba_agent base;
    double   theta;
    const Params *params;
} AxtellAgent;

typedef struct { FirmView *firm; ba_rng *rng; } AxtellEndow;

static bool axtell_step(ba_agent *self) {
    AxtellAgent *t = (AxtellAgent *)self;
    AxtellEndow *e = (AxtellEndow *)self->endowment;
    FirmView *view = e->firm; ba_rng *rng = e->rng;
    const Params *p = t->params;

    FirmCandidate cands[10];
    int nc = fv_candidate_firms(view, cands);
    double efforts[10], welfares[10];
    double max_w = -INFINITY;
    for (int i = 0; i < nc; ++i) {
        double others; int size;
        fv_conditions(view, cands[i], &others, &size);
        efforts[i] = optimal_effort(t->theta, others, size, p);
        welfares[i] = utility(t->theta, efforts[i], others, size, p);
        if (welfares[i] > max_w) max_w = welfares[i];
    }
    /* ties within utility_tolerance broken by a private draw (BestResponse.jl choose_alternative). */
    int tied_idx[10], nt = 0;
    for (int i = 0; i < nc; ++i) if (max_w - welfares[i] <= p->utility_tolerance) tied_idx[nt++] = i;
    int pick = tied_idx[ba_rng_int_in(rng, 0, nt - 1)];
    fv_commit(view, cands[pick], efforts[pick]);
    return true;
}

/* ============================================================================================
 * Model / authority root.
 * ============================================================================================ */
typedef struct {
    FirmRegistry registry;
    AxtellAgent *agents; FirmView *views; AxtellEndow *endows; ba_rng **rngs;
    ba_agent **pop; int n;
    ba_rng *model_rng; uint64_t seed;
    Params params;
} AxtellModel;

static AxtellModel *axtell_new(uint64_t seed, Params params) {
    AxtellModel *m = calloc(1, sizeof(*m));
    m->seed = seed; m->params = params; m->model_rng = ba_rng_new(seed);
    int n = params.n_max; m->n = n;
    m->registry.records = calloc(n, sizeof(AgentRecord));
    m->registry.n = n;
    m->registry.next_firm_id = n + 1;
    m->agents = calloc(n, sizeof(AxtellAgent));
    m->views = calloc(n, sizeof(FirmView));
    m->endows = calloc(n, sizeof(AxtellEndow));
    m->rngs = calloc(n, sizeof(ba_rng *));
    m->pop = calloc(n, sizeof(ba_agent *));

    /* initialize: every agent a singleton firm; nu distinct random neighbours; theta ~ U[0,1] */
    int64_t *pool = malloc((n) * sizeof(int64_t));
    for (int i = 0; i < n; ++i) {
        AgentRecord *r = &m->registry.records[i];
        r->aid = i + 1; r->theta = ba_rng_next(m->model_rng); r->effort = params.initial_effort;
        r->firm_id = i + 1; r->compute = 0.0; r->parent = -1; r->specialization = 0;
        /* build pool of candidate neighbours (all ids except self) */
        int np = 0;
        for (int j = 0; j < n; ++j) if (j != i) pool[np++] = j + 1;
        r->n_neighbors = params.neighbors_per_agent;
        for (int k = 0; k < params.neighbors_per_agent; ++k) {
            int idx = (int)ba_rng_int_below(m->model_rng, (uint32_t)np);
            r->neighbors[k] = pool[idx];
            pool[idx] = pool[--np];    /* remove chosen (order-independent) */
        }
    }
    free(pool);

    for (int i = 0; i < n; ++i) {
        AxtellAgent *a = &m->agents[i];
        a->base.aid = (uint64_t)(i + 1); a->base.alive = true; a->base.step = axtell_step;
        a->theta = m->registry.records[i].theta; a->params = &m->params;
        m->views[i] = (FirmView){ .registry = &m->registry, .owner = i + 1 };
        m->rngs[i] = ba_rng_substream(seed, (uint64_t)(i + 1));
        m->endows[i] = (AxtellEndow){ .firm = &m->views[i], .rng = m->rngs[i] };
        a->base.endowment = &m->endows[i];
        m->pop[i] = &a->base;
    }
    return m;
}

/* one reporting period = n_max asynchronous single-agent events (uniform activated agent). */
static void axtell_run_period(AxtellModel *m) {
    for (int i = 0; i < m->params.n_max; ++i) {
        int aid = ba_rng_int_in(m->model_rng, 1, m->params.n_max);
        m->pop[aid - 1]->step(m->pop[aid - 1]);
        /* nine inert extension operators (Schuler Extensions.jl) — identity; recovery invariant. */
    }
}

static int axtell_firm_count(AxtellModel *m) {
    /* count distinct firm_ids (empty firms vanish automatically) */
    int64_t *ids = malloc(m->n * sizeof(int64_t)); int k = 0;
    for (int i = 0; i < m->n; ++i) {
        int64_t f = m->registry.records[i].firm_id; bool seen = false;
        for (int j = 0; j < k; ++j) if (ids[j] == f) { seen = true; break; }
        if (!seen) ids[k++] = f;
    }
    free(ids); return k;
}
static double axtell_mean_effort(AxtellModel *m) {
    double s = 0.0; for (int i = 0; i < m->n; ++i) s += m->registry.records[i].effort;
    return s / m->n;
}
static double axtell_free_rider_share(AxtellModel *m) {
    int c = 0; for (int i = 0; i < m->n; ++i) if (m->registry.records[i].effort <= 0.05) ++c;
    return (double)c / m->n;
}
static int axtell_largest_firm(AxtellModel *m) {
    /* size of the modal firm id */
    int mx = 0;
    for (int i = 0; i < m->n; ++i) {
        int cnt = reg_firm_members_count(&m->registry, m->registry.records[i].firm_id);
        if (cnt > mx) mx = cnt;
    }
    return mx;
}
static double axtell_total_output(AxtellModel *m) {
    /* sum firm output over distinct firms */
    int64_t *ids = malloc(m->n * sizeof(int64_t)); int k = 0;
    double tot = 0.0;
    for (int i = 0; i < m->n; ++i) {
        int64_t f = m->registry.records[i].firm_id; bool seen = false;
        for (int j = 0; j < k; ++j) if (ids[j] == f) { seen = true; break; }
        if (!seen) { ids[k++] = f; tot += production(reg_firm_effort(&m->registry, f), &m->params); }
    }
    free(ids); return tot;
}

static void axtell_free(AxtellModel *m) {
    for (int i = 0; i < m->n; ++i) ba_rng_free(m->rngs[i]);
    free(m->registry.records); free(m->agents); free(m->views); free(m->endows);
    free(m->rngs); free(m->pop); ba_rng_free(m->model_rng); free(m);
}

/* ============================================================================================
 * --stream live-execution mode — one compact NDJSON object per line to stdout, nothing else, flushed
 * per line. Axtell is period-based: one "frame" per PERIOD carrying the same six scalars the trace
 * computes (n_firms, mean_firm_size, largest_firm_size, mean_effort, free_rider_share, total_output),
 * frame-by-frame with the model-period wall time. Purely additive: the non-stream path below is
 * unchanged (including its positional argv[1..3] contract, since --stream short-circuits before it).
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

static void axtell_stream_frame(AxtellModel *m, int n_max, int t, long long dt) {
    int nf = axtell_firm_count(m);
    double mfs = (double)n_max / (double)(nf ? nf : 1);
    printf("{\"kind\":\"frame\",\"t\":%d,\"dt_us\":%lld,\"scalars\":{\"n_firms\":", t, dt);
    s_num((double)nf);
    printf(",\"mean_firm_size\":");        s_num(mfs);
    printf(",\"largest_firm_size\":");     s_num((double)axtell_largest_firm(m));
    printf(",\"mean_effort\":");           s_num(axtell_mean_effort(m));
    printf(",\"free_rider_share\":");      s_num(axtell_free_rider_share(m));
    printf(",\"total_output\":");          s_num(axtell_total_output(m));
    printf("}}\n");
}

static int axtell_stream(int argc, char **argv) {
    long seed = 0; int n_max = 1000, periods = 40;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))  seed = atol(v);
    if ((v = s_val(argc, argv, "--n")))     n_max = atoi(v);
    if ((v = s_val(argc, argv, "--steps"))) periods = atoi(v);

    setvbuf(stdout, NULL, _IOLBF, 0);
    Params p = base_params(n_max);
    AxtellModel *m = axtell_new((uint64_t)seed, p);

    printf("{\"kind\":\"meta\",\"model\":\"axtell\",\"cell_kind\":\"categorical\"}\n");

    long long total = 0;
    axtell_stream_frame(m, n_max, 0, 0);
    for (int t = 1; t <= periods; ++t) {
        long long t0 = s_now_us();
        axtell_run_period(m);
        long long dt = s_now_us() - t0; total += dt;
        axtell_stream_frame(m, n_max, t, dt);
    }
    printf("{\"kind\":\"done\",\"ticks\":%d,\"total_us\":%lld}\n", periods, total);
    axtell_free(m);
    return 0;
}

/* ============================================================================================ */
int main(int argc, char **argv) {
    for (int i = 1; i < argc; ++i)
        if (strcmp(argv[i], "--stream") == 0) return axtell_stream(argc, argv);

    const uint64_t SEED = 0;
    int n_max = (argc > 1) ? atoi(argv[1]) : 1000;
    int periods = (argc > 2) ? atoi(argv[2]) : 40;
    const char *path = (argc > 3) ? argv[3] : "viz/samples/c-axtell.trace.json";

    Params p = base_params(n_max);
    AxtellModel *m = axtell_new(SEED, p);

    ba_trace *tr = ba_trace_new("axtell_firms");   /* non-spatial: no grid/cells */
    ba_trace_set_seed(tr, (long)SEED);

    /* snapshot 0 */
    ba_trace_series_push(tr, "n_firms", (double)axtell_firm_count(m));
    ba_trace_series_push(tr, "mean_firm_size", (double)n_max / (double)axtell_firm_count(m));
    ba_trace_series_push(tr, "largest_firm_size", (double)axtell_largest_firm(m));
    ba_trace_series_push(tr, "mean_effort", axtell_mean_effort(m));
    ba_trace_series_push(tr, "free_rider_share", axtell_free_rider_share(m));
    ba_trace_series_push(tr, "total_output", axtell_total_output(m));

    for (int t = 0; t < periods; ++t) {
        axtell_run_period(m);
        int nf = axtell_firm_count(m);
        ba_trace_series_push(tr, "n_firms", (double)nf);
        ba_trace_series_push(tr, "mean_firm_size", nf > 0 ? (double)n_max / (double)nf : 0.0);
        ba_trace_series_push(tr, "largest_firm_size", (double)axtell_largest_firm(m));
        ba_trace_series_push(tr, "mean_effort", axtell_mean_effort(m));
        ba_trace_series_push(tr, "free_rider_share", axtell_free_rider_share(m));
        ba_trace_series_push(tr, "total_output", axtell_total_output(m));
    }

    int n_firms = axtell_firm_count(m);
    int largest = axtell_largest_firm(m);
    double me = axtell_mean_effort(m), frs = axtell_free_rider_share(m);
    printf("== Axtell firm-formation model (C) ==\n");
    printf("population=%d periods=%d seed=%llu\n", n_max, periods, (unsigned long long)SEED);
    printf("firms: %d singletons -> %d;  largest=%d\n", n_max, n_firms, largest);
    printf("mean effort=%.3f  free-rider share=%.3f\n", me, frs);

    int ok1 = (n_firms < n_max) && (largest > 1);
    int ok2 = me < 0.6;
    printf("ASSERT firms coalesce from singletons: %s\n", ok1 ? "PASS" : "FAIL");
    printf("ASSERT free-riding suppresses effort: %s\n", ok2 ? "PASS" : "FAIL");

    int wrc = ba_trace_write(tr, path);
    printf("trace: %s (%s)\n", path, wrc == 0 ? "written" : "WRITE FAILED");

    ba_trace_free(tr); axtell_free(m);
    return (ok1 && ok2 && wrc == 0) ? 0 : 1;
}
