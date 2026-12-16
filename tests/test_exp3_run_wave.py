"""Tests for experiments/exp3/run_wave.py: gates, the sampling standard, per-call seed identity and dry runs.
No network, no key, no real Wave 1 records."""

import contextlib
import hashlib
import json
import pathlib

import pytest

from experiments.exp3 import run_wave as rw


def _records(tmp_path, *, wave_cap=None, tamper_plan=False):
    root = tmp_path / "records"
    reg = root / "experiment3/registration"
    appr = root / "experiment3/approvals"
    reg.mkdir(parents=True)
    appr.mkdir(parents=True)
    plan = reg / "ANALYSIS_PLAN_WAVE1.md"
    plan.write_text("locked plan\n")
    sha = hashlib.sha256(plan.read_bytes()).hexdigest()
    (reg / "LOCK_ANALYSIS_PLAN_WAVE1.json").write_text(json.dumps({"sha256": sha}))
    pilots = [{"model": "anthropic/claude-haiku-5.5", "pilot_cap_usd": 2.0, "wave_cap_ceiling_usd": 25.0},
              {"model": "google/gemma-4-31b-it", "pilot_cap_usd": 2.0, "wave_cap_ceiling_usd": 30.0}]
    if wave_cap is not None:
        pilots[1]["wave_cap_usd"] = wave_cap
    (appr / "exp3-confirmatory-and-comparison-caps.json").write_text(json.dumps({
        "verdict": "APPROVED", "analysis_plan_sha256": sha,
        "confirmatory_luna_wave": {"model": "openai/gpt-6-luna", "hard_spend_cap_usd": 25.0},
        "comparison_pilots": pilots}))
    if tamper_plan:
        plan.write_text("edited after the lock\n")
    return root


def test_luna_profile_is_the_standard_core_entry_with_only_max_tokens_changed():
    p = rw.core_profile("openai/gpt-6-luna")
    m = json.loads(rw.MANIFEST.read_text())
    core = next(e["profile"] for e in m["models"] if e["slug"] == "openai/gpt-6-luna" and e["condition"] == "core")
    assert p["max_tokens"] == 1024
    assert {k: v for k, v in p.items() if k != "max_tokens"} == {k: v for k, v in core.items() if k != "max_tokens"}
    assert p["seed_policy"] == {"rule": "call-identity-v1-int31"}
    assert p["provider"] == "openai"


def test_gemma_profile_uses_standard_sampling_values():
    p = rw.core_profile("google/gemma-4-31b-it")
    assert (p["temperature"], p["top_p"], p["top_k"], p["min_p"]) == (1.0, 1, 0, 0)
    assert p["provider"] == "deepinfra/fp8"


def test_model_without_a_core_entry_is_refused(tmp_path):
    with pytest.raises(rw.WaveGateError):
        rw.core_profile("example/not-in-the-standard")


def test_lock_mismatch_refused(tmp_path):
    with pytest.raises(rw.WaveGateError, match="locked fingerprint"):
        rw.verify_gates(model="gpt-6-luna", wave="confirmatory", seeds=rw.CONFIRMATORY_SEEDS, dry_run=True,
                        records=_records(tmp_path, tamper_plan=True))


def test_seeds_must_be_registered(tmp_path):
    with pytest.raises(rw.WaveGateError, match="30..59"):
        rw.verify_gates(model="gpt-6-luna", wave="confirmatory", seeds=(0, 1), dry_run=True,
                        records=_records(tmp_path))


def test_comparison_wave_refused_until_pi_sets_its_cap(tmp_path):
    with pytest.raises(rw.WaveGateError, match="after the pilot"):
        rw.verify_gates(model="gemma-4-31b-it", wave="confirmatory", seeds=rw.CONFIRMATORY_SEEDS, dry_run=True,
                        records=_records(tmp_path))


