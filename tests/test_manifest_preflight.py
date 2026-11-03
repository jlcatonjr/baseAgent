"""Offline tests of experiments/harness/manifest_preflight.py (zero spend, no real key, no .env read, no network):
a scripted transport stands in for OpenRouter. The dry run makes no call; the in-process cap and the persistent
ledger refuse before the transport, across runs; evidence is opened exclusively; the probe keeps the raw reasoning
fields and normal mode does not; the key never reaches the evidence; the model/provider/reasoning checks flag
mismatches; --entries requires --probe."""
import gzip
import hashlib
import json

import pytest

from augment.backends import uniformity_manifest as UM
from experiments.harness import manifest_preflight as M

REAL_CURL_GET = M.curl_get                       # kept before the autouse guard replaces it
REAL_PRICING_CHECK = M.pricing_check             # kept before the autouse stub replaces it (harness-a12-v4)

FAKE_KEY = "sk-or-v1-FAKE0123456789abcdefFAKEKEY"
DATE = "2026-10-02"


V3_MODELS = {"llama-3.3-70b-instruct", "qwen3-30b-a3b-instruct-2507", "gemini-2.5-flash-lite", "gpt-4.1-mini"}


def pre_step10(m):
    """The committed manifest WITHOUT the P3 step 10 entries (the probe-era view these tests were written against):
    the v3 models and their provider_fixed rows are dropped, and reasoning_reporting keeps only the rows whose
    provider is still pinned. Drafts for the v3 models would otherwise shadow manifest entries."""
    m = json.loads(json.dumps(m))
    m["models"] = [e for e in m["models"] if e["model"] not in V3_MODELS]
    m["provider_fixed"] = [f for f in m["provider_fixed"] if f["model"] not in V3_MODELS]
    m["reasoning_reporting"] = [r for r in m.get("reasoning_reporting", [])
                                if r["provider_name"] in ("DeepInfra", "OpenAI")]
    return m


@pytest.fixture()
def manifest():
    return pre_step10(M.U.load_manifest(M.MANIFEST))


@pytest.fixture()
def view_file(monkeypatch, tmp_path):
    """M.MANIFEST pointed at the pre-step-10 view, for the main()-driven tests."""
    p = tmp_path / "llm_uniformity.view.json"
    p.write_text(json.dumps(pre_step10(M.U.load_manifest(M.MANIFEST))))
    monkeypatch.setattr(M, "MANIFEST", p)
    return p


def _approve_placeholders(m):
    """`m` with every "pending" approver (and pending rule decision) replaced by a real-name test approver."""
    pend = lambda v: isinstance(v, str) and "pending" in v.lower()
    who = "Kevin, Jim (test fixture: as if AC-G1 approved)"
    pol = m.get("allowed_exceptions", {})
    if pend(pol.get("approver")):
        pol["approver"] = who
    for r in pol.get("rules", []):
        if pend(r.get("decision")):
            r["decision"] = who
    for key, field in (("policy_exceptions", "approver"), ("provider_fixed", "approver"),
                       ("reasoning_reporting", "approver"), ("modeler_blessing", "blessed_by")):
        for row in m.get(key, []):
            if pend(row.get(field)):
                row[field] = who
    return m


@pytest.fixture()
def as_if_approved(monkeypatch, view_file):
    """Until the policy pin is re-approved (P3 step 13d, after @security review of the AC-G1/AC-G1b blocks applied in
    step 13b) the committed pin (over allowed_exceptions + reasoning_reporting) does not match, so --live aborts on
    check_manifest (the intended gate). The --live mechanism tests run as if re-pinned: any "pending" placeholder
    (none since step 13b) is replaced by a real-name approver and the pin is the view's own."""
    view_file.write_text(json.dumps(_approve_placeholders(M.U.load_manifest(view_file))))
    monkeypatch.setattr(M, "APPROVED_POLICY_SHA256", UM.policy_sha256(M.U.load_manifest(view_file)))


def _snap(fname):
    return {"file": fname, "sha256": hashlib.sha256((M.OR.SNAPSHOT_DIR / fname).read_bytes()).hexdigest()}


def gemini_draft(**over):
    e = {"model": "gemini-2.5-flash-lite", "condition": "core", "backend": "chat",
         "slug": "google/gemini-2.5-flash-lite", "endpoint": "google-ai-studio", "open_weights": False,
         "snapshot": _snap("google__gemini-2.5-flash-lite.endpoints.json"),
         "profile": {"provider": "google-ai-studio", "slug": "google/gemini-2.5-flash-lite", "temperature": 1.0,
                     "top_p": 1, "seed_policy": {"rule": "call-identity-v1"}, "max_tokens": 8,
                     "reasoning": {"effort": "none"}}}
    e.update(over)
    return e


def qwen_draft():
    return {"model": "qwen3-30b-a3b-instruct-2507", "condition": "core", "backend": "chat",
            "slug": "qwen/qwen3-30b-a3b-instruct-2507", "endpoint": "nebius/fp8", "open_weights": True,
            "snapshot": _snap("qwen__qwen3-30b-a3b-instruct-2507.endpoints.json"),
            "profile": {"provider": "nebius/fp8", "slug": "qwen/qwen3-30b-a3b-instruct-2507", "temperature": 1.0,
                        "top_p": 1, "frequency_penalty": 0, "presence_penalty": 0, "top_k": 0,
                        "seed_policy": {"rule": "call-identity-v1"}, "max_tokens": 8}}


class Scripted:
    """A scripted OpenRouter chat transport. Per call it answers from the request's model; knobs override the
    served model/provider, the reasoning fields, the status, and whether the key is echoed back."""

    def __init__(self, *, status=200, model=None, provider="DeepInfra", reasoning=None, details=None,
                 reasoning_tokens=0, echo_key=False, content="12"):
        self.calls = []
        self.status, self.model, self.provider = status, model, provider
        self.reasoning, self.details, self.rt = reasoning, details, reasoning_tokens
        self.echo_key, self.content = echo_key, content

    def __call__(self, url, body, headers, key, timeout):
        self.calls.append({"url": url, "headers": dict(headers), "key": key, "body": json.loads(body)})
        leak = f" {key}" if self.echo_key else ""
        if self.status != 200:
            return self.status, json.dumps({"error": {"code": self.status,
                                                      "message": f"bad param{leak} Bearer {key}"}}).encode()
        b = json.loads(body)
        msg = {"role": "assistant", "content": self.content + leak, "reasoning": self.reasoning}
        if self.details is not None:
            msg["reasoning_details"] = self.details
        usage = {"prompt_tokens": 790, "completion_tokens": 1, "cost": 0.00001}
        if self.rt is not None:
            usage["completion_tokens_details"] = {"reasoning_tokens": self.rt}
        return 200, json.dumps({
            "id": "gen-1", "model": (self.model or b["model"]) + leak, "system_fingerprint": "fp_x",
            "choices": [{"message": msg, "finish_reason": "stop", "native_finish_reason": "STOP"}],
            "usage": usage,
            "openrouter_metadata": {"attempts": [{"provider": self.provider, "status": 200}]}}).encode()


class Stats:
    """A scripted /api/v1/generation transport: `lag` answers 404 before the stats appear; `fields` is the data."""

    def __init__(self, *, lag=0, status=200, fields=None, body=None):
        self.calls, self.lag, self.status, self.body = [], lag, status, body
        self.fields = {"native_tokens_reasoning": 0, "native_tokens_completion": 1, "provider_name": "DeepInfra",
                       "model": "meta-llama/llama-3.1-8b-instruct", "finish_reason": "stop",
                       "native_finish_reason": "stop", "tokens_prompt": 790, "moderation": {"x": 1}} \
            if fields is None else fields

    def __call__(self, url, key, timeout):
        self.calls.append({"url": url, "key": key})
        if len(self.calls) <= self.lag:
            return 404, b'{"error": {"code": 404, "message": "Generation not found"}}'
        if self.body is not None:
            return self.status, self.body
        return self.status, json.dumps({"data": dict(self.fields, id=url.split("id=")[1])}).encode()


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """No test reaches the real generation endpoint: the default GET is replaced by a recorder that must stay
    unused (generation_stats swallows transport errors, so an exception would not surface)."""
    used = []
    monkeypatch.setattr(M, "curl_get", lambda *a, **k: used.append(a) or (599, b""))
    yield
    assert used == [], "the real generation-stats GET was reached"


