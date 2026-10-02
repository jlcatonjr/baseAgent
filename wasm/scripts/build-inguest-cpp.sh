#!/usr/bin/env bash
# build-inguest-cpp.sh — the C++ in-guest model components cpp-schelling, cpp-sugarscape, cpp-zi (world model-guest,
# wit-model/baseagent-model.wit; plan tmp/by-week/2026-W40/wasm-inguest-ccpp.plan.md, pairs csv rows cpp-*).
#
# One component per seam. Each compiles the UNCHANGED port (ports/cpp/src/<model>.cpp + include/baseagent/*.hpp,
# through wasm/inguest/cpp/<seam>_guest.cpp, which renames main) with -DBA_TRANSPORT_DECIDER (augmented.hpp and
# scheduler.hpp TRANSPORT SWITCH: the ASK line becomes a typed decider.ask, the END line run()'s return value) and
# links it, as a wasm32-wasip1 REACTOR, with the shared C transport wasm/inguest/common/decider_transport.c and the
# wit-bindgen c bindings (both compiled as C11).
#
# Output: wasm/wasm-artifacts/inguest/cpp/{<seam>.core.wasm, <seam>.component.wasm, IMPORTS.<seam>.wit,
# transpiled/<seam>/, generated/, obj/, SHA256SUMS, BUILD-INFO.json}; seam = schelling | sugarscape | zi.
#
# Flags mirror build-cmd-cpp.sh (the certified command modules): -std=c++17 -O2 -Wall -Wextra -ffp-contract=on
# -fno-exceptions (wasi-sdk ships no C++ exception runtime; BA_INVARIANT_FAIL is fputs+abort here, D13; RTTI kept).
# Added here: -mexec-model=reactor, -DBA_TRANSPORT_DECIDER, -DBA_GUEST_SEAM (transport TU). Post-link wasm-opt is
# suppressed (lib.sh wasm_opt_free_path). WASI_SDK from lib.sh wasi_sdk_resolve (D12). Local tools only; no network.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/inguest-common.sh"
wasi_sdk_resolve
[ -x "$WASI_SDK/bin/clang++" ] || die "wasi-sdk clang++ not at \$WASI_SDK ($WASI_SDK) — set WASI_SDK"
need wasm-tools; need wit-bindgen; need jco; need node

SRC="$REPO_ROOT/ports/cpp"
GUEST="$WASM_DIR/inguest"
OUT="$ART/inguest/cpp"
mkdir -p "$OUT/obj"
inguest_bindings "$OUT"
GEN="$OUT/generated"

TARGET=(--target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot")   # -mexec-model=reactor is link-only (below)
repro_cflags_set   # lib.sh path hygiene: no checkout/home/wasi-sdk path in the artifact
TARGET+=("${REPRO_CFLAGS[@]}")
CFLAGS=("${TARGET[@]}" -std=c11 -O2 -Wall -Wextra -I "$GEN")
CXXFLAGS=("${TARGET[@]}" -std=c++17 -O2 -Wall -Wextra -ffp-contract=on -fno-exceptions -DBA_TRANSPORT_DECIDER
          -I "$SRC/include" -I "$SRC/src")
CLEAN_PATH="$(wasm_opt_free_path)"
WASI_CXX_VER="$("$WASI_SDK/bin/clang++" --version | head -1)"
log "wasi-sdk ($WASI_SDK_SOURCE): $WASI_CXX_VER; post-link wasm-opt suppressed"

PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${CFLAGS[@]}" -c "$GEN/model_guest.c" -o "$OUT/obj/model_guest.o"

SEAMS="${SEAMS:-schelling sugarscape zi}"
for seam in $SEAMS; do
  log "compile cpp-$seam -> inguest/cpp/$seam.core.wasm"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${CFLAGS[@]}" "-DBA_GUEST_SEAM=\"$seam\"" \
    -c "$GUEST/common/decider_transport.c" -o "$OUT/obj/decider_transport.$seam.o"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang++" "${CXXFLAGS[@]}" -mexec-model=reactor "$GUEST/cpp/${seam}_guest.cpp" \
    "$OUT/obj/decider_transport.$seam.o" "$OUT/obj/model_guest.o" "$GEN/model_guest_component_type.o" \
    -o "$OUT/$seam.core.wasm"
  ok "$OUT/$seam.core.wasm"
  inguest_component "$OUT" "$seam" cpp
done

BI_TOOLCHAIN="$WASI_CXX_VER; $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version)" \
BI_WASM_CMD="clang++ $(repro_flags_doc "${CXXFLAGS[@]}") -mexec-model=reactor wasm/inguest/cpp/<seam>_guest.cpp decider_transport.<seam>.o model_guest.o model_guest_component_type.o (C TUs: clang $(repro_flags_doc "${CFLAGS[@]}") [-DBA_GUEST_SEAM=<seam>]) with $REPRO_CFLAGS_DOC; wasm-tools component new --adapt (reactor); jco transpile --instantiation async" \
BI_SOURCES="ports/cpp/src ports/cpp/include wasm/inguest/cpp wasm/inguest/common wit-model/baseagent-model.wit wasm/scripts/build-inguest-cpp.sh wasm/scripts/inguest-common.sh wasm/scripts/lib.sh wasm/allowlists/component-model-guest.json experiments/battery/compare_common.mjs" \
  write_build_info cpp-inguest "$OUT"
