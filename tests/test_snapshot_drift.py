"""Offline tests of experiments/harness/check_snapshot_drift.py (K1 X7): blocking vs advisory drift over fixtures,
one fetch per snapshot, no key, no redirects, fail-closed exit codes. No network: the fetch is injected."""
import copy
import io
import json
import re

import pytest

from augment.backends import openrouter as OR
from experiments.harness import check_snapshot_drift as D

SLUG = "mistralai/mistral-nemo"
FROZEN = OR.load_snapshot(SLUG)


def live(mutate=None):
    body = copy.deepcopy(FROZEN["response"])
    if mutate:
        mutate(body["data"])
    return body


def run(slugs, responses):
    calls = []

    def fetch(url):
        calls.append(url)
        r = responses[url.split("/models/")[1].rsplit("/endpoints", 1)[0]]
        if isinstance(r, Exception):
            raise r
        return r
    out = io.StringIO()
    return D.check(slugs, fetch=fetch, out=out), out.getvalue(), calls


def ep(data, i=0):
    return data["endpoints"][i]


def test_identical_live_data_is_clean():
    status, text, calls = run([SLUG], {SLUG: live()})
    assert status == 0 and "0 blocking, 0 advisory" in text
    assert calls == ["https://openrouter.ai/api/v1/models/mistralai/mistral-nemo/endpoints"]


@pytest.mark.parametrize("field,value", [
    ("provider_name", "Someone"), ("quantization", "fp4"), ("max_completion_tokens", 7),
    ("supported_parameters", ["max_tokens"]), ("reasoning", {"mandatory": True}),
])
def test_blocking_fields(field, value):
    def m(d):
        ep(d)[field] = value
    status, text, _ = run([SLUG], {SLUG: live(m)})
    assert status == 1 and f"blocking {ep(FROZEN['response']['data'])['tag']} {field}" in text


def test_a_changed_dated_model_name_blocks():
    """0.2.8 (Jim Caton, 3 Nov 2026): the endpoint `name` carries the dated model version, matched by tag."""
    frozen = ep(FROZEN["response"]["data"])
    assert "name" in frozen
    def m(d):
        ep(d)["name"] = frozen["name"] + "-20991231"
    status, text, _ = run([SLUG], {SLUG: live(m)})
    assert status == 1 and f"blocking {frozen['tag']} name" in text
    res = D.compare(FROZEN, live(m))
    assert [(x["tag"], x["field"]) for x in res["blocking"]] == [(frozen["tag"], "name")]


def test_an_unchanged_name_passes_and_a_name_dropped_live_blocks():
    assert run([SLUG], {SLUG: live()})[0] == 0
    assert run([SLUG], {SLUG: live(lambda d: ep(d).pop("name"))})[0] == 1      # absent live is a change too


def test_the_luna_snapshot_s_dated_name_is_compared():
    luna = OR.load_snapshot("openai/gpt-6-luna")
    body = copy.deepcopy(luna["response"])
    pinned = next(e for e in body["data"]["endpoints"] if e["tag"] == "openai")
    assert pinned["name"] == "OpenAI | openai/gpt-6-luna-20260922"
    assert D.compare(luna, body)["blocking"] == []
    pinned["name"] = "OpenAI | openai/gpt-6-luna-20261201"
    assert D.compare(luna, body)["blocking"] == [{"tag": "openai", "field": "name",
                                                  "frozen": "OpenAI | openai/gpt-6-luna-20260922",
                                                  "live": "OpenAI | openai/gpt-6-luna-20261201"}]


def test_model_level_reasoning_and_a_vanished_endpoint_block():
    assert run([SLUG], {SLUG: live(lambda d: d.update(reasoning={"mandatory": True}))})[0] == 1
    assert run([SLUG], {SLUG: live(lambda d: d["endpoints"].pop(0))})[0] == 1


def test_supported_parameters_compare_as_a_set():
    status, _, _ = run([SLUG], {SLUG: live(lambda d: ep(d)["supported_parameters"].reverse())})
    assert status == 0


