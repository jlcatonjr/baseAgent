#!/usr/bin/env bash
# OPERATOR OUT-OF-BAND run harness for the cross-language attenuated-resource prototype
# (05 §4 target 2). Run in an UNCONFINED scratch shell: the macOS Seatbelt operating-team
# confinement in the agent session denies the rustup/cargo-component/jco/wac installs and $HOME
# writes this needs (docs/runbooks/os-enforced-confinement-macos.md). NOT for the confined Bash tool.
#
# It builds three components across TWO languages, composes them two ways, and runs both:
#   - raw-backend      (Rust) : exports the raw, unattenuated model
#   - manager          (JS)   : imports raw-model, EXPORTS the attenuated facet (budget + revoke) -- 05 §F5 SITE
#   - consumer-mediated(Rust) : imports ONLY the attenuated facet
#   - consumer-miswired(Rust) : NEGATIVE CONTROL -- imports the RAW capability DIRECTLY (bypass)
#
# Guardrail: concept probe of a MECHANISM only -- no metalanguage / no baseAgent reference impl.
# 05 §3 SCOPE: revoke = call-time denial of FUTURE calls, not mid-hold reclamation.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
out="$here/build"
mkdir -p "$out"

# --- prerequisites (install unconfined if missing) --------------------------------------------
#   rustup + cargo   : https://rustup.rs           (+ rustup target add wasm32-wasip2)
#   cargo-component  : cargo install cargo-component  (builds Rust -> WASM components)
#   jco              : npm i -g @bytecodealliance/jco  (bundles componentize-js for the JS manager)
#   wac              : cargo install wac-cli         (component composition; `wac plug`)
#   wasm-tools       : cargo install wasm-tools      (alt composer: `wasm-tools compose`)
#   wasmtime         : https://wasmtime.dev          (host; invokes the `run` export)
command -v cargo           >/dev/null || { echo "cargo not found — install rustup (https://rustup.rs)"; exit 2; }
command -v cargo-component >/dev/null || { echo "cargo-component not found — 'cargo install cargo-component'"; exit 2; }
command -v jco             >/dev/null || { echo "jco not found — 'npm i -g @bytecodealliance/jco'"; exit 2; }
command -v wac             >/dev/null || { echo "wac not found — 'cargo install wac-cli' (or use 'wasm-tools compose')"; exit 2; }
command -v wasmtime        >/dev/null || { echo "wasmtime not found — https://wasmtime.dev"; exit 2; }

# --- build the two Rust components and the raw backend (cargo-component) -----------------------
echo "== build: raw-backend (Rust) =="
( cd "$here/raw-backend"       && cargo component build --release )
echo "== build: consumer-mediated (Rust) =="
( cd "$here/consumer-mediated" && cargo component build --release )
echo "== build: consumer-miswired (Rust) =="
( cd "$here/consumer-miswired" && cargo component build --release )

# cargo-component emits to target/wasm32-wasip1/release/<name>.wasm (dir is toolchain-version-specific).
RAW=$(find "$here/raw-backend/target"           -name 'raw_backend*.wasm'       | head -n1)
CMED=$(find "$here/consumer-mediated/target"     -name 'consumer_mediated*.wasm' | head -n1)
CMIS=$(find "$here/consumer-miswired/target"     -name 'consumer_miswired*.wasm' | head -n1)

# --- build the JS manager component (jco componentize) ----------------------------------------
# jco 1.36.1 rewrites --wit (@security 2026-10-26): build from a scratch copy; fail closed if wit/ changed.
WIT_GUARD="$here/../../../../wasm/scripts/wit-guard.sh"   # repo-shared helper (baseAgent wasm/scripts)
[ -f "$WIT_GUARD" ] || { echo "wit-guard.sh not found at $WIT_GUARD — run from the baseAgent checkout" >&2; exit 2; }
# shellcheck source=../../../../wasm/scripts/wit-guard.sh
source "$WIT_GUARD"
wit_guard_begin "$here/wit"
echo "== build: manager (JS via componentize-js) =="
WIT_COPY="$(wit_scratch_copy "$here/wit/capability-manager.wit")"   # fresh copy per build (a var, so a failed $(...) trips set -e)
jco componentize \
  "$here/manager/manager.js" \
  --wit "$WIT_COPY" \
  --world-name manager \
  --out "$out/manager.wasm"
wit_intact_or_die "$here/wit" "$WIT_GUARD_BEFORE"

# =============================================================================================
# COMPOSE (A) MEDIATED wiring:  consumer-mediated -> manager -> raw-backend
#   Plug the raw backend into the manager (satisfies manager's raw-model import), then plug the
#   resulting attenuated provider into the mediated consumer. Enforcement present end-to-end.
# =============================================================================================
echo "== compose (A): MEDIATED (consumer -> manager -> raw-backend) =="
wac plug "$out/manager.wasm"  --plug "$RAW"              -o "$out/manager-plugged.wasm"
wac plug "$CMED"              --plug "$out/manager-plugged.wasm" -o "$out/mediated.wasm"

# =============================================================================================
# COMPOSE (B) MIS-WIRED wiring (NEGATIVE CONTROL): consumer-miswired -> raw-backend  (manager BYPASSED)
#   The consumer's raw-model import is satisfied DIRECTLY by the raw backend. No manager, no budget,
#   no revoke. Enforcement is structurally absent. (05 §3 COMPOSITION residual.)
# =============================================================================================
echo "== compose (B): MIS-WIRED negative control (consumer -> raw-backend, manager BYPASSED) =="
wac plug "$CMIS" --plug "$RAW" -o "$out/miswired.wasm"

# --- run both (invoke the `run` export; --invoke syntax is wasmtime-version-specific) ---------
echo "== run (A): MEDIATED — expect run()=true (attenuation + revoke ENFORCED) =="
MED_OUT=$(wasmtime run --invoke 'run()' "$out/mediated.wasm" 2>&1 || true)
echo "$MED_OUT"

echo "== run (B): MIS-WIRED — expect run()=true meaning 'enforcement LOST as expected' =="
MIS_OUT=$(wasmtime run --invoke 'run()' "$out/miswired.wasm" 2>&1 || true)
echo "$MIS_OUT"

# --- verdict: PASS requires BOTH halves --------------------------------------------------------
echo
echo "================= PROTOTYPE VERDICT ================="
echo "MEDIATED  run() => $MED_OUT   (want true: budget+revoke enforced across the Rust<-JS boundary)"
echo "MIS-WIRED run() => $MIS_OUT   (want true: enforcement LOST when consumer holds the raw import)"
echo
echo "PASS iff BOTH hold:"
echo "  (1) MEDIATED  == true  -> attenuation/revoke enforced at the WIT boundary across languages (validates 05 §F5)"
echo "  (2) MIS-WIRED == true  -> enforcement LOST in the bypass wiring (proves complete mediation is a"
echo "                           COMPOSITION property — verify-before-trust; 05 §3 COMPOSITION residual)"
echo "If MEDIATED is false: the enforcement site did not hold — report it."
echo "If MIS-WIRED is false: the negative control failed to demonstrate the bypass — the composition"
echo "  scaffolding is wrong; the mediation lesson is NOT demonstrated. Both halves are required."
