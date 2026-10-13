"""T4-9: the shared LLM gateway (serve/llm_gateway.py) against @security's placement review, condition by condition
(docs/reviews/llm-gateway-placement-2026-10-12.security-review.md).

Offline and fast: every session uses augment.sealed.ScriptedBackend (or a test factory returning one); the sealed
OpenRouter backend is never constructed; no network; no .env or real secret is read. Keys are fake values built at
runtime. The gateway runs in a background thread on a real Unix-domain socket in a short temporary directory, and the
client is the real augment.gateway_client.GatewayClient. One test runs the `python -m serve.llm_gateway` entry point
as a subprocess (restart persistence, no TCP listener).
"""
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time

import pytest

from augment import AskError
from augment import gateway_client as G
from augment import sealed
from augment.sealed import ScriptedBackend
from serve import llm_gateway as LG

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HANDLE_A = "h-" + "a" * 30
HANDLE_B = "h-" + "b" * 30
HANDLE_R = "h-" + "r" * 30
LIMITS = {"run_call_cap": 100, "spend_ceiling_microusd": 10_000_000, "call_cost_microusd": 1000, "concurrency": 4,
          "max_request_bytes": 65536, "timeout_s": 5}


def _live(name, handle, replies=("ok",) * 50, budget=50, agent_budget=10, caveats=None, meta=None):
    b = {"kind": "scripted", "replies": list(replies)}
    if meta is not None:
        b["meta"] = meta
    return {"name": name, "handle_sha256": LG.handle_sha256(handle), "mode": "live", "budget": budget,
            "agent_budget": agent_budget, "caveats": caveats or {"max_prompt_len": 10_000}, "backend": b}


@pytest.fixture
def tmp():
    d = tempfile.mkdtemp(prefix="gw", dir="/tmp")              # short: AF_UNIX paths are limited to ~104 bytes
    yield d
    shutil.rmtree(d, ignore_errors=True)


def _cfg(tmp, sessions, **limits):
    return {"socket_dir": os.path.join(tmp, "s"), "state_db": os.path.join(tmp, "state.sqlite"),
            "journal": os.path.join(tmp, "journal.jsonl"), "allowed_uid": os.getuid(),
            "limits": dict(LIMITS, **limits), "sessions": sessions}


def _ask(gw, handle, aid, oid, prompt):
    return G.GatewayClient(gw.socket_path, handle, timeout=10).ask(aid, oid, G.prompt_sha256(prompt), prompt)


def _raw(gw, payload: bytes) -> dict:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(10)
        s.connect(gw.socket_path)
        s.sendall(payload)
        buf = b""
        while not buf.endswith(b"\n"):
            c = s.recv(65536)
            if not c:
                break
            buf += c
    return json.loads(buf)


def _journal(tmp):
    with open(os.path.join(tmp, "journal.jsonl")) as f:
        return [json.loads(x) for x in f if x.strip()]


@pytest.fixture
def started():
    gws = []

    def go(cfg, **kw):
        gw = LG.Gateway(cfg, **kw).start()
        gws.append(gw)
        return gw
    yield go
    for gw in gws:
        gw.close()


def _backend(gw, name):
    return gw._session_named(name).manager._backend._backend          # TimeoutBackend -> ScriptedBackend


# ------------------------------------------------------------------------------------------------ end to end
def test_end_to_end_scripted_session_through_the_real_socket(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A, replies=["7", "8"], meta={"tokens_in": 3})]))
    r1 = _ask(gw, HANDLE_A, 3, 41, "You are a buyer...")
    r2 = _ask(gw, HANDLE_A, "trader-x", 42, "another prompt")
    assert r1.is_ok and r1.value == "7" and r1.meta == {"tokens_in": 3}
    assert r2.is_ok and r2.value == "8"
    recs = [r for r in _journal(tmp) if r["j"] in ("req", "recv")]
    assert [r["j"] for r in recs] == ["req", "recv", "req", "recv"]
    assert recs[0]["session"] == "run-a" and recs[0]["aid"] == 3 and recs[0]["oid"] == 41
    assert recs[1]["reply"] == "7" and recs[3]["rid"] == recs[2]["rid"] == 2
    assert _ask(gw, "h-unknown", 3, 43, "x").error.kind == AskError.REFUSED


