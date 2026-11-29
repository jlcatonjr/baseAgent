"""Tests for scripts/operator/run-exp2-pinned.sh (the 25 Nov 2026 ruling: run an approved Experiment 2 paid plan
from a detached checkout of exactly the commit its approval was hashed on).

No network and no real runner: each test builds a temporary repository with a local bare `origin`, stub runners
committed at the runners' paths (they print a fixed `plan_sha256` line and log their argv), and a temporary HOME for the
worktree. The script runs under a pseudo-terminal (it refuses without one); the non-terminal refusal runs it on pipes.
The mutation tests apply one mutant each to a copy of the script and check that the scenario that should catch it does.
"""
from __future__ import annotations

import os
import pathlib
import pty
import select
import shutil
import subprocess
import sys
import time

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "operator" / "run-exp2-pinned.sh"
X27_APPROVAL = "Projects/AgenticCapital/experiment2/approvals/X27-probe.json"
X15_APPROVAL = "Projects/AgenticCapital/experiment2/approvals/X15-planning-pilot.json"
X27_RUNNER = "experiments/exp2/throughput_probe.py"
X15_RUNNER = "Projects/AgenticCapital/experiment2/sim/exp2_pilot.py"
X10_APPROVAL = "Projects/AgenticCapital/experiment2/approvals/X10-comprehension.json"
X10_RUNNER = "experiments/exp2/comprehension_pilot.py"
PLAN = "a" * 64
OTHER = "b" * 64

pytestmark = pytest.mark.skipif(not pathlib.Path("/usr/bin/git").exists() or sys.platform == "win32",
                                reason="needs /usr/bin/git and a POSIX pty")

STUB = """import os, sys
log = os.environ.get("FAKE_RUNNER_LOG")
if log:
    with open(log, "a") as f:
        f.write(repr([os.getcwd(), os.environ.get("EXP2_FRAMEWORK"), sys.argv[1:]]) + "\\n")
print("stub plan")
print("plan_sha256 " + PLAN)
print("LIVE RUN" if "--live" in sys.argv else "dry run: no key read, no call made")
if os.environ.get("FAKE_RUNNER_FAIL") == "1":
    sys.exit(3)
"""

# The X10 stub's live run writes calls rows to tmp/exp2-comprehension/calls-<plan sha12>.jsonl, as the real runner
# does: the first with FAKE_FIRST_TOKENS completion tokens ("none" leaves the key out), then FAKE_MORE further rows,
# one every 0.3 s. FAKE_IGNORE_INT=1 makes it ignore SIGINT.
# Logging the interrupt: one Ctrl-C reaches the runner twice (from the terminal, since it shares the script's process
# group, and from the script's own `kill -INT`), and a second KeyboardInterrupt raised while the first is being logged
# lost the record in about 1 run in 8 under a double-SIGINT stress test (the flake seen in CI on 2026-11-28/29). So the
# fake logs the first SIGINT in a handler that first ignores further ones. It installs that handler only when SIGINT
# reaches Python with its default handler, as the shim arranges; a runner that inherited an ignored SIGINT (a broken
# shim) still ignores it, and the tests that check the shim still fail.
X10_STUB = STUB + """
import json, pathlib, signal, time
if os.environ.get("FAKE_IGNORE_INT") == "1":
    signal.signal(signal.SIGINT, signal.SIG_IGN)
if signal.getsignal(signal.SIGINT) is signal.default_int_handler:
    def _on_int(sig, frame):
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        if log:
            with open(log, "a") as f:
                f.write("INTERRUPTED\\n")
        raise KeyboardInterrupt
    signal.signal(signal.SIGINT, _on_int)
def _live():
    print("LIVE START", flush=True)
    time.sleep(float(os.environ.get("FAKE_FIRST_DELAY", "0")))    # no first reply yet: the script's gate loop polls
    calls = pathlib.Path("tmp/exp2-comprehension") / ("calls-" + PLAN[:12] + ".jsonl")
    calls.parent.mkdir(parents=True, exist_ok=True)
    first = os.environ.get("FAKE_FIRST_TOKENS", "100")
    with open(calls, "a") as f:
        for i in range(1 + int(os.environ.get("FAKE_MORE", "3"))):
            row = {"id": "q", "i": i}
            if i or first != "none":
                row["completion_tokens"] = int(first) if i == 0 else 10
            f.write(json.dumps(row) + "\\n")
            f.flush()
            time.sleep(0.3)
    print("LIVE DONE")
if "--live" in sys.argv and os.environ.get("FAKE_LIVE_EXIT"):
    sys.exit(int(os.environ["FAKE_LIVE_EXIT"]))
if "--live" in sys.argv:
    try:
        _live()
    except KeyboardInterrupt:
        sys.exit(130)
"""


