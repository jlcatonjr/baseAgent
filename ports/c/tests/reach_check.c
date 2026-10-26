/* reach_check.c — refusal/permission checks for the C port's reach bound (since 1.1, ABM audit KF-01).
 *
 * Compiled once per model by tests/test_port_reach_c.py:
 *   clang -std=c11 -D_DEFAULT_SOURCE -O2 -Iports/c -DREACH_MODEL=<1|2|3> ports/c/tests/reach_check.c \
 *         ports/c/core/ba_core.c ports/c/core/ba_trace.c -lm
 *   REACH_MODEL 1 = schelling.c (census_move_to, census_frac_at)
 *   REACH_MODEL 2 = sugarscape.c (view_move)
 *   REACH_MODEL 3 = dga.c (view_move; toroidal peaks map and bounded --split map)
 * The model file is #included (its main renamed) so the static move/frac functions are exercised exactly as
 * built. Prints ONE JSON line: {"model":..,"cases":[{"name","expect","got","state_ok"}..],"pass":bool}.
 * `state_ok` checks the move's post-state: on a refusal the grid and the owner's position are unchanged; on an
 * accepted move the owner sits on the (wrapped) target and the grid agrees.
 *
 * What this checks is the API CONTRACT of the C port. It is not a confinement test: raw C handles are
 * forgeable, and the runtime backstop for an untrusted agent is Layer C. */
#include <limits.h>

#ifndef REACH_MODEL
#error "define REACH_MODEL=1 (schelling), 2 (sugarscape) or 3 (dga)"
#endif

#define main reach_model_main
#if REACH_MODEL == 1
#include "schelling.c"
#elif REACH_MODEL == 2
#include "sugarscape.c"
#elif REACH_MODEL == 3
#include "dga.c"
#else
#error "unknown REACH_MODEL"
#endif
#undef main

static int n_cases = 0, all_ok = 1;
static void report(const char *name, int expect, int got, int state_ok) {
    int ok = (expect == got) && state_ok;
    if (!ok) all_ok = 0;
    printf("%s{\"name\":\"%s\",\"expect\":%d,\"got\":%d,\"state_ok\":%s}",
           n_cases++ ? "," : "", name, expect, got, state_ok ? "true" : "false");
}

/* ---- snapshot helpers: the whole occupancy array + the owner's position ---------------------------- */
typedef struct { void **occ; size_t n; int x, y; } Snap;
static Snap snap_take(void **occ, size_t n, int x, int y) {
    Snap s = { malloc(n * sizeof(void *)), n, x, y };
    memcpy(s.occ, occ, n * sizeof(void *));
    return s;
}
static int snap_same(const Snap *s, void **occ, int x, int y) {
    return memcmp(s->occ, occ, s->n * sizeof(void *)) == 0 && s->x == x && s->y == y;
}
static void snap_drop(Snap *s) { free(s->occ); }

#define W 10
#define H 10

#if REACH_MODEL == 1
/* ===================================== Schelling ====================================================== */
static SchellingAgent owner_a, other_a;
static NeighbourCensus cen;

static void place(SchellingAgent *a, Grid *g, int x, int y) { a->x = x; a->y = y; g->occ[y * g->w + x] = &a->base; }

/* Try a move; expect `expect`; verify post-state (unchanged on refusal, at (ex,ey) on success). */
static void try_move(const char *name, Grid *g, int tx, int ty, int expect, int ex, int ey) {
    Snap s = snap_take((void **)g->occ, (size_t)g->w * g->h, owner_a.x, owner_a.y);
    int ox = owner_a.x, oy = owner_a.y;
    int got = census_move_to(&cen, tx, ty);
    int st;
    if (got != 0) st = snap_same(&s, (void **)g->occ, owner_a.x, owner_a.y);
    else st = owner_a.x == ex && owner_a.y == ey && g->occ[ey * g->w + ex] == &owner_a.base
              && ((ox == ex && oy == ey) || g->occ[oy * g->w + ox] == NULL);
    report(name, expect, got, st);
    snap_drop(&s);
    /* restore the owner to (ox,oy) for the next case */
    g->occ[owner_a.y * g->w + owner_a.x] = NULL; place(&owner_a, g, ox, oy);
}

static void try_frac(const char *name, Grid *g, int tx, int ty, int expect) {
    Snap s = snap_take((void **)g->occ, (size_t)g->w * g->h, owner_a.x, owner_a.y);
    double out = 12345.0;
    int got = census_frac_at(&cen, tx, ty, &out);
    int st = snap_same(&s, (void **)g->occ, owner_a.x, owner_a.y)
             && (got == 0 ? (out >= 0.0 && out <= 1.0) : out == BA_FRAC_REFUSED);
    report(name, expect, got, st);
    snap_drop(&s);
}

