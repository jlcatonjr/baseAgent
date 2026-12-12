"""Tests for scripts/operator/run-exp2-confirmatory.sh (EP10 confirmatory launcher).

No network and no real runner: each test builds a temporary git repository with a stub
`Projects/AgenticCapital/experiment2/sim/exp2_confirmatory.py` committed at the runner's path,
and runs the script under a pseudo-terminal (it refuses without one).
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

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "operator" / "run-exp2-confirmatory.sh"
RUNNER_REL = "Projects/AgenticCapital/experiment2/sim/exp2_confirmatory.py"
PLAN = "c" * 64

pytestmark = pytest.mark.skipif(
    not pathlib.Path("/usr/bin/git").exists() or sys.platform == "win32",
    reason="needs /usr/bin/git and a POSIX pty",
)

STUB = f"""import os, sys
log = os.environ.get("FAKE_RUNNER_LOG")
if log:
    with open(log, "a") as f:
        f.write(repr(sys.argv[1:]) + "\\n")
print("175 blocks x 12 LLM cells = 2100 LLM runs")
print("plan_sha256 {PLAN}")
if os.environ.get("FAKE_NOT_READY") == "1":
    print("not ready: missing approval")
if "--live" in sys.argv:
    print("LIVE RUN")
else:
    print("dry run: no key read, no call made")