# ------------------------------------------------------------------------------------------------ condition 1
def test_c1_socket_dir_0700_socket_0600_unix_only(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A)]))
    assert stat.S_IMODE(os.stat(os.path.dirname(gw.socket_path)).st_mode) == 0o700
    st = os.stat(gw.socket_path)
    assert stat.S_ISSOCK(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o600
    assert gw._server.socket.family == socket.AF_UNIX
    G.check_socket_directory(gw.socket_path)                       # the client's own check passes


def test_c1_refuses_an_unsafe_socket_dir(tmp):
    os.mkdir(os.path.join(tmp, "s"), 0o755)
    os.chmod(os.path.join(tmp, "s"), 0o755)
    gw = LG.Gateway(_cfg(tmp, [_live("run-a", HANDLE_A)]))
    try:
        with pytest.raises(LG.GatewayConfigError, match="mode 755"):
            gw.bind()
    finally:
        gw.close()
    os.rmdir(os.path.join(tmp, "s"))
    os.symlink(tmp, os.path.join(tmp, "s"))
    gw = LG.Gateway(_cfg(tmp, [_live("run-a", HANDLE_A)]))
    try:
        with pytest.raises(LG.GatewayConfigError, match="symbolic link"):
            gw.bind()
    finally:
        gw.close()


def test_c1_the_module_never_opens_an_inet_socket():
    src = open(os.path.join(REPO, "serve", "llm_gateway.py")).read()
    assert "AF_INET" not in src and "TCPServer" not in src and "HTTPServer" not in src


# ------------------------------------------------------------------------------------------------ condition 2
def test_c2_peer_credentials_are_read_and_audited(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A)]))
    assert _ask(gw, HANDLE_A, 1, 1, "p").is_ok
    ask = [e for e in gw.audit.events() if e["event"] == "ask"][0]["detail"]
    assert ask["uid"] == os.getuid() and ask["pid"] == os.getpid()


def test_c2_a_non_matching_uid_is_refused_and_audited(tmp, started):
    cfg = _cfg(tmp, [_live("run-a", HANDLE_A)])
    cfg["allowed_uid"] = os.getuid() + 1
    gw = started(cfg)
    r = _ask(gw, HANDLE_A, 1, 1, "p")
    assert r.error.kind == AskError.REFUSED and r.error.reason == "peer not allowed"
    ev = [e for e in gw.audit.events() if e["event"] == "peer-refused"][0]["detail"]
    assert ev == {"uid": os.getuid(), "pid": os.getpid()}
    assert _backend(gw, "run-a").prompts == [] and not [r for r in _journal(tmp) if r["j"] == "req"]


# ------------------------------------------------------------------------------------------------ condition 3
def test_c3_a_closed_request_shape(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A)]))
    p = "prompt"
    good = {"session": HANDLE_A, "aid": 1, "oid": 1, "ps": G.prompt_sha256(p), "prompt": p}
    assert _raw(gw, json.dumps(good).encode() + b"\n")["ok"] is True
    for bad in (dict(good, model="gpt-x"), dict(good, temperature=0.9), dict(good, key="k"),
                {k: v for k, v in good.items() if k != "oid"}, dict(good, ps="0" * 64)):
        r = _raw(gw, json.dumps(bad).encode() + b"\n")
        assert r == {"ok": False, "error": {"kind": "refused", "reason": "malformed request"}}
    assert _raw(gw, b"not json\n")["error"]["kind"] == "refused"
    assert len(_backend(gw, "run-a").prompts) == 1


