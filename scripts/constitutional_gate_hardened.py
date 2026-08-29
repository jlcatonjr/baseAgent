"""scripts/constitutional_gate_hardened.py — guard (b) reference: the fail-CLOSED conversion of the
constitutional PreToolUse gate (GV1).

⚠ REFERENCE. The LIVE gate is `.claude/hooks/constitutional-gate.py`, which this sandbox cannot write
(and whose reload needs a session restart) — so the in-place swap is **operator-OOB**. This module
shows the conversion so it can be reviewed and applied by the operator.

The gap it closes: the live hook carries NO top-level `except` (its own docstring accepts this — a hook
that exits non-blocking on a crash means the harness treats a crashed gate as a PASS, so any internal
error — malformed stdin, a forced `agentteams.scan`/`integrity` import error — yields *allow*). This
wrapper converts **crash => ask/deny, never allow**.

CH-24 reconciliation: this is NOT the blanket silent `except` CH-24 forbids. It re-emits a **visible**
`ask`/`deny` decision — the opposite of a swallow — and it uses `ask` (not `deny`) on an *ambiguous*
internal error so it can never brick a session, while it never issues `allow`. Adjudicate with
`@adversarial` + `@conflict-auditor` before the operator applies it to the live hook.
"""
from __future__ import annotations

import json
import sys


def emit(decision: str, reason: str, out=None) -> None:
    """Write a PreToolUse decision in the harness's hookSpecificOutput shape (mirrors the live hook's
    `_decide`). `decision` is one of allow / ask / deny."""
    (out or sys.stdout).write(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }) + "\n")


def guarded_main(decide, event, *, out=None) -> int:
    """Run the real gate logic `decide(event)` under a fail-CLOSED top-level handler.

    On ANY uncaught exception, emit an explicit `ask` (the fail-closed floor) and return 0 — turning
    the live hook's crash=>allow into crash=>ask. `decide` is expected to emit its own decision on the
    normal path; this wrapper only intervenes on an otherwise-uncaught error.
    """
    try:
        return decide(event)
    except Exception as exc:  # fail-closed: crash -> ask, never allow (the guard (b) conversion)
        emit("ask",
             f"constitutional gate internal error; failing closed to ask ({type(exc).__name__})",
             out=out)
        return 0
