"""baseagent.checks._report — the result dataclasses, the verdict function and the shared runner plumbing.

Conventions (copied from agentteams' `scan.py` and `python -m` runners, not its code):
  * a finding has a `severity` of "high", "medium" or "low";
  * `verdict_for(findings)` is pure: any high finding -> HALT; any other finding -> CONDITIONAL_PASS; none -> PASS;
  * a runner prints exactly ONE JSON document (`CheckReport`, serialized with `dataclasses.asdict`) to stdout and
    its provenance and notes to stderr, and returns an exit code (`EXIT_*` below).
"""
from __future__ import annotations

import dataclasses
import json
import sys
from dataclasses import dataclass, field
from typing import Iterable, Optional

from baseagent._version import __version__

__all__ = ["CheckFinding", "CheckReport", "verdict_for", "HALT", "CONDITIONAL_PASS", "PASS", "SEVERITIES",
           "EXIT_PASS", "EXIT_HALT", "EXIT_USAGE", "EXIT_CONDITIONAL", "exit_code_for", "emit", "note", "REPORT_SCHEMA"]

HALT = "HALT"
CONDITIONAL_PASS = "CONDITIONAL_PASS"
PASS = "PASS"
SEVERITIES = ("high", "medium", "low")
REPORT_SCHEMA = "baseagent-check-report/v1"

EXIT_PASS = 0          # PASS
EXIT_HALT = 1          # HALT, or an error (an input that could not be checked)
EXIT_USAGE = 2         # usage error (argparse)
EXIT_CONDITIONAL = 3   # CONDITIONAL_PASS, or drift found


@dataclass
class CheckFinding:
    """One finding. `code` is a short stable identifier (e.g. "schema", "manifest-rule"); `location` is a JSON
    pointer, a file name or "" when the finding concerns the whole input."""
    code: str
    severity: str
    message: str
    location: str = ""

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES}, not {self.severity!r}")


@dataclass
class CheckReport:
    """The one JSON document a runner prints. `kind` is "manifest", "trace", "drift", "stream" or "runs"."""
    kind: str
    findings: list = field(default_factory=list)
    verdict: str = PASS
    details: dict = field(default_factory=dict)
    schema: str = REPORT_SCHEMA
    version: str = __version__


def verdict_for(findings: Iterable[CheckFinding]) -> str:
    """HALT if any finding is high; CONDITIONAL_PASS if there is any other finding; PASS if there is none."""
    severities = {f.severity for f in findings}
    if "high" in severities:
        return HALT
    if severities:
        return CONDITIONAL_PASS
    return PASS


def exit_code_for(verdict: str) -> int:
    return {PASS: EXIT_PASS, HALT: EXIT_HALT, CONDITIONAL_PASS: EXIT_CONDITIONAL}[verdict]


def note(msg: str) -> None:
    """Provenance and notes go to stderr, never stdout."""
    print(f"[baseagent.checks] {msg}", file=sys.stderr)


def emit(kind: str, findings: list, details: Optional[dict] = None, *, exit_override: Optional[int] = None) -> int:
    """Build the report, print it as one JSON document on stdout, and return the exit code."""
    report = CheckReport(kind=kind, findings=list(findings), verdict=verdict_for(findings), details=details or {})
    sys.stdout.write(json.dumps(dataclasses.asdict(report), sort_keys=True, indent=2) + "\n")
    sys.stdout.flush()
    code = exit_code_for(report.verdict) if exit_override is None else exit_override
    note(f"{kind}: verdict {report.verdict}, {len(report.findings)} finding(s), exit {code}")
    return code
