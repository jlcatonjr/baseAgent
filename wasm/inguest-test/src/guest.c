/* wasm/inguest-test/src/guest.c — a TEST component for the model-guest world (wit-model/baseagent-model.wit).
 *
 * Reader: whoever maintains experiments/battery/inguest_cell.mjs (P0-HOST). This is NOT a model: it proves the
 * WIT, the C bindings (wit-bindgen c), the component build, the jco transpile and the host plumbing end to end.
 * It exports run(args) and, per round, makes four scripted decisions, one of each request form, each through a
 * per-agent decider handle minted with get-decider. Like a native port it draws the rule pick FIRST (D14), asks,
 * and uses the host's answer only when it is valid, else the rule (fail-closed). It returns an END line.
 *
 * Args (all optional):
 *   --rounds R    rounds of the four decisions (default 1)
 *   --agents A    distinct agent ids used round-robin (default 4); decision j of round r uses agent (4r+j) % A
 *   --no-round    send the ctx values UNROUNDED (violates the WIT contract; the host must reject -> -1)
 *   --no-ask      disarm the seam: every decision uses the rule (the deterministic run; PARITY reference)
 * END: "END rounds=R ctx=<k> sug=<k> dga=<k> zi=<price> sum=<sum of all picks> minted=<m> refused=<n> asked=<q>"
 *   minted  = handles obtained; refused = get-decider errors (cap/revoked); asked = decider.ask calls made.
 *
 * SINGLE-USE like the model components (wasm/inguest/common/decider_transport.c): a second run() on the same instance
 * returns err "single-use instance" without running.
 *
 * Imports: baseagent:model/decide only, plus whatever WASI the libc pulls in (shown by `wasm-tools component wit`
 * in the build script; the test asserts the surface).
 */
#include "model_guest.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_AGENTS 64

/* The guest's own rounding to the native %.4f value (the WIT ctx contract): strtod(sprintf("%.4f", x)). */
static double round4(double x) {
    char b[64];
    snprintf(b, sizeof b, "%.4f", x);
    return strtod(b, NULL);
}

static baseagent_model_decide_own_decider_t handles[MAX_AGENTS];
static int state[MAX_AGENTS];               /* 0 = not asked yet, 1 = held, -1 = refused */
static int minted, refused, asked;
static int used;                            /* single-use: set by the first run() */

/* The borrowed decider for `agent`, minting it on first use; returns 0 when the host refused. */
static int decider_for(uint32_t agent, baseagent_model_decide_borrow_decider_t *out) {
    if (agent >= MAX_AGENTS) return 0;
    if (state[agent] == 0) {
        baseagent_model_decide_error_t err;
        if (baseagent_model_decide_get_decider(agent, &handles[agent], &err)) { state[agent] = 1; minted++; }
        else { state[agent] = -1; refused++; }
    }
    if (state[agent] != 1) return 0;
    *out = baseagent_model_decide_borrow_decider(handles[agent]);
    return 1;
}

/* Ask `agent` for one decision; returns the host's index in [0,n) or -1 (rule). The request is BORROWED
 * by the import (the caller keeps ownership of its lists). */
static int32_t ask(uint32_t agent, uint32_t n, baseagent_model_decide_request_t *req, int has_rule, uint32_t rule) {
    baseagent_model_decide_borrow_decider_t d;
    if (!decider_for(agent, &d)) return -1;
    asked++;
    int32_t idx = baseagent_model_decide_method_decider_ask(d, n, req, has_rule ? &rule : NULL);
    return (idx >= 0 && (uint32_t)idx < n) ? idx : -1;       /* never trust the range: fail closed */
}

static int has_flag(model_guest_list_string_t *args, const char *f) {
    for (size_t i = 0; i < args->len; ++i)
        if (args->ptr[i].len == strlen(f) && memcmp(args->ptr[i].ptr, f, args->ptr[i].len) == 0) return 1;
    return 0;
}
static long int_flag(model_guest_list_string_t *args, const char *f, long d) {
    for (size_t i = 0; i + 1 < args->len; ++i)
        if (args->ptr[i].len == strlen(f) && memcmp(args->ptr[i].ptr, f, args->ptr[i].len) == 0) {
            char b[32]; size_t L = args->ptr[i + 1].len < 31 ? args->ptr[i + 1].len : 31;
            memcpy(b, args->ptr[i + 1].ptr, L); b[L] = 0;
            return strtol(b, NULL, 10);
        }
    return d;
}

