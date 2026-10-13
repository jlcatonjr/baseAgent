/* market.c -- Experiment 1's v15 market, natively in C (integration plan item T4-3).
 *
 * Normative: docs/specs/cda-v15.spec.md. Behavioural reference: baseagent/markets/cda/ (model.py `_period_kevin`,
 * `_observed_step`; strategies.py; market.py) and baseagent/markets/cda/v15.py. Every random draw goes through rng.c
 * (CPython MT19937). Floating point: IEEE-754 binary64 in the order Python evaluates it; build with
 * -ffp-contract=off and without -ffast-math so no expression is fused or reassociated.
 *
 * Structure. The model owns the book, the quote mirror, the trade counter and every trader's state; ZIP traders react
 * to the public "shout" feed (a trade at its price on the standing side, or a quote that stands), GD traders keep the
 * public message history. Every GD trader in an arm receives the same public events from construction on, so their
 * histories are identical: one shared history stands for all of them (the Python reference keeps one copy per trader;
 * spec §6.4 describes the shared list Kevin's driver keeps). */
#include "market.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hashes.h"
#include "pyrepr.h"
#include "rng.h"

/* ------------------------------------------------------------------ string buffer */
void sb_init(sbuf *b) { b->cap = 1 << 16; b->n = 0; b->s = malloc(b->cap); if (!b->s) exit(3); }
void sb_free(sbuf *b) { free(b->s); b->s = NULL; b->n = b->cap = 0; }
void sb_put(sbuf *b, const char *s, size_t n) {
    if (b->n + n + 1 > b->cap) {
        while (b->n + n + 1 > b->cap) b->cap *= 2;
        b->s = realloc(b->s, b->cap);
        if (!b->s) { fprintf(stderr, "out of memory\n"); exit(3); }
    }
    memcpy(b->s + b->n, s, n); b->n += n; b->s[b->n] = 0;
}
void sb_puts(sbuf *b, const char *s) { sb_put(b, s, strlen(s)); }
static void sb_int(sbuf *b, long long v) { char t[32]; int n = snprintf(t, sizeof t, "%lld", v); sb_put(b, t, (size_t)n); }
static void sb_intn(sbuf *b, int has, long long v) { if (has) sb_int(b, v); else sb_puts(b, "null"); }
static void sb_float(sbuf *b, double v) { char t[40]; int n = py_float_repr(v, t); sb_put(b, t, (size_t)n); }

/* ------------------------------------------------------------------ parameters (spec §2) */
enum { PERIODS = 5, TURNS = 20, QUIESCENCE = 8, GRID_LOW = 10, INITIAL_WEALTH = 100, NB = 15, NT = 30 };
static const char *WORLD_NAMES[3] = {"symmetric", "steep", "lopsided"};
static const int WORLD_VALUES[3][NB] = {
    {110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12},
    {110, 95, 80, 65, 50, 47, 44, 41, 38, 35, 32, 29, 26, 23, 20},
    {110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12}};
static const int WORLD_COSTS[3][NB] = {
    {10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108},
    {10, 25, 40, 55, 70, 73, 76, 79, 82, 85, 88, 91, 94, 97, 100},
    {10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38}};

enum { P_ZI, P_TAKE, P_ZIP, P_GD };
typedef struct {
    const char *label, *policy; int pol, unconstrained;
    const char *zip_learning; int posted; int tuned;
} arm_def;
static const arm_def ARMS[7] = {
    {"ZI-C", "zi", P_ZI, 0, NULL, 0, 0},       {"ZI-U", "zi", P_ZI, 1, NULL, 0, 0},
    {"TAKE", "take", P_TAKE, 0, NULL, 0, 0},   {"ZIP", "zip", P_ZIP, 0, "latent", 0, 0},
    {"ZIP-posted", "zip", P_ZIP, 0, "posted", 1, 0}, {"ZIP-tuned", "zip", P_ZIP, 0, "latent", 0, 1},
    {"GD", "gd", P_GD, 0, NULL, 0, 0}};
