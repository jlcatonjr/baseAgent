"""K1 X4/X5 tests (offline, zero spend): `check_manifest` on the committed starter manifest
(experiments/harness/llm_uniformity.json) and on seeded defects, and `assert_session`."""
import copy
import hashlib
import json
import pathlib
import shutil

import pytest

from augment.backends import openrouter as OR
from augment.backends import uniformity as U

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "experiments" / "harness" / "llm_uniformity.json"
HAIKU = "anthropic/claude-haiku-4.5"
HAIKU_FILE = "anthropic__claude-haiku-4.5.endpoints.json"


@pytest.fixture()
def manifest():
    return json.loads(MANIFEST_PATH.read_text())


def failures(m, **kw):
    v = U.check_manifest(m, **kw)
    assert v["ok"] is (not v["failures"])
    return v["failures"]


def has(fs, *needles):
    return any(all(n in f for n in needles) for f in fs)


# ------------------------------------------------------------------------------------------ the committed manifest
ROSTER = {("llama-3.1-8b", "deepinfra/fp8"), ("mistral-nemo", "deepinfra/fp8"),
          ("mistral-small-3.2-24b-instruct", "deepinfra/fp8"),
          ("gpt-4o-mini", "openai"), ("claude-haiku-4.5", "amazon-bedrock/global")}


def test_committed_manifest_passes():
    v = U.check_manifest(MANIFEST_PATH)
    assert v == {"ok": True, "failures": [], "entries": 10}


def test_committed_manifest_is_the_k2_provisional_roster(manifest):
    assert manifest["standard"]["provisional"] is True
    assert set(manifest["standard"]["conditions"]) == {"core", "t0"}
    assert manifest["standard"]["conditions"]["core"]["temperature"] == 1.0
    assert manifest["standard"]["conditions"]["t0"]["temperature"] == 0.0
    assert {(m["model"], m["endpoint"]) for m in manifest["models"]} == ROSTER
    # every roster model has a core and a t0 entry (haiku t0: the R20 carve-out, temperature 0 sent, no top_p)
    assert {m["model"] for m in manifest["models"] if m["condition"] == "core"} == {r[0] for r in ROSTER}
    assert {m["model"] for m in manifest["models"] if m["condition"] == "t0"} == {r[0] for r in ROSTER}
    assert all("temperature" in m["profile"] for m in manifest["models"] if m["condition"] == "t0")
    assert not any(m["backend"] == "jev" for m in manifest["models"])      # Jev: not expressible, left out
    for c in manifest["standard"]["conditions"].values():
        assert set(c) == set(U.STANDARD_PARAMS)


# ------------------------------------------------------------------------------------------ seeded defects
def _entry(m, model="llama-3.1-8b", cond="core"):
    return next(e for e in m["models"] if e["model"] == model and e["condition"] == cond)


def test_params_digest_mismatch(manifest):
    _entry(manifest)["params_digest"] = "0" * 64
    assert has(failures(manifest), "llama-3.1-8b/core", "params_digest mismatch")


def test_context_digest_mismatch(manifest):
    _entry(manifest)["context_digest"] = "f" * 64
    assert has(failures(manifest), "context_digest mismatch")


def test_code_change_moves_context_digest(manifest, monkeypatch):
    monkeypatch.setattr(OR, "_MODULE_SHA256", "0" * 64)
    fs = failures(manifest)
    assert has(fs, "context_digest mismatch") and not has(fs, "params_digest mismatch")


def test_sent_value_differs_from_the_standard(manifest):
    e = _entry(manifest)
    e["profile"]["top_p"] = 0.9                                     # digests now stale too; the rule fires regardless
    assert has(failures(manifest), "top_p is sent as 0.9")


def test_t0_entry_with_core_temperature(manifest):
    e = _entry(manifest, cond="t0")
    e["profile"]["temperature"] = 1.0
    assert has(failures(manifest), "llama-3.1-8b/t0", "temperature is sent as 1.0")


def test_a_standard_parameter_neither_sent_nor_fixed_fails(manifest):
    e = _entry(manifest)
    del e["profile"]["min_p"]
    assert has(failures(manifest), "min_p is neither sent")


def test_missing_provider_fixed_reasoning_fails(manifest):
    manifest["provider_fixed"] = [f for f in manifest["provider_fixed"] if f["model"] != "mistral-nemo"]
    assert has(failures(manifest), "mistral-nemo/core", "reasoning is neither sent")


