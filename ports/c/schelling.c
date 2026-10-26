/* schelling.c — Schelling segregation (1971) on the baseAgent C core (POLA-structured).
 *
 * A population of two kinds occupies a toroidal grid. An agent is content while the fraction of its
 * SAME-kind occupied neighbours meets a threshold, and relocates to a random nearby empty cell
 * otherwise. The famous emergent result: even a MILD same-kind preference drives the whole
 * population into strongly segregated clusters — segregation rises far above what any agent "wants".
 *
 * POLA (doc 01 §2/§3, mirroring models/schelling.py). A SchellingAgent is ENDOWED with exactly two
 * capabilities and nothing else:
 *   - a `NeighbourCensus` — a narrow, model-minted handle answering only the two questions the rule
 *     needs ("how many neighbours are my kind vs. other?" and "where can I move?"). Neighbour agent
 *     OBJECTS never cross to the agent; only integer counts and empty-cell coordinates do. This is
 *     the Schelling census pattern of wit `locale.view.census` — counts, not objects.
 *   - a private `ba_rng` substream (reproducible per-agent randomness for the move choice).
 * The agent holds NO grid pointer and NO model back-reference. Authority flows strictly downward
 * from the model (the authority root) to each agent at construction.
 *
 * Honest ceiling (doc 01 §8): the census keeps its grid pointer in a struct the agent never reads,
 * but in C this is DISCIPLINE, not a boundary — the endowment is a raw `void*` and the census a raw
 * pointer a memory-unsafe agent could forge or reach past. Plain agents are trusted modeler code.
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
 * The world the MODEL owns: a toroidal single-occupancy grid (never handed to an agent).
 * ============================================================================================ */
typedef struct {
    int w, h;
    ba_agent **occ;   /* occ[y*w + x] -> occupant or NULL */
} Grid;

static Grid *grid_new(int w, int h) {
    Grid *g = (Grid *)malloc(sizeof(*g));
    g->w = w; g->h = h;
    g->occ = (ba_agent **)calloc((size_t)w * h, sizeof(ba_agent *));
    return g;
}
static void grid_free(Grid *g) { free(g->occ); free(g); }
static inline int wrap(int v, int m) { v %= m; return v < 0 ? v + m : v; }

/* ============================================================================================
 * The concrete agent (embeds ba_agent — the C "subclass" idiom). Its OWN state (kind, threshold,
 * position) lives here; its AUTHORITY lives in the endowment, reached only through the census.
 * ============================================================================================ */
typedef struct {
    ba_agent base;      /* MUST be first: a ba_agent* aliases a SchellingAgent* */
    int kind;           /* public: the ONLY field a neighbour census may read   */
    double threshold;
    int x, y;
} SchellingAgent;

/* ============================================================================================
 * The scoped capability the agent IS endowed with (opaque handle; its entire social authority).
 * Reads neighbour `.kind` INSIDE this trusted, model-side capability and returns only counts.
 * ============================================================================================ */
typedef struct {
    Grid *grid;                 /* sealed inside the capability; never surfaced to the agent */
    SchellingAgent *owner;
    int radius;                 /* census neighbourhood radius (Moore) */
    int move_radius;            /* how far the agent may look for an empty cell */
} NeighbourCensus;

/* (same, other) occupied-neighbour counts over the census radius (Moore). */
static void census_counts(NeighbourCensus *c, int *same, int *other) {
    *same = *other = 0;
    Grid *g = c->grid;
    for (int dy = -c->radius; dy <= c->radius; ++dy)
        for (int dx = -c->radius; dx <= c->radius; ++dx) {
            if (dx == 0 && dy == 0) continue;
            int nx = wrap(c->owner->x + dx, g->w), ny = wrap(c->owner->y + dy, g->h);
            ba_agent *o = g->occ[ny * g->w + nx];
            if (!o) continue;
            if (((SchellingAgent *)o)->kind == c->owner->kind) (*same)++;
            else (*other)++;
        }
}

/* Fill `out` with up to `max` nearby empty cells (within move_radius, Moore); returns the count. */
static int census_empty_cells(NeighbourCensus *c, int *out /*pairs x,y*/, int max) {
    Grid *g = c->grid;
    int n = 0;
    for (int dy = -c->move_radius; dy <= c->move_radius && n < max; ++dy)
        for (int dx = -c->move_radius; dx <= c->move_radius && n < max; ++dx) {
            if (dx == 0 && dy == 0) continue;
            int nx = wrap(c->owner->x + dx, g->w), ny = wrap(c->owner->y + dy, g->h);
            if (g->occ[ny * g->w + nx] == NULL) { out[2 * n] = nx; out[2 * n + 1] = ny; n++; }
        }
    return n;
}

