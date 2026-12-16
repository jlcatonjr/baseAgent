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
from augment.backends import uniformity_manifest as UM
from experiments.harness.uniformity_policy_pin import APPROVED_POLICY_SHA256 as PIN

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "experiments" / "harness" / "llm_uniformity.json"
HAIKU = "anthropic/claude-haiku-4.5"
HAIKU_FILE = "anthropic__claude-haiku-4.5.endpoints.json"


# The policy pin (PIN, experiments/harness/uniformity_policy_pin.py) covers the three policy blocks,
# `allowed_exceptions`, `reasoning_reporting` and `provider_fixed` (UM.POLICY_BLOCKS, UM.policy_object). The committed
# manifest carries no "pending" placeholder (AC-G1, Kevin Vallier, 3 Oct 2026; AC-G1b option (b), Jim Caton, 4 Oct
# 2026), and it passes under PIN with no failure at all. PIN changes only with the operator's approval and an
# @security review of all three blocks; until a policy edit is re-pinned that way, test_committed_manifest_passes,
# test_the_pin_equals_the_committed_policy and the api_lite manifest runner tests fail (fail-closed, by design).
#
# The mechanism tests run on a FIXTURE: the committed manifest with any "pending" placeholder replaced by a real-name
# approver (`approved`; a no-op today, kept so a future staged row is handled the same way), checked under that
# fixture's own pin (FIXTURE_PIN).
COMMITTED = json.loads(MANIFEST_PATH.read_text())
AS_IF_APPROVED = "Kevin, Jim (test fixture: as if AC-G1 approved)"


def approved(m):
    """A deep copy of `m` with every "pending" approver placeholder (and pending rule decision) replaced by a real
    name: the rows check_manifest honours (allowed_exceptions + its rules, policy_exceptions, provider_fixed,
    reasoning_reporting, modeler_blessing)."""
    m = copy.deepcopy(m)
    pend = lambda v: isinstance(v, str) and "pending" in v.lower()
    pol = m.get("allowed_exceptions")
    if isinstance(pol, dict):
        if pend(pol.get("approver")):
            pol["approver"] = "Jim (2026-09-30: R12, R17, R20); " + AS_IF_APPROVED
        for r in pol.get("rules", []):
            if pend(r.get("decision")):
                r["decision"] = AS_IF_APPROVED
    for key, field in (("policy_exceptions", "approver"), ("provider_fixed", "approver"),
                       ("reasoning_reporting", "approver"), ("modeler_blessing", "blessed_by")):
        for row in m.get(key, []):
            if pend(row.get(field)):
                row[field] = AS_IF_APPROVED
    return m


FIXTURE = approved(COMMITTED)
FIXTURE_PIN = UM.policy_sha256(FIXTURE)


@pytest.fixture()
def manifest():
    return copy.deepcopy(FIXTURE)


@pytest.fixture()
def committed():
    return json.loads(MANIFEST_PATH.read_text())


# 0.2.6 moved gemma-4-31b-it to deepinfra/fp8 (R2's own precision), so no committed entry needs R2's named exception any
# more. The exception MECHANISM stays tested on 0.2.5's crusoe/bf16 entries and exception (tests/fixtures).
CRUSOE_V025 = json.loads((ROOT / "tests" / "fixtures" / "gemma4_crusoe_bf16_v025.json").read_text())


@pytest.fixture()
def crusoe_manifest(manifest):
    """The fixture manifest with gemma-4-31b-it back at crusoe/bf16 and R2's named bf16 exception, as in 0.2.5."""
    gem = [i for i, e in enumerate(manifest["models"]) if e["model"] == "gemma-4-31b-it"]
    assert len(gem) == 2
    for i, e in zip(gem, CRUSOE_V025["models"]):
        manifest["models"][i] = copy.deepcopy(e)
    manifest["precision"]["exceptions"] = copy.deepcopy(CRUSOE_V025["exceptions"])
    return manifest


def failures(m, **kw):
    kw.setdefault("approved_policy_sha256", FIXTURE_PIN)
    v = U.check_manifest(m, **kw)
    assert v["ok"] is (not v["failures"])
    return v["failures"]


def repinned(m, **kw):
    """`failures` under `m`'s OWN policy pin: as if the edited policy blocks had been re-approved."""
    return failures(m, approved_policy_sha256=UM.policy_sha256(m), **kw)


def has(fs, *needles):
    return any(all(n in f for n in needles) for f in fs)


# ------------------------------------------------------------------------------------------ the committed manifest
# harness-a12-v5 (6 Oct 2026; Kevin, kevin-status-and-questions-2026-10-06.md §6; Jim, operator): gemma-3-27b-it moved
# from deepinfra/fp8 to parasail/fp8 and llama-3.3-70b-instruct from deepinfra/turbo to akashml/fp8.
ROSTER = {("llama-3.1-8b", "deepinfra/fp8"), ("mistral-nemo", "deepinfra/fp8"),
          ("mistral-small-3.2-24b-instruct", "deepinfra/fp8"), ("gemma-3-27b-it", "parasail/fp8"),
          ("gpt-4o-mini", "openai"), ("claude-haiku-4.5", "amazon-bedrock/global"),
          # P3 harness-a12-v3 (step 10), approved: AC-G1 (Kevin, 3 Oct 2026) and AC-G1b (Jim, 4 Oct 2026)
          ("llama-3.3-70b-instruct", "akashml/fp8"), ("qwen3-30b-a3b-instruct-2507", "nebius/fp8"),
          ("gemini-2.5-flash-lite", "google-ai-studio"), ("gpt-4.1-mini", "openai"),
          # baseAgent 0.2.2 (Kevin's roster decision of 13 Oct 2026; R2's named bf16 exception, Jim, 18 Oct 2026)
          ("gemma-4-31b-it", "deepinfra/fp8"),             # 0.2.6: from crusoe/bf16 (R2's own precision; no exception)
          # baseAgent 0.2.4 (Jim Caton, 21 Oct 2026): gemini-3.1-flash-lite replaces gemini-2.5-flash-lite
          ("gemini-3.1-flash-lite", "google-vertex/global"),
          # baseAgent 0.2.8 (Kevin's proposal of 26 Oct 2026, agreed 3 Nov 2026): core only, no t0 (no temperature)
          ("gpt-6-luna", "openai"),
          # post-1.4.0 (Kevin's ruling of 16 Dec 2026; Jim Caton, 16 Dec 2026): core only, no t0 (no temperature)
          ("claude-haiku-5.5", "anthropic")}
CORE_ONLY = {"gpt-6-luna", "claude-haiku-5.5"}
V3_MODELS = {"llama-3.3-70b-instruct", "qwen3-30b-a3b-instruct-2507", "gemini-2.5-flash-lite", "gpt-4.1-mini"}
EXCLUDED = {"llama-3.1-8b", "mistral-nemo", "mistral-small-3.2-24b-instruct", "claude-haiku-4.5"}


def test_every_profile_carries_the_keys_the_configuration_requires():
    """A market run's manifest refuses a profile without one of the required keys (ac_sim02.resolve_arm); the screen
    does not build one, so it does not catch this. gpt-6-luna's 0.2.8 entry left out temperature. Null is allowed: the
    key is required, its value is not, and a null temperature is not sent."""
    newest = max((ROOT / "Projects" / "AgenticCapital" / "experiment1" / "config").glob("experiment1_v*.json"),
                 key=lambda f: int(f.stem.rsplit("_v", 1)[1]))
    need = json.loads(newest.read_text())["llm"]["profile_keys"]
    assert "temperature" in need
    missing = [(m["model"], m["condition"], k) for m in COMMITTED["models"] for k in need if k not in m["profile"]]
    assert missing == []


def test_a_null_temperature_leaves_lunas_request_unchanged():
    """The 0.2.9 correction changes the profile, not what is sent."""
    entry = next(m for m in COMMITTED["models"] if m["model"] == "gpt-6-luna")
    assert entry["profile"]["temperature"] is None
    assert "temperature" not in OR.ChatBackend.from_profile(entry["profile"], key="x").effective_settings()["request"]


def test_committed_manifest_passes():
    """The real gate: the committed manifest passes under the code-reviewed pin, with no failure at all."""
    v = U.check_manifest(MANIFEST_PATH, approved_policy_sha256=PIN)
    assert v == {"ok": True, "failures": [], "entries": 26}


def test_the_fixture_passes_as_if_the_policy_were_approved():
    v = U.check_manifest(FIXTURE, approved_policy_sha256=FIXTURE_PIN)
    assert v == {"ok": True, "failures": [], "entries": 26}


def test_no_honoured_row_reads_pending(committed):
    pend = lambda v: isinstance(v, str) and "pending" in v.lower()
    pol = committed["allowed_exceptions"]
    assert not pend(pol["approver"]) and not any(pend(r.get("decision")) for r in pol["rules"])
    for key, field in (("policy_exceptions", "approver"), ("provider_fixed", "approver"),
                       ("reasoning_reporting", "approver"), ("modeler_blessing", "blessed_by")):
        assert not any(pend(r.get(field)) for r in committed.get(key, [])), key
    assert committed == FIXTURE                                       # so the fixture is the committed manifest


# ------------------------------------------------------------------------------------------ B2: the policy pin
def test_the_pin_equals_the_committed_policy(committed):
    """The pin equals the sha256 of the three committed policy blocks (allowed_exceptions, reasoning_reporting,
    provider_fixed)."""
    assert UM.policy_sha256(committed) == PIN
    blocks = {"allowed_exceptions": committed["allowed_exceptions"],
              "reasoning_reporting": committed["reasoning_reporting"], "provider_fixed": committed["provider_fixed"]}
    assert PIN == hashlib.sha256(OR.canonical_json(blocks)).hexdigest()


