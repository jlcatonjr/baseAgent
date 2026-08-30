#!/usr/bin/env python3
"""Step A — verify decision signing (baseAgent Track 1).

OPERATOR-run, out-of-band verification that decision signing is ACTIVE and FAIL-CLOSED.
Runs entirely against a THROWAWAY control-plane dir under the system temp dir — it never
reads, writes, or exercises the production `references/security-decisions.log.csv`.

It drives the REAL agentteams gate (`_assert_authorizing_row_is_authentic`) and the public
signing helper (`sign_decision_row`) from `agentteams.cli.decision_log`, so a green run means
the installed toolchain enforces signing as expected — not that a re-implementation does.

Usage — inject the key PER-COMMAND from Keychain; never export it into an agent shell:

  AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -s baseagent-decision-key -w)" \
    /opt/anaconda3/bin/python scripts/verify_decision_signing.py

Interpreter: /opt/anaconda3/bin/python — the authoritative env (matched researchteam+agentteams
pair; its agentteams is the same source/version as elsewhere, so decision_log imports fine).
Exit 0 iff every expectation holds. The key value is never printed.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path


def main() -> int:
    results: list[tuple[bool, str]] = []

    def check(passed: bool, label: str) -> None:
        results.append((passed, label))
        print(f"  [{'ok  ' if passed else 'FAIL'}] {label}")

    key = os.getenv("AGENTTEAMS_DECISION_SIGNING_KEY", "")
    if not key:
        print("AGENTTEAMS_DECISION_SIGNING_KEY is not set. Inject it per-command from Keychain\n"
              "(see docs/track1-security-enforcement-runbook.md). Refusing to run.")
        return 2

    try:
        from agentteams.cli.decision_log import (  # type: ignore
            sign_decision_row,
            _assert_authorizing_row_is_authentic,
            _enforce_decision_signing,
        )
    except Exception as exc:  # pragma: no cover - environment guard
        print(f"cannot import agentteams.cli.decision_log ({exc}).\n"
              "Run with the interpreter that has agentteams installed (the collector-management venv).")
        return 2

    action = "test:verify-signing"

    def base_row(author: str = "security") -> dict[str, str]:
        return {
            "timestamp": "2026-08-27T00:00:00Z",
            "requesting_agent": author,          # the 'author' the roster gates
            "action_reviewed": action,
            "verdict": "PASS",                   # an AUTHORIZING verdict
            "conditions": "",
            "conditions_verified": "yes",
        }

    tmp = Path(tempfile.mkdtemp(prefix="baseagent-signing-verify-"))
    try:
        ref = tmp / "references"
        ref.mkdir()
        (ref / "agent-privilege.json").write_text('{"enforce_decision_signing": true}\n', encoding="utf-8")
        (ref / "security-approvers.txt").write_text("security\n", encoding="utf-8")
        (ref / "security-decisions.log.csv").write_text(
            "timestamp,requesting_agent,action_reviewed,verdict,conditions,conditions_verified,signature\n",
            encoding="utf-8",
        )

        check(_enforce_decision_signing(tmp) is True, "enforce_decision_signing switch reads TRUE")

        # 1. Correctly signed + roster author + signing active -> CLEARS.
        r = base_row()
        r["signature"] = sign_decision_row(r)
        try:
            _assert_authorizing_row_is_authentic(r, output_dir=tmp, signing_active=True, action=action)
            check(True, "a correctly-signed authorizing row CLEARS")
        except Exception as exc:
            check(False, f"correctly-signed row was refused: {exc}")

        # 2. Unsigned + signing active -> REFUSED.
        try:
            _assert_authorizing_row_is_authentic(base_row(), output_dir=tmp, signing_active=True, action=action)
            check(False, "an UNSIGNED row was cleared (should be refused)")
        except Exception:
            check(True, "an unsigned row is REFUSED (signing active)")

        # 3. Wrong signature -> REFUSED.
        r = base_row()
        r["signature"] = "deadbeef" * 8
        try:
            _assert_authorizing_row_is_authentic(r, output_dir=tmp, signing_active=True, action=action)
            check(False, "a WRONG-signature row was cleared (should be refused)")
        except Exception:
            check(True, "a wrong-signature row is REFUSED")

        # 4. Non-roster author (self-clear attempt) -> REFUSED (even when validly signed).
        r = base_row(author="primary-producer")
        r["signature"] = sign_decision_row(r)
        try:
            _assert_authorizing_row_is_authentic(r, output_dir=tmp, signing_active=True, action=action)
            check(False, "a NON-ROSTER author was cleared (self-clear should be refused)")
        except Exception:
            check(True, "a non-roster author is REFUSED (no self-clear)")

        # 5. Switch ON + signing inactive -> REFUSED (the enforce_decision_signing branch).
        try:
            _assert_authorizing_row_is_authentic(base_row(), output_dir=tmp, signing_active=False, action=action)
            check(False, "unsigned row cleared with switch ON + signing inactive")
        except Exception:
            check(True, "switch ON + signing inactive REFUSES an unsigned row")

        # 6. Switch OFF -> legacy author-only path (confirms the switch actually gates).
        (ref / "agent-privilege.json").write_text('{"enforce_decision_signing": false}\n', encoding="utf-8")
        try:
            _assert_authorizing_row_is_authentic(base_row(), output_dir=tmp, signing_active=False, action=action)
            check(True, "switch OFF falls back to author-only (switch confirmed to gate)")
        except Exception as exc:
            check(False, f"switch OFF unexpectedly refused a roster-authored row: {exc}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for ok, _ in results if ok)
    total = len(results)
    all_ok = passed == total
    print(f"\n  {'ALL CHECKS PASSED' if all_ok else 'SOME CHECKS FAILED'} ({passed}/{total})")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
