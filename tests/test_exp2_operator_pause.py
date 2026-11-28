"""The operator's pause (E2-15): the gate's paused condition, the in-flight count, the records, the drain-deadline
flag (tests/exp2_pause_child.py, in a child process because importing the driver binds the production layer), and the
operator scripts scripts/operator/exp2-pause.sh and exp2-resume.sh. Offline: scripted backends in worker threads,
temporary journals and ledgers, no key. The scripts run from a copy inside a temporary git repository (their main
checkout), with a stub drift check, so the resume script never reaches the network; the real drift check is run once
against a refused local proxy to pin the exit status the resume script relies on."""
from __future__ import annotations

import hashlib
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
DRIFT = ROOT / "experiments" / "harness" / "check_snapshot_drift.py"
SLUG = "openai/gpt-6-luna"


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
    assert t["status_keys"] == ["drift_flag_after_hours", "in_flight", "paused", "paused_since", "pauses",
                                "pi_word_after_hours", "pid", "quiescent", "reason", "runner", "slug", "snapshot",
                                "snapshot_sha256", "updated", "waiting"]
    assert t["status_since_after_pause"] and t["status_fresh_while_paused"]
    assert t["waiting_at_quiescence"] >= 1
    assert t["no_call_while_paused"] is True
    assert t["block32_unopened_while_paused"] is True
    assert t["watcher_polled"] is True
    assert t["finished"] and t["status"] == {"31": "closed", "32": "closed"} and t["failures"] == {}
    assert t["same_traces_as_unpaused"] is True                  # never skips, repeats or changes a call
    assert t["no_failed_attempt"] is True                        # no failed attempt, no resume, no provider stop
    assert t["same_requests_as_unpaused"] is True                # the same requests and receipts, rid for rid
    assert t["records"] == [["drift_flag", "paused", "pi_word_needed", "reason", "resumed", "seconds"]]
    assert t["interval_ordered"] is True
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
    assert s["pauses_jsonl"] == [["pause", "unknown", None], ["stop", "unknown", "operator test stop"]]
    assert s["idle_seen"] is True
    assert s["idle_alive_while_paused"] and s["idle_no_block"] and s["idle_woke_seconds_lt_2"]
    assert s["idle_result"] == {"results": {}, "status": {}, "failures": {}}


def test_no_new_block_opens_while_paused(R):
    b = R["block"]
    assert b["watcher_polled"] is True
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


def test_the_pi_rulings_are_in_the_configuration_and_the_defaults_stay_conservative(R):
    """The PI, D5-04 and D5-06 (28 Nov 2026): the configuration carries the ruled values; absent, the code's defaults
    keep paused time counting against the drain's limit."""
    d = R["drain"]
    ruled = {"exclude_from_drain_deadline": True, "drift_flag_after_hours": 2, "pi_word_after_hours": 24}
    assert d["config_pause"] == ruled and d["config_note"] is True
    assert d["configured"] == ruled and d["shape_pause"] == ruled and d["stopping_rule"] is True
    assert d["default"] == {"exclude_from_drain_deadline": False, "drift_flag_after_hours": 2.0,
                            "pi_word_after_hours": 24.0}
    assert d["flag_moves_shape"] is True and d["hours_move_shape"] is True
    for k in ("malformed_'yes'", "malformed_1", "malformed_None"):
        assert "must be true or false" in d[k], k
    assert len(d["malformed_hours"]) == 14 and all("must be a positive number of hours" in m
                                                   for m in d["malformed_hours"]), d["malformed_hours"]
    assert all("must be less than pi_word_after_hours" in m for m in d["malformed_order"]), d["malformed_order"]
    assert "unknown keys ['pi_word_hours']" in d["malformed_key"]
    assert "must be an object" in d["malformed_block"]


def test_paused_time_does_not_count_toward_the_drain_limit(R):
    """The PI, D5-04: with the flag true (the configuration's), a deadline that passes during a pause is not a stop,
    and the drain's unpaused time still ends it after the resume; with the flag false or absent, paused time counts."""
    d = R["drain"]
    for k in ("flag_absent", "flag_false"):
        assert d[k]["halted_during_pause"] is True and d[k]["final"] == "the drain passed its deadline", k
    for k in ("flag_true", "flag_config"):
        t = d[k]
        assert t["halted_during_pause"] is False and t["left_positive"] is True and t["halted_after_resume"] is True, k


