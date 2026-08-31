#!/usr/bin/env bash
# serve/deploy/op1-op2-golive.sh — OPERATOR-run OP1/OP2 go-live driver for a real Linux target.
#
# Runs the checklist (serve/deploy/op1-op2-golive-checklist.md) as staged commands. DRY-RUN by default:
# it never applies the boundary or touches a real credential without --apply, and --apply is itself
# HARD-GATED on a SIGNED C-5 row actually present in the ledger (not merely a register saying "ACTIVE").
#
#   preflight  — egress --check READY + reference tests + SC1 pins (safe, non-applying).
#   apply      — REQUIRES --apply AND a signed C-5 row: sudo egress-netns-wiring.sh --apply.
#   gates      — run G1-G3 + acceptance battery from inside the netns; capture a transcript.
#
# Sequencing (partC): GV1 active -> OP4 -> OP1/OP2. OP2 credential custody is the SHARED systemd-creds
# step in serve/deploy/gv1-op2-custody-runbook.md (sealed with the GV1 key in ONE pass). This driver
# does NOT seal credentials — that is the operator's root custody step.
#
# Usage:
#   bash serve/deploy/op1-op2-golive.sh preflight
#   bash serve/deploy/op1-op2-golive.sh apply --apply     # only after a signed C-5 exists
#   bash serve/deploy/op1-op2-golive.sh gates
set -euo pipefail
cd "$(dirname "$0")/../.."

PY="${PYTHON:-$(command -v python3 || command -v python)}"
LEDGER="references/security-decisions.log.csv"
APPLY=0; [[ "${2:-}" == "--apply" ]] && APPLY=1
TS="$(date +%Y-%m-%d)"
TRANSCRIPT_DIR="serve/deploy/transcripts"

require_linux() {
  [[ "$(uname -s)" == "Linux" ]] || { echo "OP1/OP2 go-live requires a Linux target (netns/nftables). \
Boot the Lima VM (docs/lima-vm-agentic-protocol.md) and run this there."; exit 1; }
}

# A signed C-5 row = a ledger row for the egress --apply action whose signature column is non-empty.
signed_c5_present() {
  [[ -f "$LEDGER" ]] || return 1
  awk -F',' 'NR>1 && $3 ~ /egress.*--apply|OP1.*apply/ && $7 != "" {found=1} END{exit found?0:1}' "$LEDGER"
}

stage_preflight() {
  require_linux
  echo "== preflight (non-applying) =="
  bash serve/deploy/egress-netns-wiring.sh --check
  # The reference-test sweep is a DEV-HOST check; a minimal target need not carry pytest. Skip cleanly
  # (not fail) when it is absent — the egress readiness check above and the on-target gate captures are
  # what actually validate the boundary here.
  if $PY -c 'import pytest' 2>/dev/null; then
    $PY -m pytest tests/test_egress_reference.py tests/test_egress_proxy.py \
        tests/test_egress_gate_runner.py tests/test_secrets.py tests/test_secrets_providers.py -q
  else
    echo "  [skip] pytest not installed on this target — reference tests are a dev-host check"
    echo "         (to run them here: $PY -m pip install pytest && re-run preflight)"
  fi
  $PY scripts/supply_chain_pins.py || echo "  (update the Linux pins if versions differ)"
  echo "  preflight complete."
}

stage_apply() {
  require_linux
  echo "== apply OP1 (egress boundary) =="
  if ! signed_c5_present; then
    echo "  BLOCKED: no SIGNED C-5 row for the egress --apply action found in $LEDGER."
    echo "  Author it first (scripts/append_signed_decision.py with the custody key), then re-run."
    exit 1
  fi
  if [[ "$APPLY" -eq 0 ]]; then
    echo "  DRY-RUN: signed C-5 present. Re-run:  bash $0 apply --apply   to actually apply as root."
    bash serve/deploy/egress-netns-wiring.sh   # inert preview only
    exit 0
  fi
  [[ "$(id -u)" -eq 0 ]] || { echo "  --apply needs root."; exit 1; }
  sudo serve/deploy/egress-netns-wiring.sh --apply
  echo "  applied. Run '$0 gates' next and capture the transcript."
}

stage_gates() {
  require_linux
  mkdir -p "$TRANSCRIPT_DIR"
  local out="$TRANSCRIPT_DIR/${TS}-op1-op2-golive.txt"
  echo "== acceptance gates (capturing to $out) =="
  {
    echo "# OP1/OP2 go-live acceptance — $TS — $(uname -a)"
    $PY serve/deploy/acceptance_battery.py || true
  } | tee "$out"
  echo "  wrote $out. A clean run is well-formed, NOT proof (R2). T6 stays bounded; G4/W8 remain OOB."
}

case "${1:-preflight}" in
  preflight) stage_preflight ;;
  apply)     stage_apply ;;
  gates)     stage_gates ;;
  *) echo "usage: $0 [preflight|apply [--apply]|gates]"; exit 2 ;;
esac
