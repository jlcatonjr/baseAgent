#!/usr/bin/env bash
# build-inguest-julia.sh — P0-JULIA-SPIKE route J-c (plan tmp/by-week/2026-W40/wasm-in-guest-models.plan.md):
# compile a "Julia-subset port" of a battery model to a LINEAR-MEMORY wasm32 core that runs the WHOLE model
# inside the guest, with no Julia runtime. Today: zi (wasm/julia-inguest/zi_subset.jl).
#
# Pipeline (the external-LLVM path proven by build-julia-component.sh; wasm/julia/FEASIBILITY.md §7.3):
#   1. Julia 1.12 (LLVM 18) emits the LLVM IR of the entry function (InteractiveUtils.code_llvm, dump_module).
#   2. The IR's datalayout is rewritten to clang's wasm32 string and the entry gets "wasm-export-name"="run".
#   3. wasi-sdk clang-18 lowers it, together with arena.c (the static state arena), to a reactor core.
#   4. GATE: the core's imports must be exactly $root."ask-zi" (any ijl_/jl_ import means the subset leaked a
#      runtime call), and its exports must include `run`, `arena_base` and `memory`.
#
# Confinement: NONE claimed by this core module. It is not yet a component; wrapping it in the typed model
# world (wit-model/, P0-WIT) and running it under inguest_cell.mjs (P0-HOST) is the next step.
#
#   bash wasm/scripts/build-inguest-julia.sh            # build + gate
# Output (git-ignored, like every wasm artifact): wasm/wasm-artifacts/inguest/julia/zi.core.wasm (+ the .ll)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"
# shellcheck source=lib.sh
. "$HERE/lib.sh"
SRC="$REPO_ROOT/wasm/julia-inguest"
OUT="$REPO_ROOT/wasm/wasm-artifacts/inguest/julia"
JULIA="${JULIA:-julia}"
wasi_sdk_resolve           # lib.sh: an exported WASI_SDK wins; else the default, else /opt/wasi-sdk read-only (D12)
say() { printf '==> %s\n' "$*"; }

command -v "$JULIA" >/dev/null 2>&1 || { echo "julia not found (set \$JULIA)"; exit 2; }
[ -x "$WASI_SDK/bin/clang" ] || { echo "wasi-sdk clang not found at $WASI_SDK (set \$WASI_SDK)"; exit 2; }
command -v node >/dev/null 2>&1 || { echo "node not found"; exit 2; }
mkdir -p "$OUT"
# The external-LLVM path needs Julia's LLVM to match wasi-sdk clang's major version (18; FEASIBILITY.md §7.3).
JL_LLVM="$("$JULIA" --startup-file=no -e 'print(Base.libllvm_version.major)')"
CL_LLVM="$("$WASI_SDK/bin/clang" --version | head -1 | sed -E 's/.*clang version ([0-9]+).*/\1/')"
[ "$JL_LLVM" = "$CL_LLVM" ] || { echo "Julia LLVM $JL_LLVM != wasi-sdk clang $CL_LLVM (need equal majors; Julia 1.12 + wasi-sdk 24)"; exit 2; }
say "julia: $("$JULIA" --version) (LLVM $("$JULIA" --startup-file=no -e 'print(Base.libllvm_version)'))  |  wasi-sdk ($WASI_SDK_SOURCE): $("$WASI_SDK/bin/clang" --version | head -1)"

for model in zi; do
  say "[$model] emitting LLVM IR"
  "$JULIA" --startup-file=no "$SRC/${model}_subset.jl" > "$OUT/$model.ll"
  ENTRY="$(grep -oE "julia_${model}_run_[0-9]+" "$OUT/$model.ll" | head -1)"
  [ -n "$ENTRY" ] || { echo "entry julia_${model}_run_* not found in the IR"; exit 3; }

  say "[$model] retargeting to wasm32; export $ENTRY as \"run\""
  # The entry gets its OWN attribute group (a copy of its current one plus the export name), so no other
  # function that shares the group is exported too.
  python3 - "$OUT/$model.ll" "$OUT/${model}_w32.ll" "$ENTRY" <<'PY'