def test_a_long_pause_flags_its_runs_for_the_drift_analysis(R):
    """The PI, D5-06: the resume record, the summary's interval and each waiting run's resume line carry the flag."""
    d = R["drift"]
    for k in ("long", "short"):
        r = d[k]
        assert r["started"] and r["held"] and r["finished"], k
        assert r["status_hours"] == [1e-6 if k == "long" else 23.0, 24.0], k
        assert r["journal_resumes"] >= 1 and r["journal_pause_s"] is True, k
    assert d["long"]["jsonl"] == [[True, True]] and d["long"]["interval"] == [True]
    assert d["long"]["journal_flags"] == [True]
    assert d["short"]["jsonl"] == [[False, True]] and d["short"]["interval"] == [False]
    assert d["short"]["journal_flags"] == [False]


def test_every_pause_is_in_the_runner_summaries(R):
    s = R["summary"]
    assert s["conf_pauses"] == 1 and s["conf_interval"] and s["conf_saved"] and s["conf_complete"]
    assert s["conf_status_ended"] == "ended" and s["conf_no_prior_stop"] is True
    assert s["conf_jsonl"] == ["pause", "resume"] and s["conf_record_errors"] == 0
    assert s["conf_reason"] == "infrastructure"
    assert s["conf_departures"] == [] and s["conf_departures_saved"] == [] and s["pilot_departures"] == []
    assert s["pilot_pauses"] == 1 and s["pilot_interval"] and s["pilot_saved"] and s["pilot_closed"]
    assert s["pilot_status_ended"] == "ended"


def test_reasons_and_the_durable_record(R):
    """abm F4, F5, F7; @security F2."""
    r = R["records"]
    assert r["status_reason"] == "network-change" and r["status_slug"] and r["status_snapshot"]
    assert r["symlink_pauses"] is True                           # fail toward pausing
    want = ["network-change", "unknown", "unknown", "unknown", "unknown", "unknown", "infrastructure",
            "unknown", "network-change"]                     # 'operator-other' is no longer a reason (D5-05)
    assert r["interval_reasons"] == want
    assert r["kinds"] == ([[k, why] for why in want[:7] for k in ("pause", "resume")]
                          + [["pause", "unknown"], ["stop", "unknown"], ["resume", "unknown"],
                             ["pause", "network-change"], ["stop", "network-change"]])
    assert r["resume_seconds"] and r["walls"]
    assert r["override_recorded"] == [None] * 6 + [True, None]
    assert r["interval_override"] == ["BLOCKING x"]
    assert r["stops"] == ["a test stop", "the runner ended while paused"]
    assert r["no_temp_left"] == [] and r["errors"] == [0, 0]
    assert r["failed_write_still_paused"] and r["failed_write_errors"] and r["failed_write_no_temp"] == []


def test_an_operator_pause_during_a_provider_stop_resume_wait(R):
    """abm F6: the resume waits at the gate, no resume is used up, and the gate is entered once the pause is lifted."""
    p = R["provider_wait"]
    assert p["watcher_polled"] is True
    assert p["held_at_gate"] and p["no_call_while_held"]
    assert p["finished"] and p["calls_after_lift"]
    assert p["resumes_used"] == 1 and p["hold_inside_the_resume"] and p["waited_at_least_its_pause"]
    assert p["gate_entered_after_lift"] and p["finalized"]


def test_unknown_reasons_and_resumes_without_the_pi_word_are_departures(R):
    """D5-05 and D5-06: pi_word_needed is on every resume record; the summary counts an unknown reason, and a resume of
    a long pause with no RESUME_PI_RULED recorded (PAUSE removed by hand), as departures."""
    d = R["departures"]
    assert d["pi_word_needed"] == [True, True, True] and d["pi_ruled"] == [None, True, True]
    assert d["departures"] == [[0, "D5-06", "resumed without the PI's word"], [2, "D5-05", "unknown reason"]]
    assert d["short_needed"] is True


