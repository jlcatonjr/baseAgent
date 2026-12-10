"""scripts/enforce_signing_guard.py — guard (a): a fail-CLOSED signing-enforcement sentinel (GV1).

⚠ REFERENCE / control-plane hardening, NOT a runtime boundary. This is baseAgent's own read-path
sentinel that compensates for a documented fail-OPEN in the upstream signing gate:
`agentteams.cli.decision_log._enforce_decision_signing(output_dir)` reads
`output_dir/references/agent-privilege.json` and returns `False` when it is absent — so renaming the
`references/` dir silently disables strict enforcement (an unsigned authorizing row is then honoured on
its author name alone). That "absent = legacy, keep old behaviour" rule cannot tell "never governed"
from "governance removed."

This sentinel adds a **git-tracked GOVERNED marker**: if the workspace asserts it is governed but the
signing switch is absent/unreadable at runtime, it **RAISES** (fail-closed) instead of returning OFF. A
genuinely ungoverned workspace (no marker, no switch) still returns OFF — the one legitimate legacy
case. The DURABLE fix is an upstream `agentteams` change (absent -> raise when a sibling governance
marker exists); baseAgent must not hand-edit generated `agentteams` infra, so the durable patch is
operator-OOB. Key custody stays the compensating control regardless: a flipped or absent switch still
cannot mint a valid HMAC. This bounds, never closes, host-as-TCB (`docs/residuals-register.md` R2).
"""
from __future__ import annotations

import json
from pathlib import Path

#: A git-tracked marker file asserting THIS workspace is governed (signing must be enforced).
GOVERNED_MARKER = "signing-governed.marker"


class SigningGovernanceError(RuntimeError):
    """Raised (fail-closed) when a GOVERNED workspace's signing switch is absent/unreadable — the
    fail-open that the upstream `_enforce_decision_signing` exhibits when `references/` is renamed."""


def is_governed(root: Path) -> bool:
    """True iff the git-tracked GOVERNED marker is present at the workspace root."""
    return (Path(root) / GOVERNED_MARKER).exists()


def assert_signing_enforcement(root) -> bool:
    """Return whether signing enforcement is ON, failing CLOSED for a governed workspace.

    Governed + switch present  -> the switch's value (True/False).
    Governed + switch absent/unreadable -> RAISE SigningGovernanceError (never silently OFF).
    Ungoverned (no marker)     -> False (legacy OFF preserved — the one legitimate case).
    """
    root = Path(root)
    switch = root / "references" / "agent-privilege.json"
    governed = is_governed(root)
    data = None
    if switch.exists():
        try:
            data = json.loads(switch.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
    if data is None:
        if governed:
            raise SigningGovernanceError(
                "GOVERNED workspace but references/agent-privilege.json is absent or unreadable — "
                "refusing to fall back to OFF (fail-closed).")
        return False  # genuinely ungoverned: legacy OFF preserved
    return bool(data.get("enforce_decision_signing", False))