def test_the_pinned_object_is_the_three_policy_blocks(manifest):
    """policy_sha256 = sha256(canonical_json({block: manifest[block]} for the present POLICY_BLOCKS)); an absent
    block is left out, so absent and empty differ."""
    assert UM.POLICY_BLOCKS == ("allowed_exceptions", "reasoning_reporting", "provider_fixed")
    assert UM.policy_object(manifest) == {"allowed_exceptions": manifest["allowed_exceptions"],
                                          "reasoning_reporting": manifest["reasoning_reporting"],
                                          "provider_fixed": manifest["provider_fixed"]}
    assert UM.policy_sha256(manifest) == hashlib.sha256(OR.canonical_json(UM.policy_object(manifest))).hexdigest()
    before = UM.policy_sha256(manifest)
    manifest["reasoning_reporting"][0]["note"] += " (edited)"
    assert UM.policy_sha256(manifest) != before
    before = UM.policy_sha256(manifest)
    manifest["provider_fixed"][0]["source"] += " (edited)"
    assert UM.policy_sha256(manifest) != before
    del manifest["reasoning_reporting"]
    assert UM.policy_object(manifest) == {"allowed_exceptions": manifest["allowed_exceptions"],
                                          "provider_fixed": manifest["provider_fixed"]}
    absent = UM.policy_sha256(manifest)
    manifest["reasoning_reporting"] = []
    assert UM.policy_sha256(manifest) != absent
    del manifest["reasoning_reporting"], manifest["allowed_exceptions"], manifest["provider_fixed"]
    assert UM.policy_object(manifest) == {}


def test_without_a_pin_the_manifest_fails_closed(manifest):
    v = U.check_manifest(MANIFEST_PATH)
    assert v["ok"] is False
    assert has(v["failures"], "no approved policy pin was given")
    assert has(v["failures"], "gemini-2.5-flash-lite/core", "top_k is neither sent")   # an unpinned policy allows nothing
    assert U.check_manifest(manifest, allow_unpinned_policy=True)["ok"] is True  # tests-only waiver


def test_a_wrong_pin_fails(manifest):
    fs = failures(manifest, approved_policy_sha256="0" * 64)
    assert has(fs, "differs from the approved policy pin")
    assert has(fs, "claude-haiku-4.5/t0", "top_p is neither sent")


@pytest.mark.parametrize("edit", ["widen", "note", "approver", "reasoning_flip", "reasoning_approver",
                                  "reasoning_drop"])
def test_the_manifest_author_cannot_approve_their_own_exception(manifest, edit):
    pol = manifest["allowed_exceptions"]
    if edit == "widen":                  # a self-approved new carve-out: temperature for anything on DeepInfra
        pol["rules"].append({"parameter": "temperature", "provider_name": "DeepInfra", "slug_rule": "meta-llama/"})
    elif edit == "note":
        pol["note"] += " (edited)"
    elif edit == "approver":
        pol["approver"] = "someone else"
    elif edit == "reasoning_flip":       # a self-approved "does not report": switches part of the reasoning halt off
        manifest["reasoning_reporting"][0]["reports_reasoning_tokens"] = False
    elif edit == "reasoning_approver":
        manifest["reasoning_reporting"][0]["approver"] = "someone else"
    else:
        del manifest["reasoning_reporting"]
    fs = failures(manifest)
    assert has(fs, "differs from the approved policy pin")
    assert has(fs, "no policy exception is allowed for 'seed_policy'") or has(fs, "seed_policy is neither sent")


def test_without_a_block_no_pin_is_needed(manifest):
    del manifest["allowed_exceptions"], manifest["reasoning_reporting"], manifest["provider_fixed"]
    fs = U.check_manifest(manifest)["failures"]
    assert not has(fs, "policy pin") and has(fs, "no policy exception is allowed for 'top_k'")


def test_a_provider_fixed_block_alone_needs_the_pin(manifest):
    del manifest["allowed_exceptions"], manifest["reasoning_reporting"]
    fs = U.check_manifest(manifest)["failures"]
    assert has(fs, "policy (allowed_exceptions + reasoning_reporting + provider_fixed)", "no approved policy pin")
    assert not has(repinned(manifest), "policy pin")


def test_a_reasoning_reporting_table_alone_needs_the_pin(manifest):
    del manifest["allowed_exceptions"]
    fs = U.check_manifest(manifest)["failures"]
    assert has(fs, "policy (allowed_exceptions + reasoning_reporting + provider_fixed)",
               "no approved policy pin was given")
    assert not has(repinned(manifest), "policy pin")


def test_every_caller_passes_the_pin():
    src = (ROOT / "experiments" / "harness" / "k2_preflight.py").read_text()
    assert "check_manifest(manifest, approved_policy_sha256=APPROVED_POLICY_SHA256)" in src
    assert "run_seed=RUN_SEED" in src


def test_committed_manifest_is_the_k2_provisional_roster(manifest):
    assert manifest["standard"]["provisional"] is True
    assert set(manifest["standard"]["conditions"]) == {"core", "t0"}
    assert manifest["standard"]["conditions"]["core"]["temperature"] == 1.0
    assert manifest["standard"]["conditions"]["t0"]["temperature"] == 0.0
    assert {(m["model"], m["endpoint"]) for m in manifest["models"]} == ROSTER
    assert len(manifest["models"]) == 2 * len(ROSTER) - len(CORE_ONLY)
    # every roster model has a core and a t0 entry (haiku t0: the R20 carve-out, temperature 0 sent, no top_p), except
    # the core-only models (0.2.8: gpt-6-luna, whose endpoint takes no temperature)
    assert {m["model"] for m in manifest["models"] if m["condition"] == "core"} == {r[0] for r in ROSTER}
    assert {m["model"] for m in manifest["models"] if m["condition"] == "t0"} == {r[0] for r in ROSTER} - CORE_ONLY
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


def test_an_int31_seed_rule_passes_the_standard_seed_check(manifest):
    """`call-identity-v1-int31` (the same identity hash, top bit cleared, for int32-seed providers) is
    standard-comparable to `call-identity-v1`: with its digests rebuilt the entry passes either way. (AC-G1 item 4: the
    committed entry is on int31; switching it back to v1 is the other direction of the same check.)"""
    e = _entry(manifest)
    assert e["profile"]["seed_policy"] == {"rule": "call-identity-v1-int31"}
    assert UM._sent_value("seed_policy", e["profile"]) == {"rule": "call-identity-v1"}
    e["profile"]["seed_policy"] = {"rule": "call-identity-v1"}
    assert has(failures(manifest), "llama-3.1-8b/core", "params_digest mismatch")    # the rule is sealed
    be = OR.ChatBackend.from_profile(e["profile"], key=None, transport=U._refusing_transport)
    e["params_digest"], e["context_digest"] = be.params_digest, be.context_digest
    assert failures(manifest) == []


def test_an_unknown_seed_rule_is_not_standard_comparable(manifest):
    assert UM._sent_value("seed_policy", {"seed_policy": {"rule": "h32-v1"}}) == {"rule": "h32-v1"}
    _entry(manifest)["profile"]["seed_policy"] = {"rule": "h32-v1"}
    assert not U.check_manifest(manifest, approved_policy_sha256=PIN)["ok"]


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


def test_committed_not_sendable_rows_are_approved(manifest):
    rows = [f for f in manifest["provider_fixed"] if "not_sendable_reason" in f]
    assert len(rows) == 3 and all(f["approver"] == "Jim" and f["date"] == "2026-09-30" for f in rows)


@pytest.mark.parametrize("field,value", [("approver", None), ("approver", ""), ("date", "soon")])
def test_not_sendable_reason_needs_approver_and_date(manifest, field, value):
    row = next(f for f in manifest["provider_fixed"]
               if f["model"] == "claude-haiku-4.5" and f["parameter"] == "top_k")
    if value is None:
        del row[field]
    else:
        row[field] = value
    fs = failures(manifest)
    assert has(fs, "a not_sendable_reason row needs an 'approver' and an ISO 'date'")
    assert has(fs, "claude-haiku-4.5/core", "top_k is neither sent")     # the unapproved row covers nothing


def test_a_provider_fixed_source_must_cite_its_own_snapshot(manifest, committed):
    """A provider_fixed row citing an endpoint snapshot must cite the snapshot of the entries it covers: the file, a
    prefix of their snapshot sha256 and, when given, the snapshot's fetched_at. (gemma-3-27b-it's reasoning row once
    cited mistral-nemo's sha 4d364aca… and fetch time.)"""
    row = next(f for f in committed["provider_fixed"] if f["model"] == "gemma-3-27b-it" and f["parameter"] == "reasoning")
    gemma = _entry(committed, "gemma-3-27b-it", "core")["snapshot"]
    fetched = json.loads((OR.SNAPSHOT_DIR / gemma["file"]).read_text())["fetched_at"]
    assert f"snapshot {gemma['file']} (sha256 {gemma['sha256'][:16]}…, fetched {fetched})" in row["source"]
    assert failures(manifest) == []
    every = [f for f in manifest["provider_fixed"] if "(sha256 " in f["source"]]
    assert len(every) >= 8                                         # the check has rows to bite on
    bad = next(f for f in manifest["provider_fixed"] if f["model"] == "gemma-3-27b-it" and f["parameter"] == "reasoning")
    good = bad["source"]
    bad["source"] = good.replace(gemma["sha256"][:16], "4d364aca1e763d6e")
    fs = repinned(manifest)
    assert has(fs, "provider_fixed[", "cites snapshot sha256 4d364aca1e763d6e", "gemma-3-27b-it/core")
    assert has(fs, "gemma-3-27b-it/t0")
    bad["source"] = good.replace(fetched, "2026-09-30T13:19:12Z")
    assert has(repinned(manifest), "fetched 2026-09-30T13:19:12Z", "was fetched " + fetched)
    bad["source"] = good.replace("google__gemma-3-27b-it.endpoints.json", "mistralai__mistral-nemo.endpoints.json")
    assert has(repinned(manifest), "cites snapshot 'mistralai__mistral-nemo.endpoints.json'")
    bad["source"] = good.replace(gemma["sha256"][:16], gemma["sha256"])            # a full hash is a prefix too
    assert repinned(manifest) == []
    bad["source"] = "OpenRouter models catalog: reasoning null"                     # no snapshot cited: not checked
    assert repinned(manifest) == []