/* beta_lo, beta_hi, gamma_lo, gamma_hi, m_lo, m_hi, cr, ca */
typedef struct { double beta_lo, beta_hi, gamma_lo, gamma_hi, m_lo, m_hi, cr, ca; } zip_params;
static const zip_params ZIP_PUBLISHED = {0.1, 0.5, 0.0, 0.1, 0.05, 0.35, 0.05, 0.05};
static const zip_params ZIP_TUNED = {0.09931934366455454, 0.15430917194595967, 0.09410636327257658,
                                     0.1420406940239633, 0.025620849224528078, 0.11793171767758118,
                                     0.03461330719729248, 4.2764120994758725};

int v15_world_index(const char *w) {
    for (int i = 0; i < 3; i++) if (!strcmp(w, WORLD_NAMES[i])) return i;
    return -1;
}
int v15_arm_index(const char *a) {
    for (int i = 0; i < 7; i++) if (!strcmp(a, ARMS[i].label)) return i;
    return -1;
}

/* ------------------------------------------------------------------ state */
enum { BID = 0, ASK = 1 };
enum { ST_PENDING = 0, ST_ACCEPTED = 1, ST_REJECTED = 2 };

typedef struct {
    mt_rng rng;
    int seller, val, lo, hi;          /* role, valuation, legal range */
    int menu[128], nmenu;
    int active, has_fill, fill, surplus;
    long long wealth;
    double margin, beta, gamma, prev; /* ZIP */
} trader;

typedef struct { int side, price, status, episode; } gd_msg;

typedef struct {
    const arm_def *arm; const zip_params *zp;
    int Q;                             /* < 0: no cap */
    long long seed;
    trader t[NT];
    mt_rng model_rng;
    /* book */
    int has_bid, bid_p, bid_o, has_ask, ask_p, ask_o;
    int book_qid[2];                   /* the quote-id mirror, -1 when empty */
    int ntrans;                        /* this period's transactions */
    int nquotes, ntrades;              /* run-wide quote and trade ids */
    long oid;
    /* GD's public message history (shared; see the header comment) */
    gd_msg *msgs; int nmsgs, capmsgs;
    int *msg_of_qid; int capq;         /* qid -> message index, -1 */
    int trades_so_far;
    /* stream */
    sbuf *out; long nev;
} run_state;

/* ------------------------------------------------------------------ events */
static void ev_begin(run_state *R) { sb_puts(R->out, R->nev ? ",{" : "{"); }

static void put_book(run_state *R) {
    sbuf *o = R->out;
    sb_puts(o, "[");
    sb_intn(o, R->has_bid, R->bid_p); sb_puts(o, ",");
    sb_intn(o, R->has_bid, R->bid_o); sb_puts(o, ",");
    sb_intn(o, R->has_ask, R->ask_p); sb_puts(o, ",");
    sb_intn(o, R->has_ask, R->ask_o); sb_puts(o, "]");
}

/* ------------------------------------------------------------------ menus (spec §3) */
static int ceil_div(int a, int b) { return a >= 0 ? (a + b - 1) / b : -((-a) / b); }
static int floor_div(int a, int b) { return a >= 0 ? a / b : -((-a + b - 1) / b); }
static void build_menu(trader *tr, int step) {
    int k0 = ceil_div(tr->lo - GRID_LOW, step), k1 = floor_div(tr->hi - GRID_LOW, step);
    tr->nmenu = 0;
    for (int k = k0; k <= k1; k++) {
        if (tr->nmenu >= 128) { fprintf(stderr, "menu overflow\n"); exit(3); }
        tr->menu[tr->nmenu++] = GRID_LOW + k * step;
    }
    if (!tr->nmenu) { fprintf(stderr, "empty menu\n"); exit(3); }
}

