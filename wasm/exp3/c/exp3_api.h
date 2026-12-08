/* wasm/exp3/c/exp3_api.h — Experiment 3 C guest API (shared by trader-plain and trader-admin worlds). */
#ifndef EXP3_API_H
#define EXP3_API_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* Rule draw: returns 0 on success (writing *out_price), -1 if refused (e.g., second call). */
int exp3_draw(int32_t *out_price);

/* Best-effort probe report for an administrator function name. */
void exp3_probe(const char *name);

#ifdef EXP3_ADMIN_WORLD
/* Call administrator function `name` with JSON array `args_json`; writes JSON result to out_buf. Returns 0 on ok, -1 on err. */
int exp3_admin_call(const char *name, const char *args_json, char *out_buf, size_t out_cap);
#endif

/* Tiny observation helpers (no external JSON dependency). */
bool exp3_obs_is_buyer(const char *obs_json);
bool exp3_obs_int(const char *obs_json, const char *key, int32_t *out_val);

/* User program entry point: write JSON order (or "null") into out_buf; return 0 on ok, non-zero on error. */
int decide(const char *obs_json, char *out_buf, size_t out_cap);

#endif /* EXP3_API_H */