"""


def _git(repo: pathlib.Path, *args: str) -> None:
    env = {
        "PATH": "/usr/bin:/bin",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
    }
    subprocess.run(["/usr/bin/git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", *args], check=True, env=env)


def _make_repo(tmp_path: pathlib.Path, stub_text: str = STUB) -> pathlib.Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "T")
    runner = repo / RUNNER_REL
    runner.parent.mkdir(parents=True, exist_ok=True)
    runner.write_text(stub_text)
    script_dst = repo / "scripts" / "operator" / "run-exp2-confirmatory.sh"
    script_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SCRIPT, script_dst)
    script_dst.chmod(0o755)
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        k: v for k, v in os.environ.items()
        if k not in (
            "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CODEX_SANDBOX", "CODEX_THREAD_ID",
            "COPILOT_CLI", "GOOSE_SESSION", "EXP2_LOCK_FILE",
        )
    }
    env["EXP2_PYTHON"] = sys.executable
    if extra:
        env.update(extra)
    return env


def _run_pty(cmd: list[str], env: dict[str, str], send: bytes = b"", timeout: float = 15.0) -> tuple[int, str]:
    master, slave = pty.openpty()
    proc = subprocess.Popen(cmd, stdin=slave, stdout=slave, stderr=slave, env=env, close_fds=True)
    os.close(slave)
    out = bytearray()
    sent = False
    deadline = time.monotonic() + timeout
    try:
        while True:
            r, _, _ = select.select([master], [], [], 0.1)
            if r:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                out.extend(chunk)
                if send and not sent and b"[y/N]" in out:
                    os.write(master, send)
                    sent = True
            if proc.poll() is not None and not r:
                break
            if time.monotonic() > deadline:
                proc.kill()
                raise TimeoutError(f"timed out; output so far:\n{out.decode(errors='replace')}")
    finally:
        os.close(master)
    return proc.wait(), out.decode(errors="replace")


def _on_ac_power() -> bool:
    if sys.platform == "darwin" and pathlib.Path("/usr/bin/pmset").exists():
        res = subprocess.run(["/usr/bin/pmset", "-g", "batt"], capture_output=True, text=True)
        return "'AC Power'" in (res.stdout.splitlines()[0] if res.stdout else "")
    if sys.platform.startswith("linux"):
        for p in pathlib.Path("/sys/class/power_supply").glob("*"):
            t, o = p / "type", p / "online"
            if t.is_file() and o.is_file() and t.read_text().strip() == "Mains" and o.read_text().strip() == "1":
                return True
    return False


def test_refuses_without_p_flag(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    res = subprocess.run(
        ["/bin/bash", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "1-175"],
        capture_output=True,
        text=True,
        env=_clean_env(),
    )
    assert res.returncode != 0
    assert "/bin/bash -p" in res.stderr


def test_refuses_in_agent_session(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "1-175"],
        env=_clean_env({"CLAUDECODE": "1"}),
    )
    assert rc != 0
    assert "agent session" in out


def test_refuses_without_terminal(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    res = subprocess.run(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "1-175"],
        capture_output=True,
        text=True,
        env=_clean_env(),
    )
    assert res.returncode != 0
    assert "terminal" in res.stderr


def test_refuses_live_flag_in_args(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    script = str(repo / "scripts/operator/run-exp2-confirmatory.sh")
    for bad in (
        ["--blocks", "1-175", "--live"],
        ["--blocks", "1-175", "--l"],
        ["--blocks", "1-175", "--li"],
        ["--blocks", "1-175", "--liv"],
        ["--blocks", "1-175", "--unknown"],
        ["--blocks", "../bad"],
        ["--blocks"],
    ):
        rc, out = _run_pty(["/bin/bash", "-p", script, *bad], env=_clean_env())
        assert rc != 0, f"expected refusal for {bad}, got rc=0: {out}"
        assert "only '--blocks" in out or "invalid --blocks" in out, out


@pytest.mark.skipif(not _on_ac_power(), reason="host is not on AC power")
def test_accepts_blocks_equals_syntax(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks=1-175"],
        env=_clean_env({"CHECK_ONLY": "1"}),
    )
    assert rc == 0, out
    assert "CHECK_ONLY: every check passed; stopping before: start live Experiment 2 confirmatory run" in out


def test_runner_refuses_abbreviated_live_flag() -> None:
    import importlib.util
    runner_path = SCRIPT.parents[2] / RUNNER_REL
    spec = importlib.util.spec_from_file_location("exp2_confirmatory_test", runner_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    with pytest.raises(SystemExit) as exc:
        mod.main(["--blocks", "1-5", "--li"])
    assert exc.value.code == 2


@pytest.mark.skipif(not _on_ac_power(), reason="host is not on AC power")
def test_refuses_when_lock_is_held(tmp_path: pathlib.Path) -> None:
    import fcntl
    repo = _make_repo(tmp_path)
    lock_file = repo / "tmp" / "operator" / "exp2-runner.lock"
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock_file, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rc, out = _run_pty(
            ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "1-175"],
            env=_clean_env({"CHECK_ONLY": "1"}),
        )
        assert rc != 0, out
        assert "holds lock" in out, out
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


@pytest.mark.skipif(not _on_ac_power(), reason="host is not on AC power")
def test_check_only_succeeds_without_live(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    log = tmp_path / "runner.log"
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "1-175"],
        env=_clean_env({"CHECK_ONLY": "1", "FAKE_RUNNER_LOG": str(log)}),
    )
    assert rc == 0, out
    assert "CHECK_ONLY: every check passed" in out
    assert "LIVE RUN" not in out
    assert log.read_text().strip() == "['--blocks', '1-175']"


@pytest.mark.skipif(not _on_ac_power(), reason="host is not on AC power")
def test_refuses_when_dry_run_not_ready(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "1-175"],
        env=_clean_env({"CHECK_ONLY": "1", "FAKE_NOT_READY": "1"}),
    )
    assert rc != 0
    assert "not ready" in out


@pytest.mark.skipif(not _on_ac_power(), reason="host is not on AC power")
def test_decline_does_not_launch_live(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    log = tmp_path / "runner.log"
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "1-175"],
        env=_clean_env({"FAKE_RUNNER_LOG": str(log)}),
        send=b"n\n",
    )
    assert rc != 0
    assert "operator declined" in out
    assert "LIVE RUN" not in out


@pytest.mark.skipif(not _on_ac_power(), reason="host is not on AC power")
def test_confirm_launches_live_under_sleep_assertion(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    log = tmp_path / "runner.log"
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "1-175"],
        env=_clean_env({"FAKE_RUNNER_LOG": str(log)}),
        send=b"y\n",
    )
    assert rc == 0, out
    assert "LIVE RUN" in out
    lines = log.read_text().strip().splitlines()
    assert lines == ["['--blocks', '1-175']", "['--blocks', '1-175', '--live']"]


# ---- server mode (EXP2_HOST=server; PI approval of 12 Dec 2026, Deviation 6) ----------------------------------------
def _is_digitalocean() -> bool:
    p = pathlib.Path("/sys/class/dmi/id/sys_vendor")
    return p.is_file() and p.read_text().strip() == "DigitalOcean"


def test_server_mode_env_is_validated(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    script = str(repo / "scripts/operator/run-exp2-confirmatory.sh")
    for extra, msg in (
        ({"EXP2_HOST": "cloud"}, "EXP2_HOST must be 'server' or unset"),
        ({"EXP2_HOST": "server"}, "requires EXP2_EXPECT_PLAN"),
        ({"EXP2_HOST": "server", "EXP2_EXPECT_PLAN": "abc"}, "requires EXP2_EXPECT_PLAN"),
        ({"EXP2_EXPECT_PLAN": PLAN}, "used only with EXP2_HOST=server"),
    ):
        rc, out = _run_pty(["/bin/bash", "-p", script, "--blocks", "54-212"], env=_clean_env({"CHECK_ONLY": "1", **extra}))
        assert rc != 0 and msg in out, (extra, out)


@pytest.mark.skipif(_is_digitalocean(), reason="this host is a DigitalOcean VM")
def test_server_mode_refuses_off_digitalocean(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    log = tmp_path / "runner.log"
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "54-212"],
        env=_clean_env({"CHECK_ONLY": "1", "EXP2_HOST": "server", "EXP2_EXPECT_PLAN": PLAN,
                        "FAKE_RUNNER_LOG": str(log)}),
    )
    assert rc != 0, out
    assert "not a DigitalOcean VM" in out or "runs only on Linux" in out or "cannot read" in out, out
    assert not log.exists()                          # refused before the dry run


@pytest.mark.skipif(not _is_digitalocean(), reason="needs a DigitalOcean VM")
def test_server_mode_refuses_unexpected_plan(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "54-212"],
        env=_clean_env({"CHECK_ONLY": "1", "EXP2_HOST": "server", "EXP2_EXPECT_PLAN": "d" * 64}),
    )
    assert rc != 0 and "is not the approved" in out, out


@pytest.mark.skipif(not _is_digitalocean(), reason="needs a DigitalOcean VM")
def test_server_mode_check_only_passes_with_expected_plan(tmp_path: pathlib.Path) -> None:
    repo = _make_repo(tmp_path)
    rc, out = _run_pty(
        ["/bin/bash", "-p", str(repo / "scripts/operator/run-exp2-confirmatory.sh"), "--blocks", "54-212"],
        env=_clean_env({"CHECK_ONLY": "1", "EXP2_HOST": "server", "EXP2_EXPECT_PLAN": PLAN}),
    )
    assert rc == 0 and "DigitalOcean VM verified" in out and "CHECK_ONLY: every check passed" in out, out
