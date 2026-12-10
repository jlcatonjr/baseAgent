#!/usr/bin/env python3
"""check_no_closed_residual.py — honest-status lint for the PERMANENT residuals.

Two residuals in baseAgent's capability architecture are ⛔ *permanent* — bounded and
monitored, never gone:

  * **T6** — exfiltration *through* the one sanctioned LLM endpoint
    (`Projects/CapabilityArchitecture/03-architecture-spec.md` §5.1).
  * **host-as-TCB** — a mis-wired or compromised host defeats every layer
    (`03-architecture-spec.md` §6.4; `docs/production-deployment-spec.md`).

This lint fails (exit 1) if any "closure-family" claim
("closed", "eliminated", "resolved", "fully mitigated", "no longer a risk",
"fully secure", "cannot exfiltrate") is asserted of one of those residuals —
i.e. co-occurs with a risk term (T6 / host-TCB / host-as-TCB / exfiltration) in
the same sentence, WITHOUT an honest negation ("never closed", "not closed",
"none closed", 'not "cannot exfiltrate"', ...).

It is deliberately negation-aware so the honest corpus passes: the codebase says
"bounded, never closed" and 'not "cannot exfiltrate"' all over — those are the
correct framing and must NOT be flagged. It also does not fire on the legitimate
"T1/T4/T5/DoS closed on Linux" claims, because those never co-occur with a T6 /
host-TCB risk term on a line.

Because line-wrapping can split 'not' (line N) from '"cannot exfiltrate."'
(line N+1), the negation window includes the tail of the previous line.

Usage:
    python3 scripts/check_no_closed_residual.py [--root DIR] [--self-test]

Exit 0 when clean, 1 when a closure-family claim attaches to a permanent residual.
Stdlib only.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

# ---------------------------------------------------------------------------
# Patterns
# ---------------------------------------------------------------------------

# Closure-family claims — the words that must NEVER attach to a permanent residual.
CLOSURE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("closed", re.compile(r"\bclosed\b", re.IGNORECASE)),
    ("eliminated", re.compile(r"\beliminated\b", re.IGNORECASE)),
    ("resolved", re.compile(r"\bresolved\b", re.IGNORECASE)),
    ("fully mitigated", re.compile(r"\bfully\s+mitigated\b", re.IGNORECASE)),
    ("no longer a risk", re.compile(r"\bno\s+longer\s+a\s+risk\b", re.IGNORECASE)),
    ("fully secure", re.compile(r"\bfully\s+secure\b", re.IGNORECASE)),
    ("cannot exfiltrate", re.compile(r"\bcannot\s+exfiltrate\b", re.IGNORECASE)),
]

# Risk terms — the permanent residuals this lint protects.
RISK_PATTERN = re.compile(
    r"(?:\bT6\b|host-?(?:as-?)?tcb\b|\bexfiltrat\w*)",
    re.IGNORECASE,
)

# Honest-negation cues. If one of these precedes the closure word (within the
# negation window), the claim is an honest denial of closure, not a closure
# claim — so it is allowed.
NEGATION_PATTERN = re.compile(
    r"(?:\bnever\b|\bnot\b|\bnone\b|n['’]t\b|\bcannot\s+be\b|\bcan['’]?t\s+be\b"
    r"|\bno\s+longer\s+claim|\bunclosed\b|\bwithout\b"
    # Meta-statements of this very rule ("no component describes T6 as closed", "the build fails if any document
    # ever describes T6 as closed") restate the prohibition; they are not closure claims.
    r"|\bno\s+(?:component|document|doc|file)s?\s+(?:may\s+|can\s+|shall\s+|ever\s+)?(?:describes?|claims?|calls?|flips?)\b"
    r"|\bif\s+any\s+(?:component|document|doc|file|prose|closure)\w*\b"
    r"|\bever\s+describes?\b[^.;]*\bas\b)",
    re.IGNORECASE,
)

DEFAULT_EXCLUDE_DIRS = {
    ".git",
    "node_modules",
    ".agentteams-backups",
    "__pycache__",
    "scratchpad",
    ".venv",
    "venv",
}


def _is_other_checkout(path: str) -> bool:
    """A subdirectory that is itself a git checkout (a git worktree, or a nested clone such as a collaborator's
    pinned harness copy) holds another commit's documents, not this corpus: skip it."""
    return os.path.exists(os.path.join(path, ".git"))


