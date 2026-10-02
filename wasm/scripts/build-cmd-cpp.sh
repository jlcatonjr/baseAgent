#!/usr/bin/env bash
# build-cmd-cpp.sh — P0-CMD-CPP (plan tmp/by-week/2026-W40/wasm-in-guest-models.plan.md, wave 0/1).
#
# Compiles the C++ port models (ports/cpp/src/<model>.cpp + include/baseagent/*.hpp) to wasm32-wasip1
# COMMAND modules (a `_start` export) that speak the port's existing stdio ASK protocol, so
# experiments/battery/compare_cmd_native.mjs can drive the native and the WebAssembly leg of the same
# source through runNativeAugmented. Output: wasm/wasm-artifacts/cmd/cpp/<seam>.wasm (seam = schelling |
# sugarscape | zi | dga), plus SHA256SUMS and BUILD-INFO.json in the same directory.
#
# Source change: the port's five invariant-guard `throw` sites now go through BA_INVARIANT_FAIL
# (include/baseagent/invariant.hpp, decision D13), whose NATIVE expansion is token-identical to the old
# `throw E(msg)`. Verified 2026-10-02: native binaries built from the 9f8621f sources and from the working
# tree are byte-identical for all four models (Apple clang 17, the flags below).
#
# With REBUILD_NATIVE=1 it also rebuilds the NATIVE binaries ports/cpp/build/<model> from the same sources
# (default off), so both legs come from one tree.
#
# Flags mirror the native build (ports/cpp/README.md one-liner):
#   clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/<model>.cpp
# Additions for the wasm target only:
#   -fno-exceptions  wasi-sdk ships no C++ exception runtime. BA_INVARIANT_FAIL is `throw` natively and
#                    fputs+abort() (a wasm trap) here. None of the throws is caught anywhere.
#   RTTI kept on     Endowment::get_as uses dynamic_cast.
#   -ffp-contract=on stated explicitly to MIRROR the native default (Apple clang/arm64 default is `on`,
#                    and the native binaries do contain fmadd). Core wasm has no fused multiply-add, so in
#                    the .wasm it contracts nothing: a known potential source of last-bit divergence vs
#                    native on float paths (diagnosed by the cmd-vs-native comparison, not assumed).
#
# Post-link wasm-opt is suppressed (lib.sh wasm_opt_free_path: any wasm-opt found on PATH, which the clang
# wasm driver would otherwise run when -O is given), so the .wasm is exactly clang + wasm-ld output.
# WASI_SDK comes from lib.sh wasi_sdk_resolve (an exported WASI_SDK wins; /opt/wasi-sdk is a read-only
# fallback, D12). SHA256SUMS and BUILD-INFO.json come from lib.sh write_build_info.
#
# Confinement (W1): NONE claimed by this artifact. A command module's authority is its WASI import
# surface plus whatever the runner grants; under node:wasi (not a sandbox) that is stdio + args only
# when run with no preopens. Builds need only the local wasi-sdk; no network.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
wasi_sdk_resolve
[ -x "$WASI_SDK/bin/clang++" ] || die "wasi-sdk clang++ not at \$WASI_SDK ($WASI_SDK) — set WASI_SDK"
need node

SRC="$REPO_ROOT/ports/cpp"
OUT="$ART/cmd/cpp"
mkdir -p "$OUT"
# macOS sandbox: clang may be unable to create its module cache under the default TMPDIR.
export TMPDIR="${TMPDIR:-/tmp}"

COMMON=(-std=c++17 -O2 -Wall -Wextra)
CXXFLAGS=(--target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot"
          "${COMMON[@]}" -ffp-contract=on -fno-exceptions
          -I "$SRC/include")
repro_cflags_set   # lib.sh path hygiene: no checkout/home/wasi-sdk path in the artifact
CXXFLAGS+=("${REPRO_CFLAGS[@]}")
CLEAN_PATH="$(wasm_opt_free_path)"
log "post-link wasm-opt suppressed (PATH filtered)"
WASI_CXX_VER="$("$WASI_SDK/bin/clang++" --version | head -1)"
log "wasi-sdk ($WASI_SDK_SOURCE): $WASI_CXX_VER"

# seam:model pairs (the seam names follow NATIVE_AUGMENTED in native_augmented_host.mjs)
SEAMS="${SEAMS:-schelling:schelling sugarscape:sugarscape zi:zi_traders dga:dga}"
for pair in $SEAMS; do
  seam="${pair%%:*}"; model="${pair##*:}"
  log "compile $model.cpp -> cmd/cpp/$seam.wasm"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang++" "${CXXFLAGS[@]}" "$SRC/src/$model.cpp" -o "$OUT/$seam.wasm"
  ok "$OUT/$seam.wasm"
done

CXX="${CXX:-clang++}"
NATIVE_BINS=""
if rebuild_native_enabled; then
  mkdir -p "$SRC/build"
  for pair in $SEAMS; do
    model="${pair##*:}"
    log "native: $CXX $model.cpp -> ports/cpp/build/$model"
    "$CXX" "${COMMON[@]}" -I "$SRC/include" "$SRC/src/$model.cpp" -o "$SRC/build/$model"
    ok "$SRC/build/$model"
    NATIVE_BINS="$NATIVE_BINS ports/cpp/build/$model"
  done
fi

BI_TOOLCHAIN="wasm: $WASI_CXX_VER; native: $("$CXX" --version | head -1)" \
BI_WASM_CMD="clang++ $(repro_flags_doc "${CXXFLAGS[@]}") src/<model>.cpp with $REPRO_CFLAGS_DOC" \
BI_NATIVE_CMD="$CXX ${COMMON[*]} -I ports/cpp/include src/<model>.cpp" \
BI_SOURCES="ports/cpp/src ports/cpp/include wasm/scripts/build-cmd-cpp.sh wasm/scripts/lib.sh" BI_NATIVE_BINS="$NATIVE_BINS" \
  write_build_info cpp "$OUT"