/* ---- Reach bound (since 1.1, ABM audit KF-01; mirrors LocaleView.move_to / fracAt in Python + Endo.js) ----
 * Refusal codes shared by census_move_to and census_frac_at (the C port's refusal API):
 *     BA_REACH_OK          0   accepted
 *     BA_REACH_FAR        -1   outside the census move_radius (wrapped Chebyshev distance on the torus)
 *     BA_REACH_OCCUPIED   -2   target cell holds another agent (moves only)
 *     BA_REACH_MALFORMED  -3   off grid or malformed (NULL handle, degenerate grid)
 * On every refusal NOTHING is changed: no grid write, no position write. Coordinates are wrapped onto the
 * torus with ((v % n) + n) % n (as Grid.cell does in Python) and only then used as an index, so no array
 * is indexed before the bounds check (CWE-787).
 * Scope of the claim: this is an API CONTRACT, not confinement. In C the census is a raw pointer an agent
 * could forge or reach past (and its struct holds the grid pointer); the runtime backstop for an untrusted
 * agent is Layer C (process/Wasm isolation), not this check. */
#define BA_REACH_OK         0
#define BA_REACH_FAR       -1
#define BA_REACH_OCCUPIED  -2
#define BA_REACH_MALFORMED -3
/* Sentinel written to *out by census_frac_at on refusal: an impossible fraction (valid values are [0,1]). */
#define BA_FRAC_REFUSED    (-1.0)

static inline int wrap_coord(int v, int n) { return ((v % n) + n) % n; }   /* no overflow for any int v */
/* Wrapped per-axis distance on the torus (0 <= result <= n/2); a, b already in [0,n). */
static inline int torus_off(int a, int b, int n) { int d = a > b ? a - b : b - a; return d < n - d ? d : n - d; }

/* Validate (cx,cy) against the census reach; writes the wrapped cell to (*wx,*wy) unless malformed. */
static int census_reach(const NeighbourCensus *c, int cx, int cy, int *wx, int *wy) {
    if (c == NULL || c->grid == NULL || c->owner == NULL || c->grid->w <= 0 || c->grid->h <= 0)
        return BA_REACH_MALFORMED;
    const Grid *g = c->grid;
    int x = wrap_coord(cx, g->w), y = wrap_coord(cy, g->h);
    int dx = torus_off(c->owner->x, x, g->w), dy = torus_off(c->owner->y, y, g->h);
    *wx = x; *wy = y;                       /* the wrapped cell (callers use it only on BA_REACH_OK) */
    if ((dx > dy ? dx : dy) > c->move_radius) return BA_REACH_FAR;            /* Chebyshev (Moore) */
    return BA_REACH_OK;
}

/* Same-kind fraction the owner would see AT cell (cx,cy) — the option value the rich prompt lists (mirrors
 * the WASM host's fracAt). Empty neighbourhood → 1.0 (content), matching the host. Bounded since 1.1: only
 * the current cell or a cell within move_radius; on refusal returns the code, writes BA_FRAC_REFUSED to *out
 * and changes no state. */
static int census_frac_at(NeighbourCensus *c, int cx, int cy, double *out) {
    int x, y, rc = census_reach(c, cx, cy, &x, &y);
    if (rc != BA_REACH_OK) { if (out) *out = BA_FRAC_REFUSED; return rc; }
    Grid *g = c->grid; int same = 0, other = 0;
    for (int dy = -c->radius; dy <= c->radius; ++dy)
        for (int dx = -c->radius; dx <= c->radius; ++dx) {
            if (dx == 0 && dy == 0) continue;
            int nx = wrap(x + dx, g->w), ny = wrap(y + dy, g->h);
            ba_agent *o = g->occ[ny * g->w + nx];
            if (!o) continue;
            if (((SchellingAgent *)o)->kind == c->owner->kind) same++; else other++;
        }
    int t = same + other;
    if (out) *out = t ? (double)same / t : 1.0;
    return BA_REACH_OK;
}

