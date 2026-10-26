#!/usr/bin/env bash
# OPERATOR OUT-OF-BAND run harness for the caveat-policy-composition CONCEPT DEMO
# (06-policy-expression-layer-design.md Candidate 1 — "policy-as-portable-caveat-DATA" composed with
# the 05 §F5 Capability-Manager). Run in an UNCONFINED scratch shell: the macOS Seatbelt operating-
# team confinement in the agent session denies the rustup/cargo-component/jco/wac installs, the
# biscuit-auth crate fetch, and the $HOME writes this needs
# (docs/runbooks/os-enforced-confinement-macos.md). NOT for the confined Bash tool. NOTHING BELOW HAS RUN.
#
# It EXTENDS the sibling capability-manager-attenuation (A2) prototype by replacing A2's IMPERATIVE
# budget/revoke logic with a DATA caveat (a biscuit token) evaluated at the manager by the EXISTING
# biscuit-auth crate. We author NO Datalog engine / caveat evaluator (guardrail HARD STOP).
#
# Components (note the CROSS-LANGUAGE split is FLIPPED vs A2, on purpose):
#   - token-mint       (Rust, NATIVE) : offline authority+holder. Mints a base authority token and an
#                                       ATTENUATED token (append `check if call_count($n) < 3`); prints
#                                       root public key + token base64 + revocation ids. biscuit-auth.
#   - raw-backend      (Rust  -> wasm) : exports the raw, unattenuated model (carried over from A2).
#   - manager          (Rust  -> wasm) : EVALUATOR HOST — imports raw-model, exports the caveat-gated
#                                        facet, EVALUATES the biscuit token per ask. biscuit-auth. (05 §F5.)
#   - consumer-mediated(JS    -> wasm) : CROSS-LANGUAGE holder of opaque token bytes; drives the Rust
#                                        evaluator across WIT (attenuation + revocation demos).
#   - consumer-miswired(JS    -> wasm) : NEGATIVE CONTROL — imports raw-model DIRECTLY (manager +
#                                        token evaluation BYPASSED; enforcement lost).
#
# WHY the flip (Rust manager / JS consumer, vs A2's JS manager / Rust consumer): biscuit-auth (Rust)
# is the reference / most-complete Biscuit implementation, so the TCB EVALUATOR belongs in it
# (06 §4 "evaluator-is-TCB" + "varying implementation completeness — verify per target"). The token
# is portable DATA, so the CONSUMER's language is free — a JS holder makes the cross-language,
# policy-is-data point without needing a (less-complete) JS biscuit binding just to CARRY bytes.
#
# 05 §3 / 06 §4 SCOPE: revocation = CALL-TIME denial of FUTURE asks, not mid-hold reclamation.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
out="$here/build"
mkdir -p "$out"

# --- prerequisites (install unconfined if missing) --------------------------------------------
#   rustup + cargo   : https://rustup.rs             (+ rustup target add wasm32-wasip2)
#   cargo-component  : cargo install cargo-component  (builds Rust -> WASM components)
#   jco              : npm i -g @bytecodealliance/jco  (bundles componentize-js for the JS consumers)
#   wac              : cargo install wac-cli          (component composition; `wac plug`)
#   wasmtime         : https://wasmtime.dev           (host; invokes the `run` export)
#   biscuit-auth     : a CARGO dependency of manager/ and token-mint/ (fetched by cargo; no CLI). It
#                      is the EXISTING evaluator — we do not build one. PER-TARGET CAVEAT (06 §4):
#                      confirm biscuit-auth compiles for wasm32-wasip2 (manager is a wasm component);
#                      pure-Rust + ed25519 is expected to, but VERIFY — that is the residual, not an aside.
command -v cargo           >/dev/null || { echo "cargo not found — install rustup (https://rustup.rs)"; exit 2; }
command -v cargo-component >/dev/null || { echo "cargo-component not found — 'cargo install cargo-component'"; exit 2; }
command -v jco             >/dev/null || { echo "jco not found — 'npm i -g @bytecodealliance/jco'"; exit 2; }
command -v wac             >/dev/null || { echo "wac not found — 'cargo install wac-cli' (or use 'wasm-tools compose')"; exit 2; }
command -v wasmtime        >/dev/null || { echo "wasmtime not found — https://wasmtime.dev"; exit 2; }

# =============================================================================================
# STEP 1 — MINT + ATTENUATE the tokens OFFLINE (native biscuit-auth). This is where monotonic
# attenuation happens: base authority token -> append narrowing block. Prints the root PUBLIC key,
# both token base64 blobs, and the revocation identifiers.
#   OPERATOR ACTION (manual, illustrative): paste the printed ROOT_PUBLIC_KEY_HEX into
#   manager/src/lib.rs, and the base64-decoded token bytes + hex-decoded revocation id into
#   consumer-mediated/consumer.js (the placeholder Uint8Arrays). The demo cannot pass with the
#   placeholders left empty — they are intentionally blank because NOTHING runs in-session.
# =============================================================================================
echo "== step 1: token-mint (biscuit-auth) — mint base + ATTENUATE (append narrowing block) =="
( cd "$here/token-mint" && cargo run --release )
echo "   ^ paste ROOT_PUBLIC_KEY_HEX -> manager/src/lib.rs; token bytes + revocation id -> consumer-mediated/consumer.js"