def test_a_pause_read_before_its_content_is_written_records_the_filled_reason(R):
    """#544 CI (pytest 3.11): a PAUSE read empty holds the run at once, but its reason waits for a complete read, so a
    PAUSE filled a moment later records 'infrastructure' and no D5-05 departure; one left unparseable settles as
    'unknown' only after staying unchanged for PAUSE_NOTE_SETTLE_POLLS polls."""
    p = R["partial"]
    assert p["paused_at_once"] and p["still_paused"] and p["pending_status"] == "pending" and p["no_record_yet"]
    assert p["reason_after_fill"] == "infrastructure"
    assert p["half_pending"] is True and p["half_settled"] == "unknown" and p["half_waited"] is True
    assert p["kinds"] == [["pause", "infrastructure"], ["resume", "infrastructure"], ["pause", "unknown"],
                          ["resume", "unknown"]]
    assert p["pause_walls"] is True and p["departures"] == [[1, "D5-05"]]


def test_the_confirmatory_plan_needs_every_llm_pause_value(R):
    """Fix 5: the confirmatory plan is not ready unless llm.pause names all three values; the pilot keeps defaults."""
    d = R["departures"]
    assert d["conf_ready"] is True
    keys = ("exclude_from_drain_deadline", "drift_flag_after_hours", "pi_word_after_hours")
    for (ready, why), key in zip(d["conf_missing"], keys):
        assert ready is False and len(why) == 1 and f"llm.pause must name {key}" in why[0], (key, why)
    assert d["pilot_ok_missing"] == [True, True, True]
    assert d["conf_absent"][0] is False and ", ".join(keys) in d["conf_absent"][1][0]
    assert d["default_absent"] == {"exclude_from_drain_deadline": False, "drift_flag_after_hours": 2.0,
                                   "pi_word_after_hours": 24.0}


# ---------------------------------------------------------------------------------------------------- the scripts
pty_ok = pytest.mark.skipif(sys.platform == "win32" or not pathlib.Path("/usr/bin/git").exists(),
                            reason="needs a POSIX pty and /usr/bin/git")

STUB_DRIFT = """import os, sys
with open(os.environ["FAKE_DRIFT_LOG"], "a") as f:
    f.write(repr(sys.argv[1:]) + "\\n")
rc = int(os.environ.get("FAKE_DRIFT_RC", "0"))
print(("BLOCKING" if rc == 1 else "ok" if rc == 0 else "ERROR") + " " + sys.argv[-1] + ": stub drift check")
sys.exit(rc)
"""
SNAPSHOT = '{"slug": "openai/gpt-6-luna", "data": {"endpoints": []}}\n'


