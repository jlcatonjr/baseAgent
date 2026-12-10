/* wasm/inguest/common/decider_transport.c — the in-guest TRANSPORT shared by the C and C++ model components
 * (world model-guest, wit-model/baseagent-model.wit). Plan: tmp/by-week/2026-W40/wasm-inguest-ccpp.plan.md.
 *
 * Reader: whoever maintains the C/C++ in-guest components or experiments/battery/inguest_cell.mjs.
 *
 * The ports' decision code runs UNCHANGED; only the transport changes. Compiled with -DBA_TRANSPORT_DECIDER,
 * ports/c/core/ba_augmented.h and ports/cpp/include/baseagent/augmented.hpp call the ba_decider_ask_* functions
 * below instead of printing an ASK line and reading stdin, and the scheduler (ports/c/core/ba_core.c,
 * ports/cpp/include/baseagent/scheduler.hpp RandomActivation / SimultaneousActivation) calls ba_decider_set_agent(aid)
 * before each step and ba_decider_clear_agent() after it.
 *
 * Typed request (the native line the host rebuilds is in brackets; rebuildAskLine in native_augmented_host.mjs):
 *   ctx      n values, each the double nearest its own %.4f text: strtod(snprintf("%.4f", x))  [ASK n v.. rule k]
 *   sugdesc  n*2 integral features as f64; dgadesc n*3                                         [ASK n tag f.. rule k]
 *   zi       zi-quote {role, lo, hi, bid, ask, ceiling}; no rule (the native zi line has none)  [ASK n zi ...]
 * The rule pick is the port's own draw (D14 draw-first), sent only for the host's accuracy score.
 *
 * Handles: one decider per agent id, minted lazily on that agent's first ask with get-decider(aid) and dropped when
 * run() returns. A refused mint (handle-cap / revoked) is remembered: that agent's asks use the rule. Agent ids are
 * the ports' ba_agent.aid / Agent::aid(): the agent's index at model construction (0..n-1); none of the three
 * seams adds agents after setup, so ids are unique per run. No current agent (uniform rule, operator default; the
 * same in the C, C++, Python, Rust and Endo.js (js-guest, endojs-guest: wasm/endojs-inguest/seam.mjs) in-guest
 * components): an ask outside a scheduled step (the scheduler clears the
 * agent after every step) or with an id > UINT32_MAX is answered by the rule (-1) without a host call, never billed
 * to another agent, and counted (noAgentAsks; the `unattributed` counter below): run() reports a nonzero count on
 * stderr ("guest: N unattributed ask(s) ..."; diagnostic only, the END line is unchanged). None of the battery seams
 * asks outside a step, so the count is 0 in every gate run.
 *
 * run(args): args are the native CLI args; "--no-ask" disarms every ask (rule only: the deterministic run, the
 * PARITY reference) and is not passed on. The per-seam guest TU defines ba_guest_model_entry(argc, argv), which
 * calls the port's own augmented entry; argv = ["<seam>", args...]. The entry's END line (BA_END_PRINTF) is
 * captured here and returned without its newline; stdout carries no protocol. Exactly one END line is required.
 *
 * SINGLE-USE: one run() per instance. The ports keep model state in statics (the augmented flag, the trace writer,
 * the transport's own tables) that a second run would inherit, so a second call returns err "single-use instance"
 * without running; the host instantiates a fresh component per run (inguest_cell.mjs runInGuestCell does).
 *
 * Enforcement (W1): this file adds no authority. The component's reach is its import surface (decide + the WASI
 * the reactor adapter maps; Layer 1/2, read with `wasm-tools component wit` into IMPORTS.wit by the build).
 */
#include "model_guest.h"
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int ba_guest_model_entry(int argc, char **argv);          /* per-seam guest TU (wasm/inguest/<lang>/<seam>_guest.*) */
void ba_decider_set_agent(uint64_t aid);
void ba_decider_clear_agent(void);
int ba_decider_ask_ctx(int n, const double *ctx, int rule_pick);
int ba_decider_ask_desc(int n, const char *tag, const int *feats, int nf, int rule_idx);
int ba_decider_ask_zi(const char *role, int lo, int hi, int bid, int ask, int ceiling);
int ba_decider_end_printf(const char *fmt, ...);

