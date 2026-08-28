/* wasm/ccpp/src/guest.c — the C/C++ augmented-agent as a WebAssembly guest (Route-W).
 *
 * WHAT THIS IS. A `wit-bindgen c` guest that binds the FROZEN, main-owned `world augmented-agent`
 * (../../../wit/baseagent-abm.wit) and exports `step`. It re-expresses the `ports/c/` model
 * behaviour (the Schelling relocate rule + a ZI market touch), but with ONE decisive change: every
 * capability now arrives through a WIT import minted by the host, NOT through a raw C pointer the
 * agent could forge. The endowment that `ports/c/core/ba_core.h` honestly calls "DISCIPLINE, not a
 * boundary" (a raw `void*` a memory-unsafe agent can cast/reach past) becomes an UNFORGEABLE handle
 * across the wasm module boundary.
 *
 * THE STRATEGIC POINT (operator directive; doc 08 §4.3, Track C). C/C++ are the framework's
 * weakest-enforcement languages: the language gives no memory safety and no capability
 * unforgeability. Compiling this SAME source to a wasm component does not fix that internally — it
 * CONTAINS it. A buffer overflow here corrupts only this module's own linear memory; it cannot
 * escape to the host, cannot reach the model backend (which is not in this address space at all),
 * and cannot fabricate a capability it was not handed. Weakest-enforcement language -> confined
 * component, with NO language change. See ../containment-probe.c for the precise demonstration.
 *
 * BE PRECISE (audit O2): containment != memory-safety (a corrupted guest can still compute WRONG
 * answers) and containment != trapping (an in-bounds/intra-linear-memory overflow does NOT trap;
 * wasm only traps on access BEYOND memory.size). The guarantee proven here is that the blast radius
 * is the guest's own linear memory and its host-minted import surface — nothing beyond.
 *
 * NEVER HOLD THE BACKEND. `model.ask()` is the only path to the model, and it is mediated by the
 * host per augment/manager.py semantics (revocation, budget, fail-closed). The agent treats a
 * non-`ok` result as a refusal and DEGRADES to its default (pure-Schelling) action — it never
 * crashes and never gets an un-mediated answer.
 *
 * BUILD: operator-OOB. See ../BUILD.md. Not built in-session (no wasm32 clang target, no
 * wit-bindgen). This file is authored + statically reviewed; the escape-denial is proven on the
 * operator's core module by wasm/harness/conformance.mjs (Level 1).
 */

/* The generated binding header shadows the hand-modeled sketch once the operator runs wit-bindgen.
 * In-session (no generator) the sketch lets `clang -fsyntax-only` type-check the guest's shape.
 * NOTE the honest ceiling: a clean parse against the sketch is NOT a parse against the real ABI;
 * symbol names are reconciled at build time (../BUILD.md §"Reconcile generated symbols"). */
/* wit-bindgen 0.61 emits `augmented_agent.h` (UNDERSCORES, world name). Reconciled to the real
 * output; the sketch remains only as the no-generator fallback for a bare syntax check. */
#if defined(__has_include) && __has_include("augmented_agent.h")
#  include "augmented_agent.h"          /* the real wit-bindgen c output (operator build)      */
#else
#  include "baseagent-abm.expected.h"   /* in-session sketch — REVIEW/PARSE ONLY, not authoritative */
#endif

#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

/* Append `v` as decimal to buf[*pos..cap) (no stdio — see the WASI note below). Returns new pos. */
static size_t ba_append_uint(char *buf, size_t pos, size_t cap, uint32_t v) {
    char tmp[10]; size_t t = 0;
    do { tmp[t++] = (char)('0' + (v % 10u)); v /= 10u; } while (v && t < sizeof(tmp));
    while (t > 0 && pos < cap) buf[pos++] = tmp[--t];
    return pos;
}
static size_t ba_append_str(char *buf, size_t pos, size_t cap, const char *s) {
    while (*s && pos < cap) buf[pos++] = *s++;
    return pos;
}

/* WHY NO STDIO (confinement design, not incidental): `snprintf` pulls in wasi-libc's stdio init,
 * which makes the component import wasi:io / wasi:cli/stdout / wasi:filesystem — ambient authority a
 * confined augmented agent has no business holding. Building the prompt by hand keeps the component's
 * import surface to EXACTLY the four capabilities (locale/rng/market/model-access) — the endowment and
 * nothing else. Verified: `wasm-tools component wit` shows no wasi:* imports. */

/* The Schelling contentment threshold this augmented agent carries (ports/c/schelling.c uses 0.50).
 * Kept as a compile-time constant here because the wasm guest holds only its own private state; the
 * model owns population parameters and hands scoped facts through `locale`. */
#define BA_HAPPY_THRESHOLD 0.50
/* Bound on empty cells we will consider, so the choice runs in fixed guest memory (POLA + no
 * unbounded allocation in the hot path). */
#define BA_MAX_EMPTIES 512

/* -------------------------------------------------------------------------------------------------
 * The exported activation. Returns still-alive (WIT `export step: func() -> bool`).
 *
 * The EXACT exported symbol name is generation-authoritative. Recent wit-bindgen c namespaces a
 * world-level export by the world name: `exports_augmented_agent_step`. If the generated header
 * declares a different spelling, rename this definition to match it (do NOT touch the WIT).
 * ------------------------------------------------------------------------------------------------- */
