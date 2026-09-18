"""Tests for augment/llm_params.py — the provider-keyed mutatable-LLM-parameter registry.

Covers the security-relevant invariants (egress_safe field-identity guard, fail-closed unknown provider,
non-egress-safe never returned, forbidden fields never mutatable) and the mutation/clamp determinism.
"""
import random

import pytest

from augment import llm_params as lp
from augment.llm_params import (
    ParamDescriptor,
    SAMPLING_ONLY_FIELDS,
    MUTATABLE_LLM_PARAMS,
    assert_schema_ok,
    mutatable_params,
    draw_genome,
    mutate_param,
    mutate_genome,
    to_call_kwargs,
)


def test_shipped_schema_is_valid():
    # Called at import already, but assert it stays true and is idempotent.
    assert_schema_ok()


def test_every_egress_safe_field_is_in_allowlist():
    for (_prov, _mod), descs in MUTATABLE_LLM_PARAMS.items():
        for d in descs:
            if d.egress_safe:
                assert d.name in SAMPLING_ONLY_FIELDS


def test_unknown_provider_is_empty_failclosed():
    assert mutatable_params("nope", "nope") == ()
    assert draw_genome("nope", "nope") == {}
    assert to_call_kwargs("nope", "nope", {"temperature": 0.9}) == {}


def test_mutatable_excludes_non_egress_safe(monkeypatch):
    key = ("dummy", "m")
    reg = dict(MUTATABLE_LLM_PARAMS)
    reg[key] = (
        ParamDescriptor("temperature", "continuous", 0.0, 2.0, 0.8, egress_safe=True),
        ParamDescriptor("top_p", "continuous", 0.0, 1.0, 0.9, egress_safe=False),  # not exposed
    )
    monkeypatch.setattr(lp, "MUTATABLE_LLM_PARAMS", reg)
    names = [d.name for d in mutatable_params(*key)]
    assert names == ["temperature"]
    # to_call_kwargs must also drop the non-egress-safe key even if a value is supplied.
    assert to_call_kwargs(*key, {"temperature": 1.0, "top_p": 0.5}) == {"temperature": 1.0}


def test_schema_rejects_forbidden_field_marked_egress_safe(monkeypatch):
    reg = dict(MUTATABLE_LLM_PARAMS)
    reg[("bad", "m")] = (ParamDescriptor("stop", "continuous", 0.0, 1.0, 0.0, egress_safe=True),)
    monkeypatch.setattr(lp, "MUTATABLE_LLM_PARAMS", reg)
    with pytest.raises(ValueError):
        assert_schema_ok()


def test_schema_rejects_offlist_field_marked_egress_safe(monkeypatch):
    reg = dict(MUTATABLE_LLM_PARAMS)
    # A name that is neither forbidden nor in the allowlist still cannot be egress_safe.
    reg[("bad", "m")] = (ParamDescriptor("mystery_knob", "continuous", 0.0, 1.0, 0.0, egress_safe=True),)
    monkeypatch.setattr(lp, "MUTATABLE_LLM_PARAMS", reg)
    with pytest.raises(ValueError):
        assert_schema_ok()


def test_clamp_respects_bounds_and_kind():
    d_cont = ParamDescriptor("temperature", "continuous", 0.0, 2.0, 0.8, egress_safe=True)
    d_int = ParamDescriptor("top_k", "integer", 1, 100, 40, egress_safe=True)
    assert d_cont.clamp(5.0) == 2.0
    assert d_cont.clamp(-1.0) == 0.0
    assert d_int.clamp(1000) == 100 and isinstance(d_int.clamp(1000), int)
    assert d_int.clamp(0) == 1


def test_mutate_param_stays_in_bounds_and_is_deterministic():
    d = ParamDescriptor("temperature", "continuous", 0.0, 2.0, 0.8, egress_safe=True)
    for seed in range(20):
        rng = random.Random(seed)
        v = 0.8
        for _ in range(200):
            v = mutate_param(d, v, 0.5, rng)
            assert 0.0 <= v <= 2.0
    # determinism: same seed → same trajectory
    a = random.Random(7); b = random.Random(7)
    va = vb = 1.0
    for _ in range(50):
        va = mutate_param(d, va, 0.3, a)
        vb = mutate_param(d, vb, 0.3, b)
    assert va == vb


def test_mutate_param_no_op_when_rate_zero_or_not_fired():
    d = ParamDescriptor("temperature", "continuous", 0.0, 2.0, 0.8, egress_safe=True)
    rng = random.Random(1)
    assert mutate_param(d, 0.8, 0.0, rng) == 0.8  # r<=0 is a clamped no-op
    # a rate that essentially never fires leaves the value (clamped) unchanged over the draw
    hi_rng = random.Random(2)
    val = mutate_param(d, 0.8, 1e-9, hi_rng)
    assert val == 0.8


def test_mutate_genome_drops_stale_keys_failclosed():
    prov, mod = ("ollama", "qwen3:8b")
    g = draw_genome(prov, mod)
    g["stop"] = "STOP"          # a hostile/stale non-registry key
    g["temperature"] = 1.2
    rng = random.Random(3)
    out = mutate_genome(prov, mod, g, 0.2, rng)
    assert "stop" not in out                      # never carried through
    assert set(out) == {d.name for d in mutatable_params(prov, mod)}


def test_to_call_kwargs_only_egress_safe_and_clamped():
    prov, mod = ("ollama", "qwen3:8b")
    g = draw_genome(prov, mod)
    g["temperature"] = 99.0     # out of range → must clamp to hi
    g["stop"] = "x"             # forbidden → must be dropped
    kw = to_call_kwargs(prov, mod, g)
    assert kw["temperature"] == 2.0
    assert "stop" not in kw
    assert set(kw) <= {d.name for d in mutatable_params(prov, mod)}


def test_draw_genome_starts_at_defaults():
    prov, mod = ("ollama", "qwen3:8b")
    g = draw_genome(prov, mod)
    for d in mutatable_params(prov, mod):
        assert g[d.name] == d.default
