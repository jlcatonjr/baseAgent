#!/usr/bin/env bash
# OPERATOR OUT-OF-BAND run harness for the SES-lockdown-in-a-component prototype (05 §4 target 1).
#
# Run this in an UNCONFINED scratch shell: the macOS Seatbelt operating-team confinement in the
# agent session denies the npm/jco/componentize-js installs and $HOME writes this needs
# (docs/runbooks/os-enforced-confinement-macos.md). This script is NOT meant to run inside the
# confined Claude Code Bash tool.
#
# It componentizes a throwaway JS module (which calls SES lockdown()/harden()) against a trivial
# WIT world, runs the resulting component under a wasm host, and prints the verdict. Guardrail:
# concept probe of a MECHANISM only — no metalanguage or baseAgent reference implementation.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
out="$here/build"
mkdir -p "$out"

# --- prerequisites (install unconfined if missing) --------------------------------------------
#   node + npm : https://nodejs.org
#   jco        : npm i -g @bytecodealliance/jco  (bundles componentize-js; provides `jco run`)
#   wasmtime   : https://wasmtime.dev  (alternative host to `jco run`)
command -v node >/dev/null || { echo "node not found — install Node.js (https://nodejs.org)"; exit 2; }
command -v npm  >/dev/null || { echo "npm not found — ships with Node.js"; exit 2; }
command -v jco  >/dev/null || { echo "jco not found — 'npm i -g @bytecodealliance/jco'"; exit 2; }

# Install the SES dependency locally (bundled INTO the component by componentize-js).
( cd "$here" && npm install )

# =============================================================================================
# ROUTE A — EVAL packaging route (default componentize-js path).
#   componentize-js embeds StarlingMonkey and runs the JS source as-is. If StarlingMonkey permits
#   runtime eval, Compartment.evaluate works and the module's eval-path probe prints "works: true".
#   If it forbids eval, lockdown()/harden() STILL succeed (they do not need eval); only the
#   Compartment probe reports unavailable -> that is the signal to use ROUTE B for submodules.
# =============================================================================================
# jco 1.36.1 rewrites --wit (@security 2026-10-26): build from a scratch copy; fail closed if wit/ changed.
WIT_GUARD="$here/../../../../wasm/scripts/wit-guard.sh"   # repo-shared helper (baseAgent wasm/scripts)
[ -f "$WIT_GUARD" ] || { echo "wit-guard.sh not found at $WIT_GUARD — run from the baseAgent checkout" >&2; exit 2; }
# shellcheck source=../../../../wasm/scripts/wit-guard.sh
source "$WIT_GUARD"
wit_guard_begin "$here/wit"
echo "== ROUTE A: componentize (eval path) =="
WIT_COPY="$(wit_scratch_copy "$here/wit/ses-lockdown.wit")"   # fresh copy per build (a var, so a failed $(...) trips set -e)
jco componentize \
  "$here/src/ses-lockdown.js" \
  --wit "$WIT_COPY" \
  --world-name ses-lockdown \
  --out "$out/ses-lockdown.eval.wasm"
wit_intact_or_die "$here/wit" "$WIT_GUARD_BEFORE"

echo "== ROUTE A: run under wasm host (jco run) =="
# `run` returns a bool; the interesting diagnostics are on stderr (see the JS `log`).
jco run "$out/ses-lockdown.eval.wasm" run || true

# =============================================================================================
# ROUTE B — NO-EVAL precompiled packaging route (05 §F3; the eval-restricted route).
#   SES runs eval-restricted engines via `__syncModuleFunctor__`, "used instead of the evaluation
#   of the __syncModuleProgram__ string ... in environments where eval is not available" (Ses).
#   Concretely: any submodule the component evaluates is bundled AHEAD OF TIME (@endo/bundle-source
#   / importBundle) so no runtime eval is called. lockdown()/harden() are identical on this route;
#   what changes is HOW you load additional code under the Compartment.
#
#   This prototype's PASS verdict does not depend on eval. CAVEAT (do not overclaim): the flags
#   below disable host FEATURES, not eval, so this route does NOT truly exercise the no-eval path.
#   A faithful no-eval test bundles evaluated submodules ahead-of-time via @endo/bundle-source ->
#   __syncModuleFunctor__ (no runtime eval) — sketched here, not wired. The eval-forbidden branch
#   is a further operator step; Route B as-is only re-runs lockdown/harden with fewer host features.
# =============================================================================================
echo "== ROUTE B: componentize with fewer host features (NOTE: does NOT truly disable eval) =="
# NOTE: componentize-js's actual eval toggle is engine-version-specific and unconfirmed; see
# `jco componentize --help`. To genuinely exercise no-eval, AOT-bundle submodules first (above).
WIT_COPY="$(wit_scratch_copy "$here/wit/ses-lockdown.wit")"   # fresh copy per build
jco componentize \
  "$here/src/ses-lockdown.js" \
  --wit "$WIT_COPY" \
  --world-name ses-lockdown \
  --disable http,random,clocks,stdio \
  --out "$out/ses-lockdown.noeval.wasm" || \
  echo "(if this route errors on your jco version, consult 'jco componentize --help' for the eval toggle)"
wit_intact_or_die "$here/wit" "$WIT_GUARD_BEFORE"

echo "== ROUTE B: run under wasm host (jco run) =="
[ -f "$out/ses-lockdown.noeval.wasm" ] && { jco run "$out/ses-lockdown.noeval.wasm" run || true; }

echo
echo "PASS iff (either route): lockdown() returned AND intrinsics frozen AND harden() froze the sample."
echo "  - If the EVAL-path Compartment probe prints 'works: true'  -> SES viable AND runtime eval available."
echo "  - If it prints 'unavailable'                               -> SES STILL viable via the NO-EVAL route (05 §F3)."
echo "  - If lockdown() THREW or intrinsics NOT frozen             -> SES NOT viable on this engine; report it (settles 05 §F2 PARTIAL negatively)."
