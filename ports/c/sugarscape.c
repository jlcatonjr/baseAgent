/* sugarscape.c — Sugarscape (Epstein & Axtell 1996) on the baseAgent C core (POLA-structured).
 *
 * The two classic rules of the carrying-capacity model:
 *   - Rule G (growback): every site regrows sugar toward its fixed capacity by `growback` each tick.
 *   - Rule M (movement): each agent looks out to `vision` sites along the four cardinal directions,
 *     moves to the nearest UNOCCUPIED visible site holding the most sugar (staying put competes),
 *     harvests ALL sugar there, then pays `metabolism`. An agent whose stock falls below zero dies.
 *
 * With no replacement these reproduce the textbook results: a population seeded ABOVE carrying
 * capacity dies off to a stable PLATEAU, and the surviving WEALTH distribution is strongly SKEWED
 * (Gini well above zero) — inequality emerging from agents that differ only in vision/metabolism.
 *
 * POLA (doc 01 §2/§3, mirroring models/sugarscape.py). Each SugarAgent is ENDOWED with exactly one
 * capability — a per-agent `SugarView` scoped to its own position + vision (see sugar+occupancy
 * within reach; move+harvest from its own site) — plus nothing else. The whole `SugarField` (every
 * other cell's sugar + capacity + the growback) stays with the model. This is the wit
 * `locale.view.resource-at` pattern: a scalar reading within reach, never the whole field.
 *
 * Honest ceiling (doc 01 §8): the SugarView seals the field/grid pointers, but in C this is
 * DISCIPLINE, not a boundary — raw pointers are forgeable. Plain agents are trusted modeler code.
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
 * Model-owned world: occupancy grid + a per-cell sugar field (capacity + current sugar).
 * ============================================================================================ */
typedef struct { int w, h; ba_agent **occ; } Grid;   /* occ[y*w+x] */
typedef struct { int w, h; int growback; int *cap; int *sugar; } SugarField;

static inline int wrap(int v, int m) { v %= m; return v < 0 ? v + m : v; }

static Grid *grid_new(int w, int h) {
    Grid *g = malloc(sizeof(*g)); g->w = w; g->h = h;
    g->occ = calloc((size_t)w * h, sizeof(ba_agent *)); return g;
}
static SugarField *field_new(int w, int h, int growback) {
    SugarField *f = malloc(sizeof(*f)); f->w = w; f->h = h; f->growback = growback;
    f->cap = calloc((size_t)w * h, sizeof(int));
    f->sugar = calloc((size_t)w * h, sizeof(int));
    return f;
}
static void field_grow(SugarField *f) {          /* Rule G */
    size_t n = (size_t)f->w * f->h;
    for (size_t i = 0; i < n; ++i)
        if (f->sugar[i] < f->cap[i]) {
            f->sugar[i] += f->growback;
            if (f->sugar[i] > f->cap[i]) f->sugar[i] = f->cap[i];
        }
}

/* ============================================================================================
 * The concrete agent (embeds ba_agent). Private state: vision, metabolism, sugar, position.
 * ============================================================================================ */
typedef struct {
    ba_agent base;
    int vision, metabolism, sugar;
    int x, y;
} SugarAgent;

/* ============================================================================================
 * The scoped capability (opaque handle): see within vision, move+harvest from own site.
 * ============================================================================================ */
typedef struct {
    Grid *grid; SugarField *field; SugarAgent *owner; int vision;
} SugarView;

typedef struct { int x, y, sugar, dist; } Candidate;

