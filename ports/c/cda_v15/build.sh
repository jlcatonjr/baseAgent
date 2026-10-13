#!/usr/bin/env bash
# build.sh -- build the v15 C port (ports/c/cda_v15/build/cda_v15). Offline, no dependencies beyond a C11 compiler
# and python3 (for the generator check).
# -ffp-contract=off and no -ffast-math: every double operation is evaluated as written (no FMA, no reassociation),
# which draw-level conformance (docs/specs/cda-v15.spec.md §10) requires.
# The RNG-vector check (docs/specs/rng/rng-vectors.json, T4-1) gates the build: the binary is compiled to a staging
# name, checked, and installed as build/cda_v15 only when every vector passes; otherwise the build fails.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CC="${CC:-clang}"
PY="${PYTHON:-python3}"
mkdir -p "$HERE/build"
STAGE="$HERE/build/cda_v15.staging"
rm -f "$STAGE"
"$CC" -std=c11 -O2 -ffp-contract=off -fno-fast-math -Wall -Wextra -Wpedantic \
    "$HERE/main.c" "$HERE/market.c" "$HERE/rng.c" "$HERE/hashes.c" "$HERE/pyrepr.c" \
    -o "$STAGE"
if ! "$PY" "$HERE/check_rng_vectors.py" --binary "$STAGE" >&2; then
    rm -f "$STAGE" "$HERE/build/cda_v15"
    echo "build.sh: RNG-vector check failed; not installing build/cda_v15" >&2
    exit 1
fi
mv -f "$STAGE" "$HERE/build/cda_v15"
