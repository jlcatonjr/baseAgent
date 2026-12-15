#!/usr/bin/env bash
# Location-agnostic launcher for the Stage B CDAMarketModel (kevin_cda) 5-mode PoC battery.
# Usage (from any directory):
#   bash /path/to/run_agentteams_cda_battery.sh [--replications 2] [--periods 1] [--cap-usd 2.00]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
  echo "ERROR: OPENROUTER_API_KEY is not set in your environment." >&2
  exit 2
fi

cd "${REPO_ROOT}"
exec env PYTHONPATH="${REPO_ROOT}" python3 "${REPO_ROOT}/scripts/run_agentteams_cda_battery.py" \
  --mode live \
  --replications 2 \
  --periods 1 \
  --turns 20 \
  --cap-usd 2.00 \
  "$@"
