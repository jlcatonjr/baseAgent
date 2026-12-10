/* zt_array.c: z-Tree array index round-to-nearest + clamp [ZT §3.12.5], the C port of `ZtArray`
 * and `test_array_clamp` from examples/zt_semantics.py. Standalone semantics self-test; no baseAgent
 * core needed. Built and run by the "semantics kernel" section of run_all.sh.
 *
 * Build (repo root):
 *   cc -std=c11 -O2 -Wall -Wextra -Wpedantic -Werror -ffp-contract=off \
 *      Projects/ZTreeTranslation/examples/semantics/zt_array.c -lm -o /tmp/zt_array_c
 * Run:  /tmp/zt_array_c
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

/* z-Tree round(x,y): C99 round() is ties-away-from-zero [ZT §9.1.11]. */
static double zt_round(double x, double y) { return round(x / y) * y; }

/* z-Tree `array v[lo, hi, step]`: indices round to the nearest slot and clamp [ZT §3.12.5]. */
typedef struct { double lo, step; int n; double *v; } ZtArray;

static ZtArray zt_array_new(double lo, double hi, double step) {
    ZtArray a;
    a.lo = lo; a.step = step;
    a.n = (int)zt_round((hi - lo) / step, 1) + 1;
    a.v = calloc((size_t)a.n, sizeof(double));   /* zero-initialized */
    return a;
}
/* index tie rule is [UNSPECIFIED] (01 U5); current default: zt_round ties-away-from-zero (pending P4b). */
static int zt_slot(const ZtArray *a, double idx) {
    int k = (int)zt_round((idx - a->lo) / a->step, 1);
    if (k < 0) k = 0;
    if (k > a->n - 1) k = a->n - 1;
    return k;
}
static void zt_set(ZtArray *a, double idx, double val) { a->v[zt_slot(a, idx)] = val; }
static double zt_get(const ZtArray *a, double idx) { return a->v[zt_slot(a, idx)]; }

int main(void) {
    /* [ZT §3.12.5, 01 §5.2-5.3, 02 §4.4]: array p[10,20,5]; p[30]=3 lands in p[20]; p[10]+p[20] == 4. */
    ZtArray p = zt_array_new(10, 20, 5);
    zt_set(&p, 10, 1); zt_set(&p, 15, 5); zt_set(&p, 20, 2);
    zt_set(&p, 30, 3);   /* write above hi clamps to the top slot p[20] */
    int ok = (zt_get(&p, 20) == 3.0) && (zt_get(&p, 10) + zt_get(&p, 20) == 4.0);
    free(p.v);
    if (!ok) { puts("zt_array c       FAIL test_array_clamp"); return 1; }
    puts("zt_array c       PASS test_array_clamp");
    return 0;
}