/* Rule-M candidate set: own site (dist 0) + every UNOCCUPIED visible cardinal site out to vision. */
static int view_look(SugarView *v, Candidate *out, int max) {
    int n = 0;
    int cx = v->owner->x, cy = v->owner->y;
    Grid *g = v->grid; SugarField *f = v->field;
    out[n++] = (Candidate){ cx, cy, f->sugar[cy * f->w + cx], 0 };
    static const int dirs[4][2] = { {1,0},{-1,0},{0,1},{0,-1} };
    for (int d = 1; d <= v->vision && n < max; ++d)
        for (int k = 0; k < 4 && n < max; ++k) {
            int nx = wrap(cx + dirs[k][0] * d, g->w), ny = wrap(cy + dirs[k][1] * d, g->h);
            if (nx == cx && ny == cy) continue;
            if (g->occ[ny * g->w + nx] != NULL) continue;   /* occupied sites excluded */
            out[n++] = (Candidate){ nx, ny, f->sugar[ny * f->w + nx], d };
        }
    return n;
}
/* ---- Reach bound (since 1.1, ABM audit KF-01; mirrors SugarView.move_to in models/sugarscape_agents.py) ----
 * view_move returns a refusal code (the C port's refusal API):
 *     BA_REACH_OK          0   accepted (including "stay": the current cell)
 *     BA_REACH_FAR        -1   not on a N/S/E/W ray within the agent's vision (wrapped offset on the torus)
 *     BA_REACH_OCCUPIED   -2   target cell holds another agent
 *     BA_REACH_MALFORMED  -3   off grid or malformed (NULL handle, degenerate grid)
 * On every refusal NOTHING is changed. Coordinates are wrapped onto the torus with ((v % n) + n) % n (as
 * Grid.cell does in Python) before any index, so no array is indexed before the bounds check (CWE-787).
 * The accepted set is exactly view_look's candidate set (own site + unoccupied ray cells within vision).
 * Scope of the claim: an API CONTRACT, not confinement — the SugarView is a raw pointer an agent could
 * forge or reach past; the runtime backstop for an untrusted agent is Layer C (process/Wasm isolation). */
#define BA_REACH_OK         0
#define BA_REACH_FAR       -1
#define BA_REACH_OCCUPIED  -2
#define BA_REACH_MALFORMED -3

static inline int wrap_coord(int v, int n) { return ((v % n) + n) % n; }   /* no overflow for any int v */
static inline int torus_off(int a, int b, int n) { int d = a > b ? a - b : b - a; return d < n - d ? d : n - d; }

static int view_move(SugarView *v, int nx, int ny) {
    if (v == NULL || v->grid == NULL || v->owner == NULL || v->grid->w <= 0 || v->grid->h <= 0)
        return BA_REACH_MALFORMED;
    Grid *g = v->grid; SugarAgent *a = v->owner;
    int x = wrap_coord(nx, g->w), y = wrap_coord(ny, g->h);
    if (x == a->x && y == a->y) return BA_REACH_OK;                          /* staying put */
    int dx = torus_off(a->x, x, g->w), dy = torus_off(a->y, y, g->h);
    if (!((dy == 0 && dx <= v->vision) || (dx == 0 && dy <= v->vision))) return BA_REACH_FAR;
    if (g->occ[y * g->w + x] != NULL) return BA_REACH_OCCUPIED;
    g->occ[a->y * g->w + a->x] = NULL;
    a->x = x; a->y = y;
    g->occ[y * g->w + x] = &a->base;
    return BA_REACH_OK;
}
static int view_harvest(SugarView *v) {              /* collect ALL sugar at own site */
    SugarField *f = v->field; int idx = v->owner->y * f->w + v->owner->x;
    int amt = f->sugar[idx]; f->sugar[idx] = 0; return amt;
}

typedef struct { SugarView *sugar; ba_rng *rng; } SugarEndow;

/* ============================================================================================
 * Behavior — Rule M, acting only through the endowed SugarView.
 * ============================================================================================ */
