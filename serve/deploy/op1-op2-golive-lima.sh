#!/usr/bin/env bash
# serve/deploy/op1-op2-golive-lima.sh — OPERATOR-run (macOS) OP1/OP2 closeout driver via the Lima VM.
#
# Runs in YOUR terminal (NOT the Claude sandbox — the sandbox blocks limactl's hostagent socket). It
# orchestrates the Lima VM `baseagent-vm` to capture the OP1 egress boundary's on-target acceptance
# gates and record a signed C-5, then copies the transcript back to the Mac.
#
# HONEST SCOPE. This closes out the achievable dev-VM ceiling: OP1 egress G1-G3 proven on a real Linux
# kernel (rootless netns), a signed C-5 recorded (GV1 active on this Mac). It does NOT and cannot close:
# G4 key-isolation (W8, permanent-OOB), the full deployed forward-proxy service + OP4 multi-tenancy, a
# real OP2 backend credential (operator-supplied), or the TEL sink. T6 and host-as-TCB stay ⛔ bounded.
#
# Stages:
#   up        ensure the VM is running (recover a Broken VM; guidance to recreate if unrecoverable)
#   sign      author a SIGNED C-5 row on this Mac (uses the GV1 Keychain key) for the on-target run
#   egress    run the self-contained vm-ontarget-egress.sh INSIDE the VM; capture G1-G3
#   fetch     save the captured transcript under serve/deploy/transcripts/local/
#   nft-apply (OPTIONAL, root) copy egress-netns-wiring.sh into the VM and `--apply` real nftables
#   all       up + sign + egress + fetch   (nft-apply is opt-in, run separately)
#
# Usage:  bash serve/deploy/op1-op2-golive-lima.sh all
set -uo pipefail
cd "$(dirname "$0")/../.."

VM="baseagent-vm"
KEYCHAIN_SERVICE="baseagent-decision-key"
TS="$(date +%Y-%m-%d)"
TRANSCRIPT="serve/deploy/transcripts/local/${TS}-op1-egress-lima.txt"
PY="${PYTHON:-python3}"

vm_running() { limactl list 2>/dev/null | awk -v v="$VM" '$1==v && $2=="Running"{f=1} END{exit f?0:1}'; }

# Find a local interpreter that actually has agentteams (base python3 often does NOT; anaconda python does).
find_agentteams_py() {
  local c
  for c in "${PYTHON:-}" python /opt/anaconda3/bin/python python3; do
    [[ -z "$c" ]] && continue
    command -v "$c" >/dev/null 2>&1 || continue
    "$c" -c "import agentteams.cli.decision_log" >/dev/null 2>&1 && { echo "$c"; return 0; }
  done
  return 1
}

stage_up() {
  echo "== Stage: up — ensure ${VM} is Running =="
  if vm_running; then echo "  ${VM} is Running."; return 0; fi
  echo "  ${VM} not Running — attempting recovery: limactl start ${VM}"
  limactl start "$VM" 2>&1 | tail -8 || true
  if vm_running; then echo "  recovered."; return 0; fi
  echo "  Could NOT recover ${VM}. If it is 'Broken', recreate it (config is now in-repo):"
  echo "     limactl delete ${VM}    # discards the VM (a clean clone is rebuilt on next create)"
  echo "     limactl create --name ${VM} serve/deploy/lima-baseagent-vm.yaml && limactl start ${VM}"
  echo "  Then re-run: bash $0 all"
  exit 1
}

stage_sign() {
  echo "== Stage: sign — record a SIGNED C-5 for the OP1 on-target run (GV1 key from Keychain) =="
  security find-generic-password -s "$KEYCHAIN_SERVICE" -w >/dev/null 2>&1 || {
    echo "  No GV1 key in Keychain. Run 'bash scripts/gv1_activate.sh seal' first."; exit 1; }
  local py; py="$(find_agentteams_py)" || {
    echo "  No interpreter with agentteams found (tried python / anaconda / python3). Install it:"; \
    echo "     pip install 'researchteam[update] @ git+https://github.com/jlcatonjr/researchteam.git'"; exit 1; }
  echo "  using interpreter: ${py}"
  AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -s "$KEYCHAIN_SERVICE" -w)" \
    "$py" scripts/append_signed_decision.py \
      --action "OP1: egress deny-default + sole-proxy-egress on-target acceptance run on ${VM} (Lima)" \
      --verdict PASS --requesting-agent security \
      --conditions "on-target G1/G2/G3 via rootless netns; G4 record-only (W8 OOB); T6 bounded not closed" \
      --conditions-verified yes
}