def test_a_provider_fixed_edit_moves_the_policy_pin(committed):
    """provider_fixed is a policy block (@security's step-13d follow-up): editing a row's source moves policy_sha256,
    so a self-approved provider-fixed value fails the pin."""
    assert "provider_fixed" in UM.POLICY_BLOCKS
    before = UM.policy_sha256(committed)
    committed["provider_fixed"][0]["source"] += " (edited)"
    assert UM.policy_sha256(committed) != before
    assert has(failures(committed, approved_policy_sha256=before), "differs from the approved policy pin")


def _fixed(m, model, par):
    return next(f for f in m["provider_fixed"] if f["model"] == model and f["parameter"] == par)


def test_every_non_reasoning_provider_fixed_row_has_a_real_approver(committed):
    pend = lambda v: isinstance(v, str) and "pending" in v.lower()
    for f in committed["provider_fixed"]:
        if f["parameter"] != "reasoning":
            assert isinstance(f.get("approver"), str) and f["approver"].strip() and not pend(f["approver"]), f
    # the two haiku penalty rows rest on Jim's ruling R17 (K6-decisions-2026-09-30.md §5)
    assert _fixed(committed, "claude-haiku-4.5", "frequency_penalty")["approver"] == "Jim"
    assert _fixed(committed, "claude-haiku-4.5", "presence_penalty")["approver"] == "Jim"


@pytest.mark.parametrize("approver", [None, "", "  "])
def test_a_non_reasoning_provider_fixed_row_without_an_approver_fails(manifest, approver):
    row = _fixed(manifest, "claude-haiku-4.5", "frequency_penalty")
    if approver is None:
        del row["approver"]
    else:
        row["approver"] = approver
    fs = repinned(manifest)
    assert has(fs, "claude-haiku-4.5/core", "provider-fixed frequency_penalty has no approver")


def test_a_reasoning_provider_fixed_row_needs_no_approver(manifest):
    row = _fixed(manifest, "gemma-3-27b-it", "reasoning")
    assert row.pop("approver")                  # harness-a12-v5 records one; the rule needs none (its snapshot backs it)
    assert not has(repinned(manifest), "has no approver")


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


# ------------------------------------------------------------------------------------------ R2's named exception (0.2.2)
GEMMA4_FILE = "google__gemma-4-31b-it.endpoints.json"
R2_MSG = "open-weights quantization {!r} != required 'fp8' (R2)"


def _requantized(manifest, tmp_path, model, src_file, tag, quantization):
    """A snapshot directory in which `src_file`'s endpoint `tag` reports `quantization`; `model`'s entries re-pinned
    to the edited file's sha256."""
    d = tmp_path / "snapshots"
    shutil.copytree(OR.SNAPSHOT_DIR, d)
    snap = json.loads((d / src_file).read_text())
    for e in snap["response"]["data"]["endpoints"]:
        if e["tag"] == tag:
            e["quantization"] = quantization
    raw = (json.dumps(snap, indent=1, sort_keys=True) + "\n").encode()
    (d / src_file).write_bytes(raw)
    for e in manifest["models"]:
        if e["model"] == model:
            e["snapshot"]["sha256"] = hashlib.sha256(raw).hexdigest()
    return d


def test_r2_exception_admits_exactly_gemma4_at_crusoe_bf16(crusoe_manifest):
    assert crusoe_manifest["precision"]["open_weights"] == "fp8"           # R2 itself is unchanged
    assert crusoe_manifest["precision"]["exceptions"] == [{
        "slug": "google/gemma-4-31b-it", "endpoint": "crusoe/bf16", "quantization": "bf16",
        "reason": "Kevin's roster decision of 13 Oct; sole open-weights model",
        "approver": "Kevin Vallier (PI), PR #150 comment 2026-10-18 and #123 comment 6245862523; Jim Caton (operator) 2026-10-18",
        "date": "2026-10-18"}]
    assert failures(crusoe_manifest) == []
    # without the exception, gemma-4's two entries fail R2 with the usual message, and nothing else does
    del crusoe_manifest["precision"]["exceptions"]
    assert failures(crusoe_manifest) == [
        "models[22] (gemma-4-31b-it/core): " + R2_MSG.format("bf16"),
        "models[23] (gemma-4-31b-it/t0): " + R2_MSG.format("bf16")]


@pytest.mark.parametrize("field,value", [("endpoint", "parasail/fp8"), ("endpoint", "crusoe"),
                                         ("quantization", "fp4"), ("slug", "google/gemma-4-26b-a4b-it")])
def test_r2_exception_naming_anything_else_does_not_admit(crusoe_manifest, field, value):
    crusoe_manifest["precision"]["exceptions"][0][field] = value
    fs = failures(crusoe_manifest)
    assert has(fs, "gemma-4-31b-it/core", R2_MSG.format("bf16"))
    assert has(fs, "gemma-4-31b-it/t0", R2_MSG.format("bf16"))
    assert has(fs, "precision.exceptions[0]", "admits no open-weights entry")


def test_r2_same_model_at_another_endpoint_fails(crusoe_manifest):
    """gemma-4 pinned to another endpoint (deepinfra/turbo, fp4) is not admitted by the crusoe/bf16 exception."""
    for e in crusoe_manifest["models"]:
        if e["model"] == "gemma-4-31b-it":
            e["endpoint"] = e["profile"]["provider"] = "deepinfra/turbo"
    fs = failures(crusoe_manifest)
    assert has(fs, "gemma-4-31b-it/core", R2_MSG.format("fp4"))
    assert has(fs, "precision.exceptions[0]", "admits no open-weights entry")


def test_r2_same_model_and_endpoint_at_another_precision_fails(crusoe_manifest, tmp_path):
    """If crusoe/bf16's snapshot reported another quantization, the exception (bf16) no longer admits it."""
    d = _requantized(crusoe_manifest, tmp_path, "gemma-4-31b-it", GEMMA4_FILE, "crusoe/bf16", "fp16")
    fs = failures(crusoe_manifest, snapshots_dir=d)
    assert has(fs, "gemma-4-31b-it/core", R2_MSG.format("fp16"))
    assert has(fs, "precision.exceptions[0]", "admits no open-weights entry")


def test_r2_another_open_weights_model_at_bf16_still_fails(manifest, tmp_path):
    """The exception names one model: gemma-3-27b-it at bf16 still fails R2, exactly as before."""
    d = _requantized(manifest, tmp_path, "gemma-3-27b-it", "google__gemma-3-27b-it.endpoints.json", "parasail/fp8",
                     "bf16")
    fs = failures(manifest, snapshots_dir=d)
    assert has(fs, "gemma-3-27b-it/core", R2_MSG.format("bf16"))
    assert has(fs, "gemma-3-27b-it/t0", R2_MSG.format("bf16"))
    assert not has(fs, "gemma-4-31b-it") and not has(fs, "precision.exceptions")


@pytest.mark.parametrize("mutate,needle", [
    (lambda x: x.update(slug="google/"), "one exact model slug"),
    (lambda x: x.update(quantization="fp8"), "is the required one"),
    (lambda x: x.update(quantization="unknown"), "'quantization' must name"),
    (lambda x: x.pop("reason"), "'reason' is required"),
    (lambda x: x.update(approver=" "), "'approver' is required"),
    (lambda x: x.update(approver="Kevin (pending)"), "not yet approved"),
    (lambda x: x.update(date="18 Oct"), "ISO date"),
    (lambda x: x.update(scope="google/"), "unknown key"),
])
def test_r2_malformed_exception_is_not_honoured(crusoe_manifest, mutate, needle):
    mutate(crusoe_manifest["precision"]["exceptions"][0])
    fs = failures(crusoe_manifest)
    assert has(fs, "precision.exceptions[0]", needle)
    assert has(fs, "gemma-4-31b-it/core", "(R2)")                   # not honoured: R2 fails as usual


def test_r2_duplicate_or_mistyped_exceptions(crusoe_manifest):
    m = copy.deepcopy(crusoe_manifest)
    m["precision"]["exceptions"].append(dict(m["precision"]["exceptions"][0]))
    assert has(failures(m), "precision.exceptions[1]", "duplicate exception")
    crusoe_manifest["precision"]["exceptions"] = {"slug": "google/gemma-4-31b-it"}
    fs = failures(crusoe_manifest)
    assert has(fs, "precision.exceptions: must be a list") and has(fs, "gemma-4-31b-it/core", "(R2)")