# ------------------------------------------------------------------------------------------------ condition 4
def test_c4_one_attenuated_handle_per_agent_with_finite_budget_and_caveats(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A, agent_budget=2,
                                  caveats={"max_prompt_len": 20, "deny_substring": ["FORBIDDEN"]})]))
    assert _ask(gw, HANDLE_A, 1, 1, "a").is_ok and _ask(gw, HANDLE_A, 1, 2, "b").is_ok
    assert _ask(gw, HANDLE_A, 1, 3, "c").error.kind == AskError.RATE_LIMITED    # agent 1's budget is spent
    assert _ask(gw, HANDLE_A, 2, 4, "d").is_ok                                    # agent 2 has its own
    assert _ask(gw, HANDLE_A, 2, 5, "x" * 21).error.kind == AskError.REFUSED      # caveat: prompt length
    assert _ask(gw, HANDLE_A, 2, 6, "a FORBIDDEN b").error.kind == AskError.REFUSED
    s = gw._session_named("run-a")
    assert set(s.access) == {"i:1", "i:2"} and len(s.manager._budget) == 2


def test_c4_budgets_and_caveats_are_required(tmp):
    for drop in ("agent_budget", "budget", "caveats"):
        s = _live("run-a", HANDLE_A)
        del s[drop]
        with pytest.raises(LG.GatewayConfigError, match="missing"):
            LG.validate_config(_cfg(tmp, [s]))
    with pytest.raises(LG.GatewayConfigError):
        LG.validate_config(_cfg(tmp, [_live("run-a", HANDLE_A, agent_budget=0)]))
    with pytest.raises(LG.GatewayConfigError, match="missing"):
        LG.validate_config(_cfg(tmp, [_live("run-a", HANDLE_A, caveats={"deny_substring": ["x"]})]))


def test_c4_revocation_is_durable_across_a_restart(tmp, started):
    cfg = _cfg(tmp, [_live("run-a", HANDLE_A), _live("run-b", HANDLE_B, agent_budget=1)])
    gw = started(cfg)
    assert _ask(gw, HANDLE_A, 1, 1, "p").is_ok and _ask(gw, HANDLE_B, 1, 1, "p").is_ok
    gw.revoke_session("run-a")
    gw.revoke_agent("run-b", 2)
    assert _ask(gw, HANDLE_A, 1, 2, "p").error.reason == "capability revoked"
    gw.close()
    gw2 = started(cfg)                                                  # a restart, on the same store
    assert _ask(gw2, HANDLE_A, 1, 3, "p").error.reason == "capability revoked"
    assert _ask(gw2, HANDLE_B, 2, 3, "p").error.reason == "capability revoked"
    assert _ask(gw2, HANDLE_B, 1, 4, "p").error.kind == AskError.RATE_LIMITED   # a spent budget stays spent
    assert _ask(gw2, HANDLE_B, 3, 5, "p").is_ok
    assert _backend(gw2, "run-a").prompts == []


# ------------------------------------------------------------------------------------------------ condition 5
def test_c5_the_request_is_on_disk_before_the_backend_is_called(tmp, started):
    seen = []
    path = os.path.join(tmp, "journal.jsonl")

    def answer(prompt):
        with open(path) as f:                                           # read from disk, by another file handle
            recs = [json.loads(x) for x in f if x.strip()]
        seen.append(recs[-1])
        return "ok"

    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A)]),
                 backend_factory=lambda spec, load_key: ScriptedBackend(answer))
    p = "the prompt"
    assert _ask(gw, HANDLE_A, 5, 9, p).is_ok
    assert seen[0]["j"] == "req" and seen[0]["ps"] == G.prompt_sha256(p) and seen[0]["oid"] == 9
    recs = _journal(tmp)
    i = next(k for k, r in enumerate(recs) if r["j"] == "req")
    assert recs[i + 1] == {"j": "recv", "rid": recs[i]["rid"], "reply": "ok", "meta": None}


def test_c5_a_failed_journal_write_refuses_the_call(tmp, started, monkeypatch):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A)]))
    before = len(_journal(tmp))

    def boom(fd):
        raise OSError("disk full")
    monkeypatch.setattr(LG.os, "fsync", boom)
    r = _ask(gw, HANDLE_A, 1, 1, "p")
    monkeypatch.undo()
    assert r.error.kind == AskError.REFUSED and r.error.reason == "journal write failed"
    assert _backend(gw, "run-a").prompts == []                          # the call was never made
    assert gw._run_calls == 0 and gw._spend == 0                        # and nothing was charged
    assert len([x for x in _journal(tmp)[before:] if x["j"] == "recv"]) == 0


