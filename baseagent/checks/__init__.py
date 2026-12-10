"""baseagent.checks — check runners in the agentteams `python -m` style (OUTSIDE SemVer; see `STABILITY.md`).

    python -m baseagent.checks.manifest [PATH] [--pin SHA]   the uniformity manifest: schema, then check_manifest
    python -m baseagent.checks.trace PATH                    a `baseagent-trace/v1` file: schema, then invariants
    python -m baseagent.checks.stream PATH                   a `baseagent-stream/v1` NDJSON file: each line, then the order
    python -m baseagent.checks.runs DIR                      a batch directory: manifest, run records, tables, traces
    python -m baseagent.checks.drift [--live]                the frozen endpoint snapshots (offline by default)

Each prints one JSON `CheckReport` on stdout (provenance on stderr) and exits 0 (PASS), 1 (HALT or an error),
2 (usage error) or 3 (CONDITIONAL_PASS, or drift found). Nothing here makes a network call or starts a subprocess,
except `drift --live` (public unauthenticated GETs, no key). Importing this package imports no runner.
"""
from baseagent.checks._report import (CONDITIONAL_PASS, HALT, PASS, CheckFinding, CheckReport,  # noqa: F401
                                      verdict_for)

__all__ = ["CheckFinding", "CheckReport", "verdict_for", "HALT", "CONDITIONAL_PASS", "PASS"]