def test_r2_exception_is_outside_the_policy_pin(manifest):
    """The exception lives in `precision`, beside R2 itself, so adding it left the policy pin unchanged."""
    assert "precision" not in UM.POLICY_BLOCKS
    m = copy.deepcopy(manifest)
    del m["precision"]["exceptions"]
    assert UM.policy_sha256(m) == UM.policy_sha256(manifest) == FIXTURE_PIN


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
    manifest.pop("reasoning_reporting", None)          # its providers (Nebius, OpenAI, ...) are no longer pinned here
    manifest["precision"].pop("exceptions", None)      # R2's named exception: gemma-4 is no longer an entry here
    manifest["models"].append({"model": "claude-haiku-4.5", "condition": "core", "backend": "chat", "slug": HAIKU,
                               "endpoint": "anthropic", "open_weights": False,
                               "snapshot": {"file": HAIKU_FILE, "sha256": hashlib.sha256(raw).hexdigest()},
                               "profile": prof, "params_digest": be.params_digest,
                               "context_digest": be.context_digest})
    fx = lambda par, v, **kw: dict({"model": "claude-haiku-4.5", "endpoint": "anthropic", "parameter": par,
                                    "value": v, "source": "test fixture", "date": "2026-09-30"}, **kw)
    manifest["provider_fixed"] += [
        fx("temperature", 1.0, not_sendable_reason="the endpoint refuses temperature with top_p", approver="Jim"),
        fx("frequency_penalty", 0, approver="Jim"), fx("presence_penalty", 0, approver="Jim"),
        fx("min_p", 0, approver="Jim"),
        fx("top_k", 0, not_sendable_reason="test: documented default", approver="Jim"),
        fx("reasoning", "none", not_sendable_reason="test: default off", approver="Jim")]
    if exception:
        manifest["policy_exceptions"] = [{"parameter": "seed_policy", "provider_names": ["Anthropic"],
                                          "reason": "R12: we need to be able to use Anthropic", "approver": "Jim",
                                          "date": "2026-09-30"}]
    else:                                              # post-1.4.0: the committed claude-haiku-5.5 seed exception goes too
        manifest["policy_exceptions"] = [e for e in manifest["policy_exceptions"]
                                         if not (e["parameter"] == "seed_policy" and "Anthropic" in e["provider_names"])]
    return d


# _haiku_manifest drops the reasoning_reporting table and rewrites provider_fixed (both policy blocks), so these run
# under the edited manifest's own pin (`repinned`): as if that policy had been approved.
def test_anthropic_seed_policy_exception_passes(manifest, tmp_path):
    d = _haiku_manifest(manifest, tmp_path)
    assert repinned(manifest, snapshots_dir=d) == []


def test_without_the_exception_the_anthropic_seed_fails(manifest, tmp_path):
    d = _haiku_manifest(manifest, tmp_path, exception=False)
    fs = repinned(manifest, snapshots_dir=d)
    assert has(fs, "claude-haiku-4.5/core", "seed_policy is neither sent") and not has(fs, "policy pin")


@pytest.mark.parametrize("exc,why", [
    ({"parameter": "temperature", "provider_names": ["Anthropic"]}, "no policy exception is allowed for 'temperature'"),
    ({"parameter": "seed_policy", "provider_names": ["DeepInfra"]}, "subset of ['Amazon Bedrock', 'Anthropic']"),
    ({"parameter": "top_k", "provider_names": ["Anthropic"]}, "subset of ['Google', 'Google AI Studio']"),
    ({"parameter": "seed_policy", "provider_names": ["Anthropic"], "approver": ""}, "'approver' is required"),
])
def test_policy_exception_defects(manifest, tmp_path, exc, why):
    d = _haiku_manifest(manifest, tmp_path)
    manifest["policy_exceptions"][0].update(exc)
    assert has(repinned(manifest, snapshots_dir=d), why)


def test_the_exception_does_not_cover_a_non_anthropic_endpoint(manifest, tmp_path):
    d = _haiku_manifest(manifest, tmp_path)
    del _entry(manifest)["profile"]["seed_policy"]
    fs = repinned(manifest, snapshots_dir=d)
    assert has(fs, "llama-3.1-8b/core", "seed_policy is neither sent") and not has(fs, "claude-haiku-4.5")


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


def test_assert_session_checks_the_bound_run_seed(manifest):
    be = _live(manifest)
    with pytest.raises(U.UniformityError, match="run seed"):
        U.assert_session(be, manifest, "llama-3.1-8b", "core", run_seed=7)      # not bound yet
    be.bind_run(7)
    assert U.assert_session(be, manifest, "llama-3.1-8b", "core", run_seed=7)["params_digest"] == be.params_digest
    for wrong in (8, "7", True):
        with pytest.raises(U.UniformityError, match="run seed"):
            U.assert_session(be, manifest, "llama-3.1-8b", "core", run_seed=wrong)
    U.assert_session(be, manifest, "llama-3.1-8b", "core")                   # optional: not checked when omitted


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


def _policy(manifest):
    fs = []
    pol = UM._check_policy(manifest, fs.append)
    assert fs == []
    return pol


def _allows(manifest, *a):
    return UM._exception_allows(_policy(manifest), *a)


def test_exceptions_bind_the_model_not_only_the_provider(manifest):
    """Carve-outs are keyed on (snapshot provider_name, slug rule): gemini's top_k exception (AC-G1 item 2(a)) covers
    Google AI Studio for that exact slug only, and the Anthropic seed exception on Amazon Bedrock covers anthropic/*
    slugs only. R18 is withdrawn (AC-G1b): no exception covers any OpenAI model."""
    assert _allows(manifest, "top_k", "Google AI Studio", "google/gemini-2.5-flash-lite")
    assert not _allows(manifest, "top_k", "Google AI Studio", "google/gemini-2.5-flash-lite-preview-09-2025")
    assert not _allows(manifest, "top_k", "Google AI Studio", "google/gemini-2.5-flash")
    assert not _allows(manifest, "top_k", "Google Vertex", "google/gemini-2.5-flash-lite")
    for par in ("top_k", "min_p", "frequency_penalty", "presence_penalty"):
        for slug in ("openai/gpt-4o-mini", "openai/gpt-4.1-mini"):
            assert not _allows(manifest, par, "OpenAI", slug)
    assert _allows(manifest, "seed_policy", "Amazon Bedrock", "anthropic/claude-haiku-4.5")
    assert not _allows(manifest, "seed_policy", "Amazon Bedrock", "meta-llama/llama-3.1-8b-instruct")
    assert not _allows(manifest, "seed_policy", "OpenAI", "openai/gpt-4o-mini")


def test_without_the_gemini_exceptions_gemini_fails(manifest):
    manifest["policy_exceptions"] = [x for x in manifest["policy_exceptions"]
                                     if x["provider_names"] != ["Google AI Studio"]]
    fs = failures(manifest)
    for par in ("top_k", "frequency_penalty", "presence_penalty"):
        assert has(fs, "gemini-2.5-flash-lite/core", f"{par} is neither sent")
    assert not has(fs, "min_p")                                          # min_p is provider_fixed (absent-sampler)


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


def test_top_p_exception_is_anthropic_on_bedrock_only(manifest):
    assert _allows(manifest, "top_p", "Amazon Bedrock", "anthropic/claude-haiku-4.5")
    assert not _allows(manifest, "top_p", "Anthropic", "anthropic/claude-haiku-4.5")
    assert not _allows(manifest, "top_p", "Amazon Bedrock", "meta-llama/llama-3.1-8b-instruct")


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
    fs = repinned(manifest)                                 # provider_fixed is a policy block: as if re-approved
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


# ------------------------------------------------------------------------------------------ the policy is data (K10)
def test_the_committed_policy_equals_the_former_framework_tables(manifest, committed):
    """The allowed-exception tables that K10 step 4 moved out of augment/ into the manifest, unchanged."""
    anthropic = {("Anthropic", "anthropic/"), ("Amazon Bedrock", "anthropic/")}
    # R18 (gpt-4o-mini top_k/min_p) is WITHDRAWN by AC-G1b (absent-sampler rule: provider_fixed rows instead); P3
    # adds gemini's three recorded deviations, exact slug only (AC-G1 item 2(a), AC-G1b option (b))
    gem = ("Google AI Studio", "google/gemini-2.5-flash-lite")
    gem31 = ("Google", "google/gemini-3.1-flash-lite")                  # 0.2.4: the same three deviations (Jim, 21 Oct 2026)
    pol = _policy(manifest)
    assert pol["allowed"] == {"seed_policy": anthropic, "min_p": anthropic, "top_k": {gem, gem31},
                              "frequency_penalty": {gem, gem31}, "presence_penalty": {gem, gem31},
                              "top_p": {("Amazon Bedrock", "anthropic/"),
                                        ("Anthropic", "anthropic/claude-haiku-5.5")}}   # post-1.4.0: exact slug, core only
    v3 = [r for r in committed["allowed_exceptions"]["rules"] if r["provider_name"] == "Google AI Studio"]
    assert {r["parameter"]: r["decision"] for r in v3} == {
        "top_k": "AC-G1 item 2(a) (Kevin Vallier, 3 Oct 2026)",
        "frequency_penalty": "AC-G1b option (b) (Jim Caton, 4 Oct 2026)",
        "presence_penalty": "AC-G1b option (b) (Jim Caton, 4 Oct 2026)"}
    assert all(r["slug_rule"] == gem[1] for r in v3)                      # exact slugs only
    assert not any(r["provider_name"] in ("OpenAI", "Nebius") for r in committed["allowed_exceptions"]["rules"])
    assert pol["scoped"] == {"top_p": {"Amazon Bedrock": ("t0",), "Anthropic": ("core",)}}   # post-1.4.0: per provider
    assert not any(hasattr(M, n) for M in (U, UM) for n in ("POLICY_EXCEPTIONS_ALLOWED", "POLICY_EXCEPTIONS_SCOPE"))


def test_without_a_policy_no_exception_is_allowed(manifest):
    del manifest["allowed_exceptions"]
    fs = failures(manifest)
    for par in ("seed_policy", "min_p", "top_k", "top_p"):
        assert has(fs, f"no policy exception is allowed for {par!r}")
    assert has(fs, "gemini-2.5-flash-lite/core", "top_k is neither sent")
    assert has(fs, "claude-haiku-4.5/t0", "top_p is neither")


