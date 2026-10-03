"""Offline tests of experiments/harness/k2_preflight.py (zero spend, no real key, no .env read, no network): the
formula cap refuses before the transport, the key never reaches the evidence, the evidence holds parsed meta only,
and the dry run makes no call."""
import gzip
import json
import pathlib

import pytest

from augment.backends import uniformity as U
from experiments.harness import k2_preflight as K

FAKE_KEY = "sk-or-v1-FAKE0123456789abcdefFAKEKEY"


@pytest.fixture()
def manifest():
    return U.load_manifest(K.MANIFEST)


class FakeTransport:
    """Records every call; answers like OpenRouter chat / decisions. `echo_key` plants the key in the response."""

    def __init__(self, echo_key=False, status=200):
        self.calls = []
        self.echo_key, self.status = echo_key, status

    def __call__(self, url, body, headers, key, timeout):
        self.calls.append({"url": url, "headers": dict(headers), "key": key})
        leak = f" {key}" if self.echo_key else ""
        if self.status != 200:
            return self.status, json.dumps({"error": {"code": self.status,
                                                      "message": f"bad param top_k{leak} Bearer {key}"}}).encode()
        if url == K.OR.DECISIONS_URL:
            return 200, json.dumps({"provider": "TypeSafe", "model": "typesafe/jev-1.13-20260917",
                                    "answers": {"choice": {"choice": "12", "probabilities": {"12": 0.9}}},
                                    "usage": {"input_tokens": 1400, "cost": 0.00006}}).encode()
        b = json.loads(body)
        return 200, json.dumps({
            "id": "gen-1", "model": b["model"] + leak, "system_fingerprint": "fp_x",
            "choices": [{"message": {"content": "12", "reasoning": None}}],
            "usage": {"prompt_tokens": 790, "completion_tokens": 1, "cost": 0.00001,
                      "completion_tokens_details": {"reasoning_tokens": 0}},
            "openrouter_metadata": {"attempts": [{"provider": "DeepInfra", "status": 200}]}}).encode()


def _read(evdir):
    gz, md = K.evidence_paths(evdir)
    return gzip.decompress(gz.read_bytes()).decode(), md.read_text()


# ------------------------------------------------------------------------------------------ the cap
def test_cap_refuses_before_the_transport(manifest, tmp_path):
    t = FakeTransport()
    rows = K.planned_worst(K.plan(manifest, ["claude-haiku-4.5"]))
    out = K.run_live(manifest, FAKE_KEY, t, evidence_dir=tmp_path, only=["claude-haiku-4.5"],
                     cap=rows[0][3] * 0.5)                  # below one call's worst case
    assert t.calls == []                                    # the transport was never touched
    assert "would exceed" in out["stopped"] and out["committed_usd"] == 0


def test_cap_stops_midway_and_retries_count(manifest, tmp_path):
    t = FakeTransport(status=503)                           # retryable: each call uses 2 attempts
    rows = K.planned_worst(K.plan(manifest, ["llama-3.1-8b"]))
    out = K.run_live(manifest, FAKE_KEY, t, evidence_dir=tmp_path, only=["llama-3.1-8b"],
                     cap=rows[0][3] * 3.5)                  # room for 3 attempts, not 4
    assert len(t.calls) == 3 and "would exceed" in out["stopped"]
    assert out["committed_usd"] <= out["cap_usd"] + 1e-12


def test_no_retry_after_a_4xx(manifest, tmp_path):
    t = FakeTransport(status=400)
    out = K.run_live(manifest, FAKE_KEY, t, evidence_dir=tmp_path, only=["llama-3.1-8b"])
    assert len(t.calls) == 4 and out["stopped"] is None     # 4 calls, 1 attempt each
    a = out["models"][0]["summary"]["answers"]["P1"]
    assert a["accepted_without_400"] == "no"


def test_formula_cap_and_ceiling(manifest):
    rows = K.planned_worst(K.plan(manifest))
    assert K.cap_for(rows) == pytest.approx(min(2 * sum(r[3] for r in rows), 0.30))
    assert K.cap_for([("m", 0, "f", 1.0)]) == 0.30
    per_model = {}
    for m, *_ in rows:
        per_model[m] = per_model.get(m, 0) + 1
    assert per_model.pop("jev-1.13") == 1 and set(per_model.values()) == {4}
    with pytest.raises(SystemExit):
        K.Budget(0.31)


def test_guarded_transport_refuses_without_a_reservation():
    b = K.Budget(0.01)
    t = K.guarded(FakeTransport(), b, K.Probe())
    with pytest.raises(K.OR.BackendError, match="no spend reservation"):
        t(K.OR.CHAT_URL, b"{}", {}, None, 1)