def _git(cwd, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    r = subprocess.run(["/usr/bin/git", "-C", str(cwd), *args], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


class Main:
    """A temporary main checkout (a git repository) with copies of the two scripts, a stub drift check at the real
    one's path, and the pinned model's snapshot."""

    def __init__(self, tmp: pathlib.Path, name="main"):
        self.root = tmp / name
        self.root.mkdir()
        _git(self.root, "init", "-q", "-b", "main")
        self.pause = self._copy(PAUSE_SH)
        self.resume = self._copy(RESUME_SH)
        drift = self.root / "experiments" / "harness" / "check_snapshot_drift.py"
        drift.parent.mkdir(parents=True)
        drift.write_text(STUB_DRIFT)
        snap = self.root / "augment" / "backends" / "snapshots" / (SLUG.replace("/", "__") + ".endpoints.json")
        snap.parent.mkdir(parents=True)
        snap.write_text(SNAPSHOT)
        self.snapshot_sha = hashlib.sha256(SNAPSHOT.encode()).hexdigest()
        self.log = tmp / f"{name}-drift.log"

    def _copy(self, src):
        dst = self.root / "scripts" / "operator" / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)
        return dst

    def journals(self, kind="exp2-confirmatory", name="0123456789ab") -> pathlib.Path:
        d = self.root / "tmp" / kind / "journals" / name
        (d / "block-1").mkdir(parents=True)
        (d / "block-1" / "schedule.json").write_text("{}\n")
        return d

    def drift_calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


def _env(**kw):
    env = {k: v for k, v in os.environ.items()
           if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CODEX_SANDBOX", "EXP2_CONFIG", "NO_PROXY",
                        "no_proxy", "RESUME_ACCEPT_DRIFT", "RESUME_PI_RULED")}
    env.update(EXP2_PYTHON=sys.executable, EXP2_PAUSE_WAIT_S="0.05", EXP2_RESUME_RETRY_S="0.05",
               EXP2_RESUME_SETTLE_S="0.3", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    env.update(kw)
    return env


def run_pty(argv, env, timeout=30.0, ctrl_c_after: bytes | None = None):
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


def _status(d: pathlib.Path, **kw):
    body = dict(paused=True, paused_since=time.time(), in_flight=2, waiting=3, quiescent=False, runner="running",
                updated=time.time(), pid=1, pauses=1, reason="network-change", slug=SLUG, snapshot="x",
                snapshot_sha256=None)
    body.update(kw)
    tmp = d / ".PAUSE.status.test"
    tmp.write_text(json.dumps(body) + "\n")
    os.replace(tmp, d / "PAUSE.status")


@pytest.mark.parametrize("script", [PAUSE_SH, RESUME_SH], ids=["pause", "resume"])
def test_script_syntax(script):
    sc = shutil.which("shellcheck")
    cmd = [sc, "-s", "bash", str(script)] if sc else ["/bin/bash", "-n", str(script)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert script.read_text().startswith("#!/bin/bash -p\n")
    assert os.access(script, os.X_OK)


@pty_ok
@pytest.mark.parametrize("which", ["pause", "resume"])
def test_script_refuses_without_p_an_agent_session_or_a_terminal(which, tmp_path):
    m = Main(tmp_path)
    d = m.journals()
    script = getattr(m, which)
    args = [str(d), "network-change"] if which == "pause" else [str(d)]
    r = subprocess.run(["/bin/bash", str(script), *args], capture_output=True, text=True, env=_env(),
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 1 and "/bin/bash -p" in r.stderr
    rc, out = run_pty(["/bin/bash", "-p", str(script), *args], _env(CLAUDECODE="1"))
    assert rc == 1 and "not an agent session" in out
    r = subprocess.run(["/bin/bash", "-p", str(script), *args], capture_output=True, text=True, env=_env(),
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 1 and "from a terminal" in r.stderr
    assert not (d / "PAUSE").exists()


@pty_ok
@pytest.mark.parametrize("which", ["pause", "resume"])
def test_script_refuses_anything_but_a_journals_folder_of_its_main_checkout(which, tmp_path):
    """@security F3: anchored at the main checkout from git's common directory; resolved with pwd -P first."""
    m = Main(tmp_path)
    other = Main(tmp_path, name="other")                                           # another repository's journals
    good = m.journals()
    f = tmp_path / "a-file"
    f.write_text("x\n")
    link = m.root / "tmp" / "exp2-confirmatory" / "journals" / "abcdefabcdef"
    link.symlink_to(good)
    outside = tmp_path / "outside" / "exp2-confirmatory" / "journals" / "0123456789ab"
    outside.mkdir(parents=True)
    (tmp_path / "outside2" / "journals" / "0123456789ab").mkdir(parents=True)        # a symlinked parent component
    (m.root / "tmp" / "exp2-planning-pilot").symlink_to(tmp_path / "outside2")
    wrong = [tmp_path / "plain",
             m.root / "tmp" / "exp2-confirmatory" / "journals" / "not-hex-name",
             m.root / "tmp" / "exp2-throughput-probe" / "journals" / "0123456789ab",   # the probe: no pause
             m.root / "tmp" / "exp2-confirmatory" / "journals" / "0123456789ABC",
             m.root / "x" / "tmp" / "exp2-confirmatory" / "journals" / "0123456789ab",  # not at the checkout's root
             other.journals(),
             outside]
    for w in wrong:
        w.mkdir(parents=True, exist_ok=True)
    tail = ["network-change"] if which == "pause" else []
    cases = [([], "usage"), ([str(good), *tail, "extra"], "usage"), (["", *tail], "is empty"),
             ([str(tmp_path / "missing"), *tail], "is not a directory"), ([str(f), *tail], "is not a directory"),
             ([str(link), *tail], "is a symlink"),
             ([str(m.root / "tmp" / "exp2-planning-pilot" / "journals" / "0123456789ab"), *tail],
              "is not a run's journals folder")] \
        + [([str(w), *tail], "is not a run's journals folder") for w in wrong]
    script = getattr(m, which)
    for args, why in cases:
        rc, out = run_pty(["/bin/bash", "-p", str(script), *args], _env())
        assert rc == 1 and "STOP:" in out and why in out, (args, out)
    for w in wrong + [good]:
        assert not (w / "PAUSE").exists()


@pty_ok
def test_a_worktree_finds_its_main_checkout(tmp_path):
    """The scripts run from a worktree accept the main checkout's journals folder, and refuse the worktree's own."""
    m = Main(tmp_path)
    _git(m.root, "add", "-A")
    _git(m.root, "commit", "-q", "-m", "scripts")
    wt = tmp_path / "wt"
    _git(m.root, "worktree", "add", "-q", "--detach", str(wt))
    d = m.journals()
    own = wt / "tmp" / "exp2-confirmatory" / "journals" / "0123456789ab"
    own.mkdir(parents=True)
    rc, out = run_pty(["/bin/bash", "-p", str(wt / "scripts/operator/exp2-pause.sh"), str(own), "network-change"],
                      _env())
    assert rc == 1 and "is not a run's journals folder" in out
    _status(d, runner="ended", in_flight=0, updated=time.time() + 5)
    rc, out = run_pty(["/bin/bash", "-p", str(wt / "scripts/operator/exp2-pause.sh"), str(d), "network-change"],
                      _env())
    assert rc == 0 and "quiescent: safe to change networks" in out, out


@pty_ok
def test_pause_requires_a_reason_from_the_closed_list(tmp_path):
    """abm F5."""
    m = Main(tmp_path)
    d = m.journals()
    for args in ([str(d)], [str(d), "replies-look-odd"], [str(d), ""], [str(d), "Network-Change"],
                 [str(d), "operator-other"]):                 # dropped by the PI, D5-05
        rc, out = run_pty(["/bin/bash", "-p", str(m.pause), *args], _env())
        assert rc == 1 and "STOP:" in out, (args, out)
        assert "never in response to replies, outcomes" in out
        assert not (d / "PAUSE").exists()


STAND_IN = """import json, os, pathlib, sys, time
d = pathlib.Path(sys.argv[1])
end = time.time() + 20
while not (d / "PAUSE").exists() and time.time() < end:
    time.sleep(0.05)
note = json.loads((d / "PAUSE").read_text())
since = time.time()
for n in (2, 2, 1, 1, 0, 0, 0, 0, 0, 0):
    body = dict(paused=True, paused_since=since, in_flight=n, waiting=3, quiescent=(n == 0), runner="running",
                updated=time.time(), pid=os.getpid(), pauses=1, reason=note["reason"])
    (d / ".PAUSE.status.x").write_text(json.dumps(body) + "\\n")
    os.replace(d / ".PAUSE.status.x", d / "PAUSE.status")
    time.sleep(0.05)
"""


@pty_ok
def test_pause_creates_pause_with_its_reason_and_waits_for_quiescence(tmp_path):
    m = Main(tmp_path)
    d = m.journals(kind="exp2-planning-pilot")
    _status(d, paused=False, paused_since=None, in_flight=0, updated=time.time() - 3600)   # an old status
    runner = subprocess.Popen([sys.executable, "-I", "-c", STAND_IN, str(d)])   # a stand-in for the gate
    try:
        rc, out = run_pty(["/bin/bash", "-p", str(m.pause), str(d), "infrastructure"], _env(), timeout=30)
    finally:
        runner.kill()
        runner.wait(5)
    assert rc == 0, out
    assert "PAUSE created" in out and "paused (infrastructure): 2 call(s) in flight" in out
    assert "paused (infrastructure): 0 call(s) in flight" in out
    assert out.rstrip().endswith("quiescent: safe to change networks")
    note = json.loads((d / "PAUSE").read_text())
    assert sorted(note) == ["pid", "reason", "t"] and note["reason"] == "infrastructure"


@pty_ok
def test_pause_ignores_a_stale_ended_status_left_by_an_earlier_run(tmp_path):
    """@security F1: an 'ended' or quiescent status counts only if written after PAUSE was made, on every branch."""
    m = Main(tmp_path)
    d = m.journals()
    _status(d, runner="ended", paused=False, in_flight=0, updated=time.time() - 60)   # the earlier run's
    rc, out = run_pty(["/bin/bash", "-p", str(m.pause), str(d), "network-change"], _env(), timeout=30,
                      ctrl_c_after=b"no fresh PAUSE.status")
    assert "quiescent" not in out and "the runner has ended" not in out, out
    assert "interrupted: PAUSE stays in place" in out and rc != 0 and (d / "PAUSE").is_file()
    # PAUSE exists already (made now), and the stale statuses are older than it: still not quiescent
    os.utime(d / "PAUSE")
    for stale in (dict(runner="ended", in_flight=0), dict(paused=True, in_flight=0, quiescent=True)):
        _status(d, updated=time.time() - 30, paused_since=time.time() - 30, **stale)
        rc, out = run_pty(["/bin/bash", "-p", str(m.pause), str(d), "network-change"], _env(), timeout=30,
                          ctrl_c_after=b"no fresh PAUSE.status")
        assert "PAUSE exists already" in out and "quiescent" not in out, (stale, out)
        assert rc != 0 and (d / "PAUSE").is_file()
    # an 'ended' status written after PAUSE counts: nothing is in flight
    _status(d, runner="ended", in_flight=0, updated=time.time() + 1)
    rc, out = run_pty(["/bin/bash", "-p", str(m.pause), str(d), "network-change"], _env(), timeout=30)
    assert rc == 0 and "the runner has ended" in out, out
    assert out.rstrip().endswith("quiescent: safe to change networks")


@pty_ok
def test_pause_refuses_a_symlinked_pause(tmp_path):
    m = Main(tmp_path)
    d = m.journals()
    (d / "PAUSE").symlink_to(tmp_path / "elsewhere")
    rc, out = run_pty(["/bin/bash", "-p", str(m.pause), str(d), "network-change"], _env())
    assert rc == 1 and "is a symlink" in out


def _paused(m: Main, d: pathlib.Path, ago_h=0.0, **status):
    (d / "PAUSE").write_text(json.dumps({"reason": "network-change", "t": time.time() - ago_h * 3600, "pid": 1}) + "\n")
    _status(d, **dict(dict(snapshot_sha256=m.snapshot_sha), **status))


@pty_ok
def test_resume_refuses_a_run_that_is_not_paused_or_names_no_model(tmp_path):
    """abm F7: the slug and the snapshot come from the run's own PAUSE.status."""
    m = Main(tmp_path)
    d = m.journals()
    env = _env(FAKE_DRIFT_LOG=str(m.log))
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], env)
    assert rc == 1 and "the run is not paused" in out
    (d / "PAUSE").mkdir()
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], env)
    assert rc == 1 and "not a regular file" in out
    (d / "PAUSE").rmdir()
    (d / "PAUSE").write_text("{}\n")
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], env)              # no PAUSE.status at all
    assert rc == 1 and "no readable PAUSE.status" in out, out
    for bad, why in ((dict(slug=None), "names no model slug"), (dict(slug="../../etc"), "names no model slug"),
                     (dict(snapshot_sha256=None), "names no snapshot sha256"),
                     (dict(snapshot_sha256="0" * 64), "is not the one the run uses"),
                     (dict(slug="other/model"), "has no snapshot for other/model")):
        _paused(m, d, **bad)
        rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], env)
        assert rc == 1 and why in out, (bad, out)
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log),
                                                                       RESUME_ACCEPT_DRIFT="yes"))
    assert rc == 1 and "RESUME_ACCEPT_DRIFT must be 1 or unset" in out
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log),
                                                                       RESUME_PI_RULED="yes"))
    assert rc == 1 and "RESUME_PI_RULED must be 1 or unset" in out
    assert (d / "PAUSE").exists() and m.drift_calls() == []                          # no check was run


