#!/usr/bin/env bash
# build-inguest-test.sh — build the model-guest TEST component (P0-HOST plumbing proof; plan
# tmp/by-week/2026-W40/wasm-in-guest-models.plan.md). Not a model: wasm/inguest-test/src/guest.c makes scripted
# decider.ask calls so experiments/battery/test_inguest_host.mjs can exercise the WIT (wit-model/), the C
# bindings, the component build, the jco transpile and experiments/battery/inguest_cell.mjs end to end.
#
# Output: wasm/wasm-artifacts/inguest-test/{inguest-test.core.wasm, inguest-test.component.wasm,
# IMPORTS.inguest-test.wit, generated/, transpiled/inguest-test/ (jco, async instantiation), SHA256SUMS,
# BUILD-INFO.json}.
#
# The component half is the SAME code as the model components (wasm/scripts/inguest-common.sh: inguest_bindings,
# inguest_component): adapter only when the core imports wasi_snapshot_preview1, validate, IMPORTS.<seam>.wit read
# off the binary (W5), and the import-policy check against wasm/allowlists/component-model-guest.json with the c set
# (same wasi-sdk toolchain and reactor adapter as the C model components).
# Local tools only (wasi-sdk clang, wit-bindgen, wasm-tools, jco, node); no network.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/inguest-common.sh"
wasi_sdk_resolve
[ -x "$WASI_SDK/bin/clang" ] || die "wasi-sdk clang not at \$WASI_SDK ($WASI_SDK) — set WASI_SDK"
need wasm-tools; need wit-bindgen; need jco; need node

SRC="$WASM_DIR/inguest-test/src"
OUT="$ART/inguest-test"
SEAM=inguest-test
mkdir -p "$OUT"
inguest_bindings "$OUT"
GEN="$OUT/generated"

CFLAGS=(--target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot" -mexec-model=reactor -O2 -Wall -Wextra -std=c11 -I "$GEN")
repro_cflags_set   # lib.sh path hygiene: no checkout/home/wasi-sdk path in the artifact
CFLAGS+=("${REPRO_CFLAGS[@]}")
log "compile guest -> core module (wasm-opt suppressed)"
PATH="$(wasm_opt_free_path)" "$WASI_SDK/bin/clang" "${CFLAGS[@]}" "$SRC/guest.c" "$GEN/model_guest.c" \
  "$GEN/model_guest_component_type.o" -o "$OUT/$SEAM.core.wasm"
ok "$OUT/$SEAM.core.wasm"
inguest_component "$OUT" "$SEAM" c

BI_TOOLCHAIN="$("$WASI_SDK/bin/clang" --version | head -1); $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version)" \
BI_WASM_CMD="clang $(repro_flags_doc "${CFLAGS[@]}") guest.c model_guest.c model_guest_component_type.o with $REPRO_CFLAGS_DOC; wasm-tools component new [--adapt reactor]; jco transpile --instantiation async" \
BI_SOURCES="wasm/inguest-test/src/guest.c wit-model/baseagent-model.wit wasm/scripts/build-inguest-test.sh wasm/scripts/inguest-common.sh wasm/scripts/lib.sh wasm/allowlists/component-model-guest.json experiments/battery/compare_common.mjs" \
write_build_info inguest-test "$OUT"
