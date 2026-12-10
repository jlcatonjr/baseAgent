#!/usr/bin/env bash
# run_all.sh: build and run every ZTreeTranslation example, then diff the public-goods replay
# output across languages (03-worked-translations.md §2 and §4).
# Missing toolchains are reported as NOT BUILT. They are never counted as passes.
# Run from anywhere; writes only to a temp dir.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
PG="$HERE/public_goods"
OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT   # cleaned up on normal exit and on interrupt
cd "$ROOT"
rc=0
have() { command -v "$1" >/dev/null 2>&1; }
# Compilers: honour CC/CXX (on macOS `gcc` is Apple clang). -ffp-contract=off keeps FMA contraction off
# under clang too, one of the floating-point conditions for replay identity (guide §5).
CC="${CC:-gcc}"; CXX="${CXX:-g++}"
FPFLAGS=(-ffp-contract=off)

echo "== semantics kernel (manual-documented behaviours) =="
python3 "$HERE/zt_semantics.py" || rc=1
# ZtArray index round-to-nearest + clamp [ZT §3.12.5] (01 §5.2-5.3, 02 §4.4) in every required port:
# the write to p[30] lands in p[20]. The index tie rule is [UNSPECIFIED] (01 U5); the current default
# is zt_round ties-away-from-zero (unconfirmed, pending P4b). Missing toolchain => NOT BUILT, never a
# false pass.
SEM="$HERE/semantics"
echo "-- ZtArray clamp test (Python reference passed above via zt_semantics.test_array_clamp) --"
if have "$CC"; then
  "$CC" -std=c11 -O2 -Wall -Wextra -Wpedantic -Werror "${FPFLAGS[@]}" "$SEM/zt_array.c" -lm -o "$OUT/zt_array_c" \
    && "$OUT/zt_array_c" || rc=1
else echo "zt_array c       NOT BUILT (no $CC)"; fi
if have "$CXX"; then
  "$CXX" -std=c++17 -O2 -Wall -Wextra -Werror "${FPFLAGS[@]}" "$SEM/zt_array.cpp" -o "$OUT/zt_array_cpp" \
    && "$OUT/zt_array_cpp" || rc=1
else echo "zt_array cpp     NOT BUILT (no $CXX)"; fi
if have rustc; then
  rustc --edition 2021 -O "$SEM/zt_array.rs" -o "$OUT/zt_array_rs" \
    && "$OUT/zt_array_rs" || rc=1
else echo "zt_array rust    NOT BUILT (no rustc)"; fi
if have node; then
  node "$SEM/zt_array.mjs" || rc=1
else echo "zt_array js      NOT BUILT (no node)"; fi
if have julia; then
  julia "$SEM/zt_array.jl" || rc=1
else echo "zt_array julia   NOT BUILT (no julia)"; fi

echo "== public goods: build + replay =="
python3 "$PG/pg.py" replay > "$OUT/py.txt" && echo "python  ran" || rc=1
if have "$CC"; then
  "$CC" -std=c11 -O2 -Wall -Wextra -Wpedantic -Werror "${FPFLAGS[@]}" -I ports/c "$PG/pg.c" ports/c/core/ba_core.c -lm -o "$OUT/pg_c" \
    && "$OUT/pg_c" replay > "$OUT/c.txt" && echo "c       ran" || rc=1
else echo "c       NOT BUILT (no $CC)"; fi
if have "$CXX"; then
  "$CXX" -std=c++17 -O2 -Wall -Wextra -Werror "${FPFLAGS[@]}" -I ports/cpp/include "$PG/pg.cpp" -o "$OUT/pg_cpp" \
    && "$OUT/pg_cpp" replay > "$OUT/cpp.txt" && echo "cpp     ran" || rc=1
else echo "cpp     NOT BUILT (no $CXX)"; fi
RLIB=ports/rust/target/release/libbaseagent.rlib
if have rustc && [ -f "$RLIB" ]; then
  rustc --edition 2021 -O --extern baseagent="$RLIB" "$PG/pg.rs" -o "$OUT/pg_rs" \
    && "$OUT/pg_rs" replay > "$OUT/rs.txt" && echo "rust    ran" || rc=1
else echo "rust    NOT BUILT (need rustc + $RLIB; run: cd ports/rust && cargo build --release --offline)"; fi
if have node; then
  node "$PG/pg.mjs" replay > "$OUT/js.txt" && echo "js/endo ran (see ses= line on stderr)" || rc=1
else echo "js/endo NOT BUILT (no node)"; fi
if have julia; then
  julia "$PG/pg.jl" replay > "$OUT/jl.txt" && echo "julia   ran" || rc=1
else echo "julia   NOT BUILT (no julia; see ports/julia/install-julia.sh)"; fi
# Optional SES-hardened Endo run: only when `ses` is installed in the scoped, gitignored node_modules
# (npm ci --ignore-scripts in $PG). Its output goes to $OUT/ses.txt, so the diff loop below compares
# it against the Python reference automatically. stderr must show ses=true for the run to count as hardened.
if have node && [ -d "$PG/node_modules/ses" ]; then
  node "$PG/pg-ses.mjs" replay > "$OUT/ses.txt" 2> "$OUT/ses.stderr" \
    && echo "ses/endo ran ($(grep -o 'ses=[a-z]*' "$OUT/ses.stderr" | head -1); hardened)" || rc=1
else echo "ses/endo NOT RUN (no $PG/node_modules/ses; run: cd $PG && npm ci --ignore-scripts)"; fi

echo "== double auction (contracts-table encoding, Python) =="
python3 "$HERE/double_auction/da.py" 42 25 || rc=1

echo "== cross-language replay diff (reference: python) =="
for f in "$OUT"/*.txt; do
  [ "$(basename "$f")" = py.txt ] && continue
  if diff -q "$OUT/py.txt" "$f" >/dev/null; then echo "IDENTICAL  $(basename "$f" .txt)"
  else echo "DIFFERENT  $(basename "$f" .txt)"; diff "$OUT/py.txt" "$f"; rc=1; fi
done
tail -1 "$OUT/py.txt"
exit $rc
