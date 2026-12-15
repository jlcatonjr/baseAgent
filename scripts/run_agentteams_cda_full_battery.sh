#!/usr/bin/env bash
# Location-agnostic launcher for the Full Single-Model CDAMarketModel (kevin_cda) 5-mode battery.
# 30 replications x 5 periods x 5 modes on openai/gpt-6-luna (expected ~$2.45 USD, hard cap $8.00).
# Usage (from any directory):
#   bash /path/to/run_agentteams_cda_full_battery.sh [--replications 30] [--periods 5] [--cap-usd 8.00]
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
  --replications 30 \
  --periods 5 \
  --turns 20 \
  --cap-usd 8.00 \
  "$@"
