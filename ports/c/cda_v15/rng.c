/* rng.c -- CPython MT19937 (Modules/_randommodule.c, Lib/random.py) per docs/specs/rng-cpython-mt19937.spec.md. */
#include "rng.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hashes.h"

#define MT_M 397
#define MATRIX_A 0x9908B0DFu
#define UPPER 0x80000000u
#define LOWER 0x7FFFFFFFu

static void init_genrand(mt_rng *r, uint32_t s) {
    r->mt[0] = s;
    for (int i = 1; i < MT_N; i++)
        r->mt[i] = 1812433253u * (r->mt[i - 1] ^ (r->mt[i - 1] >> 30)) + (uint32_t)i;
    r->mti = MT_N;
}

void mt_seed_words(mt_rng *r, const uint32_t *key, size_t nkey) {
    init_genrand(r, 19650218u);
    uint32_t *mt = r->mt;
    size_t i = 1, j = 0, k = (MT_N > nkey) ? MT_N : nkey;
    for (; k; k--) {
        mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525u)) + key[j] + (uint32_t)j;
        i++; j++;
        if (i >= MT_N) { mt[0] = mt[MT_N - 1]; i = 1; }
        if (j >= nkey) j = 0;
    }
    for (k = MT_N - 1; k; k--) {
        mt[i] = (mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941u)) - (uint32_t)i;
        i++;
        if (i >= MT_N) { mt[0] = mt[MT_N - 1]; i = 1; }
    }
    mt[0] = 0x80000000u;
}

void mt_seed_int(mt_rng *r, long long seed) {
    unsigned long long a = seed < 0 ? 0ULL - (unsigned long long)seed : (unsigned long long)seed;
    uint32_t key[2] = {(uint32_t)a, (uint32_t)(a >> 32)};
    mt_seed_words(r, key, key[1] ? 2 : 1);
}

void mt_seed_bytes(mt_rng *r, const uint8_t *s, size_t len) {
    size_t total = len + 64;
    uint8_t *b = malloc(total);
    uint32_t *key = malloc(sizeof(uint32_t) * (total / 4 + 2));
    if (!b || !key) { fprintf(stderr, "out of memory\n"); exit(3); }
    memcpy(b, s, len);
    sha512_ctx c; sha512_init(&c); sha512_update(&c, s, len); sha512_final(&c, b + len);
    /* big-endian bytes -> 32-bit words, least significant first */
    size_t nw = 0;
    for (size_t end = total; end > 0;) {
        size_t start = end >= 4 ? end - 4 : 0;
        uint32_t w = 0;
        for (size_t q = start; q < end; q++) w = (w << 8) | b[q];
        key[nw++] = w;
        end = start;
    }
    while (nw > 0 && key[nw - 1] == 0) nw--;          /* int.from_bytes drops leading zeros */
    if (nw == 0) { key[0] = 0; nw = 1; }
    mt_seed_words(r, key, nw);
    free(b); free(key);
}

void mt_seed_substream(mt_rng *r, long long seed, long long aid) {
    char s[64];
    int n = snprintf(s, sizeof s, "%lld", seed);
    s[n++] = 0;                                        /* the NUL separator */
    n += snprintf(s + n, sizeof s - (size_t)n, "%lld", aid);   /* repr of an int key */
    mt_seed_bytes(r, (const uint8_t *)s, (size_t)n);
}

uint32_t mt_genrand(mt_rng *r) {
    uint32_t *mt = r->mt, y;
    if (r->mti >= MT_N) {
        int k;
        for (k = 0; k < MT_N - MT_M; k++) {
            y = (mt[k] & UPPER) | (mt[k + 1] & LOWER);
            mt[k] = mt[k + MT_M] ^ (y >> 1) ^ ((y & 1u) ? MATRIX_A : 0u);
        }
        for (; k < MT_N - 1; k++) {
            y = (mt[k] & UPPER) | (mt[k + 1] & LOWER);
            mt[k] = mt[k + (MT_M - MT_N)] ^ (y >> 1) ^ ((y & 1u) ? MATRIX_A : 0u);
        }
        y = (mt[MT_N - 1] & UPPER) | (mt[0] & LOWER);
        mt[MT_N - 1] = mt[MT_M - 1] ^ (y >> 1) ^ ((y & 1u) ? MATRIX_A : 0u);
        r->mti = 0;
    }
    y = mt[r->mti++];
    y ^= y >> 11;
    y ^= (y << 7) & 0x9D2C5680u;
    y ^= (y << 15) & 0xEFC60000u;
    y ^= y >> 18;
    return y;
}

uint32_t mt_bits32(mt_rng *r, int k) { return mt_genrand(r) >> (32 - k); }

size_t mt_bits_words(mt_rng *r, int k, uint32_t *out) {
    size_t n = 0;
    if (k <= 0) { out[0] = 0; return 1; }
    while (k > 0) {
        uint32_t w = mt_genrand(r);
        if (k < 32) w >>= 32 - k;
        out[n++] = w;
        k -= 32;
    }
    return n;
}

double mt_random(mt_rng *r) {
    uint32_t a = mt_genrand(r) >> 5, b = mt_genrand(r) >> 6;
    return ((double)a * 67108864.0 + (double)b) * (1.0 / 9007199254740992.0);
}

uint32_t mt_randbelow(mt_rng *r, uint32_t n) {
    int k = 0;
    for (uint32_t t = n; t; t >>= 1) k++;              /* n.bit_length() */
    uint32_t v = mt_bits32(r, k);
    while (v >= n) v = mt_bits32(r, k);
    return v;
}

long long mt_randint(mt_rng *r, long long a, long long b) {
    return a + (long long)mt_randbelow(r, (uint32_t)(b - a + 1));
}

void mt_shuffle_int(mt_rng *r, int *x, int n) {
    for (int i = n - 1; i >= 1; i--) {
        int j = (int)mt_randbelow(r, (uint32_t)(i + 1));
        int t = x[i]; x[i] = x[j]; x[j] = t;
    }
}
