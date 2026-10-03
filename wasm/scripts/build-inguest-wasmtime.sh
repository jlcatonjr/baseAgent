#!/usr/bin/env bash
# build-inguest-wasmtime.sh — compose each in-guest model component with a stub decide PROVIDER so it runs on the
# wasmtime CLI (report #17 §11.3 gap 2; option A of wasm/inguest-wasmtime-feasibility.md; plan
# tmp/by-week/2026-W40/pre-paid-readiness.plan.md step 2).
#
# 1. Provider: wasm/inguest-wasmtime/provider/decide_provider.c (world decide-provider,
#    wasm/inguest-wasmtime/wit/provider.wit, which exports baseagent:model/decide@0.1.0 from the single source
#    wit-model/baseagent-model.wit, copied into a deps/ dir at build time). One reactor per stub policy
#    (empty | last | reqhash; -DBA_STUB_POLICY), built with wasi-sdk clang, componentized as
#    provider/decide-<policy>.wasm (kebab case: `wasm-tools compose` names a definition component after its file),
#    validated, and its surface recorded (PROVIDER.<policy>.wit). The provider must import NOTHING (checked: the
#    build fails otherwise), so composing it adds no authority.
# 2. Compose: for every existing model component under wasm/wasm-artifacts/inguest/<lang>/ (c, cpp, rust, julia:
#    <seam>.component.wasm; endojs, js: <seam>.component.wasm; python: model.component.wasm) and every policy,
#    `wasm-tools compose <model> -d <provider> -o <lang>/<seam>.<policy>.wasm`, validate, and record the composed
#    surface (COMPOSED.<lang>.<seam>.<policy>.wit). The composed component must not import baseagent:* (decide is
#    satisfied inside it); anything else it imports is the model's own WASI surface, unchanged.
# A language whose model components are absent is skipped with a warning (this script builds no model; run the
# build-inguest-<lang>.sh script first). A compose failure is recorded in COMPOSE-STATUS.tsv and does not stop the
# other languages; the run exits 1 if any compose failed.
#
# 3. Probes: the hostile probe components (wasm/wasm-artifacts/probes/inguest/<lang>/) composed the same way (below).
#
# Output: wasm/wasm-artifacts/inguest-wasmtime/{provider/, <lang>/, probes/<lang>/, COMPOSE-STATUS.tsv, SHA256SUMS,
# BUILD-INFO.json}. Run under wasmtime with experiments/battery/wasmtime_cmd_runner.mjs wasmtimeComponentInvocation
# (the pinned grant, component profile); the gate is experiments/battery/compare_inguest_wasmtime.mjs.
# Local tools only (wasi-sdk clang, wit-bindgen, wasm-tools); no network. wac is not used (not installed).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/inguest-common.sh"
wasi_sdk_resolve
[ -x "$WASI_SDK/bin/clang" ] || die "wasi-sdk clang not at \$WASI_SDK ($WASI_SDK) — set WASI_SDK"
need wasm-tools; need wit-bindgen

SRC="$WASM_DIR/inguest-wasmtime"
OUT="$ART/inguest-wasmtime"
PROV="$OUT/provider"
rm -rf "$OUT"; mkdir -p "$PROV/wit/deps/model" "$PROV/generated"

# ---- 1. provider -------------------------------------------------------------------------------------------
cp "$SRC/wit/provider.wit" "$PROV/wit/"
cp "$REPO_ROOT/wit-model/baseagent-model.wit" "$PROV/wit/deps/model/"
wit-bindgen c "$PROV/wit" --world decide-provider --out-dir "$PROV/generated" >/dev/null
ok "bindings: $PROV/generated (wit-bindgen c, world decide-provider)"

CFLAGS=(--target=wasm32-wasip1 --sysroot="$WASI_SDK/share/wasi-sysroot" -mexec-model=reactor
        -std=c11 -O2 -Wall -Wextra -Wpedantic -I "$PROV/generated")