def test_a_policy_rule_widened_to_another_provider_is_what_the_manifest_says(manifest):
    """The mechanism enforces whatever the approved policy states: dropping gemini's rules removes its carve-out."""
    pol = manifest["allowed_exceptions"]
    pol["rules"] = [r for r in pol["rules"] if r["provider_name"] != "Google AI Studio"]
    fs = failures(manifest)
    assert has(fs, "no policy exception is allowed for 'top_k'")
    assert has(fs, "gemini-2.5-flash-lite/core", "top_k is neither")


@pytest.mark.parametrize("rule,why", [
    ({"slug_rule": ""}, "'slug_rule' must be a vendor prefix"),
    ({"slug_rule": "/"}, "'slug_rule' must be a vendor prefix"),
    ({"slug_rule": "*"}, "'slug_rule' must be a vendor prefix"),
    ({"slug_rule": "google/gemini-2.5-flash-lite/x"}, "'slug_rule' must be a vendor prefix"),
    ({"provider_name": ""}, "'provider_name' is required"),
    ({"parameter": "repetition_penalty"}, "not a standard parameter"),
    ({"scope": "all"}, "unknown key(s) ['scope']"),
])
def test_malformed_policy_rules_fail_and_allow_nothing(manifest, rule, why):
    r = next(x for x in manifest["allowed_exceptions"]["rules"] if x["parameter"] == "top_k")
    r.update(rule)
    fs = failures(manifest)
    assert has(fs, "allowed_exceptions.rules[", why)
    assert has(fs, "gemini-2.5-flash-lite/core", "top_k is neither sent")   # the malformed rule covers nothing


def test_the_policy_must_be_approved(manifest):
    manifest["allowed_exceptions"]["approver"] = ""
    fs = failures(manifest)
    assert has(fs, "allowed_exceptions: an 'approver' and an ISO 'date' are required")
    assert has(fs, "no policy exception is allowed for 'seed_policy'")   # an unapproved policy allows nothing


def test_duplicate_rule_and_unknown_policy_key(manifest):
    pol = manifest["allowed_exceptions"]
    pol["rules"].append(dict(pol["rules"][0]))
    pol["wildcards"] = True
    fs = failures(manifest)
    assert has(fs, "duplicate rule") and has(fs, "allowed_exceptions: unknown key(s) ['wildcards']")


def test_condition_scoping_is_policy_data(manifest):
    pol = manifest["allowed_exceptions"]
    pol["condition_scoped"] = {"top_p": []}
    fs = failures(manifest)
    assert has(fs, "allowed_exceptions.condition_scoped.top_p", "non-empty list")
    assert has(fs, "no policy exception is allowed for 'top_p'")         # a malformed scope allows nothing
    pol["condition_scoped"] = {"top_p": ["core"]}                         # widening the scope is a policy change
    assert has(repinned(manifest), "a top_p exception must be scoped to exactly conditions ['core']")
    # without the scope rule an exception may still RECORD a documented value, but only with its source (P3)
    pol["condition_scoped"] = {}
    assert not has(repinned(manifest), "top_p exception")
    del _top_p_exc(manifest)["source"]
    assert has(repinned(manifest), "must state a known 'value'", "and its 'source' together")


def test_uniformity_reexports_the_manifest_checker():
    for n in ("check_manifest", "assert_session", "load_manifest", "UniformityError", "STANDARD_PARAMS",
              "MANIFEST_SCHEMA"):
        assert getattr(U, n) is getattr(UM, n)


# ------------------------------------------------------------------------------------------ reasoning contract (P3)
LLAMA_FILE = "meta-llama__llama-3.1-8b-instruct.endpoints.json"


def _mark_llama_mandatory(manifest, tmp_path, where="endpoint", mandatory=True):
    """Copy the snapshots, mark reasoning mandatory on llama's pinned deepinfra/fp8 endpoint (or on the model), and
    re-pin both llama entries (snapshot sha256 and the digests rebuilt from the edited snapshot) and the sha256 its
    provider_fixed reasoning row cites."""
    d = tmp_path / "snaps"
    d.mkdir()
    for f in OR.SNAPSHOT_DIR.glob("*.endpoints.json"):
        shutil.copy(f, d / f.name)
    snap = json.loads((d / LLAMA_FILE).read_text())
    data = OR.snapshot_data(snap)
    target = OR.pinned_endpoint(data, "deepinfra/fp8") if where == "endpoint" else data
    target["reasoning"] = {"mandatory": mandatory}
    raw = json.dumps(snap).encode()
    (d / LLAMA_FILE).write_bytes(raw)
    old_sha = _entry(manifest)["snapshot"]["sha256"]
    for f in manifest["provider_fixed"]:
        if f["model"] == "llama-3.1-8b":
            f["source"] = f["source"].replace(old_sha[:16], hashlib.sha256(raw).hexdigest()[:16])
    for cond in ("core", "t0"):
        e = _entry(manifest, cond=cond)
        e["snapshot"]["sha256"] = hashlib.sha256(raw).hexdigest()
        be = OR.ChatBackend.from_profile(e["profile"], key=None, transport=UM._refusing_transport,
                                         endpoint_snapshot=json.loads(raw))
        e["params_digest"], e["context_digest"] = be.params_digest, be.context_digest
    return d


@pytest.mark.parametrize("where", ["endpoint", "model"])
def test_provider_fixed_reasoning_none_refused_when_mandatory(manifest, tmp_path, where):
    d = _mark_llama_mandatory(manifest, tmp_path, where=where)
    fs = failures(manifest, snapshots_dir=d)
    for cond in ("core", "t0"):
        assert has(fs, f"llama-3.1-8b/{cond}", "provider-fixed 'none'", "mandatory")
    assert not has(fs, "mistral-nemo")                                    # other entries are untouched


def test_reasoning_not_mandatory_passes(manifest, tmp_path):
    d = _mark_llama_mandatory(manifest, tmp_path, mandatory=False)
    assert repinned(manifest, snapshots_dir=d) == []          # the cited sha moved: provider_fixed is pinned


EV_REL = "experiments/harness/evidence/probe.json"
EV_BYTES = b'{"probe": true}\n'
EV_SHA = hashlib.sha256(EV_BYTES).hexdigest()


@pytest.fixture()
def ev_root(tmp_path):
    """A stand-in repository root holding one evidence file at EV_REL."""
    root = tmp_path / "repo"
    (root / "experiments" / "harness" / "evidence").mkdir(parents=True)
    (root / EV_REL).write_bytes(EV_BYTES)
    return root


def _row(**over):
    r = {"provider_name": "DeepInfra", "reports_reasoning_tokens": False,
         "evidence": {"path": EV_REL, "sha256": EV_SHA},
         "approver": "Jim", "date": "2026-10-02", "note": "probe"}
    r.update(over)
    return r


def test_committed_reasoning_reporting_rows(committed):
    """P3 step 10: explicit TRUE rows for the four v3 providers, each bound to committed probe evidence whose file
    exists and hashes to the stated sha256 (check_manifest verifies it); approved by AC-G1 item 6 (Kevin, 3 Oct 2026)."""
    rows = {r["provider_name"]: r for r in committed["reasoning_reporting"]}
    assert set(rows) == {"DeepInfra", "Nebius", "OpenAI", "Google AI Studio"}
    for name, r in rows.items():
        assert r["reports_reasoning_tokens"] is True
        assert r["approver"] == "Kevin Vallier (AC-G1 item 6, 3 Oct 2026, email via Jim Caton)"
        assert r["date"] == "2026-10-02"
        assert "field present via OpenRouter normalisation" in r["note"]
        assert "native_tokens_reasoning" in r["note"] and "_stats.json.gz" in r["note"]   # the provider's own count
        f = ROOT / r["evidence"]["path"]
        assert hashlib.sha256(f.read_bytes()).hexdigest() == r["evidence"]["sha256"]
    assert rows["Google AI Studio"]["evidence"]["path"].endswith("_core_probe_gemini-int31.json.gz")
    assert "406 on the reasoning-on control" in rows["Google AI Studio"]["note"]
    assert {rows[n]["evidence"]["path"] for n in ("DeepInfra", "Nebius", "OpenAI")} == {
        "experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe.json.gz"}


def test_reasoning_reporting_accepts_well_formed_rows(manifest, ev_root):
    manifest["reasoning_reporting"] = [_row(), _row(provider_name="OpenAI", reports_reasoning_tokens=True)]
    assert repinned(manifest, evidence_root=ev_root) == []
    manifest["reasoning_reporting"] = []
    assert repinned(manifest, evidence_root=ev_root) == []
    # unapproved (not re-pinned), the same edit fails on the pin
    assert has(failures(manifest, evidence_root=ev_root), "differs from the approved policy pin")


def test_reasoning_reporting_evidence_must_exist_and_match(manifest, ev_root, tmp_path):
    manifest["reasoning_reporting"] = [_row()]
    assert has(failures(manifest), "reasoning_reporting[0].evidence", "not found")        # not in the real repo
    manifest["reasoning_reporting"] = [_row(evidence={"path": EV_REL, "sha256": "a" * 64})]
    assert has(failures(manifest, evidence_root=ev_root), "reasoning_reporting[0].evidence", "sha256 mismatch",
               EV_SHA)
    (ev_root / EV_REL).write_bytes(b"edited")                                              # the file changed
    manifest["reasoning_reporting"] = [_row()]
    assert has(failures(manifest, evidence_root=ev_root), "sha256 mismatch")
    (ev_root / EV_REL).unlink()
    (ev_root / EV_REL).mkdir()                                                              # a directory is no file
    assert has(failures(manifest, evidence_root=ev_root), "not found")


