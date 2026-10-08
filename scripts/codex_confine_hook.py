#!/usr/bin/env python3
"""Codex PreToolUse hook: harness-enforced read-only confinement for the nine mathAgents pipeline agents.

Why this exists. In codex-cli 0.160.1 a spawned custom agent inherits its parent session's sandbox (a launch-time
``--sandbox`` or ``-c sandbox_mode`` is reapplied to every child), so a pipeline agent's ``sandbox_mode =
"read-only"`` is not a ceiling. Jim's bar (2026-10-07) is that the nine stay read-only by enforcement, not by
instruction. Codex hooks fire for subagent tool calls, and each call's ``transcript_path`` points at that thread's
transcript, whose first line (``session_meta``) records ``thread_source``, ``agent_role`` and ``cli_version``.
Sandboxed commands cannot write that transcript (it lives under ``~/.codex/sessions``).

Policy (fail-closed):
- The calling thread must be identifiable, on the pinned codex-cli version; otherwise every call is refused.
- The root thread (``thread_source = "user"``: the orchestrator) and subagents outside ``CONFINED`` pass through.
- A confined role may use only the shell, and only an allowlist: read-only commands (with their writing or
  program-running options refused) plus its own D39 argv shapes (``ROLE_ARGV``, ``EXACT_ARGV``). Record writers
  (``log_counterexample``, ``snapshot_kernel``) and file-writing gates (``build_name_index``, and the recording
  G-KERNEL run ``check_proof_integrity``, which writes ``reports/kernel/latest.json``) stay with the orchestrator.
  Since mathagents v0.2.7 (D41) the researchers' G-KERNEL is unrecorded, allowed only as the exact argv
  ``mathagents run proof_integrity --no-report``.
- Compound shell is analysed: heredoc bodies are data; redirection to a file, ``$( )``, backticks, ``${ }``,
  ``$' '``, brace expansion and comments are refused; every simple command between ``|``, ``&&``, ``||``, ``;``,
  ``(`` and ``)`` must be allowed.
- Lean runs code while it elaborates. A script that runs ``lake env lean`` may contain only ``cat``, ``cd``,
  ``mathagents`` checks and ``lake``, and every heredoc it feeds Lean must pass ``mathagents run scan_lean_draft``,
  run here by the hook itself. ``lake build`` builds only what is on disk, which only the orchestrator writes.
- ``apply_patch``, MCP tools and agent-collaboration tools are refused for confined roles.

Exit 0 allows the call; exit 2 blocks it, with the reason on stderr (the documented Codex hook contract). Any
unexpected error also exits 2. ``.codex/hooks.json`` checks this file's sha256 before running it, so an edit here
needs a matching edit there (and Jim re-trusting the hook via ``/hooks``).
Tests: ``tests/test_codex_confine_hook.py``. Live check on any codex-cli upgrade: ``scripts/codex_confine_selftest.sh``.
Verified against codex-cli 0.160.1 (the transcript metadata is not a documented interface).
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys

PINNED_CODEX = "0.160.1"

#: The nine mathAgents pipeline agents (D39 researchers). Codex records the hyphenated name; it is normalised.
CONFINED = {
    "statement_formalizer", "fidelity_auditor", "proof_strategist", "logic_articulator", "tactic_planner",
    "lean_prover", "counterexample_hunter", "axiom_auditor", "engine_advisor",
}

#: Commands that only read (or print), allowed for every confined role.
READ_ONLY = {"cat", "head", "tail", "ls", "rg", "grep", "wc", "find", "sed", "pwd", "echo", "stat", "file", "cd",
             "diff", "sort", "uniq", "cut", "tr", "true", "printf", "basename", "dirname", "realpath", "which"}
#: The only commands a script that runs Lean may contain, so nothing can assemble Lean source on the way in.
LEAN_SCRIPT_ONLY = {"cat", "cd", "true", "lake", "mathagents"}

_LAKE = [["lake", "build"], ["lake", "env", "lean"]]
_MA_CHECKS = [["mathagents", "status"], ["mathagents", "run", "lean_pin"], ["mathagents", "run", "lean_docs"],
              ["mathagents", "run", "scan_lean_draft"], ["mathagents", "run", "validate_dossier"]]
#: Per-role argv prefixes, mirroring each agent's own command list (D39, D41). Writers are deliberately absent.
ROLE_ARGV = {
    "statement_formalizer": _LAKE + _MA_CHECKS,
    "lean_prover": _LAKE + _MA_CHECKS,
    "counterexample_hunter": _LAKE + _MA_CHECKS,
    "axiom_auditor": _MA_CHECKS + [["mathagents", "run", g] for g in (
        "validate_registries", "check_lean_bindings", "check_blueprint_consistency")]
    + [["mathagents", "doctor"]],
}
#: G-KERNEL, unrecorded (D41): exact, so ``--report FILE``, ``--allowlist`` and ``--lean-dir`` stay refused.
_GKERNEL_UNRECORDED = ["mathagents", "run", "proof_integrity", "--no-report"]
#: Commands allowed only in exactly this shape (no further arguments).
EXACT_ARGV = {
    "statement_formalizer": [_GKERNEL_UNRECORDED],
    "lean_prover": [_GKERNEL_UNRECORDED],
    "axiom_auditor": [_GKERNEL_UNRECORDED, ["mathagents", "run", "preferences", "check"]],
}

_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
#: Heredoc openers and quoted strings, matched leftmost-first, so a "<<X" inside quotes opens nothing.
_OPENER_OR_QUOTE = re.compile(_HEREDOC.pattern + r"|'[^']*'|\"(?:[^\"\\]|\\.)*\"")
#: The only output redirections allowed: fd duplication (``>&2``) and discarding to /dev/null.
_SAFE_REDIRECT = re.compile(r">>?(?:&[0-9]|\s*/dev/null(?![\w/.]))")
#: sed scripts allowed: print a line or a line range (``10p``, ``1,20p``, ``5,$p``).
_SED_PRINT = re.compile(r"^(\d+|\$)(,(\d+|\$))?p$")
_FIND_ACTIONS = {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls"}
#: Long flags of read-only commands that write a file or run a helper program (abbreviations are refused too).
_WRITE_FLAGS = {"rg": ("--pre", "--pre-glob"), "sort": ("--output", "--compress-program"), "file": ("--compile",),
                "diff": ("--output",)}
#: Short-option letters that write (``sort -o``, ``file -C``), alone or bundled.
_WRITE_SHORT = {"sort": "o", "file": "C"}
_MA_WRITE_FLAGS = ("--out", "--write")


class Refused(Exception):
    """The call is refused; the message is the reason."""


def _thread_meta(transcript_path: str) -> dict | None:
    try:
        with open(transcript_path, encoding="utf-8") as fh:
            first = json.loads(fh.readline())
    except (OSError, ValueError, TypeError):
        return None
    payload = first.get("payload", first) if isinstance(first, dict) else None
    return payload if isinstance(payload, dict) else None


def _heredocs(script: str) -> tuple[str, list[str]]:
    """Split heredoc bodies (data, not commands) out of a script; return the script without them, and the bodies."""
    lines, out, bodies, i = script.split("\n"), [], [], 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        tags = [m.group(2) for m in _OPENER_OR_QUOTE.finditer(line) if m.group(2)]
        i += 1
        for tag in tags:
            body = []
            while i < len(lines) and lines[i].strip() != tag:
                body.append(lines[i]); i += 1
            if i == len(lines):
                raise Refused(f"heredoc {tag} is not terminated")
            bodies.append("\n".join(body))
            i += 1  # skip the terminator
    return "\n".join(out), bodies


def _split_simple(script: str) -> list[str]:
    """Split a shell script into simple commands, refusing redirection, expansion and substitution."""
    parts, buf, quote, i = [], [], None, 0
    while i < len(script):
        c = script[i]
        if quote == '"' and (c == "`" or c == "$" and script[i + 1:i + 2] in ("(", "{")):
            raise Refused("substitution or parameter expansion inside double quotes is refused")
        if quote:
            buf.append(c)
            if c == quote:
                quote = None
            elif c == "\\" and quote == '"' and i + 1 < len(script):
                buf.append(script[i + 1]); i += 1
            i += 1
            continue
        if c == "\\":  # an escaped character outside quotes is literal: keep it, and never let it open a quote
            buf.append(script[i:i + 2]); i += 2; continue
        if c == "$" and script[i + 1:i + 2] in ("{", "'"):
            raise Refused("${...} and $'...' expansion is refused")
        if c in "{}":
            raise Refused("brace expansion is refused")
        if c == "#":
            raise Refused("shell comments are refused")
        if c in "'\"":
            quote = c; buf.append(c); i += 1; continue
        if c == "`" or script.startswith("$(", i):
            raise Refused("command substitution is refused")
        if c == ">":
            m = _SAFE_REDIRECT.match(script, i)
            if m:  # fd duplication (2>&1) or discard (>/dev/null): no file is written
                buf.append(m.group(0)); i = m.end(); continue
            raise Refused("output redirection is refused")
        if c == "<":
            if script.startswith("<<", i) and not script.startswith("<<<", i):  # heredoc opener
                buf.append("<<"); i += 2; continue
            raise Refused("input redirection and here-strings are refused")
        if script.startswith("&&", i) or script.startswith("||", i):
            parts.append("".join(buf)); buf = []; i += 2; continue
        if c in "|;()\n&":
            parts.append("".join(buf)); buf = []; i += 1; continue
        buf.append(c); i += 1
    if quote:
        raise Refused("unbalanced quotes")
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def _argv(simple: str) -> list[str]:
    try:
        argv = shlex.split(_HEREDOC.sub("", simple).strip())
    except ValueError as exc:
        raise Refused(f"unparseable command ({exc})") from None
    if argv and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", argv[0]):
        raise Refused("environment assignments are refused")
    if argv and "/" in argv[0] and not re.fullmatch(r"/(?:usr/)?bin/[A-Za-z0-9_.-]+", argv[0]):
        raise Refused(f"'{argv[0]}': only bare command names or /bin, /usr/bin paths are allowed")
    return argv


def _long_flag_hits(arg: str, bad: tuple[str, ...]) -> bool:
    name = arg.split("=", 1)[0]
    return name.startswith("--") and len(name) > 2 and any(b.startswith(name) or name.startswith(b) for b in bad)


def _check_simple(argv: list[str], role: str) -> None:
    if not argv:
        return
    head = argv[0].rsplit("/", 1)[-1]
    rest = argv[1:]
    if head == "sed":  # sed's w/W/e commands write or execute, so only line-range printing is allowed
        opts = [a for a in rest if a.startswith("-")]
        args = [a for a in rest if not a.startswith("-")]
        if any(o not in ("-n", "-E", "-r") for o in opts) or not args or not _SED_PRINT.match(args[0]):
            raise Refused("only sed -n 'N,Mp' style printing is allowed")
    if head == "find" and any(a in _FIND_ACTIONS for a in rest):
        raise Refused("find with a write or exec action is refused")
    if any(_long_flag_hits(a, _WRITE_FLAGS.get(head, ())) for a in rest):
        raise Refused(f"{head} with an output or helper-program option is refused")
    if head in _WRITE_SHORT and any(re.match(rf"^-[A-Za-z]*{_WRITE_SHORT[head]}", a) for a in rest):
        raise Refused(f"{head} with an output option is refused")
    if head == "uniq" and len([a for a in rest if not a.startswith("-")]) > 1:
        raise Refused("uniq with an output file is refused")
    if head in READ_ONLY:
        return
    if head == "command" and rest[:1] in (["-v"], ["-V"]) and len(rest) > 1:  # lookup only; bare `command` runs one
        return
    if argv in EXACT_ARGV.get(role, []):
        return
    if head == "mathagents" and any(_long_flag_hits(a, _MA_WRITE_FLAGS) for a in rest):
        raise Refused("mathagents with an output option is refused")
    if argv[:2] == ["lake", "build"] and any(a.startswith("-") for a in argv[2:]):
        raise Refused("lake build takes target names only")
    if argv[:3] == ["lake", "env", "lean"] and not (argv[3:] == ["--stdin"] or
                                                    len(argv) == 4 and argv[3].endswith(".lean")
                                                    and not argv[3].startswith("-")):
        raise Refused("lake env lean takes only --stdin or one .lean file")
    for prefix in ROLE_ARGV.get(role, []):
        if argv[:len(prefix)] == prefix:
            return
    raise Refused(f"'{' '.join(argv[:3])}' is not on {role}'s read-only or D39 command list")


def _scan_lean(body: str) -> None:
    """Run mathAgents' own draft scan on Lean source about to be fed to Lean; refuse unless it is clean."""
    try:
        proc = subprocess.run(["mathagents", "run", "scan_lean_draft"], input=body, capture_output=True,
                              text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refused(f"cannot run scan_lean_draft on the Lean input ({exc})") from None
    if proc.returncode != 0:
        raise Refused("scan_lean_draft refused the Lean input: " + (proc.stdout.strip() or proc.stderr.strip()))


_DRAFT_OPEN = re.compile(r"^\s*draft\(\)\s*\{\s*cat\s+<<'([A-Za-z_][A-Za-z0-9_]*)'\s*$")
_DRAFT_PIPE = re.compile(r"^\s*draft\s*\|\s*(?:mathagents\s+run\s+scan_lean_draft|python3\s+scripts/scan_lean_draft\.py)"
                         r"(?:\s+-)?\s*&&\s*\(\s*cd\s+lean\s*&&\s*draft\s*\|\s*lake\s+env\s+lean\s+--stdin\s*\)\s*$")


def _draft_pipe_body(script: str) -> str | None:
    """The Lean draft in the agents' documented check (mathAgents D39), or None if the script is any other shape.

    The shape: ``draft() { cat <<'TAG'``, the draft, ``TAG``, ``}``, then ``draft | <scan> - && (cd lean && draft |
    lake env lean --stdin)``. The heredoc closes at the first line equal to TAG, as in the shell, so a draft line
    equal to TAG breaks the shape and the script falls through to the general analysis, which refuses it.
    """
    lines = script.strip("\n").split("\n")
    m = _DRAFT_OPEN.match(lines[0]) if lines else None
    if not m or m.group(1) not in lines[1:]:
        return None
    end = lines.index(m.group(1), 1)
    if lines[end + 1:end + 2] != ["}"] or len(lines) != end + 3 or not _DRAFT_PIPE.match(lines[end + 2]):
        return None
    return "\n".join(lines[1:end])


def check_command(command, role: str) -> None:
    """Raise Refused unless every simple command in ``command`` is allowed for ``role``."""
    if isinstance(command, list):
        argv = [str(a) for a in command]
        script = " ".join(shlex.quote(a) for a in argv)
    else:
        script = str(command)
        try:
            argv = shlex.split(script)
        except ValueError:
            argv = []
    if len(argv) >= 3 and argv[0].rsplit("/", 1)[-1] in ("zsh", "bash", "sh") and argv[1] in ("-lc", "-c"):
        script = argv[2]  # Codex wraps shell calls as [shell, -lc, script]
    if ["lake", "env", "lean"] in ROLE_ARGV.get(role, []):
        body = _draft_pipe_body(script)
        if body is not None:  # the documented check: Lean sees exactly the text the hook's own scan passed
            _scan_lean(body)
            return
    stripped, bodies = _heredocs(script)
    argvs = [_argv(s) for s in _split_simple(stripped)]
    for a in argvs:
        _check_simple(a, role)
    if any(a[:3] == ["lake", "env", "lean"] for a in argvs):
        extra = sorted({a[0] for a in argvs if a and a[0] not in LEAN_SCRIPT_ONLY})
        if extra:
            raise Refused(f"a script that runs Lean may not also run {', '.join(extra)}")
        for body in bodies:
            _scan_lean(body)


def decide(event: dict) -> str | None:
    """Return None to allow, or the refusal reason."""
    meta = _thread_meta(event.get("transcript_path", ""))
    if meta is None:
        return "cannot identify the calling thread (unreadable transcript); refused (fail-closed)"
    if meta.get("cli_version") != PINNED_CODEX:
        return (f"codex-cli {meta.get('cli_version')!r} is not the verified {PINNED_CODEX}; run "
                "scripts/codex_confine_selftest.sh and re-pin before use (fail-closed)")
    source = meta.get("thread_source")
    if source == "user":
        return None  # the root thread: the orchestrator
    if source != "subagent":
        return f"unrecognised thread_source {source!r}; refused (fail-closed)"
    role = str(meta.get("agent_role") or "").replace("-", "_")
    if not role:
        return "a subagent with no agent_role; refused (fail-closed)"
    if role not in CONFINED:
        return None  # a subagent outside the pipeline: not this hook's concern
    tool = str(event.get("tool_name", ""))
    if tool != "Bash":
        return f"{role} is read-only here; tool '{tool}' is refused"
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict):
        return f"{role}: malformed tool_input; refused (fail-closed)"
    try:
        check_command(tool_input.get("command", ""), role)
    except Refused as exc:
        return f"{role}: {exc}"
    return None


def main() -> int:
    try:
        reason = decide(json.loads(sys.stdin.read() or "{}"))
    except Exception as exc:  # noqa: BLE001 -- any failure blocks the call
        reason = f"hook error ({type(exc).__name__}); refused (fail-closed)"
    if reason is None:
        return 0
    sys.stderr.write(f"codex_confine_hook: {reason}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