@pty_ok
def test_resume_checks_the_pinned_endpoint_then_removes_pause(tmp_path):
    m = Main(tmp_path)
    d = m.journals()
    _paused(m, d)
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 0 and "PAUSE removed" in out, out
    assert not (d / "PAUSE").exists()
    assert m.drift_calls() == [repr(["--pinned", SLUG])]                          # the slug of the run's status


@pty_ok
def test_resume_refuses_a_changed_pinned_endpoint_and_keeps_pause(tmp_path):
    """abm F3: a blocking change of the pinned endpoint keeps PAUSE until the PI rules."""
    m = Main(tmp_path)
    d = m.journals()
    _paused(m, d)
    before = (d / "PAUSE").read_text()
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="1"))
    assert rc == 1, out
    assert "REFUSED: the pinned endpoint changed since the snapshot; resume needs the PI's word" in out
    assert (d / "PAUSE").read_text() == before


@pty_ok
def test_resume_accept_drift_is_loud_and_recorded_in_pause_before_removal(tmp_path):
    m = Main(tmp_path)
    d = m.journals()
    _paused(m, d)
    watcher = subprocess.Popen([sys.executable, "-I", "-c", """import pathlib, sys, time
p = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); seen = ""
end = time.time() + 30
while time.time() < end:
    try:
        t = p.read_text()
    except OSError:
        if seen:
            break
        t = ""
    if "resume_accept_drift" in t:
        seen = t
        out.write_text(t)
    time.sleep(0.05)
""", str(d / "PAUSE"), str(tmp_path / "seen.json")])
    try:
        rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)],
                          _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="1", RESUME_ACCEPT_DRIFT="1"), timeout=40)
    finally:
        watcher.wait(40)
    assert rc == 0, out
    assert "!!! RESUME_ACCEPT_DRIFT=1" in out and "the PI has ruled" in out and "PAUSE removed" in out
    assert not (d / "PAUSE").exists()
    seen = json.loads((tmp_path / "seen.json").read_text())
    assert seen["resume_accept_drift"] is True and seen["reason"] == "network-change"
    assert "BLOCKING" in seen["drift"] and isinstance(seen["accepted_at"], float)