# --- STEP 2 — build the two Rust WASM components (cargo-component) -----------------------------
echo "== step 2a: build raw-backend (Rust -> wasm) =="
( cd "$here/raw-backend" && cargo component build --release )
echo "== step 2b: build manager (Rust + biscuit-auth -> wasm; EVALUATOR HOST) =="
( cd "$here/manager"     && cargo component build --release )   # <- biscuit-auth must build for wasm32-wasip2 (06 §4 verify)

# cargo-component emits to target/wasm32-wasip*/release/<name>.wasm (dir is toolchain-version-specific).
RAW=$(find "$here/raw-backend/target" -name 'raw_backend*.wasm' | head -n1)
MGR=$(find "$here/manager/target"     -name 'manager*.wasm'     | head -n1)

# --- STEP 3 — build the JS consumer components (jco componentize) ------------------------------
# jco 1.36.1 rewrites --wit (@security 2026-10-26): build from a scratch copy; fail closed if wit/ changed.
WIT_GUARD="$here/../../../../wasm/scripts/wit-guard.sh"   # repo-shared helper (baseAgent wasm/scripts)
[ -f "$WIT_GUARD" ] || { echo "wit-guard.sh not found at $WIT_GUARD — run from the baseAgent checkout" >&2; exit 2; }
# shellcheck source=../../../../wasm/scripts/wit-guard.sh
source "$WIT_GUARD"
wit_guard_begin "$here/wit"
echo "== step 3a: build consumer-mediated (JS -> wasm; CROSS-LANGUAGE holder of token bytes) =="
WIT_COPY="$(wit_scratch_copy "$here/wit/caveat-policy.wit")"   # fresh copy per build (a var, so a failed $(...) trips set -e)
jco componentize "$here/consumer-mediated/consumer.js" \
  --wit "$WIT_COPY" --world-name consumer-mediated \
  --out "$out/consumer-mediated.wasm"
wit_intact_or_die "$here/wit" "$WIT_GUARD_BEFORE"
echo "== step 3b: build consumer-miswired (JS -> wasm; NEGATIVE CONTROL) =="
WIT_COPY="$(wit_scratch_copy "$here/wit/caveat-policy.wit")"   # fresh copy per build
jco componentize "$here/consumer-miswired/consumer.js" \
  --wit "$WIT_COPY" --world-name consumer-miswired \
  --out "$out/consumer-miswired.wasm"
wit_intact_or_die "$here/wit" "$WIT_GUARD_BEFORE"

# =============================================================================================
# STEP 4 (A) — COMPOSE the MEDIATED wiring:  consumer-mediated -> manager -> raw-backend
#   Plug raw-backend into the manager (satisfies manager's raw-model import); plug the resulting
#   caveat-gated provider into the JS consumer. The token EVALUATOR is on the path end-to-end.
# =============================================================================================
echo "== step 4a: compose MEDIATED (consumer -> manager[biscuit evaluator] -> raw-backend) =="
wac plug "$MGR"                     --plug "$RAW" -o "$out/manager-plugged.wasm"
wac plug "$out/consumer-mediated.wasm" --plug "$out/manager-plugged.wasm" -o "$out/mediated.wasm"

# =============================================================================================
# STEP 4 (B) — COMPOSE the MIS-WIRED wiring (NEGATIVE CONTROL): consumer-miswired -> raw-backend
#   The consumer's raw-model import is satisfied DIRECTLY by the raw backend. No manager, no token
#   evaluation. Enforcement structurally absent (06 §4 complete-mediation-required).
# =============================================================================================
echo "== step 4b: compose MIS-WIRED negative control (consumer -> raw-backend, manager BYPASSED) =="
wac plug "$out/consumer-miswired.wasm" --plug "$RAW" -o "$out/miswired.wasm"

# --- STEP 5 — run both (invoke the `run` export; --invoke syntax is wasmtime-version-specific) --
echo "== run (A): MEDIATED — expect run()=true (attenuation + revocation ENFORCED by the token) =="
MED_OUT=$(wasmtime run --invoke 'run()' "$out/mediated.wasm" 2>&1 || true)
echo "$MED_OUT"

echo "== run (B): MIS-WIRED — expect run()=true meaning 'enforcement LOST as expected' =="
MIS_OUT=$(wasmtime run --invoke 'run()' "$out/miswired.wasm" 2>&1 || true)
echo "$MIS_OUT"

# --- verdict: PASS requires BOTH halves --------------------------------------------------------
echo
echo "================= PROTOTYPE VERDICT ================="
echo "MEDIATED  run() => $MED_OUT   (want true: biscuit token enforced attenuation + revocation, JS<-Rust)"
echo "MIS-WIRED run() => $MIS_OUT   (want true: enforcement LOST when consumer bypasses manager+token)"
echo
echo "PASS iff BOTH hold:"
echo "  (1) MEDIATED  == true  -> the ATTENUATED token denied the 3rd ask (monotonic, biscuit-guaranteed)"
echo "                            AND the base token's ask was denied after revoke() (call-time revocation)"
echo "                            -> policy-as-DATA evaluated at the manager, enforced across languages (06 C1 / 05 §F5)"
echo "  (2) MIS-WIRED == true  -> unbounded asks all succeeded with the manager+token bypassed"
echo "                            -> a caveat token binds ONLY under complete mediation (06 §4; 05 §3 residual)"
echo "If MEDIATED is false: the token evaluation did not enforce on this toolchain/biscuit version — report it"
echo "  (and re-check the 06 §4 per-target caveat: did biscuit-auth build+behave identically for this target?)."
echo "If MIS-WIRED is false: the negative control failed to demonstrate the bypass — composition scaffolding"
echo "  is wrong; the complete-mediation lesson is NOT shown. Both halves are load-bearing."
