#!/usr/bin/env bash
# check-jl-repr.sh — checks julia_glue.c's jl_repr (the C restatement of Julia's repr(::Float64) used for the
# components' END lines) against Julia itself, byte for byte. The values are Julia's boundary cases (0, -0, the 1e-4
# and 1e6 notation switches, round-trip-length cases, NaN, Inf) plus 3,000 random doubles spread over 1e-12..1e8.
# Values pass as bit patterns, so both sides format exactly the same doubles.
#
#   bash wasm/julia-inguest/check-jl-repr.sh      # needs julia and a native C compiler (cc)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JULIA="${JULIA:-julia}"
T="$(mktemp -d "${TMPDIR:-/tmp}/jlrepr.XXXXXX")"; trap 'rm -rf "$T"' EXIT
"$JULIA" --startup-file=no -e '
  using Random; Random.seed!(7)
  xs = Float64[0.0, -0.0, 1.0, -1.0, 105.0, 0.5, 1e-4, 9.9e-5, 0.00012, 1e-5, 5e-6, 1e-7, 123456.0, 999999.9,
               1e6, 1234567.0, 1e15, 9.99e15, 1e16, 0.1+0.2, 0.00010000000000000002, 0.0009765625, -0.346392,
               -2.5e-9, 2.0^60, NaN, Inf, -Inf]
  for _ in 1:3000; push!(xs, (rand(Bool) ? 1 : -1) * rand() * 10.0^rand(-12:8)); end
  open(ARGS[1], "w") do b; open(ARGS[2], "w") do r
    for x in xs; println(b, string(reinterpret(UInt64, x), base=16)); println(r, repr(x)); end
  end; end' "$T/bits" "$T/julia"
cat > "$T/t.c" <<'EOF'
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define BA_GUEST_SEAM "zi"
int32_t arena_base(void) { return 0; }
int32_t ba_jl_run(int32_t a, int32_t b) { (void)a; (void)b; return 0; }
void ba_decider_set_agent(uint64_t a) { (void)a; }
void ba_decider_clear_agent(void) {}
int ba_decider_ask_ctx(int n, const double *c, int r) { (void)n; (void)c; (void)r; return -1; }
int ba_decider_ask_desc(int n, const char *t, const int *f, int nf, int r) { (void)n; (void)t; (void)f; (void)nf; (void)r; return -1; }
int ba_decider_ask_zi(const char *r, int a, int b, int c, int d, int e) { (void)r; (void)a; (void)b; (void)c; (void)d; (void)e; return -1; }
int ba_decider_end_printf(const char *f, ...) { (void)f; return 0; }
#include "julia_glue.c"
int main(void) {
  char line[64], out[48];
  while (fgets(line, sizeof line, stdin)) {
    uint64_t b = strtoull(line, NULL, 16); double x; memcpy(&x, &b, sizeof x);
    jl_repr(x, out, sizeof out); puts(out);
  }
  return 0;
}
EOF
cc -std=c11 -O2 -Wall -Wextra -I "$HERE" "$T/t.c" -lm -o "$T/t"
"$T/t" < "$T/bits" > "$T/c"
if cmp -s "$T/julia" "$T/c"; then echo "jl_repr == Julia repr on $(wc -l < "$T/julia" | tr -d ' ') values"; else
  paste -d'|' "$T/julia" "$T/c" | awk -F'|' '$1 != $2 { print "MISMATCH julia=" $1 " c=" $2 }' | head; exit 1; fi
