#!/usr/bin/env bash
# wasm/scripts/inguest-common.sh — the component half shared by the in-guest builds: build-inguest-c.sh,
# build-inguest-cpp.sh, build-inguest-test.sh and build-inguest-rust.sh (inguest_component), and
# build-inguest-python.sh and build-inguest-endojs.sh (inguest_import_policy only; componentize-py / jco componentize
# emit the component themselves). Plans
# tmp/by-week/2026-W40/wasm-inguest-ccpp.plan.md, wasm-inguest-hygiene.plan.md.
# Source after lib.sh; don't execute. Sourcing exports TMPDIR (default /tmp): under the macOS sandbox clang may be
# unable to create its module cache under the default TMPDIR.
#
# inguest_bindings <outdir>        wit-bindgen c for world model-guest (wit-model/) into <outdir>/generated
# inguest_component <outdir> <seam> [<lang>]
#   <outdir>/<seam>.core.wasm (already linked, reactor) -> <seam>.component.wasm (+ the reactor adapter only when
#   the core imports wasi_snapshot_preview1) -> validate -> IMPORTS.<seam>.wit (`wasm-tools component wit`: the
#   import surface read off the binary, W5) -> import-policy check -> jco transpile (async instantiation) into
#   <outdir>/transpiled/<seam>/.
# inguest_import_policy <IMPORTS.wit> <seam> [<lang>]
#   The import-policy check alone (used by inguest_component, and directly by build-inguest-python.sh and
#   build-inguest-endojs.sh).
#   Import policy: wasm/allowlists/component-model-guest.json, applied by experiments/battery/compare_common.mjs
#   importPolicyCheck (the same code the compare scripts use). With <lang> pinned there (c, cpp, rust, python,
#   endojs, js-guest) every import must be in that language's set; otherwise decide + wasi:* only.
#   baseagent:model/decide is required and baseagent:abm is forbidden either way. A violation fails the build.
# Adapter: $ADAPTER, or /opt/wasm/wasi_snapshot_preview1.reactor.wasm as a read-only fallback (D12). Local tools
# only (wit-bindgen, wasm-tools, jco); no network.

export TMPDIR="${TMPDIR:-/tmp}"

inguest_bindings() {
  local out="$1"
  mkdir -p "$out/generated"
  wit-bindgen c "$REPO_ROOT/wit-model" --world model-guest --out-dir "$out/generated" >/dev/null
  ok "bindings: $out/generated (wit-bindgen c, world model-guest)"
}

inguest_import_policy() {
  local wit="$1" seam="$2" lang="${3:-}"
  IP_COMMON="$REPO_ROOT/experiments/battery/compare_common.mjs" IP_WIT="$wit" IP_LANG="$lang" \
  node --input-type=module -e '
    const { importPolicyCheck } = await import("file://" + process.env.IP_COMMON);
    const r = importPolicyCheck(process.env.IP_WIT, process.env.IP_LANG);
    for (const l of r.lines) console.log("    " + l);
    process.exit(r.ok ? 0 : 1);' || die "$seam: component import surface violates the import policy"
  ok "$seam import surface within policy"
}

inguest_component() {
  local out="$1" seam="$2" lang="${3:-}" core="$1/$2.core.wasm" comp="$1/$2.component.wasm" wat ad
  wat="$(wasm-tools print "$core")"                  # captured: `| grep -q` would SIGPIPE under pipefail
  if grep -q '(import "wasi_snapshot_preview1"' <<< "$wat"; then
    log "$seam core WASI imports: $(grep -o '(import "wasi_snapshot_preview1" "[a-z_]*"' <<< "$wat" | sed 's/.* "//; s/"//' | tr '\n' ' ')"
    ad="$ADAPTER"; [ -f "$ad" ] || ad=/opt/wasm/wasi_snapshot_preview1.reactor.wasm
    [ -f "$ad" ] || die "core imports WASI but no reactor adapter at \$ADAPTER or /opt/wasm"
    wasm-tools component new "$core" --adapt "wasi_snapshot_preview1=$ad" -o "$comp"
  else
    log "$seam core has NO WASI imports -> component without an adapter"
    wasm-tools component new "$core" -o "$comp"
  fi
  wasm-tools validate --features component-model "$comp" || die "$seam component does not validate"
  ok "$seam component validates"
  wasm-tools component wit "$comp" > "$out/IMPORTS.$seam.wit"
  sed -n '/^world root {/,/^}/p' "$out/IMPORTS.$seam.wit" | grep -E '^[[:space:]]*(import|export) ' || true
  inguest_import_policy "$out/IMPORTS.$seam.wit" "$seam" "$lang"
  rm -rf "$out/transpiled/$seam"
  jco transpile "$comp" --instantiation async -o "$out/transpiled/$seam" >/dev/null && ok "$out/transpiled/$seam"
}
