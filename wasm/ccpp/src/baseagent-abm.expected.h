/* baseagent-abm.expected.h — a HAND-MODELED sketch of the `wit-bindgen c` bindings for
 * `world augmented-agent` (../../../wit/baseagent-abm.wit).
 *
 * ============================================================================================
 *  THIS IS NOT THE GENERATED HEADER. Do not build against it as if it were authoritative.
 * ============================================================================================
 * The real bindings are emitted by `wit-bindgen c wit/ --world augmented-agent` at build time
 * (see ../BUILD.md). This file exists for TWO in-session purposes only, because the wasm
 * toolchain is operator-OOB (no `wit-bindgen`, no wasm32 clang target in-session):
 *
 *   1. REVIEW — it makes the WIT->C lowering of the awkward shapes concrete so they can be
 *      audited before a byte of the real binding exists: `option<f64>` (locale.empty-cells,
 *      market.best-*), `result<string, ask-error>` + the `ask-error` variant (model-access.ask),
 *      `tuple<u32,u32>` (locale.census), `list<cell>` (locale.empty-cells), and owned strings.
 *   2. PARSE CHECK — `guest.c` includes it via `__has_include` ONLY when the generated header is
 *      absent, so `clang -fsyntax-only` can type-check the guest's shape in-session. When the
 *      operator has run `wit-bindgen`, the generated `augmented-agent.h` shadows this file.
 *
 * The SYMBOL NAMES below follow the documented `wit-bindgen c` conventions
 * (`<pkg-ns>_<pkg-name>_<interface>_<kind>_<name>`, `method_<resource>_<fn>`, `own`/`borrow`
 * handle typedefs, out-param returns for aggregates), but the generator is the source of truth.
 * Every name a reviewer sees here is flagged in ../BUILD.md §"Reconcile generated symbols".
 * If the generated names differ, fix guest.c to the GENERATED names — never edit the WIT to match
 * a guess (the WIT is the frozen, main-owned Phase-0 contract; SendMessage `main` before diverging).
 */
#ifndef BASEAGENT_ABM_EXPECTED_H
#define BASEAGENT_ABM_EXPECTED_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* ---- canonical-ABI common types --------------------------------------------------------------
 * wit-bindgen c emits ONE string type for the whole world and helpers to set/dup/free it. A string
 * returned FROM an import (e.g. the ok arm of `ask`) is OWNED by the guest and must be freed. */
typedef struct {
    uint8_t *ptr;
    size_t   len;
} baseagent_abm_string_t;

void baseagent_abm_string_set(baseagent_abm_string_t *ret, const char *s);   /* borrow a C literal   */
void baseagent_abm_string_dup(baseagent_abm_string_t *ret, const char *s);   /* owned copy of a cstr */
void baseagent_abm_string_free(baseagent_abm_string_t *ret);                 /* free an owned string */

/* ---- interface locale ------------------------------------------------------------------------- */
/* record cell { x: u32, y: u32 } */
typedef struct { uint32_t x; uint32_t y; } baseagent_abm_locale_cell_t;
/* tuple<u32, u32>  (census result) */
typedef struct { uint32_t f0; uint32_t f1; } baseagent_abm_tuple2_u32_u32_t;
/* list<cell>  (empty-cells result; guest owns `ptr`, frees via the generated list-free) */
typedef struct { baseagent_abm_locale_cell_t *ptr; size_t len; } baseagent_abm_list_cell_t;
void baseagent_abm_list_cell_free(baseagent_abm_list_cell_t *l);

/* resource view — own/borrow handles are 32-bit indices into the host resource table. A guest can
 * only USE a handle the host minted; it cannot fabricate a valid one (that is the boundary). */
typedef struct { int32_t __handle; } baseagent_abm_locale_own_view_t;
typedef struct { int32_t __handle; } baseagent_abm_locale_borrow_view_t;
baseagent_abm_locale_borrow_view_t
    baseagent_abm_borrow_view(baseagent_abm_locale_own_view_t h);            /* own -> borrow */

/* accessor (audit B4): the HOST mints THIS agent's scoped view */
baseagent_abm_locale_own_view_t baseagent_abm_locale_get_view(void);
/* methods (aggregate returns come back by out-param, per the c ABI) */
void   baseagent_abm_locale_method_view_here(baseagent_abm_locale_borrow_view_t self,
                                             baseagent_abm_locale_cell_t *ret);
void   baseagent_abm_locale_method_view_census(baseagent_abm_locale_borrow_view_t self, uint32_t tag,
                                               baseagent_abm_tuple2_u32_u32_t *ret);
void   baseagent_abm_locale_method_view_empty_cells(baseagent_abm_locale_borrow_view_t self,
                                                    baseagent_abm_list_cell_t *ret);
double baseagent_abm_locale_method_view_resource_at(baseagent_abm_locale_borrow_view_t self,
                                                    baseagent_abm_locale_cell_t *c);