@pytest.mark.parametrize("path", ["../outside.json", "/etc/hosts", "experiments/../x.json", "./" + EV_REL,
                                  "experiments//harness/evidence/probe.json", "experiments\\harness\\x.json",
                                  "experiments/harness/evidence/"])
def test_reasoning_reporting_evidence_path_must_be_plain_relative(manifest, ev_root, path):
    manifest["reasoning_reporting"] = [_row(evidence={"path": path, "sha256": EV_SHA})]
    assert has(failures(manifest, evidence_root=ev_root), "reasoning_reporting[0].evidence",
               "must be a plain relative path")


def test_reasoning_reporting_evidence_symlink_out_of_the_root_fails(manifest, ev_root, tmp_path):
    outside = tmp_path / "outside.json"
    outside.write_bytes(EV_BYTES)
    link = ev_root / "experiments" / "harness" / "evidence" / "link.json"
    link.symlink_to(outside)
    manifest["reasoning_reporting"] = [_row(evidence={"path": "experiments/harness/evidence/link.json",
                                                      "sha256": EV_SHA})]
    assert has(failures(manifest, evidence_root=ev_root), "resolves outside the repository")


@pytest.mark.parametrize("over,why", [
    ({"provider_name": "Together"}, "is not the snapshot provider_name of any entry"),
    ({"provider_name": ""}, "'provider_name' is required"),
    ({"reports_reasoning_tokens": 0}, "'reports_reasoning_tokens' must be true or false"),
    ({"reports_reasoning_tokens": "false"}, "'reports_reasoning_tokens' must be true or false"),
    ({"evidence": {"path": "", "sha256": "a" * 64}}, "'path' must be a non-empty string"),
    ({"evidence": {"path": "x", "sha256": "A" * 64}}, "'sha256' must be a sha256 hex digest"),
    ({"evidence": {"path": "x", "sha256": "a" * 64, "url": "y"}}, "unknown key(s) ['url']"),
    ({"evidence": "x"}, "evidence: must be an object"),
    ({"approver": " "}, "'approver' is required"),
    ({"date": "2 Oct"}, "'date' must be an ISO date"),
    ({"extra": 1}, "unknown key(s) ['extra']"),
])
def test_reasoning_reporting_rejects_malformed_rows(manifest, ev_root, over, why):
    manifest["reasoning_reporting"] = [_row(**over)]
    assert has(failures(manifest, evidence_root=ev_root), "reasoning_reporting[0]", why)


def test_reasoning_reporting_rejects_duplicates_and_non_list(manifest):
    manifest["reasoning_reporting"] = [_row(), _row(reports_reasoning_tokens=True)]
    assert has(failures(manifest), "reasoning_reporting[1]", "duplicate provider_name 'DeepInfra'")
    manifest["reasoning_reporting"] = {"DeepInfra": False}
    assert has(failures(manifest), "reasoning_reporting: must be a list")


def test_reports_reasoning_tokens_is_fail_closed(manifest):
    assert UM.reports_reasoning_tokens(manifest, "DeepInfra") is True     # the committed row: reporting
    del manifest["reasoning_reporting"]
    assert UM.reports_reasoning_tokens(manifest, "DeepInfra") is True     # no table: treated as reporting
    manifest["reasoning_reporting"] = [_row(), _row(provider_name="OpenAI", reports_reasoning_tokens=True)]
    assert UM.reports_reasoning_tokens(manifest, "DeepInfra") is False
    assert UM.reports_reasoning_tokens(manifest, "OpenAI") is True
    assert UM.reports_reasoning_tokens(manifest, "Nebius") is True        # no row: treated as reporting
    manifest["reasoning_reporting"] = [_row(), _row()]                    # ambiguous: reporting
    assert UM.reports_reasoning_tokens(manifest, "DeepInfra") is True
    manifest["reasoning_reporting"] = [_row(reports_reasoning_tokens=0)]  # malformed: reporting
    assert UM.reports_reasoning_tokens(manifest, "DeepInfra") is True
    for approver in ("pending AC-G1", "PENDING", "", None):              # unapproved: reporting
        manifest["reasoning_reporting"] = [_row(approver=approver)]
        assert UM.reports_reasoning_tokens(manifest, "DeepInfra") is True
    assert UM.reports_reasoning_tokens(None, "DeepInfra") is True


# ------------------------------------------------------------------------------------------ P3 step 10 (harness-a12-v3)
def test_v3_entries_use_the_int31_seed_rule_and_t0_differs_only_in_temperature(manifest):
    for model in V3_MODELS:
        core, t0 = _entry(manifest, model, "core"), _entry(manifest, model, "t0")
        assert core["profile"]["seed_policy"] == t0["profile"]["seed_policy"] == {"rule": "call-identity-v1-int31"}
        assert core["profile"]["temperature"] == 1.0 and t0["profile"]["temperature"] == 0.0
        assert dict(core["profile"], temperature=0.0) == t0["profile"]
        assert {k: v for k, v in core.items() if k not in ("condition", "profile", "params_digest")} == \
            {k: v for k, v in t0.items() if k not in ("condition", "profile", "params_digest")}


def test_every_seeded_chat_entry_uses_the_int31_seed_rule(committed):
    """AC-G1 item 4 (Kevin, 3 Oct 2026): the int31 rule for every chat model, gpt-4o-mini and gemma-3-27b-it included
    (and the excluded entries kept in the manifest). Only claude-haiku-4.5 sends no seed (R12). standard.conditions
    keeps call-identity-v1, which the int31 rule compares equal to."""
    chat = [e for e in committed["models"] if e["backend"] == "chat"]
    seeded = [e for e in chat if "seed_policy" in e["profile"]]
    assert {e["model"] for e in chat if e not in seeded} == {"claude-haiku-4.5", "claude-haiku-5.5"}   # R12
    assert {e["model"] for e in seeded} >= {"gpt-4o-mini", "gemma-3-27b-it", "llama-3.1-8b", "mistral-nemo",
                                            "mistral-small-3.2-24b-instruct"} | V3_MODELS
    for e in seeded:
        assert e["profile"]["seed_policy"] == {"rule": "call-identity-v1-int31"}, (e["model"], e["condition"])
    for cond in ("core", "t0"):
        assert committed["standard"]["conditions"][cond]["seed_policy"] == {"rule": "call-identity-v1"}


def test_gemini_top_k_exception_records_googles_fixed_64_not_the_standard(manifest, committed):
    """Google documents top_k FIXED at 64 (not the standard's 0): the exception records that value and its source
    rather than presenting a conforming one: a deviation Kevin approved (AC-G1 item 2(a), 3 Oct 2026)."""
    x = next(e for e in committed["policy_exceptions"]
             if e["parameter"] == "top_k" and e["provider_names"] == ["Google AI Studio"])
    assert x["value"] == 64 and x["value"] != manifest["standard"]["conditions"]["core"]["top_k"]
    assert "topK: 64 (fixed)" in x["source"] and "docs.cloud.google.com" in x["source"]
    assert x["approver"] == "Kevin Vallier, AC-G1 item 2(a), 3 Oct 2026 (email via Jim Caton)" and "conditions" not in x
    assert not any(f["model"] == "gemini-2.5-flash-lite" and f["parameter"] == "top_k"
                   for f in manifest["provider_fixed"])                  # no fabricated provider-fixed 0
    assert failures(manifest) == []


KEVIN_1 = "Kevin Vallier (AC-G1 item 1, 3 Oct 2026, email via Jim Caton)"
JIM_B = "Jim Caton, AC-G1b option (b), 4 Oct 2026; Kevin notified c1252ae, objection window to 6 Oct 2026"
ABSENT = "absent-sampler rule (AC-G1b, Jim Caton 4 Oct 2026)"
V5_ENDPOINTS = {("gemma-3-27b-it", "parasail/fp8"), ("llama-3.3-70b-instruct", "akashml/fp8")}
V5_APPROVAL = ("Endpoint move approved by Kevin Vallier and Jim Caton, 6 Oct 2026 (Kevin: "
               "kevin-status-and-questions-2026-10-06.md §6, e30027e, PR #30; Jim: operator, this re-pin)")
ABSENT_ROWS = {("gpt-4o-mini", "top_k"), ("gpt-4o-mini", "min_p"), ("gpt-4.1-mini", "top_k"), ("gpt-4.1-mini", "min_p"),
               ("qwen3-30b-a3b-instruct-2507", "min_p"), ("gemini-2.5-flash-lite", "min_p")}