/* ------------------------------------------------------------------ ZIP (spec §6.3) */
static double zip_latent(const trader *tr) { return (double)tr->val * (1.0 + tr->margin); }
static int zip_posted(const trader *tr) {
    double p = zip_latent(tr);
    /* min(max(latent, lo), hi) */
    if ((double)tr->lo > p) p = (double)tr->lo;
    if ((double)tr->hi < p) p = (double)tr->hi;
    int best = tr->menu[0]; double bd = 0; int first = 1;
    for (int i = 0; i < tr->nmenu; i++) {           /* ascending: the first minimum is the lower price */
        double d = (double)tr->menu[i] - p; if (d < 0) d = -d;
        if (first || d < bd) { best = tr->menu[i]; bd = d; first = 0; }
    }
    return best;
}
static double zip_price(const run_state *R, const trader *tr) {
    return R->arm->posted ? (double)zip_posted(tr) : zip_latent(tr);
}
static void zip_alter(const run_state *R, trader *tr, double target) {
    double p = zip_price(R, tr);
    double change = (1.0 - tr->gamma) * tr->beta * (target - p) + tr->gamma * tr->prev;
    tr->prev = change;
    double nw = (p + change) / (double)tr->val - 1.0;
    if (!tr->seller) { if (-1.0 <= nw && nw < 0.0) tr->margin = nw; }
    else if (nw > 0.0) tr->margin = nw;
}
static double zip_up(const run_state *R, trader *tr, double x) {
    double r1 = mt_random(&tr->rng);
    double a = x * (1.0 + R->zp->cr * r1);
    double r2 = mt_random(&tr->rng);
    return a + R->zp->ca * r2;
}
static double zip_down(const run_state *R, trader *tr, double x) {
    double r1 = mt_random(&tr->rng);
    double a = x * (1.0 - R->zp->cr * r1);
    double r2 = mt_random(&tr->rng);
    return a - R->zp->ca * r2;
}
/* One public shout to every ZIP trader, in id order: `accepted` with the standing side and the trade price, or a
 * quote that stood on `side` at `q`. */
static void zip_feed(run_state *R, int accepted, int side, double q) {
    for (int i = 0; i < NT; i++) {
        trader *tr = &R->t[i];
        double p = zip_price(R, tr);
        int avail = tr->active && !tr->has_fill;
        if (tr->seller) {
            if (accepted) {
                if (p <= q) zip_alter(R, tr, zip_up(R, tr, q));
                else if (side == BID && avail && p >= q) zip_alter(R, tr, zip_down(R, tr, q));
            } else if (side == ASK && avail && p >= q) zip_alter(R, tr, zip_down(R, tr, q));
        } else {
            if (accepted) {
                if (p >= q) zip_alter(R, tr, zip_down(R, tr, q));
                else if (side == ASK && avail && p <= q) zip_alter(R, tr, zip_up(R, tr, q));
            } else if (side == BID && avail && p <= q) zip_alter(R, tr, zip_up(R, tr, q));
        }
    }
}