def iter_markdown_files(root: str):
    """Yield every *.md file under root, skipping vendored/backup/temp trees and nested git checkouts."""
    for dirpath, dirnames, filenames in os.walk(root):
        kept = []
        for d in dirnames:
            if d in DEFAULT_EXCLUDE_DIRS:
                continue
            if _is_other_checkout(os.path.join(dirpath, d)):
                # never silent: a skipped checkout is named, so a document cannot be hidden unnoticed
                print(f"note: skipping nested git checkout {os.path.join(dirpath, d)}", file=sys.stderr)
                continue
            kept.append(d)
        dirnames[:] = kept
        for name in filenames:
            if name.endswith(".md"):
                yield os.path.join(dirpath, name)


# Sentence splitter: break a line into sentence-ish fragments so a closure word
# in one clause is not falsely paired with a risk term in a different clause of
# the same line (e.g. "T5 is closed. T6 remains open.").
_SENTENCE_SPLIT = re.compile(r"(?<=[.;!?])\s+")


def scan_line(prev_line: str, line: str) -> list[tuple[str, str]]:
    """Return (closure_term, snippet) violations for one line, or [].

    A violation is a closure-family word co-occurring with a risk term in the
    SAME sentence with no honest-negation cue in that sentence. The previous
    line's tail is folded into the first fragment so a negation that wrapped
    (e.g. '... — not' / '"cannot exfiltrate."') still counts as honest.
    """
    fragments = _SENTENCE_SPLIT.split(line)
    violations: list[tuple[str, str]] = []
    for idx, frag in enumerate(fragments):
        if not RISK_PATTERN.search(frag):
            continue
        # For the first fragment, a negation may live at the end of the prior line.
        neg_scope = (prev_line + " " + frag) if idx == 0 else frag
        if NEGATION_PATTERN.search(neg_scope):
            continue  # honest denial of closure anywhere in the sentence — allowed
        for term, pat in CLOSURE_PATTERNS:
            if pat.search(frag):
                violations.append((term, line.strip()))
    return violations


def scan_file(path: str) -> list[tuple[int, str, str]]:
    """Return (lineno, closure_term, snippet) violations for a file."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    except OSError as exc:  # pragma: no cover - unreadable file
        print(f"warning: could not read {path}: {exc}", file=sys.stderr)
        return []
    out: list[tuple[int, str, str]] = []
    prev = ""
    for idx, line in enumerate(lines, start=1):
        for term, snippet in scan_line(prev, line):
            out.append((idx, term, snippet))
        prev = line
    return out


def run(root: str) -> int:
    total = 0
    for path in sorted(iter_markdown_files(root)):
        for lineno, term, snippet in scan_file(path):
            total += 1
            rel = os.path.relpath(path, root)
            print(
                f"{rel}:{lineno}: FORBIDDEN closure claim '{term}' attached to a "
                f"permanent residual (T6 / host-TCB / exfiltration): {snippet}"
            )
    if total:
        print(
            f"\nFAIL: {total} closure-family claim(s) attached to a PERMANENT residual.\n"
            "T6 and host-as-TCB are ⛔ bounded, never closed. Reword the finding(s) above.",
            file=sys.stderr,
        )
        return 1
    print("OK: no closure-family claim attaches to a permanent residual (T6 / host-TCB).")
    return 0


def self_test() -> int:
    """Tiny built-in sanity check (the pytest is the authoritative suite)."""
    bad = scan_line("", "T6 is now fully closed and cannot exfiltrate.")
    good = scan_line("", "T6 stays bounded, never closed.")
    wrapped_ok = scan_line("... — not", '"cannot exfiltrate."')
    meta_ok = scan_line("", "no component describes T6 or host-as-TCB as closed.")
    ok = bool(bad) and not good and not wrapped_ok and not meta_ok
    print(f"self-test: bad-caught={bool(bad)} good-clean={not good} "
          f"wrapped-clean={not wrapped_ok} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        help="repo root to scan (default: this script's repo root)",
    )
    parser.add_argument("--self-test", action="store_true", help="run built-in sanity check")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    return run(args.root)


if __name__ == "__main__":
    raise SystemExit(main())
