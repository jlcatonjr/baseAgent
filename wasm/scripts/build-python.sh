#!/usr/bin/env bash
# build-python.sh — build + validate + Level-2 the Python augmented-agent component (Route-W, 4th spoke).
# Mirrors wasm/python/BUILD.md. Beyond the shared toolchain (wasm-tools/jco/node), the ONE extra
# prerequisite is `componentize-py` (pip; ask-gated by .claude/hooks/constitutional-gate.py, C-5).
# Run after 00-install-toolchain.sh.
#
# Gate split (audit F5 — separate "tooling produces wasm" from "validate/run"):
#   G0  componentize-py binds the frozen RESOURCE imports          (STOP-GATE, audit F1)
#   G1  componentize-py componentize -> python-augmented.component.wasm
#   G2  wasm-tools validate --features component-model             (world-binding; F5 encoder skew)
#   G3  jco transpile + the shared Phase-0 harness (auto-selects preview2-shim WASI for this engine guest)
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need wasm-tools; need jco; need node

# componentize-py: the exact pin + resolution order live in lib.sh componentize_py_resolve (shared with
# build-inguest-python.sh); sets CPY / CPY_VER.
componentize_py_resolve

cd "$WASM_DIR/python"
WIT="$REPO_ROOT/wit"
[ -f "$WIT/baseagent-abm.wit" ] || die "frozen WIT not found at $WIT/baseagent-abm.wit"
log "binding the FROZEN WIT directly from $WIT (no local copy -> nothing to drift)"
mkdir -p "$ART"

log "G0 (STOP-GATE, audit F1): componentize-py emits RESOURCE-import wrappers for the frozen world"
BIND="$WASM_DIR/python/.bindings-probe"
rm -rf "$BIND"; mkdir -p "$BIND"
"$CPY" -d "$WIT" -w augmented-agent bindings "$BIND"
for i in locale rng market model_access; do
  [ -f "$BIND/wit_world/imports/$i.py" ] \
    || die "G0 FAIL: no import wrapper for '$i' — componentize-py cannot bind the resource imports at this version. Port is OOB at the TOOLING layer; report to main, do not fork the WIT."
done
grep -q "def get_model" "$BIND/wit_world/imports/model_access.py" || die "G0 FAIL: model-access accessor not bound"
grep -q "def ask"       "$BIND/wit_world/imports/model_access.py" || die "G0 FAIL: Model.ask resource method not bound"
ok "G0 pass: resource-import wrappers + accessors generated (locale/rng/market/model-access)"
rm -rf "$BIND"

log "G1: componentize guest.py -> component (componentize-py embeds CPython; links full WASI)"
"$CPY" -d "$WIT" -w augmented-agent componentize guest -p . -o "$ART/python-augmented.component.wasm"
ok "component -> $ART/python-augmented.component.wasm ($(du -h "$ART/python-augmented.component.wasm" | cut -f1))"

log "G2 (Level-2): world-binding via wasm-tools (NOT node). A validate FAIL on a componentize-py-"
log "     produced module is the audit-F5 encoder/validator version-skew finding, not a guest bug."
wasm-tools validate --features component-model "$ART/python-augmented.component.wasm" && ok "world-binding valid"
wasm-tools component wit "$ART/python-augmented.component.wasm" | grep -E "world |import baseagent|export step"

log "G3: transpile + run the REAL component through the SHARED Phase-0 harness."
log "     The harness detects this guest's full WASI surface and feeds it real preview2-shim WASI"
log "     automatically (Phase-0 engine-guest upgrade, main-ratified 2026-09-06 — resolves audit F4);"
log "     light guests (Rust/C/Endo.js) keep the no-op stub unchanged."
rm -rf "$ART/python-augmented-transpiled"   # no stale cores from an earlier build are hashed into the record
jco transpile "$ART/python-augmented.component.wasm" --instantiation async -o "$ART/python-augmented-transpiled"
node "$WASM_DIR/harness/run-component.mjs" "$ART/python-augmented-transpiled"

# Provenance record (2026-10-23): in this build's own transpiled dir, so no record claims another build's files in the
# shared drop-zone; root artifacts via BI_EXTRA_WASM. Checked by wasm/scripts/check-artifacts-fresh.mjs.
BI_TOOLCHAIN="componentize-py ${CPY_VER:-?} (pin ${CPY_PIN:-?}); $(wasm-tools --version); jco $(jco --version)" \
BI_WASM_CMD="componentize-py -w augmented-agent componentize guest -p . (wasm/python); jco transpile --instantiation async" \
BI_SOURCES="wasm/python wit/baseagent-abm.wit wasm/scripts/build-python.sh wasm/scripts/lib.sh" \
BI_EXTRA_WASM="$ART/python-augmented.component.wasm" \
  write_build_info python-augmented "$ART/python-augmented-transpiled"
