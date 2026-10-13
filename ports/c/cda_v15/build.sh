#!/usr/bin/env bash
# build.sh -- build the v15 C port (ports/c/cda_v15/build/cda_v15). Offline, no dependencies beyond a C11 compiler.
# -ffp-contract=off and no -ffast-math: every double operation is evaluated as written (no FMA, no reassociation),
# which draw-level conformance (docs/specs/cda-v15.spec.md §10) requires.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CC="${CC:-clang}"
mkdir -p "$HERE/build"
"$CC" -std=c11 -O2 -ffp-contract=off -fno-fast-math -Wall -Wextra -Wpedantic \
    "$HERE/main.c" "$HERE/market.c" "$HERE/rng.c" "$HERE/hashes.c" "$HERE/pyrepr.c" \
    -o "$HERE/build/cda_v15"
