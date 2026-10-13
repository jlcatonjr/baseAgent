/* main.c -- cda_v15: the C port's batch program (conformance/PROTOCOL.md) plus its check modes.
 *
 *   cda_v15                         batch protocol on stdin/stdout (the conformance harness runs this)
 *   cda_v15 stream W A Q SEED G     print one run's canonical event stream (start.code = null), for debugging
 *   cda_v15 rng-vectors             run an RNG op script on stdin (written by check_rng_vectors.py; T4-1)
 *   cda_v15 repr                    read float bit patterns (hex) on stdin, print Python's repr of each
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hashes.h"
#include "market.h"
#include "pyrepr.h"
#include "rng.h"

/* ------------------------------------------------------------------ line input */
static char *read_line(FILE *f) {
    size_t cap = 256, n = 0;
    char *s = malloc(cap);
    int c;
    if (!s) exit(3);
    while ((c = fgetc(f)) != EOF && c != '\n') {
        if (n + 2 > cap) { cap *= 2; s = realloc(s, cap); if (!s) exit(3); }
        s[n++] = (char)c;
    }
    if (c == EOF && n == 0) { free(s); return NULL; }
    while (n && s[n - 1] == '\r') n--;
    s[n] = 0;
    return s;
}

static int parse_ll(const char *s, long long *v) {
    char *end;
    if (!s || !*s) return 0;
    *v = strtoll(s, &end, 10);
    return *end == 0;
}

static int parse_run(char *line, int *world, int *arm, int *Q, long long *seed, int *g) {
    char *tok[6]; int n = 0;
    for (char *p = strtok(line, " "); p && n < 6; p = strtok(NULL, " ")) tok[n++] = p;
    long long q, gs;
    if (n != 5) return 0;
    if ((*world = v15_world_index(tok[0])) < 0 || (*arm = v15_arm_index(tok[1])) < 0) return 0;
    if (!strcmp(tok[2], "none")) *Q = -1;
    else if (!parse_ll(tok[2], &q) || q < 0 || q > 1000000) return 0;
    else *Q = (int)q;
    if (!parse_ll(tok[3], seed)) return 0;
    if (!parse_ll(tok[4], &gs) || gs < 1 || gs > 100) return 0;
    *g = (int)gs;
    return 1;
}

/* ------------------------------------------------------------------ batch protocol */
static int batch(void) {
    char *code = read_line(stdin);
    if (!code) { printf("ERROR no code identity line\n"); return 2; }
    size_t code_len = strlen(code);
    sbuf out; sb_init(&out);
    char *line;
    while ((line = read_line(stdin))) {
        int world, arm, Q, g; long long seed;
        int blank = 1;
        for (char *p = line; *p; p++) if (*p != ' ' && *p != '\t') blank = 0;
        if (blank) { free(line); continue; }
        if (!parse_run(line, &world, &arm, &Q, &seed, &g)) {
            printf("ERROR bad run line\n"); fflush(stdout); free(line); return 2;
        }
        free(line);
        out.n = 0;
        size_t at;
        long nev = v15_run(world, arm, Q, seed, g, &out, &at);
        uint8_t d[32]; char c1[65], c2[65];
        sha256_ctx c;
        sha256_init(&c); sha256_update(&c, out.s, out.n); sha256_final(&c, d); hex_lower(d, 32, c1);
        sha256_init(&c);
        sha256_update(&c, out.s, at);
        sha256_update(&c, code, code_len);
        sha256_update(&c, out.s + at + 4, out.n - at - 4);
        sha256_final(&c, d); hex_lower(d, 32, c2);
        printf("%s %s %ld\n", c1, c2, nev);
        fflush(stdout);
    }
    sb_free(&out); free(code);
    return 0;
}

static int stream(int argc, char **argv) {
    if (argc != 7) { fprintf(stderr, "usage: cda_v15 stream WORLD ARM Q SEED GRID_STEP\n"); return 2; }
    char line[512];
    snprintf(line, sizeof line, "%s %s %s %s %s", argv[2], argv[3], argv[4], argv[5], argv[6]);
    int world, arm, Q, g; long long seed;
    if (!parse_run(line, &world, &arm, &Q, &seed, &g)) { fprintf(stderr, "ERROR bad run\n"); return 2; }
    sbuf out; sb_init(&out); size_t at;
    v15_run(world, arm, Q, seed, g, &out, &at);
    fwrite(out.s, 1, out.n, stdout); fputc('\n', stdout);
    sb_free(&out);
    return 0;
}

/* ------------------------------------------------------------------ arbitrary-size integers (vector checker) */
#define BI_MAX 64
typedef struct { int neg; int n; uint32_t w[BI_MAX]; } bigint;   /* magnitude little-endian, n words, no high zeros */

