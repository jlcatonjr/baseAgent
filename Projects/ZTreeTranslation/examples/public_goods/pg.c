/* pg.c: public-goods game [ZT §3.2.9] translated to the baseAgent C anchor (SPEC.md, guide §7.2).
 *
 * Build (repo root):
 *   gcc -std=c11 -O2 -Wall -Wextra -Wpedantic -Werror -ffp-contract=off -I ports/c \
 *       Projects/ZTreeTranslation/examples/public_goods/pg.c ports/c/core/ba_core.c -lm -o /tmp/pg_c
 * Run:  /tmp/pg_c [replay|rule]
 */
#include <math.h>
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "core/ba_core.h"

enum { N_SUBJECTS = 8, GROUP_SIZE = 4, PERIODS = 10 };
static const double ENDOWMENT = 20.0, EFFICIENCY = 1.6;

/* z-Tree round(x,y): C99 round() is already ties-away-from-zero [ZT §9.1.11]. */
static double zt_round(double x, double y) { return round(x / y) * y; }
static double zt_rounddown(double x, double y) { return floor(x / y) * y; }
static double zt_roundup(double x, double y) { return ceil(x / y) * y; }
/* [UNSPECIFIED] sign for negative operands (01 U3); documented default: truncated (fmod). */
static double zt_mod(double x, double y) { return fmod(x, y); }

/* ---- model-owned subjects table (1-based, zero-initialized [ZT §3.2.2]) ---------------------- */
typedef struct {
    int period;
    double group[N_SUBJECTS + 1], contribution[N_SUBJECTS + 1];
    double profit[N_SUBJECTS + 1], total_profit[N_SUBJECTS + 1];
} Model;

/* ---- capabilities: an opaque-by-convention view + button handle bound to ONE subject ---------- */
typedef struct { const Model *m; int s; } Screen;          /* read-only */
typedef struct { Model *m; int s; } Act;                    /* `:Subject` bound at mint time */

static int screen_period(const Screen *v) { return v->m->period; }
static double screen_endowment(const Screen *v) { (void)v; return ENDOWMENT; }

static bool act_submit(const Act *h, double x) {
    if (!(x >= 0.0 && x <= ENDOWMENT) || fabs(x - zt_round(x, 1.0)) > 1e-9) return false;
    h->m->contribution[h->s] = x;  /* writes only the owner's own cell */
    return true;
}

typedef struct { Screen screen; Act act; ba_rng *rng; } SubjectEndow;

typedef struct {
    ba_agent base; /* MUST be first: the C "subclass" idiom (ports/c/core/ba_core.h) */
    int sid;
    bool replay;
} Subject;

static bool subject_step(ba_agent *self) {
    Subject *a = (Subject *)self;
    const SubjectEndow *e = (const SubjectEndow *)self->endowment;
    double x = a->replay
        ? (double)((7 * a->sid + 3 * screen_period(&e->screen)) % 21) /* scripted, RNG-free */
        : (double)ba_rng_int_in(e->rng, 0, (int32_t)screen_endowment(&e->screen));
    if (!act_submit(&e->act, x)) { fprintf(stderr, "inadmissible input\n"); exit(2); }
    return true;
}

static void run_period(Model *m, Subject *subs) {
    m->period += 1;
    for (int s = 1; s <= N_SUBJECTS; s++) { /* period start: Group; Profit reset [ZT §3.1.6] */
        m->group[s] = zt_roundup((double)s / GROUP_SIZE, 1.0);
        m->profit[s] = 0.0;
    }
    for (int s = 1; s <= N_SUBJECTS; s++) subs[s].base.step(&subs[s].base); /* Stage 1 barrier */
    for (int s = 1; s <= N_SUBJECTS; s++) { /* Stage 2 program, record by record [ZT §3.2.2] */
        double sum_c = 0.0, n = 0.0;
        for (int r = 1; r <= N_SUBJECTS; r++)
            if (m->group[r] == m->group[s]) { sum_c += m->contribution[r]; n += 1.0; }
        m->profit[s] = ENDOWMENT - m->contribution[s] + EFFICIENCY * sum_c / n;
        m->total_profit[s] += m->profit[s];
    }
}

int main(int argc, char **argv) {
    bool replay = !(argc > 1 && strcmp(argv[1], "rule") == 0);
    if (!(zt_round(345.67, 20) == 340 && zt_round(2.5, 1) == 3 && zt_round(-2.5, 1) == -3 &&
          zt_rounddown(-3.6, 1) == -4 && zt_roundup(-3.6, 1) == -3 &&
          zt_mod(7, 3) == 1 && zt_mod(-7, 3) == -1)) { puts("numerics=FAIL"); return 1; }
    puts("numerics=PASS");

    static Model m;                       /* static storage: zero-initialized */
    Subject subs[N_SUBJECTS + 1];
    SubjectEndow endows[N_SUBJECTS + 1];
    for (int s = 1; s <= N_SUBJECTS; s++) {
        endows[s] = (SubjectEndow){ { &m, s }, { &m, s }, replay ? NULL : ba_rng_substream(0, 1000 + s) };
        subs[s] = (Subject){ { (uint64_t)s, true, &endows[s], subject_step }, s, replay };
    }
    for (int p = 0; p < PERIODS; p++) run_period(&m, subs);

    double checksum = 0.0, mean = 0.0;
    for (int s = 1; s <= N_SUBJECTS; s++) {
        if (replay) printf("S%d group=%d TotalProfit=%.6f\n", s, (int)m.group[s], m.total_profit[s]);
        checksum += m.total_profit[s];
        mean += m.total_profit[s] / N_SUBJECTS;
        if (endows[s].rng) ba_rng_free(endows[s].rng);
    }
    if (replay) {
        uint64_t bits; memcpy(&bits, &checksum, sizeof bits); /* exact IEEE-754 bit pattern */
        printf("checksum=%.6f\nchecksum_bits=0x%016llx\n", checksum, (unsigned long long)bits);
    }
    else printf("rule_mean_TotalProfit=%.6f\n", mean);
    return 0;
}
