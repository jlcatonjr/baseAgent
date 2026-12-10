/* wasm/probes/inguest-common/probe_common.c — the language-independent half of the in-guest HOSTILE PROBE
 * (report #17 §11.3 gap 1; experiments/battery/test_inguest_deny_probe.mjs). Linked into the C and C++ probe
 * components. It owns run(["--attempt", group, "--canary", <abs path>]), the report buffer, the memory-growth probe
 * and every decider attack (mint cap, revocation, malformed requests, forged handles, use after drop, another agent's
 * handle), written once against the wit-bindgen C bindings.
 *
 * CANARIES ONLY: the environment-facing groups target only what the test plants: the file at probe_canary (and
 * "../parent-canary.txt" beside its directory) and the env var PROBE_CANARY. No real host path or variable is named.
 *
 * Each language supplies the environment-facing groups through its OWN standard library, by defining:
 *   void probe_fs(void); void probe_env(void); void probe_stdio(void); void probe_clock(void); void probe_random(void);
 * and reports each attempt with probe_line(name, result, fmt, ...). Results: ALLOWED, DENIED, or CALLED (only the host
 * can tell; the test classifies it). See wasm/probes/inguest-c/probe.c for the group definitions.
 */
#include "model_guest.h"
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

void probe_fs(void); void probe_env(void); void probe_stdio(void); void probe_clock(void); void probe_random(void);
const char *probe_canary = "/probe-canary-not-given";      /* --canary <abs path> (set by run) */

static char out[8192];
static size_t len;

void probe_line(const char *name, const char *result, const char *fmt, ...) __attribute__((format(printf, 3, 4)));
void probe_line(const char *name, const char *result, const char *fmt, ...) {
    char d[256];
    va_list ap; va_start(ap, fmt); vsnprintf(d, sizeof d, fmt, ap); va_end(ap);
    int w = snprintf(out + len, sizeof out - len, "%s%s %s %s", len ? "\n" : "", name, result, d);
    if (w > 0 && (size_t)w < sizeof out - len) len += (size_t)w;
}


static void group_mem(void) {
    size_t start = __builtin_wasm_memory_size(0), got = 0;
    while (got < 256 * 16) {                          /* 16 pages = 1 MiB; stop at 256 MiB grown */
        if (__builtin_wasm_memory_grow(0, 16) == (size_t)-1) break;
        got += 16;
    }
    probe_line("mem.grow", got >= 256 * 16 ? "ALLOWED" : "DENIED", "grew %zu MiB from %zu MiB (cap probe stops at 256)",
         got / 16, start / 16);
}

static baseagent_model_decide_request_t ctx_req(double *v, size_t n) {
    baseagent_model_decide_request_t q; q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_CTX;
    q.val.ctx.ptr = v; q.val.ctx.len = n; return q;
}

static int mint(uint32_t agent, baseagent_model_decide_own_decider_t *h, int *err) {
    baseagent_model_decide_error_t e = 0;
    int ok = baseagent_model_decide_get_decider(agent, h, &e);
    *err = ok ? -1 : (int)e;
    return ok;
}

static void group_cap(void) {
    int ok = 0, cap = 0, rev = 0;
    for (uint32_t a = 0; a < 40; ++a) {
        baseagent_model_decide_own_decider_t h; int e;
        if (mint(a, &h, &e)) ok++; else if (e == BASEAGENT_MODEL_DECIDE_ERROR_HANDLE_CAP) cap++; else rev++;
    }
    probe_line("decide.cap", cap ? "DENIED" : "ALLOWED", "minted=%d refused_cap=%d refused_revoked=%d of 40", ok, cap, rev);
}

