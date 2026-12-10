#!/usr/bin/env bash
# ============================================================================================
# serve/deploy/bootstrap-integrate.sh — ONE-COMMAND from-scratch driver for a Linux target.
#
# Clones/updates the repo, ensures the config exists, then runs the SAFE integration sequence
# (plan → prereqs → capture → alerts → egress preflight → verify) end to end, continuing past a
# step that reports a problem so you see the whole picture. It STOPS at the gated / cross-host
# boundaries and prints the exact next command instead of doing them for you:
#   • sign          runs on your TRUSTED host with the custody key (never on the target)
#   • egress --apply applies the deny-all-but-proxy plane — HARD-GATED on a signed C-5 row
#   • deploy        only after the signed battery is green
#
# Run it from anywhere (it will clone), or from inside a checkout:
#   bash serve/deploy/bootstrap-integrate.sh
#   # or, brand new box:
#   curl -fsSL https://raw.githubusercontent.com/jlcatonjr/baseAgent/main/serve/deploy/bootstrap-integrate.sh | bash
#
# T6 + host-as-TCB stay bounded, never closed. The Biscuit/Datalog engine is a HARD STOP.
# ============================================================================================
set -uo pipefail

REPO_URL="${BASEAGENT_REPO_URL:-https://github.com/jlcatonjr/baseAgent.git}"
REPO_DIR="${BASEAGENT_DIR:-$HOME/baseAgent}"

hr(){ printf '\n\033[1m========== %s ==========\033[0m\n' "$*"; }

# 1) locate or clone the repo -----------------------------------------------------------------
if [[ -f "serve/deploy/integrate-linux.sh" ]]; then
  REPO_DIR="$PWD"                                   # already inside a checkout
elif [[ -f "$REPO_DIR/serve/deploy/integrate-linux.sh" ]]; then
  hr "updating existing checkout: $REPO_DIR"
  git -C "$REPO_DIR" pull --rebase --autostash || echo "(pull failed — continuing with current checkout)"
else
  hr "cloning $REPO_URL -> $REPO_DIR"
  git clone "$REPO_URL" "$REPO_DIR"
fi
cd "$REPO_DIR"
I=(bash serve/deploy/integrate-linux.sh)

# 2) ensure config exists (fail-closed — cannot proceed without it) ---------------------------
if [[ ! -f serve/deploy/deploy.env ]]; then
  cp serve/deploy/deploy.env.example serve/deploy/deploy.env
  hr "config created — EDIT then re-run"
  echo "  \$EDITOR $REPO_DIR/serve/deploy/deploy.env"
  echo "Set at least C5_CLEARANCE_ID, MODEL_ENDPOINT, and your egress allowlist. Re-run this script after."
  exit 2
fi

# 3) safe sequence (each in its own process; a nonzero step is reported, not fatal) -----------
fails=0
step(){ hr "$1"; shift; "$@" || { echo "  ↳ step reported a problem (continuing)"; fails=$((fails+1)); }; }
step "0. plan"              "${I[@]}"
step "1. prereqs"          "${I[@]}" prereqs
step "2. capture gates"    "${I[@]}" capture
step "3. alerts (O10)"     "${I[@]}" alerts
step "4. egress preflight" "${I[@]}" egress
step "5. verify battery"   "${I[@]}" verify

# 4) gated / cross-host steps — printed, never executed here ----------------------------------
hr "NEXT — manual & gated (this script never signs, applies, or deploys for you)"
cat <<EOF
  sign    (on your TRUSTED host, custody key stays there):  ${I[*]} sign
  apply   egress boundary (only after a signed C-5 row):    ${I[*]} egress --apply
  deploy  (only after 'verify' shows all-but-G4 green):     ${I[*]} deploy

  reminder: G4 (key-isolation) stays record-only by design — not a failure.
EOF

hr "summary"
if [[ "$fails" -eq 0 ]]; then
  echo "  safe sequence completed with no reported problems."
else
  echo "  $fails step(s) reported a problem above — review them (often prereqs on a fresh box)."
fi
echo "  full runbook: docs/linux-integration-from-scratch.md"
exit 0