@pytest.fixture(autouse=True)
def pricing_ok(monkeypatch):
    """harness-a12-v4: main() runs the production pricing check by default. The tests below that use the pre-step-10
    manifest view (which has no roster entries) stub it as passing; the pricing tests at the end use the real one."""
    monkeypatch.setattr(M, "pricing_check", lambda manifest, specs=(), **k: {
        "schema": M.PRICING_SCHEMA, "ok": True, "missing": [], "results": [], "config": "stub", "error": None})


def NOSLEEP(_s):
    return None


def run(manifest, tmp_path, t, only, *, probe=False, drafts=None, cap=0.25, condition="core", ev="ev", date=DATE,
        control=None, stats=None, label=None):
    return M.run_live(manifest, FAKE_KEY, t, condition=condition, date=date, only=only,
                      evidence_dir=tmp_path / ev, ledger_path=tmp_path / "ledger.jsonl", cap=cap, probe=probe,
                      drafts=drafts, control=control, stats_get=stats or Stats(), sleep=NOSLEEP, label=label)


def _read(evdir, condition="core", probe=False, date=DATE, label=None):
    gz, md = M.evidence_paths(evdir, date, condition, probe, label)
    return gzip.decompress(gz.read_bytes()).decode(), md.read_text()


# ------------------------------------------------------------------------------------------ dry run / CLI
@pytest.fixture()
def no_spend(monkeypatch, tmp_path, view_file):
    def no_key(*_a):
        raise AssertionError("the key was read")

    def no_curl(*_a, **_k):
        raise AssertionError("curl was reached")

    monkeypatch.setattr(M, "read_env_key", no_key)
    monkeypatch.setattr(M.OR, "curl_transport", no_curl)
    monkeypatch.setattr(M, "run_live", lambda *a, **k: (_ for _ in ()).throw(AssertionError("run_live")))
    monkeypatch.setattr(M, "LEDGER", tmp_path / "ledger" / "ledger.jsonl")
    monkeypatch.setattr(M, "EVIDENCE_DIR", tmp_path / "evidence")


@pytest.mark.parametrize("extra", [[], ["--dry-run"], ["--probe"]])
def test_dry_run_makes_no_calls(extra, no_spend, tmp_path, capsys):
    t = Scripted()
    rc = M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "openai/gpt-4o-mini"] + extra,
                transport=t)
    assert rc == 0 and t.calls == []
    out = capsys.readouterr().out
    assert "dry run: no key read, no call made" in out and "gpt-4o-mini" in out
    assert not (tmp_path / "ledger").exists() and not (tmp_path / "evidence").exists()   # nothing written


def test_dry_run_with_draft_entries(no_spend, tmp_path, capsys):
    p = tmp_path / "drafts.json"
    p.write_text(json.dumps([gemini_draft()]))
    rc = M.main(["--date", DATE, "--condition", "core", "--probe", "--entries", str(p), "--only",
                 "google/gemini-2.5-flash-lite"], transport=Scripted())
    assert rc == 0 and "2 calls" in capsys.readouterr().out


def test_entries_require_probe(no_spend, tmp_path, capsys):
    rc = M.main(["--date", DATE, "--condition", "core", "--entries", json.dumps([gemini_draft()]),
                 "--only", "gemini-2.5-flash-lite"])
    assert rc == 2 and "--entries requires --probe" in capsys.readouterr().out


def test_run_live_refuses_drafts_without_probe(manifest, tmp_path):
    with pytest.raises(SystemExit, match="--probe only"):
        run(manifest, tmp_path, Scripted(), ["gemini-2.5-flash-lite"], drafts=[gemini_draft()])


@pytest.mark.parametrize("cap", ["0.26", "0", "-1", "nan"])
def test_cap_above_ceiling_is_refused(cap, no_spend):
    with pytest.raises(SystemExit, match="is not in"):
        M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--cap-usd", cap])


@pytest.mark.parametrize("argv,match", [
    (["--date", "2026-13-01", "--condition", "core", "--only", "llama-3.1-8b"], "calendar date"),
    (["--date", DATE, "--condition", "core", "--only", "no-such-model"], "no 'core' chat entry"),
    (["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--label", "Gemini"], "--label"),
    (["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--label", "a/b"], "--label"),
    (["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--label", "a_b"], "--label"),
    (["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--label", ""], "--label"),
    (["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--label", "x" * 25], "--label"),
    (["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--label", "ab\n"], "--label"),
])
def test_bad_arguments_abort(argv, match, no_spend):
    with pytest.raises(SystemExit, match=match):
        M.main(argv)


def test_only_is_required(no_spend):
    with pytest.raises(SystemExit):
        M.main(["--date", DATE, "--condition", "core"])


def test_live_aborts_before_the_key_when_the_ledger_is_full(no_spend, as_if_approved, tmp_path, capsys):
    led = M.Ledger(M.LEDGER, 0.25)
    led.reserve(0.2499999, "earlier run")
    rc = M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--live"], transport=Scripted())
    assert rc == 2 and "shared-ledger check" in capsys.readouterr().out


def _checkout_root(tmp_path):
    """A stand-in baseAgent checkout root: --env-file must sit beside augment/backends/openrouter.py."""
    (tmp_path / "augment" / "backends").mkdir(parents=True, exist_ok=True)
    (tmp_path / "augment" / "backends" / "openrouter.py").write_text("")
    return tmp_path


def test_live_reads_the_key_from_the_env_file_only(monkeypatch, as_if_approved, tmp_path, capsys):
    env = _checkout_root(tmp_path) / ".env"
    env.write_text(f"OTHER=x\nOPENROUTER_API_KEY={FAKE_KEY}\n")
    monkeypatch.setattr(M, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(M, "EVIDENCE_DIR", tmp_path / "evidence")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    t = Scripted()
    st = Stats()
    rc = M.main(["--date", DATE, "--condition", "t0", "--only", "llama-3.1-8b", "--live", "--env-file", str(env)],
                transport=t, stats_get=st, sleep=NOSLEEP)
    assert rc == 0 and len(t.calls) == 4 and all(c["key"] == FAKE_KEY for c in t.calls)
    assert len(st.calls) == 4 and all(c["key"] == FAKE_KEY for c in st.calls)
    assert "OPENROUTER_API_KEY" not in M.os.environ
    assert FAKE_KEY not in capsys.readouterr().out
    text, md = _read(tmp_path / "evidence", "t0")
    assert FAKE_KEY not in text + md


# ------------------------------------------------------------------------------------------ spend
def test_cap_refuses_before_the_transport(manifest, tmp_path):
    t = Scripted()
    rows = M.planned_worst(M.plan(manifest, "core", ["claude-haiku-4.5"], probe=False), 20261002)
    out = run(manifest, tmp_path, t, ["claude-haiku-4.5"], cap=rows[0][3] * 0.5)
    assert t.calls == [] and "would exceed" in out["stopped"] and out["committed_usd"] == 0


def test_ledger_cap_holds_across_runs(manifest, tmp_path):
    rows = M.planned_worst(M.plan(manifest, "core", ["llama-3.1-8b"], probe=False), 20261002)
    per_call = max(r[3] for r in rows)
    cap = per_call * 6.5                          # room for 6 failed attempts in total, across runs
    t1 = Scripted(status=503)                     # errors settle at their reservation: 2 attempts per call
    o1 = run(manifest, tmp_path, t1, ["llama-3.1-8b"], cap=cap, ev="ev1")
    assert len(t1.calls) == 6 and "would exceed" in o1["stopped"]
    t2 = Scripted()
    o2 = run(manifest, tmp_path, t2, ["llama-3.1-8b"], cap=cap, condition="t0", ev="ev2")
    assert t2.calls == [] and "ledger committed" in o2["stopped"]     # the in-process budget was fresh; the ledger
    assert o2["ledger_committed_before_usd"] == pytest.approx(o1["ledger_committed_after_usd"])
    assert M.Ledger(tmp_path / "ledger.jsonl", cap).committed() <= cap + 1e-12


def test_ledger_settles_at_reported_cost(manifest, tmp_path):
    o = run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"])
    assert o["stopped"] is None and o["ledger_committed_after_usd"] == pytest.approx(4 * 0.00001)
    lines = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines()]
    assert [x["j"] for x in lines] == ["reserve", "settle"] * 4


