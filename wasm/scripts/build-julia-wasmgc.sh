#!/usr/bin/env bash
# build-julia-wasmgc.sh -- (re)build the Julia-WasmGC guest for the viz `julia-wasm` column (Route J1b).
# OPERATOR-RUN: needs Julia + WebAssemblyCompiler.jl (WAC), which are NOT installable in the agent build
# sandbox (cert-interception + WAC precompile bug). Run this yourself, then serve the viz from the repo root.
#
#   bash wasm/scripts/build-julia-wasmgc.sh           # compile wasm/julia/guest.jl -> guest.wasm + run the J1b gate
#   bash wasm/scripts/build-julia-wasmgc.sh --check    # only run the J1b behavioural gate on an existing guest.wasm
#
# WHAT IT PRODUCES: `wasm/julia/guest.wasm` (~1.8 KB, a WasmGC core module; git-ignored like every wasm
# artifact). The viz's `juliaWasmEngine` instantiates it with six flat capability imports wired to the
# createWorld() host. HONEST CEILING (wasm/julia/FEASIBILITY.md): J1b is wasm-sandbox + trusted-JS-host
# confinement, NOT a Component-Model / wasmtime tier.
#
# VERSION CAVEAT: the reproducible WAC build is grounded on **Julia 1.10.5** (wasm/julia/BUILD.md). WAC's
# behaviour on newer Julia (e.g. 1.12.x from ports/julia/install-julia.sh) is UNVERIFIED; if compile fails,
# install 1.10.5 (the BUILD.md tarball) and point $JULIA at it.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/../.." && pwd)"
JDIR="$REPO_ROOT/wasm/julia"
JULIA="${JULIA:-julia}"
say() { printf '==> %s\n' "$*"; }

gate() {
  command -v node >/dev/null 2>&1 || { echo "node not found (needed for the J1b gate)"; exit 2; }
  say "J1b behavioural gate: node wasm/julia/run-julia.mjs"
  ( cd "$REPO_ROOT" && node wasm/julia/run-julia.mjs )
}

if [ "${1:-}" = "--check" ]; then
  [ -f "$JDIR/guest.wasm" ] || { echo "no wasm/julia/guest.wasm -- run without --check to build it"; exit 1; }
  gate; exit $?
fi

command -v "$JULIA" >/dev/null 2>&1 || { echo "julia not found -- run 'bash ports/julia/install-julia.sh' (or set \$JULIA)"; exit 2; }
say "julia: $("$JULIA" --version)"

# WAC's precompile method-overwrite bug requires disabling auto-precompile; a repo-local depot keeps it
# self-contained. Install WAC if absent.
export JULIA_DEPOT_PATH="${JULIA_DEPOT_PATH:-$JDIR/julia-depot}"
export JULIA_PKG_PRECOMPILE_AUTO=0
mkdir -p "$JULIA_DEPOT_PATH"
say "ensuring WebAssemblyCompiler.jl is installed (depot: $JULIA_DEPOT_PATH)"
"$JULIA" --startup-file=no -e 'using Pkg; try; @eval using WebAssemblyCompiler; catch; Pkg.add("WebAssemblyCompiler"); end' \
  || { echo "WAC install failed -- see wasm/julia/BUILD.md (TLS/git workaround; Julia 1.10.5 grounding)"; exit 3; }

say "compiling wasm/julia/guest.jl -> guest.wasm (WasmGC; optimize=false path per BUILD.md)"
( cd "$JDIR" && "$JULIA" --startup-file=no guest.jl )
[ -f "$JDIR/guest.wasm" ] || { echo "compile did not produce guest.wasm -- check WAC/Julia version (see caveat)"; exit 3; }
say "built $JDIR/guest.wasm ($(wc -c < "$JDIR/guest.wasm" | tr -d ' ') bytes)"

gate
say "done -- guest.wasm ready; the viz julia-wasm column will load it (serve from the repo root)."
