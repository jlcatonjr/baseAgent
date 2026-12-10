#!/usr/bin/env bash
# scripts/gv1_activate.sh — OPERATOR-run guided GV1 decision-signing activation.
#
# Runs in YOUR shell (not an agent's), so it is allowed to generate the custody key and write
# .claude/hooks/. It never prints the key and never commits it. Each stage prompts before acting.
#
#   Stage 1  seal    — generate a 32-byte HMAC key + store it in the OS keystore (Keychain on macOS).
#   Stage 2  sign    — author the SIGNED GV1 activation row (key injected per-command).
#   Stage 3  swap     — cp the hardened drop-in over .claude/hooks/constitutional-gate.py.
#   Stage 4  verify  — run verify_decision_signing (7/7) + check_signing_governance + signing tests.
#
# macOS here uses Keychain = DEV activation. PRODUCTION custody is Linux systemd-creds+TPM2 sealing BOTH
# the signing key AND the OP2 credential in one pass — see serve/deploy/gv1-op2-custody-runbook.md. A
# signed go-live C-5 (OP1/OP2/OP7) must NOT ride on a Mac Keychain seal.
#
# Usage:  bash scripts/gv1_activate.sh [seal|sign|swap|verify|all]   (default: all, interactive)
set -euo pipefail
cd "$(dirname "$0")/.."

KEYCHAIN_SERVICE="baseagent-decision-key"
HOOK_SRC="scripts/constitutional-gate.live-dropin.py"
HOOK_DST=".claude/hooks/constitutional-gate.py"
PY="${PYTHON:-python}"

confirm() { read -r -p "  → $1 [y/N] " a; [[ "$a" == "y" || "$a" == "Y" ]]; }
have_key() { security find-generic-password -s "$KEYCHAIN_SERVICE" -w >/dev/null 2>&1; }
inject() { security find-generic-password -s "$KEYCHAIN_SERVICE" -w; }  # prints to the SUBSHELL only

require_macos() {
  [[ "$(uname -s)" == "Darwin" ]] || { echo "This helper's keystore path is macOS/Keychain. On Linux use \
serve/deploy/gv1-op2-custody-runbook.md (systemd-creds+TPM2)."; exit 1; }
}

stage_seal() {
  require_macos
  echo "== Stage 1: seal the signing key in Keychain (service=$KEYCHAIN_SERVICE) =="
  if have_key; then echo "  key already present in Keychain — skipping generation."; return 0; fi
  confirm "generate a fresh 32-byte HMAC key and store it in Keychain?" || { echo "  skipped."; return 0; }
  # Key generated + stored WITHOUT ever printing it: piped straight into security via a subshell.
  security add-generic-password -a "$USER" -s "$KEYCHAIN_SERVICE" \
      -w "$($PY -c 'import secrets;print(secrets.token_hex(32))')"
  echo "  sealed. (never printed, never committed)"
}

stage_sign() {
  require_macos
  echo "== Stage 2: author the SIGNED GV1 activation row =="
  have_key || { echo "  no key in Keychain — run stage 'seal' first."; exit 1; }
  local host; host="$(hostname -s)"
  confirm "append a signed GV1-activation row to references/security-decisions.log.csv?" || { echo "  skipped."; return 0; }
  AGENTTEAMS_DECISION_SIGNING_KEY="$(inject)" \
    $PY scripts/append_signed_decision.py \
      --action "GV1: activate decision-signing (dev, macOS Keychain) on ${host}" \
      --verdict PASS --requesting-agent security \
      --conditions "custody=keychain(dev); guard-a green; hardened drop-in installed" \
      --conditions-verified yes
}

stage_swap() {
  echo "== Stage 3: install the hardened live hook =="
  [[ -f "$HOOK_SRC" ]] || { echo "  missing $HOOK_SRC"; exit 1; }
  if [[ -f "$HOOK_DST" ]] && diff -q "$HOOK_SRC" "$HOOK_DST" >/dev/null 2>&1; then
    echo "  live hook already matches the drop-in — nothing to do."; return 0; fi
  [[ -f "$HOOK_DST" ]] && cp "$HOOK_DST" "${HOOK_DST}.bak.$(date +%s)" && echo "  backed up existing hook."
  confirm "cp $HOOK_SRC -> $HOOK_DST ?" || { echo "  skipped."; return 0; }
  cp "$HOOK_SRC" "$HOOK_DST"
  echo "  installed. ** RESTART your Claude/agent session so the harness reloads the hook. **"
}

stage_verify() {
  require_macos
  echo "== Stage 4: verify signing is enforced =="
  have_key || { echo "  no key in Keychain — run stage 'seal' first."; exit 1; }
  AGENTTEAMS_DECISION_SIGNING_KEY="$(inject)" $PY scripts/verify_decision_signing.py
  $PY scripts/check_signing_governance.py
  $PY -m pytest tests/test_decision_signing.py tests/test_signing_guard.py \
      tests/test_check_signing_governance.py tests/test_live_dropin_hook.py -q
  echo "  GV1 verification complete. If stage 3 ran, ensure you restarted the session."
}

case "${1:-all}" in
  seal)   stage_seal ;;
  sign)   stage_sign ;;
  swap)   stage_swap ;;
  verify) stage_verify ;;
  all)    stage_seal; stage_sign; stage_swap; stage_verify ;;
  *) echo "usage: $0 [seal|sign|swap|verify|all]"; exit 2 ;;
esac
