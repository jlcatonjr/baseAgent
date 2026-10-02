/* ba_core.c — implementation of the baseAgent C11 core (rng capability + scheduler).
 * No external dependencies; C11 + libc only. */
#include "ba_core.h"
#include <stdlib.h>

/* ---------------------------------------------------------------------------------------------
 * RNG — SplitMix64, a small, fast, well-distributed deterministic generator. The struct is defined
 * HERE, not in the header, so a `ba_rng*` an agent holds is genuinely opaque at the C-type level:
 * the agent has no member it can read or write, only the exported functions. (Honest ceiling: a
 * memory-unsafe agent could still cast and poke the bytes — C offers no protection; see ba_core.h.)
 * ------------------------------------------------------------------------------------------------ */
struct ba_rng {
    uint64_t state;
};

static uint64_t splitmix64(uint64_t *s) {
    uint64_t z = (*s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

ba_rng *ba_rng_new(uint64_t seed) {
    ba_rng *r = (ba_rng *)malloc(sizeof(*r));
    if (!r) abort();
    /* Scramble the seed once so nearby seeds yield very different streams. */
    uint64_t s = seed + 0x9E3779B97F4A7C15ULL;
    r->state = splitmix64(&s);
    return r;
}

ba_rng *ba_rng_substream(uint64_t model_seed, uint64_t key) {
    /* Mix the model seed with the per-agent key so each agent gets a private, reproducible stream
     * (the C analogue of Model.rng_substream). Distinct keys -> independent streams. */
    uint64_t s = model_seed;
    s ^= 0x9E3779B97F4A7C15ULL + (key << 6) + (key >> 2);
    uint64_t mixed = splitmix64(&s);
    return ba_rng_new(mixed ^ (key * 0xD1B54A32D192ED03ULL));
}

double ba_rng_next(ba_rng *r) {
    /* 53-bit mantissa -> uniform [0,1). */
    uint64_t x = splitmix64(&r->state) >> 11;
    return (double)x * (1.0 / 9007199254740992.0); /* / 2^53 */
}

uint32_t ba_rng_int_below(ba_rng *r, uint32_t n) {
    if (n == 0) return 0;
    /* Rejection sampling for an unbiased int in [0, n). `limit` is the largest MULTIPLE of n that is
     * <= 0xFFFFFFFF, so accepting v in [0, limit) gives exactly q values per residue (unbiased).
     * Accepting v == limit too (a multiple of n) would map an extra draw onto residue 0 — an
     * off-by-one bias; hence strict `<`. */
    uint32_t limit = 0xFFFFFFFFu - (0xFFFFFFFFu % n);
    for (;;) {
        uint32_t v = (uint32_t)(splitmix64(&r->state) & 0xFFFFFFFFu);
        if (v < limit) return v % n;
    }
}

int32_t ba_rng_int_in(ba_rng *r, int32_t lo, int32_t hi) {
    if (hi < lo) { int32_t t = lo; lo = hi; hi = t; }
    uint32_t span = (uint32_t)(hi - lo) + 1u;
    return lo + (int32_t)ba_rng_int_below(r, span);
}

void ba_rng_free(ba_rng *r) { free(r); }

/* ---------------------------------------------------------------------------------------------
 * Scheduler + shuffle.
 * ------------------------------------------------------------------------------------------------ */
void ba_shuffle(void **items, size_t n, ba_rng *r) {
    for (size_t i = n; i > 1; --i) {
        uint32_t j = ba_rng_int_below(r, (uint32_t)i); /* j in [0, i) */
        void *tmp = items[i - 1];
        items[i - 1] = items[j];
        items[j] = tmp;
    }
}

#ifdef BA_TRANSPORT_DECIDER
/* In-guest components only (core/ba_augmented.h TRANSPORT SWITCH; wasm/inguest/common/decider_transport.c).
 * set before each step, clear after it: an ask outside a scheduled step has no agent (the rule answers it). */
void ba_decider_set_agent(uint64_t aid);
void ba_decider_clear_agent(void);
#endif

void ba_sched_random_step(ba_agent **agents, size_t n, ba_rng *order_rng) {
    /* Activate each agent once, in a fresh random order. We shuffle a scratch copy so the caller's
     * population array keeps its identity/order for reaping. */
    if (n == 0) return;
    ba_agent **order = (ba_agent **)malloc(n * sizeof(*order));
    if (!order) abort();
    for (size_t i = 0; i < n; ++i) order[i] = agents[i];
    ba_shuffle((void **)order, n, order_rng);
    for (size_t i = 0; i < n; ++i) {
        ba_agent *a = order[i];
        if (a->alive && a->step) {
#ifdef BA_TRANSPORT_DECIDER
            ba_decider_set_agent(a->aid);  /* in-guest transport: the agent whose decider the step's asks use */
#endif
            a->alive = a->step(a); /* step returns still-alive (wit contract) */
#ifdef BA_TRANSPORT_DECIDER
            ba_decider_clear_agent();
#endif
        }
    }
    free(order);
}