# ------------------------------------------------------------------------------------------------ condition 6
def test_c6_a_replay_session_never_falls_through_to_live(tmp, started):
    rec_tmp = tempfile.mkdtemp(prefix="gr", dir="/tmp")
    try:
        gw = started(_cfg(rec_tmp, [_live("run-a", HANDLE_A, replies=["42"])]))
        assert _ask(gw, HANDLE_A, 1, 7, "recorded prompt").value == "42"
        gw.close()
        replay = {"name": "replay-a", "handle_sha256": LG.handle_sha256(HANDLE_R), "mode": "replay",
                  "recording": {"journal": os.path.join(rec_tmp, "journal.jsonl"), "session": "run-a"}}
        gw2 = started(_cfg(tmp, [replay, _live("live-b", HANDLE_B)]))
        assert _ask(gw2, HANDLE_R, 1, 7, "recorded prompt").value == "42"
        miss = _ask(gw2, HANDLE_R, 1, 8, "never recorded")
        assert miss.error.kind == AskError.REFUSED and miss.error.reason.startswith("replay: no recording")
        assert _ask(gw2, HANDLE_R, 1, 7, "a different prompt").error.kind == AskError.REFUSED
        s = gw2._session_named("replay-a")
        assert s.manager is None                                         # structurally no backend to fall to
        assert _backend(gw2, "live-b").prompts == []
        assert not [r for r in _journal(tmp) if r["j"] == "req"]
    finally:
        shutil.rmtree(rec_tmp, ignore_errors=True)


def test_c6_a_replay_session_cannot_carry_a_backend(tmp):
    bad = {"name": "r", "handle_sha256": LG.handle_sha256(HANDLE_R), "mode": "replay",
           "recording": {"journal": "j", "session": "s"}, "backend": {"kind": "scripted", "replies": []}}
    with pytest.raises(LG.GatewayConfigError, match="unknown keys"):
        LG.validate_config(_cfg(tmp, [bad]))


# ------------------------------------------------------------------------------------------------ condition 7
def _sealed_session():
    return {"name": "run-s", "handle_sha256": LG.handle_sha256(HANDLE_A), "mode": "live", "budget": 5,
            "agent_budget": 5, "caveats": {"max_prompt_len": 100},
            "backend": {"kind": "sealed", "profile": {"model": "m"}, "secret_id": "openrouter"}}


class FakeProvider:
    def __init__(self, value):
        self.value, self.reads = value, []

    def get(self, secret_id):
        self.reads.append(secret_id)
        return self.value


def test_c7_a_ci_run_refuses_the_sealed_backend_before_any_key(tmp, monkeypatch):
    monkeypatch.setenv("CI", "true")
    cfg = _cfg(tmp, [_sealed_session()])
    cfg["secrets"] = {"provider": "systemd-creds"}
    prov = FakeProvider("fake-" + "k" * 20)
    with pytest.raises(sealed.SealedBackendRefused):
        LG.Gateway(cfg, secret_provider=prov)
    assert prov.reads == []
    with pytest.raises(sealed.SealedBackendRefused):                     # the sealed recipe refuses on its own too
        sealed.sealed_backend({"model": "m"})


# ------------------------------------------------------------------------------------------------ condition 8
def test_c8_every_limit_must_be_set(tmp):
    for k in LIMITS:
        cfg = _cfg(tmp, [_live("run-a", HANDLE_A)])
        del cfg["limits"][k]
        with pytest.raises(LG.GatewayConfigError, match="missing"):
            LG.validate_config(cfg)


def test_c8_per_session_budget(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A, budget=2)]))
    assert _ask(gw, HANDLE_A, 1, 1, "p").is_ok and _ask(gw, HANDLE_A, 2, 2, "p").is_ok
    r = _ask(gw, HANDLE_A, 3, 3, "p")
    assert r.error.kind == AskError.RATE_LIMITED and r.error.reason == "session budget"


def test_c8_run_call_cap_across_sessions(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A), _live("run-b", HANDLE_B)], run_call_cap=2))
    assert _ask(gw, HANDLE_A, 1, 1, "p").is_ok and _ask(gw, HANDLE_B, 1, 1, "p").is_ok
    assert _ask(gw, HANDLE_A, 1, 2, "p").error.reason == "run call cap"