#define BA_MAX_AGENT_ID (1u << 20)                         /* table bound; larger ids use the rule */

typedef struct { int state; baseagent_model_decide_own_decider_t handle; } slot_t;   /* state 0 none, 1 held, -1 refused */
static slot_t *slots;
static size_t nslots;
static uint32_t cur_agent;
static int cur_valid, no_ask;
static unsigned long unattributed;                         /* armed asks with no (valid) current agent */
static char end_buf[1024];
static int end_count, end_trunc;
static int used;                                           /* single-use: set by the first run() */

void ba_decider_set_agent(uint64_t aid) {
    cur_valid = aid <= UINT32_MAX;
    cur_agent = cur_valid ? (uint32_t)aid : 0;
}

void ba_decider_clear_agent(void) { cur_valid = 0; cur_agent = 0; }

/* The borrowed decider of the current agent, minting on first use; 0 = none (use the rule). */
static int current_decider(baseagent_model_decide_borrow_decider_t *out) {
    if (!cur_valid) { unattributed++; return 0; }
    if (cur_agent >= BA_MAX_AGENT_ID) return 0;
    if (cur_agent >= nslots) {
        size_t m = nslots ? nslots : 64;
        while (m <= cur_agent) m *= 2;
        slot_t *s = (slot_t *)realloc(slots, m * sizeof *s);
        if (!s) return 0;
        memset(s + nslots, 0, (m - nslots) * sizeof *s);
        slots = s; nslots = m;
    }
    slot_t *sl = &slots[cur_agent];
    if (sl->state == 0) {
        baseagent_model_decide_error_t err;
        sl->state = baseagent_model_decide_get_decider(cur_agent, &sl->handle, &err) ? 1 : -1;
    }
    if (sl->state != 1) return 0;
    *out = baseagent_model_decide_borrow_decider(sl->handle);
    return 1;
}

static int ask(uint32_t n, baseagent_model_decide_request_t *req, int has_rule, int rule) {
    if (no_ask) return -1;
    baseagent_model_decide_borrow_decider_t d;
    if (!current_decider(&d)) return -1;
    uint32_t r = (uint32_t)rule;
    int32_t idx = baseagent_model_decide_method_decider_ask(d, n, req, has_rule && rule >= 0 ? &r : NULL);
    return (idx >= 0 && (uint32_t)idx < n) ? idx : -1;     /* never trust the range: fail closed */
}

/* The double nearest the native %.4f text of x (the WIT ctx contract; the host rejects anything else). */
static double round4(double x) {
    char b[64];
    snprintf(b, sizeof b, "%.4f", x);
    return strtod(b, NULL);
}

int ba_decider_ask_ctx(int n, const double *ctx, int rule_pick) {
    if (n <= 0) return -1;
    double *v = (double *)malloc((size_t)n * sizeof *v);
    if (!v) return -1;
    for (int i = 0; i < n; ++i) v[i] = round4(ctx[i]);
    baseagent_model_decide_request_t q;
    q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_CTX; q.val.ctx.ptr = v; q.val.ctx.len = (size_t)n;
    int k = ask((uint32_t)n, &q, 1, rule_pick);
    free(v);
    return k;
}

int ba_decider_ask_desc(int n, const char *tag, const int *feats, int nf, int rule_idx) {
    if (n <= 0) return -1;
    baseagent_model_decide_request_t q;
    if (strcmp(tag, "sugdesc") == 0 && nf == 2) q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_SUGDESC;
    else if (strcmp(tag, "dgadesc") == 0 && nf == 3) q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_DGADESC;
    else return -1;                                         /* no typed form: rule */
    size_t len = (size_t)n * (size_t)nf;
    double *v = (double *)malloc(len * sizeof *v);
    if (!v) return -1;
    for (size_t i = 0; i < len; ++i) v[i] = (double)feats[i];
    if (q.tag == BASEAGENT_MODEL_DECIDE_REQUEST_SUGDESC) { q.val.sugdesc.ptr = v; q.val.sugdesc.len = len; }
    else { q.val.dgadesc.ptr = v; q.val.dgadesc.len = len; }
    int k = ask((uint32_t)n, &q, 1, rule_idx);
    free(v);
    return k;
}

