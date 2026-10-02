#!/usr/bin/env bash
# build-inguest-julia.sh — the Julia in-guest models (plan tmp/by-week/2026-W40/wasm-in-guest-models.plan.md, rows
# P0-JULIA-SPIKE and julia-*): each battery model as a "Julia-subset port" (wasm/julia-inguest/<model>_subset.jl)
# that runs WHOLE inside the guest with no Julia runtime. Models: zi, schelling, sugarscape.
#
# Pipeline (the external-LLVM path proven by build-julia-component.sh; wasm/julia/FEASIBILITY.md §7.3):
#   1. Julia 1.12 (LLVM 18) emits the LLVM IR of the model's entry (InteractiveUtils.code_llvm, dump_module), and
#      the IR's datalayout is rewritten to clang's wasm32 string.
#   2. SCALAR CORE <model>.scalar.wasm: the entry exported as `run`, linked with arena.c by wasi-sdk clang-18 as a
#      reactor with no libc. GATE: its imports must be exactly its decision seam, $root."ask-zi" (zi),
#      $root."ask-ctx" (schelling) or $root."ask-desc" (sugarscape); any other import means the subset leaked a
#      Julia runtime call. wasm/julia-inguest/run-inguest.mjs certifies these cores against native Julia.
#   3. COMPONENT <model>.component.wasm (world model-guest, wit-model/baseagent-model.wit): the same IR with the
#      seam's wasm-import attributes stripped and the entry renamed ba_jl_run, linked with julia_glue.c, the shared
#      transport wasm/inguest/common/decider_transport.c and the wit-bindgen c bindings, as a wasm32-wasip1
#      reactor; then inguest-common.sh inguest_component (adapter if needed, validate, IMPORTS.<model>.wit, the
#      import-policy check (julia: decide + wasi:* only), jco transpile into transpiled/<model>/).
#      experiments/battery/compare_inguest_native.mjs --lang julia certifies the components.
#
# Confinement: the scalar core claims none. A component's reach is its import surface (Layer 1/2, recorded in
# IMPORTS.<model>.wit); one instance holds every agent (plan §6).
#
#   bash wasm/scripts/build-inguest-julia.sh [model ...]     # default: zi schelling sugarscape
# Output (git-ignored): wasm/wasm-artifacts/inguest/julia/{<model>.scalar.wasm, <model>.core.wasm,
#   <model>.component.wasm, IMPORTS.<model>.wit, transpiled/<model>/, generated/, SHA256SUMS, BUILD-INFO.json}
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
. "$HERE/lib.sh"
# shellcheck source=inguest-common.sh
. "$HERE/inguest-common.sh"
SRC="$REPO_ROOT/wasm/julia-inguest"
TRANSPORT="$REPO_ROOT/wasm/inguest/common/decider_transport.c"
OUT="$REPO_ROOT/wasm/wasm-artifacts/inguest/julia"
JULIA="${JULIA:-julia}"
wasi_sdk_resolve           # lib.sh: an exported WASI_SDK wins; else the default, else /opt/wasi-sdk read-only (D12)
say() { printf '==> %s\n' "$*"; }

command -v "$JULIA" >/dev/null 2>&1 || die "julia not found (set \$JULIA)"
[ -x "$WASI_SDK/bin/clang" ] || die "wasi-sdk clang not found at $WASI_SDK (set \$WASI_SDK)"
need node; need wasm-tools; need wit-bindgen; need jco
mkdir -p "$OUT"
# The external-LLVM path needs Julia's LLVM to match wasi-sdk clang's major version (18; FEASIBILITY.md §7.3).
JL_LLVM="$("$JULIA" --startup-file=no -e 'print(Base.libllvm_version.major)')"
CL_LLVM="$("$WASI_SDK/bin/clang" --version | head -1 | sed -E 's/.*clang version ([0-9]+).*/\1/')"
[ "$JL_LLVM" = "$CL_LLVM" ] || die "Julia LLVM $JL_LLVM != wasi-sdk clang $CL_LLVM (need equal majors; Julia 1.12 + wasi-sdk 24)"
CLANG_VER="$("$WASI_SDK/bin/clang" --version | head -1)"
say "julia: $("$JULIA" --version) (LLVM $JL_LLVM)  |  wasi-sdk ($WASI_SDK_SOURCE): $CLANG_VER"
CLEAN_PATH="$(wasm_opt_free_path)"     # lib.sh: the wasi-sdk driver would otherwise run any wasm-opt on PATH
inguest_bindings "$OUT"
GEN="$OUT/generated"

seam_of() { case "$1" in zi) echo ask-zi;; schelling) echo ask-ctx;; sugarscape) echo ask-desc;; *) die "unknown model $1";; esac; }

