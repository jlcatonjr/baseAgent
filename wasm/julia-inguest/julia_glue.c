/* wasm/julia-inguest/julia_glue.c — joins a Julia-subset core (<model>_subset.jl, lowered to wasm32 IR) to the shared
 * in-guest transport wasm/inguest/common/decider_transport.c, making a model-guest component (wit-model/
 * baseagent-model.wit). Build: wasm/scripts/build-inguest-julia.sh (component step); -DBA_GUEST_SEAM="<model>".
 *
 * Reader: whoever maintains the Julia in-guest components. The C and C++ components link the same transport, so
 * minting (one decider per agent id), the typed requests, --no-ask, single-use and the END-line capture are
 * shared code, not restated here.
 *
 * What this file adds:
 *  - The three seam functions the Julia cores call (in the component build their wasm-import attributes are
 *    stripped, so they resolve here instead of becoming host imports). Each sets the deciding agent, asks
 *    through the transport, and clears the agent:
 *      i_ask_zi(agent, role, lo, hi, bid, ask, ceiling, rule)   -> ba_decider_ask_zi    (index = price - lo, or -1)
 *      i_ask_ctx(agent, n, rule)   n option values at arena slot 16 -> ba_decider_ask_ctx  (rounds to %.4f there)
 *      i_ask_desc(agent, n, rule)  2n features (sugar, distance) at arena slot 16 -> ba_decider_ask_desc "sugdesc"
 *    Agent ids are the native conventions: zi trader aid (buyers 0-19, sellers 20-39); schelling and sugarscape
 *    the agent's creation index.
 *  - ba_guest_model_entry(argc, argv): parses --seed/--steps (native defaults), runs the Julia entry ba_jl_run,
 *    and emits the END line through ba_decider_end_printf, formatting each Float64 as Julia prints it (jl_repr).
 *    Any other argument is ignored, as the native --augmented entry ignores it, except a sugarscape --n other
 *    than 400 (the subset port is fixed at n = 400), which is an error.
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int32_t arena_base(void);                                   /* arena.c */
int32_t ba_jl_run(int32_t seed, int32_t steps);             /* the Julia entry (renamed by the build) */
void ba_decider_set_agent(uint64_t aid);                    /* decider_transport.c */
void ba_decider_clear_agent(void);
int ba_decider_ask_ctx(int n, const double *ctx, int rule_pick);
int ba_decider_ask_desc(int n, const char *tag, const int *feats, int nf, int rule_idx);
int ba_decider_ask_zi(const char *role, int lo, int hi, int bid, int ask, int ceiling);
int ba_decider_end_printf(const char *fmt, ...);
int ba_guest_model_entry(int argc, char **argv);
int32_t i_ask_zi(int32_t agent, int32_t role, int32_t lo, int32_t hi, int32_t bid, int32_t ask, int32_t ceil, int32_t rule);
int32_t i_ask_ctx(int32_t agent, int32_t n, int32_t rule);
int32_t i_ask_desc(int32_t agent, int32_t n, int32_t rule);

#define S_SEAM 16                                           /* arena slot of the ctx values / desc features */
#define MAX_OPTS 64

static int64_t slot_i(int k) { return ((const int64_t *)(uintptr_t)arena_base())[k]; }
static double slot_f(int k) { return ((const double *)(uintptr_t)arena_base())[k]; }

int32_t i_ask_zi(int32_t agent, int32_t role, int32_t lo, int32_t hi, int32_t bid, int32_t ask, int32_t ceil, int32_t rule) {
    (void)rule;                                             /* the native zi line carries no rule pick */
    ba_decider_set_agent((uint64_t)agent);
    int k = ba_decider_ask_zi(role == 0 ? "buyer" : "seller", lo, hi, bid, ask, ceil);
    ba_decider_clear_agent();
    return k;
}

int32_t i_ask_ctx(int32_t agent, int32_t n, int32_t rule) {
    if (n <= 0 || n > MAX_OPTS) return -1;
    double v[MAX_OPTS];
    for (int i = 0; i < n; ++i) v[i] = slot_f(S_SEAM + i);
    ba_decider_set_agent((uint64_t)agent);
    int k = ba_decider_ask_ctx(n, v, rule);
    ba_decider_clear_agent();
    return k;
}

int32_t i_ask_desc(int32_t agent, int32_t n, int32_t rule) {
    if (n <= 0 || n > MAX_OPTS) return -1;
    int f[2 * MAX_OPTS];
    for (int i = 0; i < 2 * n; ++i) f[i] = (int)slot_i(S_SEAM + i);
    ba_decider_set_agent((uint64_t)agent);
    int k = ba_decider_ask_desc(n, "sugdesc", f, 2, rule);
    ba_decider_clear_agent();
    return k;
}

