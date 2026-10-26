#!/usr/bin/env bash
# wasm/probes/inguest/build-probes.sh — build the in-guest HOSTILE PROBE components (report #17 §11.3 gap 1) for the
# test experiments/battery/test_inguest_deny_probe.mjs. Plan: tmp/by-week/2026-W40/inguest-deny-probe.plan.md.
#
# Each probe is a model-guest component (wit-model/) built with the same toolchain, flags and WASI adapter as that
# language's certified in-guest component, but its run() tries to escape instead of running a model. Nothing here
# edits or rebuilds a certified component; wasm/scripts/lib.sh and inguest-common.sh are only sourced.
#
# Unlike inguest_component, no import-policy gate is applied: a probe may import more WASI than the certified
# component (it calls things the model never does). Its surface is recorded in IMPORTS.probe.wit for review next to
# the language's pinned set (wasm/allowlists/component-model-guest.json); the test does not read it.
#
#   bash wasm/probes/inguest/build-probes.sh [lang ...]       # default: c cpp rust python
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

fresh() { rm -rf "$1/probe.core.wasm" "$1/probe.component.wasm" "$1/IMPORTS.probe.wit" "$1/transpiled" "$1/SHA256SUMS" "$1/BUILD-INFO.json"; }  # never test a stale probe

probe_component() {                      # <outdir>: core -> component (+ reactor adapter) -> probe_finish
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
  probe_finish "$out"
}

probe_finish() {                         # <outdir>: validate the component -> IMPORTS -> jco
  local out="$1" comp="$1/probe.component.wasm"
  wasm-tools validate --features component-model "$comp"
  wasm-tools component wit "$comp" > "$out/IMPORTS.probe.wit"
  rm -rf "$out/transpiled"
  jco transpile "$comp" --instantiation async -o "$out/transpiled" >/dev/null
  ok "$out: component validates; imports recorded; transpiled"
}

# Provenance record per language (2026-10-23), in probes/inguest/<lang>/ (transpiled/ is under it), written after
# the probe is built and checked; read by wasm/scripts/check-artifacts-fresh.mjs (inguest-wasmtime composes these).
PROBE_COMMON_SOURCES="wit-model/baseagent-model.wit wasm/probes/inguest/build-probes.sh wasm/scripts/inguest-common.sh wasm/scripts/lib.sh"
probe_record() {                         # <lang> <outdir> <sources...> <toolchain>
  local lang="$1" out="$2" sources="$3" tc="$4"
  BI_TOOLCHAIN="$tc" BI_WASM_CMD="wasm/probes/inguest/build-probes.sh $lang" \
  BI_SOURCES="$sources $PROBE_COMMON_SOURCES" write_build_info "probe-inguest-$lang" "$out"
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
  probe_record c "$out" "wasm/probes/inguest-c/probe.c wasm/probes/inguest-common/probe_common.c" \
    "$("$WASI_SDK/bin/clang" --version | head -1); $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version)"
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
  probe_record cpp "$out" "wasm/probes/inguest-cpp/probe.cpp wasm/probes/inguest-common/probe_common.c" \
    "$("$WASI_SDK/bin/clang++" --version | head -1); $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version)"
}

# The certified Rust crate's rt.rs, included read-only by the probe (#[path]); the probe is only valid against the
# exact file the certified component is built with, so a change there fails this build until re-pinned here.
RT_RS_SHA256=dbee56c01e4c16a8229d59dfe9fe8f56406474c9f63eb73e641be24a3310121a

build_rust() {                           # = wasm/scripts/build-inguest-rust.sh: wit-bindgen 0.61.1, wasm32-wasip1, --offline
  local out="$OUTROOT/rust" crate="$REPO_ROOT/wasm/probes/inguest-rust"; mkdir -p "$out"; fresh "$out"
  [ "$(wit-bindgen --version)" = "wit-bindgen-cli 0.61.1" ] || die "wit-bindgen must be 0.61.1 (the certified crate's version)"
  rustup target list --installed 2>/dev/null | grep -qx wasm32-wasip1 || die "rust target wasm32-wasip1 not installed"
  [ "$(shasum -a 256 "$REPO_ROOT/wasm/rust-inguest/src/rt.rs" | cut -d' ' -f1)" = "$RT_RS_SHA256" ] \
    || die "wasm/rust-inguest/src/rt.rs changed: re-pin RT_RS_SHA256 after review"
  wit-bindgen rust "$REPO_ROOT/wit-model" --world model-guest --runtime-path crate::rt --out-dir "$crate/src" >/dev/null
  mv "$crate/src/model_guest.rs" "$crate/src/bindings.rs"
  ( cd "$crate" && repro_rustflags_export && PATH="$CLEAN_PATH" cargo build --release --offline --target wasm32-wasip1 --quiet )
  cp "$crate/target/wasm32-wasip1/release/rust_inguest_probe.wasm" "$out/probe.core.wasm"
  probe_component "$out"
  probe_record rust "$out" "wasm/probes/inguest-rust wasm/rust-inguest/src/rt.rs" \
    "$(rustc --version); $(wit-bindgen --version); $(wasm-tools --version); jco $(jco --version); rt.rs $RT_RS_SHA256"
}

build_python() {                         # = wasm/scripts/build-inguest-python.sh: componentize-py (pinned), world model-guest
  local out="$OUTROOT/python" comp; mkdir -p "$out"; fresh "$out"
  componentize_py_resolve
  comp="$out/probe.component.wasm"
  # From the probe dir with a RELATIVE path (`-p .`), as the certified build does (path hygiene); no __pycache__.
  find "$REPO_ROOT/wasm/probes/inguest-python" -name __pycache__ -type d -prune -exec rm -rf {} +
  ( cd "$REPO_ROOT/wasm/probes/inguest-python" && env -u VIRTUAL_ENV PYTHONDONTWRITEBYTECODE=1 \
      "$CPY" -d "$REPO_ROOT/wit-model" -w model-guest componentize probe_app -p . -o "$comp" )
  find "$REPO_ROOT/wasm/probes/inguest-python" -name __pycache__ -type d -prune -exec rm -rf {} +
  probe_finish "$out"
  probe_record python "$out" "wasm/probes/inguest-python" "componentize-py ${CPY_VER:-?}; $(wasm-tools --version); jco $(jco --version)"
}

for lang in ${*:-c cpp rust python}; do
  case "$lang" in
    c) build_c ;;
    cpp) build_cpp ;;
    rust) build_rust ;;
    python) build_python ;;
    *) die "unknown probe language $lang" ;;
  esac
done
