#!/usr/bin/env bash
# append-security-row.sh — append the S2 (policy breed) @security CONDITIONAL-PASS row to the
# decisions log, via the REAL signing tool (scripts/append_signed_decision.py) so the signature is
# genuine (operator keychain), never fabricated. Idempotent: no-op if an S2/policy row already exists.
#
# Context: @security gave CONDITIONAL PASS on S2 (bounded-DSL evolved linear movement policy) under
# invariants I1-I9 (see Projects/LLMAgentStrategies/05-track-a2-and-track-b-plan.md). The clearance
# stands in the review; this row records it in references/security-decisions.log.csv so run-live.sh's
# S2 gate opens. Run this yourself — the log is sandbox-protected and signing needs your keychain.
# The verdict is recorded as "CONDITIONAL PASS" (the actual @security tier). conditions_verified=yes is
# attested ONLY if the I1-I9 evidence test is green now; pass --unverified to record it as =no instead.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
PY="${PYTHON:-python3}"
LOG="$ROOT/references/security-decisions.log.csv"

if [[ -f "$LOG" ]] && grep -qiE 'S2\b|policy[ -]?breed' "$LOG" 2>/dev/null; then
  echo "no-op: an S2/policy row already exists in $LOG"
  grep -iE 'S2\b|policy[ -]?breed' "$LOG" | head -1
  exit 0
fi

ACTION="S2 policy breed (PolicyTwoGoodAgent): bounded-DSL evolved linear movement policy; LLM proposes birth-time weight vector via model-owned one-shot; per-tick move is pure arithmetic argmax over scoped candidates"
CONDITIONS="CONDITIONAL PASS under I1-I9: I1 arithmetic-only argmax (no exec/eval/getattr-by-genome); I2 argmax over legal candidates only; I3 bounded weights/fixed arity/safe features (sugar,spice,distance); I4 fail-closed to inherited+mutated weights; I5 no child capability (model-owned one-shot); I6 objective market selection (no LLM judge); I7 parser discipline + ReDoS test; I8 S2-off byte-identical parity; I9 code-evaluator framing retired. Evidenced by tests/test_sugarscape_policy_breed.py"

# conditions_verified=yes must reflect the I1-I9 evidence test actually being green NOW (@security
# mitigation 2). Run it; only attest 'yes' on green. --unverified appends conditions_verified=no
# (records the clearance without claiming the evidence was re-run) instead of aborting.
VERIFIED="yes"
if [[ "${1:-}" == "--unverified" ]]; then
  VERIFIED="no"
  echo "note: --unverified -> conditions_verified=no (clearance recorded, I1-I9 evidence NOT re-run here)"
else
  echo "Verifying I1-I9 evidence (tests/test_sugarscape_policy_breed.py) before attesting ..."
  if ! "$PY" -m pytest -q "$ROOT/tests/test_sugarscape_policy_breed.py" >/dev/null 2>&1; then
    echo "ABORT: tests/test_sugarscape_policy_breed.py is not green under '$PY' (or pytest is absent)." >&2
    echo "       Do not attest conditions_verified=yes on unverified evidence. Fix the tests, or" >&2
    echo "       re-run with --unverified to record the clearance as conditions_verified=no." >&2
    exit 6
  fi
  echo "  I1-I9 evidence GREEN."
fi

echo "Appending signed S2 @security row (verdict='CONDITIONAL PASS', conditions_verified=$VERIFIED) to $LOG ..."
exec "$PY" "$ROOT/scripts/append_signed_decision.py" \
  --requesting-agent security \
  --action "$ACTION" \
  --verdict "CONDITIONAL PASS" \
  --conditions "$CONDITIONS" \
  --conditions-verified "$VERIFIED" \
  --ledger "$LOG"