def test_v3_rows_are_approved_under_ac_g1_and_ac_g1b(committed):
    """P3 step 13b: the v3 'reasoning: none' rows and gpt-4.1-mini's documented penalties (AC-G1 item 1, Kevin);
    the absent-sampler rows (AC-G1b, Jim); the policy exceptions are only gemini's three recorded deviations. The rows
    of the entries moved at harness-a12-v5 (V5_ENDPOINTS) are pinned by test_v5_endpoint_rows instead."""
    fixed = {(f["model"], f["parameter"]): f for f in committed["provider_fixed"]
             if f["model"] in V3_MODELS | {"gpt-4o-mini"} and f["parameter"] != "reasoning"
             and (f["model"], f["endpoint"]) not in V5_ENDPOINTS}
    assert set(fixed) == ABSENT_ROWS | {("gpt-4.1-mini", "frequency_penalty"), ("gpt-4.1-mini", "presence_penalty")}
    for key in ABSENT_ROWS:
        f = fixed[key]
        assert f["value"] == 0 and ABSENT in f["source"] and f["approver"] == JIM_B and f["date"] == "2026-10-04"
        assert "not_sendable_reason" not in f and "conditions" not in f
    for par in ("frequency_penalty", "presence_penalty"):
        f = fixed[("gpt-4.1-mini", par)]
        assert f["value"] == 0 and f["approver"] == KEVIN_1 and '"default: 0"' in f["source"]
        assert "openai/openai-openapi/manual_spec/openapi.yaml" in f["source"]
    for model in ("gpt-4o-mini",):                     # gpt-4o-mini's endpoint accepts the penalties: it sends them
        for cond in ("core", "t0"):
            assert _entry(committed, model, cond)["profile"]["frequency_penalty"] == 0
    reasoning = [f for f in committed["provider_fixed"] if f["model"] in V3_MODELS and f["parameter"] == "reasoning"]
    assert {f["model"] for f in reasoning} == {"llama-3.3-70b-instruct", "qwen3-30b-a3b-instruct-2507", "gpt-4.1-mini"}
    assert all(f["approver"] == KEVIN_1 for f in reasoning if (f["model"], f["endpoint"]) not in V5_ENDPOINTS)
    exc = {e["parameter"]: e for e in committed["policy_exceptions"] if e["provider_names"] == ["Google AI Studio"]}
    assert set(exc) == {"top_k", "frequency_penalty", "presence_penalty"}
    assert [e for e in committed["policy_exceptions"] if e["provider_names"] not in (["Google AI Studio"], ["Google"],
                                                                                     ["Amazon Bedrock"], ["Anthropic"])] == []
    for par in ("frequency_penalty", "presence_penalty"):
        e = exc[par]
        assert e["value"] == UM.UNDOCUMENTED and e["approver"] == JIM_B and "conditions" not in e
        assert "https://ai.google.dev/api/generate-content#generationconfig" in e["source"]


def test_v5_endpoint_rows(committed):
    """harness-a12-v5: the moved entries send no min_p, each covered by one approved provider_fixed 0 row (llama's
    under the absent-sampler rule; gemma's on Parasail's documented vLLM default, explicitly NOT that rule), and
    their 'reasoning: none' rows cite the new snapshots and carry the move's approval."""
    for model, ep in V5_ENDPOINTS:
        for cond in ("core", "t0"):
            e = _entry(committed, model, cond)
            assert e["endpoint"] == e["profile"]["provider"] == ep and "min_p" not in e["profile"]
        rows = {f["parameter"]: f for f in committed["provider_fixed"] if (f["model"], f["endpoint"]) == (model, ep)}
        assert set(rows) == {"reasoning", "min_p"}
        assert rows["reasoning"]["value"] == "none" and rows["reasoning"]["approver"] == V5_APPROVAL
        assert rows["min_p"]["value"] == 0 and rows["min_p"]["date"] == "2026-10-06"
        assert "Jim Caton (operator, 6 Oct 2026" in rows["min_p"]["approver"] and "e30027e" in rows["min_p"]["approver"]
    gemma = _fixed(committed, "gemma-3-27b-it", "min_p")
    assert "Parasail supports all parameters that vLLM supports" in gemma["source"]
    assert "NOT the absent-sampler rule" in gemma["source"] and ABSENT not in gemma["source"]
    llama = _fixed(committed, "llama-3.3-70b-instruct", "min_p")
    assert ABSENT in llama["source"] and "akashml.com/docs/api-reference" in llama["source"]


@pytest.mark.parametrize("model,par", sorted(ABSENT_ROWS | {("llama-3.3-70b-instruct", "min_p"),
                                                            ("gemma-3-27b-it", "min_p")}))
def test_an_absent_sampler_row_is_needed(manifest, model, par):
    """Each absent-sampler provider_fixed row is what covers its parameter: without it the entry fails."""
    manifest["provider_fixed"] = [f for f in manifest["provider_fixed"]
                                  if (f["model"], f["parameter"]) != (model, par)]
    fs = failures(manifest)
    assert has(fs, f"{model}/core", f"{par} is neither sent") and has(fs, f"{model}/t0", f"{par} is neither sent")


def test_an_absent_sampler_row_must_equal_the_standard(manifest):
    next(f for f in manifest["provider_fixed"] if (f["model"], f["parameter"]) == ("gpt-4o-mini", "top_k"))[
        "value"] = 40
    assert has(failures(manifest), "gpt-4o-mini/core", "provider-fixed top_k = 40 != the standard 0")


# AC-G1b: an unscoped exception may record UNDOCUMENTED (the provider documents no default), with its source only.
def _gem_exc(m, par):
    return next(x for x in m["policy_exceptions"] if x["parameter"] == par and x["provider_names"] == ["Google AI Studio"])


@pytest.mark.parametrize("value", ["Undocumented", "undocumentd", "none", "0", "64", True, {"v": 0}, [0]])
def test_a_recorded_value_must_be_the_sentinel_or_of_the_standard_kind(manifest, value):
    for par in ("frequency_penalty", "top_k"):
        _gem_exc(manifest, par)["value"] = value
        fs = failures(manifest)
        assert has(fs, "policy_exceptions[", "must state a known 'value' (of the standard value's kind")
        assert has(fs, "gemini-2.5-flash-lite/core", f"{par} is neither sent")       # the bad exception covers nothing
        manifest = copy.deepcopy(FIXTURE)


def test_the_undocumented_sentinel_needs_its_source(manifest):
    del _gem_exc(manifest, "presence_penalty")["source"]
    fs = failures(manifest)
    assert has(fs, "must state a known 'value'", "and its 'source' together")
    assert has(fs, "gemini-2.5-flash-lite/t0", "presence_penalty is neither sent")


def test_the_undocumented_sentinel_is_accepted_unscoped_for_any_parameter(manifest):
    _gem_exc(manifest, "top_k")["value"] = UM.UNDOCUMENTED      # the mechanism accepts it; the data says 64
    assert failures(manifest) == []
    _gem_exc(manifest, "top_k")["value"] = 64.0                  # any number is of the standard's kind
    assert failures(manifest) == []


def test_a_condition_scoped_exception_cannot_be_undocumented(manifest):
    """R11: a condition-scoped exception (haiku's t0 top_p) must state the DOCUMENTED value, never the sentinel."""
    _top_p_exc(manifest)["value"] = UM.UNDOCUMENTED
    fs = failures(manifest)
    assert has(fs, "a top_p exception must state the documented 'value' and its 'source'")
    assert has(fs, "claude-haiku-4.5/t0", "top_p is neither sent")
    _top_p_exc(manifest)["value"] = "0.999"
    assert has(failures(manifest), "a top_p exception must state the documented 'value'")


def test_excluded_models_are_annotated_not_deleted(manifest):
    for model in EXCLUDED:
        for cond in ("core", "t0"):
            assert _entry(manifest, model, cond)["note"].startswith(
                "excluded at the 2 Oct 2026 screens (harness-a12-v2); A8 record pending")
    assert "R17: pinned to amazon-bedrock/global" in _entry(manifest, "claude-haiku-4.5", "core")["note"]


# ------------------------------------------------------------------------------------------ pending approvers (AC-G1)
def _pend_policy_approver(m):
    m["allowed_exceptions"]["approver"] = "Pending AC-G1"


def _pend_rule(m):
    next(r for r in m["allowed_exceptions"]["rules"] if r["provider_name"] == "Google AI Studio"
         and r["parameter"] == "top_k")["decision"] = "PENDING review"


def _pend_exception(m):
    next(x for x in m["policy_exceptions"] if x["parameter"] == "top_p")["approver"] = "pending AC-G1 (Kevin, Jim)"


def _pend_fixed(m):
    next(f for f in m["provider_fixed"] if f["model"] == "claude-haiku-4.5" and f["parameter"] == "top_k")[
        "approver"] = "Jim (pending)"


def _pend_reporting(m):
    m["reasoning_reporting"][0]["approver"] = "pending AC-G1"


def _pend_blessing(m):
    m["standard"]["ga_decided"] = ["temperature"]
    m["models"] = [e for e in m["models"] if e["condition"] == "core"]
    m["modeler_blessing"] = [{"parameter": "temperature", "value": 1.0, "blessed_by": "Kevin (pending)",
                              "date": "2026-09-30"}]


@pytest.mark.parametrize("edit,where,cascade", [
    (_pend_policy_approver, "allowed_exceptions:", None),
    (_pend_rule, "allowed_exceptions.rules[", ("gemini-2.5-flash-lite/core", "top_k is neither sent")),
    (_pend_exception, "policy_exceptions[", ("claude-haiku-4.5/t0", "top_p is neither sent")),
    (_pend_fixed, "provider_fixed[", ("claude-haiku-4.5/core", "top_k is neither sent")),
    (_pend_reporting, "reasoning_reporting[0]:", None),
    (_pend_blessing, "modeler_blessing[0]:", ("temperature is GA-decided",)),
])
def test_a_pending_approver_fails_as_not_yet_approved(manifest, edit, where, cascade):
    """Any honoured row whose approver (blessed_by, rule decision) contains "pending", in any case, fails
    check_manifest as "not yet approved" even under its own pin; an unapproved rule/exception/row/blessing covers
    nothing."""
    assert failures(manifest) == []
    edit(manifest)
    fs = repinned(manifest)
    assert has(fs, where, "is not yet approved")
    assert not has(fs, "policy pin")
    if cascade:
        assert has(fs, *cascade)


def test_a_real_approver_mentioning_no_placeholder_passes(manifest):
    manifest["reasoning_reporting"][0]["approver"] = "Jim, Kevin"
    assert repinned(manifest) == []


# ------------------------------------------------------------------------------------------ 0.2.4: gemini-3.1-flash-lite
GEM31_DECISION = ("Jim Caton, 21 Oct 2026 (gemini-2.5-flash-lite replaced: "
                  "Projects/AgenticCapital/integration/report-to-kevin-2026-10-21-gemini-replacement.md)")


