"""The operator's pause (E2-15): the gate's paused condition, the in-flight count, the records, the drain-deadline
flag (tests/exp2_pause_child.py, in a child process because importing the driver binds the production layer), and the
operator scripts scripts/operator/exp2-pause.sh and exp2-resume.sh. Offline: scripted backends in worker threads,
temporary journals and ledgers, no key. The resume script's GET is pointed at a refused local proxy, so it never
reaches the network."""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAUSE_SH = ROOT / "scripts" / "operator" / "exp2-pause.sh"
RESUME_SH = ROOT / "scripts" / "operator" / "exp2-resume.sh"


@pytest.fixture(scope="module")
def R():
    env = dict(os.environ, EXP2_FRAMEWORK="checkout")
    p = subprocess.run([sys.executable, str(ROOT / "tests/exp2_pause_child.py"), str(ROOT)],
                       capture_output=True, text=True, cwd=ROOT, timeout=1800, stdin=subprocess.DEVNULL, env=env)
    assert p.returncode == 0, p.stderr[-3000:]
    out = json.loads(p.stdout.strip().splitlines()[-1])
    errors = {k: v for k, v in out.items() if isinstance(v, str) and v.startswith("ERROR")}
    assert not errors, errors
    return out


# ---------------------------------------------------------------------------------------------------- the gate
def test_pause_and_resume_with_four_workers_changes_no_call(R):
    t = R["threads"]
    assert t["started"] and t["quiescent"]
    assert t["status_keys"] == ["in_flight", "paused", "paused_since", "pauses", "pid", "quiescent", "runner",
                                "updated", "waiting"]
    assert t["status_since_after_pause"] and t["status_fresh_while_paused"]
    assert t["waiting_at_quiescence"] >= 1
    assert t["no_call_while_paused"] is True
    assert t["block32_unopened_while_paused"] is True
    assert t["finished"] and t["status"] == {"31": "closed", "32": "closed"} and t["failures"] == {}
    assert t["same_traces_as_unpaused"] is True                  # never skips, repeats or changes a call
    assert t["no_failed_attempt"] is True                        # no failed attempt, no resume, no provider stop
    assert t["same_requests_as_unpaused"] is True                # the same requests and receipts, rid for rid
    assert t["records"] == [["paused", "resumed", "seconds"]] and t["interval_ordered"] is True
    assert t["final_status"] == {"paused": False, "in_flight": 0, "waiting": 0, "runner": "ended"}


def test_the_journal_lines_keep_resume_and_replay_working(R):
    t = R["threads"]
    assert t["paused_runs"] >= 1
    assert t["pause_lines"] == t["resume_lines"] >= 1 and t["pause_resume_pairs"] is True
    assert t["finalize"] == ["ok"]                               # journal_state and replay_run, every journal
    assert t["resume_after_cut"] == [True, True]                 # resume_from_journal after a resume / a pause line


def test_a_full_stop_during_a_pause_wakes_every_waiter(R):
    s = R["stop"]
    assert s["started"] and s["quiescent"] and s["waiting"] >= 1
    assert s["woke_seconds_lt_2"] is True                        # the poll is 30 s: the stop event woke them
    assert s["final"] == "operator test stop"
    assert s["failures_halted"] == ["Halted"] and s["status"] == ["abandoned"]
    assert s["after"] == {"in_flight": 0, "waiting": 0}
    assert s["stop_lines_equal_waiting"] is True
    assert s["idle_alive_while_paused"] and s["idle_no_block"] and s["idle_woke_seconds_lt_2"]
    assert s["idle_result"] == {"results": {}, "status": {}, "failures": {}}


def test_no_new_block_opens_while_paused(R):
    b = R["block"]
    assert b["open_block_refused"] is True and b["no_block_while_paused"] is True
    assert b["opened_after_resume"] is True and b["status"] == {"35": "closed"} and b["open_block_after_resume"]


