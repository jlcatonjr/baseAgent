/* market.h -- the v15 continuous double auction (docs/specs/cda-v15.spec.md) and its event stream (§8). */
#ifndef CDA_V15_MARKET_H
#define CDA_V15_MARKET_H

#include <stddef.h>

typedef struct { char *s; size_t n, cap; } sbuf;

void sb_init(sbuf *b);
void sb_free(sbuf *b);
void sb_put(sbuf *b, const char *s, size_t n);
void sb_puts(sbuf *b, const char *s);

/* Arms (spec §2). */
int v15_world_index(const char *world);   /* -1 when unknown */
int v15_arm_index(const char *arm);       /* -1 when unknown */

/* One v15 run. Appends the canonical JSON array of its events (start.code = null) to `out`; `*code_at` receives the
 * byte offset of that `null` inside `out` (so the recorded-identity hash can splice the identity in). Q < 0 means
 * no cap. Returns the number of events. */
long v15_run(int world, int arm, int Q, long long seed, int grid_step, sbuf *out, size_t *code_at);

#endif
