#!/usr/bin/env python3
"""scripts/append_signed_decision.py — OPERATOR helper to mint + append a SIGNED @security decision row (GV1).

⚠ OPERATOR-run. Signing an authorizing row is an operator task: the HMAC custody key must be injected
**per-command** and is never exported to an agent shell, printed, or committed (custody IS the control).
This helper drives agentteams' public `sign_decision_row` so a green row is signed by the installed
toolchain, not a re-implementation.

Fail-closed: it REFUSES to run (exit 2, writes nothing) when `AGENTTEAMS_DECISION_SIGNING_KEY` is unset,
and it never echoes the key. It appends one row to the decisions ledger (schema:
timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified,signature).

Usage — inject the key per-command from custody (Keychain example; systemd-creds analog in the runbook):

  AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -s baseagent-decision-key -w)" \
    python scripts/append_signed_decision.py \
      --action "GV1: activate decision-signing on <host>" \
      --verdict PASS --requesting-agent security \
      --conditions "custody=tpm2+host; hook-swap-verified; guard-a green" --conditions-verified yes

The key value is never printed. See docs/track1-security-enforcement-runbook.md and
serve/deploy/gv1-op2-custody-runbook.md.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

_HEADER = [
    "timestamp", "requesting_agent", "action_reviewed",
    "verdict", "conditions", "conditions_verified", "signature",
]
_DEFAULT_LEDGER = Path(__file__).resolve().parent.parent / "references" / "security-decisions.log.csv"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_and_append(args) -> int:
    key = os.getenv("AGENTTEAMS_DECISION_SIGNING_KEY", "")
    if not key:
        print("AGENTTEAMS_DECISION_SIGNING_KEY is not set. Inject it per-command from custody\n"
              "(Keychain / systemd-creds — see the custody runbook). Refusing to run; nothing written.")
        return 2

    try:
        from agentteams.cli.decision_log import sign_decision_row  # type: ignore
    except Exception as exc:  # pragma: no cover - environment guard
        print(f"cannot import agentteams.cli.decision_log ({exc}). Use the interpreter that has "
              "agentteams installed.")
        return 2

    row = {
        "timestamp": args.timestamp or _utc_now_iso(),
        "requesting_agent": args.requesting_agent,
        "action_reviewed": args.action,
        "verdict": args.verdict,
        "conditions": args.conditions,
        "conditions_verified": args.conditions_verified,
    }
    # sign_decision_row reads the key from the env itself (or key=); never pass/print the key value.
    row["signature"] = sign_decision_row(row)

    ledger = Path(args.ledger)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    new_file = not ledger.exists() or ledger.stat().st_size == 0
    with ledger.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=_HEADER)
        if new_file:
            writer.writeheader()
        writer.writerow(row)

    # Echo the non-secret fields only — never the key, never the derived-from-key nuance beyond the
    # signature digest that is itself written to the (committed) ledger.
    print(f"appended signed row to {ledger}")
    print(f"  action:   {row['action_reviewed']}")
    print(f"  verdict:  {row['verdict']}  (author: {row['requesting_agent']})")
    print(f"  signature: {row['signature'][:12]}… ({len(row['signature'])} hex chars)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Append a signed @security decision row (operator, GV1).")
    ap.add_argument("--action", required=True, help="action_reviewed text")
    ap.add_argument("--verdict", default="PASS", help="authorizing verdict (default PASS)")
    ap.add_argument("--requesting-agent", default="security", help="row author (must be a roster approver)")
    ap.add_argument("--conditions", default="", help="conditions text")
    ap.add_argument("--conditions-verified", default="yes", help="yes/no (default yes)")
    ap.add_argument("--timestamp", default="", help="ISO8601 Z (default: now, UTC)")
    ap.add_argument("--ledger", default=str(_DEFAULT_LEDGER), help="ledger CSV path")
    return build_and_append(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