/* ------------------------------------------------------------------ GD (spec §6.4) */
static void gd_resolve(run_state *R, int qid, int status) {
    if (qid < 0 || qid >= R->capq) return;
    int m = R->msg_of_qid[qid];
    if (m >= 0) R->msgs[m].status = status;
}
static void gd_new_msg(run_state *R, int qid, int side, int price) {
    if (R->nmsgs == R->capmsgs) {
        R->capmsgs = R->capmsgs ? 2 * R->capmsgs : 1024;
        R->msgs = realloc(R->msgs, sizeof(gd_msg) * (size_t)R->capmsgs);
        if (!R->msgs) exit(3);
    }
    while (qid >= R->capq) {
        int nc = R->capq ? 2 * R->capq : 1024;
        R->msg_of_qid = realloc(R->msg_of_qid, sizeof(int) * (size_t)nc);
        if (!R->msg_of_qid) exit(3);
        for (int i = R->capq; i < nc; i++) R->msg_of_qid[i] = -1;
        R->capq = nc;
    }
    R->msgs[R->nmsgs] = (gd_msg){side, price, ST_PENDING, R->trades_so_far};
    R->msg_of_qid[qid] = R->nmsgs++;
}
/* The window: indices of messages with episode >= trades_so_far - 5 and a resolved status, in creation order. */
static int gd_window(const run_state *R, int **W, int *capW) {
    int lo = R->trades_so_far - 5, n = 0;
    if (*capW < R->nmsgs + 1) { *capW = R->nmsgs + 1024; *W = realloc(*W, sizeof(int) * (size_t)*capW); if (!*W) exit(3); }
    for (int i = 0; i < R->nmsgs; i++)
        if (R->msgs[i].episode >= lo && R->msgs[i].status != ST_PENDING) (*W)[n++] = i;
    return n;
}
static double gd_belief(const run_state *R, int seller, int x, const int *W, int nW) {
    int num = 0, rej = 0;
    for (int k = 0; k < nW; k++) {
        const gd_msg *m = &R->msgs[W[k]];
        if (seller) {
            if ((m->side == ASK && m->status == ST_ACCEPTED && m->price >= x) || (m->side == BID && m->price >= x)) num++;
            if (m->side == ASK && m->status == ST_REJECTED && m->price <= x) rej++;
        } else {
            if ((m->side == BID && m->status == ST_ACCEPTED && m->price <= x) || (m->side == ASK && m->price <= x)) num++;
            if (m->side == BID && m->status == ST_REJECTED && m->price >= x) rej++;
        }
    }
    int den = num + rej;
    return den ? (double)num / (double)den : 0.0;
}
static void gd_fingerprint(const run_state *R, const int *W, int nW, char out[17]) {
    sha1_ctx c; sha1_init(&c);
    char t[64];
    for (int k = 0; k < nW; k++) {
        const gd_msg *m = &R->msgs[W[k]];
        int n = snprintf(t, sizeof t, "%s%c%d%c%d", k ? "," : "", m->side == BID ? 'b' : 'a', m->price,
                         m->status == ST_ACCEPTED ? 'a' : (m->status == ST_REJECTED ? 'r' : 'p'), m->episode);
        sha1_update(&c, t, (size_t)n);
    }
    uint8_t d[20]; sha1_final(&c, d);
    char hex[41]; hex_lower(d, 20, hex);
    memcpy(out, hex, 16); out[16] = 0;
}

/* ------------------------------------------------------------------ strategies */
static int quote_zi(trader *tr) { return tr->menu[mt_randint(&tr->rng, 0, tr->nmenu - 1)]; }

static int quote_take(run_state *R, trader *tr) {
    if (!tr->seller && R->has_ask && R->ask_p < tr->val) return R->ask_p;
    if (tr->seller && R->has_bid && R->bid_p > tr->val) return R->bid_p;
    return quote_zi(tr);
}

static int quote_gd(run_state *R, trader *tr, const int *W, int nW) {
    int n = tr->nmenu, v = tr->val;
    double ev[128]; int has[128], cross[128];
    for (int i = 0; i < n; i++) {
        int x = tr->menu[i];
        cross[i] = 0;
        if (!tr->seller) {
            if (R->has_ask && x >= R->ask_p) { ev[i] = (double)(v - R->ask_p); has[i] = 1; cross[i] = 1; }
            else if (R->has_bid && x <= R->bid_p) { ev[i] = 0.0; has[i] = 1; }
            else if (nW) { ev[i] = (double)(v - x) * gd_belief(R, 0, x, W, nW); has[i] = 1; }
            else has[i] = 0;
        } else {
            if (R->has_bid && x <= R->bid_p) { ev[i] = (double)(R->bid_p - v); has[i] = 1; cross[i] = 1; }
            else if (R->has_ask && x >= R->ask_p) { ev[i] = 0.0; has[i] = 1; }
            else if (nW) { ev[i] = (double)(x - v) * gd_belief(R, 1, x, W, nW); has[i] = 1; }
            else has[i] = 0;
        }
    }
    if (!nW) {                                       /* cold start: strictly profitable crossings only */
        int any = 0;
        for (int i = 0; i < n; i++) {
            int keep = cross[i] && ev[i] > 0;
            if (!keep) has[i] = 0; else any = 1;
        }
        if (!any) return quote_zi(tr);
    }
    int best = -1; double bv = 0;
    for (int k = 0; k < n; k++) {
        int i = tr->seller ? k : n - 1 - k;            /* buyer: descending price; seller: ascending */
        if (!has[i]) continue;
        if (best < 0 || ev[i] > bv + 1e-12) { best = i; bv = ev[i]; }
    }
    return tr->menu[best];
}

