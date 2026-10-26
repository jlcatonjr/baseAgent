#!/usr/bin/env bash
# build-endojs.sh — the SES-hardened Endo.js agent: in-session gates + componentize + SES-in-wasm.
# Mirrors wasm/endojs/BUILD.md. Run after 00-install-toolchain.sh.
# This is the ACTUATOR component (world augmented-agent, wit/baseagent-abm.wit) behind the battery's
# endojs-wasm-actuator substrate (wasm/wasm-artifacts/endojs-augmented-transpiled); the in-guest MODEL components
# are build-inguest-endojs.sh. Componentized with `-d all` (no WASI): import surface = the four baseagent:abm
# interfaces only (no wasi:http/outgoing-handler, no wasi:* at all; Layer 1/2, read off the binary, W5). Verified
# 2026-10-02 (jco 1.32.1): the -d all build runs identically to the certified (WASI-importing) artifact on 40/40
# offline stub cells (wasm_cell.mjs runWasmCell: schelling/sugarscape/zi/dga/cda x none/empty/zero/garbage stubs x
# seeds 0,3, 5 ticks; tmp/by-week/2026-W40/endojs-spike/cmp_actuator.mjs) and passes wasm/harness/run-component.mjs.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
need node

cd "$REPO_ROOT"
log "in-session gates (no build needed) — these already pass in the authoring sandbox"
node wasm/endojs/run-conformance.mjs
node wasm/endojs/deny-probe.mjs

if ! have jco; then warn "jco absent — skipping the componentize build (run 00-install-toolchain.sh)"; exit 0; fi
# THE WORKING PATH (P0-ENDOJS-TOOL, diagnosed 2026-10-02): `jco componentize` ONLY. jco calls
# componentize-js through its programmatic API (import { componentize }), which works. NEVER call the
# standalone `componentize-js` CLI: componentize-js 0.22.0's src/cli.js does `import { program } from
# 'commander'` without declaring commander as a dependency, so it resolves a transitive CJS commander
# 2.20.3 and dies at load ("Named export 'program' not found"). That is an upstream packaging defect, not
# a toolchain-install problem, and it does not affect jco. componentize-js 0.23.0's npm metadata still
# declares no commander dependency, so assume the defect persists (not runtime-checked).
# Version drift is reported, not fatal: the installer pins jco 1.36.1 (componentize-js 0.23.0, bumped
# 2026-10-26 for GHSA-hrh2-vp3x-79xf). The VERIFIED version is still jco 1.32.1 (componentize-js 0.22.0):
# on 2026-10-02 it rebuilt this component with the same world and identical behaviour (40/40 offline stub
# cells vs the certified artifact). 1.36.1 has NOT yet been certified for this build: re-run the 40-cell
# comparison and the harness before treating it as verified. The output is NOT bit-reproducible:
# two consecutive builds from the same tree differ by a few hundred bytes (Wizer snapshot), so record the
# sha256 below and certify by behaviour rather than by hash.
JCO_PIN="${JCO_PIN:-1.36.1}"
JCO_HAVE="$(jco --version 2>/dev/null || true)"
[ "$JCO_HAVE" = "$JCO_PIN" ] && ok "jco $JCO_HAVE ($(command -v jco))" \
  || warn "jco $JCO_HAVE at $(command -v jco) (installer pin $JCO_PIN) — 1.32.1 is verified to work; anything else: re-certify"
# BUILD_OUT redirects every artifact (component, transpiled dir) so a rebuild can be checked against the
# certified artifact without overwriting it. Default: the shared drop-zone, as before.
ART="${BUILD_OUT:-$ART}"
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
# path fetches and extracts a weval binary at build time. Under the 2026-09-29 pins that went through
# `decompress` (path-traversal advisories GHSA-mp2f-45pm-3cg9, GHSA-h39j-r5qq-r9mm, GHSA-jwp9-9v96-94mx,
# later GHSA-hrh2-vp3x-79xf). The 2026-10-26 pins take weval 0.5.x (tar + fflate, no decompress), but
# C2 stands unchanged: AOT is still a build-time network fetch + extract, and it is not part of these builds.
# Defense in depth: the componentize call below passes NO user flags today, so this guard cannot fire
# on the current build; it exists so a future change that forwards "$@" / JCO_*_FLAGS stays AOT-free.
case " $* ${JCO_COMPONENTIZE_FLAGS:-} ${JCO_FLAGS:-} " in
  *" --aot"*|*"--enable-aot"*|*enableAot*) die "AOT componentize is forbidden here (@security C2)";;