/* Move the owner to (nx,ny): the current cell (no move) or an EMPTY cell within move_radius. Returns a
 * BA_REACH_* code; on refusal nothing is changed. */
static int census_move_to(NeighbourCensus *c, int nx, int ny) {
    int x, y, rc = census_reach(c, nx, ny, &x, &y);
    if (rc != BA_REACH_OK) return rc;
    Grid *g = c->grid;
    SchellingAgent *a = c->owner;
    if (x == a->x && y == a->y) return BA_REACH_OK;                          /* staying put */
    if (g->occ[y * g->w + x] != NULL) return BA_REACH_OCCUPIED;
    g->occ[a->y * g->w + a->x] = NULL;
    a->x = x; a->y = y;
    g->occ[y * g->w + x] = &a->base;
    return BA_REACH_OK;
}

/* The endowment bundle: EXACTLY the two capabilities this agent is granted. */
typedef struct {
    NeighbourCensus *census;
    ba_rng          *rng;
} SchellingEndow;

/* ============================================================================================
 * The agent behavior — acts ONLY through its endowment (census + rng). No global reach.
 * ============================================================================================ */
static bool schelling_happy(SchellingAgent *a, NeighbourCensus *census) {
    int same, other; census_counts(census, &same, &other);
    int total = same + other;
    if (total == 0) return true;                 /* isolated agents are content (classic convention) */
    return ((double)same / total) >= a->threshold;
}

static bool schelling_step(ba_agent *self) {
    SchellingAgent *a = (SchellingAgent *)self;
    SchellingEndow *e = (SchellingEndow *)self->endowment;
    if (schelling_happy(a, e->census)) return true;
    int empties[2 * 512];
    /* UNIFORM DECISION (matches the WASM host): options = {0: STAY, 1..n: move to one of up to 8 nearby
     * empty cells}, each labelled with its pre-computed same-kind fraction. The rich prompt is built
     * host-side from the emitted fractions. */
    int empties_cap = census_empty_cells(e->census, empties, 8);   /* cap 8 to match the WASM host */
    int n = empties_cap;
    if (n > 0) {
        double ctx[9];                                             /* option 0 = STAY, 1..n = moves */
        { int s, o; census_counts(e->census, &s, &o); int t = s + o; ctx[0] = t ? (double)s / t : 1.0; }
        for (int k = 0; k < n; ++k)                               /* candidates: always BA_REACH_OK */
            (void)census_frac_at(e->census, empties[2 * k], empties[2 * k + 1], &ctx[k + 1]);
        /* PARITY: the deterministic rule moves to a RANDOM empty (never stays) — draw it exactly as before
         * (ba_rng_int_below over n) and map to option index 1..n. The augmented seam may override to any
         * of the n+1 options (incl. STAY), fail-closed to this rule when the host is absent. */
        int rule_idx = 1 + (int)ba_rng_int_below(e->rng, (uint32_t)n);
        int pick = ba_augmented_pick_ctx(n + 1, rule_idx, ctx);
        if (pick > 0)   /* a candidate cell: always BA_REACH_OK; a refusal would leave the agent in place */
            (void)census_move_to(e->census, empties[2 * (pick - 1)], empties[2 * (pick - 1) + 1]);
        /* pick == 0 → STAY (no move) */
    }
    return true; /* Schelling agents never die */
}

/* ============================================================================================
 * The model / authority root — owns the grid, mints one census + rng per agent, drives ticks.
 * ============================================================================================ */
typedef struct {
    Grid *grid;
    SchellingAgent *agents;     /* contiguous storage */
    NeighbourCensus *censuses;
    SchellingEndow *endows;
    ba_rng **rngs;
    ba_agent **pop;             /* pointer array for the scheduler */
    size_t n;
    ba_rng *model_rng;
    uint64_t seed;
} SchellingModel;

/* Mean over agents of (same-kind occupied neighbours / all occupied neighbours) — the segregation
 * index. Computed MODEL-side from the grid it owns (NOT an agent capability). */
static double segregation_index(SchellingModel *m) {
    double acc = 0.0; int counted = 0;
    Grid *g = m->grid;
    for (size_t i = 0; i < m->n; ++i) {
        SchellingAgent *a = &m->agents[i];
        int same = 0, total = 0;
        for (int dy = -1; dy <= 1; ++dy)
            for (int dx = -1; dx <= 1; ++dx) {
                if (dx == 0 && dy == 0) continue;
                int nx = wrap(a->x + dx, g->w), ny = wrap(a->y + dy, g->h);
                ba_agent *o = g->occ[ny * g->w + nx];
                if (!o) continue;
                total++;
                if (((SchellingAgent *)o)->kind == a->kind) same++;
            }
        if (total) { acc += (double)same / total; counted++; }
    }
    return counted ? acc / counted : 0.0;
}