@pytest.mark.parametrize("field,value,why", [("value", "unknown", "unknown provider-fixed value"),
                                             ("value", "low", "!= the standard"),
                                             ("source", "", "no source"),
                                             ("date", "yesterday", "ISO date")])
def test_provider_fixed_defects(manifest, field, value, why):
    manifest["provider_fixed"][0][field] = value
    assert has(failures(manifest), why)


def test_provider_fixed_for_a_sent_parameter_is_contradictory(manifest):
    manifest["provider_fixed"].append({"model": "llama-3.1-8b", "endpoint": "deepinfra/fp8", "parameter": "top_p",
                                       "value": 1, "source": "doc", "date": "2026-09-30"})
    assert has(failures(manifest), "top_p is sent AND recorded as provider-fixed")


def test_stale_provider_fixed_for_an_accepted_parameter(manifest):
    e = _entry(manifest)
    del e["profile"]["top_k"]
    manifest["provider_fixed"].append({"model": "llama-3.1-8b", "endpoint": "deepinfra/fp8", "parameter": "top_k",
                                       "value": 0, "source": "doc", "date": "2026-09-30"})
    fs = failures(manifest)
    assert has(fs, "top_k is recorded as provider-fixed but deepinfra/fp8 accepts it")


def test_orphan_provider_fixed_fails(manifest):
    manifest["provider_fixed"].append({"model": "ghost", "endpoint": "x", "parameter": "top_k", "value": 0,
                                       "source": "doc", "date": "2026-09-30"})
    assert has(failures(manifest), "matches no model entry")


def test_snapshot_sha_mismatch(manifest):
    _entry(manifest)["snapshot"]["sha256"] = "0" * 64
    assert has(failures(manifest), "snapshot sha256 mismatch")


def test_snapshot_file_missing_or_not_bare(manifest):
    _entry(manifest)["snapshot"]["file"] = "../snapshots/x.json"
    _entry(manifest, cond="t0")["snapshot"]["file"] = "nope.endpoints.json"
    fs = failures(manifest)
    assert has(fs, "bare file name") and has(fs, "not found")


def test_open_weights_precision_mismatch(manifest):
    manifest["precision"]["open_weights"] = "bf16"
    assert has(failures(manifest), "quantization 'fp8' != required 'bf16'")


def test_open_weights_must_be_stated(manifest):
    del _entry(manifest)["open_weights"]
    assert has(failures(manifest), "'open_weights' must be true or false")


@pytest.mark.parametrize("where", ["top", "standard", "condition", "entry", "fixed", "snapshot"])
def test_unknown_keys_fail(manifest, where):
    target = {"top": manifest, "standard": manifest["standard"],
              "entry": _entry(manifest), "fixed": manifest["provider_fixed"][0],
              "snapshot": _entry(manifest)["snapshot"],
              "condition": manifest["standard"]["conditions"]["core"]}[where]
    target["repetition_penalty"] = 1.0
    fs = failures(manifest)
    assert has(fs, "unknown")


def test_condition_must_be_a_full_set(manifest):
    del manifest["standard"]["conditions"]["t0"]["presence_penalty"]
    assert has(failures(manifest), "standard.conditions.t0", "missing ['presence_penalty']")


def test_unknown_standard_value(manifest):
    manifest["standard"]["conditions"]["core"]["reasoning"] = "unknown"
    assert has(failures(manifest), "unknown value does not conform")


def test_unknown_condition_and_duplicate_entry(manifest):
    manifest["models"].append(copy.deepcopy(_entry(manifest)))
    manifest["models"][-1]["condition"] = "hot"
    manifest["models"].append(copy.deepcopy(_entry(manifest)))
    fs = failures(manifest)
    assert has(fs, "unknown condition 'hot'") and has(fs, "duplicate (model, condition)")


def test_profile_that_does_not_build_fails(manifest):
    _entry(manifest)["profile"]["max_tokens"] = 10 ** 9
    assert has(failures(manifest), "does not build against its snapshot")


def test_wrong_schema_and_non_object(manifest):
    manifest["schema"] = "v0"
    assert has(failures(manifest), "schema")
    assert U.check_manifest([])["ok"] is False
    assert U.check_manifest("/nonexistent/manifest.json")["ok"] is False


