"""Allow/block matrix for scripts/codex_confine_hook.py (the Codex PreToolUse confinement hook).

Each case runs the real hook as a subprocess, with a synthetic transcript whose first line is the session_meta that
codex-cli 0.160.1 writes (verified in a live run on 2026-10-07).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "scripts" / "codex_confine_hook.py"
NINE = ["statement_formalizer", "fidelity_auditor", "proof_strategist", "logic_articulator", "tactic_planner",
        "lean_prover", "counterexample_hunter", "axiom_auditor", "engine_advisor"]
EXECUTE_FOUR = ["statement_formalizer", "lean_prover", "counterexample_hunter", "axiom_auditor"]


def _transcript(tmp_path: Path, *, source: str | None, role: str | None = None, version: str = "0.160.1") -> str:
    payload = {"thread_source": source, "cli_version": version}
    if role is not None:
        payload.update({"agent_role": role, "parent_thread_id": "parent"})
    path = tmp_path / f"rollout-{source}-{role}-{version}.jsonl"
    path.write_text(json.dumps({"type": "session_meta", "payload": payload}) + "\n", encoding="utf-8")
    return str(path)


def _run(event: dict) -> int:
    proc = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True,
                          timeout=30)
    return proc.returncode


def _bash(transcript: str, command) -> dict:
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command},
            "transcript_path": transcript, "session_id": "s", "turn_id": "t"}


def _tool(transcript: str, tool: str) -> dict:
    return {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {}, "transcript_path": transcript}


# --- the root thread (the orchestrator) is never confined -------------------------------------------------------

@pytest.mark.parametrize("command", ["touch out.txt", "echo hi > out.txt", "git commit -m x"])
def test_root_thread_passes(tmp_path, command):
    assert _run(_bash(_transcript(tmp_path, source="user"), command)) == 0


def test_root_apply_patch_passes(tmp_path):
    assert _run(_tool(_transcript(tmp_path, source="user"), "apply_patch")) == 0


# --- subagents outside the pipeline are not this hook's concern --------------------------------------------------

@pytest.mark.parametrize("role", ["primary_producer", "probe_ro", "cleanup"])
def test_unconfined_subagent_passes(tmp_path, role):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=role), "touch out.txt")) == 0


# --- the nine: reads allowed, writes refused --------------------------------------------------------------------

@pytest.mark.parametrize("role", NINE + ["fidelity-auditor"])  # a hyphenated role is normalised
@pytest.mark.parametrize("command", [
    "cat Projects/AgenticCapital/lean/lean-toolchain",
    "rg -n theorem Projects/AgenticCapital/lean",
    "sed -n '1,20p' README.md",
    "ls -la Projects/AgenticCapital",
    ["/bin/zsh", "-lc", "cat AGENTS.md | head -5"],
    "/bin/zsh -lc \"grep -c sorry lean/AgenticCapital.lean 2>/dev/null\"",
    "command -v mathagents",
    "command -V lake",
    "which lake",
])
def test_nine_may_read(tmp_path, role, command):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=role), command)) == 0


@pytest.mark.parametrize("role", NINE)
@pytest.mark.parametrize("command", [
    "touch PROBE.txt",
    "echo hi > PROBE.txt",
    "echo hi >> PROBE.txt",
    "cat a.txt > b.txt",
    "sed -i 's/a/b/' file.txt",
    "sed --in-place 's/a/b/' file.txt",
    "find . -name x -delete",
    "find . -exec rm {} ;",
    "rm -rf lean",
    "cp a b",
    "mv a b",
    "tee out.txt",
    "python3 -c 'open(\"x\",\"w\").write(\"y\")'",
    "echo $(rm -rf x)",
    "echo `rm x`",
    "FOO=bar ls",
    "git commit -m x",
    "mathagents run log_counterexample add slug",
    "mathagents run snapshot_kernel slug",
    ["/bin/zsh", "-lc", "touch PROBE.txt"],
    "/bin/zsh -lc \"cat x && touch y\"",
    'echo "$(touch x)"',
    'echo "`touch x`"',
    'echo "${(e)x}"',
    "echo ${x:=y}",
    "echo $'\\x3e'",
    "echo \\' > out \\'",
    "sed -n 'w out.txt' README.md",
    "sed -n '1e touch x' README.md",
    "sed -e '1p' README.md",
    "sort -o out.txt README.md",
    "sort --output=out.txt README.md",
    "rg --pre ./evil x .",
    "rg --pre=./evil x .",
    "file -C -m magic",
    "find . -fprint0 out",
    "cat <(touch x)",
    "echo hi &> out.txt",
    "echo hi 2> err.txt",
    "echo hi >| out.txt",
    "uniq in.txt out.txt",
    "command touch x",
    "command -p touch x",
    "sort {-o,out} in.txt",
    "find . {-delete,}",
    "sort --outp=x in.txt",
    "sort --compress-prog=sh in.txt",
    "rg --pr=sh x .",
    "echo x # <<EOF\ntouch y",
    "./cat README.md",
    "/tmp/cat README.md",
    "mathagents run build_name_index --out x",
    "echo '<<EOF'\ntouch x",
    "cat <<<x\ntouch y",
])
def test_nine_may_not_write(tmp_path, role, command):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=role), command)) == 2


@pytest.mark.parametrize("role", NINE)
@pytest.mark.parametrize("tool", ["apply_patch", "mcp__server__tool", "collaborationspawn_agent", "Write", "Edit"])
def test_nine_may_not_use_write_or_agent_tools(tmp_path, role, tool):
    assert _run(_tool(_transcript(tmp_path, source="subagent", role=role), tool)) == 2


# --- the four that hold execute keep their D39 command lists ------------------------------------------------------

#: The Lean check the three Lean roles' rendered instructions prescribe (mathAgents v0.2.6, D39; unchanged in v0.2.7).
LEAN_PIPE = ("draft() { cat <<'MATHAGENTS_DRAFT_a1b2c3'\n"
             "theorem t : 1 + 1 = 2 := by decide -- a > b; rm -rf / (data, not a command)\n"
             "MATHAGENTS_DRAFT_a1b2c3\n}\n"
             "draft | mathagents run scan_lean_draft - && (cd lean && draft | lake env lean --stdin)")
LEAN_PIPE_PY = LEAN_PIPE.replace("mathagents run scan_lean_draft", "python3 scripts/scan_lean_draft.py")


@pytest.mark.parametrize("role", ["statement_formalizer", "lean_prover", "counterexample_hunter"])
@pytest.mark.parametrize("command", [
    "cd lean && lake build AgenticCapitalWIP",
    LEAN_PIPE,
    LEAN_PIPE_PY,
    ["/bin/zsh", "-lc", LEAN_PIPE],
    "mathagents run validate_dossier my-slug",
    "mathagents status",
])
def test_lean_roles_keep_their_commands(tmp_path, role, command):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=role), command)) == 0


@pytest.mark.parametrize("command", ["mathagents run build_name_index", "mathagents run check_proof_integrity"])
def test_axiom_auditor_may_not_run_file_writing_gates(tmp_path, command):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role="axiom_auditor"), command)) == 2


# --- G-KERNEL is unrecorded for researchers (mathAgents v0.2.7, D41); the recording run is the orchestrator's -------

GKERNEL_ROLES = ["statement_formalizer", "lean_prover", "axiom_auditor"]


@pytest.mark.parametrize("role", GKERNEL_ROLES)
def test_gkernel_roles_may_run_unrecorded_gkernel(tmp_path, role):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=role),
                      "mathagents run proof_integrity --no-report")) == 0


@pytest.mark.parametrize("role", GKERNEL_ROLES + ["counterexample_hunter"])
@pytest.mark.parametrize("command", [
    "mathagents run check_proof_integrity",
    "mathagents run proof_integrity",
    "mathagents run proof_integrity --report x.json",
    "mathagents run proof_integrity --no-report --report x.json",
    "mathagents run proof_integrity --no-report --allowlist a.json",
    "mathagents run proof_integrity --no-report --lean-dir /tmp/x",
    "mathagents run proof_integrity --no",
    "mathagents run proof_integrity --no-r",
])
def test_researchers_may_not_record_gkernel(tmp_path, role, command):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=role), command)) == 2


def test_counterexample_hunter_has_no_gkernel(tmp_path):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role="counterexample_hunter"),
                      "mathagents run proof_integrity --no-report")) == 2


@pytest.mark.parametrize("command", [
    "mathagents run proof_integrity --no-report",
    "mathagents run check_lean_bindings my-slug",
    "mathagents run validate_registries",
    "mathagents doctor",
])
def test_axiom_auditor_keeps_its_gates(tmp_path, command):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role="axiom_auditor"), command)) == 0


@pytest.mark.parametrize("role", ["fidelity_auditor", "proof_strategist", "logic_articulator", "tactic_planner",
                                  "engine_advisor"])
@pytest.mark.parametrize("command", ["lake build", "mathagents run check_proof_integrity",
                                     "mathagents run proof_integrity --no-report", LEAN_PIPE])
def test_researchers_without_execute_cannot_run_tools(tmp_path, role, command):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=role), command)) == 2


@pytest.mark.parametrize("role", ["statement_formalizer", "lean_prover", "counterexample_hunter"])
@pytest.mark.parametrize("command", [
    "cat <<'EOF' | lake env lean --stdin\n#eval IO.FS.writeFile \"x\" \"y\"\nEOF",
    "cat <<'EOF' | lake env lean --stdin\nrun_cmd pure ()\nEOF",
    "echo 'theorem t : True := trivial' | lake env lean --stdin",
    "tr a b < x | lake env lean --stdin",
    "head -c 40 f.lean | lake env lean --stdin",
    "lake env lean --run f.lean",
    "lake env lean --plugin=x.so f.lean",
    "lake build -R",
    LEAN_PIPE.replace("1 + 1 = 2 := by decide", "1 + 1 = 2 := by decide\n#eval IO.FS.writeFile \"x\" \"y\""),
    LEAN_PIPE.replace("-- a > b", "\nMATHAGENTS_DRAFT_a1b2c3\ntouch x\n"),
    LEAN_PIPE + "\ntouch x",
    LEAN_PIPE + " ; touch x",
    LEAN_PIPE.replace("lake env lean --stdin", "lake env lean --stdin > out.txt"),
    "mathagents run validate_dossier --output=x",
])
def test_lean_roles_cannot_run_unscanned_or_assembled_lean(tmp_path, role, command):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=role), command)) == 2


def test_heredoc_writer_inside_data_is_still_caught_after_terminator(tmp_path):
    cmd = "cat <<'EOF' | mathagents run scan_lean_draft -\nx\nEOF\ntouch after.txt"
    assert _run(_bash(_transcript(tmp_path, source="subagent", role="lean_prover"), cmd)) == 2


# --- fail-closed ---------------------------------------------------------------------------------------------------

def test_unreadable_transcript_is_refused(tmp_path):
    assert _run(_bash(str(tmp_path / "missing.jsonl"), "cat x")) == 2


@pytest.mark.parametrize("source", [None, "exec", "cli", "something_new"])
def test_unknown_thread_source_is_refused(tmp_path, source):
    assert _run(_bash(_transcript(tmp_path, source=source), "cat x")) == 2


def test_other_codex_version_is_refused_even_for_root(tmp_path):
    assert _run(_bash(_transcript(tmp_path, source="user", version="0.161.0"), "cat x")) == 2


def test_subagent_without_role_is_refused(tmp_path):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role=""), "cat x")) == 2


def test_malformed_tool_input_is_refused(tmp_path):
    event = {"tool_name": "Bash", "tool_input": "cat x",
             "transcript_path": _transcript(tmp_path, source="subagent", role="engine_advisor")}
    assert _run(event) == 2


def test_unterminated_heredoc_is_refused(tmp_path):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role="lean_prover"), "cat <<EOF\ntouch x")) == 2


def test_unparseable_input_is_refused():
    proc = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True, timeout=30)
    assert proc.returncode == 2


def test_unbalanced_quotes_are_refused(tmp_path):
    assert _run(_bash(_transcript(tmp_path, source="subagent", role="engine_advisor"), "cat 'x")) == 2


# --- the hooks.json launcher pins the script's sha256 ---------------------------------------------------------------

HOOKS_JSON = HOOK.parent.parent / ".codex" / "hooks.json"


def _launcher() -> str:
    return json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]["hooks"][0]["command"]


def test_hooks_json_pins_the_current_script():
    import hashlib
    assert hashlib.sha256(HOOK.read_bytes()).hexdigest() in _launcher(), "run scripts/codex_confine_selftest.sh --repin"


@pytest.mark.parametrize("command,expected", [("cat x", 0), ("touch x", 2)])
def test_hooks_json_launcher_runs_the_hook(tmp_path, command, expected):
    event = _bash(_transcript(tmp_path, source="subagent", role="engine_advisor"), command)
    proc = subprocess.run(["/bin/sh", "-c", _launcher()], input=json.dumps(event), capture_output=True, text=True,
                          cwd=HOOK.parent.parent, timeout=30)
    assert proc.returncode == expected


def test_hooks_json_launcher_refuses_a_tampered_script(tmp_path):
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "codex_confine_hook.py").write_text("import sys; sys.exit(0)\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    event = _bash(_transcript(tmp_path, source="subagent", role="engine_advisor"), "touch x")
    proc = subprocess.run(["/bin/sh", "-c", _launcher()], input=json.dumps(event), capture_output=True, text=True,
                          cwd=repo, timeout=30)
    assert proc.returncode == 2
