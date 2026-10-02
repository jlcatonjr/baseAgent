#!/usr/bin/env bash
# wasm/probes/inguest/build-probes.sh — build the in-guest HOSTILE PROBE components (report #17 §11.3 gap 1) for the
# test experiments/battery/test_inguest_deny_probe.mjs. Plan: tmp/by-week/2026-W40/inguest-deny-probe.plan.md.
#
# Each probe is a model-guest component (wit-model/) built with the same toolchain, flags and WASI adapter as that
# language's certified in-guest component, but its run() tries to escape instead of running a model. Nothing here
# edits or rebuilds a certified component; wasm/scripts/lib.sh and inguest-common.sh are only sourced.
#
# Unlike inguest_component, no import-policy gate is applied: a probe may import more WASI than the certified
# component (it calls things the model never does). Its surface is recorded in IMPORTS.probe.wit, and the test
# reports it next to the language's pinned set.
#
#   bash wasm/probes/inguest/build-probes.sh [lang ...]       # default: c cpp
# Output (git-ignored): wasm/wasm-artifacts/probes/inguest/<lang>/{probe.core.wasm, probe.component.wasm,
#   IMPORTS.probe.wit, transpiled/}
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=../../scripts/lib.sh
. "$HERE/../../scripts/lib.sh"
# shellcheck source=../../scripts/inguest-common.sh
. "$HERE/../../scripts/inguest-common.sh"
wasi_sdk_resolve
need wasm-tools; need wit-bindgen; need jco
OUTROOT="$REPO_ROOT/wasm/wasm-artifacts/probes/inguest"
CLEAN_PATH="$(wasm_opt_free_path)"

fresh() { rm -rf "$1/probe.core.wasm" "$1/probe.component.wasm" "$1/IMPORTS.probe.wit" "$1/transpiled"; }  # never test a stale probe

probe_component() {                      # <outdir>: core -> component (+ reactor adapter) -> validate -> IMPORTS -> jco
  local out="$1" core="$1/probe.core.wasm" comp="$1/probe.component.wasm" ad
  [ -f "$core" ] || die "$core was not produced"
  local wat; wat="$(wasm-tools print "$core")"        # captured: `| grep -q` would SIGPIPE under pipefail
  if grep -q '(import "wasi_snapshot_preview1"' <<< "$wat"; then
    ad="$ADAPTER"; [ -f "$ad" ] || ad=/opt/wasm/wasi_snapshot_preview1.reactor.wasm
    [ -f "$ad" ] || die "no reactor adapter at \$ADAPTER or /opt/wasm"
    wasm-tools component new "$core" --adapt "wasi_snapshot_preview1=$ad" -o "$comp"
  else
    wasm-tools component new "$core" -o "$comp"
  fi
  wasm-tools validate --features component-model "$comp"
  wasm-tools component wit "$comp" > "$out/IMPORTS.probe.wit"
  rm -rf "$out/transpiled"
  jco transpile "$comp" --instantiation async -o "$out/transpiled" >/dev/null
  ok "$out: component validates; imports recorded; transpiled"
}

build_c() {                              # flags = wasm/scripts/build-inguest-c.sh CFLAGS, minus the port includes
  local out="$OUTROOT/c"; mkdir -p "$out"; fresh "$out"
  inguest_bindings "$out"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" --target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot" \
    -mexec-model=reactor -std=c11 -O2 -Wall -Wextra -Wpedantic -ffp-contract=on -D_DEFAULT_SOURCE -I "$out/generated" \
    "$REPO_ROOT/wasm/probes/inguest-c/probe.c" "$REPO_ROOT/wasm/probes/inguest-common/probe_common.c" \
    "$out/generated/model_guest.c" \
    "$out/generated/model_guest_component_type.o" -o "$out/probe.core.wasm"
  probe_component "$out"
}

build_cpp() {                            # flags = wasm/scripts/build-inguest-cpp.sh CXXFLAGS (C TUs with the C flags)
  local out="$OUTROOT/cpp"; mkdir -p "$out"; fresh "$out"
  inguest_bindings "$out"
  local T=(--target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot")
  local C=("${T[@]}" -std=c11 -O2 -Wall -Wextra -Wpedantic -ffp-contract=on -D_DEFAULT_SOURCE -I "$out/generated")
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${C[@]}" -c "$REPO_ROOT/wasm/probes/inguest-common/probe_common.c" -o "$out/probe_common.o"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${C[@]}" -c "$out/generated/model_guest.c" -o "$out/model_guest.o"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang++" "${T[@]}" -std=c++17 -O2 -Wall -Wextra -ffp-contract=on -fno-exceptions \
    -mexec-model=reactor "$REPO_ROOT/wasm/probes/inguest-cpp/probe.cpp" "$out/probe_common.o" "$out/model_guest.o" \
    "$out/generated/model_guest_component_type.o" -o "$out/probe.core.wasm"
  probe_component "$out"
}

for lang in ${*:-c cpp}; do
  case "$lang" in
    c) build_c ;;
    cpp) build_cpp ;;
    *) die "unknown probe language $lang" ;;
  esac
done