def test_guarded_transport_refuses_without_a_reservation(tmp_path):
    b = M.Budget(0.01, M.Ledger(tmp_path / "l.jsonl", 0.01))
    t = M.guarded(Scripted(), b, M.Capture(raw=False))
    with pytest.raises(M.OR.BackendError, match="no spend reservation"):
        t(M.OR.CHAT_URL, b"{}", {}, None, 1)


def test_no_retry_after_a_4xx(manifest, tmp_path):
    t = Scripted(status=400)
    out = run(manifest, tmp_path, t, ["llama-3.1-8b"])
    assert len(t.calls) == 4 and out["stopped"] is None


# ------------------------------------------------------------------------------------------ evidence
def test_evidence_is_opened_exclusively(manifest, tmp_path):
    run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"])
    t = Scripted()
    with pytest.raises(FileExistsError):
        run(manifest, tmp_path, t, ["llama-3.1-8b"])
    assert t.calls == []                                           # refused before any call
    run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"], condition="t0")   # core and t0 coexist the same day
    run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"], probe=True)       # and the probe has its own name
    names = sorted(p.name for p in (tmp_path / "ev").iterdir())
    assert names == sorted(f"manifest_preflight_{DATE}_{s}" for s in (
        "core.json.gz", "core.strings.md", "t0.json.gz", "t0.strings.md", "core_probe.json.gz",
        "core_probe.strings.md"))
    gz, md = M.evidence_paths(tmp_path / "ev", DATE, "core", False)
    gz.unlink()                                                    # even one half present blocks the write
    with pytest.raises(FileExistsError):
        M.write_evidence({"date": DATE, "condition": "core", "probe": False, "models": [], "stopped": None,
                          "run_seed": 1, "cap_usd": 0.1, "ceiling_usd": 0.25, "actual_spend_usd": 0,
                          "committed_usd": 0, "ledger_committed_before_usd": 0, "ledger_committed_after_usd": 0},
                         FAKE_KEY, tmp_path / "ev")


def test_key_never_appears_in_the_evidence(manifest, tmp_path):
    t = Scripted(echo_key=True, reasoning=f"thinking {FAKE_KEY}")
    run(manifest, tmp_path, t, ["llama-3.1-8b"], probe=True)
    assert t.calls and all(c["key"] == FAKE_KEY for c in t.calls)
    assert all("Authorization" not in c["headers"] for c in t.calls)
    text, md = _read(tmp_path / "ev", probe=True)
    assert FAKE_KEY not in text and FAKE_KEY not in md
    for banned in ("headers", "Authorization", "Bearer sk-", str(M.pathlib.Path.home()), "X-OpenRouter-Metadata"):
        assert banned not in text and banned not in md
    t4 = Scripted(echo_key=True, status=400)
    run(manifest, tmp_path, t4, ["llama-3.1-8b"], ev="err")
    text, md = _read(tmp_path / "err")
    assert FAKE_KEY not in text and FAKE_KEY not in md and "bad param" in text


def test_probe_keeps_raw_reasoning_and_normal_mode_does_not(manifest, tmp_path):
    details = [{"type": "reasoning.encrypted", "data": "ENCRYPTED-BLOB"}]
    kw = dict(reasoning="SECRET-THOUGHTS", details=details, reasoning_tokens=None, content="17")
    run(manifest, tmp_path, Scripted(**kw), ["llama-3.1-8b"], probe=True)
    run(manifest, tmp_path, Scripted(**kw), ["llama-3.1-8b"])
    ptext, pmd = _read(tmp_path / "ev", probe=True)
    ntext, nmd = _read(tmp_path / "ev")
    pc = json.loads(ptext)["models"][0]["calls"]
    nc = json.loads(ntext)["models"][0]["calls"]
    assert len(pc) == 2 and len(nc) == 4                            # probe: 2 calls; normal: 3 + 1
    assert pc[0]["raw"]["reasoning"] == "SECRET-THOUGHTS" and pc[0]["raw"]["reasoning_details"] == details
    assert pc[0]["raw"]["content"] == "17" and pc[0]["raw"]["native_finish_reason"] == "STOP"
    assert all("raw" not in c for c in nc)
    for banned in ("SECRET-THOUGHTS", "ENCRYPTED-BLOB"):
        assert banned not in ntext and banned not in nmd and banned not in pmd
    d = nc[0]["derived"]                                            # text-free facts in both modes
    assert d["reasoning_text_present"] and d["reasoning_details_present"]
    assert d["reasoning_details_types"] == ["reasoning.encrypted"]
    # the new meta fields, and reasoning_tokens' presence recorded explicitly when unreported
    m = nc[0]["meta"]
    assert m["reasoning_present"] is True and m["finish_reason"] == "stop" and m["native_finish_reason"] == "STOP"
    assert "reasoning_tokens" not in m and nc[0]["reasoning_tokens_reported"] is False
    assert set(m) <= set(M.META_FIELDS)


def test_evidence_holds_parsed_meta_only(manifest, tmp_path):
    run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"])
    text, md = _read(tmp_path / "ev")
    ev = json.loads(text)
    for c in ev["models"][0]["calls"]:
        assert set(c) <= {"call_number", "kind", "prompt_file", "prompt_sha256", "attempts", "reserved_usd",
                          "errors", "ok", "meta", "verdict", "derived", "reasoning_tokens_reported",
                          "actual_cost_usd", "would_breach", "would_breach_reasons", "generation"}
        assert c["reasoning_tokens_reported"] is True and c["meta"]["reasoning_tokens"] == 0
    assert "You are a buyer" not in text and ev["models"][0]["session"] == "assert_session: ok"
    assert ev["run_seed"] == 20261002


# ------------------------------------------------------------------------------------------ model checks
def test_checks_pass_on_a_conforming_reply(manifest, tmp_path):
    out = run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"])
    ch = out["models"][0]["summary"]["checks"]
    assert {k: v["status"] for k, v in ch.items()} == {"model_reported": "info", "provider_exact": "pass",
                                                      "meta_fields": "pass"}
    mr = ch["model_reported"]
    assert mr["reported"] == ["meta-llama/llama-3.1-8b-instruct"] and mr["equals_slug"] == [True] * 4
    assert mr["snapshot_model_ids"] == ["meta-llama/llama-3.1-8b-instruct"]


