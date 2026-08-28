#!/usr/bin/env bash
# build-endojs.sh — the SES-hardened Endo.js agent: in-session gates + componentize + SES-in-wasm.
# Mirrors wasm/endojs/BUILD.md. Run after 00-install-toolchain.sh.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need node

cd "$REPO_ROOT"
log "in-session gates (no build needed) — these already pass in the authoring sandbox"
node wasm/endojs/run-conformance.mjs
node wasm/endojs/deny-probe.mjs

if ! have jco; then warn "jco absent — skipping the componentize build (run 00-install-toolchain.sh)"; exit 0; fi
mkdir -p "$ART"
# componentize-js does NOT do node_modules resolution — it copies the entry to a temp `sources/` dir
# and resolves bare specifiers as RELATIVE FILES (hence "Error opening file ./ses.js" even after
# `npm install ses`). The standard fix (Bytecode Alliance's own SES examples): PRE-BUNDLE entry.mjs
# into one self-contained ESM file — inlining ses + guest.mjs + the endojs core — with ONLY the WIT
# imports left external for componentize to wire to the world.
# Install ses + esbuild ANCHORED to wasm/endojs/ (it has a package.json). Without one, npm walks up
# and installs into a parent node_modules — the cause of the "esbuild: No such file" failure.
EJS="$WASM_DIR/endojs"
ESBUILD="$EJS/node_modules/.bin/esbuild"
if [ ! -x "$ESBUILD" ] || [ ! -d "$EJS/node_modules/ses" ]; then
  log "npm install (ses + esbuild) in wasm/endojs/"
  ( cd "$EJS" && npm install ) || die "npm install failed"
fi
[ -x "$ESBUILD" ] || die "esbuild still not at $ESBUILD after npm install"
BUNDLE="$ART/endojs-entry.bundled.mjs"
log "bundle entry.mjs (inline ses + guest + core; keep the 4 WIT imports external)"
"$ESBUILD" "$EJS/entry.mjs" --bundle --format=esm --platform=neutral \
  --external:"baseagent:abm/locale" --external:"baseagent:abm/rng" \
  --external:"baseagent:abm/market" --external:"baseagent:abm/model-access" \
  --outfile="$BUNDLE" || die "esbuild bundle failed"
ok "bundle -> $BUNDLE"

log "componentize the bundled SES agent (lockdown() runs inside StarlingMonkey at pre-init)"
jco componentize "$BUNDLE" \
  --wit wit/baseagent-abm.wit --world-name augmented-agent \
  --out "$ART/endojs-augmented.component.wasm" || {
    warn "componentize failed — this is the genuine SES-on-StarlingMonkey frontier (doc 05 §F3)."
    warn "If it trapped inside ses (eval/Compartment), that is a REFUTATION of the naive SES-in-wasm"
    warn "path — a VALID §F3 answer. The Endo.js anchor still holds under browser/Node SES (7/7 +"
    warn "deny-probe above). Record the verdict in Projects/CapabilityArchitecture/development/G-validation-evidence.md."
    exit 1
  }
ok "component -> $ART/endojs-augmented.component.wasm"

if have wasm-tools; then
  log "GATE (Level-2): world-binding via wasm-tools"
  wasm-tools validate --features component-model "$ART/endojs-augmented.component.wasm" && ok "world-binding valid"
  wasm-tools component wit "$ART/endojs-augmented.component.wasm" | sed -n '1,40p'
else warn "wasm-tools absent — skipping world-binding validate"; fi

log "transpile + conformance harness on the artifact"
jco transpile "$ART/endojs-augmented.component.wasm" --instantiation async -o "$ART/endojs-augmented-transpiled"
node "$WASM_DIR/harness/run-component.mjs" "$ART/endojs-augmented-transpiled"

echo
warn "SES-in-wasm (§F3) is STILL OPEN until you run the deny-probe INSIDE the component."
log  "Do it per wasm/endojs/BUILD.md §3, then append the verdict (holds / refuted) to"
log  "  Projects/CapabilityArchitecture/development/G-validation-evidence.md"
log  "A refutation is a valid, valuable result — it redirects the Endo.js anchor to browser/Node SES."