static int count_unhappy(SchellingModel *m) {
    int u = 0;
    for (size_t i = 0; i < m->n; ++i)
        if (!schelling_happy(&m->agents[i], &m->censuses[i])) u++;
    return u;
}

static SchellingModel *schelling_new(int w, int h, double density, double minority_share,
                                     int num_types, double threshold, int radius, int move_radius,
                                     uint64_t seed) {
    int nt = num_types; if (nt < 2) nt = 2; if (nt > 10) nt = 10;  /* clamp to [2,10] */
    SchellingModel *m = (SchellingModel *)calloc(1, sizeof(*m));
    m->seed = seed;
    m->model_rng = ba_rng_new(seed);
    m->grid = grid_new(w, h);

    size_t ncells = (size_t)w * h;
    size_t nagents = (size_t)(density * ncells + 0.5);
    size_t nminority = (size_t)(minority_share * nagents + 0.5);
    m->n = nagents;
    m->agents   = (SchellingAgent *)calloc(nagents, sizeof(SchellingAgent));
    m->censuses = (NeighbourCensus *)calloc(nagents, sizeof(NeighbourCensus));
    m->endows   = (SchellingEndow *)calloc(nagents, sizeof(SchellingEndow));
    m->rngs     = (ba_rng **)calloc(nagents, sizeof(ba_rng *));
    m->pop      = (ba_agent **)calloc(nagents, sizeof(ba_agent *));

    /* Shuffle cell indices, place the first nagents. */
    int *cells = (int *)malloc(ncells * sizeof(int));
    for (size_t i = 0; i < ncells; ++i) cells[i] = (int)i;
    /* Fisher-Yates on ints via the model rng. */
    for (size_t i = ncells; i > 1; --i) {
        uint32_t j = ba_rng_int_below(m->model_rng, (uint32_t)i);
        int t = cells[i - 1]; cells[i - 1] = cells[j]; cells[j] = t;
    }

    for (size_t i = 0; i < nagents; ++i) {
        int cell = cells[i];
        int cx = cell % w, cy = cell / w;
        SchellingAgent *a = &m->agents[i];
        a->base.aid = i; a->base.alive = true; a->base.step = schelling_step;
        /* Mirror endo.js: 2-kind keeps the minorityShare split; N-kind spreads evenly (i%nt).
         * Stored 1-based (kind0+1) so values are 1..num_types (0 reserved for "empty"). */
        int kind0 = (nt == 2) ? ((i < nminority) ? 0 : 1) : (int)(i % (size_t)nt);
        a->kind = kind0 + 1;
        a->threshold = threshold;
        a->x = cx; a->y = cy;
        m->grid->occ[cy * w + cx] = &a->base;

        /* Mint the scoped capability + private rng, then endow (POLA: census, NOT the raw grid). */
        m->censuses[i] = (NeighbourCensus){ .grid = m->grid, .owner = a,
                                            .radius = radius, .move_radius = move_radius };
        m->rngs[i] = ba_rng_substream(seed, i);
        m->endows[i] = (SchellingEndow){ .census = &m->censuses[i], .rng = m->rngs[i] };
        a->base.endowment = &m->endows[i];
        m->pop[i] = &a->base;
    }
    free(cells);
    return m;
}

static void schelling_free(SchellingModel *m) {
    for (size_t i = 0; i < m->n; ++i) ba_rng_free(m->rngs[i]);
    free(m->agents); free(m->censuses); free(m->endows); free(m->rngs); free(m->pop);
    grid_free(m->grid); ba_rng_free(m->model_rng); free(m);
}