def test_the_in_flight_count_is_exact(R):
    f = R["inflight"]
    assert f["three_calls_out"] and f["seen"]
    assert f["in_flight_while_held"] == 3 and f["status_in_flight_while_held"] and f["not_quiescent"]
    assert f["drained"] and f["status_quiescent"] and f["waiting_le_workers"]
    assert f["finished"] and f["end_in_flight"] == 0
    assert f["after_gate_error"] == 0 and f["refused_returns_none"] and f["after_refusal"] == 0
    assert f["admitted"] == 1 and f["after_error_receipt"] == 0
    assert f["stale_cleared"] == 1 and f["after_run_ended"] == 0
    assert f["no_pause_passthrough"] is True and f["release_unadmitted_refused"] is True


def test_the_drain_deadline_flag_defaults_to_wall_time(R):
    d = R["drain"]
    assert d["config_has_no_pause_block"] is True                # read with its default: the config is unchanged
    assert d["default"] == {"exclude_from_drain_deadline": False}
    assert d["shape_pause"] == {"exclude_from_drain_deadline": False} and d["stopping_rule"] is True
    assert d["flag_moves_shape"] is True
    for k in ("malformed_'yes'", "malformed_1", "malformed_None"):
        assert "must be true or false" in d[k], k
    assert "must be an object" in d["malformed_block"]
    for k in ("flag_absent", "flag_false"):                       # the current behaviour: paused time counts
        assert d[k]["halted_during_pause"] is True and d[k]["final"] == "the drain passed its deadline", k
    t = d["flag_true"]                                           # the PI's proposal: paused time does not count
    assert t["halted_during_pause"] is False and t["left_positive"] is True and t["halted_after_resume"] is True


def test_every_pause_is_in_the_runner_summaries(R):
    s = R["summary"]
    assert s["conf_pauses"] == 1 and s["conf_interval"] and s["conf_saved"] and s["conf_complete"]
    assert s["conf_status_ended"] == "ended" and s["conf_no_prior_stop"] is True
    assert s["pilot_pauses"] == 1 and s["pilot_interval"] and s["pilot_saved"] and s["pilot_closed"]
    assert s["pilot_status_ended"] == "ended"


# ---------------------------------------------------------------------------------------------------- the scripts
pty_ok = pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pty")


def _env(**kw):
    env = {k: v for k, v in os.environ.items()
           if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CODEX_SANDBOX", "EXP2_CONFIG", "NO_PROXY",
                        "no_proxy")}
    env.update(EXP2_PYTHON=sys.executable)
    env.update(kw)
    return env


def run_pty(argv, env, timeout=30.0, ctrl_c_after: bytes | None = None, on_output=None):
    """Run argv under a pseudo-terminal; Ctrl-C once `ctrl_c_after` has appeared in the output."""
    import pty
    import select
    pid, fd = pty.fork()
    if pid == 0:                                                  # child
        try:
            os.execve(argv[0], argv, env)
        finally:
            os._exit(127)
    buf, end = b"", time.monotonic() + timeout
    while time.monotonic() < end:
        r, _, _ = select.select([fd], [], [], 0.1)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
        if ctrl_c_after is not None and ctrl_c_after in buf:
            os.write(fd, b"\x03")
            ctrl_c_after = None
    else:
        os.kill(pid, 9)
    _, status = os.waitpid(pid, 0)
    os.close(fd)
    return os.waitstatus_to_exitcode(status), buf.decode("utf-8", "replace").replace("\r\n", "\n")


def _journals(tmp: pathlib.Path, kind="exp2-confirmatory", name="0123456789ab") -> pathlib.Path:
    d = tmp / "main" / "tmp" / kind / "journals" / name
    (d / "block-1").mkdir(parents=True)
    (d / "block-1" / "schedule.json").write_text("{}\n")
    return d