int ba_decider_ask_zi(const char *role, int lo, int hi, int bid, int ask_px, int ceiling) {
    if (hi < lo) return -1;
    baseagent_model_decide_request_t q;
    q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_ZI;
    if (strcmp(role, "buyer") == 0) q.val.zi.role = BASEAGENT_MODEL_DECIDE_ROLE_BUYER;
    else if (strcmp(role, "seller") == 0) q.val.zi.role = BASEAGENT_MODEL_DECIDE_ROLE_SELLER;
    else return -1;
    q.val.zi.lo = lo; q.val.zi.hi = hi; q.val.zi.bid = bid; q.val.zi.ask = ask_px; q.val.zi.ceiling = ceiling;
    return ask((uint32_t)(hi - lo + 1), &q, 0, -1);
}

int ba_decider_end_printf(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int len = vsnprintf(end_buf, sizeof end_buf, fmt, ap);
    va_end(ap);
    end_count++;
    if (len < 0 || (size_t)len >= sizeof end_buf) end_trunc = 1;
    return len;
}

static int is_str(const model_guest_string_t *s, const char *c) {
    return s->len == strlen(c) && memcmp(s->ptr, c, s->len) == 0;
}

bool exports_model_guest_run(model_guest_list_string_t *args, model_guest_string_t *ret, model_guest_string_t *err) {
    if (used) {                                            /* SINGLE-USE (header): never re-run the ports' statics */
        model_guest_list_string_free(args);
        model_guest_string_dup(err, "guest: single-use instance (run() already called; instantiate a fresh component)");
        return false;
    }
    used = 1;
    char **argv = (char **)calloc(args->len + 2, sizeof *argv);
    int argc = 0, ok = argv != NULL;
    if (ok) argv[argc++] = (char *)BA_GUEST_SEAM;
    for (size_t i = 0; ok && i < args->len; ++i) {
        if (is_str(&args->ptr[i], "--no-ask")) { no_ask = 1; continue; }
        char *a = (char *)malloc(args->ptr[i].len + 1);
        if (!a) { ok = 0; break; }
        memcpy(a, args->ptr[i].ptr, args->ptr[i].len); a[args->ptr[i].len] = 0;
        argv[argc++] = a;
    }
    model_guest_list_string_free(args);
    int rc = ok ? ba_guest_model_entry(argc, argv) : -1;
    for (int i = 1; argv && i < argc; ++i) free(argv[i]);
    free(argv);
    for (size_t i = 0; i < nslots; ++i) if (slots[i].state == 1) baseagent_model_decide_decider_drop_own(slots[i].handle);
    free(slots); slots = NULL; nslots = 0; cur_valid = 0;
    if (unattributed) fprintf(stderr, "guest: %lu unattributed ask(s) (outside a scheduled step) answered by the rule\n", unattributed);

    if (!ok) { model_guest_string_dup(err, "guest: out of memory"); return false; }
    if (rc != 0) { char b[64]; snprintf(b, sizeof b, "guest: model entry returned %d", rc); model_guest_string_dup(err, b); return false; }
    if (end_count != 1 || end_trunc) {
        char b[96]; snprintf(b, sizeof b, "guest: expected one END line, got %d%s", end_count, end_trunc ? " (truncated)" : "");
        model_guest_string_dup(err, b);
        return false;
    }
    size_t L = strlen(end_buf);
    if (L && end_buf[L - 1] == '\n') end_buf[--L] = 0;
    if (strchr(end_buf, '\n') || strncmp(end_buf, "END ", 4) != 0) { model_guest_string_dup(err, "guest: malformed END line"); return false; }
    model_guest_string_dup(ret, end_buf);
    return true;
}
