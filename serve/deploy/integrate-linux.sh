#!/usr/bin/env bash
# ============================================================================================
# serve/deploy/integrate-linux.sh — from-scratch baseAgent integration on a Linux target.
#
# ONE config-driven sequencer over the existing on-target scripts (it drives them; it does not
# reimplement them). Reads serve/deploy/deploy.env. SAFE BY DEFAULT: with no subcommand (or `plan`)
# it only PRINTS the ordered plan. Nothing applies a boundary, touches a credential, or deploys
# without an explicit subcommand, and the applying/deploy steps stay HARD-GATED on a signed C-5 row
# (enforced by the scripts they call). Signing is NEVER done here — it belongs on the trusted host
# with the custody key. T6 + host-as-TCB stay bounded, never closed; the Biscuit/Datalog engine is a
# HARD STOP and this script never builds it.
#
# Usage:
#   bash serve/deploy/integrate-linux.sh                 # == plan (safe, prints the ordered steps)
#   bash serve/deploy/integrate-linux.sh prereqs         # check the target has what it needs
#   bash serve/deploy/integrate-linux.sh capture         # run the on-target gate captures -> transcripts
#   bash serve/deploy/integrate-linux.sh sign            # PRINT the exact sign command (run it on the trusted host)
#   bash serve/deploy/integrate-linux.sh alerts          # resolve + validate the operator's alert SLOs (O10)
#   bash serve/deploy/integrate-linux.sh egress          # OP1/OP2 preflight (safe); add --apply to apply (gated)
#   bash serve/deploy/integrate-linux.sh verify          # render the signed acceptance battery
#   bash serve/deploy/integrate-linux.sh deploy          # PRINT the gated deploy checklist (never auto-deploys)
# ============================================================================================
set -euo pipefail
cd "$(dirname "$0")/../.."
REPO="$PWD"
PY="${PYTHON:-python3}"
ENV_FILE="serve/deploy/deploy.env"
EXAMPLE="serve/deploy/deploy.env.example"

c_ok(){ printf '  \033[32m✓\033[0m %s\n' "$*"; }
c_no(){ printf '  \033[31m✗\033[0m %s\n' "$*"; }
c_hd(){ printf '\n\033[1m== %s ==\033[0m\n' "$*"; }

load_env() {
  if [[ ! -f "$ENV_FILE" ]]; then
    echo "no $ENV_FILE — copy the template first:"; echo "  cp $EXAMPLE $ENV_FILE && \$EDITOR $ENV_FILE"
    exit 2
  fi
  set -a; # shellcheck disable=SC1090
  source "$ENV_FILE"; set +a
}
need() { # need VAR "why"
  local v="${!1:-}"; [[ -n "$v" ]] || { c_no "$1 is unset in $ENV_FILE — $2"; MISSING=1; }
}
require_linux() { [[ "$(uname -s)" == "Linux" ]] || { c_no "this step needs a Linux target (got $(uname -s))"; exit 3; }; }

