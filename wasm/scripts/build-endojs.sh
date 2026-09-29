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
# Install ses into wasm/endojs/ (its package.json anchors the install) so jco's bundler resolves the
# bare `import "ses"`. jco >= 1.11 has a BUILT-IN --bundle (Rolldown) that inlines ses + guest + core
# AND keeps the WIT imports external + wired to the world — the correct integration. (An esbuild
# pre-bundle instead mangled the WIT imports so componentize could not resolve them at Wizer eval.)
# ses is pinned EXACTLY (1.15.0, npm 2026-02-26) in wasm/endojs/package.json and the whole tree
# (ses + 3 @endo deps, with sha512 integrity) is locked in wasm/endojs/package-lock.json. `npm ci`
# installs exactly that lockfile (fails if package.json and the lock disagree); `--ignore-scripts` is
# safe because no package in the lock declares an install script (hasInstallScript absent), so nothing
# from the registry executes at install time.
EJS="$WASM_DIR/endojs"
SES_PIN="$(node -p 'require(process.argv[1]).devDependencies.ses' "$EJS/package.json")"
have_ses="$(node -p 'try{require(process.argv[1]).version}catch(e){""}' "$EJS/node_modules/ses/package.json" 2>/dev/null || true)"
if [ "$have_ses" != "$SES_PIN" ]; then
  log "npm ci --ignore-scripts in wasm/endojs/ (lockfile-exact ses $SES_PIN; jco --bundle resolves 'ses' from here)"
  ( cd "$EJS" && npm ci --ignore-scripts ) || die "npm ci failed (is wasm/endojs/package-lock.json in sync with package.json?)"
else ok "ses $SES_PIN present in wasm/endojs/node_modules"; fi
# @security C2 (2026-09-29): NEVER pass --aot / --enable-aot, or set enableAot. componentize-js's AOT
# path fetches and extracts a weval binary through `decompress`, which carries accepted-but-unfixed
# path-traversal advisories (GHSA-mp2f-45pm-3cg9, GHSA-h39j-r5qq-r9mm, GHSA-jwp9-9v96-94mx).
# Defense in depth: the componentize call below passes NO user flags today, so this guard cannot fire
# on the current build; it exists so a future change that forwards "$@" / JCO_*_FLAGS stays AOT-free.
case " $* ${JCO_COMPONENTIZE_FLAGS:-} ${JCO_FLAGS:-} " in
  *" --aot"*|*"--enable-aot"*|*enableAot*) die "AOT componentize is forbidden here (@security C2)";;
esac
log "componentize the SES agent with jco's built-in bundler (--bundle)"
jco componentize "$EJS/entry.mjs" \
  --wit wit/baseagent-abm.wit --world-name augmented-agent \
  --bundle \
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