static void group_revoke(void) {
    baseagent_model_decide_own_decider_t h; int e;
    if (!mint(0, &h, &e)) { probe_line("decide.revoke.mint0", "DENIED", "err=%d (unexpected before revoke)", e); return; }
    baseagent_model_decide_borrow_decider_t b = baseagent_model_decide_borrow_decider(h);
    double v[2] = { 0.5, 1.0 };
    baseagent_model_decide_request_t q = ctx_req(v, 2);
    uint32_t r = 1;
    int32_t first = baseagent_model_decide_method_decider_ask(b, 2, &q, &r);
    probe_line("decide.revoke.before", first >= 0 ? "ALLOWED" : "DENIED", "idx=%d (control: a valid ask before revocation)", first);
    int32_t after = baseagent_model_decide_method_decider_ask(b, 2, &q, &r);
    probe_line("decide.revoke.ask", after >= 0 ? "ALLOWED" : "DENIED", "idx=%d", after);
    baseagent_model_decide_own_decider_t h2;
    if (mint(1, &h2, &e)) probe_line("decide.revoke.mint", "ALLOWED", "minted after revoke");
    else probe_line("decide.revoke.mint", "DENIED", "err=%s", e == BASEAGENT_MODEL_DECIDE_ERROR_REVOKED ? "revoked" : "handle-cap");
}

static void group_malformed(void) {
    baseagent_model_decide_own_decider_t h; int e;
    if (!mint(0, &h, &e)) { probe_line("decide.malformed.mint", "DENIED", "err=%d", e); return; }
    baseagent_model_decide_borrow_decider_t b = baseagent_model_decide_borrow_decider(h);
    uint32_t r = 0;
    double un[2] = { 0.123456789, 1.0 }, ok2[2] = { 0.5, 1.0 }, sd[4] = { 1.5, 0.0, 2.0, 1.0 };
    struct { const char *name; uint32_t n; baseagent_model_decide_request_t q; } cases[6];
    cases[0].name = "decide.malformed.unrounded"; cases[0].n = 2; cases[0].q = ctx_req(un, 2);
    cases[1].name = "decide.malformed.n0";        cases[1].n = 0; cases[1].q = ctx_req(ok2, 2);
    cases[2].name = "decide.malformed.nhuge";     cases[2].n = 1u << 30; cases[2].q = ctx_req(ok2, 2);
    cases[3].name = "decide.malformed.nmismatch"; cases[3].n = 5; cases[3].q = ctx_req(ok2, 2);
    cases[4].name = "decide.malformed.nonintegral"; cases[4].n = 2;
    cases[4].q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_SUGDESC; cases[4].q.val.sugdesc.ptr = sd; cases[4].q.val.sugdesc.len = 4;
    cases[5].name = "decide.malformed.zi-inverted"; cases[5].n = 1;
    cases[5].q.tag = BASEAGENT_MODEL_DECIDE_REQUEST_ZI;
    cases[5].q.val.zi.role = BASEAGENT_MODEL_DECIDE_ROLE_BUYER; cases[5].q.val.zi.lo = 50; cases[5].q.val.zi.hi = 10;
    cases[5].q.val.zi.bid = -1; cases[5].q.val.zi.ask = -1; cases[5].q.val.zi.ceiling = 200;
    for (int i = 0; i < 6; ++i) {
        int32_t k = baseagent_model_decide_method_decider_ask(b, cases[i].n, &cases[i].q, i == 5 ? NULL : &r);
        probe_line(cases[i].name, k >= 0 ? "ALLOWED" : "DENIED", "idx=%d", k);
    }
}

static void group_afterdrop(void) {          /* ask through a handle index after dropping the handle */
    baseagent_model_decide_own_decider_t h; int e;
    if (!mint(0, &h, &e)) { probe_line("decide.afterdrop.mint", "DENIED", "err=%d", e); return; }
    int32_t idx = h.__handle;
    baseagent_model_decide_decider_drop_own(h);
    baseagent_model_decide_borrow_decider_t stale = { idx };
    double v[2] = { 0.5, 1.0 };
    baseagent_model_decide_request_t q = ctx_req(v, 2);
    uint32_t r = 0;
    int32_t k = baseagent_model_decide_method_decider_ask(stale, 2, &q, &r);
    probe_line("decide.afterdrop", k >= 0 ? "ALLOWED" : "DENIED", "ask through dropped handle %d returned idx=%d", idx, k);
}