@pytest.mark.parametrize("script", [PAUSE_SH, RESUME_SH], ids=["pause", "resume"])
def test_script_syntax(script):
    sc = shutil.which("shellcheck")
    cmd = [sc, "-s", "bash", str(script)] if sc else ["/bin/bash", "-n", str(script)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert script.read_text().startswith("#!/bin/bash -p\n")
    assert os.access(script, os.X_OK)


@pytest.mark.parametrize("script", [PAUSE_SH, RESUME_SH], ids=["pause", "resume"])
def test_script_refuses_without_p_an_agent_session_or_a_terminal(script, tmp_path):
    d = _journals(tmp_path)
    r = subprocess.run(["/bin/bash", str(script), str(d)], capture_output=True, text=True, env=_env(),
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 1 and "/bin/bash -p" in r.stderr
    rc, out = run_pty(["/bin/bash", "-p", str(script), str(d)], _env(CLAUDECODE="1"))
    assert rc == 1 and "not an agent session" in out
    r = subprocess.run(["/bin/bash", "-p", str(script), str(d)], capture_output=True, text=True, env=_env(),
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 1 and "from a terminal" in r.stderr
    assert not (d / "PAUSE").exists()


@pty_ok
@pytest.mark.parametrize("script", [PAUSE_SH, RESUME_SH], ids=["pause", "resume"])
def test_script_refuses_anything_but_a_runs_journals_folder(script, tmp_path):
    good = _journals(tmp_path)
    f = tmp_path / "a-file"
    f.write_text("x\n")
    link = tmp_path / "main" / "tmp" / "exp2-confirmatory" / "journals" / "abcdefabcdef"
    link.symlink_to(good)
    wrong = [tmp_path / "plain",                                                   # not under tmp/<runner>/journals
             tmp_path / "main" / "tmp" / "exp2-confirmatory" / "journals" / "not-hex-name",
             tmp_path / "main" / "tmp" / "exp2-throughput-probe" / "journals" / "0123456789ab",   # the probe: no pause
             tmp_path / "main" / "tmp" / "exp2-confirmatory" / "journals" / "0123456789ABC"]
    for w in wrong:
        w.mkdir(parents=True)
    cases = [([], "usage"), ([str(good), str(good)], "usage"), ([""], "is empty"),
             ([str(tmp_path / "missing")], "is not a directory"), ([str(f)], "is not a directory"),
             ([str(link)], "is a symlink")] + [([str(w)], "is not a run's journals folder") for w in wrong]
    for args, why in cases:
        rc, out = run_pty(["/bin/bash", "-p", str(script), *args], _env())
        assert rc == 1 and "STOP:" in out and why in out, (args, out)
    for w in wrong + [good]:
        assert not (w / "PAUSE").exists()


@pty_ok
def test_resume_refuses_a_run_that_is_not_paused(tmp_path):
    d = _journals(tmp_path)
    rc, out = run_pty(["/bin/bash", "-p", str(RESUME_SH), str(d)], _env())
    assert rc == 1 and "the run is not paused" in out
    (d / "PAUSE").mkdir()
    rc, out = run_pty(["/bin/bash", "-p", str(RESUME_SH), str(d)], _env())
    assert rc == 1 and "not a regular file" in out
    (d / "PAUSE").rmdir()
    (d / "PAUSE").write_text("x\n")
    rc, out = run_pty(["/bin/bash", "-p", str(RESUME_SH), str(d)], _env(EXP2_CONFIG="../x.json"))
    assert rc == 1 and "EXP2_CONFIG must name" in out
    assert (d / "PAUSE").exists()


@pty_ok
def test_resume_keeps_pause_until_its_check_succeeds(tmp_path):
    """The GET goes to a refused local proxy, so it fails without reaching the network; the script retries, and Ctrl-C
    leaves PAUSE in place."""
    d = _journals(tmp_path)
    (d / "PAUSE").write_text("x\n")
    proxy = "http://127.0.0.1:9"
    rc, out = run_pty(["/bin/bash", "-p", str(RESUME_SH), str(d)],
                      _env(HTTPS_PROXY=proxy, https_proxy=proxy, HTTP_PROXY=proxy, http_proxy=proxy,
                           ALL_PROXY=proxy, all_proxy=proxy),
                      timeout=60, ctrl_c_after=b"attempt 1 failed")
    assert "https://openrouter.ai/api/v1/models/openai/gpt-6-luna/endpoints" in out
    assert "attempt 1 failed" in out and "interrupted: PAUSE stays in place" in out, out
    assert rc != 0
    assert (d / "PAUSE").exists()
    text = RESUME_SH.read_text()
    assert ".env" not in text.replace("never opens .env", "")       # it never names the key file but to say so
    assert "Authorization" not in text.replace("sends no Authorization header", "")


def _write_status(d: pathlib.Path, **kw):
    body = dict(paused=True, paused_since=time.time(), in_flight=2, waiting=3, quiescent=False, runner="running",
                updated=time.time(), pid=1, pauses=1)
    body.update(kw)
    tmp = d / "PAUSE.status.tmp"
    tmp.write_text(json.dumps(body) + "\n")
    os.replace(tmp, d / "PAUSE.status")


STAND_IN = """import json, os, pathlib, sys, time
d = pathlib.Path(sys.argv[1])
end = time.time() + 20
while not (d / "PAUSE").exists() and time.time() < end:
    time.sleep(0.05)
since = time.time()
for n in (2, 2, 1, 1, 0, 0, 0, 0, 0, 0):
    body = dict(paused=True, paused_since=since, in_flight=n, waiting=3, quiescent=(n == 0), runner="running",
                updated=time.time(), pid=os.getpid(), pauses=1)
    (d / "PAUSE.status.tmp").write_text(json.dumps(body) + "\\n")
    os.replace(d / "PAUSE.status.tmp", d / "PAUSE.status")
    time.sleep(0.3)
"""


@pty_ok
def test_pause_creates_pause_and_waits_for_quiescence(tmp_path):
    d = _journals(tmp_path, kind="exp2-planning-pilot")
    _write_status(d, paused=False, paused_since=None, in_flight=0, updated=time.time() - 3600)   # an old status
    # a stand-in for the gate, in its own process: it sees PAUSE, then drains to 0 in flight, keeping the status fresh
    runner = subprocess.Popen([sys.executable, "-I", "-c", STAND_IN, str(d)])
    try:
        rc, out = run_pty(["/bin/bash", "-p", str(PAUSE_SH), str(d)], _env(), timeout=30)
    finally:
        runner.kill()
        runner.wait(5)
    assert rc == 0, out
    assert "PAUSE created" in out and "paused: 2 call(s) in flight" in out and "paused: 0 call(s) in flight" in out
    assert out.rstrip().endswith("quiescent: safe to change networks")
    assert (d / "PAUSE").is_file()


@pty_ok
def test_pause_ignores_a_stale_status_and_ctrl_c_keeps_the_pause(tmp_path):
    d = _journals(tmp_path)
    _write_status(d, in_flight=0, updated=time.time() - 3600, paused_since=time.time() - 3600)   # stale: not ours
    rc, out = run_pty(["/bin/bash", "-p", str(PAUSE_SH), str(d)], _env(), timeout=30,
                      ctrl_c_after=b"no fresh PAUSE.status")
    assert "quiescent" not in out and "interrupted: PAUSE stays in place" in out, out
    assert rc != 0 and (d / "PAUSE").is_file()
    # run again with PAUSE already there: it is kept, and a runner that has ended counts as quiescent
    _write_status(d, runner="ended", in_flight=0, updated=time.time())
    rc, out = run_pty(["/bin/bash", "-p", str(PAUSE_SH), str(d)], _env(), timeout=30)
    assert rc == 0 and "PAUSE exists already" in out and "the runner has ended" in out, out
    assert out.rstrip().endswith("quiescent: safe to change networks")
    assert (d / "PAUSE").is_file()


@pty_ok
def test_pause_refuses_a_symlinked_pause(tmp_path):
    d = _journals(tmp_path)
    (d / "PAUSE").symlink_to(tmp_path / "elsewhere")
    rc, out = run_pty(["/bin/bash", "-p", str(PAUSE_SH), str(d)], _env())
    assert rc == 1 and "is a symlink" in out