LONG = "REFUSED: the pause is longer than 24 hours; resume needs the PI's word"


@pty_ok
def test_resume_refuses_a_pause_longer_than_24_hours_and_still_runs_the_drift_check(tmp_path):
    """The PI, D5-06: a pause longer than the run's pi_word_after_hours keeps PAUSE; the drift check still runs."""
    m = Main(tmp_path)
    d = m.journals()
    _paused(m, d, ago_h=25, pi_word_after_hours=24)
    before = (d / "PAUSE").read_text()
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 1 and LONG in out and "RESUME_PI_RULED=1" in out, out
    assert (d / "PAUSE").read_text() == before and m.drift_calls() == [repr(["--pinned", SLUG])]
    _paused(m, d, ago_h=23, pi_word_after_hours=24)                 # shorter: resumes
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 0 and "REFUSED" not in out and not (d / "PAUSE").exists(), out


@pty_ok
def test_resume_measures_the_pause_from_the_runners_paused_since_too(tmp_path):
    """Fix 6: rewriting PAUSE (a fresh "t") cannot shorten the pause: the earlier of t and paused_since counts."""
    m = Main(tmp_path)
    d = m.journals()
    _paused(m, d, paused_since=time.time() - 25 * 3600, pi_word_after_hours=24)    # PAUSE's t is now
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 1 and LONG in out and (d / "PAUSE").exists(), out
    _paused(m, d, ago_h=25, paused_since=time.time(), pi_word_after_hours=24)      # t earlier than paused_since
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 1 and LONG in out and (d / "PAUSE").exists(), out
    (d / "PAUSE").write_text("{}\n")                                                # no t: the mtime, now
    _status(d, snapshot_sha256=m.snapshot_sha, paused_since=time.time() - 25 * 3600, pi_word_after_hours=24)
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 1 and LONG in out and (d / "PAUSE").exists(), out