static bool sugar_step(ba_agent *self) {
    SugarAgent *a = (SugarAgent *)self;
    SugarEndow *e = (SugarEndow *)self->endowment;
    SugarView *view = e->sugar;

    Candidate cand[64];
    int n = view_look(view, cand, 64);
    /* Rule M (Epstein & Axtell): the most sugar, the nearest among those, and — critically — a
     * RANDOM pick among the remaining ties. A deterministic (x,y) tie-break instead drifts agents
     * toward one corner on the concentric equal-sugar rings around each peak; random ties keep the
     * population symmetric (still reproducible: the agent's own seeded substream). */
    int max_sugar = cand[0].sugar;
    for (int i = 1; i < n; ++i) if (cand[i].sugar > max_sugar) max_sugar = cand[i].sugar;
    int min_dist = 1 << 30;
    for (int i = 0; i < n; ++i)
        if (cand[i].sugar == max_sugar && cand[i].dist < min_dist) min_dist = cand[i].dist;
    int win[64], nw = 0;
    for (int i = 0; i < n; ++i)
        if (cand[i].sugar == max_sugar && cand[i].dist == min_dist) win[nw++] = i;
    /* PARITY: draw the rule's winner index (argmax-sugar, nearest, rng tiebreak), then let the augmented
     * seam OVERRIDE the choice over ALL n visible candidates (fail-closed to the rule). */
    int rule_idx = win[nw == 1 ? 0 : (int)ba_rng_int_below(e->rng, (uint32_t)nw)];
    /* NODE-UP: emit each option's sugar/distance so the host builds python's described-index prompt. */
    int feats[64 * 2];
    for (int i = 0; i < n; ++i) { feats[i * 2] = cand[i].sugar; feats[i * 2 + 1] = cand[i].dist; }
    Candidate best = cand[ba_augmented_pick_desc(n, rule_idx, "sugdesc", feats, 2)];
    /* a candidate cell: always BA_REACH_OK; a refusal would leave the agent in place (then it harvests there) */
    if (best.x != a->x || best.y != a->y) (void)view_move(view, best.x, best.y);
    a->sugar += view_harvest(view);
    a->sugar -= a->metabolism;
    return a->sugar >= 0;   /* still-alive; the model reaps a dead agent from the grid */
}

/* ============================================================================================
 * Model / authority root.
 * ============================================================================================ */
typedef struct {
    Grid *grid; SugarField *field;
    SugarAgent *agents; SugarView *views; SugarEndow *endows; ba_rng **rngs;
    size_t n0;                 /* initial population (backing storage size) */
    ba_agent **pop; size_t n;  /* current live population */
    ba_rng *model_rng; uint64_t seed;
} SugarModel;

static void build_landscape(SugarModel *m, int w, int h) {
    /* Two sugar mountains + concentric capacity rings (Euclidean distance -> capacity). */
    const int peaks[2][2] = { { (int)(0.70 * w + 0.5), (int)(0.30 * h + 0.5) },
                              { (int)(0.30 * w + 0.5), (int)(0.70 * h + 0.5) } };
    const int rings[4][2] = { {6,4}, {12,3}, {18,2}, {24,1} };
    for (int x = 0; x < w; ++x)
        for (int y = 0; y < h; ++y) {
            int cap = 0;
            for (int p = 0; p < 2; ++p) {
                double dx = x - peaks[p][0], dy = y - peaks[p][1];
                double dd = sqrt(dx * dx + dy * dy);
                for (int r = 0; r < 4; ++r)
                    if (dd <= rings[r][0]) { if (rings[r][1] > cap) cap = rings[r][1]; break; }
            }
            m->field->cap[y * w + x] = cap;
            m->field->sugar[y * w + x] = cap;   /* sites begin fully grown */
        }
}

