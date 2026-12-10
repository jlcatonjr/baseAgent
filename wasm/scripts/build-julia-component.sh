#!/usr/bin/env bash
# build-julia-component.sh -- build the GENUINE Component-Model Julia DGA-actuator component (Route W).
#
# This is the Tier-B upgrade of the Julia-WasmGC guest (build-julia-wasmgc.sh, Route J1b). Where J1b
# emits WasmGC (no linear memory) and therefore runs only under a trusted JS host, THIS path emits a
# LINEAR-MEMORY wasm32 core that `wasm-tools component new` wraps into a real WIT component and `jco`
# transpiles -- the same Layer-B pipeline the C/C++/Rust guests use. See wasm/julia/FEASIBILITY.md §7.
#
# HOW IT WORKS (the external-LLVM path; wasm/julia/FEASIBILITY.md §7.3):
#   Julia 1.12.x ships LLVM 18, matching wasi-sdk clang-18. So we ask Julia for the LLVM IR of `step`
#   (InteractiveUtils.code_llvm), retarget its datalayout to clang's exact wasm32 string, and let
#   wasi-clang lower it to linear-memory wasm32. The guest's host imports are declared with
#   `Base.llvmcall` carrying `"wasm-import-module"="$root"` / `"wasm-import-name"="<kebab>"` attributes
#   (NOT `ccall`, which emits jlplt_*_got PLT/GOT stubs unusable as wasm imports), so they surface as
#   the exact Canonical-ABI import names the WIT world declares. The `step` export name is pinned with a
#   `"wasm-export-name"="step"` attribute injected onto its attribute group.
#
# SCALAR ABI (honest boundary, FEASIBILITY §7.4): the world is SCALAR-decomposed (opcode + int args as
# s32, prices as f64) -- no strings/resources. Hand-rolling the string/resource Canonical ABI in Julia
# without a wit-bindgen Julia backend (which does not exist) is the remaining gap; the scalar world is
# the faithful subset the confined ACTUATOR needs (the host computes the policy and serves its parts).
#
#   bash wasm/scripts/build-julia-component.sh          # build the component + transpile + run the gate
#   bash wasm/scripts/build-julia-component.sh --check   # only run the node fidelity gate on an existing build
#
# PRODUCES (all under wasm/wasm-artifacts/, git-ignored like every wasm artifact):
#   julia-dga-augmented.core.wasm        linear-memory core (8 $root scalar imports, export `step`)
#   julia-dga-augmented.component.wasm   the validated WIT component
#   julia-dga-augmented-transpiled/      jco --instantiation async output the viz loads (julia-wasm column)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"
CDIR="$REPO_ROOT/wasm/julia/component"
ART="$REPO_ROOT/wasm/wasm-artifacts"
JULIA="${JULIA:-julia}"
# WASI_SDK default ($HOME/.local/wasi-sdk) + ~/.cargo/bin and $NPM_PREFIX/bin on PATH come from lib.sh —
# the one source of truth shared with the installer and the other build-*.sh. (This script's own
# say/need below intentionally keep its exit-2 "missing tool" convention.)
source "$HERE/lib.sh"
say() { printf '==> %s\n' "$*"; }
need() { command -v "$1" >/dev/null 2>&1 || { echo "missing tool: $1"; exit 2; }; }

gate() {
  need node
  say "fidelity gate: node wasm/julia/component/run-component.mjs"
  ( cd "$REPO_ROOT" && node wasm/julia/component/run-component.mjs )
}

if [ "${1:-}" = "--check" ]; then
  [ -d "$ART/julia-dga-augmented-transpiled" ] || { echo "not built -- run without --check first"; exit 1; }
  gate; exit $?
fi

need wasm-tools; need jco; need node
command -v "$JULIA" >/dev/null 2>&1 || { echo "julia not found -- run 'bash ports/julia/install-julia.sh' (or set \$JULIA)"; exit 2; }
[ -x "$WASI_SDK/bin/clang" ] || { echo "wasi-sdk clang not found at $WASI_SDK -- set \$WASI_SDK"; exit 2; }
say "julia: $("$JULIA" --version)"
say "wasi-clang: $("$WASI_SDK/bin/clang" --version | head -1)"
mkdir -p "$ART"

# 1. Julia -> LLVM IR for `step` (imports declared via attributed llvmcall; see guest.jl).
say "emitting LLVM IR for step (InteractiveUtils.code_llvm)"
"$JULIA" --startup-file=no "$CDIR/guest.jl" > "$ART/julia-dga.step.ll" 2>&1 \
  || { echo "julia IR emission failed:"; sed -n '1,40p' "$ART/julia-dga.step.ll"; exit 3; }