@pty_ok
def test_resume_takes_the_pi_word_limit_from_the_run_first(tmp_path):
    """The run's own PAUSE.status decides; this checkout's configuration only when the run reports none."""
    m = Main(tmp_path)
    d = m.journals()
    cfg = m.root / "Projects" / "AgenticCapital" / "experiment2" / "config" / "experiment2_v0.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({"llm": {"pause": {"pi_word_after_hours": 48}}}))
    _paused(m, d, ago_h=2, pi_word_after_hours=1)                   # the run's 1 h, not the checkout's 48 h
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 1 and "REFUSED: the pause is longer than 1 hours" in out and "the run's PAUSE.status" in out, out
    _paused(m, d, ago_h=30)                                         # no value from the run: the checkout's 48 h
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 0 and "this checkout's configuration" in out and not (d / "PAUSE").exists(), out
    cfg.unlink()
    _paused(m, d, ago_h=30)                                         # neither: 24 h
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 1 and LONG in out and "the default" in out, out
    _paused(m, d, pi_word_after_hours="24")
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0"))
    assert rc == 1 and "malformed pi_word_after_hours" in out and (d / "PAUSE").exists(), out


@pty_ok
def test_resume_pi_ruled_is_loud_recorded_and_the_drift_refusal_still_stands(tmp_path):
    m = Main(tmp_path)
    d = m.journals()
    _paused(m, d, ago_h=30, pi_word_after_hours=24)
    before = (d / "PAUSE").read_text()
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)],                       # the endpoint changed too
                      _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="1", RESUME_PI_RULED="1"))
    assert rc == 1 and "!!! RESUME_PI_RULED=1" in out and "REFUSED: the pinned endpoint changed" in out, out
    assert (d / "PAUSE").read_text() == before
    watcher = subprocess.Popen([sys.executable, "-I", "-c", """import pathlib, sys, time
p = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); seen = ""
end = time.time() + 30
while time.time() < end:
    try:
        t = p.read_text()
    except OSError:
        if seen:
            break
        t = ""
    if "resume_pi_ruled" in t:
        seen = t
        out.write_text(t)
    time.sleep(0.05)
""", str(d / "PAUSE"), str(tmp_path / "seen.json")])
    try:
        rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)],
                          _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="0", RESUME_PI_RULED="1"), timeout=40)
    finally:
        watcher.wait(40)
    assert rc == 0 and "!!! RESUME_PI_RULED=1" in out and "the PI has ruled" in out and "PAUSE removed" in out, out
    assert "resume_accept_drift" not in (tmp_path / "seen.json").read_text()
    seen = json.loads((tmp_path / "seen.json").read_text())
    assert seen["resume_pi_ruled"] is True and seen["reason"] == "network-change"
    assert isinstance(seen["pi_ruled_at"], float) and seen["pause_s"] > 29 * 3600
    assert len(m.drift_calls()) == 2                                 # the drift check ran both times


