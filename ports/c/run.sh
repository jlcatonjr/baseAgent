#!/usr/bin/env bash
# run.sh — build + run the baseAgent C bare-metal anchor (the CANONICAL Track-E anchor, doc 08 §5).
#
# Compiles the three canonical models against the small C11 core (no external deps) with clang,
# runs each in-session, asserts the classic emergent result, and writes a baseagent-trace/v1 JSON
# sample per model under viz/samples/. Exit non-zero if any model's assertions or trace write fail.
set -euo pipefail

# Resolve paths relative to this script so it runs from anywhere; traces land at repo-root viz/samples.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"
BUILD="$HERE/build"
CC="${CC:-clang}"
CFLAGS=(-std=c11 -O2 -Wall -Wextra -Wpedantic)
CORE=("$HERE/core/ba_core.c" "$HERE/core/ba_trace.c")

mkdir -p "$BUILD" "$REPO_ROOT/viz/samples"
cd "$REPO_ROOT"   # traces are written to the relative path viz/samples/... — run from repo root

echo "clang: $($CC --version | head -1)"
echo "== compiling (clang -std=c11 -O2) =="
for model in schelling sugarscape zi_traders; do
    "$CC" "${CFLAGS[@]}" -I"$HERE" "$HERE/$model.c" "${CORE[@]}" -lm -o "$BUILD/$model"
    echo "  built $BUILD/$model"
done

rc=0
for model in schelling sugarscape zi_traders; do
    echo
    echo "======================================================================"
    echo "RUN: $model"
    echo "======================================================================"
    if ! "$BUILD/$model"; then
        echo "!! $model reported a FAILED assertion or trace write"
        rc=1
    fi
done

echo
echo "== trace samples =="
ls -l "$REPO_ROOT"/viz/samples/c-*.trace.json 2>/dev/null || { echo "no traces written"; rc=1; }

exit $rc