def test_model_check_is_exact_and_flags_a_dated_or_other_build(manifest, tmp_path):
    t = Scripted(model="qwen/qwen3-30b-a3b-instruct-2507-20250801", provider="Nebius")
    out = run(manifest, tmp_path, t, ["qwen3-30b-a3b-instruct-2507"], probe=True, drafts=[qwen_draft()])
    ch = out["models"][0]["summary"]["checks"]
    assert ch["model_exact"]["status"] == "fail" and ch["provider_exact"]["status"] == "pass"
    assert out["models"][0]["session"].startswith("draft entry")
    t2 = Scripted(model="qwen/qwen3-30b-a3b", provider="Nebius")     # #19-R3: not the 2507 instruct build
    out = run(manifest, tmp_path, t2, ["qwen/qwen3-30b-a3b-instruct-2507"], probe=True, drafts=[qwen_draft()],
              ev="ev2")
    assert out["models"][0]["summary"]["checks"]["model_exact"]["status"] == "fail"
    t3 = Scripted(provider="Nebius")
    out = run(manifest, tmp_path, t3, ["qwen3-30b-a3b-instruct-2507"], probe=True, drafts=[qwen_draft()],
              ev="ev3")
    assert out["models"][0]["summary"]["checks"]["model_exact"]["status"] == "pass"


def test_provider_check_flags_a_mismatch(manifest, tmp_path):
    out = run(manifest, tmp_path, Scripted(provider="Together"), ["llama-3.1-8b"])
    ch = out["models"][0]["summary"]["checks"]
    assert ch["provider_exact"]["status"] == "fail" and out["stopped"] is None     # reported, not halting
    _, md = _read(tmp_path / "ev")
    assert "**FAIL** llama-3.1-8b `provider_exact`" in md


@pytest.mark.parametrize("kw,status", [
    ({}, "pass"),
    ({"reasoning_tokens": 3}, "fail"),
    ({"reasoning_tokens": None}, "fail"),                      # unreported is not 0
    ({"details": [{"type": "reasoning.text", "text": "x"}]}, "fail"),
    ({"content": "<think>x</think>12"}, "fail"),
])
def test_reasoning_off_check_for_gemini(kw, status, manifest, tmp_path):
    t = Scripted(provider="Google AI Studio", **kw)
    out = run(manifest, tmp_path, t, ["gemini-2.5-flash-lite"], probe=True, drafts=[gemini_draft()])
    m = out["models"][0]
    assert m["reasoning_off_profile"] is True and m["summary"]["checks"]["reasoning_off"]["status"] == status
    assert m["summary"]["checks"]["provider_exact"]["status"] == "pass"


def test_reasoning_off_check_only_for_reasoning_off_profiles(manifest, tmp_path):
    out = run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"])
    assert "reasoning_off" not in out["models"][0]["summary"]["checks"]


def test_meta_fields_check_flags_missing_finish_reason(manifest, tmp_path):
    class NoFinish(Scripted):
        def __call__(self, *a):
            s, out = super().__call__(*a)
            d = json.loads(out)
            del d["choices"][0]["finish_reason"]
            return s, json.dumps(d).encode()

    out = run(manifest, tmp_path, NoFinish(), ["llama-3.1-8b"])
    assert out["models"][0]["summary"]["checks"]["meta_fields"]["status"] == "fail"


# ------------------------------------------------------------------------------------------ drafts
@pytest.mark.parametrize("mutate,match", [
    (lambda e: e.update(params_digest="0" * 64), "not-allowed"),
    (lambda e: e["snapshot"].update(sha256="0" * 64), "sha256 mismatch"),
    (lambda e: e["profile"].update(top_k=0), "does not build"),            # google-ai-studio offers no top_k
    (lambda e: e.update(endpoint="google-vertex"), "slug/provider"),
    (lambda e: e.update(model="llama-3.1-8b", slug="meta-llama/llama-3.1-8b-instruct"), "slug/provider|shadow"),
    (lambda e: e["snapshot"].update(file="../x.json"), "bare file name"),
])
def test_draft_validation_fails_closed(mutate, match, manifest):
    e = gemini_draft()
    mutate(e)
    with pytest.raises(SystemExit, match=match):
        M.validate_drafts([e], manifest)


def test_draft_may_not_shadow_a_manifest_entry(manifest):
    e = next(dict(x) for x in manifest["models"] if x["model"] == "llama-3.1-8b" and x["condition"] == "core")
    for k in ("params_digest", "context_digest", "note"):
        e.pop(k, None)
    with pytest.raises(SystemExit, match="shadow"):
        M.validate_drafts([e], manifest)


def test_import_does_not_run():
    import importlib
    importlib.reload(M)
    assert callable(M.main)


# ------------------------------------------------------------------------------------------ pre-probe fixes (5a-5g)
def control_entry(**prof):
    e = gemini_draft()
    e["profile"] = dict(e["profile"], reasoning={"effort": "low"}, max_tokens=512, **prof)
    return e


def test_probe_keeps_the_raw_usage_block(manifest, tmp_path):
    run(manifest, tmp_path, Scripted(reasoning_tokens=7), ["llama-3.1-8b"], probe=True)
    run(manifest, tmp_path, Scripted(reasoning_tokens=7), ["llama-3.1-8b"])
    pc = json.loads(_read(tmp_path / "ev", probe=True)[0])["models"][0]["calls"]
    assert pc[0]["raw"]["usage"] == {"prompt_tokens": 790, "completion_tokens": 1, "cost": 0.00001,
                                     "completion_tokens_details": {"reasoning_tokens": 7}}
    assert all("raw" not in c for c in json.loads(_read(tmp_path / "ev")[0])["models"][0]["calls"])


@pytest.mark.parametrize("kw,n,reasons", [
    ({}, 0, []),
    ({"reasoning_tokens": 3}, 4, ["reasoning_tokens > 0"]),
    ({"reasoning_tokens": None}, 4, ["reasoning_tokens unreported"]),
    ({"reasoning": "hmm"}, 4, ["reasoning_present true"]),
])
def test_would_breach_is_reported_for_every_profile(kw, n, reasons, manifest, tmp_path):
    out = run(manifest, tmp_path, Scripted(**kw), ["llama-3.1-8b"])          # a profile that sends no reasoning
    m = out["models"][0]
    assert m["reasoning_off_profile"] is False and "reasoning_off" not in m["summary"]["checks"]
    assert m["summary"]["would_breach"] == {"calls": n, "of": 4, "reasons": reasons}
    assert all(c["would_breach"] is bool(reasons) and c["would_breach_reasons"] == reasons for c in m["calls"])
    assert out["stopped"] is None                                             # informational: never halting
    assert f"would_breach {n} of 4" in _read(tmp_path / "ev")[1]


def test_would_breach_counts_a_missing_reasoning_present():
    assert M.would_breach({"reasoning_tokens": 0}) == ["reasoning_present missing"]
    assert M.would_breach({"reasoning_tokens": 0, "reasoning_present": False}) == []
    assert M.would_breach({"reasoning_tokens": True, "reasoning_present": False}) == []    # a bool is not a count


def test_generation_stats_are_fetched_with_retries_and_recorded(manifest, tmp_path):
    st = Stats(lag=2, fields={"native_tokens_reasoning": 9, "native_tokens_completion": 10,
                              "provider_name": "DeepInfra", "model": "meta-llama/llama-3.1-8b-instruct",
                              "finish_reason": "length", "native_finish_reason": "MAX_TOKENS",
                              "moderation": {"flagged": False}, "tokens_prompt": 790})
    slept = []
    out = M.run_live(manifest, FAKE_KEY, Scripted(), condition="core", date=DATE, only=["llama-3.1-8b"],
                     evidence_dir=tmp_path / "ev", ledger_path=tmp_path / "l.jsonl", stats_get=st,
                     sleep=slept.append)
    calls = out["models"][0]["calls"]
    assert slept[0] == M.GEN_INITIAL_WAIT_S and slept[1:3] == list(M.GEN_BACKOFF_S[:2])   # the lag was retried
    assert len(st.calls) == 2 + 4 and all(c["key"] == FAKE_KEY for c in st.calls)
    assert st.calls[0]["url"] == f"{M.GEN_URL}?id=gen-1"
    g = calls[0]["generation"]
    assert g["ok"] is True and g["attempts"] == 3 and g["http_status"] == 200
    assert g["fields"] == {"native_tokens_reasoning": 9, "native_tokens_completion": 10, "provider_name": "DeepInfra",
                           "model": "meta-llama/llama-3.1-8b-instruct", "finish_reason": "length",
                           "native_finish_reason": "MAX_TOKENS"}                   # only GEN_FIELDS, scalars only
    s = out["models"][0]["summary"]
    assert s["native_tokens_reasoning"] == [9] * 4 and s["generation_stats_ok"] == 4
    assert s["native_provider_names"] == ["DeepInfra"]
    assert calls[0]["meta"]["generation_id"] == "gen-1"
    text, md = _read(tmp_path / "ev")
    assert FAKE_KEY not in text + md and "native_tokens_reasoning [9, 9, 9, 9]" in md