repro_cflags_set
CFLAGS+=("${REPRO_CFLAGS[@]}")
CLEAN_PATH="$(wasm_opt_free_path)"
WASI_CLANG_VER="$("$WASI_SDK/bin/clang" --version | head -1)"
POLICIES=(empty last reqhash)
for i in 0 1 2; do
  p="${POLICIES[$i]}"
  PATH="$CLEAN_PATH" "$WASI_SDK/bin/clang" "${CFLAGS[@]}" "-DBA_STUB_POLICY=$i" \
    "$SRC/provider/decide_provider.c" "$PROV/generated/decide_provider.c" \
    "$PROV/generated/decide_provider_component_type.o" -o "$PROV/$p.core.wasm"
  wat="$(wasm-tools print "$PROV/$p.core.wasm")"
  # The only core imports allowed are the canonical-ABI resource intrinsics of its OWN exported resource
  # ("[export]baseagent:model/decide@0.1.0" "[resource-new|rep|drop]decider"); no WASI, no other module.
  other="$(grep -o '(import "[^"]*" "[^"]*"' <<< "$wat" | grep -v '^(import "\[export\]baseagent:model/decide@0.1.0" "\[resource-[a-z]*\]decider"$' || true)"
  [ -z "$other" ] || die "provider $p core imports more than its own resource intrinsics: $(tr '\n' ' ' <<< "$other")"
  wasm-tools component new "$PROV/$p.core.wasm" -o "$PROV/decide-$p.wasm"
  wasm-tools validate --features component-model "$PROV/decide-$p.wasm" || die "provider $p does not validate"
  wasm-tools component wit "$PROV/decide-$p.wasm" > "$PROV/PROVIDER.$p.wit"
  if sed -n '/^world root {/,/^}/p' "$PROV/PROVIDER.$p.wit" | grep -qE '^[[:space:]]*import '; then
    die "provider $p component imports something; it must import nothing"
  fi
  ok "provider $p: imports nothing, exports $(sed -n '/^world root {/,/^}/p' "$PROV/PROVIDER.$p.wit" | grep -oE 'export [^;]+' | tr '\n' ' ')"
done

# ---- 2. compose ---------------------------------------------------------------------------------------------
STATUS="$OUT/COMPOSE-STATUS.tsv"
printf 'lang\tseam\tpolicy\tstatus\tdetail\n' > "$STATUS"
fails=0
LANGS="${LANGS:-c cpp rust julia python endojs js}"
for lang in $LANGS; do
  dir="$ART/inguest/$lang"
  if [ "$lang" = python ]; then seams="model"; else seams="${SEAMS:-schelling sugarscape zi}"; fi
  mkdir -p "$OUT/$lang"
  for seam in $seams; do
    model="$dir/$seam.component.wasm"
    if [ ! -f "$model" ]; then warn "$lang/$seam: no model component at ${model#$REPO_ROOT/} (skipped)"
      printf '%s\t%s\t-\tabsent\t%s\n' "$lang" "$seam" "${model#$REPO_ROOT/}" >> "$STATUS"; continue; fi
    for p in "${POLICIES[@]}"; do
      out="$OUT/$lang/$seam.$p.wasm"; err=""
      if err="$(wasm-tools compose "$model" -d "$PROV/decide-$p.wasm" -o "$out" 2>&1)" \
         && wasm-tools validate --features component-model "$out" 2>/dev/null; then
        wasm-tools component wit "$out" > "$OUT/$lang/COMPOSED.$seam.$p.wit"
        if sed -n '/^world root {/,/^}/p' "$OUT/$lang/COMPOSED.$seam.$p.wit" | grep -qE '^[[:space:]]*import baseagent:'; then
          printf '%s\t%s\t%s\tfail\t%s\n' "$lang" "$seam" "$p" "decide still imported after compose" >> "$STATUS"; fails=$((fails+1))
          warn "$lang/$seam.$p: decide still imported"
        else
          printf '%s\t%s\t%s\tok\t%s\n' "$lang" "$seam" "$p" "$(sed -n '/^world root {/,/^}/p' "$OUT/$lang/COMPOSED.$seam.$p.wit" | grep -cE '^[[:space:]]*import ') imports" >> "$STATUS"
        fi
      else
        printf '%s\t%s\t%s\tfail\t%s\n' "$lang" "$seam" "$p" "$(printf '%s' "$err" | grep -v 'has been deprecated' | tr '\n\t' '  ' | cut -c1-300)" >> "$STATUS"
        fails=$((fails+1)); rm -f "$out"; warn "$lang/$seam.$p: compose failed"
      fi
    done
  done
  ok "$lang composed ($(awk -F'\t' -v l="$lang" '$1==l && $4=="ok"' "$STATUS" | wc -l | tr -d ' ') ok)"