static void run_cases(void) {
    Grid *g = grid_new(W, H);
    owner_a.kind = 1; other_a.kind = 2;
    place(&owner_a, g, 5, 5); place(&other_a, g, 6, 5);
    cen = (NeighbourCensus){ .grid = g, .owner = &owner_a, .radius = 1, .move_radius = 2 };

    try_move("stay_current_cell",        g, 5, 5, 0, 5, 5);
    try_move("move_empty_within_radius", g, 7, 5, 0, 7, 5);
    try_move("move_diagonal_within",     g, 3, 3, 0, 3, 3);
    try_move("refuse_far",               g, 8, 5, -1, 0, 0);
    try_move("refuse_far_diagonal",      g, 2, 8, -1, 0, 0);
    try_move("refuse_occupied",          g, 6, 5, -2, 0, 0);
    try_move("wrap_out_of_range_to_far", g, 18, 5, -1, 0, 0);     /* wraps to (8,5): distance 3 */
    try_move("refuse_extreme_coords",    g, INT_MIN, INT_MAX, -1, 0, 0);  /* wraps to (2,7) without UB */
    try_frac("frac_current_cell",        g, 5, 5, 0);
    try_frac("frac_within_radius",       g, 7, 4, 0);
    try_frac("refuse_frac_far",          g, 9, 5, -1);
    try_frac("refuse_frac_far_wrapped",  g, -1, 5, -1);            /* wraps to (9,5): distance 4 */
    try_frac("frac_wrapped_within",      g, -3, 5, 0);             /* wraps to (7,5): distance 2 */
    { int got = census_move_to(NULL, 5, 5); report("refuse_malformed_null_move", -3, got, 1); }
    { double out = 0.5; int got = census_frac_at(NULL, 5, 5, &out);
      report("refuse_malformed_null_frac", -3, got, out == BA_FRAC_REFUSED); }
    { NeighbourCensus bad = cen; Grid g0 = { 0, 0, NULL }; bad.grid = &g0;
      int got = census_move_to(&bad, 0, 0); report("refuse_malformed_degenerate_grid", -3, got, 1); }

    /* wrap across the torus edge: from (0,0) to (-1,-1) == (9,9), Chebyshev distance 1 */
    g->occ[owner_a.y * W + owner_a.x] = NULL; place(&owner_a, g, 0, 0);
    try_move("move_wrapped_edge", g, -1, -1, 0, 9, 9);
    free(g->occ); free(g);
}
#define MODEL_NAME "schelling"

#elif REACH_MODEL == 2
/* ===================================== Sugarscape ===================================================== */
static SugarAgent owner_a, other_a;
static SugarView view;

static void place(SugarAgent *a, Grid *g, int x, int y) { a->x = x; a->y = y; g->occ[y * g->w + x] = &a->base; }

static void try_move(const char *name, Grid *g, SugarView *v, int tx, int ty, int expect, int ex, int ey) {
    Snap s = snap_take((void **)g->occ, (size_t)g->w * g->h, owner_a.x, owner_a.y);
    int ox = owner_a.x, oy = owner_a.y;
    int got = view_move(v, tx, ty);
    int st;
    if (got != 0) st = snap_same(&s, (void **)g->occ, owner_a.x, owner_a.y);
    else st = owner_a.x == ex && owner_a.y == ey && g->occ[ey * g->w + ex] == &owner_a.base
              && ((ox == ex && oy == ey) || g->occ[oy * g->w + ox] == NULL);
    report(name, expect, got, st);
    snap_drop(&s);
    g->occ[owner_a.y * g->w + owner_a.x] = NULL; place(&owner_a, g, ox, oy);
}