STEP="$(grep -oE 'julia_step_[0-9]+' "$ART/julia-dga.step.ll" | head -1)"
[ -n "$STEP" ] || { echo "could not find the julia_step_* symbol in the emitted IR"; exit 3; }
ATTRID="$(grep -E "define .*@${STEP}\(" "$ART/julia-dga.step.ll" | grep -oE '#[0-9]+' | head -1)"
say "step symbol: $STEP  (attr group $ATTRID)"

# 2. Retarget datalayout to clang's exact wasm32 string + pin the export name `step`.
python3 - "$ART/julia-dga.step.ll" "$ART/julia-dga.step_w32.ll" "$STEP" "$ATTRID" <<'PY'
import sys, re
src, dst, step, attrid = sys.argv[1:5]; gid = attrid.lstrip('#')
t = open(src).read()
t = re.sub(r'target datalayout = ".*"',
           'target datalayout = "e-m:e-p:32:32-p10:8:8-p20:8:8-i64:64-n32:64-S128-ni:1:10:20"',
           t, count=1)
def repl(m):
    body = m.group(1)
    if 'wasm-export-name' in body:
        return m.group(0)
    return 'attributes #%s = {%s "wasm-export-name"="step" }' % (gid, body.rstrip().rstrip('}').rstrip())
t = re.sub(r'attributes #%s = \{([^}]*)\}' % re.escape(gid), repl, t, count=1)
open(dst, 'w').write(t)
PY

# 3. wasi-clang lowers the retargeted IR to a linear-memory wasm32 reactor core.
say "compiling linear-memory wasm32 core (wasi-clang, reactor)"
"$WASI_SDK/bin/clang" --target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" -nostdlib \
  -Wl,--no-entry -mexec-model=reactor -Wl,--export="$STEP" -Wl,--import-undefined -Wl,--gc-sections -O2 \
  "$ART/julia-dga.step_w32.ll" -o "$ART/julia-dga-augmented.core.wasm" 2>&1 \
  | grep -viE "overriding the module target triple|warning generated" || true
[ -f "$ART/julia-dga-augmented.core.wasm" ] || { echo "clang did not produce the core"; exit 3; }

# 4. Embed the WIT type + form the component (no WASI adapter -- the world is pure $root scalar imports).
say "wasm-tools component embed + new"
wasm-tools component embed "$CDIR/dga-agent.wit" --world dga-agent \
  "$ART/julia-dga-augmented.core.wasm" -o "$ART/julia-dga-augmented.embedded.wasm"
wasm-tools component new "$ART/julia-dga-augmented.embedded.wasm" -o "$ART/julia-dga-augmented.component.wasm"
wasm-tools validate --features component-model "$ART/julia-dga-augmented.component.wasm"
say "component validated: $(wc -c < "$ART/julia-dga-augmented.component.wasm" | tr -d ' ') bytes"

# 5. jco transpile (instantiation mode -- the viz supplies the scalar imports at instantiate time).
say "jco transpile --instantiation async"
rm -rf "$ART/julia-dga-augmented-transpiled"
jco transpile "$ART/julia-dga-augmented.component.wasm" --instantiation async \
  --name julia-dga-augmented -o "$ART/julia-dga-augmented-transpiled"

gate

# Provenance record (2026-10-23): in this build's own transpiled dir, so no record claims another build's files in the
# shared drop-zone; root artifacts via BI_EXTRA_WASM. Checked by wasm/scripts/check-artifacts-fresh.mjs.
BI_TOOLCHAIN="$(julia --version); $("$WASI_SDK/bin/clang" --version | head -1); $(python3 --version); $(wasm-tools --version); jco $(jco --version)" \
BI_WASM_CMD="code_llvm -> datalayout/export retarget -> clang -nostdlib reactor --gc-sections -O2; component embed --world dga-agent; component new; jco transpile --name julia-dga-augmented" \
BI_SOURCES="wasm/julia/component/guest.jl wasm/julia/component/dga-agent.wit wasm/scripts/build-julia-component.sh wasm/scripts/lib.sh" \
BI_EXTRA_WASM="$ART/julia-dga-augmented.core.wasm $ART/julia-dga-augmented.embedded.wasm $ART/julia-dga-augmented.component.wasm" \
  write_build_info julia-dga-augmented "$ART/julia-dga-augmented-transpiled"
say "done -- the viz julia-wasm DGA column will load the genuine component (serve from the repo root)."