# ------------------------------------------------------------------------------------------ evidence
def test_key_never_appears_in_the_evidence(manifest, tmp_path):
    t = FakeTransport(echo_key=True)
    K.run_live(manifest, FAKE_KEY, t, evidence_dir=tmp_path, only=["llama-3.1-8b", "jev-1.13"])
    assert t.calls and all(c["key"] == FAKE_KEY for c in t.calls)     # passed as key=, through the transport
    assert all("Authorization" not in c["headers"] for c in t.calls)
    text, md = _read(tmp_path)
    assert FAKE_KEY not in text and FAKE_KEY not in md
    t4 = FakeTransport(echo_key=True, status=400)
    d2 = tmp_path / "err"
    K.run_live(manifest, FAKE_KEY, t4, evidence_dir=d2, only=["llama-3.1-8b"])
    text, md = _read(d2)
    assert FAKE_KEY not in text and FAKE_KEY not in md and "bad param top_k" in text


def test_evidence_holds_meta_only(manifest, tmp_path):
    K.run_live(manifest, FAKE_KEY, FakeTransport(), evidence_dir=tmp_path, only=["mistral-small-3.2-24b-instruct", "jev-1.13"])
    text, md = _read(tmp_path)
    ev = json.loads(text)
    assert set(ev) == {"schema", "date", "run_seed", "condition", "manifest_sha256", "cap_usd", "ceiling_usd",
                       "planned_worst_case_usd", "estimates_note", "models", "stopped", "committed_usd",
                       "actual_spend_usd"}
    for m in ev["models"]:
        for c in m["calls"]:
            assert set(c["meta"]) <= set(K.META_FIELDS)
            assert set(c) <= {"call_number", "kind", "prompt_file", "prompt_sha256", "attempts", "reserved_usd",
                              "errors", "ok", "meta", "verdict", "derived", "actual_cost_usd"}
    for banned in ("headers", "argv", "environ", "Traceback", "Authorization", str(pathlib.Path.home()),
                   str(K.REPO), "You are a buyer"):             # no prompt text either
        assert banned not in text and banned not in md
    ms = next(m for m in ev["models"] if m["model"] == "mistral-small-3.2-24b-instruct")
    assert ms["session"] == "assert_session: ok"
    assert ms["summary"]["missing_provider_identical"] == 0 and ms["summary"]["provider_verdicts"] == ["match"]
    jev = next(m for m in ev["models"] if m["model"] == "jev-1.13")
    assert jev["summary"]["model_verdicts"] == ["match"] and jev["summary"]["model_dated_suffix"] == [True]
    assert ev["run_seed"] == K.RUN_SEED and "| mistral-small-3.2-24b-instruct | deepinfra/fp8 | DeepInfra |" in md


def test_evidence_is_never_overwritten(manifest, tmp_path):
    K.run_live(manifest, FAKE_KEY, FakeTransport(), evidence_dir=tmp_path, only=["llama-3.1-8b"])
    with pytest.raises(FileExistsError):
        K.run_live(manifest, FAKE_KEY, FakeTransport(), evidence_dir=tmp_path, only=["llama-3.1-8b"])


# ------------------------------------------------------------------------------------------ key parsing
def test_env_parser_reads_only_the_openrouter_key(tmp_path):
    env = tmp_path / ".env"
    # Operator decision (2 Oct 2026): the .env spelling openrouter_API_KEY is accepted too, first line wins
    env.write_text("OTHER_SECRET=nope\nopenrouter_API_KEY=lower\nexport OPENROUTER_API_KEY=\"sk-or-x\"\n")
    assert K.read_env_key(env) == "lower"
    env.write_text("OTHER_SECRET=nope\nexport OPENROUTER_API_KEY=\"sk-or-x\"\n")
    assert K.read_env_key(env) == "sk-or-x"
    env.write_text("OTHER_SECRET=nope\nOPENROUTER_api_key=other-case\n")
    with pytest.raises(SystemExit, match="no OPENROUTER_API_KEY"):
        K.read_env_key(env)


# ------------------------------------------------------------------------------------------ dry run
@pytest.mark.parametrize("argv", [[], ["--dry-run"]])
def test_dry_run_makes_no_calls(argv, monkeypatch, capsys):
    t = FakeTransport()

    def no_key(*_a):
        raise AssertionError("the dry run read the key")

    def no_curl(*_a, **_k):
        raise AssertionError("the dry run reached curl")

    monkeypatch.setattr(K, "read_env_key", no_key)
    monkeypatch.setattr(K.OR, "curl_transport", no_curl)
    monkeypatch.setattr(K, "run_live", lambda *a, **k: (_ for _ in ()).throw(AssertionError("run_live")))
    assert K.main(argv, transport=t) == 0
    assert t.calls == []
    out = capsys.readouterr().out
    assert "dry run: no key read, no call made" in out and "cap = min(2 x total" in out


def test_import_does_not_run():
    import importlib
    importlib.reload(K)                                      # importing prints nothing and calls nothing
    assert callable(K.main)
