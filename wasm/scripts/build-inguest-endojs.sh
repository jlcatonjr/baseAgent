#!/usr/bin/env bash
# build-inguest-endojs.sh — the Endo.js IN-GUEST model components (pairs endojs-schelling, endojs-sugarscape,
# endojs-zi; plan tmp/by-week/2026-W40/wasm-inguest-endojs.plan.md; parent wasm-in-guest-models.plan.md v2, A3 and
# P0-SES-SPIKE). World baseagent:model/model-guest (wit-model/).
#
#   bash wasm/scripts/build-inguest-endojs.sh [js|endojs|all] [seam ...]     # default: all  schelling sugarscape zi
#
# Two builds per seam from the UNMODIFIED ports/endojs sources (wasm/endojs-inguest/bundle.config.mjs swaps the
# stdio seam for the decide transport and passes each agent's id; ports/endojs is never written):
#   js      -> wasm/wasm-artifacts/inguest/js/       plain JS in StarlingMonkey, no SES ('js-guest')
#   endojs  -> wasm/wasm-artifacts/inguest/endojs/   lockdown() + one Compartment per agent ('endojs-guest' only if
#                                                    experiments/battery/test_endojs_ses_holds.mjs says HOLDS; HOLDS
#                                                    covers code running inside an agent's compartment, the probe; in
#                                                    model runs the compartment holds only the fixed forwarder and the
#                                                    model/scheduler are trusted main-realm code)
# Per seam: jco componentize --bundle --bundle-config ... -d all (no WASI at all) -> validate (failure = die) ->
# IMPORTS.<seam>.wit (`wasm-tools component wit`, W5: read off the binary; must be exactly baseagent:model/decide)
# -> the shared import-policy gate (inguest-common.sh inguest_import_policy; wasm/allowlists/component-model-guest.json
# languages "endojs" / "js-guest", each pinned to decide only) -> jco transpile
# --instantiation async -> transpiled/<seam>/. Also probe.component.wasm (+ transpiled/probe/) per mode for the SES
# HOLDS test. Output not bit-reproducible (Wizer snapshot): certify by behaviour; sha256 in SHA256SUMS.
# Local tools only (jco 1.32.1 verified, wasm-tools, node); NO install, NO network: ses must already be in
# wasm/endojs/node_modules (installed lockfile-exact by build-endojs.sh). Never --aot (@security C2).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/inguest-common.sh"
need jco; need wasm-tools; need node

case " $* ${JCO_COMPONENTIZE_FLAGS:-} ${JCO_FLAGS:-} " in
  *" --aot"*|*"--enable-aot"*|*enableAot*) die "AOT componentize is forbidden here (@security C2)";;
