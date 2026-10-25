#!/usr/bin/env bash
# build-cxx.sh — build + validate the C++ augmented-agent component (Route-W), the C++ sibling of
# build-ccpp.sh. Same frozen WIT world, same `step` export; the guest (wasm/cxx/src/guest.cpp) is a
# pure actuator so its trajectory is identical to the C guest — this proves C++ ALSO compiles to a
# valid, contained Route-W component. Needs wasi-sdk. Run after 00-install-toolchain.sh.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
# WASI_SDK / ADAPTER defaults ($HOME/.local/...) come from lib.sh — one source of truth.
[ -x "$WASI_SDK/bin/clang++" ] || die "wasi-sdk clang++ not at \$WASI_SDK ($WASI_SDK) — run 00-install-toolchain.sh or set WASI_SDK"
[ -f "$ADAPTER" ] || die "WASI reactor adapter not at \$ADAPTER ($ADAPTER) — set ADAPTER=..."
need wasm-tools; need jco; need node
have wit-bindgen || die "missing 'wit-bindgen' CLI — cargo install wit-bindgen-cli (00-install adds it)"

# BUILD_OUT: optional output dir (default lib.sh $ART), e.g. a scratch dir for a rebuild-and-compare that must not
# replace the committed actuator artifacts.
ART="${BUILD_OUT:-$ART}"; case "$ART" in /*) ;; *) die "BUILD_OUT must be an absolute path (the script cd's)";; esac
CLEAN_PATH="$(wasm_opt_free_path)"   # lib.sh: no post-link wasm-opt (the .wasm is exactly clang + wasm-ld output)
cd "$WASM_DIR/cxx"
mkdir -p src/generated "$ART"
log "generate C bindings from the frozen WIT (wit-bindgen c) — shared C ABI, consumed from C++"
wit-bindgen c "$REPO_ROOT/wit" --world augmented-agent --out-dir src/generated && ok "bindings generated"

# Same binding shape as the C build: augmented_agent.{c,h} + augmented_agent_component_type.o (the .o
# defines __component_type_object_force_link_* and MUST be linked).
GEN=src/generated
# -mexec-model=reactor is a LINK-time option (rejected at -c), so keep it out of the compile flags.
COMPILE=(--target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" -Wall -Wextra -O2 -I src -I "$GEN")
repro_cflags_set   # lib.sh path hygiene: no checkout/home/wasi-sdk path in the artifact
COMPILE+=("${REPRO_CFLAGS[@]}")
CXXFLAGS=("${COMPILE[@]}" -std=c++17 -fno-exceptions -fno-rtti)   # freestanding-safe: keep imports = the 4 caps
CFLAGS=("${COMPILE[@]}" -std=c11)
LINK=(--target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" -mexec-model=reactor -O2)

log "compile C++ guest (clang++) + C bindings (clang) -> objects, then link -> core module"
PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang++" "${CXXFLAGS[@]}" -c src/guest.cpp -o "$ART/cxx-guest.o"
PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang"   "${CFLAGS[@]}"   -c "$GEN/augmented_agent.c" -o "$ART/cxx-bindings.o"
PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang++" "${LINK[@]}" "$ART/cxx-guest.o" "$ART/cxx-bindings.o" "$GEN/augmented_agent_component_type.o" -o "$ART/cxx-augmented.core.wasm"
rm -f "$ART/cxx-guest.o" "$ART/cxx-bindings.o"
ok "core -> $ART/cxx-augmented.core.wasm"

log "core -> component (adapt wasi_snapshot_preview1 with the reactor adapter)"
wasm-tools component new "$ART/cxx-augmented.core.wasm" --adapt "wasi_snapshot_preview1=$ADAPTER" -o "$ART/cxx-augmented.component.wasm"
log "GATE (Level-2): world-binding via wasm-tools"
wasm-tools validate --features component-model "$ART/cxx-augmented.component.wasm" && ok "world-binding valid"
wasm-tools component wit "$ART/cxx-augmented.component.wasm" | grep -E "world|import|export step"

log "transpile + run the REAL component through the Component-Model host (matches build-ccpp's depth)"
rm -rf "$ART/cxx-augmented-transpiled"   # no stale cores from an earlier build are hashed into the record
jco transpile "$ART/cxx-augmented.component.wasm" --instantiation async -o "$ART/cxx-augmented-transpiled"
node "$WASM_DIR/harness/run-component.mjs" "$ART/cxx-augmented-transpiled"
ok "transpiled + ran -> $ART/cxx-augmented-transpiled/"

# Provenance record (2026-10-23): in this build's own transpiled dir, so no record claims another build's files in the
# shared drop-zone; root artifacts via BI_EXTRA_WASM. Checked by wasm/scripts/check-artifacts-fresh.mjs.
BI_TOOLCHAIN="$("$WASI_SDK/bin/clang++" --version | head -1); $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version); adapter sha256 $(shasum -a 256 "$ADAPTER" | cut -d' ' -f1)" \
BI_WASM_CMD="clang++ ${CXXFLAGS[*]:-} / clang ${CFLAGS[*]:-}; link ${LINK[*]:-}; wasm-tools component new --adapt reactor; jco transpile --instantiation async" \
BI_SOURCES="wasm/cxx/src/guest.cpp wit/baseagent-abm.wit wasm/scripts/build-cxx.sh wasm/scripts/lib.sh" \
BI_EXTRA_WASM="$ART/cxx-augmented.core.wasm $ART/cxx-augmented.component.wasm" \
  write_build_info cxx-augmented "$ART/cxx-augmented-transpiled"
