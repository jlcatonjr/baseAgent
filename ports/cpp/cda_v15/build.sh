#!/usr/bin/env bash
# Build the C++ port of the v15 market (integration plan items T4-1, T4-4) and gate it on the generator vectors.
# Run from anywhere; offline; standard library only. Output: ports/cpp/cda_v15/build/ (gitignored).
#   CXX=clang++ (default) or any C++17 compiler. Floating point: -ffp-contract=off, no fast-math (spec §10).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
CXX="${CXX:-clang++}"
FLAGS=(-std=c++17 -O2 -ffp-contract=off -fno-fast-math -Wall -Wextra -pedantic)
mkdir -p "$HERE/build"
"$CXX" "${FLAGS[@]}" -o "$HERE/build/rng_vectors" "$HERE/rng_vectors.cpp"
"$CXX" "${FLAGS[@]}" -o "$HERE/build/cda_v15_batch" "$HERE/cda_v15_batch.cpp"
# T4-1 gate: the generator and float text must reproduce every rng vector before the market is used.
"$HERE/build/rng_vectors" "$REPO/docs/specs/rng/rng-vectors.json" >&2
