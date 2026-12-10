"""Offline tests of experiments/harness/_live_spend.py (K10 step 4): the one key reader and the spend-cap core shared
by the K2 and A12 live preflights. No network, no real key, no real .env."""
import math
import os

import pytest

from augment.backends import openrouter as OR
from experiments.harness import _live_spend as LS
from experiments.harness import a12_live_preflight as P
from experiments.harness import k2_preflight as K


def test_both_preflights_use_the_shared_reader_and_core():
    assert K.read_env_key is LS.read_env_key and P.read_env_key is LS.read_env_key
    for mod in (K, P):
        src = open(mod.__file__).read()
        assert "def read_env_key" not in src and "1e-12" not in src
        assert "LIFECYCLE: one-shot" in src                  # both stay one-shot scripts


def test_reader_takes_only_the_openrouter_key_and_leaves_the_environment_alone(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("OTHER_SECRET=nope\nopenrouter_API_KEY=\n# OPENROUTER_API_KEY=commented\n"
                   "OPENROUTER_API_KEY=\nexport OPENROUTER_API_KEY='sk-or-x'\nopenrouter_API_KEY=second\n")
    before = dict(os.environ)
    touched = []
    monkeypatch.setattr(os, "putenv", lambda *a: touched.append(a))
    monkeypatch.setattr(os, "unsetenv", lambda *a: touched.append(a))
    assert LS.read_env_key(env) == "sk-or-x"               # the first non-empty key line, either spelling
    assert dict(os.environ) == before and touched == []
    assert "OTHER_SECRET" not in os.environ


@pytest.mark.parametrize("body", ["", "OTHER=1\n", "OPENROUTER_api_key=sk-other-case\n", "OPENROUTER_API_KEY=\"\"\n"])
def test_reader_fails_closed_without_leaking(tmp_path, body):
    (tmp_path / ".env").write_text(body)
    with pytest.raises(SystemExit) as ei:
        LS.read_env_key(tmp_path / ".env")
    assert "no OPENROUTER_API_KEY" in str(ei.value) and "sk-" not in str(ei.value)
    with pytest.raises(SystemExit, match="not found"):
        LS.read_env_key(tmp_path / "missing" / ".env")


def test_reader_accepts_the_env_spelling_first_in_file_order(tmp_path, monkeypatch):
    # Operator decision (2 Oct 2026): the .env spelling `openrouter_API_KEY` is baseAgent's simulation key, distinct
    # from Goose's; accepted exactly as the Node backend does. The process environment is never consulted.
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-from-environment")
    env = tmp_path / ".env"
    env.write_text("openrouter_API_KEY=sk-lower\nOPENROUTER_API_KEY=sk-upper\n")
    assert LS.read_env_key(env) == "sk-lower"
    env.write_text("OPENROUTER_API_KEY=sk-upper\nopenrouter_API_KEY=sk-lower\n")
    assert LS.read_env_key(env) == "sk-upper"
    env.write_text("OTHER=1\n")
    with pytest.raises(SystemExit):
        LS.read_env_key(env)                                # never falls back to the environment


def test_committed_counts_unsettled_reservations():
    assert LS.committed({0: 0.3, 1: 0.25}, {0: 0.1}) == pytest.approx(0.35)
    assert LS.committed({}, {}) == 0


def test_over_cap():
    assert not LS.over_cap(0.2, 0.1, 0.3)                   # exactly at the cap (float slack) is allowed
    assert LS.over_cap(0.2, 0.1000001, 0.3)


@pytest.mark.parametrize("cost,want", [(1e-5, 1e-5), (0, 0.0), (None, 0.5), (True, 0.5), (-1.0, 0.5),
                                       (math.nan, 0.5), (math.inf, 0.5), ("0.1", 0.5)])
def test_settled_cost(cost, want):
    assert LS.settled_cost(cost, 0.5) == want


def test_k2_budget_uses_the_core():
    b = K.Budget(0.01)
    r = b.reserve(0.006, "a")
    b.settle(r, float("nan"))                               # malformed report: the reservation stands
    assert b.committed() == pytest.approx(0.006)
    with pytest.raises(K.CapExceeded):
        b.reserve(0.0041, "b")


def test_k2_canonical_is_or_canonical_json():
    obj = {"b": [1, 2.5, "é"], "a": {"z": None, "y": True}}
    assert K.canonical(obj) == OR.canonical_json(obj)
    with pytest.raises(ValueError):                         # canonical_json refuses NaN (json.dumps alone did not)
        K.canonical({"x": math.nan})


def test_model_dated_suffix_means_a_dated_suffix():
    slug = "typesafe/jev-1.13"
    assert K.dated_suffix_flags([f"{slug}-20260917"], slug) == [True]
    assert K.dated_suffix_flags([slug], slug) == [False]
    assert K.dated_suffix_flags(["typesafe/other-model"], slug) == [False]     # a mismatch is NOT "dated"
    assert K.dated_suffix_flags([f"{slug}-20261399"], slug) == [False]         # not a calendar date
    assert K.dated_suffix_flags([], slug) == []