/* ============================================================================================
 * --stream live-execution mode — one compact NDJSON object per line to stdout, nothing else, flushed
 * per line. Re-emits the SAME per-tick numbers as the trace (cells = every agent's kind; scalars =
 * segregation + unhappy) but frame-by-frame with the model-step wall time. Purely additive: the
 * non-stream default path below is unchanged.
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

static int schelling_stream(int argc, char **argv) {
    const int W = 30, H = 30, RADIUS = 1, MOVE_R = 6;
    const double MINORITY = 0.5;
    long seed = 42; int steps = 40; double threshold = 0.50;
    int num_types = 2; double pct_vacant = 0.2;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))       seed = atol(v);
    if ((v = s_val(argc, argv, "--steps")))      steps = atoi(v);
    if ((v = s_val(argc, argv, "--threshold")))  threshold = atof(v);
    if ((v = s_val(argc, argv, "--num-types")))  num_types = atoi(v);
    if ((v = s_val(argc, argv, "--pct-vacant"))) pct_vacant = atof(v);
    if (num_types < 2) num_types = 2; if (num_types > 10) num_types = 10;   /* clamp [2,10]   */
    if (pct_vacant < 0.0) pct_vacant = 0.0; if (pct_vacant > 0.9) pct_vacant = 0.9; /* [0,0.9] */
    double density = 1.0 - pct_vacant;
    /* --n is accepted but unused: the Schelling population is density-derived (mirrors the reference). */

    setvbuf(stdout, NULL, _IOLBF, 0);
    SchellingModel *m = schelling_new(W, H, density, MINORITY, num_types, threshold, RADIUS, MOVE_R, (uint64_t)seed);

    /* Categorical HSL legend mirroring schellingLegend(): key 0 = empty; keys 1..num_types are the
     * 0-based types coloured hsl(round((k-1)/num_types*360),70%,50%). Built dynamically for all N. */
    printf("{\"kind\":\"meta\",\"model\":\"schelling\",\"grid\":{\"width\":%d,\"height\":%d},"
           "\"cell_kind\":\"categorical\",\"legend\":{\"0\":[\"empty\",\"#1a1d26\"]", W, H);
    for (int k = 1; k <= num_types; ++k)
        printf(",\"%d\":[\"type %d\",\"hsl(%d,70%%,50%%)\"]",
               k, k - 1, (int)lround((double)(k - 1) / num_types * 360.0));
    printf("}}\n");

    long long total = 0;
    int last_t = steps;
    for (int t = 0; t <= steps; ++t) {
        long long dt = 0;
        if (t > 0) {
            long long t0 = s_now_us();
            ba_sched_random_step(m->pop, m->n, m->model_rng);
            dt = s_now_us() - t0; total += dt;
        }
        double seg = segregation_index(m);
        int unhappy = count_unhappy(m);
        printf("{\"kind\":\"frame\",\"t\":%d,\"dt_us\":%lld,\"cells\":[", t, dt);
        for (size_t i = 0; i < m->n; ++i)
            printf("%s[%d,%d,%d]", i ? "," : "", m->agents[i].x, m->agents[i].y, m->agents[i].kind);
        printf("],\"scalars\":{\"segregation\":");
        s_num(seg);
        printf(",\"unhappy\":");
        s_num((double)unhappy);
        printf("}}\n");
        /* Quiescence stop: once no agent is unhappy the run has converged (mirrors the browser
         * engine). Guard t>3 so the first noisy ticks never trigger an instant stop. */
        if (t > 3 && unhappy == 0) { last_t = t; break; }
    }
    printf("{\"kind\":\"done\",\"ticks\":%d,\"total_us\":%lld}\n", last_t, total);
    schelling_free(m);
    return 0;
}

/* ============================================================================================ */
/* AUGMENTED mode (native-LLM seam): route each move decision through the host over stdio, fail-closed to
 * the rule. Clean stdout: only the "ASK <n>" lines (from ba_augmented_pick during the step) and one final
 * "END seg0=.. segF=.." metrics line — no human summary — so the host driver parses stdout unambiguously.
 * The trace still goes to a FILE (untouched stdout channel). */
