#!/usr/bin/env bash
# Location-agnostic wrapper for scripts/validate_deployed_site.py that locates a
# Python interpreter with Playwright installed (even when .venv is active).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
URL="${1:-https://jlcatonjr.github.io/baseAgent/}"

PY_BIN=""
for cand in python3 /opt/anaconda3/bin/python /opt/homebrew/bin/python3 "$HOME/anaconda3/bin/python" "$HOME/miniconda3/bin/python"; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import playwright" >/dev/null 2>&1; then
    PY_BIN="$cand"
    break
  fi
done

if [[ -z "$PY_BIN" ]]; then
  echo "Error: No Python interpreter with 'playwright' installed was found." >&2
  echo "Install it with: pip install playwright && playwright install chromium" >&2
  exit 1
fi

exec "$PY_BIN" "$REPO_ROOT/scripts/validate_deployed_site.py" "$URL"