@pty_ok
def test_resume_retries_a_failed_check_and_ctrl_c_keeps_pause(tmp_path):
    m = Main(tmp_path)
    d = m.journals()
    _paused(m, d)
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(FAKE_DRIFT_LOG=str(m.log), FAKE_DRIFT_RC="2"),
                      timeout=60, ctrl_c_after=b"attempt 1 failed")
    assert "attempt 1 failed (the check exited 2)" in out and "interrupted: PAUSE stays in place" in out, out
    assert rc != 0 and (d / "PAUSE").exists()


@pty_ok
def test_the_real_drift_check_fails_unchecked_offline(tmp_path):
    """The exit status exp2-resume.sh relies on: with the provider unreachable (a refused local proxy, so nothing
    leaves the machine), the real check exits 2 (unchecked), which the script retries; it never reports clean."""
    proxy = "http://127.0.0.1:9"
    env = _env(HTTPS_PROXY=proxy, https_proxy=proxy, HTTP_PROXY=proxy, http_proxy=proxy, ALL_PROXY=proxy,
               all_proxy=proxy)
    r = subprocess.run([sys.executable, "-I", str(DRIFT), "--pinned", SLUG], capture_output=True, text=True, env=env,
                       timeout=60, stdin=subprocess.DEVNULL)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "not checked" in r.stdout


def test_the_scripts_read_no_key():
    for script in (PAUSE_SH, RESUME_SH):
        text = script.read_text()
        assert ".env" not in text.replace("never opens .env", ""), script
        assert "OPENROUTER_API_KEY" not in text and "Authorization" not in text.replace(
            "sends no Authorization header", ""), script


def test_production_timings_are_unchanged(R):
    """The tests set the intervals lower; the production defaults stay: the runner polls once a second, exp2-pause.sh
    reads the status every 0.5 s, exp2-resume.sh retries every 10 s and waits 3 s for an override to be recorded."""
    assert R["production_poll_s"] == 1.0
    assert 'WAIT_S="${EXP2_PAUSE_WAIT_S:-0.5}"' in PAUSE_SH.read_text()
    text = RESUME_SH.read_text()
    assert 'RETRY_S="${EXP2_RESUME_RETRY_S:-10}"' in text and 'SETTLE_S="${EXP2_RESUME_SETTLE_S:-3}"' in text


@pty_ok
def test_the_scripts_refuse_a_malformed_interval(tmp_path):
    m = Main(tmp_path)
    d = m.journals()
    rc, out = run_pty(["/bin/bash", "-p", str(m.pause), str(d), "network-change"], _env(EXP2_PAUSE_WAIT_S="1;x"))
    assert rc == 1 and "EXP2_PAUSE_WAIT_S must be a number" in out and not (d / "PAUSE").exists()
    rc, out = run_pty(["/bin/bash", "-p", str(m.resume), str(d)], _env(EXP2_RESUME_RETRY_S="-1"))
    assert rc == 1 and "must be numbers of seconds" in out
