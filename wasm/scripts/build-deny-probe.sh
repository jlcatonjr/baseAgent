#!/usr/bin/env bash
# build-deny-probe.sh — P0-DENY-PROBE (plan tmp/by-week/2026-W40/wasm-in-guest-models.plan.md).
#
# Compiles wasm/probes/deny_probe.c to a wasm32-wasip1 COMMAND module with the same wasi-sdk and the same
# wasm flags as the C battery modules (build-cmd-c.sh), so it imports from the same wasi-libc:
#   wasm/wasm-artifacts/cmd/probe/deny_probe.wasm  (+ SHA256SUMS, BUILD-INFO.json via lib.sh)
# Driven by experiments/battery/test_deny_probe.mjs under the battery runners' grant.
#
# WASI_SDK from lib.sh wasi_sdk_resolve (exported wins; /opt/wasi-sdk read-only fallback, D12). Post-link
# wasm-opt suppressed (lib.sh wasm_opt_free_path). No network; local toolchain only.
#
# Confinement (W1): none claimed by this artifact. It is a deliberately hostile guest: it ATTEMPTS file,
# environment, socket and non-stdout writes; whether they succeed is decided by the runtime grant.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
wasi_sdk_resolve
[ -x "$WASI_SDK/bin/clang" ] || die "wasi-sdk clang not at \$WASI_SDK ($WASI_SDK) — set WASI_SDK"
need node

SRC="$REPO_ROOT/wasm/probes/deny_probe.c"
OUT="$ART/cmd/probe"
mkdir -p "$OUT"
WFLAGS=(--target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot" -std=c11 -O2 -Wall -Wextra -Wpedantic)
repro_cflags_set   # lib.sh path hygiene: no checkout/home/wasi-sdk path in the artifact
WFLAGS+=("${REPRO_CFLAGS[@]}")
CLEAN_PATH="$(wasm_opt_free_path)"
WASI_CLANG_VER="$("$WASI_SDK/bin/clang" --version | head -1)"
log "wasi-sdk ($WASI_SDK_SOURCE): $WASI_CLANG_VER; post-link wasm-opt suppressed"
PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${WFLAGS[@]}" "$SRC" -o "$OUT/deny_probe.wasm"
ok "$OUT/deny_probe.wasm"

BI_TOOLCHAIN="wasm: $WASI_CLANG_VER" \
BI_WASM_CMD="clang $(repro_flags_doc "${WFLAGS[@]}") wasm/probes/deny_probe.c with $REPRO_CFLAGS_DOC" \
BI_NATIVE_CMD="" \
BI_SOURCES="wasm/probes/deny_probe.c wasm/scripts/build-deny-probe.sh wasm/scripts/lib.sh" BI_NATIVE_BINS="" \
  write_build_info probe "$OUT"
