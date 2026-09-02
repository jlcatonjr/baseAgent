#!/usr/bin/env bash
# run-live.sh — SPENDS MONEY. Runs the LLM-integration tiers against a REAL backend, safe-by-default.
#
# Binding safety (see tmp/by-week/2026-W36/dga-live-tooling.plan.md and Projects/LLMAgentStrategies/06):
#   * requires an explicit --confirm (no accidental spend)
#   * requires a --budget (mandatory run-level call cap per tier)
#   * confine_egress defaults to "proxy"; if the proxy netns is ABSENT it ABORTS (no silent egress-open
#     fallback). Override deliberately with --egress host (leaves egress OPEN — you are accepting that).
#   * S2 (policy) is refused unless the @security decision row is present in the decisions log.
#   * live runs are non-deterministic — the runner reports distributions + S4 verdicts, not single numbers.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
PY="${PYTHON:-python3}"

TIERS="s10,s3,s1"          # S2 excluded by default (needs the security row + explicit request)
N=120; STEPS=40; SEEDS="1,2,3,4,5,6"; BUDGET=""; EGRESS="proxy"; CONFIRM=0

usage() {
  cat <<EOF
Usage: $0 --confirm --budget N [options]
  --confirm            required; acknowledges this SPENDS money and runs live agent decisions
  --budget N           required; run-level LLM call cap PER TIER
  --tiers s10,s3,s1,s2 default: $TIERS  (S2 additionally requires the @security row)
  --n N                agents (default $N)
  --steps N            steps  (default $STEPS)
  --seeds a,b,c        seeds  (default $SEEDS; use >=6 for a reportable distribution)
  --egress proxy|host  default proxy (aborts if no netns); 'host' leaves egress OPEN (explicit opt-in)
Run experiments/live/preflight.sh first.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --confirm) CONFIRM=1; shift;;
    --budget) BUDGET="${2:?}"; shift 2;;
    --tiers) TIERS="${2:?}"; shift 2;;
    --n) N="${2:?}"; shift 2;;
    --steps) STEPS="${2:?}"; shift 2;;
    --seeds) SEEDS="${2:?}"; shift 2;;
    --egress) EGRESS="${2:?}"; shift 2;;
    -h|--help) usage; exit 0;;
    *) echo "unknown arg: $1" >&2; usage; exit 2;;
  esac
done

[[ "$CONFIRM" -eq 1 ]] || { echo "ABORT: --confirm required (this spends money)." >&2; usage; exit 2; }
[[ -n "$BUDGET" ]] || { echo "ABORT: --budget N required (mandatory call cap)." >&2; exit 2; }

NETNS="${NETNS:-baseagent-egress}"    # the netns the goose transport actually uses (augmented_goose_backend
                                      # default confine_netns; created by serve/deploy/egress-netns-wiring.sh)

# egress gate — no silent host fallback; proxy is Linux-only (needs `ip netns` + the OOB root netns)
if [[ "$EGRESS" == "proxy" ]]; then
  if ! command -v ip >/dev/null 2>&1; then
    echo "ABORT: --egress proxy needs Linux 'ip netns' — not available on $(uname -s)." >&2
    echo "       Proxy-confined egress runs on a Linux host/VM (e.g. the Lima baseagent-vm)." >&2
    echo "       Run there, or re-run with --egress host to DELIBERATELY leave egress open." >&2
    exit 3
  fi
  if ! ip netns list 2>/dev/null | grep -qw "$NETNS"; then
    echo "ABORT: --egress proxy requires the netns '$NETNS', which is not present." >&2
    echo "       Apply it as root (serve/deploy egress-netns wiring; augment/README.md Layer C)," >&2
    echo "       or re-run with --egress host to DELIBERATELY leave egress open." >&2
    exit 3
  fi
elif [[ "$EGRESS" == "host" ]]; then
  echo "WARNING: --egress host — filesystem/NNP confined, EGRESS OPEN. You are accepting this." >&2
else
  echo "ABORT: --egress must be 'proxy' or 'host'." >&2; exit 2
fi

# S2 gate — needs a verified @security decisions row (proper CSV parse + signature verification)
if [[ ",$TIERS," == *",s2,"* ]]; then
  if ! "$PY" "$HERE/run_live.py" --check-s2-row; then
    echo "ABORT: S2 requested but its @security decisions row is not cleared (see above)." >&2
    echo "       Run experiments/live/append-security-row.sh (CONDITIONAL PASS, I1-I9), and ensure" >&2
    echo "       AGENTTEAMS_DECISION_SIGNING_KEY is injected so the signature can be verified." >&2
    exit 4
  fi
fi

# provider present?
if [[ -z "${OPENROUTER_API_KEY:-}" ]] && ! curl -sf -m 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "ABORT: no provider (set OPENROUTER_API_KEY or start local Ollama)." >&2; exit 5
fi

echo "== LIVE RUN =="
echo "  tiers=$TIERS n=$N steps=$STEPS seeds=$SEEDS budget/tier=$BUDGET egress=$EGRESS"
echo "  This spends up to ~$BUDGET LLM calls per tier. Results -> experiments/results/live/"
echo

exec "$PY" "$HERE/run_live.py" \
  --backend goose --confirm --egress "$EGRESS" \
  --tiers "$TIERS" --n "$N" --steps "$STEPS" --seeds "$SEEDS" --budget "$BUDGET"