def test_generation_stats_unit():
    slept = []
    g = M.generation_stats("gen-1", FAKE_KEY, Stats(lag=99), sleep=slept.append)       # never appears
    assert g["ok"] is False and g["attempts"] == 1 + len(M.GEN_BACKOFF_S) and slept == list(M.GEN_BACKOFF_S)
    assert g["http_status"] == 404 and "no stats yet" in g["error"]
    st = Stats(status=401, body=b'{"error": {"code": 401}}')
    g = M.generation_stats("gen-1", FAKE_KEY, st, sleep=NOSLEEP)                          # 401: not retried
    assert g["ok"] is False and g["attempts"] == 1 and len(st.calls) == 1
    st = Stats(status=200, body=b"<html>")                                                 # unreadable: retried
    assert M.generation_stats("gen-1", FAKE_KEY, st, sleep=NOSLEEP)["attempts"] == 4
    for bad in (None, "", "gen 1", "gen-1&x=y", "../x", 7, "x" * 129):                    # never a crafted URL
        st = Stats()
        assert M.generation_stats(bad, FAKE_KEY, st, sleep=NOSLEEP)["attempts"] == 0 and st.calls == []

    def leaky(url, key, timeout):
        raise OSError(f"boom Bearer {key} {key}")
    g = M.generation_stats("gen-1", FAKE_KEY, leaky, sleep=NOSLEEP)
    assert g["ok"] is False and FAKE_KEY not in json.dumps(g) and g["error"].startswith("OSError")


def test_curl_get_keeps_the_key_off_argv(monkeypatch):
    seen = {}

    def fake_run(argv, input, capture_output, text):
        seen.update(argv=argv, input=input)
        return type("R", (), {"returncode": 0, "stdout": '{"data": {}}\n200', "stderr": ""})()
    monkeypatch.setattr(M.subprocess, "run", fake_run)
    assert REAL_CURL_GET(f"{M.GEN_URL}?id=gen-1", FAKE_KEY, 5) == (200, b'{"data": {}}')
    assert seen["argv"][:2] == ["curl", "-q"] and FAKE_KEY not in " ".join(seen["argv"])
    assert "-d" not in seen["argv"] and FAKE_KEY in seen["input"]
    for bad in (None, "", 'a"b', "a\nb"):
        with pytest.raises(M.OR.BackendError):
            REAL_CURL_GET("u", bad, 5)


def test_model_name_is_strict_only_for_qwen_2507(manifest, tmp_path):
    out = run(manifest, tmp_path, Scripted(model="meta-llama/llama-3.1-8b-instruct-20250101"), ["llama-3.1-8b"])
    ch = out["models"][0]["summary"]["checks"]
    assert "model_exact" not in ch and ch["model_reported"]["status"] == "info"
    mr = ch["model_reported"]
    assert mr["equals_slug"] == [False] * 4 and mr["slug_or_dated_slug"] == [True] * 4
    assert "**INFO** llama-3.1-8b `model_reported`" in _read(tmp_path / "ev")[1]
    out = run(manifest, tmp_path, Scripted(model="google/gemini-2.5-flash-lite-preview", provider="Google AI Studio"),
              ["gemini-2.5-flash-lite"], probe=True, drafts=[gemini_draft()], ev="g")
    assert out["models"][0]["summary"]["checks"]["model_reported"]["status"] == "info"     # reported, not FAIL
    assert M.STRICT_MODEL == {"qwen/qwen3-30b-a3b-instruct-2507"}


def test_control_is_one_call_reported_separately_under_the_same_ledger(manifest, tmp_path):
    t = Scripted(provider="Google AI Studio", reasoning="thinking", reasoning_tokens=40)
    out = run(manifest, tmp_path, t, ["gemini-2.5-flash-lite"], probe=True, drafts=[gemini_draft()],
              control=control_entry())
    assert len(t.calls) == 3 and [m["model"] for m in out["models"]] == ["gemini-2.5-flash-lite"]
    c = out["control"]
    assert c["source"] == "control" and len(c["calls"]) == 1 and c["calls"][0]["kind"] == "control"
    assert c["session"].startswith("positive control") and c["reasoning_off_profile"] is False
    assert c["summary"]["checks"]["positive_control"]["status"] == "pass"
    assert t.calls[2]["body"]["reasoning"] == {"effort": "low"} and t.calls[2]["body"]["max_tokens"] == 512
    assert all("reasoning" in x["body"] and x["body"]["max_tokens"] == 8 for x in t.calls[:2])
    lines = [json.loads(x) for x in (tmp_path / "ledger.jsonl").read_text().splitlines()]
    assert [x["j"] for x in lines].count("reserve") == 3                            # the control reserved too
    assert out["planned_worst_case_usd"] == pytest.approx(sum(r[3] for r in M.planned_worst(
        M.plan(manifest, "core", ["gemini-2.5-flash-lite"], probe=True, drafts=[gemini_draft()])
        + [M.control_spec(control_entry())], 20261002)))
    assert out["actual_spend_usd"] == pytest.approx(3 * 0.00001)
    assert out["control_report"][0]["params_digest"] == c["params_digest"]
    md = _read(tmp_path / "ev", probe=True)[1]
    assert "(CONTROL, reasoning on) `positive_control`" in md


def test_control_check_fails_when_the_predicates_do_not_fire(manifest, tmp_path):
    out = run(manifest, tmp_path, Scripted(provider="Google AI Studio"), ["gemini-2.5-flash-lite"], probe=True,
              drafts=[gemini_draft()], control=control_entry())
    assert out["control"]["summary"]["checks"]["positive_control"]["status"] == "fail"


@pytest.mark.parametrize("ctl,match", [
    (lambda: gemini_draft(), "reasoning ON"),                                   # reasoning off is not a control
    (lambda: dict(control_entry(), profile=dict(control_entry()["profile"], reasoning=None)), "reasoning ON"),
    (lambda: [control_entry(), control_entry()], "exactly one"),
    (lambda: dict(control_entry(), params_digest="0" * 64), "not-allowed"),
])
def test_control_validation_fails_closed(ctl, match, manifest):
    with pytest.raises(SystemExit, match=match):
        M.validate_control(ctl(), manifest)


def test_control_requires_probe(no_spend, capsys):
    rc = M.main(["--date", DATE, "--condition", "core", "--control", json.dumps(control_entry()),
                 "--only", "llama-3.1-8b"])
    assert rc == 2 and "--control requires --probe" in capsys.readouterr().out


def test_run_live_refuses_a_control_without_probe(manifest, tmp_path):
    t = Scripted()
    with pytest.raises(SystemExit, match="--probe only"):
        run(manifest, tmp_path, t, ["llama-3.1-8b"], control=control_entry())
    assert t.calls == []


def test_dry_run_with_control_and_draft_report(no_spend, tmp_path, capsys):
    drafts = json.dumps([gemini_draft(), qwen_draft()])
    rc = M.main(["--date", DATE, "--condition", "core", "--probe", "--entries", drafts,
                 "--control", json.dumps(control_entry()), "--only", "gemini-2.5-flash-lite",
                 "qwen3-30b-a3b-instruct-2507"], transport=Scripted())
    out = capsys.readouterr().out
    assert rc == 0 and "(CONTROL)" in out and "4 calls" in out
    assert "draft parameter check (reported, not blocking) gemini-2.5-flash-lite/core" in out
    assert "control parameter check (reported, not blocking) gemini-2.5-flash-lite/core" in out
    assert not (tmp_path / "ledger").exists() and not (tmp_path / "evidence").exists()