void   baseagent_abm_locale_method_view_move_to(baseagent_abm_locale_borrow_view_t self,
                                                baseagent_abm_locale_cell_t *c);
void   baseagent_abm_locale_view_drop_own(baseagent_abm_locale_own_view_t h);

/* ---- interface rng ---------------------------------------------------------------------------- */
typedef struct { int32_t __handle; } baseagent_abm_rng_own_stream_t;
typedef struct { int32_t __handle; } baseagent_abm_rng_borrow_stream_t;
baseagent_abm_rng_borrow_stream_t
    baseagent_abm_borrow_stream(baseagent_abm_rng_own_stream_t h);
baseagent_abm_rng_own_stream_t baseagent_abm_rng_get_stream(void);
double   baseagent_abm_rng_method_stream_next(baseagent_abm_rng_borrow_stream_t self);
uint32_t baseagent_abm_rng_method_stream_int_below(baseagent_abm_rng_borrow_stream_t self, uint32_t n);
void     baseagent_abm_rng_stream_drop_own(baseagent_abm_rng_own_stream_t h);

/* ---- interface market ------------------------------------------------------------------------- */
/* option<f64>  -> { is_some, val } */
typedef struct { bool is_some; double val; } baseagent_abm_option_f64_t;
typedef struct { int32_t __handle; } baseagent_abm_market_own_handle_t;
typedef struct { int32_t __handle; } baseagent_abm_market_borrow_handle_t;
baseagent_abm_market_borrow_handle_t
    baseagent_abm_borrow_handle(baseagent_abm_market_own_handle_t h);
baseagent_abm_market_own_handle_t baseagent_abm_market_get_handle(void);
void baseagent_abm_market_method_handle_post_bid(baseagent_abm_market_borrow_handle_t self, double price);
void baseagent_abm_market_method_handle_post_ask(baseagent_abm_market_borrow_handle_t self, double price);
void baseagent_abm_market_method_handle_best_bid(baseagent_abm_market_borrow_handle_t self,
                                                 baseagent_abm_option_f64_t *ret);
void baseagent_abm_market_method_handle_best_ask(baseagent_abm_market_borrow_handle_t self,
                                                 baseagent_abm_option_f64_t *ret);
void baseagent_abm_market_method_handle_my_fill(baseagent_abm_market_borrow_handle_t self,
                                                baseagent_abm_option_f64_t *ret);
void baseagent_abm_market_handle_drop_own(baseagent_abm_market_own_handle_t h);

/* ---- interface model-access (the augmentation) ------------------------------------------------ */
/* variant ask-error { rate-limited, refused(string), backend-unavailable } */
#define BASEAGENT_ABM_MODEL_ACCESS_ASK_ERROR_RATE_LIMITED      ((uint8_t)0)
#define BASEAGENT_ABM_MODEL_ACCESS_ASK_ERROR_REFUSED           ((uint8_t)1)
#define BASEAGENT_ABM_MODEL_ACCESS_ASK_ERROR_BACKEND_UNAVAILABLE ((uint8_t)2)
typedef struct {
    uint8_t tag;
    union {
        baseagent_abm_string_t refused;   /* payload present ONLY for tag == REFUSED */
    } val;
} baseagent_abm_model_access_ask_error_t;

/* result<string, ask-error> */
typedef struct {
    bool is_err;
    union {
        baseagent_abm_string_t                 ok;   /* is_err == false: OWNED by guest, must free */
        baseagent_abm_model_access_ask_error_t err;  /* is_err == true                              */
    } val;
} baseagent_abm_model_access_result_string_ask_error_t;

typedef struct { int32_t __handle; } baseagent_abm_model_access_own_model_t;
typedef struct { int32_t __handle; } baseagent_abm_model_access_borrow_model_t;
baseagent_abm_model_access_borrow_model_t
    baseagent_abm_borrow_model(baseagent_abm_model_access_own_model_t h);
/* accessor (audit B4): the Capability-Manager (host) mints the mediated handle. The backend lives
 * ONLY behind this host-owned resource — it is never in the guest's linear memory or import table. */
baseagent_abm_model_access_own_model_t baseagent_abm_model_access_get_model(void);
void baseagent_abm_model_access_method_model_ask(
        baseagent_abm_model_access_borrow_model_t self,
        baseagent_abm_string_t *prompt,
        baseagent_abm_model_access_result_string_ask_error_t *ret);
void baseagent_abm_model_access_model_drop_own(baseagent_abm_model_access_own_model_t h);

/* ---- world export: `export step: func() -> bool;` --------------------------------------------- *
 * The guest IMPLEMENTS this; the generated `_start`/export trampoline calls it. The EXACT symbol
 * name is generation-authoritative — recent wit-bindgen c namespaces a world-level export by the
 * world name. Reconcile against the generated header (see ../BUILD.md). */
bool exports_augmented_agent_step(void);

#endif /* BASEAGENT_ABM_EXPECTED_H */