/* Julia's repr(::Float64): the shortest digits that round-trip; plain notation when 1e-4 <= |x| < 1e6 (or x == 0),
 * otherwise "d.ddde<exp>" (e.g. 9.9e-5, 1.234567e6); integral plain values get ".0"; NaN / Inf / -Inf. Checked
 * against Julia 1.12 on boundary values by check-jl-repr.sh. `cap` must be at least 32. */
static void jl_repr(double x, char *out, size_t cap) {
    if (isnan(x)) { snprintf(out, cap, "NaN"); return; }
    if (isinf(x)) { snprintf(out, cap, "%s", x > 0 ? "Inf" : "-Inf"); return; }
    if (x == 0) { snprintf(out, cap, "%s", signbit(x) ? "-0.0" : "0.0"); return; }
    char e[40];
    int p;
    for (p = 1; p <= 17; ++p) {                             /* shortest %.{p-1}e that round-trips */
        snprintf(e, sizeof e, "%.*e", p - 1, x);
        if (strtod(e, NULL) == x) break;
    }
    const char *s = e; int neg = 0;
    if (*s == '-') { neg = 1; ++s; }
    char dig[24]; int nd = 0;
    for (; *s && *s != 'e'; ++s) if (*s != '.') dig[nd++] = *s;
    dig[nd] = 0;
    int ex = atoi(s + 1);                                   /* value = d.ddd x 10^ex */
    double a = x < 0 ? -x : x;
    char *o = out; size_t left = cap;
#define PUT(...) do { int w_ = snprintf(o, left, __VA_ARGS__); \
                         if (w_ < 0 || (size_t)w_ >= left) return; o += w_; left -= (size_t)w_; } while (0)
    if (neg) PUT("-");
    if (a >= 1e-4 && a < 1e6) {
        if (ex >= 0) {
            for (int i = 0; i <= ex; ++i) PUT("%c", i < nd ? dig[i] : '0');
            PUT(".");
            if (nd > ex + 1) PUT("%s", dig + ex + 1); else PUT("0");
        } else {
            PUT("0.");
            for (int i = 0; i < -ex - 1; ++i) PUT("0");
            PUT("%s", dig);
        }
    } else {
        PUT("%c.", dig[0]);
        if (nd > 1) PUT("%s", dig + 1); else PUT("0");
        PUT("e%d", ex);
    }
#undef PUT
}

static int arg_int(int argc, char **argv, const char *name, int dflt, int *ok) {
    for (int i = 1; i + 1 < argc; ++i)
        if (strcmp(argv[i], name) == 0) {
            char *end; long v = strtol(argv[i + 1], &end, 10);
            /* Negative seeds are rejected: the native port's UInt64(seed) throws on them anyway. */
            if (*end || v < 0 || v > INT32_MAX) { *ok = 0; return dflt; }
            return (int)v;
        }
    return dflt;
}

int ba_guest_model_entry(int argc, char **argv) {
    int ok = 1;
    int seed = arg_int(argc, argv, "--seed", 42, &ok);
    int steps = arg_int(argc, argv, "--steps", strcmp(BA_GUEST_SEAM, "zi") == 0 ? 25 : 40, &ok);
    if (strcmp(BA_GUEST_SEAM, "sugarscape") == 0 && arg_int(argc, argv, "--n", 400, &ok) != 400) return 3;
    if (!ok) return 2;
    ba_jl_run(seed, steps);
    char a[48], b[48], c[48], d[48];
    if (strcmp(BA_GUEST_SEAM, "zi") == 0) {
        jl_repr(slot_f(300), a, sizeof a); jl_repr(slot_f(301), b, sizeof b);
        jl_repr(slot_f(302), c, sizeof c); jl_repr(slot_f(303), d, sizeof d);
        ba_decider_end_printf("END ce_price=%s mean_price=%s efficiency=%s trades=%s", a, b, c, d);
    } else if (strcmp(BA_GUEST_SEAM, "schelling") == 0) {
        jl_repr(slot_f(8), a, sizeof a); jl_repr(slot_f(9), b, sizeof b);
        ba_decider_end_printf("END seg0=%s segF=%s", a, b);
    } else if (strcmp(BA_GUEST_SEAM, "sugarscape") == 0) {
        jl_repr(slot_f(9), b, sizeof b);
        ba_decider_end_printf("END population=%lld gini=%s", (long long)slot_i(8), b);
    } else {
        return 4;
    }
    return 0;
}
