#!/usr/bin/env bash
# build-ccpp.sh — build + validate + conformance-test the C augmented-agent component (Route-W). The
# C++ sibling is build-cxx.sh (cxx-augmented); this builds the C guest (ccpp-augmented, historic name).
# Mirrors wasm/ccpp/BUILD.md. Needs wasi-sdk. Run after 00-install-toolchain.sh.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
# WASI_SDK / ADAPTER defaults ($HOME/.local/...) come from lib.sh — one source of truth.
[ -x "$WASI_SDK/bin/clang" ] || die "wasi-sdk clang not at \$WASI_SDK ($WASI_SDK) — run 00-install-toolchain.sh or set WASI_SDK"
[ -f "$ADAPTER" ] || die "WASI reactor adapter not at \$ADAPTER ($ADAPTER) — set ADAPTER=..."
need wasm-tools; need jco; need node
have wit-bindgen || die "missing 'wit-bindgen' CLI — cargo install wit-bindgen-cli (00-install adds it)"

# BUILD_OUT: optional output dir (default lib.sh $ART), e.g. a scratch dir for a rebuild-and-compare that must not
# replace the committed actuator artifacts.
ART="${BUILD_OUT:-$ART}"; case "$ART" in /*) ;; *) die "BUILD_OUT must be an absolute path (the script cd's)";; esac
CLEAN_PATH="$(wasm_opt_free_path)"   # lib.sh: no post-link wasm-opt (the .wasm is exactly clang + wasm-ld output)
cd "$WASM_DIR/ccpp"
mkdir -p src/generated "$ART"
log "generate C bindings from the frozen WIT (wit-bindgen c)"
wit-bindgen c "$REPO_ROOT/wit" --world augmented-agent --out-dir src/generated && ok "bindings generated"

# wit-bindgen 0.61 emits UNDERSCORE names: augmented_agent.{c,h} + augmented_agent_component_type.o.
# The .o MUST be linked (it defines __component_type_object_force_link_*). (Validated in-session.)
GEN=src/generated
CFLAGS=(--target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" -mexec-model=reactor -Wall -Wextra -std=c11 -I src -I "$GEN")
repro_cflags_set   # lib.sh path hygiene: no checkout/home/wasi-sdk path in the artifact
CFLAGS+=("${REPRO_CFLAGS[@]}")
log "compile honest guest -> core module"
PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${CFLAGS[@]}" -O2 src/guest.c "$GEN/augmented_agent.c" "$GEN/augmented_agent_component_type.o" -o "$ART/ccpp-augmented.core.wasm"
ok "core -> $ART/ccpp-augmented.core.wasm"
log "compile containment probe -> STANDALONE core module (-O1 preserves the deliberate UB)"
# The probe is standalone (its own exports; NOT the augmented-agent world) — do NOT link the generated
# bindings (they demand the honest `step` export). Its one forged capability call is left as an
# undefined wasm import (--allow-undefined); the point is that the boundary denies it, not that it links.
rm -f "$ART/ccpp-probe.core.wasm"   # the probe may fail to build (non-fatal): never record an old one
PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${CFLAGS[@]}" -O1 -Wl,--allow-undefined containment-probe.c -o "$ART/ccpp-probe.core.wasm" || warn "probe build failed (non-fatal, diagnostic only)"

log "core -> component (adapt wasi_snapshot_preview1 with the reactor adapter)"
wasm-tools component new "$ART/ccpp-augmented.core.wasm" --adapt "wasi_snapshot_preview1=$ADAPTER" -o "$ART/ccpp-augmented.component.wasm"
log "GATE (Level-2): world-binding via wasm-tools (NOT node)"
wasm-tools validate --features component-model "$ART/ccpp-augmented.component.wasm" && ok "world-binding valid"
wasm-tools component wit "$ART/ccpp-augmented.component.wasm" | grep -E "world|import|export step"

log "transpile + run the REAL component through the Component-Model host (validated in-session)"
rm -rf "$ART/ccpp-augmented-transpiled"   # no stale cores from an earlier build are hashed into the record
jco transpile "$ART/ccpp-augmented.component.wasm" --instantiation async -o "$ART/ccpp-augmented-transpiled"
node "$WASM_DIR/harness/run-component.mjs" "$ART/ccpp-augmented-transpiled"

# Provenance record (2026-10-23): in this build's own transpiled dir, so no record claims another build's files in the
# shared drop-zone; root artifacts via BI_EXTRA_WASM. Checked by wasm/scripts/check-artifacts-fresh.mjs.
CCPP_EXTRA="$ART/ccpp-augmented.core.wasm $ART/ccpp-augmented.component.wasm"; [ -f "$ART/ccpp-probe.core.wasm" ] && CCPP_EXTRA="$CCPP_EXTRA $ART/ccpp-probe.core.wasm"
BI_TOOLCHAIN="$("$WASI_SDK/bin/clang" --version | head -1); $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version); adapter sha256 $(shasum -a 256 "$ADAPTER" | cut -d' ' -f1)" \
BI_WASM_CMD="clang ${CFLAGS[*]} -O2 (guest), -O1 --allow-undefined (containment probe); wasm-tools component new --adapt reactor; jco transpile --instantiation async" \
BI_SOURCES="wasm/ccpp/src/guest.c wasm/ccpp/containment-probe.c wit/baseagent-abm.wit wasm/scripts/build-ccpp.sh wasm/scripts/lib.sh" \
BI_EXTRA_WASM="$CCPP_EXTRA" \
  write_build_info ccpp-augmented "$ART/ccpp-augmented-transpiled"

echo
log "containment: the wasm sandbox CONTAINS memory-unsafety (blast radius = the guest's linear memory);"
log "the probe's escape attempts cannot reach host/un-imported authority — that is the payoff of Route-W for C/C++."