@pytest.mark.parametrize("mutate,field", [
    (lambda d: ep(d)["pricing"].update(prompt="0.1"), "pricing.prompt"),
    (lambda d: ep(d)["pricing"].update(web_search="1"), "pricing.web_search"),
    (lambda d: ep(d).update(status=-3), "status"),
    (lambda d: d["endpoints"].append({"tag": "newhost/fp8", "provider_name": "New"}), "endpoint"),
    (lambda d: ep(d).update(uptime_last_5m=1.0), None),              # neither blocking nor advisory
])
def test_advisory_fields_do_not_block(mutate, field):
    status, text, _ = run([SLUG], {SLUG: live(mutate)})
    assert status == 0 and "0 blocking" in text
    if field:
        assert f" {field}:" in text and "1 advisory" in text
    else:
        assert "0 advisory" in text


def test_advisory_plus_blocking_exits_1_and_unchecked_exits_2():
    both = live(lambda d: (ep(d)["pricing"].update(prompt="0.1"), ep(d).update(quantization="fp4")))
    assert run([SLUG], {SLUG: both})[0] == 1
    status, text, _ = run([SLUG], {SLUG: D.CheckError("HTTP 503")})
    assert status == 2 and "not checked" in text
    assert run([SLUG], {SLUG: {"data": {"id": SLUG}}})[0] == 2     # no endpoints list
    assert run(["nobody/nothing"], {"nobody/nothing": live()})[0] == 2   # no frozen snapshot


def test_every_roster_snapshot_is_fetched_exactly_once_by_default():
    # K13 (Jim, 2026-10-01): the default scope is the roster (the uniformity manifest's slugs plus its
    # declared-outside conditions), not every frozen snapshot; `--all` checks every snapshot.
    slugs = D._roster_slugs()
    assert SLUG in slugs and len(slugs) == len(set(slugs)) >= 6
    responses = {s: copy.deepcopy(OR.load_snapshot(s)["response"]) for s in slugs}
    status, _, calls = run(None, responses)
    assert status == 0 and len(calls) == len(slugs) == len(set(calls))


@pytest.mark.parametrize("slug", ["../etc/passwd", "a/b?x=1", "a/b#f", "noslash", "a/../b", "https://evil/x"])
def test_bad_slugs_are_refused_without_a_fetch(slug):
    status, _, calls = run([slug], {})
    assert status == 2 and calls == []


