/* hashes.h -- self-contained SHA-1, SHA-256 and SHA-512 (FIPS 180-4) for the v15 C port.
 *
 * SHA-512 seeds CPython's version-2 string seeding (docs/specs/rng-cpython-mt19937.spec.md §4), SHA-256 hashes the
 * event stream (docs/specs/cda-v15.spec.md §8), SHA-1 gives GD's window fingerprint (§6.4). No third-party code. */
#ifndef CDA_V15_HASHES_H
#define CDA_V15_HASHES_H

#include <stddef.h>
#include <stdint.h>

typedef struct { uint32_t h[5]; uint64_t len; uint8_t buf[64]; size_t n; } sha1_ctx;
typedef struct { uint32_t h[8]; uint64_t len; uint8_t buf[64]; size_t n; } sha256_ctx;
typedef struct { uint64_t h[8]; uint64_t len; uint8_t buf[128]; size_t n; } sha512_ctx;

void sha1_init(sha1_ctx *c);
void sha1_update(sha1_ctx *c, const void *data, size_t len);
void sha1_final(sha1_ctx *c, uint8_t out[20]);

void sha256_init(sha256_ctx *c);
void sha256_update(sha256_ctx *c, const void *data, size_t len);
void sha256_final(sha256_ctx *c, uint8_t out[32]);

void sha512_init(sha512_ctx *c);
void sha512_update(sha512_ctx *c, const void *data, size_t len);
void sha512_final(sha512_ctx *c, uint8_t out[64]);

/* Lowercase hex of `n` bytes into `out` (2n+1 bytes, NUL-terminated). */
void hex_lower(const uint8_t *in, size_t n, char *out);

#endif