static SugarModel *sugar_new(int n, int w, int h, int growback,
                             int vision_max, int metab_max, int sugar_min, int sugar_max,
                             uint64_t seed) {
    SugarModel *m = calloc(1, sizeof(*m));
    m->seed = seed; m->model_rng = ba_rng_new(seed);
    m->grid = grid_new(w, h); m->field = field_new(w, h, growback);
    build_landscape(m, w, h);

    m->n0 = n; m->n = n;
    m->agents = calloc(n, sizeof(SugarAgent));
    m->views  = calloc(n, sizeof(SugarView));
    m->endows = calloc(n, sizeof(SugarEndow));
    m->rngs   = calloc(n, sizeof(ba_rng *));
    m->pop    = calloc(n, sizeof(ba_agent *));

    size_t ncells = (size_t)w * h;
    int *cells = malloc(ncells * sizeof(int));
    for (size_t i = 0; i < ncells; ++i) cells[i] = (int)i;
    for (size_t i = ncells; i > 1; --i) {
        uint32_t j = ba_rng_int_below(m->model_rng, (uint32_t)i);
        int t = cells[i - 1]; cells[i - 1] = cells[j]; cells[j] = t;
    }
    for (int i = 0; i < n; ++i) {
        SugarAgent *a = &m->agents[i];
        a->base.aid = i; a->base.alive = true; a->base.step = sugar_step;
        a->vision = ba_rng_int_in(m->model_rng, 1, vision_max);
        a->metabolism = ba_rng_int_in(m->model_rng, 1, metab_max);
        a->sugar = ba_rng_int_in(m->model_rng, sugar_min, sugar_max);
        int cell = cells[i]; a->x = cell % w; a->y = cell / w;
        m->grid->occ[a->y * w + a->x] = &a->base;
        m->views[i]  = (SugarView){ .grid = m->grid, .field = m->field, .owner = a, .vision = a->vision };
        m->rngs[i]   = ba_rng_substream(seed, (uint64_t)i);  /* private stream for the tie-break */
        m->endows[i] = (SugarEndow){ .sugar = &m->views[i], .rng = m->rngs[i] };
        a->base.endowment = &m->endows[i];
        m->pop[i] = &a->base;
    }
    free(cells);
    return m;
}

static void sugar_reap(SugarModel *m) {
    size_t k = 0;
    for (size_t i = 0; i < m->n; ++i) {
        ba_agent *a = m->pop[i];
        if (a->alive) m->pop[k++] = a;
        else {
            SugarAgent *sa = (SugarAgent *)a;
            m->grid->occ[sa->y * m->grid->w + sa->x] = NULL;  /* free the cell */
        }
    }
    m->n = k;
}

static void sugar_step_tick(SugarModel *m) {
    field_grow(m->field);                              /* Rule G */
    ba_sched_random_step(m->pop, m->n, m->model_rng);  /* Rule M */
    sugar_reap(m);                                      /* remove the starved */
}

static double gini(const int *vals, size_t n) {
    if (n == 0) return 0.0;
    int *xs = malloc(n * sizeof(int));
    for (size_t i = 0; i < n; ++i) xs[i] = vals[i];
    /* insertion/qsort ascending */
    for (size_t i = 1; i < n; ++i) { int v = xs[i]; size_t j = i;
        while (j > 0 && xs[j-1] > v) { xs[j] = xs[j-1]; j--; } xs[j] = v; }
    double total = 0; for (size_t i = 0; i < n; ++i) total += xs[i];
    if (total == 0) { free(xs); return 0.0; }
    double cum = 0; for (size_t i = 0; i < n; ++i) cum += (double)(i + 1) * xs[i];
    double g = (2.0 * cum) / (n * total) - (double)(n + 1) / n;
    free(xs); return g;
}

static void sugar_free(SugarModel *m) {
    for (size_t i = 0; i < m->n0; ++i) ba_rng_free(m->rngs[i]);
    free(m->rngs);
    free(m->agents); free(m->views); free(m->endows); free(m->pop);
    free(m->grid->occ); free(m->grid);
    free(m->field->cap); free(m->field->sugar); free(m->field);
    ba_rng_free(m->model_rng); free(m);
}