cmd_plan() {
  c_hd "baseAgent Linux integration — ordered plan (safe view)"
  cat <<'PLAN'
  1. prereqs   check the target: python3 + cryptography, git, unshare/netns, nft|iptables, systemd
  2. capture   run the on-target gate scripts -> serve/deploy/transcripts/*.txt (no root for egress/TEL)
  3. sign      (TRUSTED HOST) sign each transcript with the custody key, bound to C5_CLEARANCE_ID
  4. alerts    resolve your real SLO thresholds (O10) and validate them fail-closed
  5. egress    OP1/OP2 preflight (safe); `egress --apply` applies the deny-all-but-proxy plane (GATED on a signed C-5)
  6. verify    render the SIGNED acceptance battery (expect all non-permanent gates green + clearance-bound)
  7. deploy    gated deploy checklist — only after verify is green; NEVER on prod for build/test
  Permanent: T6, host-as-TCB (bounded, never closed).  HARD STOP: Biscuit/Datalog engine.
PLAN
  echo; echo "config: $ENV_FILE (from $EXAMPLE).  Run a step by name, e.g.  bash $0 prereqs"
}

cmd_prereqs() {
  load_env; require_linux; c_hd "prereqs on $(uname -srm)"
  command -v "$PY" >/dev/null && c_ok "$PY $($PY -V 2>&1)" || c_no "python3 missing"
  "$PY" -c 'import cryptography' 2>/dev/null && c_ok "python cryptography (Ed25519 signing/verify)" || c_no "python 'cryptography' missing"
  command -v git >/dev/null && c_ok "git" || c_no "git missing"
  command -v unshare >/dev/null && c_ok "unshare (user/net namespaces)" || c_no "unshare missing (needed for egress/layerc)"
  { command -v nft >/dev/null && c_ok "nft"; } || { command -v iptables >/dev/null && c_ok "iptables"; } || c_no "no nft/iptables (egress-in-force)"
  command -v systemctl >/dev/null && c_ok "systemd" || c_no "systemd missing (per-tenant scopes, secrets)"
  echo; echo "note: wasmtime gates (LC/WT/SV) also need the provisioner — see host-provision-wasmtime.sh"
}

cmd_capture() {
  load_env; require_linux; c_hd "on-target gate capture"
  for s in egress tel layerc wasmtime sv sc; do
    local script="serve/deploy/vm-ontarget-$s.sh"
    [[ -f "$script" ]] && { echo "-> $script"; bash "$script" || c_no "$s capture did not pass (fail-closed; no green marker written)"; }
  done
  echo; echo "transcripts in serve/deploy/transcripts/ — now SIGN them on the trusted host:  bash $0 sign"
}

cmd_sign() {
  load_env; c_hd "signing (run this on the TRUSTED host, not the target)"
  MISSING=0; need C5_CLEARANCE_ID "the recorded C-5 clearance to bind to"; need SIGNING_KEY_FILE "the custody private key path"
  [[ "${MISSING:-0}" == "1" ]] && exit 2
  echo "the custody private key never goes on the target. On the trusted host, run:"
  echo "  CLEARANCE_ID=\"$C5_CLEARANCE_ID\" KEY_FILE=\"$SIGNING_KEY_FILE\" bash serve/deploy/sign-all-transcripts.sh"
  echo "then verify:  CLEARANCE_ID=\"$C5_CLEARANCE_ID\" bash serve/deploy/verify-signed-battery.sh"
}

cmd_alerts() {
  load_env; c_hd "O10 alert SLOs — resolve + validate (fail-closed)"
  "$PY" - <<'PY'
from serve.telemetry import alert_rules_from_config
rules = alert_rules_from_config()   # reads BASEAGENT_ALERT_RULES_FILE / *_THRESHOLD_* from the sourced env
for r in rules:
    print(f"  [{r.severity:^8}] {r.id:<16} {r.signal:<28} {r.comparison} {r.threshold}  ({r.window}s)")
print(f"\n  {len(rules)} rules validated. Live evaluation against a running collector is OOB (RB2).")
PY
}

cmd_egress() {
  load_env; require_linux; c_hd "OP1/OP2 egress plane"
  if [[ "${1:-}" == "--apply" ]]; then
    echo "applying (HARD-GATED on a signed C-5 row by the driver):"
    sudo bash serve/deploy/op1-op2-golive.sh apply --apply
    sudo bash serve/deploy/op1-op2-golive.sh gates
  else
    echo "preflight (safe, non-applying). Add --apply to apply the deny-all-but-proxy plane."
    bash serve/deploy/op1-op2-golive.sh preflight
  fi
}

cmd_verify() {
  load_env; c_hd "signed acceptance battery"
  CLEARANCE_ID="${C5_CLEARANCE_ID:-}" bash serve/deploy/verify-signed-battery.sh
}

cmd_deploy() {
  load_env; c_hd "deploy (gated — this prints the checklist, it never auto-deploys)"
  echo "target: ${DEPLOY_TARGET:-<unset>}  unit: ${DEPLOY_UNIT:-<unset>}"
  [[ "${DEPLOY_TARGET:-}" == "prod" ]] && echo "  ⚠ NEVER build or test on prod — deploy a proven artifact only."
  echo "  precondition: 'bash $0 verify' shows every non-permanent gate green + clearance-bound (G4 record-only is OK)."
  echo "  then follow serve/deploy/deploy-runbook.md under a recorded C-5 clearance."
}

case "${1:-plan}" in
  plan|"") cmd_plan ;;
  prereqs) cmd_prereqs ;;
  capture) cmd_capture ;;
  sign)    cmd_sign ;;
  alerts)  cmd_alerts ;;
  egress)  shift; cmd_egress "${1:-}" ;;
  verify)  cmd_verify ;;
  deploy)  cmd_deploy ;;
  *) echo "unknown step: $1"; cmd_plan; exit 2 ;;
esac