/* ------------------------------------------------------------------ one decision opportunity (spec §5, §5.1) */
static void settle(trader *tr, int price) {
    tr->surplus = tr->seller ? price - tr->val : tr->val - price;
    tr->active = 0;
}

static void observed_step(run_state *R, int aid, int p, int t, int slot, int **W, int *capW) {
    trader *tr = &R->t[aid];
    sbuf *o = R->out;
    if (!tr->active) return;
    if (tr->has_fill) {
        settle(tr, tr->fill);
        ev_begin(R);
        sb_puts(o, "\"a\":"); sb_int(o, aid);
        sb_puts(o, ",\"e\":"); sb_int(o, R->nev);
        sb_puts(o, ",\"k\":\"book\",\"p\":"); sb_int(o, p);
        sb_puts(o, ",\"price\":"); sb_int(o, tr->fill);
        sb_puts(o, ",\"s\":"); sb_int(o, slot);
        sb_puts(o, ",\"t\":"); sb_int(o, t);
        sb_puts(o, ",\"when\":\"turn\"}");
        R->nev++;
        return;
    }
    R->oid++;
    int side = tr->seller ? ASK : BID, other = 1 - side;
    /* context, captured before the decision */
    char bk[96];
    {
        sbuf tmp; tmp.s = bk; tmp.n = 0; tmp.cap = sizeof bk;   /* no growth needed: < 96 bytes */
        sbuf *save = R->out; R->out = &tmp; put_book(R); R->out = save;
    }
    int n_before = R->ntrans;
    char st[128]; st[0] = 0;
    int nW = 0;
    if (R->arm->pol == P_ZIP) {
        char m[40], pv[40];
        py_float_repr(tr->margin, m); py_float_repr(tr->prev, pv);
        snprintf(st, sizeof st, "{\"margin\":%s,\"prev\":%s}", m, pv);
    } else if (R->arm->pol == P_GD) {
        nW = gd_window(R, W, capW);
        char fp[17]; gd_fingerprint(R, *W, nW, fp);
        snprintf(st, sizeof st, "{\"fp\":\"%s\",\"window\":%d}", fp, nW);
    }
    int same_pre = R->book_qid[side];
    /* the decision */
    int x;
    switch (R->arm->pol) {
        case P_ZI: x = quote_zi(tr); break;
        case P_TAKE: x = quote_take(R, tr); break;
        case P_ZIP: x = zip_posted(tr); break;
        default: x = quote_gd(R, tr, *W, nW); break;
    }
    /* submission (spec §4, §5.1) */
    int qid = R->nquotes++;
    int outcome; /* 0 trade, 1 stand, 2 ignore */
    int price = 0, opp_qid = -1, tid = -1, buyer = -1, sellr = -1;
    if (side == BID) {
        if (R->has_ask && x >= R->ask_p) { outcome = 0; price = R->ask_p; buyer = aid; sellr = R->ask_o; }
        else if (!R->has_bid || x > R->bid_p) { outcome = 1; R->has_bid = 1; R->bid_p = x; R->bid_o = aid; }
        else outcome = 2;
    } else {
        if (R->has_bid && x <= R->bid_p) { outcome = 0; price = R->bid_p; buyer = R->bid_o; sellr = aid; }
        else if (!R->has_ask || x < R->ask_p) { outcome = 1; R->has_ask = 1; R->ask_p = x; R->ask_o = aid; }
        else outcome = 2;
    }
    if (outcome == 0) {
        opp_qid = R->book_qid[other];
        int same_qid = R->book_qid[side];
        R->t[buyer].has_fill = 1; R->t[buyer].fill = price;
        R->t[sellr].has_fill = 1; R->t[sellr].fill = price;
        R->ntrans++;
        R->has_bid = R->has_ask = 0;
        tid = R->ntrades++;
        R->book_qid[BID] = R->book_qid[ASK] = -1;
        /* public events: resolve(standing, accepted), resolve(cleared, rejected), shout(accepted) */
        if (R->arm->pol == P_GD) {
            gd_resolve(R, opp_qid, ST_ACCEPTED);
            gd_resolve(R, same_qid, ST_REJECTED);
            R->trades_so_far++;
        } else if (R->arm->pol == P_ZIP) {
            zip_feed(R, 1, other, (double)price);
        }
        settle(tr, price);                           /* the crossing trader books at once */
    } else if (outcome == 1) {
        int same_qid = R->book_qid[side];
        R->book_qid[side] = qid;
        if (R->arm->pol == P_GD) {
            gd_resolve(R, same_qid, ST_REJECTED);     /* displaced */
            gd_new_msg(R, qid, side, x);
        } else if (R->arm->pol == P_ZIP) {
            zip_feed(R, 0, side, (double)x);
        }
    }
    /* the opp event, keys sorted: a bk d e k n o oid p q r s st t tr who x */
    ev_begin(R);
    sb_puts(o, "\"a\":"); sb_int(o, aid);
    sb_puts(o, ",\"bk\":"); sb_puts(o, bk);
    sb_puts(o, ",\"d\":"); sb_int(o, x);
    sb_puts(o, ",\"e\":"); sb_int(o, R->nev);
    sb_puts(o, ",\"k\":\"opp\",\"n\":"); sb_int(o, n_before);
    sb_puts(o, outcome == 0 ? ",\"o\":\"trade\"" : outcome == 1 ? ",\"o\":\"stand\"" : ",\"o\":\"ignore\"");
    sb_puts(o, ",\"oid\":"); sb_int(o, R->oid);
    sb_puts(o, ",\"p\":"); sb_int(o, p);
    sb_puts(o, ",\"q\":"); sb_int(o, qid);
    sb_puts(o, ",\"r\":null,\"s\":"); sb_int(o, slot);
    if (st[0]) { sb_puts(o, ",\"st\":"); sb_puts(o, st); }
    sb_puts(o, ",\"t\":"); sb_int(o, t);
    if (outcome == 0) {
        sb_puts(o, ",\"tr\":{\"booked_now\":"); sb_int(o, aid);
        sb_puts(o, ",\"buyer\":"); sb_int(o, buyer);
        sb_puts(o, ",\"cl\":"); sb_intn(o, same_pre >= 0, same_pre);
        sb_puts(o, ",\"price\":"); sb_int(o, price);
        sb_puts(o, ",\"seller\":"); sb_int(o, sellr);
        sb_puts(o, ",\"sq\":"); sb_intn(o, opp_qid >= 0, opp_qid);
        sb_puts(o, ",\"tid\":"); sb_int(o, tid);
        sb_puts(o, "}");
    }
    sb_puts(o, ",\"who\":\"rule\"");
    if (outcome == 1) { sb_puts(o, ",\"x\":"); sb_intn(o, same_pre >= 0, same_pre); }
    sb_puts(o, "}");
    R->nev++;
}