def test_draft_report_lists_the_uncovered_standard_params(manifest):
    g, q = M.draft_report([gemini_draft(), qwen_draft()], manifest)
    assert set(g["unsent_standard_params"]) >= {"frequency_penalty", "presence_penalty", "top_k", "min_p"}
    # qwen sends no reasoning setting, so it needs a provider_fixed reasoning row too (the request-side rule)
    assert q["unsent_standard_params"] == ["min_p", "reasoning"] and not g["would_pass"] and not q["would_pass"]
    snap = json.loads((M.OR.SNAPSHOT_DIR / "google__gemini-2.5-flash-lite.endpoints.json").read_text())
    be = M.OR.ChatBackend.from_profile(gemini_draft()["profile"], key=None, transport=M._refusing_transport,
                                       endpoint_snapshot=snap)
    assert (g["params_digest"], g["context_digest"]) == (be.params_digest, be.context_digest)
    assert M.draft_report([], manifest) == []


def test_draft_report_passes_an_entry_the_manifest_already_has(manifest):
    e = next(json.loads(json.dumps(x)) for x in manifest["models"] if x["model"] == "llama-3.1-8b"
             and x["condition"] == "core")
    want = (e.pop("params_digest"), e.pop("context_digest"))
    e.pop("note", None)
    trimmed = dict(manifest, models=[x for x in manifest["models"] if x["model"] != "llama-3.1-8b"
                                     or x["condition"] != "core"])
    r, = M.draft_report([e], trimmed)
    assert r["would_pass"] is True and r["unsent_standard_params"] == [] and r["other_failures"] == []
    assert (r["params_digest"], r["context_digest"]) == want                        # step 10 can require equality


def test_env_file_must_be_a_baseagent_checkouts_dot_env(no_spend, tmp_path, capsys):
    other = tmp_path / "goose-project"                     # e.g. another project's .env (Goose's key lives elsewhere)
    other.mkdir()
    (other / ".env").write_text("OPENROUTER_API_KEY=sk-not-ours\n")
    rc = M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--live",
                 "--env-file", str(other / ".env")])
    out = capsys.readouterr().out
    assert rc == 2 and "root of a baseAgent checkout" in out and "sk-not-ours" not in out


@pytest.mark.parametrize("name", ["env", ".env.local", "secrets", ".envrc"])
def test_env_file_must_be_named_dot_env(name, no_spend, tmp_path, capsys):
    rc = M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--live",
                 "--env-file", str(tmp_path / name)])
    assert rc == 2 and "must name a file called .env" in capsys.readouterr().out


# ------------------------------------------------------------------------------------------ --label, int31 seeds
INT31 = {"rule": "call-identity-v1-int31"}


def test_label_names_and_records_the_evidence(manifest, tmp_path):
    run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"], probe=True)
    t = Scripted()
    with pytest.raises(FileExistsError):                           # the same-day re-probe collides without a label
        run(manifest, tmp_path, t, ["llama-3.1-8b"], probe=True)
    out = run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"], probe=True, label="gemini-int31")
    assert t.calls == [] and out["label"] == "gemini-int31"
    names = sorted(p.name for p in (tmp_path / "ev").iterdir())
    assert names == sorted(f"manifest_preflight_{DATE}_core_probe{x}" for x in (
        ".json.gz", ".strings.md", "_gemini-int31.json.gz", "_gemini-int31.strings.md"))
    text, md = _read(tmp_path / "ev", probe=True, label="gemini-int31")
    assert json.loads(text)["label"] == "gemini-int31" and "label gemini-int31" in md.splitlines()[0]
    assert json.loads(_read(tmp_path / "ev", probe=True)[0])["label"] is None
    with pytest.raises(FileExistsError):                           # a label is opened exclusively too
        run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"], probe=True, label="gemini-int31")


@pytest.mark.parametrize("label", ["", "UP", "a_b", "a.b", "../x", "x" * 25, "ab\n", 7])
def test_a_bad_label_is_refused_before_any_call(label, manifest, tmp_path):
    t = Scripted()
    with pytest.raises(SystemExit, match="--label"):
        run(manifest, tmp_path, t, ["llama-3.1-8b"], label=label)
    with pytest.raises(SystemExit, match="--label"):
        M.evidence_paths(tmp_path, DATE, "core", True, label)
    assert t.calls == [] and not (tmp_path / "ev").exists() and not (tmp_path / "ledger.jsonl").exists()


def test_a_label_of_24_characters_is_accepted(tmp_path):
    gz, md = M.evidence_paths(tmp_path, DATE, "core", True, "a" * 22 + "-9")
    assert gz.name == f"manifest_preflight_{DATE}_core_probe_{'a' * 22}-9.json.gz"


def test_an_int31_draft_sends_seeds_below_2_31(manifest, tmp_path):
    """The P3 probe's gemini seeds (call-identity-v1: 3700680798, 4232715356) were >= 2**31, which Google AI Studio
    refuses (signed int32); the int31 rule sends the same hash with the top bit cleared."""
    v1 = M.planned_seeds(M.plan(manifest, "core", ["gemini-2.5-flash-lite"], probe=True, drafts=[gemini_draft()]),
                         20261002)
    assert [s for _, _, s in v1] == [3700680798, 4232715356]
    d = gemini_draft()
    d["profile"]["seed_policy"] = INT31
    drafts = M.validate_drafts([d], manifest)
    rows = M.planned_seeds(M.plan(manifest, "core", ["gemini-2.5-flash-lite"], probe=True, drafts=drafts), 20261002)
    assert [s for _, _, s in rows] == [s & 0x7FFFFFFF for _, _, s in v1] == [1553197150, 2085231708]
    t = Scripted()
    out = run(manifest, tmp_path, t, ["gemini-2.5-flash-lite"], probe=True, drafts=drafts, label="gemini-int31")
    assert [c["body"]["seed"] for c in t.calls] == [1553197150, 2085231708]
    assert out["drafts_report"][0]["would_pass"] is not None


def test_dry_run_prints_seeds_and_the_labelled_evidence_names(no_spend, tmp_path, capsys):
    d = gemini_draft()
    d["profile"]["seed_policy"] = INT31
    ctl = control_entry(seed_policy=INT31)
    rc = M.main(["--date", DATE, "--condition", "core", "--probe", "--label", "gemini-int31", "--entries",
                 json.dumps([d]), "--control", json.dumps(ctl), "--only", "gemini-2.5-flash-lite"],
                transport=Scripted())
    out = capsys.readouterr().out
    assert rc == 0 and "seed 1553197150" in out and "seed 2085231708" in out
    assert f"manifest_preflight_{DATE}_core_probe_gemini-int31.json.gz" in out
    assert "seed 3700680798" not in out and "seed 4232715356" not in out
    assert not (tmp_path / "ledger").exists() and not (tmp_path / "evidence").exists()


# ------------------------------------------------------------------------------------------ --stats-for (free)
def _probe_evidence(manifest, tmp_path, **kw):
    """A probe evidence file written by run_live with the stats lookup answering 404 (as on 2 Oct)."""
    run(manifest, tmp_path, Scripted(), ["llama-3.1-8b"], probe=True, stats=Stats(lag=99), **kw)
    gz, _ = M.evidence_paths(tmp_path / "ev", DATE, "core", True, kw.get("label"))
    return gz


@pytest.fixture()
def stats_env(monkeypatch, tmp_path):
    env = _checkout_root(tmp_path / "checkout") / ".env"
    env.write_text(f"OPENROUTER_API_KEY={FAKE_KEY}\n")
    monkeypatch.setattr(M, "EVIDENCE_DIR", tmp_path / "ev")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    return env