def test_fetch_refuses_other_hosts_and_plain_http_before_any_request(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("no request may be made")
    monkeypatch.setattr(D.urllib.request, "build_opener", boom)
    for url in ("http://openrouter.ai/api/v1/models/a/b/endpoints", "https://openrouter.ai.evil/x",
                "https://evil.example/api/v1/models/a/b/endpoints"):
        with pytest.raises(D.CheckError):
            D.fetch_public(url)


def test_redirects_are_refused():
    with pytest.raises(D.CheckError, match="redirect refused"):
        D._NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://evil.example/")


def test_request_carries_no_key_and_has_a_timeout(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-SHOULD-NEVER-BE-READ")
    seen = {}

    class Resp:
        status = 200

        def read(self, n):
            return json.dumps({"data": {"endpoints": []}}).encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Opener:
        def open(self, req, timeout=None):
            seen["headers"] = dict(req.header_items())
            seen["timeout"] = timeout
            seen["method"] = req.get_method()
            return Resp()
    monkeypatch.setattr(D.urllib.request, "build_opener", lambda *h: (seen.setdefault("handlers", h), Opener())[1])
    D.fetch_public(D.endpoints_url(SLUG))
    assert seen["method"] == "GET" and seen["timeout"] == D.TIMEOUT_S > 0
    assert not any(k.lower() == "authorization" for k in seen["headers"])
    assert "SHOULD-NEVER" not in json.dumps(seen["headers"])
    assert any(isinstance(h, D._NoRedirect) for h in seen["handlers"])


def test_non_json_and_non_object_responses_are_refused(monkeypatch):
    for payload in (b"<html>", b"[1,2]", b"\xff\xfe"):
        class Resp:
            status = 200

            def read(self, n, p=payload):
                return p

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        class Opener:
            def open(self, req, timeout=None):
                return Resp()
        monkeypatch.setattr(D.urllib.request, "build_opener", lambda *h: Opener())
        with pytest.raises(D.CheckError):
            D.fetch_public(D.endpoints_url(SLUG))


def test_the_script_source_never_touches_the_key_or_env_file_or_writes():
    src = open(D.__file__).read()
    code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith(("#",)))
    body = code.split('"""', 2)[2]                                  # past the module docstring
    for banned in ("OPENROUTER_API_KEY", ".env", "os.environ", "getenv", "write_text", "write_bytes",
                   "Authorization", "import os"):
        assert banned not in body, banned
    assert not re.search(r"(?<![.\w])open\(", body)                  # no builtin open(): no file writes


# ------------------------------------------------------------------------------------------ K13: roster scope
def test_default_scope_is_the_roster_not_every_snapshot():
    roster = D._roster_slugs()
    assert "openai/gpt-5-nano" not in roster and "qwen/qwen3-14b" not in roster
    assert "qwen/qwen-2.5-7b-instruct" not in roster
    for slug in ("meta-llama/llama-3.1-8b-instruct", "mistralai/mistral-nemo", "anthropic/claude-haiku-4.5",
                 "openai/gpt-4o-mini", "google/gemma-3-27b-it", "typesafe/jev-1.13"):
        assert slug in roster
    assert set(roster) <= set(D._snapshot_slugs())      # every roster model has a frozen snapshot


def test_all_flag_checks_every_snapshot(monkeypatch):
    seen = []
    monkeypatch.setattr(D, "check", lambda slugs=None, **k: seen.append(list(slugs)) or 0)
    assert D.main(["--all"]) == 0 and seen[0] == D._snapshot_slugs()
    assert D.main(["--all", "x/y"]) == 2


# ---------------------------------------------------------------- --pinned (Experiment 2, 19 November 2026)
LUNA = "openai/gpt-6-luna"
LUNA_FROZEN = OR.load_snapshot(LUNA)


def luna_live(mutate=None):
    body = copy.deepcopy(LUNA_FROZEN["response"])
    if mutate:
        mutate(body["data"])
    return body


def run_pinned(responses, slugs=(LUNA,)):
    out = io.StringIO()
    return D.check(list(slugs), fetch=lambda url: responses[url.split("/models/")[1].rsplit("/endpoints", 1)[0]],
                   out=out, pinned=True), out.getvalue()


def _drop(tag):
    def m(d):
        d["endpoints"] = [e for e in d["endpoints"] if e.get("tag") != tag]
    return m


def _set(tag, field, value):
    def m(d):
        next(e for e in d["endpoints"] if e.get("tag") == tag)[field] = value
    return m


def test_pinned_tag_comes_from_the_manifest_profile_as_the_backend_resolves_it():
    assert D.pinned_tag(LUNA, LUNA_FROZEN) == "openai"
    with pytest.raises(D.CheckError):
        D.pinned_tag("nobody/none", LUNA_FROZEN)


def test_pinned_mode_demotes_drift_on_endpoints_the_run_never_calls():
    status, text = run_pinned({LUNA: luna_live(_drop("azure/eu"))})
    assert status == 0 and "advisory azure/eu endpoint (not pinned)" in text and "pinned endpoint openai" in text
    # the default still blocks on the same drift (Experiment 1's semantics are unchanged)
    out = io.StringIO()
    assert D.check([LUNA], fetch=lambda url: luna_live(_drop("azure/eu")), out=out) == 1


@pytest.mark.parametrize("mutate", [_drop("openai"), _set("openai", "name", "OpenAI | openai/gpt-6-luna-20270101"),
                                    _set("openai", "supported_parameters", ["max_tokens"]),
                                    _set("openai", "provider_name", "Someone")])
def test_pinned_mode_still_blocks_on_the_pinned_endpoint(mutate):
    status, text = run_pinned({LUNA: luna_live(mutate)})
    assert status == 1 and "blocking openai" in text


def test_pinned_mode_still_blocks_on_the_model_level_reasoning_object():
    def m(d):
        d["reasoning"] = {"mandatory": True}
    status, text = run_pinned({LUNA: luna_live(m)})
    assert status == 1 and "blocking * reasoning" in text


def test_pinned_mode_cli():
    assert D.main(["--pinned"]) == 2 and D.main(["--pinned", "--all"]) == 2
