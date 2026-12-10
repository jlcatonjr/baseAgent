#!/usr/bin/env bash
# build-cmd-c.sh — P0-CMD-C (plan tmp/by-week/2026-W40/wasm-in-guest-models.plan.md, wave 0/1).
#
# Compiles the UNCHANGED C port models (ports/c/<model>.c + core/ba_core.c + core/ba_trace.c) to
# wasm32-wasip1 COMMAND modules (a `_start` export) that speak the port's existing stdio ASK protocol
# (core/ba_augmented.h), so experiments/battery/compare_cmd_native.mjs can drive the native and the
# WebAssembly leg of the same source through runNativeAugmented. Output:
# wasm/wasm-artifacts/cmd/c/<seam>.wasm (seam = schelling | sugarscape | zi | dga), plus SHA256SUMS and
# BUILD-INFO.json (toolchain, flags, sha256) in the same directory.
#
# With REBUILD_NATIVE=1 it also rebuilds the NATIVE binaries ports/c/build/<model> from the same sources
# with the native flags below, so both legs come from one commit (host clang, default `clang`).
#
# Flags mirror the native build (ports/c/run.sh; viz/docs/dga-integration.md for dga):
#   clang -std=c11 -O2 -Wall -Wextra -Wpedantic -I ports/c <model>.c core/ba_core.c core/ba_trace.c -lm
# Additions for the wasm target only:
#   -ffp-contract=on  stated explicitly to MIRROR the native default (Apple clang/arm64 defaults to `on`,
#                     which may fuse a*b+c into fmadd). Core wasm has no fused multiply-add, so the .wasm
#                     contracts nothing: a known potential source of last-bit float divergence vs native,
#                     to be diagnosed by the comparison, not assumed.
#   -lm               wasi-libc's libm (musl-derived), not Apple's libm: the other potential divergence.
#   -D_DEFAULT_SOURCE header visibility only: wasi-libc (musl-derived) hides POSIX declarations such as
#                     clock_gettime under strict -std=c11, which Darwin's headers expose by default. It
#                     changes no code generation; without it schelling.c:273 fails to compile.
#   stack             the wasm-ld default stack is used unless CMD_C_STACK is set (bytes), e.g. for dga.
#
# Post-link wasm-opt is suppressed (lib.sh wasm_opt_free_path), so the .wasm is exactly clang + wasm-ld
# output. WASI_SDK comes from lib.sh wasi_sdk_resolve (an exported WASI_SDK wins; /opt/wasi-sdk is a
# read-only fallback, D12). SHA256SUMS and BUILD-INFO.json come from lib.sh write_build_info.
#
# Confinement (W1): NONE claimed by this artifact. A command module's authority is its WASI import
# surface plus whatever the runner grants; under node:wasi (not a sandbox) that is stdio + args only when
# run with no preopens (experiments/battery/wasi_cmd_runner.mjs). No network; local wasi-sdk only.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
wasi_sdk_resolve
[ -x "$WASI_SDK/bin/clang" ] || die "wasi-sdk clang not at \$WASI_SDK ($WASI_SDK) — set WASI_SDK"
need node

SRC="$REPO_ROOT/ports/c"
OUT="$ART/cmd/c"
mkdir -p "$OUT"
export TMPDIR="${TMPDIR:-/tmp}"

COMMON=(-std=c11 -O2 -Wall -Wextra -Wpedantic -I "$SRC")
WFLAGS=(--target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot" -ffp-contract=on -D_DEFAULT_SOURCE)
[ -n "${CMD_C_STACK:-}" ] && WFLAGS+=("-Wl,-z,stack-size=$CMD_C_STACK")
repro_cflags_set   # lib.sh path hygiene: no checkout/home/wasi-sdk path in the artifact
WFLAGS+=("${REPRO_CFLAGS[@]}")
CORE=("$SRC/core/ba_core.c" "$SRC/core/ba_trace.c")
CLEAN_PATH="$(wasm_opt_free_path)"
log "post-link wasm-opt suppressed (PATH filtered)"
WASI_CLANG_VER="$("$WASI_SDK/bin/clang" --version | head -1)"
log "wasi-sdk ($WASI_SDK_SOURCE): $WASI_CLANG_VER"

# seam:model pairs (seam names follow NATIVE_AUGMENTED in experiments/battery/native_augmented_host.mjs)
SEAMS="${SEAMS:-schelling:schelling sugarscape:sugarscape zi:zi_traders dga:dga}"
for pair in $SEAMS; do
  seam="${pair%%:*}"; model="${pair##*:}"
  log "compile $model.c -> cmd/c/$seam.wasm"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${WFLAGS[@]}" "${COMMON[@]}" "$SRC/$model.c" "${CORE[@]}" -lm -o "$OUT/$seam.wasm"
  ok "$OUT/$seam.wasm"
done

CC="${CC:-clang}"
NATIVE_BINS=""
if rebuild_native_enabled; then
  mkdir -p "$SRC/build"
  for pair in $SEAMS; do
    model="${pair##*:}"
    log "native: $CC $model.c -> ports/c/build/$model"
    "$CC" "${COMMON[@]}" "$SRC/$model.c" "${CORE[@]}" -lm -o "$SRC/build/$model"
    ok "$SRC/build/$model"
    NATIVE_BINS="$NATIVE_BINS ports/c/build/$model"
  done
fi

BI_TOOLCHAIN="wasm: $WASI_CLANG_VER; native: $("$CC" --version | head -1)" \
BI_WASM_CMD="clang $(repro_flags_doc "${WFLAGS[@]}") ${COMMON[*]} <model>.c core/ba_core.c core/ba_trace.c -lm with $REPRO_CFLAGS_DOC" \
BI_NATIVE_CMD="$CC ${COMMON[*]} <model>.c core/ba_core.c core/ba_trace.c -lm" \
BI_SOURCES="ports/c wasm/scripts/build-cmd-c.sh wasm/scripts/lib.sh" BI_NATIVE_BINS="$NATIVE_BINS" \
  write_build_info c "$OUT"
