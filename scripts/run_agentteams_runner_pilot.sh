#!/usr/bin/env bash
# Location-agnostic launcher for the 3-arm agentteams_runner + Phase 2 gateway live pilot.
# Usage (from any directory):
#   bash /path/to/run_agentteams_runner_pilot.sh [--decisions 10] [--cap-usd 1.00]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
  echo "ERROR: OPENROUTER_API_KEY is not set in your environment." >&2
  echo "Export OPENROUTER_API_KEY and re-run." >&2
  exit 2
fi

cd "${REPO_ROOT}"
exec env PYTHONPATH="${REPO_ROOT}" python3 "${REPO_ROOT}/scripts/run_agentteams_runner_pilot.py" \
  --mode live \
  --decisions 20 \
  --cap-usd 2.00 \
  "$@"