# retarget <in.ll> <out.ll> <entry> <mode>: datalayout -> wasm32. mode scalar: the entry gets its OWN attribute
# group (a copy plus "wasm-export-name"="run"), so no function sharing its group is exported too. mode component:
# the entry is renamed ba_jl_run (called by julia_glue.c) and every wasm-import attribute is dropped, so the seam
# functions resolve to julia_glue.c instead of becoming host imports.
retarget() {
  python3 - "$@" <<'PY'
import re, sys
src, dst, entry, mode = sys.argv[1:5]
t = open(src).read()
t = re.sub(r'target datalayout = ".*"',
           'target datalayout = "e-m:e-p:32:32-p10:8:8-p20:8:8-i64:64-n32:64-S128-ni:1:10:20"', t, count=1)
if mode == "scalar":
    m = re.search(r'^(define [^\n]*@%s\([^\n]*\)[^\n]*?) #(\d+)( \{)' % re.escape(entry), t, flags=re.M)
    if not m:
        sys.exit("entry %s: no attribute group on its define line" % entry)
    body = re.search(r'^attributes #%s = \{([^}]*)\}' % m.group(2), t, flags=re.M)
    if not body:
        sys.exit("entry %s: attribute group #%s not found" % (entry, m.group(2)))
    new = str(max(int(g) for g in re.findall(r'^attributes #(\d+)', t, flags=re.M)) + 1)
    t = t[:m.start()] + '%s #%s%s' % (m.group(1), new, m.group(3)) + t[m.end():]
    t += '\nattributes #%s = {%s "wasm-export-name"="run" }\n' % (new, body.group(1).rstrip())
else:
    t = re.sub(r'@%s\b' % re.escape(entry), '@ba_jl_run', t)
    if not re.search(r'"wasm-import-(module|name)"', t):
        sys.exit("component mode: no wasm-import attributes found to strip (unexpected IR)")
    t = re.sub(r'\s*"wasm-import-(module|name)"="[^"]*"', '', t)
    t = re.sub(r'^(attributes #\d+ = )\{\s*\}', r'\1{ nounwind }', t, flags=re.M)   # LLVM rejects an empty group
open(dst, 'w').write(t)
PY
}

# clang_or_die <log> <out> <args...>: run wasi-clang with the clean PATH; fail on a nonzero exit or a missing output.
clang_or_die() {
  local log="$1" out="$2"; shift 2
  rm -f "$out"
  set +e
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "$@" -o "$out" > "$log" 2>&1
  local rc=$?
  set -e
  grep -viE "overriding the module target triple|warning generated|argument unused during compilation" "$log" || true
  [ "$rc" -eq 0 ] && [ -f "$out" ] || die "clang failed (exit $rc); see $log"
}

MODELS="${*:-zi schelling sugarscape}"
for model in $MODELS; do
  SEAM="$(seam_of "$model")"
  say "[$model] emitting LLVM IR"
  "$JULIA" --startup-file=no "$SRC/${model}_subset.jl" > "$OUT/$model.ll"
  ENTRY="$(grep -m1 -oE "julia_${model}_run_[0-9]+" "$OUT/$model.ll" || true)"
  [ -n "$ENTRY" ] || die "entry julia_${model}_run_* not found in the IR"

  # ---- scalar core + gate ----
  retarget "$OUT/$model.ll" "$OUT/${model}_scalar.ll" "$ENTRY" scalar
  clang_or_die "$OUT/$model.scalar.log" "$OUT/$model.scalar.wasm" \
    --target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" -nostdlib -mexec-model=reactor -O2 \
    -Wl,--no-entry -Wl,--export="$ENTRY" -Wl,--import-undefined -Wl,--gc-sections \
    "$OUT/${model}_scalar.ll" "$SRC/arena.c"
  node --input-type=module -e '
    import { readFileSync } from "node:fs";
    const m = new WebAssembly.Module(readFileSync(process.argv[1]));
    const imps = WebAssembly.Module.imports(m).map((i) => `${i.module}.${i.name}`);
    const exps = WebAssembly.Module.exports(m).map((e) => e.name);
    const okImp = imps.length === 1 && imps[0] === `$root.${process.argv[2]}`;
    const okExp = ["run", "arena_base", "memory"].every((e) => exps.includes(e));
    console.log(`    scalar core imports: ${imps.join(", ") || "(none)"} | exports: ${exps.join(", ")} -> ${okImp && okExp ? "gate ok" : "GATE FAILED"}`);
    process.exit(okImp && okExp ? 0 : 4);
  ' "$OUT/$model.scalar.wasm" "$SEAM"
  ok "[$model] scalar core $(wc -c < "$OUT/$model.scalar.wasm" | tr -d ' ') bytes"

  # ---- component ----
  retarget "$OUT/$model.ll" "$OUT/${model}_component.ll" "$ENTRY" component
  clang_or_die "$OUT/$model.core.log" "$OUT/$model.core.wasm" \
    --target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot" -mexec-model=reactor -O2 -ffp-contract=on \
    -std=c11 -Wall -Wextra -I "$GEN" "-DBA_GUEST_SEAM=\"$model\"" -DBA_NO_ARENA_EXPORT \
    "$OUT/${model}_component.ll" "$SRC/arena.c" "$SRC/julia_glue.c" "$TRANSPORT" \
    "$GEN/model_guest.c" "$GEN/model_guest_component_type.o" -lm
  inguest_component "$OUT" "$model" julia
done

BI_SOURCES="wasm/julia-inguest wasm/inguest/common/decider_transport.c wit-model/baseagent-model.wit wasm/scripts/build-inguest-julia.sh wasm/scripts/inguest-common.sh wasm/scripts/lib.sh" \
BI_TOOLCHAIN="$("$JULIA" --version); LLVM $JL_LLVM; $CLANG_VER; $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version)" \
  write_build_info julia-inguest "$OUT"