/* ------------------------------------------------------------------ one run */
long v15_run(int world, int arm, int Q, long long seed, int grid_step, sbuf *out, size_t *code_at) {
    run_state *R = calloc(1, sizeof *R);
    if (!R) exit(3);
    R->arm = &ARMS[arm];
    R->zp = R->arm->tuned ? &ZIP_TUNED : &ZIP_PUBLISHED;
    R->Q = Q; R->seed = seed; R->out = out;
    R->book_qid[BID] = R->book_qid[ASK] = -1;
    mt_seed_int(&R->model_rng, seed);
    const int c_min = 10, v_max = 110;               /* min(costs), max(values) in every world */
    for (int i = 0; i < NT; i++) {
        trader *tr = &R->t[i];
        tr->seller = i >= NB;
        tr->val = tr->seller ? WORLD_COSTS[world][i - NB] : WORLD_VALUES[world][i];
        if (R->arm->unconstrained) { tr->lo = c_min; tr->hi = v_max; }
        else if (!tr->seller) { tr->lo = c_min; tr->hi = tr->val; }
        else { tr->lo = tr->val; tr->hi = v_max; }
        build_menu(tr, grid_step);
        tr->wealth = INITIAL_WEALTH;
        mt_seed_substream(&tr->rng, seed, i);
        if (R->arm->pol == P_ZIP) {                  /* ZIP's initial draws: margin, beta, gamma */
            const zip_params *z = R->zp;
            double mg = z->m_lo + (z->m_hi - z->m_lo) * mt_random(&tr->rng);
            tr->beta = z->beta_lo + (z->beta_hi - z->beta_lo) * mt_random(&tr->rng);
            tr->gamma = z->gamma_lo + (z->gamma_hi - z->gamma_lo) * mt_random(&tr->rng);
            tr->prev = 0.0;
            tr->margin = tr->seller ? mg : -mg;
        }
    }
    /* start: Q arm code descending e grid_step k periods seed world */
    sb_puts(out, "[{\"Q\":"); sb_intn(out, Q >= 0, Q);
    sb_puts(out, ",\"arm\":{\"label\":\""); sb_puts(out, R->arm->label);
    sb_puts(out, "\",\"policy\":\""); sb_puts(out, R->arm->policy);
    sb_puts(out, R->arm->unconstrained ? "\",\"unconstrained\":true" : "\",\"unconstrained\":false");
    if (R->arm->pol == P_ZIP) {
        const zip_params *z = R->zp;
        sb_puts(out, ",\"zip_learning\":\""); sb_puts(out, R->arm->zip_learning);
        sb_puts(out, "\",\"zip_params\":{\"beta_hi\":"); sb_float(out, z->beta_hi);
        sb_puts(out, ",\"beta_lo\":"); sb_float(out, z->beta_lo);
        sb_puts(out, ",\"ca\":"); sb_float(out, z->ca);
        sb_puts(out, ",\"cr\":"); sb_float(out, z->cr);
        sb_puts(out, ",\"gamma_hi\":"); sb_float(out, z->gamma_hi);
        sb_puts(out, ",\"gamma_lo\":"); sb_float(out, z->gamma_lo);
        sb_puts(out, ",\"m_hi\":"); sb_float(out, z->m_hi);
        sb_puts(out, ",\"m_lo\":"); sb_float(out, z->m_lo);
        sb_puts(out, "}");
    }
    sb_puts(out, "},\"code\":");
    *code_at = out->n;
    sb_puts(out, "null,\"descending\":false,\"e\":0,\"grid_step\":"); sb_int(out, grid_step);
    sb_puts(out, ",\"k\":\"start\",\"periods\":"); sb_int(out, PERIODS);
    sb_puts(out, ",\"seed\":"); sb_int(out, seed);
    sb_puts(out, ",\"world\":\""); sb_puts(out, WORLD_NAMES[world]); sb_puts(out, "\"}");
    R->nev = 1;

    int *W = NULL, capW = 0;
    for (int p = 0; p < PERIODS; p++) {
        ev_begin(R);
        sb_puts(out, "\"e\":"); sb_int(out, R->nev); sb_puts(out, ",\"k\":\"pstart\",\"p\":"); sb_int(out, p);
        sb_puts(out, "}"); R->nev++;
        /* reset the market and every trader (the book and the mirror are already empty after the last expiry) */
        R->has_bid = R->has_ask = 0; R->ntrans = 0;
        for (int i = 0; i < NT; i++) { R->t[i].active = 1; R->t[i].surplus = 0; R->t[i].has_fill = 0; }
        int stale = 0, ticks = 0;
        const char *stop = "turn_limit";
        for (int t = 0; t < TURNS; t++) {
            int before = R->ntrans;
            int order[NT];
            for (int i = 0; i < NT; i++) order[i] = i;
            mt_shuffle_int(&R->model_rng, order, NT);
            ev_begin(R);
            sb_puts(out, "\"e\":"); sb_int(out, R->nev); sb_puts(out, ",\"k\":\"turn\",\"order\":[");
            for (int i = 0; i < NT; i++) { if (i) sb_puts(out, ","); sb_int(out, order[i]); }
            sb_puts(out, "],\"p\":"); sb_int(out, p); sb_puts(out, ",\"t\":"); sb_int(out, t); sb_puts(out, "}");
            R->nev++;
            int hit_cap = 0;
            for (int s = 0; s < NT; s++) {
                observed_step(R, order[s], p, t, s, &W, &capW);
                if (R->Q >= 0 && R->ntrans >= R->Q) { hit_cap = 1; break; }
            }
            ticks++;
            if (hit_cap) { stop = "capacity"; break; }
            if (R->ntrans == before) {
                stale++;
                if (stale >= QUIESCENCE && !R->has_bid && !R->has_ask) { stop = "quiet"; break; }
            } else stale = 0;
        }
        /* end of period: the pre-expiry book, expiry (bid side first), settlement, wealth */
        char pre[96];
        { sbuf tmp; tmp.s = pre; tmp.n = 0; tmp.cap = sizeof pre; sbuf *save = R->out; R->out = &tmp; put_book(R); R->out = save; }
        int expired[2], nexp = 0;
        for (int sd = BID; sd <= ASK; sd++) if (R->book_qid[sd] >= 0) expired[nexp++] = R->book_qid[sd];
        R->book_qid[BID] = R->book_qid[ASK] = -1;
        R->has_bid = R->has_ask = 0;
        if (R->arm->pol == P_GD) for (int k = 0; k < nexp; k++) gd_resolve(R, expired[k], ST_REJECTED);
        for (int i = 0; i < NT; i++) {
            trader *tr = &R->t[i];
            if (tr->has_fill && tr->active) {
                settle(tr, tr->fill);
                ev_begin(R);
                sb_puts(out, "\"a\":"); sb_int(out, i);
                sb_puts(out, ",\"e\":"); sb_int(out, R->nev);
                sb_puts(out, ",\"k\":\"book\",\"p\":"); sb_int(out, p);
                sb_puts(out, ",\"price\":"); sb_int(out, tr->fill);
                sb_puts(out, ",\"s\":null,\"t\":null,\"when\":\"end\"}");
                R->nev++;
            }
        }
        for (int i = 0; i < NT; i++) R->t[i].wealth += R->t[i].surplus;
        ev_begin(R);
        sb_puts(out, "\"bk\":"); sb_puts(out, pre);
        sb_puts(out, ",\"e\":"); sb_int(out, R->nev);
        sb_puts(out, ",\"expired\":[");
        for (int k = 0; k < nexp; k++) { if (k) sb_puts(out, ","); sb_int(out, expired[k]); }
        sb_puts(out, "],\"k\":\"pend\",\"p\":"); sb_int(out, p);
        sb_puts(out, ",\"stop\":\""); sb_puts(out, stop);
        sb_puts(out, "\",\"ticks\":"); sb_int(out, ticks);
        sb_puts(out, ",\"trades\":"); sb_int(out, R->ntrans);
        sb_puts(out, "}");
        R->nev++;
    }
    ev_begin(R);
    sb_puts(out, "\"e\":"); sb_int(out, R->nev); sb_puts(out, ",\"k\":\"end\",\"wealth\":[");
    for (int i = 0; i < NT; i++) { if (i) sb_puts(out, ","); sb_int(out, R->t[i].wealth); }
    sb_puts(out, "]}]");
    R->nev++;
    long nev = R->nev;
    free(W); free(R->msgs); free(R->msg_of_qid); free(R);
    return nev;
}