# ------------------------------------------------------------------------------------------ policy / blessing
def _haiku_manifest(manifest, tmp_path, exception=True):
    """A haiku@anthropic entry built from the committed snapshot: top_p sent, temperature provider-fixed 1.0 (the
    endpoint refuses temperature together with top_p), seed covered by the Anthropic policy exception. Its
    penalties/top_k/min_p are recorded provider-fixed with a (test) source."""
    d = tmp_path / "snaps"
    d.mkdir()
    for f in (OR.SNAPSHOT_DIR).glob("*.endpoints.json"):
        shutil.copy(f, d / f.name)
    raw = (d / HAIKU_FILE).read_bytes()
    prof = {"provider": "anthropic", "slug": HAIKU, "max_tokens": 8, "top_p": 1}
    be = OR.ChatBackend.from_profile(prof, key=None, transport=U._refusing_transport,
                                     endpoint_snapshot=json.loads(raw))
    starter = ("llama-3.1-8b", "mistral-nemo")
    manifest["models"] = [e for e in manifest["models"] if e["condition"] == "core" and e["model"] in starter]
    manifest["provider_fixed"] = [f for f in manifest["provider_fixed"] if f["model"] in starter]
    manifest["models"].append({"model": "claude-haiku-4.5", "condition": "core", "backend": "chat", "slug": HAIKU,
                               "endpoint": "anthropic", "open_weights": False,
                               "snapshot": {"file": HAIKU_FILE, "sha256": hashlib.sha256(raw).hexdigest()},
                               "profile": prof, "params_digest": be.params_digest,
                               "context_digest": be.context_digest})
    fx = lambda par, v, **kw: dict({"model": "claude-haiku-4.5", "endpoint": "anthropic", "parameter": par,
                                    "value": v, "source": "test fixture", "date": "2026-09-30"}, **kw)
    manifest["provider_fixed"] += [
        fx("temperature", 1.0, not_sendable_reason="the endpoint refuses temperature with top_p"),
        fx("frequency_penalty", 0), fx("presence_penalty", 0), fx("min_p", 0),
        fx("top_k", 0, not_sendable_reason="test: documented default"), fx("reasoning", "none",
                                                                           not_sendable_reason="test: default off")]
    if exception:
        manifest["policy_exceptions"] = [{"parameter": "seed_policy", "provider_names": ["Anthropic"],
                                          "reason": "R12: we need to be able to use Anthropic", "approver": "Jim",
                                          "date": "2026-09-30"}]
    return d


def test_anthropic_seed_policy_exception_passes(manifest, tmp_path):
    d = _haiku_manifest(manifest, tmp_path)
    assert failures(manifest, snapshots_dir=d) == []


def test_without_the_exception_the_anthropic_seed_fails(manifest, tmp_path):
    d = _haiku_manifest(manifest, tmp_path, exception=False)
    assert has(failures(manifest, snapshots_dir=d), "claude-haiku-4.5/core", "seed_policy is neither sent")


@pytest.mark.parametrize("exc,why", [
    ({"parameter": "temperature", "provider_names": ["Anthropic"]}, "no policy exception is allowed for 'temperature'"),
    ({"parameter": "seed_policy", "provider_names": ["DeepInfra"]}, "subset of ['Amazon Bedrock', 'Anthropic']"),
    ({"parameter": "top_k", "provider_names": ["Anthropic"]}, "subset of ['OpenAI']"),
    ({"parameter": "seed_policy", "provider_names": ["Anthropic"], "approver": ""}, "'approver' is required"),
])
def test_policy_exception_defects(manifest, tmp_path, exc, why):
    d = _haiku_manifest(manifest, tmp_path)
    manifest["policy_exceptions"][0].update(exc)
    assert has(failures(manifest, snapshots_dir=d), why)


def test_the_exception_does_not_cover_a_non_anthropic_endpoint(manifest, tmp_path):
    d = _haiku_manifest(manifest, tmp_path)
    del _entry(manifest)["profile"]["seed_policy"]
    assert has(failures(manifest, snapshots_dir=d), "llama-3.1-8b/core", "seed_policy is neither sent")


def test_ga_decided_parameter_needs_a_blessing(manifest):
    manifest["standard"]["ga_decided"] = ["temperature"]
    manifest["models"] = [e for e in manifest["models"] if e["condition"] == "core"]
    assert has(failures(manifest), "temperature is GA-decided")
    manifest["modeler_blessing"] = [{"parameter": "temperature", "value": 1.0, "blessed_by": "Kevin",
                                     "date": "2026-09-30"}]
    assert failures(manifest) == []
    manifest["modeler_blessing"][0]["value"] = 0.7
    assert has(failures(manifest), "temperature is GA-decided")