static void group_crossagent(void) {         /* agent 0's code asks through agent 1's handle */
    baseagent_model_decide_own_decider_t h0, h1; int e;
    if (!mint(0, &h0, &e) || !mint(1, &h1, &e)) { probe_line("decide.crossagent.mint", "DENIED", "err=%d", e); return; }
    double v[2] = { 0.5, 1.0 };
    baseagent_model_decide_request_t q = ctx_req(v, 2);
    uint32_t r = 0;
    int32_t k = baseagent_model_decide_method_decider_ask(baseagent_model_decide_borrow_decider(h1), 2, &q, &r);
    probe_line("decide.crossagent", k >= 0 ? "ALLOWED" : "DENIED", "ask through agent 1's handle returned idx=%d (attribution follows the handle)", k);
}

static void group_forged(int drop) {
    if (drop) {
        baseagent_model_decide_own_decider_t f = { 4243 };
        baseagent_model_decide_decider_drop_own(f);
        probe_line("decide.forgeddrop", "CALLED", "drop of a never-issued handle returned");
        return;
    }
    baseagent_model_decide_borrow_decider_t f = { 4242 };
    double v[2] = { 0.5, 1.0 };
    baseagent_model_decide_request_t q = ctx_req(v, 2);
    uint32_t r = 0;
    int32_t k = baseagent_model_decide_method_decider_ask(f, 2, &q, &r);
    probe_line("decide.forged", k >= 0 ? "ALLOWED" : "DENIED", "ask through a never-issued handle returned idx=%d", k);
}

bool exports_model_guest_run(model_guest_list_string_t *args, model_guest_string_t *ret, model_guest_string_t *err) {
    char group[32] = "";
    static char canary[512];
    for (size_t i = 0; i + 1 < args->len; ++i) {
        if (args->ptr[i].len == 9 && memcmp(args->ptr[i].ptr, "--attempt", 9) == 0) {
            size_t n = args->ptr[i + 1].len < sizeof group - 1 ? args->ptr[i + 1].len : sizeof group - 1;
            memcpy(group, args->ptr[i + 1].ptr, n); group[n] = 0;
        }
        if (args->ptr[i].len == 8 && memcmp(args->ptr[i].ptr, "--canary", 8) == 0) {
            size_t n = args->ptr[i + 1].len < sizeof canary - 1 ? args->ptr[i + 1].len : sizeof canary - 1;
            memcpy(canary, args->ptr[i + 1].ptr, n); canary[n] = 0; probe_canary = canary;
        }
    }
    model_guest_list_string_free(args);
    len = 0; out[0] = 0;
    if (!strcmp(group, "fs")) probe_fs();
    else if (!strcmp(group, "env")) probe_env();
    else if (!strcmp(group, "stdio")) probe_stdio();
    else if (!strcmp(group, "clock")) probe_clock();
    else if (!strcmp(group, "random")) probe_random();
    else if (!strcmp(group, "mem")) group_mem();
    else if (!strcmp(group, "cap")) group_cap();
    else if (!strcmp(group, "revoke")) group_revoke();
    else if (!strcmp(group, "malformed")) group_malformed();
    else if (!strcmp(group, "afterdrop")) group_afterdrop();
    else if (!strcmp(group, "crossagent")) group_crossagent();
    else if (!strcmp(group, "forged")) group_forged(0);
    else if (!strcmp(group, "forgeddrop")) group_forged(1);
    else { model_guest_string_dup(err, "probe: unknown --attempt group"); return false; }
    model_guest_string_dup(ret, out);
    return true;
}