static int schelling_augmented(int argc, char **argv) {
    const int W = 30, H = 30, RADIUS = 1, MOVE_R = 6;
    const double MINORITY = 0.5;
    long seed = 42; int steps = 40; double threshold = 0.55;   /* 0.55 to match the WASM host + other ports */
    int num_types = 2; double pct_vacant = 0.2;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))       seed = atol(v);
    if ((v = s_val(argc, argv, "--steps")))      steps = atoi(v);
    if ((v = s_val(argc, argv, "--threshold")))  threshold = atof(v);
    if ((v = s_val(argc, argv, "--num-types")))  num_types = atoi(v);
    if ((v = s_val(argc, argv, "--pct-vacant"))) pct_vacant = atof(v);
    if (num_types < 2) num_types = 2; if (num_types > 10) num_types = 10;
    if (pct_vacant < 0.0) pct_vacant = 0.0; if (pct_vacant > 0.9) pct_vacant = 0.9;
    double density = 1.0 - pct_vacant;

    setvbuf(stdout, NULL, _IOLBF, 0);
    ba_augmented_set(1);                                  /* arm the stdio decision seam */
    SchellingModel *m = schelling_new(W, H, density, MINORITY, num_types, threshold, RADIUS, MOVE_R, (uint64_t)seed);
    double seg0 = segregation_index(m);
    double seg = seg0;
    for (int t = 1; t <= steps; ++t) {
        ba_sched_random_step(m->pop, m->n, m->model_rng);
        seg = segregation_index(m);
        int unhappy = count_unhappy(m);
        if (t > 3 && unhappy == 0) break;                 /* quiescence stop (mirrors stream) */
    }
    BA_END_PRINTF("END seg0=%.6f segF=%.6f\n", seg0, seg);       /* the one metrics line */
    fflush(stdout);
    schelling_free(m);
    return 0;
}

int main(int argc, char **argv) {
    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--augmented") == 0) return schelling_augmented(argc, argv);
        if (strcmp(argv[i], "--stream") == 0) return schelling_stream(argc, argv);
    }

    const int W = 30, H = 30, STEPS = 40, RADIUS = 1, MOVE_R = 6;
    const double DENSITY = 0.80, MINORITY = 0.5, THRESHOLD = 0.50;
    const long SEED = 42;

    SchellingModel *m = schelling_new(W, H, DENSITY, MINORITY, 2, THRESHOLD, RADIUS, MOVE_R, SEED);

    ba_trace *tr = ba_trace_new("schelling");
    ba_trace_set_seed(tr, SEED);
    ba_trace_set_grid(tr, W, H);
    ba_trace_set_cell_kind(tr, "categorical");
    ba_trace_add_legend(tr, 0, "empty",  "#eeeeee");
    ba_trace_add_legend(tr, 1, "type A", "#1f77b4");
    ba_trace_add_legend(tr, 2, "type B", "#d62728");

    double seg0 = segregation_index(m);
    double seg = seg0;
    int unhappy0 = count_unhappy(m);

    /* Record the tick-0 baseline, then run. We sample a frame every few ticks for the viz. */
    const int FRAME_EVERY = 4;
    for (int t = 0; t <= STEPS; ++t) {
        if (t > 0) ba_sched_random_step(m->pop, m->n, m->model_rng);
        seg = segregation_index(m);
        int unhappy = count_unhappy(m);
        ba_trace_series_push(tr, "segregation", seg);
        ba_trace_series_push(tr, "unhappy", (double)unhappy);
        if (t % FRAME_EVERY == 0 || t == STEPS) {
            ba_trace_begin_frame(tr, t);
            for (size_t i = 0; i < m->n; ++i)
                ba_trace_frame_cell(tr, m->agents[i].x, m->agents[i].y, m->agents[i].kind);
            ba_trace_frame_scalar(tr, "segregation", seg);
            ba_trace_frame_scalar(tr, "unhappy", (double)unhappy);
            ba_trace_end_frame(tr);
        }
    }
    int unhappyF = count_unhappy(m);

    printf("== Schelling segregation (C) ==\n");
    printf("grid=%dx%d agents=%zu threshold=%.2f seed=%ld steps=%d\n",
           W, H, m->n, THRESHOLD, SEED, STEPS);
    printf("segregation: initial=%.4f  final=%.4f  (rise=%+.4f)\n", seg0, seg, seg - seg0);
    printf("unhappy: initial=%d  final=%d\n", unhappy0, unhappyF);

    /* Assert the classic emergent result: mild preference -> strong segregation. */
    int ok = (seg > 0.70) && (seg > seg0 + 0.15);
    printf("ASSERT segregation rises to a strongly-segregated regime: %s\n", ok ? "PASS" : "FAIL");

    const char *path = "viz/samples/c-schelling.trace.json";
    int wrc = ba_trace_write(tr, path);
    printf("trace: %s (%s)\n", path, wrc == 0 ? "written" : "WRITE FAILED");

    ba_trace_free(tr);
    schelling_free(m);
    return ok && wrc == 0 ? 0 : 1;
}
