/* wasm/ccpp/src/guest.c — a generic CONFINED ACTUATOR agent as a WebAssembly guest (Route-W).
 *
 * WHAT THIS IS. A `wit-bindgen c` guest that binds the frozen `world augmented-agent` and exports
 * `step`. It is the pure augmented-agent form (doc 01 §4): the agent DELEGATES its decision to the
 * model (the augmentation) and merely ACTUATES the result through its capabilities. Each step it:
 *   1. reads its own position via the scoped locale (a POLA read — it never sees the grid);
 *   2. asks the mediated model for an ACTION (the host is the model policy — Schelling / Sugarscape /
 *      ZI — with the live parameters, e.g. the Schelling tolerance);
 *   3. executes that action through its capabilities ONLY: move via `locale`, bid/ask via `market`.
 *
 * WHY A GENERIC ACTUATOR. It lets ONE component serve every model, with the model logic and its
 * runtime parameters (tolerance, etc.) owned by the host — the model authority root (doc 01 §3). The
 * confinement is unchanged: the agent reaches the world only through host-minted imports; the backend
 * behind `model-access` is never in its world. The intelligence lives in the model; the agent is the
 * hands. This is the LLM-driven augmented agent, made concrete.
 *
 * ACTION PROTOCOL (the string the model returns; integer args for simple, stdio-free parsing):
 *   "m X Y"  move to cell (X,Y)      "b P"  post bid at integer price P
 *   "a P"    post ask at price P     "d"    die (return not-alive)     else / "s"  stay
 *
 * BUILD: operator-run (see ../BUILD.md); this file is reconciled to wit-bindgen 0.61 output and was
 * built + validated in-session. No stdio -> the component imports ONLY the four capabilities.
 */
#if defined(__has_include) && __has_include("augmented_agent.h")
#  include "augmented_agent.h"
#else
#  include "baseagent-abm.expected.h"
#endif

#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

/* Append `v` as decimal to buf[*pos..cap) (no stdio; keeps the import surface to the 4 caps). */
static size_t append_uint(char *buf, size_t pos, size_t cap, uint32_t v) {
    char tmp[10]; size_t t = 0;
    do { tmp[t++] = (char)('0' + (v % 10u)); v /= 10u; } while (v && t < sizeof(tmp));
    while (t > 0 && pos < cap) buf[pos++] = tmp[--t];
    return pos;
}
static size_t append_str(char *buf, size_t pos, size_t cap, const char *s) {
    while (*s && pos < cap) buf[pos++] = *s++;
    return pos;
}
/* "y N" benchmark cap. N comes from the untrusted reply, so every guest (C, C++, Rust, Endo.js, Python, Julia)
 * runs at most Y_MAX_ITERS iterations: 50x the benchmark's W = 20,000 (wasm/bench/bench-compute.mjs), so the
 * benchmark is unchanged. A liveness bound; tests/test_guest_y_cap.py checks that the guests agree. */
#define Y_MAX_ITERS 1000000u

/* Read the next unsigned integer from p[*pos..len), skipping any leading non-digits. */
static uint32_t parse_uint(const uint8_t *p, size_t len, size_t *pos) {
    while (*pos < len && (p[*pos] < '0' || p[*pos] > '9')) (*pos)++;
    uint32_t v = 0;
    while (*pos < len && p[*pos] >= '0' && p[*pos] <= '9') { v = v * 10u + (uint32_t)(p[*pos] - '0'); (*pos)++; }
    return v;
}