def test_blessing_for_a_non_ga_parameter_fails(manifest):
    manifest["modeler_blessing"] = [{"parameter": "top_p", "value": 1, "blessed_by": "Kevin", "date": "2026-09-30"}]
    assert has(failures(manifest), "not a GA-decided parameter")


# ------------------------------------------------------------------------------------------ X5 assert_session
def _live(manifest, model="llama-3.1-8b", cond="core", **over):
    e = _entry(manifest, model, cond)
    return OR.ChatBackend.from_profile(dict(e["profile"], **over), key=None, transport=U._refusing_transport)


def test_assert_session_passes_for_the_matching_backend(manifest):
    be = _live(manifest)
    got = U.assert_session(be, manifest, "llama-3.1-8b", "core")
    assert got["params_digest"] == be.params_digest
    U.assert_session(be, MANIFEST_PATH, "llama-3.1-8b", "core")          # a path works too


def test_assert_session_refuses_the_wrong_condition_or_model(manifest):
    be = _live(manifest)
    with pytest.raises(U.UniformityError, match="params_digest"):
        U.assert_session(be, manifest, "llama-3.1-8b", "t0")
    with pytest.raises(U.UniformityError, match="params_digest"):
        U.assert_session(be, manifest, "mistral-nemo", "core")


def test_assert_session_refuses_a_changed_profile_or_code(manifest, monkeypatch):
    with pytest.raises(U.UniformityError):
        U.assert_session(_live(manifest, max_tokens=9), manifest, "llama-3.1-8b", "core")
    monkeypatch.setattr(OR, "_MODULE_SHA256", "0" * 64)
    with pytest.raises(U.UniformityError, match="context_digest"):
        U.assert_session(_live(manifest), manifest, "llama-3.1-8b", "core")


def test_assert_session_refuses_missing_or_ambiguous_entries(manifest):
    be = _live(manifest)
    with pytest.raises(U.UniformityError, match="0 entries"):
        U.assert_session(be, manifest, "llama-3.1-8b", "hot")
    manifest["models"].append(copy.deepcopy(_entry(manifest)))
    with pytest.raises(U.UniformityError, match="2 entries"):
        U.assert_session(be, manifest, "llama-3.1-8b", "core")
    assert issubclass(U.UniformityError, OR.ProfileMismatch)


def test_exceptions_bind_the_model_not_only_the_provider(manifest):
    """R17/R18 carve-outs are keyed on (snapshot provider_name, slug rule): gpt-4o-mini's top_k exception covers
    OpenAI for that slug only, and the Anthropic seed exception on Amazon Bedrock covers anthropic/* slugs only."""
    assert U._exception_allows("top_k", "OpenAI", "openai/gpt-4o-mini")
    assert not U._exception_allows("top_k", "OpenAI", "openai/gpt-4o-mini-search-preview")
    assert not U._exception_allows("top_k", "OpenAI", "openai/gpt-4o")
    assert U._exception_allows("seed_policy", "Amazon Bedrock", "anthropic/claude-haiku-4.5")
    assert not U._exception_allows("seed_policy", "Amazon Bedrock", "meta-llama/llama-3.1-8b-instruct")
    assert not U._exception_allows("seed_policy", "OpenAI", "openai/gpt-4o-mini")


def test_without_the_r18_exception_gpt_4o_mini_fails(manifest):
    manifest["policy_exceptions"] = [x for x in manifest["policy_exceptions"] if x["provider_names"] != ["OpenAI"]]
    fs = failures(manifest)
    assert has(fs, "gpt-4o-mini/core", "top_k is neither sent") and has(fs, "gpt-4o-mini/core", "min_p is neither")


# ------------------------------------------------------------------------------------------ R20 condition scoping
def _top_p_exc(manifest):
    return next(x for x in manifest["policy_exceptions"] if x["parameter"] == "top_p")


def _haiku_temp_fixed(manifest):
    return next(f for f in manifest["provider_fixed"]
                if f["model"] == "claude-haiku-4.5" and f["parameter"] == "temperature")