def test_c8_global_spend_ceiling_uses_the_reported_cost(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A, meta={"cost": 0.003})],
                      spend_ceiling_microusd=5000, call_cost_microusd=1000))
    assert _ask(gw, HANDLE_A, 1, 1, "p").is_ok and gw._spend == 3000
    assert _ask(gw, HANDLE_A, 1, 2, "p").is_ok and gw._spend == 6000
    assert _ask(gw, HANDLE_A, 1, 3, "p").error.reason == "spend ceiling"


def test_c8_counters_survive_a_restart(tmp, started):
    cfg = _cfg(tmp, [_live("run-a", HANDLE_A, budget=2)], run_call_cap=3)
    gw = started(cfg)
    assert _ask(gw, HANDLE_A, 1, 1, "p").is_ok and _ask(gw, HANDLE_A, 1, 2, "p").is_ok
    gw.close()
    gw2 = started(cfg)
    assert gw2._run_calls == 2 and _ask(gw2, HANDLE_A, 1, 3, "p").error.reason == "session budget"


def test_c8_concurrency_cap(tmp, started):
    entered, release = threading.Event(), threading.Event()

    def slow(prompt):
        entered.set()
        release.wait(10)
        return "slow"

    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A), _live("run-b", HANDLE_B)], concurrency=1),
                 backend_factory=lambda spec, load_key: ScriptedBackend(slow))
    out = {}
    t = threading.Thread(target=lambda: out.setdefault("a", _ask(gw, HANDLE_A, 1, 1, "p")))
    t.start()
    assert entered.wait(10)
    r = _ask(gw, HANDLE_B, 1, 1, "p")
    assert r.error.kind == AskError.RATE_LIMITED and r.error.reason == "concurrency cap"
    release.set()
    t.join(10)
    assert out["a"].is_ok
    assert _ask(gw, HANDLE_B, 1, 2, "p").is_ok                          # the slot is free again


def test_c8_request_size_limit(tmp, started):
    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A)], max_request_bytes=300))
    assert _ask(gw, HANDLE_A, 1, 1, "x" * 50).is_ok
    r = _ask(gw, HANDLE_A, 1, 2, "x" * 400)
    assert r.error.kind == AskError.REFUSED and r.error.reason == "request too large"
    assert len(_backend(gw, "run-a").prompts) == 1


def test_c8_backend_timeout(tmp, started):
    def hang(prompt):
        time.sleep(1.0)
        return "late"

    gw = started(_cfg(tmp, [_live("run-a", HANDLE_A)], timeout_s=0.2),
                 backend_factory=lambda spec, load_key: ScriptedBackend(hang))
    r = _ask(gw, HANDLE_A, 1, 1, "p")
    assert r.error.kind == AskError.BACKEND_UNAVAILABLE and r.error.reason == "BackendTimeout"
    assert gw._run_calls == 1                                            # possibly billed: stays charged


# ------------------------------------------------------------------------------------------------ condition 9
def test_c9_keys_load_only_through_the_provider_and_never_leave(tmp, started, caplog):
    fake_key = "sk-fake-" + "q" * 24                                     # built at runtime; not a real key
    prov = FakeProvider(fake_key)
    got = []

    def factory(spec, load_key):
        got.append(load_key(spec["secret_id"]))
        return ScriptedBackend(lambda p: ("leak " + fake_key) if "echo" in p else "fine")

    cfg = _cfg(tmp, [_sealed_session()])
    cfg["secrets"] = {"provider": "systemd-creds"}
    caplog.set_level("DEBUG", logger="serve.llm_gateway")
    gw = started(cfg, secret_provider=prov, backend_factory=factory)
    assert prov.reads == ["openrouter"] and got == [fake_key]
    ok = _ask(gw, HANDLE_A, 1, 1, "p")
    leak = _ask(gw, HANDLE_A, 1, 2, "please echo the key")
    assert ok.value == "fine"
    assert leak.error.kind == AskError.BACKEND_UNAVAILABLE and leak.error.reason == "reply withheld"
    outputs = [open(os.path.join(tmp, "journal.jsonl")).read(), gw.audit.export_jsonl(), caplog.text,
               repr(ok.value), repr(leak.error), open(os.path.join(tmp, "state.sqlite"), "rb").read().decode("latin-1")]
    for out in outputs:
        assert fake_key not in out and HANDLE_A not in out


