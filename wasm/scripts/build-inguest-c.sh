#!/usr/bin/env bash
# build-inguest-c.sh — the C in-guest model components c-schelling, c-sugarscape, c-zi (world model-guest,
# wit-model/baseagent-model.wit; plan tmp/by-week/2026-W40/wasm-inguest-ccpp.plan.md, pairs csv rows c-*).
#
# One component per seam. Each links the UNCHANGED port (ports/c/<model>.c + core/ba_core.c + core/ba_trace.c,
# through wasm/inguest/c/<seam>_guest.c, which renames main) with the shared transport
# wasm/inguest/common/decider_transport.c and the wit-bindgen c bindings, as a wasm32-wasip1 REACTOR, compiled
# with -DBA_TRANSPORT_DECIDER: the ports' decision code is the same, the ASK line becomes a typed decider.ask
# (core/ba_augmented.h TRANSPORT SWITCH) and the END line becomes run()'s return value.
#
# Output: wasm/wasm-artifacts/inguest/c/{<seam>.core.wasm, <seam>.component.wasm, IMPORTS.<seam>.wit,
# transpiled/<seam>/, generated/, SHA256SUMS, BUILD-INFO.json}; seam = schelling | sugarscape | zi.
#
# Flags mirror build-cmd-c.sh (the certified command modules): -std=c11 -O2 -Wall -Wextra -Wpedantic, plus
# -ffp-contract=on (states the native default; core wasm has no fma) and -D_DEFAULT_SOURCE (header visibility only,
# for clock_gettime in the unreachable --stream path). Added here: -mexec-model=reactor, -DBA_TRANSPORT_DECIDER,
# -DBA_GUEST_SEAM. Post-link wasm-opt is suppressed (lib.sh wasm_opt_free_path). WASI_SDK from lib.sh
# wasi_sdk_resolve (D12). Local tools only; no network.
#
# Native identity: the switch is a preprocessor branch, so native builds are unchanged; verify with the native
# build of ports/c/run.sh flags from HEAD vs the working tree (byte-identical binaries + preprocessed TUs).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/inguest-common.sh"
wasi_sdk_resolve
[ -x "$WASI_SDK/bin/clang" ] || die "wasi-sdk clang not at \$WASI_SDK ($WASI_SDK) — set WASI_SDK"
need wasm-tools; need wit-bindgen; need jco; need node

SRC="$REPO_ROOT/ports/c"
GUEST="$WASM_DIR/inguest"
OUT="$ART/inguest/c"
mkdir -p "$OUT"
inguest_bindings "$OUT"
GEN="$OUT/generated"

CFLAGS=(--target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot" -mexec-model=reactor
        -std=c11 -O2 -Wall -Wextra -Wpedantic -ffp-contract=on -D_DEFAULT_SOURCE -DBA_TRANSPORT_DECIDER
        -I "$SRC" -I "$GEN")
repro_cflags_set   # lib.sh path hygiene: no checkout/home/wasi-sdk path in the artifact
CFLAGS+=("${REPRO_CFLAGS[@]}")
CLEAN_PATH="$(wasm_opt_free_path)"
WASI_CLANG_VER="$("$WASI_SDK/bin/clang" --version | head -1)"
log "wasi-sdk ($WASI_SDK_SOURCE): $WASI_CLANG_VER; post-link wasm-opt suppressed"

SEAMS="${SEAMS:-schelling sugarscape zi}"
for seam in $SEAMS; do
  log "compile c-$seam -> inguest/c/$seam.core.wasm"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${CFLAGS[@]}" "-DBA_GUEST_SEAM=\"$seam\"" \
    "$GUEST/c/${seam}_guest.c" "$SRC/core/ba_core.c" "$SRC/core/ba_trace.c" "$GUEST/common/decider_transport.c" \
    "$GEN/model_guest.c" "$GEN/model_guest_component_type.o" -lm -o "$OUT/$seam.core.wasm"
  ok "$OUT/$seam.core.wasm"
  inguest_component "$OUT" "$seam" c
done

BI_TOOLCHAIN="$WASI_CLANG_VER; $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version)" \
BI_WASM_CMD="clang $(repro_flags_doc "${CFLAGS[@]}") -DBA_GUEST_SEAM=<seam> wasm/inguest/c/<seam>_guest.c core/ba_core.c core/ba_trace.c wasm/inguest/common/decider_transport.c model_guest.c model_guest_component_type.o -lm with $REPRO_CFLAGS_DOC; wasm-tools component new --adapt (reactor); jco transpile --instantiation async" \
BI_SOURCES="ports/c wasm/inguest/c wasm/inguest/common wit-model/baseagent-model.wit wasm/scripts/build-inguest-c.sh wasm/scripts/inguest-common.sh wasm/scripts/lib.sh wasm/allowlists/component-model-guest.json experiments/battery/compare_common.mjs" \
  write_build_info c-inguest "$OUT"