esac
MODES=(js endojs)
case "${1:-all}" in js) MODES=(js); shift;; endojs) MODES=(endojs); shift;; all) [ $# -gt 0 ] && shift;; esac
SEAMS=("$@"); [ ${#SEAMS[@]} -gt 0 ] || SEAMS=(schelling sugarscape zi)

SRC="$WASM_DIR/endojs-inguest"
WIT="$REPO_ROOT/wit-model/baseagent-model.wit"
SES_PIN="$(node -p 'require(process.argv[1]).devDependencies.ses' "$WASM_DIR/endojs/package.json")"
SES_HAVE="$(node -p 'try{require(process.argv[1]).version}catch(e){""}' "$WASM_DIR/endojs/node_modules/ses/package.json" 2>/dev/null || true)"
[ "$SES_HAVE" = "$SES_PIN" ] || die "ses $SES_PIN not in wasm/endojs/node_modules (have '$SES_HAVE'); install it with wasm/scripts/build-endojs.sh (npm ci, lockfile-exact) — not done here"
JCO_HAVE="$(jco --version 2>/dev/null || true)"
[ "$JCO_HAVE" = "1.32.1" ] && ok "jco $JCO_HAVE" || warn "jco $JCO_HAVE (1.32.1 verified) — re-certify"

# Path hygiene (lib.sh componentize_js_tmpdir): componentize-js snapshots its work-dir path (under os.tmpdir()) into
# the component; keep the machine-specific macOS /var/folders/... out of it.
CJS_TMP="$(componentize_js_tmpdir)"
# jco 1.36.1 rewrites --wit (@security 2026-10-26): each build gets a fresh scratch copy of wit-model/; the tracked
# dir is checked after every componentize and again on exit (wit-guard.sh).
wit_guard_begin "$REPO_ROOT/wit-model"

log "typed mirror: wasm/endojs-inguest/typed.mjs == native_augmented_host.mjs (parseAskLine, askLineToTyped)"
node "$SRC/check-typed-mirror.mjs"

build_one() {   # <mode> <out> <name> <entry>
  local mode="$1" out="$2" name="$3" entry="$4" comp="$2/$3.component.wasm" imports policy_lang wit
  case "$mode" in js) policy_lang=js-guest;; endojs) policy_lang=endojs;; *) die "unknown mode '$mode'";; esac
  log "[$mode/$name] jco componentize --bundle -d all"
  wit="$(wit_scratch_copy "$WIT")"
  TMPDIR="$CJS_TMP" INGUEST_MODE="$mode" jco componentize "$entry" --wit "$wit" --world-name model-guest \
    --bundle --bundle-config "$SRC/bundle.config.mjs" -d all -o "$comp" >/dev/null
  wit_intact_or_die "$REPO_ROOT/wit-model" "$WIT_GUARD_BEFORE"
  wasm-tools validate --features component-model "$comp" || die "[$mode/$name] component does not validate"
  ok "[$mode/$name] component validates"
  wasm-tools component wit "$comp" > "$out/IMPORTS.$name.wit"
  imports="$(sed -n '/^world root {/,/^}/p' "$out/IMPORTS.$name.wit" | grep -E '^[[:space:]]*import ' | sed -E 's/^[[:space:]]*import ([^;]*);.*/\1/' || true)"
  printf '%s\n' "$imports" | sed 's/^/    import /'
  [ "$imports" = "baseagent:model/decide@0.1.0" ] || die "[$mode/$name] import surface is not exactly baseagent:model/decide: $imports"
  inguest_import_policy "$out/IMPORTS.$name.wit" "$mode/$name" "$policy_lang"
  rm -rf "$out/transpiled/$name"
  jco transpile "$comp" --instantiation async -o "$out/transpiled/$name" >/dev/null && ok "[$mode/$name] transpiled/$name"
}

for mode in "${MODES[@]}"; do
  OUT="$ART/inguest/$mode"
  mkdir -p "$OUT/transpiled"
  for seam in "${SEAMS[@]}"; do
    case "$seam" in schelling|sugarscape|zi) ;; *) die "unknown seam '$seam' (schelling | sugarscape | zi)";; esac
    build_one "$mode" "$OUT" "$seam" "$SRC/$seam.mjs"
  done
  build_one "$mode" "$OUT" probe "$SRC/probe.mjs"
  BI_TOOLCHAIN="jco $(jco --version) (componentize-js via jco, StarlingMonkey); $(wasm-tools --version); ses $SES_HAVE (wasm/endojs/package-lock.json); node $(node --version)" \
  BI_WASM_CMD="INGUEST_MODE=$mode jco componentize wasm/endojs-inguest/<seam>.mjs --wit wit-model/baseagent-model.wit --world-name model-guest --bundle --bundle-config wasm/endojs-inguest/bundle.config.mjs -d all; jco transpile --instantiation async  # --wit given a scratch copy; tracked wit-model/ checked unchanged" \
  BI_NATIVE_CMD="node ports/endojs/augmented.mjs --seam <seam> (interpreted; nothing to build)" \
  BI_SOURCES="wasm/endojs-inguest ports/endojs/core ports/endojs/models wit-model/baseagent-model.wit wasm/endojs/package-lock.json wasm/scripts/build-inguest-endojs.sh wasm/scripts/lib.sh wasm/scripts/wit-guard.sh wasm/scripts/inguest-common.sh wasm/allowlists/component-model-guest.json" \
    write_build_info "endojs-inguest-$mode" "$OUT"
  ok "$mode -> ${OUT#$REPO_ROOT/}"
done