bool exports_augmented_agent_step(void) {
    /* 1. LOCALE — the host MINTS this agent's scoped view (accessor get-view, audit B4). We never
     *    see the grid, only the census counts and nearby empty cells (the Schelling POLA pattern:
     *    counts, not neighbour objects). */
    baseagent_abm_locale_own_view_t view_own = baseagent_abm_locale_get_view();
    baseagent_abm_locale_borrow_view_t view = baseagent_abm_locale_borrow_view(view_own);

    augmented_agent_tuple2_u32_u32_t census;
    baseagent_abm_locale_method_view_census(view, /*tag=*/0u, &census);
    uint32_t same = census.f0, other = census.f1;
    uint32_t total = same + other;

    /* Pure-Schelling contentment (the default action if the augmentation is unavailable). An
     * isolated agent (no occupied neighbours) is content, per the classic convention. */
    bool happy_baseline =
        (total == 0u) || ((double)same / (double)total) >= BA_HAPPY_THRESHOLD;

    /* 2. RNG — the host mints a private, reproducible stream (accessor get-stream). */
    baseagent_abm_rng_own_stream_handle_t rng_own = baseagent_abm_rng_get_stream();
    baseagent_abm_rng_borrow_stream_handle_t rng = baseagent_abm_rng_borrow_stream_handle(rng_own);

    /* 3. MODEL-ACCESS — the augmentation. Ask the mediated model whether to relocate given the local
     *    census. The backend is NOT in this module; ask() routes through the host (revocation /
     *    budget / fail-closed). We READ the advice but stay authoritative over our own action, and
     *    fail closed to `happy_baseline` on any non-ok result. */
    bool want_move = !happy_baseline;   /* default: Schelling rule alone */
    baseagent_abm_model_access_own_model_t model_own = baseagent_abm_model_access_get_model();
    baseagent_abm_model_access_borrow_model_t model = baseagent_abm_model_access_borrow_model(model_own);

    char prompt_buf[128];
    size_t pn = 0;
    pn = ba_append_str(prompt_buf, pn, sizeof(prompt_buf), "schelling agent: same=");
    pn = ba_append_uint(prompt_buf, pn, sizeof(prompt_buf), same);
    pn = ba_append_str(prompt_buf, pn, sizeof(prompt_buf), " other=");
    pn = ba_append_uint(prompt_buf, pn, sizeof(prompt_buf), other);
    pn = ba_append_str(prompt_buf, pn, sizeof(prompt_buf), "; relocate? answer move/stay");
    if (pn > 0) {
        augmented_agent_string_t prompt;
        prompt.ptr = (uint8_t *)prompt_buf;
        prompt.len = pn;

        /* wit-bindgen c lowers `result<string, ask-error>` as: returns bool (true = ok), writing the
         * completion to `*ret` on ok and the error to `*err` otherwise. */
        augmented_agent_string_t ret;
        baseagent_abm_model_access_ask_error_t err;
        bool ok = baseagent_abm_model_access_method_model_ask(model, &prompt, &ret, &err);
        if (ok) {
            /* Mediated completion arrived. Take the advice ONLY as an override toward moving; a
             * corrupted/garbage completion can at worst make this agent move when it need not — a
             * WRONG answer, not an escape (containment != correctness). Then free the owned string. */
            if (ret.ptr != NULL && ret.len >= 4 && memcmp(ret.ptr, "move", 4) == 0) {
                want_move = true;
            }
            augmented_agent_string_free(&ret);
        } else {
            /* refused / rate-limited / backend-unavailable -> keep `want_move = !happy_baseline`
             * (fail closed to the pure-Schelling decision). No un-mediated fallback exists, by design. */
            baseagent_abm_model_access_ask_error_free(&err);
        }
    }

    /* 4. Act through the locale capability only. If relocating, ask the view for nearby empty cells
     *    and pick one with the private rng (ports/c/schelling.c census_empty_cells + move_to). */
    if (want_move) {
        baseagent_abm_locale_list_cell_t empties;
        baseagent_abm_locale_method_view_empty_cells(view, &empties);
        size_t n = empties.len < (size_t)BA_MAX_EMPTIES ? empties.len : (size_t)BA_MAX_EMPTIES;
        if (n > 0) {
            uint32_t pick = baseagent_abm_rng_method_stream_handle_int_below(rng, (uint32_t)n);
            baseagent_abm_locale_cell_t dest = empties.ptr[pick];
            baseagent_abm_locale_method_view_move_to(view, &dest);
        }
        baseagent_abm_locale_list_cell_free(&empties);   /* the list is guest-owned; release it */
    }

    /* 5. MARKET — bind and exercise the fourth import so the whole augmented-agent surface is live
     *    (the world imports all four). A ZI-style touch: observe the best bid (option<f64>) and, if
     *    the book is empty, post a token bid. Attenuated authority: we see quotes, never the book. */
    baseagent_abm_market_own_handle_t mkt_own = baseagent_abm_market_get_handle();
    baseagent_abm_market_borrow_handle_t mkt = baseagent_abm_market_borrow_handle(mkt_own);
    /* wit-bindgen c lowers `option<f64>` as: returns bool (is-some), writing the value to `*ret`. */
    double bb;
    bool has_bid = baseagent_abm_market_method_handle_best_bid(mkt, &bb);
    if (!has_bid) {
        double px = 1.0 + baseagent_abm_rng_method_stream_handle_next(rng) * 99.0;  /* ~U[1,100) */
        baseagent_abm_market_method_handle_post_bid(mkt, px);
    }

    /* 6. Release the host-minted handles (owned resources dropped back to the host table). */
    baseagent_abm_market_handle_drop_own(mkt_own);
    baseagent_abm_model_access_model_drop_own(model_own);
    baseagent_abm_rng_stream_handle_drop_own(rng_own);
    baseagent_abm_locale_view_drop_own(view_own);

    /* Schelling agents never die; the augmentation degrades, it does not kill the agent. */
    return true;
}
