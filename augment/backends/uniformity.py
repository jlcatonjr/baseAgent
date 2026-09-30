"""augment.backends.uniformity — pure checks of what served a call against what was pinned (K1 X8).

Stdlib only, no network, no key. The receipt checks do no I/O: they take plain dicts and return fresh dicts. The
only I/O is `load_manifest` and `check_manifest`, which read the manifest and the named snapshot files.

  * `expected_service(profile, snapshot)` — what the frozen profile and the frozen endpoint snapshot say SHOULD
    serve a call: the pinned endpoint(s)' `provider_name` and the model slug.
  * `check_receipt(meta, expected, *, require_report, prior_fingerprint=None)` — Kevin's receipt rule as a library
    call, applied to one `Reply.meta` / `Ask.meta`:
      - a MISSING provider or model report is counted (`missing`) but is not decisive unless `require_report` is
        set (Jev, whose decisions API always reports both);
      - a REPORTED provider must equal one of the expected `provider_names`;
      - a REPORTED model must equal the slug, or the slug plus a dated suffix `-YYYYMMDD` (a real calendar date);
      - a `system_fingerprint` different from the caller-held `prior_fingerprint` is counted as ADVISORY (a signal
        of different weights behind the same slug); it never fails the receipt. The caller keeps the returned
        `system_fingerprint` as the prior for its next call.

The verdict carries statuses and counts only — never a reported provider or model string (a served string is
untrusted data, so it is not echoed into a verdict a caller might log); the one served value returned is
`system_fingerprint`, which the caller needs as its next prior. Offered to Kevin at the source (K8), not imposed.

  * `check_manifest(manifest, snapshots_dir=...)` (K1 X4) — the strict uniformity manifest
    (`experiments/harness/llm_uniformity.json`; K6 R1, R2, R11, R12, R15). It rebuilds every entry's backend
    OFFLINE (no key, a transport that refuses to run) and returns a verdict `{'ok', 'failures', 'entries'}`; every
    rule fails closed (see `check_manifest`). Reads only the named snapshot files.
  * `assert_session(backend, manifest, model, condition)` (K1 X5) — raises `UniformityError` unless the live
    backend's `params_digest` and `context_digest` equal the manifest entry's. A worker calls it at start and on
    every resumption.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import re
from typing import Optional

from augment.backends.openrouter import (SNAPSHOT_DIR, BackendError, ChatBackend, JevBackend, ProfileMismatch,
                                         pinned_endpoint, snapshot_data)

__all__ = ["expected_service", "check_receipt", "model_matches", "check_manifest", "assert_session",
           "load_manifest", "UniformityError", "STANDARD_PARAMS", "MANIFEST_SCHEMA", "POLICY_EXCEPTIONS_ALLOWED",
           "POLICY_EXCEPTIONS_SCOPE"]

_DATED = re.compile(r"-(\d{8})$")


def _pins(profile: dict) -> list:
    p = profile.get("provider") if isinstance(profile, dict) else None
    pins = p if isinstance(p, list) else [p]
    if not pins or not all(isinstance(x, str) and x for x in pins):
        raise ProfileMismatch("profile 'provider' must be an endpoint tag or a non-empty list of them")
    return pins


def expected_service(profile: dict, snapshot: dict) -> dict:
    """{'provider_names': [...], 'slug': str} for the profile's pinned endpoint(s) in the frozen snapshot.
    Fails closed (`ProfileMismatch`) on a missing slug, a pin the snapshot does not resolve, a snapshot for a
    different model, or a pinned endpoint without a `provider_name`."""
    slug = profile.get("slug") if isinstance(profile, dict) else None
    if not isinstance(slug, str) or not slug:
        raise ProfileMismatch("profile 'slug' must be a non-empty string")
    data = snapshot_data(snapshot)
    if data.get("id") not in (None, slug):
        raise ProfileMismatch(f"snapshot is for {data.get('id')!r}, profile names {slug!r}")
    names = []
    for pin in _pins(profile):
        name = pinned_endpoint(data, pin).get("provider_name")
        if not isinstance(name, str) or not name:
            raise ProfileMismatch(f"pinned endpoint {pin!r} has no provider_name in the snapshot (fail-closed)")
        if name not in names:
            names.append(name)
    return {"provider_names": names, "slug": slug}


def model_matches(reported: str, slug: str) -> bool:
    """True iff `reported` is `slug`, or `slug` + `-YYYYMMDD` where YYYYMMDD is a valid calendar date."""
    if not isinstance(reported, str) or not isinstance(slug, str) or not slug:
        return False
    if reported == slug:
        return True
    m = _DATED.search(reported)
    if not m or reported[: m.start()] != slug:
        return False
    try:
        datetime.datetime.strptime(m.group(1), "%Y%m%d")
    except ValueError:
        return False
    return True


def _reported(meta: dict, k: str) -> Optional[str]:
    v = meta.get(k)
    return v if isinstance(v, str) and v else None


def check_receipt(meta: dict, expected: dict, *, require_report: bool,
                  prior_fingerprint: Optional[str] = None) -> dict:
    """The verdict for one call's `meta` against `expected_service(...)`.

    Returns {'ok', 'provider', 'model', 'missing', 'mismatch', 'advisory', 'counts', 'system_fingerprint'}:
    `provider`/`model` are each 'match' | 'mismatch' | 'missing'; `missing` and `mismatch` list the failing
    fields; `advisory` holds 'system_fingerprint_changed' when a caller-held prior differs from the reported
    fingerprint; `counts` = {'missing_report': n, 'fingerprint_change': 0|1} for the caller to tally.
    `ok` is False on any mismatch, and on any missing report when `require_report` is set."""
    if not isinstance(expected, dict) or not isinstance(expected.get("slug"), str) \
            or not isinstance(expected.get("provider_names"), list) or not expected["provider_names"]:
        raise ProfileMismatch("expected must be expected_service(...)'s {'provider_names': [...], 'slug': str}")
    meta = meta if isinstance(meta, dict) else {}
    status: dict = {}
    prov = _reported(meta, "provider")
    status["provider"] = "missing" if prov is None else (
        "match" if prov in expected["provider_names"] else "mismatch")
    model = _reported(meta, "model")
    status["model"] = "missing" if model is None else (
        "match" if model_matches(model, expected["slug"]) else "mismatch")
    missing = sorted(k for k, v in status.items() if v == "missing")
    mismatch = sorted(k for k, v in status.items() if v == "mismatch")
    fp = _reported(meta, "system_fingerprint")
    changed = prior_fingerprint is not None and fp is not None and fp != prior_fingerprint
    return {"ok": not mismatch and not (require_report and missing),
            "provider": status["provider"], "model": status["model"],
            "missing": missing, "mismatch": mismatch,
            "advisory": ["system_fingerprint_changed"] if changed else [],
            "counts": {"missing_report": len(missing), "fingerprint_change": int(changed)},
            "system_fingerprint": fp}


# ------------------------------------------------------------------------------------------ X4 manifest
MANIFEST_SCHEMA = "baseagent.llm-uniformity/v1"
# The full standard set (R1): every condition must give exactly these parameters.
STANDARD_PARAMS = ("temperature", "top_p", "frequency_penalty", "presence_penalty", "top_k", "min_p",
                   "seed_policy", "max_tokens", "reasoning")
# The endpoint `supported_parameters` name(s) behind each standard parameter.
_ENDPOINT_NAMES = {"seed_policy": ("seed",), "reasoning": ("reasoning", "include_reasoning")}
# The only policy exceptions allowed, as (pinned endpoint's snapshot `provider_name`, model slug rule) pairs — matched
# on the snapshot and the entry's slug, never on free text. A slug rule ending in "/" is a vendor prefix; any other
# rule is an exact slug.
#   R12 + R17: the Anthropic carve-out, `seed` and `min_p`, for Anthropic models on Anthropic's own endpoint or on
#              Amazon Bedrock (R17 pins haiku-4.5 to amazon-bedrock/global);
#   R18:       `top_k` and `min_p` for gpt-4o-mini on OpenAI (no OpenAI-hosted model accepts either);
#   R20:       `top_p` for Anthropic models on Amazon Bedrock, condition t0 ONLY (temperature 0 cannot be sent with
#              top_p, so top_p takes Bedrock's documented default). `POLICY_EXCEPTIONS_SCOPE` pins such a parameter's
#              exception to exactly those conditions, so it can never cover core; it must also state the documented
#              `value` and its `source` (R11: the value is KNOWN and sourced).
_ANTHROPIC_MODELS = (("Anthropic", "anthropic/"), ("Amazon Bedrock", "anthropic/"))
_GPT_4O_MINI = (("OpenAI", "openai/gpt-4o-mini"),)
POLICY_EXCEPTIONS_ALLOWED = {"seed_policy": frozenset(_ANTHROPIC_MODELS),
                             "min_p": frozenset(_ANTHROPIC_MODELS + _GPT_4O_MINI),
                             "top_k": frozenset(_GPT_4O_MINI),
                             "top_p": frozenset({("Amazon Bedrock", "anthropic/")})}
POLICY_EXCEPTIONS_SCOPE = {"top_p": ("t0",)}


def _exception_allows(par: str, provider_name, slug) -> bool:
    for name, rule in POLICY_EXCEPTIONS_ALLOWED.get(par, ()):
        if provider_name == name and isinstance(slug, str) and (
                slug.startswith(rule) if rule.endswith("/") else slug == rule):
            return True
    return False


_UNKNOWN = ("unknown", "", None)

_TOP_KEYS = frozenset({"schema", "note", "standard", "precision", "models", "provider_fixed", "policy_exceptions",
                       "modeler_blessing", "coverage"})
_STANDARD_KEYS = frozenset({"provisional", "decided_by", "note", "ga_decided", "conditions"})
_ENTRY_KEYS = frozenset({"model", "condition", "backend", "slug", "endpoint", "open_weights", "snapshot",
                         "profile", "params_digest", "context_digest", "note"})
_SNAPSHOT_KEYS = frozenset({"file", "sha256"})
_FIXED_KEYS = frozenset({"model", "endpoint", "parameter", "value", "source", "date", "not_sendable_reason",
                         "conditions"})
_EXC_KEYS = frozenset({"parameter", "provider_names", "reason", "approver", "date", "conditions", "value", "source"})
_BLESS_KEYS = frozenset({"parameter", "value", "blessed_by", "date", "note"})
_PRECISION_KEYS = frozenset({"open_weights", "note"})
_BACKENDS = {"chat": ChatBackend, "jev": JevBackend}
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class UniformityError(ProfileMismatch):
    """A backend or a manifest does not conform to the uniformity manifest (fail-closed)."""


def load_manifest(path) -> dict:
    return json.loads(pathlib.Path(path).read_text())


def _refusing_transport(*_a, **_k):                    # the offline rebuild never reaches a network
    raise BackendError("offline manifest check: no transport")


def _date_ok(v) -> bool:
    if not isinstance(v, str):
        return False
    try:
        datetime.date.fromisoformat(v)
    except ValueError:
        return False
    return True


def _nonempty(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _unknown_keys(obj, allowed, where, fail) -> bool:
    if not isinstance(obj, dict):
        fail(f"{where}: must be an object")
        return False
    extra = sorted(set(obj) - allowed)
    if extra:
        fail(f"{where}: unknown key(s) {extra}")
    return True


def _sent_value(param: str, profile: dict):
    """The standard-comparable value a profile SENDS for `param`, or None when it sends nothing. A reasoning
    setting that turns reasoning off (`{'effort': 'none'}` or `{'enabled': False}`) compares as "none"."""
    v = profile.get(param)
    if param == "reasoning" and isinstance(v, dict) and (v == {"effort": "none"} or v == {"enabled": False}):
        return "none"
    return v


def _scope(obj, where, known, fail):
    """An entry's optional `conditions` scope: None (absent: every condition) or a set of known condition names.
    A malformed scope, or one naming an unknown condition, fails and yields an empty set (the entry applies nowhere)."""
    if "conditions" not in obj:
        return None
    c = obj["conditions"]
    if not isinstance(c, list) or not c or not all(isinstance(x, str) and x for x in c) or len(set(c)) != len(c):
        fail(f"{where}: 'conditions' must be a non-empty list of distinct condition names")
        return set()
    bad = sorted(set(c) - set(known))
    if bad:
        fail(f"{where}: 'conditions' names unknown condition(s) {bad}")
        return set()
    return set(c)


def _in_scope(scope, condition) -> bool:
    return scope is None or condition in scope


def _same(a, b) -> bool:
    """Equality that does not let True pass for 1 (JSON bool vs number)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