static void run_cases(void) {
    Grid *g = grid_new(W, H);
    SugarField *f = field_new(W, H, 1);
    owner_a.vision = 2;
    place(&owner_a, g, 5, 5); place(&other_a, g, 5, 6);
    view = (SugarView){ .grid = g, .field = f, .owner = &owner_a, .vision = 2 };

    try_move("stay_current_cell",      g, &view, 5, 5, 0, 5, 5);
    try_move("move_ray_east",          g, &view, 7, 5, 0, 7, 5);
    try_move("move_ray_north",         g, &view, 5, 3, 0, 5, 3);
    try_move("refuse_beyond_vision",   g, &view, 8, 5, -1, 0, 0);
    try_move("refuse_off_ray",         g, &view, 6, 4, -1, 0, 0);
    try_move("refuse_occupied",        g, &view, 5, 6, -2, 0, 0);
    try_move("wrap_out_of_range_far",  g, &view, 15, 8, -1, 0, 0);      /* wraps to (5,8): distance 3 */
    try_move("refuse_extreme_coords",  g, &view, INT_MIN, INT_MAX, -1, 0, 0);
    { int got = view_move(NULL, 5, 5); report("refuse_malformed_null", -3, got, 1); }
    { SugarView bad = view; Grid g0 = { 0, 0, NULL }; bad.grid = &g0;
      int got = view_move(&bad, 0, 0); report("refuse_malformed_degenerate_grid", -3, got, 1); }

    g->occ[owner_a.y * W + owner_a.x] = NULL; place(&owner_a, g, 0, 5);
    try_move("move_wrapped_ray_west",  g, &view, -2, 5, 0, 8, 5);       /* (-2,5) == (8,5), 2 west */
    free(g->occ); free(g); free(f->cap); free(f->sugar); free(f);
}
#define MODEL_NAME "sugarscape"

#else
/* ===================================== DGA ============================================================ */
static DgaAgent owner_a, other_a;

static void place(DgaAgent *a, Grid *g, int x, int y) { a->x = x; a->y = y; g->occ[y * g->w + x] = a; }

static void try_move(const char *name, Grid *g, int tx, int ty, int expect, int ex, int ey) {
    Snap s = snap_take((void **)g->occ, (size_t)g->w * g->h, owner_a.x, owner_a.y);
    int ox = owner_a.x, oy = owner_a.y;
    int got = view_move(&owner_a, tx, ty);
    int st;
    if (got != 0) st = snap_same(&s, (void **)g->occ, owner_a.x, owner_a.y);
    else st = owner_a.x == ex && owner_a.y == ey && g->occ[ey * g->w + ex] == &owner_a
              && ((ox == ex && oy == ey) || g->occ[oy * g->w + ox] == NULL);
    report(name, expect, got, st);
    snap_drop(&s);
    g->occ[owner_a.y * g->w + owner_a.x] = NULL; place(&owner_a, g, ox, oy);
}

static void run_cases(void) {
    Grid *g = grid_new(W, H);
    owner_a.grid = g; owner_a.vision = 2; owner_a.bounded = false;
    place(&owner_a, g, 5, 5); place(&other_a, g, 5, 6);

    /* toroidal peaks map */
    try_move("torus_stay_current_cell",    g, 5, 5, 0, 5, 5);
    try_move("torus_move_ray_east",        g, 7, 5, 0, 7, 5);
    try_move("torus_refuse_beyond_vision", g, 8, 5, -1, 0, 0);
    try_move("torus_refuse_off_ray",       g, 6, 4, -1, 0, 0);
    try_move("torus_refuse_occupied",      g, 5, 6, -2, 0, 0);
    try_move("torus_refuse_extreme_coords", g, INT_MIN, INT_MAX, -1, 0, 0);
    { int got = view_move(NULL, 5, 5); report("refuse_malformed_null", -3, got, 1); }
    g->occ[owner_a.y * W + owner_a.x] = NULL; place(&owner_a, g, 0, 5);
    try_move("torus_move_wrapped_ray_west", g, -1, 5, 0, 9, 5);           /* wraps: (9,5) is 1 west */

    /* bounded --split map: off-grid cells are refused, never wrapped */
    owner_a.bounded = true;
    try_move("split_refuse_off_grid_west",  g, -1, 5, -3, 0, 0);          /* torus would accept this */
    try_move("split_refuse_off_grid_far",   g, -2, 5, -3, 0, 0);
    try_move("split_refuse_extreme_coords", g, INT_MIN, INT_MAX, -3, 0, 0);
    try_move("split_refuse_wrap_distance",  g, 9, 5, -1, 0, 0);           /* 1 on a torus, 9 when bounded */
    try_move("split_move_ray_east",         g, 2, 5, 0, 2, 5);
    try_move("split_stay_current_cell",     g, 0, 5, 0, 0, 5);
    g->occ[owner_a.y * W + owner_a.x] = NULL; place(&owner_a, g, 9, 9);
    try_move("split_refuse_off_grid_south", g, 9, 10, -3, 0, 0);
    try_move("split_refuse_off_grid_east",  g, 10, 9, -3, 0, 0);
    free(g->occ); free(g);
}
#define MODEL_NAME "dga"
#endif

int main(void) {
    printf("{\"model\":\"%s\",\"cases\":[", MODEL_NAME);
    run_cases();
    printf("],\"pass\":%s}\n", all_ok ? "true" : "false");
    return all_ok ? 0 : 1;
}