done

# ---- 3. hostile probes (report #17 §11.3 gap 1 probes, for the wasmtime probe groups G2) ---------------------------
# The probe components built by wasm/probes/inguest/build-probes.sh, composed the same way into
# probes/<lang>/probe.<policy>.wasm (lang-probe rows in COMPOSE-STATUS.tsv). Under a stub provider only the
# environment-facing groups (fs, env, stdio, clock, random, mem) test the wasmtime grant and limits; the decider groups
# (cap, revoke, malformed, forged, forgeddrop, afterdrop, crossagent) then exercise THIS provider and the engine's
# handle tables, not the node host's mediation.
for lang in ${PROBE_LANGS:-c cpp rust python}; do
  model="$ART/probes/inguest/$lang/probe.component.wasm"
  if [ ! -f "$model" ]; then warn "$lang probe absent at ${model#$REPO_ROOT/} (skipped)"
    printf '%s-probe\tprobe\t-\tabsent\t%s\n' "$lang" "${model#$REPO_ROOT/}" >> "$STATUS"; continue; fi
  mkdir -p "$OUT/probes/$lang"
  for p in "${POLICIES[@]}"; do
    out="$OUT/probes/$lang/probe.$p.wasm"; err=""
    if err="$(wasm-tools compose "$model" -d "$PROV/decide-$p.wasm" -o "$out" 2>&1)" \
       && wasm-tools validate --features component-model "$out" 2>/dev/null; then
      wasm-tools component wit "$out" > "$OUT/probes/$lang/COMPOSED.probe.$p.wit"
      if sed -n '/^world root {/,/^}/p' "$OUT/probes/$lang/COMPOSED.probe.$p.wit" | grep -qE '^[[:space:]]*import baseagent:'; then
        printf '%s-probe\tprobe\t%s\tfail\t%s\n' "$lang" "$p" "decide still imported after compose" >> "$STATUS"; fails=$((fails+1))
      else
        printf '%s-probe\tprobe\t%s\tok\t%s\n' "$lang" "$p" "$(sed -n '/^world root {/,/^}/p' "$OUT/probes/$lang/COMPOSED.probe.$p.wit" | grep -cE '^[[:space:]]*import ') imports" >> "$STATUS"
      fi
    else
      printf '%s-probe\tprobe\t%s\tfail\t%s\n' "$lang" "$p" "$(printf '%s' "$err" | grep -v 'has been deprecated' | tr '\n\t' '  ' | cut -c1-300)" >> "$STATUS"
      fails=$((fails+1)); rm -f "$out"; warn "$lang probe.$p: compose failed"
    fi
  done
  ok "$lang probe composed"
done

BI_TOOLCHAIN="$WASI_CLANG_VER; $(wit-bindgen --version); $(wasm-tools --version)" \
BI_WASM_CMD="clang $(repro_flags_doc "${CFLAGS[@]}") -DBA_STUB_POLICY=<0 empty|1 last|2 reqhash> wasm/inguest-wasmtime/provider/decide_provider.c decide_provider.c decide_provider_component_type.o with $REPRO_CFLAGS_DOC; wasm-tools component new (no adapter); wasm-tools compose <model> -d <provider>" \
BI_SOURCES="wasm/inguest-wasmtime wit-model/baseagent-model.wit wasm/scripts/build-inguest-wasmtime.sh wasm/scripts/inguest-common.sh wasm/scripts/lib.sh wasm/wasm-artifacts/inguest" \
  write_build_info inguest-wasmtime "$OUT"
[ "$fails" -eq 0 ] || die "$fails compose(s) failed; see ${STATUS#$REPO_ROOT/}"
ok "all composes ok; ${STATUS#$REPO_ROOT/}"