def check_manifest(manifest, snapshots_dir=SNAPSHOT_DIR) -> dict:
    """The verdict {'ok': bool, 'failures': [str], 'entries': n} for a uniformity manifest (dict or path).

    Rules (every one fails closed):
      * no unknown key at any level; `schema` is `MANIFEST_SCHEMA`;
      * each `standard.conditions[c]` is the FULL set `STANDARD_PARAMS`, no more, no less (R1), and no value is
        unknown;
      * each `models[]` entry names a known condition, a unique (model, condition), a snapshot file whose sha256
        matches, a profile whose slug and provider equal the entry's `slug` and `endpoint`; its backend is REBUILT
        offline from that profile and snapshot and must reproduce `params_digest` and `context_digest`;
      * `open_weights` is stated; an open-weights entry's pinned endpoint quantization must equal
        `precision.open_weights` (R2);
      * every standard parameter is either SENT with exactly the standard value, or recorded in `provider_fixed`
        for (model, endpoint) with a value EQUAL to the standard's, a source and an ISO date (R1, R11), or covered
        by an allowed policy exception (`POLICY_EXCEPTIONS_ALLOWED`: R12/R17 seed and min_p for Anthropic models,
        R18 top_k and min_p for gpt-4o-mini on OpenAI, R20 top_p for Anthropic models on Bedrock at t0 only); anything else — unknown, unsourced, unequal, missing —
        fails;
      * `provider_fixed` and `policy_exceptions` entries may carry `conditions` (a list of known condition names);
        absent means every condition. An entry applies to a (model, condition) only when the condition is in scope;
        two provider_fixed entries for one (model, endpoint, parameter) must have disjoint scopes. A parameter in
        `POLICY_EXCEPTIONS_SCOPE` (R20 top_p) must be scoped to exactly its listed conditions and state a known
        `value` and a `source`;
      * a `provider_fixed` entry for a parameter the profile sends, or for one the endpoint accepts without a
        `not_sendable_reason`, is contradictory/stale and fails; an entry matching no model entry within its scope
        fails;
      * a GA-decided parameter (`standard.ga_decided`) needs a `modeler_blessing` for its standard value; a
        blessing for anything else fails.
    """
    failures: list = []
    fail = failures.append
    if not isinstance(manifest, dict):
        try:
            manifest = load_manifest(manifest)
        except (OSError, ValueError, TypeError) as exc:
            return {"ok": False, "failures": [f"manifest unreadable: {type(exc).__name__}"], "entries": 0}
    if not isinstance(manifest, dict):
        return {"ok": False, "failures": ["manifest must be a JSON object"], "entries": 0}
    _unknown_keys(manifest, _TOP_KEYS, "manifest", fail)
    if manifest.get("schema") != MANIFEST_SCHEMA:
        fail(f"manifest: schema must be {MANIFEST_SCHEMA!r}")
    snapshots_dir = pathlib.Path(snapshots_dir)

    # ---- standard
    std = manifest.get("standard")
    conditions: dict = {}
    ga_decided: list = []
    if _unknown_keys(std, _STANDARD_KEYS, "standard", fail):
        if std.get("provisional") not in (True, False):
            fail("standard: 'provisional' must be true or false")
        ga_decided = std.get("ga_decided", [])
        if not isinstance(ga_decided, list) or not all(g in STANDARD_PARAMS for g in ga_decided):
            fail(f"standard.ga_decided: must list standard parameters {list(STANDARD_PARAMS)}")
            ga_decided = []
        conds = std.get("conditions")
        if not isinstance(conds, dict) or not conds:
            fail("standard.conditions: must be a non-empty object of named conditions")
        else:
            for cname, cset in conds.items():
                if not isinstance(cset, dict):
                    fail(f"standard.conditions.{cname}: must be an object")
                    continue
                missing = sorted(set(STANDARD_PARAMS) - set(cset))
                extra = sorted(set(cset) - set(STANDARD_PARAMS))
                if missing:
                    fail(f"standard.conditions.{cname}: not a full set, missing {missing}")
                if extra:
                    fail(f"standard.conditions.{cname}: unknown parameter(s) {extra}")
                for k, v in cset.items():
                    if k in STANDARD_PARAMS and v in _UNKNOWN:
                        fail(f"standard.conditions.{cname}.{k}: an unknown value does not conform")
                conditions[cname] = cset

    # ---- precision
    prec = manifest.get("precision")
    want_q = None
    if _unknown_keys(prec, _PRECISION_KEYS, "precision", fail):
        want_q = prec.get("open_weights")
        if not _nonempty(want_q) or want_q == "unknown":
            fail("precision.open_weights: must name the required quantization")
            want_q = None

    # ---- provider_fixed / policy_exceptions / modeler_blessing (shape)
    fixed = manifest.get("provider_fixed", [])
    fixed_idx: dict = {}                      # (model, endpoint, parameter) -> [(entry index, scope, entry)]
    if not isinstance(fixed, list):
        fail("provider_fixed: must be a list")
        fixed = []
    for i, f in enumerate(fixed):
        where = f"provider_fixed[{i}]"
        if not _unknown_keys(f, _FIXED_KEYS, where, fail):
            continue
        key = (f.get("model"), f.get("endpoint"), f.get("parameter"))
        if f.get("parameter") not in STANDARD_PARAMS:
            fail(f"{where}: parameter {f.get('parameter')!r} is not a standard parameter")
        scope = _scope(f, where, conditions, fail)
        for _, other, _f in fixed_idx.get(key, ()):
            if other is None or scope is None or other & scope:
                fail(f"{where}: duplicate entry for {key}")
        if f.get("value") in _UNKNOWN:
            fail(f"{where}: an unknown provider-fixed value does not conform (R11)")
        if not _nonempty(f.get("source")):
            fail(f"{where}: no source (R11: the value must be documented or observed)")
        if not _date_ok(f.get("date")):
            fail(f"{where}: 'date' must be an ISO date")
        fixed_idx.setdefault(key, []).append((i, scope, f))

    excs = manifest.get("policy_exceptions", [])
    exc_idx: dict = {}                        # parameter -> [(provider_names set, scope)]
    if not isinstance(excs, list):
        fail("policy_exceptions: must be a list")
        excs = []
    for i, e in enumerate(excs):
        where = f"policy_exceptions[{i}]"
        if not _unknown_keys(e, _EXC_KEYS, where, fail):
            continue
        par, names = e.get("parameter"), e.get("provider_names")
        if par not in POLICY_EXCEPTIONS_ALLOWED:
            fail(f"{where}: no policy exception is allowed for {par!r}")
            continue
        allowed = {name for name, _ in POLICY_EXCEPTIONS_ALLOWED[par]}
        if not isinstance(names, list) or not names or not set(names) <= allowed:
            fail(f"{where}: provider_names must be a non-empty subset of {sorted(allowed)}")
            continue
        for k in ("reason", "approver"):
            if not _nonempty(e.get(k)):
                fail(f"{where}: {k!r} is required")
        if not _date_ok(e.get("date")):
            fail(f"{where}: 'date' must be an ISO date")
        scope = _scope(e, where, conditions, fail)
        if par in POLICY_EXCEPTIONS_SCOPE:
            want = set(POLICY_EXCEPTIONS_SCOPE[par])
            if scope != want:
                fail(f"{where}: a {par} exception must be scoped to exactly conditions {sorted(want)}")
                continue
            if e.get("value") in _UNKNOWN or not _nonempty(e.get("source")):
                fail(f"{where}: a {par} exception must state the documented 'value' and its 'source' (R11)")
                continue
        elif "value" in e or "source" in e:
            fail(f"{where}: 'value'/'source' apply only to a scoped exception ({sorted(POLICY_EXCEPTIONS_SCOPE)})")
        exc_idx.setdefault(par, []).append((set(names), scope))

    bless = manifest.get("modeler_blessing", [])
    blessed: dict = {}
    if not isinstance(bless, list):
        fail("modeler_blessing: must be a list")
        bless = []
    for i, b in enumerate(bless):
        where = f"modeler_blessing[{i}]"
        if not _unknown_keys(b, _BLESS_KEYS, where, fail):
            continue
        if b.get("parameter") not in ga_decided:
            fail(f"{where}: {b.get('parameter')!r} is not a GA-decided parameter (standard.ga_decided)")
            continue
        if not _nonempty(b.get("blessed_by")) or not _date_ok(b.get("date")):
            fail(f"{where}: 'blessed_by' and an ISO 'date' are required")
            continue
        blessed[b["parameter"]] = b.get("value")

    # ---- models
    models = manifest.get("models")
    if not isinstance(models, list) or not models:
        fail("models: must be a non-empty list")
        models = []
    seen: set = set()
    used_fixed: set = set()
    for i, m in enumerate(models):
        if not isinstance(m, dict):
            fail(f"models[{i}]: must be an object")
            continue
        where = f"models[{i}] ({m.get('model')}/{m.get('condition')})"
        _unknown_keys(m, _ENTRY_KEYS, where, fail)
        ident = (m.get("model"), m.get("condition"))
        if not _nonempty(m.get("model")):
            fail(f"{where}: 'model' is required")
        if ident in seen:
            fail(f"{where}: duplicate (model, condition)")
        seen.add(ident)
        cset = conditions.get(m.get("condition"))
        if cset is None:
            fail(f"{where}: unknown condition {m.get('condition')!r}")
        cls = _BACKENDS.get(m.get("backend"))
        if cls is None:
            fail(f"{where}: backend must be one of {sorted(_BACKENDS)}")
        if m.get("open_weights") not in (True, False):
            fail(f"{where}: 'open_weights' must be true or false (unknown does not conform)")
        profile = m.get("profile")
        if not isinstance(profile, dict):
            fail(f"{where}: 'profile' must be an object")
            continue
        slug, endpoint = m.get("slug"), m.get("endpoint")
        if profile.get("slug") != slug or not _nonempty(slug):
            fail(f"{where}: profile slug differs from the entry's slug")
        if profile.get("provider") != endpoint or not _nonempty(endpoint):
            fail(f"{where}: profile provider differs from the entry's endpoint")
        for k in ("params_digest", "context_digest"):
            if not isinstance(m.get(k), str) or not _HEX64.match(m[k]):
                fail(f"{where}: {k} must be a sha256 hex digest")
        # snapshot file + sha
        sn = m.get("snapshot")
        snapshot = None
        if _unknown_keys(sn, _SNAPSHOT_KEYS, f"{where}.snapshot", fail):
            fname = sn.get("file")
            if not _nonempty(fname) or pathlib.Path(fname).name != fname:
                fail(f"{where}: snapshot.file must be a bare file name in the snapshots directory")
            else:
                path = snapshots_dir / fname
                try:
                    raw = path.read_bytes()
                except OSError:
                    fail(f"{where}: snapshot file {fname!r} not found (fail-closed)")
                else:
                    if hashlib.sha256(raw).hexdigest() != sn.get("sha256"):
                        fail(f"{where}: snapshot sha256 mismatch for {fname!r}")
                    try:
                        snapshot = json.loads(raw)
                    except ValueError:
                        fail(f"{where}: snapshot {fname!r} is not JSON")
        if snapshot is None or cls is None:
            continue
        # rebuild offline and verify the digests
        try:
            be = cls.from_profile(profile, key=None, transport=_refusing_transport, endpoint_snapshot=snapshot)
        except ProfileMismatch as exc:
            fail(f"{where}: the profile does not build against its snapshot: {exc}")
            continue
        if be.params_digest != m.get("params_digest"):
            fail(f"{where}: params_digest mismatch (rebuilt {be.params_digest})")
        if be.context_digest != m.get("context_digest"):
            fail(f"{where}: context_digest mismatch (rebuilt {be.context_digest})")
        try:
            ep = pinned_endpoint(snapshot_data(snapshot), endpoint)
        except ProfileMismatch as exc:
            fail(f"{where}: {exc}")
            continue
        if m.get("open_weights") is True and (want_q is None or ep.get("quantization") != want_q):
            fail(f"{where}: open-weights quantization {ep.get('quantization')!r} != required {want_q!r} (R2)")
        sup = set(ep.get("supported_parameters") or [])
        provider_name = ep.get("provider_name")
        if cset is None:
            continue
        for par in STANDARD_PARAMS:
            if par not in cset:
                continue
            std_v = cset[par]
            sent = _sent_value(par, profile) if par in be.KEYS else None
            cond = m.get("condition")
            hits = [(j, f) for j, sc, f in fixed_idx.get((m.get("model"), endpoint, par), ()) if _in_scope(sc, cond)]
            fx = hits[0][1] if hits else None
            used_fixed.update(j for j, _ in hits)
            if par in ga_decided and not (par in blessed and _same(blessed[par], std_v)):
                fail(f"{where}: {par} is GA-decided; its default {std_v!r} needs a modeler_blessing")
            if sent is not None:
                if not _same(sent, std_v):
                    fail(f"{where}: {par} is sent as {sent!r}, the standard is {std_v!r}")
                if fx is not None:
                    fail(f"{where}: {par} is sent AND recorded as provider-fixed (contradictory)")
                continue
            if fx is not None:
                if not _same(fx.get("value"), std_v):
                    fail(f"{where}: provider-fixed {par} = {fx.get('value')!r} != the standard {std_v!r} "
                         "(does not conform: substitute the model)")
                names = _ENDPOINT_NAMES.get(par, (par,))
                if any(n in sup for n in names) and not _nonempty(fx.get("not_sendable_reason")):
                    fail(f"{where}: {par} is recorded as provider-fixed but {endpoint} accepts it "
                         "(stale; send it or give not_sendable_reason)")
                continue
            if any(provider_name in names and _in_scope(sc, cond) for names, sc in exc_idx.get(par, ())) \
                    and _exception_allows(par, provider_name, slug):
                continue
            fail(f"{where}: {par} is neither sent, nor provider-fixed with a source, nor a policy exception "
                 "(unknown fails closed)")
    for key, rows in sorted(fixed_idx.items(), key=lambda kv: str(kv[0])):
        for j, _sc, _f in rows:
            if j not in used_fixed:
                fail(f"provider_fixed {key} (provider_fixed[{j}]): matches no model entry in its conditions")
    return {"ok": not failures, "failures": failures, "entries": len(models)}


# ------------------------------------------------------------------------------------------ X5 session
def assert_session(backend, manifest, model: str, condition: str) -> dict:
    """Raise `UniformityError` unless `backend`'s `params_digest` and `context_digest` equal the manifest entry
    for (model, condition). Returns the entry's digests on success. It does not re-run `check_manifest`: check the
    manifest once at setup; each worker asserts its own backend at start and on every resumption."""
    if not isinstance(manifest, dict):
        manifest = load_manifest(manifest)
    hits = [m for m in (manifest.get("models") or [])
            if isinstance(m, dict) and m.get("model") == model and m.get("condition") == condition]
    if len(hits) != 1:
        raise UniformityError(f"the manifest has {len(hits)} entries for ({model!r}, {condition!r}); need exactly 1")
    m = hits[0]
    got = {"params_digest": getattr(backend, "params_digest", None),
           "context_digest": getattr(backend, "context_digest", None)}
    bad = sorted(k for k in got if not isinstance(m.get(k), str) or got[k] != m[k])
    if bad:
        raise UniformityError(f"session does not match the manifest for ({model!r}, {condition!r}): {bad} differ")
    return got