static void bi_norm(bigint *a) { while (a->n > 0 && a->w[a->n - 1] == 0) a->n--; if (!a->n) a->neg = 0; }
static int bi_parse(const char *s, bigint *a) {
    memset(a, 0, sizeof *a);
    if (*s == '-') { a->neg = 1; s++; }
    if (!*s) return 0;
    for (; *s; s++) {
        if (*s < '0' || *s > '9') return 0;
        uint64_t carry = (uint64_t)(*s - '0');
        for (int i = 0; i < a->n; i++) { uint64_t v = (uint64_t)a->w[i] * 10 + carry; a->w[i] = (uint32_t)v; carry = v >> 32; }
        if (carry) { if (a->n >= BI_MAX) return 0; a->w[a->n++] = (uint32_t)carry; }
    }
    bi_norm(a);
    return 1;
}
static int bi_cmp_mag(const bigint *a, const bigint *b) {
    if (a->n != b->n) return a->n < b->n ? -1 : 1;
    for (int i = a->n - 1; i >= 0; i--) if (a->w[i] != b->w[i]) return a->w[i] < b->w[i] ? -1 : 1;
    return 0;
}
/* Every bi_* operation that can grow a result returns 0 when it would exceed BI_MAX words (no write past w[]). */
static int bi_add_mag(const bigint *a, const bigint *b, bigint *r) {
    int n = a->n > b->n ? a->n : b->n; uint64_t c = 0; bigint t; memset(&t, 0, sizeof t);
    if (n > BI_MAX) return 0;
    for (int i = 0; i < n; i++) {
        uint64_t v = c + (i < a->n ? a->w[i] : 0) + (i < b->n ? b->w[i] : 0);
        t.w[i] = (uint32_t)v; c = v >> 32;
    }
    t.n = n;
    if (c) { if (t.n >= BI_MAX) return 0; t.w[t.n++] = (uint32_t)c; }
    *r = t;
    return 1;
}
static int bi_sub_mag(const bigint *a, const bigint *b, bigint *r) {   /* |a| >= |b|: result fits in a->n words */
    int64_t br = 0; bigint t; memset(&t, 0, sizeof t);
    if (a->n > BI_MAX || b->n > a->n) return 0;
    for (int i = 0; i < a->n; i++) {
        int64_t v = (int64_t)a->w[i] - (i < b->n ? b->w[i] : 0) - br;
        br = v < 0; if (v < 0) v += (int64_t)1 << 32;
        t.w[i] = (uint32_t)v;
    }
    t.n = a->n; *r = t; bi_norm(r);
    return 1;
}
static int bi_add(const bigint *a, const bigint *b, bigint *r) {
    int s, ok;
    if (a->neg == b->neg) { s = a->neg; ok = bi_add_mag(a, b, r); }
    else if (bi_cmp_mag(a, b) >= 0) { s = a->neg; ok = bi_sub_mag(a, b, r); }
    else { s = b->neg; ok = bi_sub_mag(b, a, r); }
    if (!ok) return 0;
    r->neg = s; bi_norm(r);
    return 1;
}
static int bi_bitlen(const bigint *a) {
    if (!a->n) return 0;
    int k = 32 * (a->n - 1); for (uint32_t t = a->w[a->n - 1]; t; t >>= 1) k++;
    return k;
}
static void bi_print(const bigint *a) {     /* buf: BI_MAX*32 bits < BI_MAX*10 decimal digits */
    bigint t = *a; char buf[BI_MAX * 10 + 4]; int n = 0;
    if (!t.n) { printf("0"); return; }
    while (t.n) {
        uint64_t rem = 0;
        for (int i = t.n - 1; i >= 0; i--) { uint64_t v = (rem << 32) | t.w[i]; t.w[i] = (uint32_t)(v / 10); rem = v % 10; }
        buf[n++] = (char)('0' + rem);
        while (t.n && !t.w[t.n - 1]) t.n--;
    }
    if (a->neg) putchar('-');
    while (n) putchar(buf[--n]);
}
static int bi_randbelow(mt_rng *r, const bigint *nn, bigint *out) {   /* nn >= 1, at most BI_MAX words */
    int k = bi_bitlen(nn);
    if (nn->n < 1 || nn->n > BI_MAX) return 0;           /* getrandbits(k) then fills ceil(k/32) <= BI_MAX words */
    for (;;) {
        memset(out, 0, sizeof *out);
        out->n = (int)mt_bits_words(r, k, out->w);
        bi_norm(out);
        if (bi_cmp_mag(out, nn) < 0) return 1;
    }
}

static int hexval(int c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; }

/* Script lines (one generator slot per id):
 *   new G int <decimal>     |  new G str <hex of the UTF-8 bytes>  |  sub G <model seed> <int key>
 *   bits G k  |  random G  |  randint G a b  |  choice G n  |  shuffle G n
 * Output: one line per op; random prints "<bits as 16 hex digits> <repr>". */
