#!/usr/bin/env python3
"""scripts/check_signing_governance.py — CI/preflight invocation of guard (a) (GV1).

⚠ REFERENCE / control-plane check, NOT a runtime boundary. This is the piece the guard-(a) sentinel
(`scripts/enforce_signing_guard.py`) was missing: a command that a governed workspace's CI or a
pre-deploy preflight actually RUNS, so the fail-open it compensates for is caught mechanically rather
than only being catchable.

It calls `enforce_signing_guard.assert_signing_enforcement(root)` and turns its three outcomes into
exit codes, failing CLOSED for a governed workspace that is not enforcing:

  governed + switch reads TRUE       -> exit 0  ("enforcing")
  governed + switch reads FALSE      -> exit 4  (fail-open in a GOVERNED repo — refuse)
  governed + switch absent/unreadable-> exit 3  (SigningGovernanceError — refuse, never silent OFF)
  ungoverned (no marker)             -> exit 0  (legacy OFF preserved — the one legitimate case)

Exit 0 means "governance is in the state this workspace asserts." A governed workspace that has
silently stopped enforcing is a non-zero failure the operator/CI must see. This bounds, never closes,
host-as-TCB (`docs/residuals-register.md` R2): custody of the HMAC key stays the compensating control.

Usage:  python scripts/check_signing_governance.py [--root <workspace>]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Import the sentinel from the sibling script (scripts/ is not a package).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from enforce_signing_guard import (  # noqa: E402
    SigningGovernanceError,
    assert_signing_enforcement,
    is_governed,
)


def check(root) -> int:
    """Return an exit code for the governance state at `root` (see module docstring)."""
    root = Path(root)
    governed = is_governed(root)
    try:
        enforcing = assert_signing_enforcement(root)
    except SigningGovernanceError as exc:
        print(f"[FAIL] governed workspace, signing switch absent/unreadable — refusing (fail-closed): {exc}")
        return 3
    if governed and not enforcing:
        print("[FAIL] governed workspace but enforce_decision_signing reads FALSE — a governed repo "
              "must not silently stop enforcing.")
        return 4
    if governed:
        print("[ok] governed workspace and decision-signing enforcement is ON.")
        return 0
    print("[ok] ungoverned workspace (no signing-governed.marker) — legacy OFF preserved.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fail-closed GV1 signing-governance check (guard a).")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                    help="workspace root (default: repo root)")
    args = ap.parse_args(argv)
    return check(args.root)


if __name__ == "__main__":
    sys.exit(main())