bool exports_model_guest_run(model_guest_list_string_t *args, model_guest_string_t *ret, model_guest_string_t *err) {
    if (used) {
        model_guest_list_string_free(args);
        model_guest_string_dup(err, "guest: single-use instance (run() already called; instantiate a fresh component)");
        return false;
    }
    used = 1;
    long rounds = int_flag(args, "--rounds", 1), agents = int_flag(args, "--agents", 4);
    int no_round = has_flag(args, "--no-round"), no_ask = has_flag(args, "--no-ask");
    model_guest_list_string_free(args);
    if (rounds < 0 || rounds > 100000 || agents < 1 || agents > MAX_AGENTS) {
        model_guest_string_dup(err, "bad args");
        return false;
    }
    long sum = 0;
    int last_ctx = -1, last_sug = -1, last_dga = -1, last_zi = -1;
    for (long r = 0; r < rounds; ++r) {
        uint32_t a0 = (uint32_t)((4 * r + 0) % agents), a1 = (uint32_t)((4 * r + 1) % agents);
        uint32_t a2 = (uint32_t)((4 * r + 2) % agents), a3 = (uint32_t)((4 * r + 3) % agents);

        /* ctx (schelling-like): 3 options with same-kind fractions; rule pick drawn first = 2. */
        double cv[3] = { 1.0 / 3.0, 0.25, 2.0 / 3.0 };
        if (!no_round) for (int i = 0; i < 3; ++i) cv[i] = round4(cv[i]);
        baseagent_model_decide_request_t q;
        q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_CTX; q.val.ctx.ptr = cv; q.val.ctx.len = 3;
        int rule = 2, k = no_ask ? -1 : ask(a0, 3, &q, 1, (uint32_t)rule);
        last_ctx = k >= 0 ? k : rule; sum += last_ctx;

        /* sugdesc: 2 options x (sugar, distance); rule = 0 (more sugar). */
        double sv[4] = { 4, 1, 3, 2 };
        q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_SUGDESC; q.val.sugdesc.ptr = sv; q.val.sugdesc.len = 4;
        rule = 0; k = no_ask ? -1 : ask(a1, 2, &q, 1, (uint32_t)rule);
        last_sug = k >= 0 ? k : rule; sum += last_sug;

        /* dgadesc: 2 options x (sugar, spice, distance); rule = 1. */
        double dv[6] = { 4, 1, 2, 3, 0, 1 };
        q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_DGADESC; q.val.dgadesc.ptr = dv; q.val.dgadesc.len = 6;
        rule = 1; k = no_ask ? -1 : ask(a2, 2, &q, 1, (uint32_t)rule);
        last_dga = k >= 0 ? k : rule; sum += last_dga;

        /* zi: a buyer with value 150, a standing ask of 120; the rule's price 77 is drawn first; no rule sent. */
        q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_ZI;
        q.val.zi.role = BASEAGENT_MODEL_DECIDE_ROLE_BUYER;
        q.val.zi.lo = 1; q.val.zi.hi = 150; q.val.zi.bid = -1; q.val.zi.ask = 120; q.val.zi.ceiling = 200;
        int rule_price = 77;
        k = no_ask ? -1 : ask(a3, 150, &q, 0, 0);
        last_zi = k >= 0 ? 1 + k : rule_price; sum += last_zi;
    }
    for (int i = 0; i < MAX_AGENTS; ++i) if (state[i] == 1) baseagent_model_decide_decider_drop_own(handles[i]);
    char b[256];
    snprintf(b, sizeof b, "END rounds=%ld ctx=%d sug=%d dga=%d zi=%d sum=%ld minted=%d refused=%d asked=%d",
             rounds, last_ctx, last_sug, last_dga, last_zi, sum, minted, refused, asked);
    model_guest_string_dup(ret, b);
    return true;
}
