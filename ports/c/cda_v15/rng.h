/* rng.h -- CPython's random.Random (MT19937, version-2 seeding) as docs/specs/rng-cpython-mt19937.spec.md defines it.
 *
 * Covered operations only: integer and string seeding, genrand_uint32, getrandbits, random(), _randbelow, randint,
 * choice (as an index) and shuffle. Arbitrary-size integers (getrandbits(k > 64), randint over huge ranges) are
 * handled with little-endian 32-bit word arrays (the vector checker uses them); the market's own draws are small. */
#ifndef CDA_V15_RNG_H
#define CDA_V15_RNG_H

#include <stddef.h>
#include <stdint.h>

#define MT_N 624

typedef struct { uint32_t mt[MT_N]; int mti; } mt_rng;

/* init_by_array over `key` (least significant word first, nkey >= 1). */
void mt_seed_words(mt_rng *r, const uint32_t *key, size_t nkey);
/* An integer seed: abs(seed). */
void mt_seed_int(mt_rng *r, long long seed);
/* A string seed: its UTF-8 bytes `s[0..len)` followed by their SHA-512 digest, as a big-endian integer. */
void mt_seed_bytes(mt_rng *r, const uint8_t *s, size_t len);
/* baseAgent's substream: Random(f"{seed}\x00{aid!r}") for an integer key. */
void mt_seed_substream(mt_rng *r, long long seed, long long aid);

uint32_t mt_genrand(mt_rng *r);
/* getrandbits(k) for 1 <= k <= 32. */
uint32_t mt_bits32(mt_rng *r, int k);
/* getrandbits(k) for any k >= 0 into `out` (ceil(k/32) words, least significant first; returns the word count). */
size_t mt_bits_words(mt_rng *r, int k, uint32_t *out);
double mt_random(mt_rng *r);
/* _randbelow(n) for 1 <= n < 2^32. */
uint32_t mt_randbelow(mt_rng *r, uint32_t n);
/* randint(a, b) for small ranges (b - a + 1 < 2^32). */
long long mt_randint(mt_rng *r, long long a, long long b);
/* shuffle(x[0..n)). */
void mt_shuffle_int(mt_rng *r, int *x, int n);

#endif