def test_v024_gemini31_takes_gemini25s_recorded_deviations_exactly(committed):
    """0.2.4: gemini-3.1-flash-lite @ google-vertex/global (provider "Google") carries gemini-2.5-flash-lite's three
    recorded deviations and its min_p row, exact slug only, under Jim's decision of 21 Oct 2026."""
    for cond, temp in (("core", 1.0), ("t0", 0.0)):
        e = _entry(committed, "gemini-3.1-flash-lite", cond)
        assert e["endpoint"] == "google-vertex/global" and e["slug"] == "google/gemini-3.1-flash-lite"
        assert e["open_weights"] is False
        assert e["profile"] == {"provider": "google-vertex/global", "slug": "google/gemini-3.1-flash-lite",
                                "temperature": temp, "top_p": 1, "seed_policy": {"rule": "call-identity-v1-int31"},
                                "max_tokens": 8, "reasoning": {"enabled": False}}
        assert e["snapshot"]["file"] == "google__gemini-3.1-flash-lite.endpoints.json"
    rules = [r for r in committed["allowed_exceptions"]["rules"] if r["provider_name"] == "Google"]
    assert {(r["parameter"], r["slug_rule"]) for r in rules} == {
        (p, "google/gemini-3.1-flash-lite") for p in ("top_k", "frequency_penalty", "presence_penalty")}
    assert all(r["decision"].startswith(GEM31_DECISION) for r in rules)
    exc = {e["parameter"]: e for e in committed["policy_exceptions"] if e["provider_names"] == ["Google"]}
    assert set(exc) == {"top_k", "frequency_penalty", "presence_penalty"}
    assert exc["top_k"]["value"] == 64 and "3-1-flash-lite" in exc["top_k"]["source"]
    assert exc["frequency_penalty"]["value"] == exc["presence_penalty"]["value"] == "undocumented"
    assert all(e["approver"] == GEM31_DECISION and e["date"] == "2026-10-21" for e in exc.values())
    fixed = [f for f in committed["provider_fixed"] if f["model"] == "gemini-3.1-flash-lite"]
    assert [(f["endpoint"], f["parameter"], f["value"], f["date"]) for f in fixed] == [
        ("google-vertex/global", "min_p", 0, "2026-10-21")]
    assert fixed[0]["approver"].startswith(GEM31_DECISION)
    # no reasoning_reporting row: provider "Google" is treated as reporting (fail-closed)
    assert "Google" not in {r["provider_name"] for r in committed["reasoning_reporting"]}


def test_v026_gemma4_is_at_deepinfra_fp8_with_no_precision_exception(committed):
    """0.2.6: Gemma 4 31B runs at deepinfra/fp8, R2's stated precision, sending all eight standard parameters; the named
    bf16 exception is gone (an exception that admits no entry fails the manifest)."""
    assert committed["precision"] == {"open_weights": "fp8", "note": "R2: open-weights models run at the same stated quantization.",
                                      "exceptions": []}
    for cond, temp in (("core", 1.0), ("t0", 0.0)):
        e = _entry(committed, "gemma-4-31b-it", cond)
        assert e["endpoint"] == e["profile"]["provider"] == "deepinfra/fp8"
        assert e["snapshot"] == CRUSOE_V025["models"][0]["snapshot"]          # the same frozen listing (it has deepinfra/fp8)
        p = e["profile"]
        assert (p["temperature"], p["top_p"], p["frequency_penalty"], p["presence_penalty"], p["top_k"], p["min_p"]) == (temp, 1, 0, 0, 0, 0)
        assert p["reasoning"] == {"enabled": False} and p["max_tokens"] == 8
    assert not [f for f in committed["provider_fixed"] if f["model"] == "gemma-4-31b-it"]


# ------------------------------------------------------------------------------------------ 0.2.8: gpt-6-luna
LUNA_SNAPSHOT_CITE = "snapshot openai__gpt-6-luna.endpoints.json (sha256 262392101a688723…, fetched 2026-11-03T16:26:39Z)"
LUNA_SPEC = "openai/openai-openapi, openapi.yaml at commit 73e5f9e0"


def test_v028_gpt6luna_is_core_only_and_sends_no_sampling_parameter(committed):
    """0.2.8: gpt-6-luna @ openai (provider "OpenAI") has ONE entry, core: it sends reasoning {effort: none}, max_tokens
    8 and the int31 seed rule, and no sampling parameter (its endpoint lists none). All six sampling parameters are
    provider_fixed rows equal to the core standard; no policy exception, no allowed_exceptions rule, and no new
    reasoning_reporting row (provider "OpenAI" already has one)."""
    es = [e for e in committed["models"] if e["model"] == "gpt-6-luna"]
    assert [e["condition"] for e in es] == ["core"]                # no t0: OpenRouter refused temperature (3 Nov 2026)
    (e,) = es
    assert e["endpoint"] == "openai" and e["slug"] == "openai/gpt-6-luna" and e["open_weights"] is False
    assert e["profile"] == {"provider": "openai", "slug": "openai/gpt-6-luna", "temperature": None,
                            "seed_policy": {"rule": "call-identity-v1-int31"}, "max_tokens": 8,
                            "reasoning": {"effort": "none"}}
    assert e["snapshot"] == {"file": "openai__gpt-6-luna.endpoints.json",
                             "sha256": "262392101a6887235ff8019c262fe28484a2cf91f221b62f1ea26cfa2cca73e6"}
    assert "a22e823bc9f3c683" in e["note"]
    assert "Entry: Jim Caton, 3 Nov 2026 (Kevin Vallier's proposal of 26 Oct 2026, agreed 3 Nov 2026)." in e["note"]
    assert e["note"].endswith("temperature is still not sent.")     # 0.2.9: the profile states temperature null
    core = committed["standard"]["conditions"]["core"]
    fixed = {f["parameter"]: f for f in committed["provider_fixed"] if f["model"] == "gpt-6-luna"}
    assert set(fixed) == {"temperature", "top_p", "frequency_penalty", "presence_penalty", "top_k", "min_p"}
    for par, f in fixed.items():
        assert f["endpoint"] == "openai" and f["date"] == "2026-11-03" and "conditions" not in f
        assert f["value"] == core[par] and type(f["value"]) is type(core[par])
        assert LUNA_SNAPSHOT_CITE in f["source"] and LUNA_SPEC in f["source"]
        assert "not_sendable_reason" not in f
    assert fixed["temperature"]["approver"].startswith("Kevin Vallier (email of 3 Nov 2026 via Jim Caton: "
                                                       "'Agreed, with the temperature caveat'")
    assert "gpt6luna_probes_2026-11-03.json" in fixed["temperature"]["source"]
    assert all(fixed[p]["approver"].startswith("Jim Caton, 3 Nov 2026") for p in set(fixed) - {"temperature"})
    assert not any("gpt-6-luna" in r["slug_rule"] for r in committed["allowed_exceptions"]["rules"])
    assert "OpenAI" in {r["provider_name"] for r in committed["reasoning_reporting"]}


# ------------------------------------------------------------------------------------------ post-1.4.0 per-provider scope
def _haiku55_top_p(manifest):
    return next(x for x in manifest["policy_exceptions"]
                if x["parameter"] == "top_p" and x["provider_names"] == ["Anthropic"])


def test_per_provider_scope_admits_haiku55_core_and_keeps_r20_t0_only(manifest):
    """post-1.4.0 (16 Dec 2026): top_p is scoped per provider: t0 on Amazon Bedrock (R20), core on Anthropic (haiku 5.5)."""
    assert repinned(manifest) == []
    _haiku55_top_p(manifest)["conditions"] = ["t0"]                      # haiku 5.5's deviation cannot move to t0
    assert has(repinned(manifest), "a top_p exception must be scoped to exactly conditions ['core']")


def test_per_provider_scope_cannot_widen_r20(manifest):
    _top_p_exc(manifest)["conditions"] = ["core", "t0"]                  # R20 stays t0-only on Amazon Bedrock
    assert has(repinned(manifest), "a top_p exception must be scoped to exactly conditions ['t0']")


def test_a_provider_without_its_own_scope_fails_closed(manifest):
    manifest["allowed_exceptions"]["condition_scoped"] = {"top_p": {"Amazon Bedrock": ["t0"]}}
    assert has(repinned(manifest), "each provider of a top_p exception needs its own scope")
    _haiku55_top_p(manifest)["provider_names"] = ["Anthropic", "Amazon Bedrock"]
    manifest["allowed_exceptions"]["condition_scoped"] = {"top_p": {"Amazon Bedrock": ["t0"], "Anthropic": ["core"]}}
    assert has(repinned(manifest), "one exception's providers must share it")


@pytest.mark.parametrize("scope", [{}, {"Anthropic": []}, {"": ["core"]}, {"Anthropic": ["core", "core"]}])
def test_a_malformed_per_provider_scope_allows_nothing(manifest, scope):
    manifest["allowed_exceptions"]["condition_scoped"] = {"top_p": scope}
    fs = repinned(manifest)
    assert has(fs, "allowed_exceptions.condition_scoped.top_p", "must map each provider_name")
    assert has(fs, "no policy exception is allowed for 'top_p'")


def test_the_haiku55_top_p_rule_is_exact_slug(manifest):
    """The deviation binds the exact slug: another anthropic/ model at Anthropic gets no top_p exception from it."""
    r = next(x for x in manifest["allowed_exceptions"]["rules"]
             if x["parameter"] == "top_p" and x["provider_name"] == "Anthropic")
    assert r["slug_rule"] == "anthropic/claude-haiku-5.5"
    r["slug_rule"] = "anthropic/claude-haiku-4.5"
    assert has(repinned(manifest), "claude-haiku-5.5/core", "top_p is neither sent")