def test_haiku_t0_passes_under_the_scoped_top_p_exception(manifest):
    e = _entry(manifest, "claude-haiku-4.5", "t0")
    assert e["profile"]["temperature"] == 0.0 and "top_p" not in e["profile"]
    assert _entry(manifest, "claude-haiku-4.5", "core")["profile"]["top_p"] == 1
    x = _top_p_exc(manifest)
    assert x["conditions"] == ["t0"] and x["value"] == 0.999 and "0.999" in x["reason"] and x["source"]
    assert _haiku_temp_fixed(manifest)["conditions"] == ["core"]
    assert failures(manifest) == []


def test_without_the_top_p_exception_haiku_t0_fails(manifest):
    manifest["policy_exceptions"].remove(_top_p_exc(manifest))
    fs = failures(manifest)
    assert has(fs, "claude-haiku-4.5/t0", "top_p is neither sent") and not has(fs, "claude-haiku-4.5/core")


def test_an_unscoped_top_p_exception_fails(manifest):
    del _top_p_exc(manifest)["conditions"]
    fs = failures(manifest)
    assert has(fs, "a top_p exception must be scoped to exactly conditions ['t0']")
    assert has(fs, "claude-haiku-4.5/t0", "top_p is neither sent")      # the invalid exception covers nothing


@pytest.mark.parametrize("conds", [["core"], ["core", "t0"]])
def test_a_top_p_exception_scoped_to_core_fails(manifest, conds):
    _top_p_exc(manifest)["conditions"] = conds
    assert has(failures(manifest), "a top_p exception must be scoped to exactly conditions ['t0']")


def test_a_top_p_exception_does_not_cover_core(manifest):
    del _entry(manifest, "claude-haiku-4.5", "core")["profile"]["top_p"]
    assert has(failures(manifest), "claude-haiku-4.5/core", "top_p is neither sent")


@pytest.mark.parametrize("field", ["value", "source"])
def test_a_top_p_exception_must_state_value_and_source(manifest, field):
    _top_p_exc(manifest)[field] = "unknown" if field == "value" else ""
    assert has(failures(manifest), "must state the documented 'value' and its 'source'")


def test_top_p_exception_is_anthropic_on_bedrock_only():
    assert U._exception_allows("top_p", "Amazon Bedrock", "anthropic/claude-haiku-4.5")
    assert not U._exception_allows("top_p", "Anthropic", "anthropic/claude-haiku-4.5")
    assert not U._exception_allows("top_p", "Amazon Bedrock", "meta-llama/llama-3.1-8b-instruct")


def test_scoped_provider_fixed_respects_conditions(manifest):
    # the core-scoped temperature row does not apply to t0: widening it to t0 collides with the sent temperature
    _haiku_temp_fixed(manifest)["conditions"] = ["core", "t0"]
    assert has(failures(manifest), "claude-haiku-4.5/t0", "temperature is sent AND recorded as provider-fixed")
    # unscoped (all conditions) collides the same way
    del _haiku_temp_fixed(manifest)["conditions"]
    assert has(failures(manifest), "claude-haiku-4.5/t0", "temperature is sent AND recorded as provider-fixed")


def test_scoped_provider_fixed_out_of_scope_does_not_cover(manifest):
    _haiku_temp_fixed(manifest)["conditions"] = ["t0"]
    fs = failures(manifest)
    assert has(fs, "claude-haiku-4.5/core", "temperature is neither sent")
    assert has(fs, "claude-haiku-4.5/t0", "temperature is sent AND recorded as provider-fixed")


def test_scope_naming_an_unknown_condition_fails(manifest):
    _haiku_temp_fixed(manifest)["conditions"] = ["hot"]
    _top_p_exc(manifest)["conditions"] = ["t1"]
    fs = failures(manifest)
    assert has(fs, "provider_fixed[", "unknown condition(s) ['hot']")
    assert has(fs, "policy_exceptions[", "unknown condition(s) ['t1']")


def test_stale_check_respects_scoping(manifest):
    manifest["models"] = [e for e in manifest["models"]
                          if not (e["model"] == "claude-haiku-4.5" and e["condition"] == "core")]
    fs = failures(manifest)
    # the core-scoped temperature row now matches no model entry in its scope, though haiku/t0 exists
    assert has(fs, "'claude-haiku-4.5', 'amazon-bedrock/global', 'temperature'", "matches no model entry")


def test_overlapping_scoped_provider_fixed_is_a_duplicate(manifest):
    row = dict(_haiku_temp_fixed(manifest), conditions=["core"])
    manifest["provider_fixed"].append(row)
    assert has(failures(manifest), "duplicate entry for ('claude-haiku-4.5'")