def test_comparison_wave_cap_above_ceiling_refused(tmp_path):
    with pytest.raises(rw.WaveGateError, match="ceiling"):
        rw.verify_gates(model="gemma-4-31b-it", wave="confirmatory", seeds=rw.CONFIRMATORY_SEEDS, dry_run=True,
                        records=_records(tmp_path, wave_cap=31.0))


def test_pilot_gate_and_cap(tmp_path):
    ctx = rw.verify_gates(model="gemma-4-31b-it", wave="pilot", seeds=rw.PILOT_SEEDS, dry_run=True,
                          records=_records(tmp_path))
    assert ctx["cap_usd"] == 2.0
    with pytest.raises(rw.WaveGateError):
        rw.verify_gates(model="gpt-6-luna", wave="pilot", seeds=rw.PILOT_SEEDS, dry_run=True,
                        records=_records(tmp_path / "b"))


class _FakeChat:
    def __init__(self):
        self.idents, self._cur = [], None

    @contextlib.contextmanager
    def call_identity(self, aid, period, n):
        self._cur = (aid, period, n)
        yield
        self._cur = None


class _FlakyMetered:
    """Fails once with a retry inside, as _MeteredBackend does; records the identity seen on every attempt."""

    def __init__(self, chat):
        self.chat = chat

    def answer(self, prompt, *, sampling=None):
        self.chat.idents.append(self.chat._cur)
        self.chat.idents.append(self.chat._cur)          # a retry inside the metered layer
        return type("R", (), {"meta": {"model": "openai/gpt-6-luna", "provider": "OpenAI"}})()


def test_call_identity_is_stable_across_retries_and_advances_per_call():
    chat = _FakeChat()
    s = rw._SeededCalls(_FlakyMetered(chat), chat)
    s.answer("a")
    s.answer("b")
    assert chat.idents == [(0, 0, 0), (0, 0, 0), (0, 0, 1), (0, 0, 1)]
    assert s.reported_models == {"openai/gpt-6-luna"} and s.reported_providers == {"OpenAI"}


def test_dry_run_writes_full_records_and_resumes(tmp_path):
    rec = _records(tmp_path)
    out = tmp_path / "out"
    st = rw.run_wave(model="gpt-6-luna", wave="confirmatory", dry_run=True, out_dir=out, records=rec, max_runs=2)
    assert st["executed_this_session"] == 2 and st["target_runs"] == 54 * 30
    rows = [json.loads(x) for x in (out / "runs.jsonl").read_text().splitlines()]
    for k in ("model", "slug", "provider_pin", "profile", "plan_sha256", "harness_commit", "rival_surplus", "seed"):
        assert k in rows[0]
    assert rows[0]["seed"] == 30 and rows[0]["profile"]["max_tokens"] == 1024
    # the shadow backend seals the real request: digests are filled, identical across runs of one wave
    assert all(len(r["params_digest"]) == 64 and r["params_digest"] == rows[0]["params_digest"] for r in rows)
    assert all(len(r["context_digest"]) == 64 for r in rows)
    st2 = rw.run_wave(model="gpt-6-luna", wave="confirmatory", dry_run=True, out_dir=out, records=rec, max_runs=1)
    keys = [(json.loads(x)["cell_id"], json.loads(x)["seed"]) for x in (out / "runs.jsonl").read_text().splitlines()]
    assert len(keys) == len(set(keys)) == 3 and st2["completed_runs"] == 3


def test_proof_of_concept_gate(tmp_path):
    records = _records(tmp_path)
    ctx = rw.verify_gates(model="gpt-6-luna", wave="proof-of-concept", seeds=rw.POC_SEEDS, dry_run=True,
                          records=records)
    assert ctx["cap_usd"] == rw.POC_CAP_USD == 1.00
    assert not set(rw.POC_SEEDS) & (set(rw.CONFIRMATORY_SEEDS) | set(rw.PILOT_SEEDS))
    with pytest.raises(rw.WaveGateError, match="seed 900"):
        rw.verify_gates(model="gpt-6-luna", wave="proof-of-concept", seeds=(30,), dry_run=True, records=records)