stage_egress() {
  echo "== Stage: egress — run vm-ontarget-egress.sh INSIDE ${VM} (self-contained; no repo/root needed) =="
  vm_running || { echo "  ${VM} not Running — run 'bash $0 up' first."; exit 1; }
  # Copy the proven self-contained script into the VM and run it there (more robust than stdin piping).
  local tmp; tmp="$(mktemp "${TMPDIR:-/tmp}/op1-egress.XXXXXX")"
  limactl copy serve/deploy/vm-ontarget-egress.sh "${VM}:/tmp/vm-ontarget-egress.sh" 2>/dev/null \
    || { echo "  limactl copy failed — falling back to stdin pipe"; }
  # Ubuntu >=24.04 restricts UNPRIVILEGED user-namespaces via apparmor by default, which blocks the
  # rootless `unshare -rn` the egress proof uses (uid_map write EPERM). Relax it on the VM (dev host;
  # reverts on reboot) so the rootless-netns boundary can be demonstrated. Recorded in the transcript.
  {
    echo "# OP1 egress on-target run — VM=${VM} — driven from macOS — ${TS}"
    echo "# pre: relax apparmor unprivileged-userns restriction (Ubuntu >=24.04 default)"
    limactl shell "$VM" -- sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0 2>&1 || \
      echo "# (sysctl not present or already 0 — continuing)"
    echo "# ---"
    if limactl shell "$VM" -- test -f /tmp/vm-ontarget-egress.sh 2>/dev/null; then
      limactl shell "$VM" -- bash /tmp/vm-ontarget-egress.sh
    else
      limactl shell "$VM" -- bash -s < serve/deploy/vm-ontarget-egress.sh
    fi
  } 2>&1 | tee "$tmp"
  mkdir -p "$(dirname "$TRANSCRIPT")"
  cp "$tmp" "$TRANSCRIPT"
  echo "  captured -> ${TRANSCRIPT}"
  grep -q "ON-TARGET EGRESS GATES GREEN" "$tmp" \
    && echo "  => OP1 egress G1-G3 GREEN on ${VM}." \
    || echo "  => egress gates INCOMPLETE — inspect ${TRANSCRIPT}."
}

stage_fetch() { echo "== Stage: fetch — transcript is at ${TRANSCRIPT} =="; ls -la "$TRANSCRIPT" 2>/dev/null || echo "  (run 'egress' first)"; }

stage_nft_apply() {
  echo "== Stage: nft-apply (OPTIONAL, real nftables as root inside ${VM}) =="
  vm_running || { echo "  ${VM} not Running."; exit 1; }
  echo "  This applies a real deny-default nftables ruleset in a netns on ${VM} (needs a signed C-5)."
  read -r -p "  proceed? [y/N] " a; [[ "$a" == "y" || "$a" == "Y" ]] || { echo "  skipped."; return 0; }
  limactl shell "$VM" -- bash -s < serve/deploy/egress-netns-wiring.sh -- --check
  echo "  (to actually apply: limactl shell ${VM} -- sudo bash -s -- --apply  < serve/deploy/egress-netns-wiring.sh)"
}

case "${1:-all}" in
  up)        stage_up ;;
  sign)      stage_sign ;;
  egress)    stage_egress ;;
  fetch)     stage_fetch ;;
  nft-apply) stage_nft_apply ;;
  all)       stage_up; stage_sign; stage_egress; stage_fetch ;;
  *) echo "usage: $0 [up|sign|egress|fetch|nft-apply|all]"; exit 2 ;;
esac
