#ifndef BA_AUGMENTED_H
#define BA_AUGMENTED_H
/* ================================================================================================
 * ba_augmented.h — the Route-C AUGMENTED decision seam (native-LLM mediation over stdio).
 *
 * When a native model is run with `--augmented`, each per-agent DISCRETE choice is mediated by a HOST
 * over stdio instead of taken by the rule (the agent's own RNG). Mediation stays host-side (POLA): the
 * binary itself never reaches a provider — it only asks the host for an index and FAILS CLOSED to the
 * rule on any error. This mirrors, for native ports, exactly what wasm/demo/model-hosts.mjs does for the
 * WASM guests via the `model-access` seam.
 *
 * Wire protocol (line-oriented; in --augmented mode the trace is NOT streamed to stdout, so stdout
 * carries only these lines; the rich-context and described variants below end their line with
 * " rule <k>", the rule's own pick, which the host strips before prompting and uses only to score
 * accuracy — wasm/demo/decision-accuracy.mjs):
 *     binary -> host:  "ASK <n>\n"     n = number of legal options; the agent will use an index in [0,n)
 *     host -> binary:  "<idx>\n"       0 <= idx < n to choose that option; -1 or anything unparseable /
 *                                      out-of-range / EOF  => the binary uses the RULE (fail-closed)
 *
 * PARITY: the caller ALWAYS draws its rule pick first (so the RNG stream is identical to a deterministic
 * run), then passes it here as `rule_pick`. With the host absent or every answer a fallback, an augmented
 * run is byte-identical to the deterministic run — the augmentation can only ever REPLACE a pick, never
 * perturb the stream.
 *
 * TRANSPORT SWITCH (in-guest components; plan tmp/by-week/2026-W40/wasm-inguest-ccpp.plan.md). Compiled with
 * -DBA_TRANSPORT_DECIDER, each pick_* below keeps its guards, its arguments and its fail-closed range check, but
 * instead of printing the ASK line and reading stdin it calls the shared in-guest transport
 * (wasm/inguest/common/decider_transport.c), which builds the TYPED request of wit-model/baseagent-model.wit
 * (ctx values pre-rounded to their %.4f value; descriptor features as integral f64; zi as a zi-quote) and asks the
 * current agent's decider handle (agent id = the ba_agent.aid the scheduler is stepping; core/ba_core.c). The END
 * metrics line goes through BA_END_PRINTF, which is printf natively and captures the line as run()'s return value
 * in the guest, so stdout never carries protocol there. WITHOUT the switch (every native build) the preprocessed
 * token stream of every model is unchanged (BA_END_PRINTF expands to printf), so native binaries are identical.
 * ============================================================================================ */
#include <stdio.h>
#include <stdlib.h>

#ifdef BA_TRANSPORT_DECIDER
/* In-guest transport (wasm/inguest/common/decider_transport.c). Each returns the host's index in [0,n), or -1 =
 * use the rule (malformed request, refused handle, budget, revocation, backend failure, or --no-ask). */
int ba_decider_ask_ctx(int n, const double *ctx, int rule_pick);
int ba_decider_ask_desc(int n, const char *tag, const int *feats, int nf, int rule_idx);
int ba_decider_ask_zi(const char *role, int lo, int hi, int bid, int ask, int ceiling);
int ba_decider_end_printf(const char *fmt, ...);   /* captures the END line; returns chars formatted */
#define BA_END_PRINTF ba_decider_end_printf
#else
#define BA_END_PRINTF printf
#endif

static int BA_AUGMENTED = 0;                       /* set by --augmented; 0 => this header is inert */

static void ba_augmented_set(int on) { BA_AUGMENTED = on; }
static int  ba_augmented_on(void)    { return BA_AUGMENTED; }

/* Return the chosen index in [0,n): the host's pick when augmented + valid, else `rule_pick`. */
static int ba_augmented_pick(int n, int rule_pick) {
    if (!BA_AUGMENTED || n <= 0) return rule_pick;
#ifdef BA_TRANSPORT_DECIDER
    return rule_pick;   /* a bare "ASK <n>" has no typed form in wit-model (no battery call site uses it): rule */
#else
    printf("ASK %d\n", n);
    fflush(stdout);
    char buf[64];
    if (!fgets(buf, sizeof buf, stdin)) return rule_pick;      /* EOF -> fail closed */
    char *end = NULL;
    long v = strtol(buf, &end, 10);
    if (end == buf) return rule_pick;                          /* unparseable -> fail closed */
    if (v < 0 || v >= n) return rule_pick;                     /* -1 / out-of-range -> fail closed */
    return (int)v;
#endif
}

