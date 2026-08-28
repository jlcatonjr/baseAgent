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
# componentize-js must RESOLVE the bare `import "ses"` in entry.mjs to a real module — otherwise it
# fails with "Error opening file ./ses.js". Install ses locally (idempotent) so node resolution from
# entry.mjs finds it. (Not global: componentize resolves relative to the entry file's package tree.)
if [ ! -d "$REPO_ROOT/node_modules/ses" ]; then
  log "npm install ses (componentize-js resolves the bare 'ses' import from here)"
  ( cd "$REPO_ROOT" && npm install --no-save ses@^1.13.0 ) || die "npm install ses failed"
fi
log "componentize the SES agent (StarlingMonkey bundles ses + runs lockdown() inside the component)"
# Resolve entry.mjs's imports from the repo root (where node_modules/ses lives).
jco componentize wasm/endojs/entry.mjs \
  --wit wit/baseagent-abm.wit --world-name augmented-agent \
  --out "$ART/endojs-augmented.component.wasm"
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