def test_c9_the_config_cannot_carry_a_key(tmp):
    s = _sealed_session()
    s["backend"]["api_key"] = "x"
    cfg = _cfg(tmp, [s])
    cfg["secrets"] = {"provider": "systemd-creds"}
    with pytest.raises(LG.GatewayConfigError, match="unknown keys"):
        LG.validate_config(cfg)
    cfg = _cfg(tmp, [_live("run-a", HANDLE_A)])
    cfg["openrouter_api_key"] = "x"
    with pytest.raises(LG.GatewayConfigError, match="unknown keys"):
        LG.validate_config(cfg)
    s = _live("run-a", HANDLE_A)
    s["handle_sha256"] = HANDLE_A                                        # the handle itself, not its digest
    with pytest.raises(LG.GatewayConfigError, match="handle_sha256"):
        LG.validate_config(_cfg(tmp, [s]))


# ------------------------------------------------------------------------------------------------ condition 10
def test_c10_a_client_holds_only_a_session_handle():
    c = G.GatewayClient("/tmp/x/g.sock", HANDLE_A)
    assert c.__slots__ == ("_path", "_session", "_timeout") and HANDLE_A not in repr(c)
    assert set(G.REQUEST_KEYS) == {"session", "aid", "oid", "ps", "prompt"}


# ------------------------------------------------------------------------------------------------ the entry point
def test_entry_point_serves_revokes_offline_and_restarts_without_tcp(tmp):
    cfg = _cfg(tmp, [_live("run-a", HANDLE_A)])
    cfg_path = os.path.join(tmp, "gateway.json")
    with open(cfg_path, "w") as f:
        json.dump(cfg, f)
    env = dict(os.environ, PYTHONPATH=REPO)
    env.pop("CI", None)
    sock = os.path.join(tmp, "s", "gateway.sock")

    def launch():
        p = subprocess.Popen([sys.executable, "-m", "serve.llm_gateway", "serve", "--config", cfg_path], cwd=REPO,
                             env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(200):
            if os.path.exists(sock):
                return p
            if p.poll() is not None:
                raise AssertionError(p.stderr.read().decode())
            time.sleep(0.05)
        p.kill()
        raise AssertionError("the gateway did not start")

    def ask(oid):
        return G.GatewayClient(sock, HANDLE_A, timeout=10).ask(1, oid, G.prompt_sha256("p"), "p")

    p = launch()
    try:
        assert ask(1).is_ok
        lsof = shutil.which("lsof") or ("/usr/sbin/lsof" if os.path.exists("/usr/sbin/lsof") else None)
        if lsof:
            out = subprocess.run([lsof, "-a", "-p", str(p.pid), "-iTCP", "-iUDP"], capture_output=True, text=True)
            assert out.stdout.strip() == ""                              # condition 1: no TCP (or UDP) socket
        r = subprocess.run([sys.executable, "-m", "serve.llm_gateway", "revoke", "--config", cfg_path,
                            "--session", "run-a"], cwd=REPO, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        assert ask(2).error.reason == "capability revoked"              # reaches the running gateway at once
    finally:
        p.terminate()
        p.wait(10)
    assert not os.path.exists(sock)
    p = launch()
    try:
        assert ask(3).error.reason == "capability revoked"              # and survives the restart
    finally:
        p.terminate()
        p.wait(10)
    stderr = p.stderr.read().decode()
    assert HANDLE_A not in stderr


def test_new_handle_prints_a_handle_and_its_digest():
    r = subprocess.run([sys.executable, "-m", "serve.llm_gateway", "new-handle"], cwd=REPO, capture_output=True,
                       text=True, env=dict(os.environ, PYTHONPATH=REPO))
    out = json.loads(r.stdout)
    assert LG.handle_sha256(out["handle"]) == out["handle_sha256"]