import re, sys
src, dst, entry = sys.argv[1:4]
t = open(src).read()
t = re.sub(r'target datalayout = ".*"',
           'target datalayout = "e-m:e-p:32:32-p10:8:8-p20:8:8-i64:64-n32:64-S128-ni:1:10:20"', t, count=1)
m = re.search(r'^(define [^\n]*@%s\([^\n]*\)[^\n]*?) #(\d+)( \{)' % re.escape(entry), t, flags=re.M)
if not m:
    sys.exit("entry %s: no attribute group on its define line" % entry)
gid = m.group(2)
body = re.search(r'^attributes #%s = \{([^}]*)\}' % gid, t, flags=re.M)
if not body:
    sys.exit("entry %s: attribute group #%s not found" % (entry, gid))
new = str(max(int(g) for g in re.findall(r'^attributes #(\d+)', t, flags=re.M)) + 1)
t = t[:m.start()] + '%s #%s%s' % (m.group(1), new, m.group(3)) + t[m.end():]
t += '\nattributes #%s = {%s "wasm-export-name"="run" }\n' % (new, body.group(1).rstrip())
open(dst, 'w').write(t)
PY

  say "[$model] lowering with wasi-clang (+ arena.c)"
  # wasm_opt_free_path (lib.sh): the wasi-sdk driver would otherwise run any wasm-opt on PATH (unpinned).
  # The IR keeps the host triple; clang overrides it for --target (its warning is filtered below).
  rm -f "$OUT/$model.core.wasm"
  set +e
  PATH="$(wasm_opt_free_path)" "$WASI_SDK/bin/clang" --target=wasm32-wasi --sysroot="$WASI_SDK/share/wasi-sysroot" -nostdlib \
    -Wl,--no-entry -mexec-model=reactor -Wl,--export="$ENTRY" -Wl,--import-undefined -Wl,--gc-sections -O2 \
    "$OUT/${model}_w32.ll" "$SRC/arena.c" -o "$OUT/$model.core.wasm" > "$OUT/$model.clang.log" 2>&1
  rc=$?
  set -e
  grep -viE "overriding the module target triple|warning generated" "$OUT/$model.clang.log" || true
  [ "$rc" -eq 0 ] && [ -f "$OUT/$model.core.wasm" ] || { echo "clang failed (exit $rc)"; exit 3; }

  say "[$model] gate: imports must be exactly \$root.ask-$model"
  node --input-type=module -e '
    import { readFileSync } from "node:fs";
    const m = new WebAssembly.Module(readFileSync(process.argv[1]));
    const imps = WebAssembly.Module.imports(m).map((i) => `${i.module}.${i.name}`);
    const exps = WebAssembly.Module.exports(m).map((e) => e.name);
    console.log("    imports:", imps.join(", ") || "(none)", "| exports:", exps.join(", "));
    const want = [`$root.ask-${process.argv[2]}`];
    const okImp = imps.length === want.length && imps.every((x, i) => x === want[i]);
    const okExp = ["run", "arena_base", "memory"].every((e) => exps.includes(e));
    if (!okImp || !okExp) { console.error("    GATE FAILED"); process.exit(4); }
    console.log("    gate ok");
  ' "$OUT/$model.core.wasm" "$model"
  say "[$model] built $(wc -c < "$OUT/$model.core.wasm" | tr -d ' ') bytes -> ${OUT#"$REPO_ROOT/"}/$model.core.wasm"
done

# Provenance (lib.sh write_build_info): SHA256SUMS + BUILD-INFO.json beside the cores.
BI_SOURCES="wasm/julia-inguest wasm/scripts/build-inguest-julia.sh" \
BI_TOOLCHAIN="$("$JULIA" --version); LLVM $JL_LLVM; $("$WASI_SDK/bin/clang" --version | head -1)" \
  write_build_info julia "$OUT"