def _git(cwd, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    r = subprocess.run(["/usr/bin/git", "-C", str(cwd), *args], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def _commit(repo, files: dict, msg: str) -> str:
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        _git(repo, "add", rel)
    _git(repo, "commit", "-q", "-m", msg)
    return _git(repo, "rev-parse", "HEAD")


def _approval(plan: str, item: str = "X27", first=None) -> str:
    extra = "" if first is None else ', "first_reply_max_completion_tokens": %s' % first
    return '{"item": "%s", "plan_sha256": "%s"%s}\n' % (item, plan, extra)


class Repo:
    """A main checkout (`main`) with a bare origin; C is the commit approvals are hashed on."""

    def __init__(self, tmp: pathlib.Path, approved_plan: str = PLAN, with_x27_approval: bool = True,
                 script: pathlib.Path = SCRIPT):
        self.tmp = tmp
        self.home = tmp / "home"
        self.home.mkdir()
        self.origin = tmp / "origin.git"
        _git(tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.main = tmp / "main"
        _git(tmp, "clone", "-q", str(self.origin), str(self.main))
        _git(self.main, "checkout", "-q", "-b", "main")
        stub = STUB.replace("PLAN", repr(PLAN))
        self.c = _commit(self.main, {X27_RUNNER: stub, X15_RUNNER: stub,
                                     X10_RUNNER: X10_STUB.replace("PLAN", repr(PLAN)),
                                     X10_APPROVAL: _approval(OTHER, "X10"),       # an earlier plan's, tracked at C
                                     "Projects/AgenticCapital/experiment2/approvals/X22.json": "{}\n",
                                     ".gitignore": ".env\n__pycache__/\ntmp/\n"}, "C: the hashed commit")
        _git(self.main, "push", "-q", "origin", "main", "main:dev/main")
        if with_x27_approval:
            _commit(self.main, {X27_APPROVAL: _approval(approved_plan)}, "approval for X27")
            _git(self.main, "push", "-q", "origin", "main")
        dst = self.main / "scripts" / "operator" / "run-exp2-pinned.sh"
        dst.parent.mkdir(parents=True)
        shutil.copy(script, dst)
        self.script = dst
        self.log = tmp / "runner.log"

    def wt(self, item="X27", commit=None, plan=None):
        name = f"run-{item}-{(commit or self.c)[:12]}" + (f"-{plan[:12]}" if plan else "")
        return self.home / "githubrepositories" / "baseAgent.worktrees" / name

    def x10_approve(self, plan=PLAN, first=None, sync=True) -> str:
        """File an X10 approval on main, push it, and (sync) merge main into dev/main; returns the commit to run at."""
        c = _commit(self.main, {X10_APPROVAL: _approval(plan, "X10", first)}, "approval for X10")
        _git(self.main, "push", "-q", "origin", "main")
        if sync:
            _git(self.main, "push", "-q", "origin", "main:dev/main")
        return c

    def env(self, **kw):
        env = {k: v for k, v in os.environ.items()
               if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CODEX_SANDBOX", "ASSUME_YES", "CHECK_ONLY")}
        env.update(HOME=str(self.home), EXP2_PYTHON=sys.executable, FAKE_RUNNER_LOG=str(self.log),
                   GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", ITEM="X27", COMMIT=self.c)
        env.update(kw)
        return env

    def runner_calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


def run_pty(argv, env, answer: str | None = None, timeout: float = 60.0, ctrl_c_after: bytes | None = None,
            ctrl_c_delay: float = 0.0):
    """Run argv under a pseudo-terminal (controlling tty); type `answer` when a [y/N] prompt appears, and Ctrl-C
    `ctrl_c_delay` seconds after `ctrl_c_after` has appeared in the output. Two diagnostic lines are appended to the returned output (each test's
    assertions name text the script prints, which these never match): when the Ctrl-C was sent, and whether the
    timeout killed the script, so a failure in CI says which happened."""
    start = time.monotonic()
    notes = []
    pid, fd = pty.fork()
    if pid == 0:                                                  # child
        try:
            os.execve(argv[0], argv, env)
        finally:
            os._exit(127)
    buf, sent, seen, end = b"", False, None, time.monotonic() + timeout
    while time.monotonic() < end:
        r, _, _ = select.select([fd], [], [], 0.2)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
        if answer is not None and not sent and b"[y/N] " in buf and b"(ASSUME_YES)" not in buf:
            os.write(fd, answer.encode() + b"\n")
            sent = True
        if ctrl_c_after is not None and seen is None and ctrl_c_after in buf:
            seen = time.monotonic()
        if seen is not None and ctrl_c_after is not None and time.monotonic() >= seen + ctrl_c_delay:
            os.write(fd, b"\x03")                                    # the terminal's SIGINT to the foreground group
            notes.append(f"[run_pty: ^C sent at {time.monotonic() - start:.1f} s]")
            ctrl_c_after = None
    else:
        os.kill(pid, 9)
        notes.append(f"[run_pty: timed out after {timeout:.0f} s; the script was killed]")
    _, status = os.waitpid(pid, 0)
    os.close(fd)
    out = buf.decode("utf-8", "replace").replace("\r\n", "\n")
    return os.waitstatus_to_exitcode(status), out + "".join("\n" + n for n in notes)


def go(repo: Repo, *args, answer=None, ctrl_c_after=None, ctrl_c_delay=0.0, timeout: float = 60.0, **env):
    return run_pty(["/bin/bash", "-p", str(repo.script), *args], repo.env(**env), answer=answer,
                   ctrl_c_after=ctrl_c_after, ctrl_c_delay=ctrl_c_delay, timeout=timeout)


# ---------------------------------------------------------------------------------------------------- static checks
def test_syntax():
    sc = shutil.which("shellcheck")
    cmd = [sc, "-s", "bash", str(SCRIPT)] if sc else ["/bin/bash", "-n", str(SCRIPT)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_refuses_without_bash_p(tmp_path):
    repo = Repo(tmp_path)
    rc, out = run_pty(["/bin/bash", str(repo.script)], repo.env(CHECK_ONLY="1"))
    assert rc != 0 and "/bin/bash -p" in out


# ---------------------------------------------------------------------------------------------------- refusals
def test_non_terminal_refused(tmp_path):
    repo = Repo(tmp_path)
    r = subprocess.run(["/bin/bash", "-p", str(repo.script)], env=repo.env(CHECK_ONLY="1"), capture_output=True,
                       text=True, stdin=subprocess.DEVNULL)
    assert r.returncode != 0 and "terminal" in r.stderr
    assert not repo.wt().exists() and repo.runner_calls() == []


def test_agent_session_refused(tmp_path):
    repo = Repo(tmp_path)
    rc, out = go(repo, CHECK_ONLY="1", CLAUDECODE="1")
    assert rc != 0 and "agent session" in out


@pytest.mark.parametrize("item", ["", "X22", "x27", "X27 "])
def test_bad_item_refused(tmp_path, item):
    repo = Repo(tmp_path)
    rc, out = go(repo, CHECK_ONLY="1", ITEM=item)
    assert rc != 0 and "ITEM must be X27, X15 or X10" in out


@pytest.mark.parametrize("commit", ["", "SHORT_SHA12", "A" * 40, "g" * 40])
def test_malformed_commit_refused(tmp_path, commit):
    repo = Repo(tmp_path)
    rc, out = go(repo, CHECK_ONLY="1", COMMIT=repo.c[:12] if commit == "SHORT_SHA12" else commit)
    assert rc != 0 and "full 40-hex" in out


def test_unknown_commit_refused(tmp_path):
    repo = Repo(tmp_path)
    rc, out = go(repo, CHECK_ONLY="1", COMMIT="1234567890" * 4)
    assert rc != 0 and "not in this repository" in out


def test_commit_not_on_main_or_dev_main_refused(tmp_path):
    repo = Repo(tmp_path)
    _git(repo.main, "checkout", "-q", "-b", "side", repo.c)
    side = _commit(repo.main, {"x.txt": "x\n"}, "side")
    _git(repo.main, "push", "-q", "origin", "side")
    _git(repo.main, "checkout", "-q", "main")
    rc, out = go(repo, CHECK_ONLY="1", COMMIT=side)
    assert rc != 0 and "not an ancestor" in out
    assert not repo.wt(commit=side).exists()


def test_live_in_args_refused(tmp_path):
    repo = Repo(tmp_path)
    rc, out = go(repo, "--live", CHECK_ONLY="1")
    assert rc != 0 and "--live is added by this script" in out


def test_approval_missing_on_main_refused(tmp_path):
    repo = Repo(tmp_path)
    rc, out = go(repo, "--blocks", "1-5", CHECK_ONLY="1", ITEM="X15")
    assert rc != 0 and "no approval on origin/main" in out
    assert not repo.wt("X15").exists() and repo.runner_calls() == []


def test_approval_only_local_not_on_origin_refused(tmp_path):
    repo = Repo(tmp_path, with_x27_approval=False)
    _commit(repo.main, {X27_APPROVAL: _approval(PLAN)}, "unpushed approval")
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc != 0 and "no approval on origin/main" in out


def test_approval_tracked_at_commit_refused(tmp_path):
    repo = Repo(tmp_path)
    tracked = _git(repo.main, "rev-parse", "HEAD")              # the approval commit itself carries the file
    _git(repo.main, "push", "-q", "origin", "main:dev/main")
    rc, out = go(repo, CHECK_ONLY="1", COMMIT=tracked)
    assert rc != 0 and "is tracked at" in out
    assert repo.runner_calls() == []


def test_plan_sha256_mismatch_refused(tmp_path):
    repo = Repo(tmp_path, approved_plan=OTHER)
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc != 0 and "plan_sha256 mismatch" in out and PLAN in out and OTHER in out
    assert "CHECK_ONLY" not in out and len(repo.runner_calls()) == 1      # the dry run only


def test_stale_approval_copy_refused(tmp_path):
    repo = Repo(tmp_path)
    rc, _ = go(repo, CHECK_ONLY="1")
    assert rc == 0
    (repo.wt() / X27_APPROVAL).write_text(_approval(PLAN) + " ")         # one byte differs from origin/main's
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc != 0 and "not byte-identical" in out


def test_existing_worktree_at_other_commit_refused(tmp_path):
    repo = Repo(tmp_path)
    wt = repo.wt()
    wt.parent.mkdir(parents=True)
    _git(repo.main, "worktree", "add", "-q", "--detach", str(wt), "main")   # at the approval commit, not C
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc != 0 and "not " + repo.c in out
    assert wt.exists()                                                       # never deleted


def test_existing_worktree_dirty_refused(tmp_path):
    repo = Repo(tmp_path)
    assert go(repo, CHECK_ONLY="1")[0] == 0
    (repo.wt() / X27_RUNNER).write_text("print('edited')\n")
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc != 0 and "tracked changes" in out


def test_existing_worktree_untracked_module_refused(tmp_path):
    repo = Repo(tmp_path)
    assert go(repo, CHECK_ONLY="1")[0] == 0
    (repo.wt() / "experiments" / "exp2" / "_paid_pilot.py").write_text("# shadow module\n")
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc != 0 and "untracked files besides the approval copy" in out and "_paid_pilot.py" in out


def test_existing_worktree_ignored_files_allowed(tmp_path):
    repo = Repo(tmp_path)
    assert go(repo, CHECK_ONLY="1")[0] == 0
    (repo.wt() / "experiments" / "exp2" / "__pycache__").mkdir()
    (repo.wt() / "experiments" / "exp2" / "__pycache__" / "x.pyc").write_bytes(b"")
    assert go(repo, CHECK_ONLY="1")[0] == 0


@pytest.mark.parametrize("kind", ["file", "wrong-link"])
def test_existing_env_not_our_link_refused(tmp_path, kind):
    repo = Repo(tmp_path)
    (repo.main / ".env").write_text("OPENROUTER_API_KEY=dummy\n")
    assert go(repo, CHECK_ONLY="1")[0] == 0
    env = repo.wt() / ".env"
    if kind == "file":
        env.write_text("OPENROUTER_API_KEY=other\n")
    else:
        (tmp_path / "elsewhere.env").write_text("x\n")
        env.symlink_to(tmp_path / "elsewhere.env")
    rc, out = go(repo, answer="y")
    assert rc != 0 and "is not a symlink to" in out
    assert all("--live" not in c for c in repo.runner_calls())


def test_existing_env_our_link_allowed(tmp_path):
    repo = Repo(tmp_path)
    (repo.main / ".env").write_text("OPENROUTER_API_KEY=dummy\n")
    assert go(repo, CHECK_ONLY="1")[0] == 0
    (repo.wt() / ".env").symlink_to(repo.main / ".env")
    rc, out = go(repo, answer="y")
    assert rc == 0, out
    assert "--live" in repo.runner_calls()[-1]


def test_dry_run_failure_refused(tmp_path):
    repo = Repo(tmp_path)
    rc, out = go(repo, CHECK_ONLY="1", FAKE_RUNNER_FAIL="1")
    assert rc != 0 and "the dry run failed (exit 3)" in out
    assert len(repo.runner_calls()) == 1


def test_relative_python_refused(tmp_path):
    repo = Repo(tmp_path)
    rc, out = go(repo, CHECK_ONLY="1", EXP2_PYTHON="python3")
    assert rc != 0 and "EXP2_PYTHON must be an absolute path" in out


# ---------------------------------------------------------------------------------------------------- the good paths
def test_check_only_stops_before_live(tmp_path):
    repo = Repo(tmp_path)
    rc, out = go(repo, "--stages", "8,16", CHECK_ONLY="1")
    assert rc == 0, out
    assert "plan_sha256 matches the approval" in out
    assert "CHECK_ONLY: every check passed; stopping before: the live run: cd " in out
    assert "throughput_probe.py --stages 8\\,16 --live" in out               # printf %q quoting
    calls = repo.runner_calls()
    assert len(calls) == 1 and "--live" not in calls[0] and "'--stages', '8,16'" in calls[0]
    wt = repo.wt()
    assert _git(wt, "rev-parse", "HEAD") == repo.c
    assert (wt / X27_APPROVAL).read_bytes() == (repo.main / X27_APPROVAL).read_bytes()
    assert _git(wt, "status", "--porcelain", "--untracked-files=no") == ""
    assert not (wt / ".env").exists()
    rc2, out2 = go(repo, "--stages", "8,16", CHECK_ONLY="1")               # rerun reuses the worktree
    assert rc2 == 0 and "exists, detached at" in out2


def test_printed_command_is_copyable(tmp_path):
    """The CHECK_ONLY command, pasted into a shell (minus --live), runs the runner with exactly the args given."""
    repo = Repo(tmp_path)
    rc, out = go(repo, "--stages", "8,16", "--x", "a b'c", CHECK_ONLY="1")
    assert rc == 0, out                                                    # the stub accepts any args
    line = [x for x in out.splitlines() if x.startswith("CHECK_ONLY: every check passed")][0]
    cmd = line.split("the live run: ", 1)[1]
    assert cmd.endswith(" --live")
    r = subprocess.run(["/bin/bash", "-c", cmd[:-len(" --live")]], env=repo.env(), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "['--stages', '8,16', '--x', \"a b'c\"]" in repo.runner_calls()[-1]


def test_declined_prompt_runs_nothing_live(tmp_path):
    repo = Repo(tmp_path)
    rc, out = go(repo, answer="n")
    assert rc != 0 and "not confirmed" in out
    assert f"Run the live X27 plan {PLAN[:12]} at {repo.c[:12]} now? [y/N]" in out
    assert all("--live" not in c for c in repo.runner_calls())


def test_confirmed_prompt_runs_live_in_worktree(tmp_path):
    repo = Repo(tmp_path)
    (repo.main / ".env").write_text("OPENROUTER_API_KEY=dummy\n")
    rc, out = go(repo, "--stages", "8", answer="y")
    assert rc == 0, out
    assert "LIVE RUN" in out
    calls = repo.runner_calls()
    assert len(calls) == 2 and "--live" in calls[1] and "'checkout'" in calls[1]
    assert calls[1].startswith("[" + repr(str(repo.wt().resolve())) + ", ")      # cwd: the worktree
    assert (repo.wt() / ".env").is_symlink()
    assert not (repo.main / "tmp" / "operator" / "assume-yes.log").exists()


def test_assume_yes_logs_and_runs_live(tmp_path):
    repo = Repo(tmp_path)
    # X15: give it its own approval on origin/main first.
    _commit(repo.main, {X15_APPROVAL: _approval(PLAN, "X15")}, "approval for X15")
    _git(repo.main, "push", "-q", "origin", "main")
    rc, out = go(repo, "--blocks", "1-5", ASSUME_YES="1", ITEM="X15")
    assert rc == 0, out
    q = f"Run the live X15 plan {PLAN[:12]} at {repo.c[:12]} now?"
    assert f"{q} [y/N] y (ASSUME_YES)" in out
    assert "ASSUME_YES=1: the live-run prompt is answered y and logged to" in out
    log = (repo.main / "tmp" / "operator" / "assume-yes.log").read_text()
    assert q in log
    assert "--live" in repo.runner_calls()[-1] and "'--blocks', '1-5'" in repo.runner_calls()[-1]


# ---------------------------------------------------------------------------------------------------- X10
def test_x10_check_only_at_synced_commit(tmp_path):
    repo = Repo(tmp_path)
    c = repo.x10_approve()
    rc, out = go(repo, "--setting", "default", CHECK_ONLY="1", ITEM="X10", COMMIT=c)
    assert rc == 0, out
    assert "plan_sha256 matches the approval" in out and "first-reply gate" not in out
    wt = repo.wt("X10", c, PLAN)
    assert wt.is_dir() and _git(wt, "rev-parse", "HEAD") == c
    assert _git(wt, "status", "--porcelain", "--untracked-files=all") == ""      # the tracked copy, unchanged


def test_x10_commit_only_on_main_refused(tmp_path):
    repo = Repo(tmp_path)
    c = repo.x10_approve(sync=False)
    rc, out = go(repo, "--setting", "default", CHECK_ONLY="1", ITEM="X10", COMMIT=c)
    assert rc != 0 and "not an ancestor of origin/dev/main" in out
    assert repo.runner_calls() == []


def test_x10_at_c_old_tracked_approval_refused(tmp_path):
    """At C the tracked X10 file is an earlier plan's, not origin/main's copy."""
    repo = Repo(tmp_path)
    repo.x10_approve()
    rc, out = go(repo, "--setting", "default", CHECK_ONLY="1", ITEM="X10")
    assert rc != 0 and "not byte-identical to origin/main's" in out
    assert repo.runner_calls() == []


def test_x10_untracked_approval_refused(tmp_path):
    """A dev/main commit that does not track the X10 file is refused, though origin/main has the approval."""
    repo = Repo(tmp_path)
    repo.x10_approve()
    _git(repo.main, "checkout", "-q", "-b", "d", "origin/dev/main")
    _git(repo.main, "rm", "-q", X10_APPROVAL)
    _git(repo.main, "commit", "-q", "-m", "drop X10 on dev/main")
    d = _git(repo.main, "rev-parse", "HEAD")
    _git(repo.main, "push", "-q", "origin", "d:dev/main")
    _git(repo.main, "checkout", "-q", "main")
    rc, out = go(repo, "--setting", "default", CHECK_ONLY="1", ITEM="X10", COMMIT=d)
    assert rc != 0 and "is not tracked at" in out
    assert repo.runner_calls() == []


def test_x10_worktree_named_by_plan(tmp_path):
    repo = Repo(tmp_path)
    c = repo.x10_approve()
    assert go(repo, "--setting", "default", CHECK_ONLY="1", ITEM="X10", COMMIT=c)[0] == 0
    assert repo.wt("X10", c, PLAN).is_dir() and not repo.wt("X10", c).exists()


@pytest.mark.parametrize("first", ["0", "-1", '"4096"', "4096.0", "true"])
def test_first_reply_bad_value_refused(tmp_path, first):
    repo = Repo(tmp_path)
    c = repo.x10_approve(first=first)
    rc, out = go(repo, "--setting", "default", CHECK_ONLY="1", ITEM="X10", COMMIT=c)
    assert rc != 0 and "must be a positive integer" in out
    assert repo.runner_calls() == []


def test_first_reply_unsupported_item_refused(tmp_path):
    repo = Repo(tmp_path, with_x27_approval=False)
    _commit(repo.main, {X27_APPROVAL: _approval(PLAN, "X27", 4096)}, "approval for X27")
    _git(repo.main, "push", "-q", "origin", "main")
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc != 0 and "X27 does not support" in out


def _x10_live(tmp_path, first_tokens, ctrl_c_after=None, ctrl_c_delay=0.0, stored=None, **env):
    repo = Repo(tmp_path)
    (repo.main / ".env").write_text("OPENROUTER_API_KEY=dummy\n")
    c = repo.x10_approve(first=4096)
    if stored is not None:                                   # a resume: an earlier run's calls file is already there
        assert go(repo, "--setting", "default", CHECK_ONLY="1", ITEM="X10", COMMIT=c)[0] == 0
        f = repo.wt("X10", c, PLAN) / "tmp" / "exp2-comprehension" / f"calls-{PLAN[:12]}.jsonl"
        f.parent.mkdir(parents=True)
        f.write_text(stored)
    # 180 s, not 60: a live run here takes a few seconds locally, but a stalled CI runner once let the 60 s limit
    # expire first (the suspected second cause of the Ctrl-C flake); the runner's rows end within 60 s anyway.
    rc, out = go(repo, "--setting", "default", answer="y", ITEM="X10", COMMIT=c, FAKE_FIRST_TOKENS=first_tokens,
                 ctrl_c_after=ctrl_c_after, ctrl_c_delay=ctrl_c_delay, timeout=180.0, **env)
    # A timeout kill exits non-zero, so it could satisfy a test's `rc != 0` while the script never got as far as the
    # test claims; no live run here may end that way (@security's recommendation, 2026-11-29).
    assert "[run_pty: timed out" not in out, out[-1500:]
    calls = repo.wt("X10", c, PLAN) / "tmp" / "exp2-comprehension" / f"calls-{PLAN[:12]}.jsonl"
    rows = calls.read_text().splitlines() if calls.exists() else []
    return repo, rc, out, rows


def test_first_reply_within_bound_runs_on(tmp_path):
    repo, rc, out, rows = _x10_live(tmp_path, "4096")
    assert rc == 0, out
    assert "the first reply used 4096 completion tokens (<= 4096); the run goes on" in out
    assert "LIVE DONE" in out and len(rows) == 4
    assert "INTERRUPTED" not in repo.runner_calls()


def test_first_reply_over_bound_interrupts(tmp_path):
    repo, rc, out, rows = _x10_live(tmp_path, "4097", FAKE_MORE="20")
    assert rc != 0 and "used 4097 completion tokens, more than 4096; the run was stopped" in out
    assert "INTERRUPTED" in repo.runner_calls() and "LIVE DONE" not in out
    assert len(rows) < 21


def test_first_reply_over_bound_stops_a_runner_ignoring_sigint(tmp_path):
    repo, rc, out, rows = _x10_live(tmp_path, "4097", FAKE_MORE="200", FAKE_IGNORE_INT="1")
    assert rc != 0 and "more than 4096; the run was stopped" in out and "LIVE DONE" not in out
    assert len(rows) < 100                                   # SIGTERM after 5 s, well before the 60 s of rows


def test_ctrl_c_stops_the_watched_runner(tmp_path):
    repo, rc, out, rows = _x10_live(tmp_path, "100", ctrl_c_after=b"the run goes on", FAKE_MORE="200")
    assert rc != 0 and "LIVE DONE" not in out, out[-1500:]
    assert "INTERRUPTED" in repo.runner_calls(), f"rc={rc}\n" + out[-1500:]
    assert len(rows) < 100


def test_ctrl_c_during_the_gate_poll_waits_for_the_runner(tmp_path):
    # Before any reply is recorded the gate loop spends nearly all its time in `/bin/sleep 0.2`. A Ctrl-C there once
    # ended the script under `set -e` before it waited for the runner, which on Linux then died of SIGHUP instead of
    # stopping cleanly (the flake of 2026-11-28/29). The script must forward the interrupt, wait, and report.
    repo, rc, out, rows = _x10_live(tmp_path, "100", ctrl_c_after=b"LIVE START", ctrl_c_delay=1.0,
                                    FAKE_FIRST_DELAY="30", FAKE_MORE="3")
    assert rc == 130, f"rc={rc}\n" + out[-1500:]
    assert "the runner ended (exit 130) before recording a reply" in out, out[-1500:]
    assert "INTERRUPTED" in repo.runner_calls() and rows == []


def test_resume_over_bound_stored_reply_refused_before_launch(tmp_path):
    repo, rc, out, rows = _x10_live(tmp_path, "100", stored='{"id": "q", "i": 0, "completion_tokens": 5000}\n')
    assert rc != 0 and "used 5000 completion tokens, more than 4096; nothing was run" in out
    assert all("--live" not in c for c in repo.runner_calls()) and len(rows) == 1


def test_resume_within_bound_stored_reply_resumes(tmp_path):
    repo, rc, out, rows = _x10_live(tmp_path, "100", stored='{"id": "q", "i": 0, "completion_tokens": 300}\n')
    assert rc == 0 and "the stored first reply used 300 completion tokens (<= 4096); the run resumes" in out
    assert "LIVE DONE" in out


def test_runner_ending_before_a_reply_is_reported(tmp_path):
    repo, rc, out, rows = _x10_live(tmp_path, "100", FAKE_LIVE_EXIT="4")
    assert rc == 4 and "the runner ended (exit 4) before recording a reply" in out and rows == []


def test_calls_dir_matches_the_runner():
    src = (SCRIPT.parents[2] / X10_RUNNER).read_text()
    assert 'OUT_DIR = ROOT / "tmp" / "exp2-comprehension"' in src
    assert "CALLS_DIR=tmp/exp2-comprehension" in SCRIPT.read_text()
    assert 'f"calls-{plan_sha[:12]}.jsonl"' in (SCRIPT.parents[2] / "experiments/exp2/_paid_pilot.py").read_text()


def test_first_reply_missing_count_interrupts(tmp_path):
    repo, rc, out, rows = _x10_live(tmp_path, "none", FAKE_MORE="20")
    assert rc != 0 and "completion_tokens is missing" in out and "the run was stopped" in out
    assert "INTERRUPTED" in repo.runner_calls()


# ---------------------------------------------------------------------------------------------------- mutants
MUTANTS = {
    # the plan-hash comparison: accept a mismatch
    "plan-hash": ('if [[ "$DRY" != "$APPROVED" ]]; then', 'if [[ "$DRY" == "$APPROVED" && 0 == 1 ]]; then'),
    # the byte-identity check: never compares
    "byte-identity": ('/usr/bin/cmp -s "$DST" <(g -C "$REPO" show "origin/main:$APPROVAL") || die "$why"', 'true /usr/bin/cmp -s "$DST" <(g -C "$REPO" show "origin/main:$APPROVAL") || die "$why"'),
    # the terminal check: dropped
    "terminal": ('[[ -t 0 && -t 1 ]] || die', '[[ 1 ]] || die'),
    # the untracked-file check on a reused worktree: never fires
    "untracked": ('[[ -z "$stray" ]] || die', '[[ 1 ]] || die'),
    # the key-link check: any existing .env accepted
    "env-link": ('[[ -L "$WT/.env" && "$(/usr/bin/readlink', '[[ 1 || "$(/usr/bin/readlink'),
    # the first-reply bound: never exceeded
    "first-reply": ('if (( t > FIRST_MAX )); then', 'if (( 0 )); then'),
    # X10's tracked-copy identity check: never compares
    "x10-identity": ('/usr/bin/cmp -s "$DST" <(g -C "$REPO" show "origin/main:$APPROVAL") || die "$why"', 'true /usr/bin/cmp -s "$DST" <(g -C "$REPO" show "origin/main:$APPROVAL") || die "$why"'),
}


def _mutant(tmp_path, name) -> pathlib.Path:
    old, new = MUTANTS[name]
    text = SCRIPT.read_text()
    assert text.count(old) == 1, f"mutant {name} no longer applies"
    p = tmp_path / "mutant.sh"
    p.write_text(text.replace(old, new))
    return p


def test_mutant_plan_hash_is_caught(tmp_path):
    repo = Repo(tmp_path, approved_plan=OTHER, script=_mutant(tmp_path, "plan-hash"))
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc == 0 and "plan_sha256 mismatch" not in out      # the mutant passes what the original refuses


def test_mutant_byte_identity_is_caught(tmp_path):
    repo = Repo(tmp_path, script=_mutant(tmp_path, "byte-identity"))
    assert go(repo, CHECK_ONLY="1")[0] == 0
    (repo.wt() / X27_APPROVAL).write_text(_approval(PLAN) + " ")
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc == 0 and "not byte-identical" not in out


def test_mutant_terminal_is_caught(tmp_path):
    repo = Repo(tmp_path, script=_mutant(tmp_path, "terminal"))
    r = subprocess.run(["/bin/bash", "-p", str(repo.script)], env=repo.env(CHECK_ONLY="1"), capture_output=True,
                       text=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0 and "CHECK_ONLY" in r.stdout


def test_mutant_untracked_is_caught(tmp_path):
    repo = Repo(tmp_path, script=_mutant(tmp_path, "untracked"))
    assert go(repo, CHECK_ONLY="1")[0] == 0
    (repo.wt() / "experiments" / "exp2" / "_paid_pilot.py").write_text("# shadow module\n")
    rc, out = go(repo, CHECK_ONLY="1")
    assert rc == 0 and "untracked files" not in out


def test_mutant_env_link_is_caught(tmp_path):
    repo = Repo(tmp_path, script=_mutant(tmp_path, "env-link"))
    (repo.main / ".env").write_text("OPENROUTER_API_KEY=dummy\n")
    assert go(repo, CHECK_ONLY="1")[0] == 0
    (repo.wt() / ".env").write_text("OPENROUTER_API_KEY=other\n")
    rc, out = go(repo, answer="y")
    assert rc == 0 and "--live" in repo.runner_calls()[-1]


def test_mutant_first_reply_is_caught(tmp_path):
    repo = Repo(tmp_path, script=_mutant(tmp_path, "first-reply"))
    (repo.main / ".env").write_text("OPENROUTER_API_KEY=dummy\n")
    c = repo.x10_approve(first=4096)
    rc, out = go(repo, "--setting", "default", answer="y", ITEM="X10", COMMIT=c, FAKE_FIRST_TOKENS="5000")
    assert rc == 0 and "LIVE DONE" in out                     # the mutant lets an over-bound first reply run on


def test_mutant_x10_identity_is_caught(tmp_path):
    repo = Repo(tmp_path, script=_mutant(tmp_path, "x10-identity"))
    repo.x10_approve()
    rc, out = go(repo, "--setting", "default", CHECK_ONLY="1", ITEM="X10")   # at C: the old tracked approval
    assert rc == 0 and "not byte-identical" not in out                    # the mutant skips what the original refuses