/* ============================================================================================
 * --stream live-execution mode — one compact NDJSON object per line to stdout, nothing else, flushed
 * per line. Re-emits the SAME numbers as the trace (cells = sugar heatmap, agents = markers) plus the
 * population / total-sugar / gini scalars the reference streams, frame-by-frame with model-step time.
 * Purely additive: the non-stream default path below is unchanged.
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

static int sugar_stream(int argc, char **argv) {
    const int W = 50, H = 50;
    long seed = 42; int steps = 120, n = 400;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))  seed = atol(v);
    if ((v = s_val(argc, argv, "--steps"))) steps = atoi(v);
    if ((v = s_val(argc, argv, "--n")))     n = atoi(v);

    setvbuf(stdout, NULL, _IOLBF, 0);
    SugarModel *m = sugar_new(n, W, H, 1, 6, 4, 5, 25, (uint64_t)seed);

    int maxcap = 1;
    for (int i = 0; i < W * H; ++i) if (m->field->cap[i] > maxcap) maxcap = m->field->cap[i];
    printf("{\"kind\":\"meta\",\"model\":\"sugarscape\",\"grid\":{\"width\":%d,\"height\":%d},"
           "\"cell_kind\":\"scalar\",\"legend\":{\"max\":[\"sugar\",\"%d\"]}}\n", W, H, maxcap);

    long long total = 0;
    for (int t = 0; t <= steps; ++t) {
        long long dt = 0;
        if (t > 0) {
            long long t0 = s_now_us();
            sugar_step_tick(m);
            dt = s_now_us() - t0; total += dt;
        }
        long total_sugar = 0;
        int *wealth = malloc((m->n ? m->n : 1) * sizeof(int));
        for (size_t i = 0; i < m->n; ++i) {
            int s = ((SugarAgent *)m->pop[i])->sugar;
            wealth[i] = s; total_sugar += s;
        }
        double g = gini(wealth, m->n);
        free(wealth);

        printf("{\"kind\":\"frame\",\"t\":%d,\"dt_us\":%lld,\"cells\":[", t, dt);
        int first = 1;
        for (int y = 0; y < m->field->h; ++y)
            for (int x = 0; x < m->field->w; ++x) {
                int s = m->field->sugar[y * m->field->w + x];
                if (s > 0) { printf("%s[%d,%d,%d]", first ? "" : ",", x, y, s); first = 0; }
            }
        printf("],\"agents\":[");
        for (size_t i = 0; i < m->n; ++i) {
            SugarAgent *a = (SugarAgent *)m->pop[i];
            printf("%s[%d,%d]", i ? "," : "", a->x, a->y);
        }
        printf("],\"scalars\":{\"population\":");
        s_num((double)m->n);
        printf(",\"total_sugar_held\":");
        s_num((double)total_sugar);
        printf(",\"gini\":");
        s_num(g);
        printf("}}\n");
    }
    printf("{\"kind\":\"done\",\"ticks\":%d,\"total_us\":%lld}\n", steps, total);
    sugar_free(m);
    return 0;
}

/* AUGMENTED mode (native-LLM seam): mirrors sugar_stream setup but runs SILENT — only "ASK <n>" lines
 * (from the movement seam) and one final "END population=.. gini=.." metrics line. */
static int sugar_augmented(int argc, char **argv) {
    const int W = 50, H = 50;
    long seed = 42; int steps = 120, n = 400;
    const char *v;
    if ((v = s_val(argc, argv, "--seed")))  seed = atol(v);
    if ((v = s_val(argc, argv, "--steps"))) steps = atoi(v);
    if ((v = s_val(argc, argv, "--n")))     n = atoi(v);
    setvbuf(stdout, NULL, _IOLBF, 0);
    ba_augmented_set(1);
    SugarModel *m = sugar_new(n, W, H, 1, 6, 4, 5, 25, (uint64_t)seed);
    for (int t = 1; t <= steps; ++t) sugar_step_tick(m);
    int *wealth = malloc((m->n ? m->n : 1) * sizeof(int));
    for (size_t i = 0; i < m->n; ++i) wealth[i] = ((SugarAgent *)m->pop[i])->sugar;
    double g = gini(wealth, m->n);
    free(wealth);
    BA_END_PRINTF("END population=%zu gini=%.6f\n", m->n, g);
    fflush(stdout);
    sugar_free(m);
    return 0;
}