bool exports_augmented_agent_step(void) {
    /* 1. LOCALE — a POLA read of our own position (the guest genuinely uses its scoped capability). */
    baseagent_abm_locale_own_view_t view_own = baseagent_abm_locale_get_view();
    baseagent_abm_locale_borrow_view_t view = baseagent_abm_locale_borrow_view(view_own);
    baseagent_abm_locale_cell_t here;
    baseagent_abm_locale_method_view_here(view, &here);

    char prompt[48]; size_t pn = 0;
    pn = append_str(prompt, pn, sizeof(prompt), "act ");
    pn = append_uint(prompt, pn, sizeof(prompt), here.x);
    pn = append_str(prompt, pn, sizeof(prompt), " ");
    pn = append_uint(prompt, pn, sizeof(prompt), here.y);

    /* 2. MODEL — the augmentation: ask for an action. Mediated by the host (revocation/budget). */
    baseagent_abm_model_access_own_model_t model_own = baseagent_abm_model_access_get_model();
    baseagent_abm_model_access_borrow_model_t model = baseagent_abm_model_access_borrow_model(model_own);
    augmented_agent_string_t p = { (uint8_t *)prompt, pn };
    augmented_agent_string_t ret;
    baseagent_abm_model_access_ask_error_t err;
    bool alive = true;

    if (baseagent_abm_model_access_method_model_ask(model, &p, &ret, &err)) {
        /* 3. ACTUATE the model's action through capabilities only. */
        char a = 's';
        for (size_t i = 0; i < ret.len; i++) { if (ret.ptr[i] != ' ') { a = (char)ret.ptr[i]; break; } }
        if (a == 'm') {
            size_t pos = 1;
            uint32_t x = parse_uint(ret.ptr, ret.len, &pos), y = parse_uint(ret.ptr, ret.len, &pos);
            baseagent_abm_locale_cell_t dest = { x, y };
            baseagent_abm_locale_method_view_move_to(view, &dest);
        } else if (a == 'b' || a == 'a') {
            size_t pos = 1;
            double price = (double)parse_uint(ret.ptr, ret.len, &pos);
            baseagent_abm_market_own_handle_t mkt_own = baseagent_abm_market_get_handle();
            baseagent_abm_market_borrow_handle_t mkt = baseagent_abm_market_borrow_handle(mkt_own);
            if (a == 'b') baseagent_abm_market_method_handle_post_bid(mkt, price);
            else          baseagent_abm_market_method_handle_post_ask(mkt, price);
            baseagent_abm_market_handle_drop_own(mkt_own);
        } else if (a == 'y') {
            /* BENCHMARK action "y N": run N iterations of a 32-bit integer-mix loop IN C, then post
             * the result as a bid — a non-elidable capability sink (see wasm/bench/bench-compute.mjs).
             * The loop is byte-for-byte the same 4 ops as the Rust and Endo.js guests, so the sweep's
             * slope isolates raw per-language compute. */
            size_t pos = 1;
            uint32_t n = parse_uint(ret.ptr, ret.len, &pos);
            if (n > Y_MAX_ITERS) n = Y_MAX_ITERS;   /* cap N at Y_MAX_ITERS (see its declaration) */
            uint32_t h = (uint32_t)(here.x * 73856093u) ^ (uint32_t)(here.y * 19349663u) ^ 0x9e3779b9u;
            for (uint32_t i = 0; i < n; i++) { h ^= h << 13; h ^= h >> 17; h ^= h << 5; h *= 0x9e3779b1u; }
            baseagent_abm_market_own_handle_t mkt_own = baseagent_abm_market_get_handle();
            baseagent_abm_market_borrow_handle_t mkt = baseagent_abm_market_borrow_handle(mkt_own);
            baseagent_abm_market_method_handle_post_bid(mkt, (double)(h % 1000u));
            baseagent_abm_market_handle_drop_own(mkt_own);
        } else if (a == 'd') {
            alive = false;
        } /* else 's' / unknown -> stay */
        augmented_agent_string_free(&ret);
    } else {
        baseagent_abm_model_access_ask_error_free(&err); /* fail-closed: stay */
    }

    baseagent_abm_model_access_model_drop_own(model_own);
    baseagent_abm_locale_view_drop_own(view_own);
    return alive;
}