def test_stats_for_writes_a_new_labelled_file_and_never_edits_the_original(manifest, tmp_path, stats_env, capsys):
    gz = _probe_evidence(manifest, tmp_path)
    before = {p.name: p.read_bytes() for p in (tmp_path / "ev").iterdir()}
    st = Stats(fields={"native_tokens_reasoning": 0, "native_tokens_completion": 1, "provider_name": "DeepInfra",
                       "model": "meta-llama/llama-3.1-8b-instruct"})
    led = tmp_path / "ledger.jsonl"
    led_before = led.read_bytes()
    rc = M.main(["--stats-for", str(gz), "--env-file", str(stats_env)], stats_get=st, sleep=NOSLEEP)
    assert rc == 0
    assert {p.name: p.read_bytes() for p in (tmp_path / "ev").iterdir() if p.name in before} == before
    assert led.read_bytes() == led_before                                   # no paid call, no ledger entry
    sgz, smd = M.stats_paths(gz.resolve())
    assert sgz.name == f"manifest_preflight_{DATE}_core_probe_stats.json.gz"
    assert smd.name == f"manifest_preflight_{DATE}_core_probe_stats.strings.md"
    out = json.loads(gzip.decompress(sgz.read_bytes()))
    assert out["schema"] == M.STATS_SCHEMA and out["source"]["sha256"] == hashlib.sha256(before[gz.name]).hexdigest()
    (w,) = out["workers"]
    assert w["model"] == "llama-3.1-8b" and w["summary"]["generation_stats_ok"] == 2
    assert w["summary"]["native_tokens_reasoning"] == [0, 0] and w["summary"]["native_provider_names"] == ["DeepInfra"]
    assert len(st.calls) == 2 and all(c["key"] == FAKE_KEY for c in st.calls)
    text, md = gzip.decompress(sgz.read_bytes()).decode(), smd.read_text()
    assert FAKE_KEY not in text + md and FAKE_KEY not in capsys.readouterr().out
    assert "| llama-3.1-8b | manifest | 2 | 2 |" in md
    # a second run never overwrites the stats file, and reads no key
    rc = M.main(["--stats-for", str(gz), "--env-file", str(stats_env)], stats_get=Stats(), sleep=NOSLEEP)
    assert rc == 2 and "never overwritten" in capsys.readouterr().out


def test_stats_for_records_a_404_again(manifest, tmp_path, stats_env, capsys):
    gz = _probe_evidence(manifest, tmp_path, label="x1")
    rc = M.main(["--stats-for", str(gz), "--env-file", str(stats_env)], stats_get=Stats(lag=99), sleep=NOSLEEP)
    assert rc == 0
    out = json.loads(gzip.decompress(M.stats_paths(gz.resolve())[0].read_bytes()))
    s = out["workers"][0]["summary"]
    assert s["generation_stats_ok"] == 0 and s["http_statuses"] == [404, 404]
    assert s["native_tokens_reasoning"] == [None, None]
    assert out["source_label"] == "x1"
    assert "## Not returned" in M.stats_paths(gz.resolve())[1].read_text()


@pytest.mark.parametrize("extra", [["--live"], ["--probe"], ["--only", "llama-3.1-8b"], ["--date", DATE],
                                   ["--condition", "core"], ["--label", "x"], ["--dry-run"],
                                   ["--entries", "[]"], ["--control", "{}"]])
def test_stats_for_refuses_run_options(extra, manifest, tmp_path, stats_env, capsys, monkeypatch):
    gz = _probe_evidence(manifest, tmp_path)
    monkeypatch.setattr(M, "read_env_key", lambda *_a: (_ for _ in ()).throw(AssertionError("key read")))
    rc = M.main(["--stats-for", str(gz), "--env-file", str(stats_env)] + extra, stats_get=Stats(), sleep=NOSLEEP)
    assert rc == 2 and "--stats-for takes no" in capsys.readouterr().out


def test_stats_for_env_file_rules_are_the_live_rules(manifest, tmp_path, stats_env, capsys, monkeypatch):
    gz = _probe_evidence(manifest, tmp_path)
    monkeypatch.setattr(M, "read_env_key", lambda *_a: (_ for _ in ()).throw(AssertionError("key read")))
    other = tmp_path / "goose"
    other.mkdir()
    (other / ".env").write_text("OPENROUTER_API_KEY=sk-not-ours\n")
    rc = M.main(["--stats-for", str(gz), "--env-file", str(other / ".env")], stats_get=Stats(), sleep=NOSLEEP)
    assert rc == 2 and "root of a baseAgent checkout" in capsys.readouterr().out
    rc = M.main(["--stats-for", str(gz), "--env-file", str(tmp_path / "secrets")], stats_get=Stats(), sleep=NOSLEEP)
    assert rc == 2 and "must name a file called .env" in capsys.readouterr().out


def test_stats_for_source_must_be_preflight_evidence_in_the_evidence_dir(manifest, tmp_path, stats_env,
                                                                         monkeypatch):
    gz = _probe_evidence(manifest, tmp_path)
    monkeypatch.setattr(M, "read_env_key", lambda *_a: (_ for _ in ()).throw(AssertionError("key read")))
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / gz.name).write_bytes(gz.read_bytes())
    link = tmp_path / "ev" / "manifest_preflight_link.json.gz"
    link.symlink_to(elsewhere / gz.name)
    other = tmp_path / "ev" / "k2_preflight_2026-09-30.json.gz"
    other.write_bytes(gz.read_bytes())
    for bad in (elsewhere / gz.name, link, other, tmp_path / "ev" / "manifest_preflight_missing.json.gz",
                M.stats_paths(gz)[0]):
        with pytest.raises(SystemExit, match="--stats-for"):
            M.main(["--stats-for", str(bad), "--env-file", str(stats_env)], stats_get=Stats(), sleep=NOSLEEP)


def test_stats_for_with_no_generation_id_reads_no_key(manifest, tmp_path, stats_env, capsys, monkeypatch):
    run(manifest, tmp_path, Scripted(status=400), ["llama-3.1-8b"], probe=True)        # every call failed
    gz, _ = M.evidence_paths(tmp_path / "ev", DATE, "core", True)
    monkeypatch.setattr(M, "read_env_key", lambda *_a: (_ for _ in ()).throw(AssertionError("key read")))
    rc = M.main(["--stats-for", str(gz), "--env-file", str(stats_env)], stats_get=Stats(), sleep=NOSLEEP)
    assert rc == 2 and "no generation_id recorded" in capsys.readouterr().out
    assert not M.stats_paths(gz.resolve())[0].exists()


def test_without_stats_for_the_run_arguments_are_still_required(no_spend):
    for argv in (["--condition", "core", "--only", "x"], ["--date", DATE, "--only", "x"]):
        with pytest.raises(SystemExit):
            M.main(argv)


# ------------------------------------------------------------------------------------------ harness-a12-v4: pricing
class _Proc:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


def _priced(results, config="Projects/AgenticCapital/experiment1/config/experiment1_v15.json"):
    return lambda *a, **k: _Proc(stdout=json.dumps({"config": config, "results": results}))


def _priced_pairs():
    """The (model, condition) pairs the pricing check prices: every roster model at each condition, a
    PRICING_CORE_ONLY model (0.2.8: gpt-6-luna, no t0 entry) at core only."""
    return [(n, c) for n in M.PRICING_ROSTER for c in M.CONDITIONS if c == "core" or n not in M.PRICING_CORE_ONLY]


def _recipe():
    return {"input_usd_per_mtok": 0.1, "output_usd_per_mtok": 0.4, "max_output_tokens": 8, "input_copies": 1,
            "overhead_tokens": 64}


