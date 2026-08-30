#!/usr/bin/env python3
"""constitutional-gate.live-dropin.py — the OPERATOR DROP-IN for the live PreToolUse hook (GV1, guard b).

⚠ REFERENCE / DROP-IN CANDIDATE, NOT THE LIVE HOOK. The live gate is `.claude/hooks/constitutional-gate.py`,
which this sandbox is DENIED from writing (and whose reload needs a session restart) — so applying this is
operator-OOB. This file is the *complete, ready-to-copy* hardened live hook: identical verdict logic to the
current live hook, but with its top level wrapped so a crash becomes `ask`, never a silent `allow`.

Relationship to the sibling reference:
  - `scripts/constitutional_gate_hardened.py` — the minimal `guarded_main` WRAPPER + `emit()` (the idea).
  - THIS file — the wrapper applied to the *whole* live-hook body, so the operator's swap is one `cp`:
        cp scripts/constitutional-gate.live-dropin.py .claude/hooks/constitutional-gate.py
    then restart the session so the harness reloads the hook.

The gap it closes (guard b): the live hook carries no top-level `except`; its own docstring accepts that a
crash is treated as a non-blocking PASS by the harness. This drop-in converts **crash => ask** while leaving
every normal verdict (`allow`-by-omission / `ask` / `deny`) byte-for-byte identical. CH-24 reconciliation:
this is NOT a blanket silent swallow — it re-emits a VISIBLE `ask` and never issues `allow` on error. The
`ask` (not `deny`) floor on an ambiguous internal error means it can never brick a session. Adjudicated by
`@adversarial` + `@conflict-auditor` (2026-08-30) before the operator applies it.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HOOK_EVENT = "PreToolUse"

_BASH_REVIEW_TRIGGERS: tuple[tuple[str, str], ...] = (
    (r"\bsudo\b|\bdoas\b", "elevated privilege — effects outside the project tree"),
    (r"curl[^|]*\|\s*(?:ba)?sh|wget[^|]*\|\s*(?:ba)?sh|iwr[^|]*\|\s*iex",
     "remote content piped straight into a shell with no inspectable step (Rule S-9 criterion 2)"),
    (r"\brm\s+-[a-zA-Z]*[rf]", "recursive/forced delete — irreversible file loss"),
    (r"\b(?:crontab|launchctl)\b|/etc/sudoers|LaunchAgents",
     "persistence mechanism — outlives the current session (Rule S-9 criterion 4)"),
    (r"\b(?:brew|apt|apt-get|dnf|yum)\s+install\b|\bpip\s+install\b|\bnpm\s+i(?:nstall)?\b",
     "package installation — unreviewed third-party code on the host"),
    (r"\bgit\s+push\b.*--force|\bgit\s+reset\s+--hard\b",
     "history-destructive git operation"),
)

_WRITE_TOOLS = frozenset({"Write", "Edit", "NotebookEdit", "MultiEdit"})


class _Decision(BaseException):
    """Carries a verdict up to the top level. Subclasses BaseException (not Exception) so the
    fail-closed wrapper's `except Exception` never mistakes a real verdict for an internal error."""

    def __init__(self, decision: str, reason: str) -> None:
        super().__init__(decision)
        self.decision = decision
        self.reason = reason


def _emit(decision: str, reason: str) -> None:
    """Write a PreToolUse decision as hookSpecificOutput JSON on stdout (the structured-decision contract)."""
    json.dump(
        {"hookSpecificOutput": {
            "hookEventName": HOOK_EVENT,
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }},
        sys.stdout,
    )
    sys.stdout.write("\n")


def _decide(decision: str, reason: str) -> None:
    """Raise a verdict to the top level (mirrors the live hook's `_decide`, which exits on a verdict)."""
    raise _Decision(decision, reason)


def _written_content(tool_name: str, tool_input: dict) -> tuple[str, str]:
    if tool_name == "Write":
        return tool_input.get("content", ""), tool_input.get("file_path", "")
    if tool_name in {"Edit", "MultiEdit"}:
        edits = tool_input.get("edits")
        if isinstance(edits, list):
            return "\n".join(str(e.get("new_string", "")) for e in edits), tool_input.get("file_path", "")
        return str(tool_input.get("new_string", "")), tool_input.get("file_path", "")
    if tool_name == "NotebookEdit":
        return str(tool_input.get("new_source", "")), tool_input.get("notebook_path", "")
    return "", ""


def _main_logic(payload: dict) -> int:
    """The live hook's decision body, verbatim in effect. Emits a verdict via `_decide` (raises
    `_Decision`) or returns 0 to allow-by-omission. Any real error propagates as an ordinary Exception
    for the wrapper to convert to `ask`."""
    if not isinstance(payload, dict):
        return 0
    tool_name = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        return 0

    if tool_name == "Bash":
        command = str(tool_input.get("command", ""))
        for pattern, why in _BASH_REVIEW_TRIGGERS:
            if re.search(pattern, command, re.IGNORECASE):
                _decide("ask",
                        f"Mandatory Review Trigger: {why}. C-5 requires a recorded clearance BEFORE "
                        f"execution, not after. Approve only if this is the operation you intended.")
        return 0

    if tool_name in _WRITE_TOOLS:
        content, target = _written_content(tool_name, tool_input)
        if not content:
            return 0
        from agentteams import integrity
        tampered = [f for f in integrity.verify(Path.cwd()) if f.rel_path.endswith("scan.py")]
        if tampered:
            _decide("ask",
                    "the content scanner does not match the integrity manifest ("
                    + "; ".join(f.describe() for f in tampered)
                    + "). Its verdict on this write cannot be trusted. Regenerate the manifest if you "
                    "changed scan.py deliberately, or investigate.")
        from agentteams.scan import scan_content, verdict_for_findings
        findings = scan_content(content, filename=target or "<hook>")
        high = [f for f in findings if f.severity == "high"]
        if high:
            detail = "; ".join(f"L{f.line} [{f.category}] {f.message}" for f in high[:3])
            _decide("deny",
                    f"agentteams.scan returned HALT ({verdict_for_findings(findings)}) for this write: "
                    f"{detail}. Rule S-1/S-5/S-8 apply to any committed file. Remove the flagged content "
                    f"rather than re-issuing the write.")
    return 0


def main() -> int:
    """Fail-CLOSED top level: a normal verdict is emitted; a crash becomes `ask`, never `allow`."""
    try:
        payload = json.load(sys.stdin)
        return _main_logic(payload)
    except _Decision as verdict:  # the normal verdict path (ask/deny) — emit and exit 0
        _emit(verdict.decision, verdict.reason)
        return 0
    except Exception as exc:  # guard (b): crash -> ask, never allow
        _emit("ask",
              f"constitutional gate internal error; failing closed to ask ({type(exc).__name__}). "
              f"A crashed gate must not silently allow the action.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