static int rng_vectors(void) {
    enum { SLOTS = 64 };
    mt_rng *g = calloc(SLOTS, sizeof(mt_rng));
    char *line;
    if (!g) exit(3);
    while ((line = read_line(stdin))) {
        char *tok[8]; int n = 0;
        for (char *p = strtok(line, " "); p && n < 8; p = strtok(NULL, " ")) tok[n++] = p;
        if (!n) { free(line); continue; }
        long long id;
        if (n < 2 || !parse_ll(tok[1], &id) || id < 0 || id >= SLOTS) { printf("ERROR bad line\n"); return 2; }
        mt_rng *r = &g[id];
        if (!strcmp(tok[0], "new") && n == 4 && !strcmp(tok[2], "int")) {
            bigint a; if (!bi_parse(tok[3], &a)) { printf("ERROR bad int\n"); return 2; }
            if (!a.n) { uint32_t z = 0; mt_seed_words(r, &z, 1); } else mt_seed_words(r, a.w, (size_t)a.n);   /* abs */
            printf("ok\n");
        } else if (!strcmp(tok[0], "new") && (n == 4 || n == 3) && !strcmp(tok[2], "str")) {
            const char *h = n == 4 ? tok[3] : ""; size_t L = strlen(h) / 2;
            int okh = strlen(h) % 2 == 0;
            for (const char *q = h; *q && okh; q++) okh = hexval(*q) >= 0;
            if (!okh) { printf("ERROR bad hex seed\n"); return 2; }
            uint8_t *b = malloc(L + 1);
            if (!b) { printf("ERROR out of memory\n"); return 3; }
            for (size_t i = 0; i < L; i++) b[i] = (uint8_t)(hexval(h[2 * i]) * 16 + hexval(h[2 * i + 1]));
            mt_seed_bytes(r, b, L); free(b);
            printf("ok\n");
        } else if (!strcmp(tok[0], "sub") && n == 4) {
            long long s, k; if (!parse_ll(tok[2], &s) || !parse_ll(tok[3], &k)) { printf("ERROR\n"); return 2; }
            mt_seed_substream(r, s, k);
            printf("ok\n");
        } else if (!strcmp(tok[0], "bits") && n == 3) {
            long long k; if (!parse_ll(tok[2], &k) || k < 0 || k > 32 * BI_MAX) { printf("ERROR\n"); return 2; }
            bigint a; memset(&a, 0, sizeof a);
            a.n = (int)mt_bits_words(r, (int)k, a.w); bi_norm(&a);
            bi_print(&a); putchar('\n');
        } else if (!strcmp(tok[0], "random") && n == 2) {
            double x = mt_random(r); uint64_t u; memcpy(&u, &x, 8);
            char rep[40]; py_float_repr(x, rep);
            printf("%016" PRIx64 " %s\n", u, rep);
        } else if (!strcmp(tok[0], "randint") && n == 4) {
            bigint a, b, one, span, v, res;
            if (!bi_parse(tok[2], &a) || !bi_parse(tok[3], &b)) { printf("ERROR\n"); return 2; }
            bi_parse("1", &one);
            bigint na = a; na.neg = !a.neg; bi_norm(&na);
            if (!bi_add(&b, &na, &span) || !bi_add(&span, &one, &span)) {      /* b - a + 1 */
                printf("ERROR integer too large\n"); return 2;
            }
            if (span.neg || !span.n) { printf("ERROR empty range\n"); return 2; }
            if (!bi_randbelow(r, &span, &v) || !bi_add(&a, &v, &res)) { printf("ERROR integer too large\n"); return 2; }
            bi_print(&res); putchar('\n');
        } else if (!strcmp(tok[0], "choice") && n == 3) {
            long long k; if (!parse_ll(tok[2], &k) || k < 1 || k > 0xFFFFFFFFLL) { printf("ERROR\n"); return 2; }
            printf("%u\n", mt_randbelow(r, (uint32_t)k));
        } else if (!strcmp(tok[0], "shuffle") && n == 3) {
            long long k; if (!parse_ll(tok[2], &k) || k < 0 || k > 100000) { printf("ERROR\n"); return 2; }
            int *x = malloc(sizeof(int) * (size_t)(k ? k : 1));
            for (int i = 0; i < k; i++) x[i] = i;
            mt_shuffle_int(r, x, (int)k);
            for (int i = 0; i < k; i++) printf(i ? " %d" : "%d", x[i]);
            putchar('\n'); free(x);
        } else { printf("ERROR unknown op\n"); return 2; }
        free(line);
    }
    free(g);
    return 0;
}

static int repr_mode(void) {
    char *line;
    while ((line = read_line(stdin))) {
        if (*line) {
            uint64_t u = strtoull(line, NULL, 16); double x; memcpy(&x, &u, 8);
            char rep[40]; py_float_repr(x, rep); printf("%s\n", rep);
        }
        free(line);
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 1) return batch();
    if (!strcmp(argv[1], "stream")) return stream(argc, argv);
    if (!strcmp(argv[1], "rng-vectors")) return rng_vectors();
    if (!strcmp(argv[1], "repr")) return repr_mode();
    fprintf(stderr, "usage: cda_v15 [stream W A Q SEED G | rng-vectors | repr]\n");
    return 2;
}