/* ============================================================================================ */
int main(int argc, char **argv) {
    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--augmented") == 0) return sugar_augmented(argc, argv);
        if (strcmp(argv[i], "--stream") == 0) return sugar_stream(argc, argv);
    }

    const int N = 400, W = 50, H = 50, STEPS = 120;
    const long SEED = 42;
    SugarModel *m = sugar_new(N, W, H, 1, 6, 4, 5, 25, SEED);

    ba_trace *tr = ba_trace_new("sugarscape");
    ba_trace_set_seed(tr, SEED);
    ba_trace_set_grid(tr, W, H);
    ba_trace_set_cell_kind(tr, "scalar");   /* site sugar level as a heatmap value; agents are markers */

    size_t start_pop = m->n, peak_pop = m->n, min_pop = m->n;
    const int FRAME_EVERY = 8;
    int tail[24]; int tail_n = 0;
    for (int t = 0; t <= STEPS; ++t) {
        if (t > 0) sugar_step_tick(m);
        if (m->n > peak_pop) peak_pop = m->n;
        if (m->n < min_pop) min_pop = m->n;
        long total_sugar = 0; for (size_t i = 0; i < m->n; ++i) total_sugar += ((SugarAgent*)m->pop[i])->sugar;
        ba_trace_series_push(tr, "population", (double)m->n);
        ba_trace_series_push(tr, "total_sugar", (double)total_sugar);
        if (t % FRAME_EVERY == 0 || t == STEPS) {
            ba_trace_begin_frame(tr, t);
            /* Canonical Sugarscape viz (matches the oracle): CELLS are the sugar HEATMAP (the model's
             * per-site sugar level), AGENTS are their own marker layer — not cells. */
            for (int y = 0; y < m->field->h; ++y)
                for (int x = 0; x < m->field->w; ++x) {
                    int s = m->field->sugar[y * m->field->w + x];
                    if (s > 0) ba_trace_frame_cell(tr, x, y, (double)s);
                }
            for (size_t i = 0; i < m->n; ++i) {
                SugarAgent *a = (SugarAgent *)m->pop[i];
                ba_trace_frame_agent(tr, a->x, a->y);
            }
            ba_trace_frame_scalar(tr, "population", (double)m->n);
            ba_trace_end_frame(tr);
        }
        if (t >= STEPS - 20) tail[tail_n++] = (int)m->n;
    }

    /* Surviving wealth + Gini. */
    size_t nlive = m->n;
    int *wealth = malloc((nlive ? nlive : 1) * sizeof(int));
    for (size_t i = 0; i < nlive; ++i) wealth[i] = ((SugarAgent *)m->pop[i])->sugar;
    double g = gini(wealth, nlive);

    int tail_min = tail[0], tail_max = tail[0];
    for (int i = 1; i < tail_n; ++i) { if (tail[i] < tail_min) tail_min = tail[i]; if (tail[i] > tail_max) tail_max = tail[i]; }

    printf("== Sugarscape (C) ==\n");
    printf("grid=%dx%d start=%zu peak=%zu min=%zu final=%zu\n",
           W, H, start_pop, peak_pop, min_pop, nlive);
    printf("carrying-capacity plateau (last 20 ticks): min=%d max=%d (band=%d)\n",
           tail_min, tail_max, tail_max - tail_min);
    printf("final Gini (surviving wealth) = %.3f\n", g);

    /* Assert: die-off to a plateau + skewed wealth. */
    int died_off  = nlive < start_pop;
    int plateau   = (tail_max - tail_min) <= (int)(0.10 * tail_max + 3); /* stable tail */
    int skewed    = g > 0.30;
    int ok = died_off && plateau && skewed;
    printf("ASSERT die-off to carrying capacity: %s\n", died_off ? "PASS" : "FAIL");
    printf("ASSERT population plateau (stable tail): %s\n", plateau ? "PASS" : "FAIL");
    printf("ASSERT skewed wealth (Gini > 0.30): %s\n", skewed ? "PASS" : "FAIL");

    const char *path = "viz/samples/c-sugarscape.trace.json";
    int wrc = ba_trace_write(tr, path);
    printf("trace: %s (%s)\n", path, wrc == 0 ? "written" : "WRITE FAILED");

    free(wealth); ba_trace_free(tr); sugar_free(m);
    return ok && wrc == 0 ? 0 : 1;
}