/* Rich-context variant: emit "ASK <n> <ctx0> <ctx1> ... <ctx_{n-1}>" so the HOST can build a prompt that
 * lists each option with its pre-computed value (e.g. schelling same-kind fraction, sugarscape sugar),
 * IDENTICAL to the WASM host's rich prompt. The host still replies a single index; fail-closed to the
 * rule. `ctx` has `n` doubles (one per option). The host chooses rich vs minimal — the binary always
 * emits the context. */
static int ba_augmented_pick_ctx(int n, int rule_pick, const double *ctx) {
    if (!BA_AUGMENTED || n <= 0) return rule_pick;
#ifdef BA_TRANSPORT_DECIDER
    long v = ba_decider_ask_ctx(n, ctx, rule_pick);
    if (v < 0 || v >= n) return rule_pick;
    return (int)v;
#else
    printf("ASK %d", n);
    for (int i = 0; i < n; ++i) printf(" %.4f", ctx[i]);
    printf(" rule %d\n", rule_pick);   /* the rule's own pick, for the host's accuracy score (never prompted) */
    fflush(stdout);
    char buf[64];
    if (!fgets(buf, sizeof buf, stdin)) return rule_pick;
    char *end = NULL;
    long v = strtol(buf, &end, 10);
    if (end == buf || v < 0 || v >= n) return rule_pick;
    return (int)v;
#endif
}

/* Numeric-decision variant (e.g. a ZI bid/ask PRICE): route a value in [lo,hi] through the SAME index
 * protocol (n = hi-lo+1, index = value-lo). `rule_value` is the value the rule drew (parity); returns the
 * host's chosen value when valid, else `rule_value`. */
static int ba_augmented_pick_range(int lo, int hi, int rule_value) {
    if (!BA_AUGMENTED || hi < lo) return rule_value;
    int n = hi - lo + 1;
    int rule_idx = rule_value - lo;
    if (rule_idx < 0) rule_idx = 0;
    if (rule_idx >= n) rule_idx = n - 1;
    return lo + ba_augmented_pick(n, rule_idx);
}

/* NODE-UP zi conformity: emit "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>" so the HOST builds the
 * SAME role-framed price prompt python does (models/zi_traders.py::_choose_price); the host replies
 * index = price-lo, so this returns the chosen PRICE. `bid`/`ask` are -1 when no standing order (host
 * renders "None"). Fail-closed to `rule_value`. Mirrors pickZi across the endojs/Julia/C++/Rust ports. */
static int ba_augmented_pick_zi(const char *role, int lo, int hi, int bid, int ask, int ceiling, int rule_value) {
    if (!BA_AUGMENTED || hi < lo) return rule_value;
    int n = hi - lo + 1;
#ifdef BA_TRANSPORT_DECIDER
    long v = ba_decider_ask_zi(role, lo, hi, bid, ask, ceiling);
    if (v < 0 || v >= n) return rule_value;
    return lo + (int)v;
#else
    printf("ASK %d zi %s %d %d %d %d %d\n", n, role, lo, hi, bid, ask, ceiling);
    fflush(stdout);
    char buf[64];
    if (!fgets(buf, sizeof buf, stdin)) return rule_value;
    char *end = NULL;
    long v = strtol(buf, &end, 10);
    if (end == buf || v < 0 || v >= n) return rule_value;
    return lo + (int)v;
#endif
}

/* NODE-UP described-index seam (dga/sugarscape): emit "ASK <n> <tag> <f...>" with `nf` int features per
 * option (dga: sugar/spice/distance, nf=3; sugarscape: sugar/distance, nf=2) so the HOST builds the SAME
 * encode_choices prompt python does. `feats` is a flat n*nf int array in option order. Replies an index
 * in [0,n); fail-closed to `rule_idx`. Mirrors pick_desc across the endojs/Julia/C++/Rust ports. */
static int ba_augmented_pick_desc(int n, int rule_idx, const char *tag, const int *feats, int nf) {
    if (!BA_AUGMENTED || n <= 0) return rule_idx;
#ifdef BA_TRANSPORT_DECIDER
    long v = ba_decider_ask_desc(n, tag, feats, nf, rule_idx);
    if (v < 0 || v >= n) return rule_idx;
    return (int)v;
#else
    printf("ASK %d %s", n, tag);
    for (int i = 0; i < n * nf; ++i) printf(" %d", feats[i]);
    printf(" rule %d\n", rule_idx); fflush(stdout);   /* rule pick, for the host's accuracy score only */
    char buf[64];
    if (!fgets(buf, sizeof buf, stdin)) return rule_idx;
    char *end = NULL;
    long v = strtol(buf, &end, 10);
    if (end == buf || v < 0 || v >= n) return rule_idx;
    return (int)v;
#endif
}

#endif /* BA_AUGMENTED_H */