esac
log "componentize the SES agent with jco's built-in bundler (--bundle), -d all (no WASI imports)"
# jco 1.36.1 rewrites --wit (@security 2026-10-26): build from a scratch copy; fail closed if wit/ changed (wit-guard.sh).
wit_guard_begin "$REPO_ROOT/wit"
WIT_ABM="$(wit_scratch_copy "$REPO_ROOT/wit/baseagent-abm.wit")"
# Path hygiene (lib.sh componentize_js_tmpdir): the componentize-js work dir path is snapshotted into the component.
TMPDIR="$(componentize_js_tmpdir)" jco componentize "$EJS/entry.mjs" \
  --wit "$WIT_ABM" --world-name augmented-agent \
  --bundle -d all \
  --out "$ART/endojs-augmented.component.wasm" || {
    warn "componentize failed — this is the genuine SES-on-StarlingMonkey frontier (doc 05 §F3)."
    warn "If it trapped inside ses (eval/Compartment), that is a REFUTATION of the naive SES-in-wasm"
    warn "path — a VALID §F3 answer. The Endo.js anchor still holds under browser/Node SES (7/7 +"
    warn "deny-probe above). Record the verdict in Projects/CapabilityArchitecture/development/G-validation-evidence.md."
    exit 1
  }
wit_intact_or_die "$REPO_ROOT/wit" "$WIT_GUARD_BEFORE"
ok "component -> $ART/endojs-augmented.component.wasm (tracked wit/ unchanged)"
if have wasm-tools; then
  log "GATE (Level-2): world-binding via wasm-tools"
  wasm-tools validate --features component-model "$ART/endojs-augmented.component.wasm" || die "component does not validate"
  ok "world-binding valid"
  wasm-tools component wit "$ART/endojs-augmented.component.wasm" > "$ART/endojs-augmented.IMPORTS.wit"
  imports="$(sed -n '/^world root {/,/^}/p' "$ART/endojs-augmented.IMPORTS.wit" | grep -E '^[[:space:]]*import ' | sed -E 's/^[[:space:]]*import ([^;]*);.*/\1/' || true)"
  printf '%s\n' "$imports" | sed 's/^/    import /'
  if printf '%s\n' "$imports" | grep -qv '^baseagent:abm/'; then die "import surface is not baseagent:abm only (-d all should drop every wasi:*)"; fi
else warn "wasm-tools absent — skipping world-binding validate"; fi

log "transpile + conformance harness on the artifact"
rm -rf "$ART/endojs-augmented-transpiled"     # no stale cores from an earlier build (core count varies)
jco transpile "$ART/endojs-augmented.component.wasm" --instantiation async -o "$ART/endojs-augmented-transpiled"
node "$WASM_DIR/harness/run-component.mjs" "$ART/endojs-augmented-transpiled"

# Provenance: not bit-reproducible across builds (Wizer snapshot); certify by behaviour, record the hashes. The
# record sits in the transpiled dir (the shared drop-zone holds other builds' components); the component itself is
# hashed via BI_EXTRA_WASM (listed as ../endojs-augmented.component.wasm).
BI_TOOLCHAIN="jco $(jco --version) (componentize-js via jco, StarlingMonkey); $(have wasm-tools && wasm-tools --version || echo 'wasm-tools absent'); ses $SES_PIN (wasm/endojs/package-lock.json); node $(node --version)" \
BI_WASM_CMD="jco componentize wasm/endojs/entry.mjs --wit wit/baseagent-abm.wit --world-name augmented-agent --bundle -d all; jco transpile --instantiation async  # --wit given a scratch copy; tracked wit/ checked unchanged" \
BI_NATIVE_CMD="none (actuator component; the native Endo.js anchor is wasm/endojs/run-conformance.mjs under node SES)" \
BI_SOURCES="wasm/endojs/entry.mjs wasm/endojs/guest.mjs ports/endojs/core wit/baseagent-abm.wit wasm/endojs/package-lock.json wasm/scripts/build-endojs.sh wasm/scripts/lib.sh wasm/scripts/wit-guard.sh" \
BI_EXTRA_WASM="$ART/endojs-augmented.component.wasm" \
  write_build_info endojs-augmented "$ART/endojs-augmented-transpiled"

echo
# §F3 status (Projects/CapabilityArchitecture/development/G-validation-evidence.md): RESOLVED. RB1 (2026-08-30):
# the in-wasm deny-probe (wasm/endojs/probe-entry.mjs, world augmented-agent) PASSED P1/P2/P3 DENY in the
# component's own post-lockdown realm (component-realm deny-side; not nested-Compartment confinement). The nested,
# per-agent Compartment case inside StarlingMonkey is the in-guest probe (build-inguest-endojs.sh +
# experiments/battery/test_endojs_ses_holds.mjs: HOLDS for code running inside an agent's compartment, js control
# leaks). Neither probe runs inside THIS build: rerun RB1 if the toolchain or ses pin changes.
log "SES-in-StarlingMonkey (§F3): resolved (RB1 2026-08-30, component realm; in-guest per-agent Compartment probe:"
log "  experiments/battery/test_endojs_ses_holds.mjs). Re-run them after a toolchain or ses change."