def test_pricing_check_prices_the_roster_and_the_reserve_with_the_production_recipe():
    """The real check (subprocess, offline): every roster model and the reserve (gpt-4.1-mini) at core and t0 builds
    its production recipe from the committed manifest; gemini-2.5-flash-lite included (the R28 modality extension)."""
    out = REAL_PRICING_CHECK(M.U.load_manifest(M.MANIFEST))
    assert out["ok"] and out["error"] is None and out["missing"] == [], out
    got = {(x["model"], x["condition"]): x for x in out["results"]}
    assert set(got) == set(_priced_pairs())                                       # 0.2.8: gpt-6-luna is core only
    assert all(x["ok"] for x in got.values())
    assert got[("gpt-4.1-mini", "core")]["recipe"]["input_usd_per_mtok"] == pytest.approx(0.4)
    assert got[("gemini-2.5-flash-lite", "t0")]["recipe"]["output_usd_per_mtok"] == pytest.approx(0.4)
    assert out["config"].endswith("experiment1_v15.json")


def test_pricing_check_runs_isolated_with_no_key_in_its_environment(monkeypatch):
    seen = {}

    def run(argv, **k):
        seen.update(argv=argv, **k)
        return _priced([])(argv, **k)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_KEY)
    REAL_PRICING_CHECK(M.U.load_manifest(M.MANIFEST), run=run)
    assert seen["argv"][1] == "-I" and seen["argv"][2].endswith("production_pricing_check.py")
    assert set(seen["env"]) == {"PATH", "LANG"} and FAKE_KEY not in json.dumps(seen["env"])
    assert {e["model"] for e in json.loads(seen["input"])} == set(M.PRICING_ROSTER)


def test_pricing_check_fails_closed():
    """A refused recipe, a missing roster entry, a missing result, a failed or garbled subprocess: never ok."""
    m = M.U.load_manifest(M.MANIFEST)
    entries, missing = M.pricing_entries(m)
    assert missing == [] and len(entries) == 2 * len(M.PRICING_ROSTER) - len(M.PRICING_CORE_ONLY)
    assert M.PRICING_CORE_ONLY == {"gpt-6-luna"}                                 # 0.2.8: no t0 entry (no temperature)
    ok = [{"model": e["model"], "condition": e["condition"], "ok": True, "recipe": _recipe()} for e in entries]
    assert REAL_PRICING_CHECK(m, run=_priced(ok))["ok"]
    refused = [dict(x, ok=False, error="ValueError: the pinned endpoint charges a audio price the reservation does "
                                        "not cover") if x["model"] == "gemini-2.5-flash-lite" else x for x in ok]
    out = REAL_PRICING_CHECK(m, run=_priced(refused))
    assert not out["ok"] and any("REFUSED gemini-2.5-flash-lite/core" in line for line in M.pricing_lines(out))
    assert not REAL_PRICING_CHECK(m, run=_priced(ok[:-1]))["ok"]                       # a result missing
    assert not REAL_PRICING_CHECK(m, run=lambda *a, **k: _Proc(returncode=1, stderr="boom"))["ok"]
    assert not REAL_PRICING_CHECK(m, run=lambda *a, **k: _Proc(stdout="not json"))["ok"]
    gone = json.loads(json.dumps(m))
    gone["models"] = [e for e in gone["models"] if not (e["model"] == "gpt-4.1-mini" and e["condition"] == "t0")]
    rest = [x for x in ok if (x["model"], x["condition"]) != ("gpt-4.1-mini", "t0")]
    out = REAL_PRICING_CHECK(gone, run=_priced(rest))
    assert not out["ok"] and out["missing"] == ["gpt-4.1-mini/t0"]


def test_pricing_check_adds_selected_manifest_entries(manifest):
    specs = M.plan(manifest, "core", ["llama-3.1-8b"], probe=False)
    entries, _ = M.pricing_entries(M.U.load_manifest(M.MANIFEST), specs)
    assert ("llama-3.1-8b", "core") in {(e["model"], e["condition"]) for e in entries}


def test_a_refused_recipe_fails_the_dry_run_and_aborts_live_before_the_key(monkeypatch, as_if_approved, tmp_path,
                                                                           capsys):
    bad = lambda manifest, specs=(), **k: {"schema": M.PRICING_SCHEMA, "ok": False, "missing": [], "config": "c",
                                            "error": None, "results": [{"model": "gemini-2.5-flash-lite",
                                                                        "condition": "core", "ok": False,
                                                                        "error": "ValueError: refused"}]}
    monkeypatch.setattr(M, "pricing_check", bad)
    read = []
    monkeypatch.setattr(M, "read_env_key", lambda *a, **k: read.append(a) or FAKE_KEY)
    monkeypatch.setattr(M, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(M, "EVIDENCE_DIR", tmp_path / "evidence")
    assert M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b"]) == 2
    assert "REFUSED gemini-2.5-flash-lite/core" in capsys.readouterr().out
    assert M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--live"],
                  transport=lambda *a, **k: pytest.fail("the transport was reached")) == 2
    assert read == [] and not (tmp_path / "evidence").exists()
    assert M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--no-pricing-check"]) == 0
    assert "SKIPPED" in capsys.readouterr().out
    assert M.main(["--date", DATE, "--condition", "core", "--only", "llama-3.1-8b", "--no-pricing-check",
                   "--live"]) == 2 and read == []


def test_pricing_check_mode_writes_its_evidence_exclusively(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(M, "pricing_check", lambda manifest, specs=(), **k: REAL_PRICING_CHECK(
        manifest, specs, run=_priced([{"model": n, "condition": c, "ok": True, "recipe": _recipe()}
                                      for n, c in _priced_pairs()])))
    monkeypatch.setattr(M, "EVIDENCE_DIR", tmp_path)
    assert M.main(["--pricing-check"]) == 0 and list(tmp_path.iterdir()) == []
    assert M.main(["--pricing-check", "--date", "2026-10-05"]) == 0
    js, md = M.pricing_paths(tmp_path, "2026-10-05")
    ev = json.loads(js.read_text())
    assert ev["ok"] and ev["offline"] and ev["schema"] == M.PRICING_SCHEMA
    assert "production pricing check" in md.read_text()
    assert M.main(["--pricing-check", "--date", "2026-10-05"]) == 2                     # never overwritten
    for extra in (["--live"], ["--condition", "core"], ["--only", "gpt-4.1-mini"], ["--probe"],
                  ["--no-pricing-check"], ["--date", "5 Oct"]):
        assert M.main(["--pricing-check"] + extra) == 2, extra


def test_the_pricing_roster_is_the_manifest_s_and_the_configuration_s():
    """PRICING_ROSTER is not a second source of truth: it equals the manifest's chat models not annotated as excluded
    (and gemma-3-12b has no entry), each name appears in the configuration's roster sentence, and the configuration
    file the child reads is the one ac_sim.py names (its CONFIG_PATH line matches the child's pattern)."""
    from experiments.harness import production_pricing_check as PPC
    m = M.U.load_manifest(M.MANIFEST)
    live = {e["model"] for e in m["models"] if e.get("backend") == "chat"
            and not str(e.get("note", "")).startswith("excluded")}
    assert live == set(M.PRICING_ROSTER)
    cfg = PPC.config_path()
    assert cfg.name == "experiment1_v15.json"
    version = json.loads(cfg.read_text())["version"]
    # baseAgent 0.2.2: gemma-4-31b-it (Kevin's roster decision of 13 Oct 2026) joins the manifest on release/0.2,
    # while the configuration that names it (v16) is changed on main; v15, which ac_sim.py names here, does not.
    not_yet_in_config = {"gemma-4-31b-it", "gemini-3.1-flash-lite",   # 0.2.4: configuration v17, on main
                         "gpt-6-luna"}                               # 0.2.8: configuration v21, on main
    assert not any(n in version for n in not_yet_in_config)
    assert all(n in version for n in set(M.PRICING_ROSTER) - not_yet_in_config) and "gpt-4.1-mini in reserve" in version
