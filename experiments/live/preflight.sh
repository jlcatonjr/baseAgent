#!/usr/bin/env bash
# preflight.sh — NO-SPEND readiness check for the live LLM-integration runs. Prints GO / NO-GO.
# Never contacts a provider, never spends. Run this first.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
PY="${PYTHON:-python3}"
ok=1
say() { printf '  %-46s %s\n' "$1" "$2"; }
fail() { ok=0; }

echo "== live-run preflight (no spend) =="

# 1) Python + package imports
if "$PY" -c "import sys; sys.path.insert(0,'$ROOT'); import models.sugarscape, augment.validity" 2>/dev/null; then
  say "python imports (models, augment.validity)" "OK  ($PY)"
else
  say "python imports (models, augment.validity)" "MISSING"; fail
fi

# 2) A provider for a LIVE run (either is fine; neither is fine for the stub self-test)
if [[ -n "${OPENROUTER_API_KEY:-}" ]]; then
  say "provider: OPENROUTER_API_KEY" "set"
elif curl -sf -m 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  say "provider: local Ollama (127.0.0.1:11434)" "reachable"
else
  say "provider (OpenRouter key / local Ollama)" "NONE — live runs will have no backend"
fi

# 3) Confinement harness present (for confine_egress=proxy)
if [[ -x "$ROOT/serve/deploy/confine-run.sh" ]]; then
  say "serve/deploy/confine-run.sh" "present"
else
  say "serve/deploy/confine-run.sh" "absent — proxy-confined egress unavailable"
fi

# 4) Proxy netns status (informational; run-live.sh enforces it when --egress proxy)
NETNS="${NETNS:-baseagent-egress}"   # matches augmented_goose_backend's confine_netns default
if ! command -v ip >/dev/null 2>&1; then
  say "egress=proxy netns '$NETNS'" "N/A on $(uname -s) — proxy is Linux-only; egress=proxy will ABORT"
elif ip netns list 2>/dev/null | grep -qw "$NETNS"; then
  say "egress=proxy netns '$NETNS'" "present"
else
  say "egress=proxy netns '$NETNS'" "absent — egress=proxy will ABORT (use --egress host to override)"
fi

# 5) S2 security-decision row (gates a live S2 run). Semantic check only here (no signing key needed).
if "$PY" "$HERE/run_live.py" --check-s2-row --no-verify-signature >/dev/null 2>&1; then
  say "S2 @security row (semantic)" "present — signature verified separately at run time"
else
  say "S2 @security row (semantic)" "ABSENT/not-cleared — S2 live blocked (run append-security-row.sh)"
fi

# 6) The runner's own zero-spend self-test must be green
if "$PY" "$HERE/run_live.py" --backend stub --tiers s10 --n 60 --steps 8 --seeds 1 --budget 20 >/dev/null 2>&1; then
  say "run_live.py stub self-test" "GREEN"
else
  say "run_live.py stub self-test" "FAILED"; fail
fi

echo
if [[ "$ok" -eq 1 ]]; then
  echo "PREFLIGHT: GO (core wiring OK). Review the provider/netns/S2 lines above before a live run."
else
  echo "PREFLIGHT: NO-GO — fix the MISSING/FAILED lines above."; exit 1
fi
