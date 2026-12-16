"""augment.backends.uniformity_manifest — the strict uniformity-manifest checker (K1 X4, X5).

Stdlib only, no network, no key. The only I/O is `load_manifest` and `check_manifest`, which read the manifest and the
named snapshot files. Split out of `augment.backends.uniformity` (K10 step 4), which keeps the receipt checks and
re-exports every public name here, so `from augment.backends.uniformity import check_manifest` still works.

  * `check_manifest(manifest, snapshots_dir=...)` (K1 X4) — the strict uniformity manifest (for this project,
    `experiments/harness/llm_uniformity.json`; K6 R1, R2, R11, R12, R15). It rebuilds every entry's backend OFFLINE
    (no key, a transport that refuses to run) and returns a verdict `{'ok', 'failures', 'entries'}`; every rule fails
    closed (see `check_manifest`). Reads only the named snapshot files.
  * `assert_session(backend, manifest, model, condition)` (K1 X5) — raises `UniformityError` unless the live
    backend's `params_digest` and `context_digest` equal the manifest entry's. A worker calls it at start and on
    every resumption.

This module holds the MECHANISM only. Which policy exceptions are allowed is a project decision, so it is DATA: the
manifest's operator-approved `allowed_exceptions` block (see `_check_policy`). A manifest without that block allows no
policy exception at all (fail-closed).

The manifest's author must not be able to approve their own exceptions (post-merge @adversarial B2), so the manifest's
POLICY BLOCKS (`POLICY_BLOCKS`: `allowed_exceptions`; the `reasoning_reporting` table, which switches part of the
reasoning halt off; and `provider_fixed`, whose rows let a parameter go unsent at a recorded provider value) are
honoured only when `policy_sha256(manifest)` equals a pin held OUTSIDE the manifest in a
code-reviewed file (for this project `experiments/harness/uniformity_policy_pin.py`, `APPROVED_POLICY_SHA256`), which
the caller passes as `check_manifest(..., approved_policy_sha256=...)`. The pinned object is `policy_object(manifest)`:
`{block: manifest[block]}` for each policy block PRESENT in the manifest (an absent block is left out, so absent and
empty differ). A mismatch fails and allows no exception; a present policy block with NO pin fails too (fail-closed),
unless the caller passes `allow_unpinned_policy=True` (tests only).

An approver that still contains "pending" (any case) is a placeholder, not an approval: any row the checker honours
(the `allowed_exceptions` block's approver and its rules' `decision`, `policy_exceptions`, `provider_fixed`,
`reasoning_reporting`, `modeler_blessing.blessed_by`) fails `check_manifest` as "not yet approved"; such a rule,
exception, provider-fixed row or blessing is also not honoured.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
import re

from augment.backends.openrouter import (SNAPSHOT_DIR, BackendError, ChatBackend, JevBackend, ProfileMismatch,
                                         canonical_json, pinned_endpoint, snapshot_data)

__all__ = ["check_manifest", "assert_session", "load_manifest", "policy_sha256", "policy_object",
           "reports_reasoning_tokens", "UniformityError", "STANDARD_PARAMS", "MANIFEST_SCHEMA", "POLICY_BLOCKS",
           "UNDOCUMENTED"]

MANIFEST_SCHEMA = "baseagent.llm-uniformity/v1"
# The full standard set (R1): every condition must give exactly these parameters.
STANDARD_PARAMS = ("temperature", "top_p", "frequency_penalty", "presence_penalty", "top_k", "min_p",
                   "seed_policy", "max_tokens", "reasoning")
# The endpoint `supported_parameters` name(s) behind each standard parameter.
_ENDPOINT_NAMES = {"seed_policy": ("seed",), "reasoning": ("reasoning", "include_reasoning")}

_UNKNOWN = ("unknown", "", None)
# AC-G1b (Jim Caton, 4 Oct 2026, option (b)): an UNSCOPED policy exception may record that the provider's value for a
# parameter it cannot be sent is not documented at all (gemini's penalties on Google AI Studio). Only this exact
# sentinel, always with a `source` (the documentation that gives no default); a condition-scoped exception must still
# state the documented value (R11), and any other recorded value must be of the standard value's kind (fail-closed).
UNDOCUMENTED = "undocumented"
# The operator-approved blocks covered by the out-of-manifest policy pin (B2), in this fixed order.
POLICY_BLOCKS = ("allowed_exceptions", "reasoning_reporting", "provider_fixed")

_TOP_KEYS = frozenset({"schema", "note", "standard", "precision", "models", "provider_fixed", "policy_exceptions",
                       "allowed_exceptions", "modeler_blessing", "coverage", "reasoning_reporting"})
_STANDARD_KEYS = frozenset({"provisional", "decided_by", "note", "ga_decided", "conditions"})
_ENTRY_KEYS = frozenset({"model", "condition", "backend", "slug", "endpoint", "open_weights", "snapshot",
                         "profile", "params_digest", "context_digest", "note"})
_SNAPSHOT_KEYS = frozenset({"file", "sha256"})
_FIXED_KEYS = frozenset({"model", "endpoint", "parameter", "value", "source", "date", "not_sendable_reason",
                         "approver", "conditions"})
_EXC_KEYS = frozenset({"parameter", "provider_names", "reason", "approver", "date", "conditions", "value", "source"})
_BLESS_KEYS = frozenset({"parameter", "value", "blessed_by", "date", "note"})
_PRECISION_KEYS = frozenset({"open_weights", "note", "exceptions"})
_PRECISION_EXC_KEYS = frozenset({"slug", "endpoint", "quantization", "reason", "approver", "date"})
_POLICY_KEYS = frozenset({"note", "approver", "date", "rules", "condition_scoped"})
_RULE_KEYS = frozenset({"parameter", "provider_name", "slug_rule", "decision"})
_REPORTING_KEYS = frozenset({"provider_name", "reports_reasoning_tokens", "evidence", "approver", "date", "note"})
_EVIDENCE_KEYS = frozenset({"path", "sha256"})
_BACKENDS = {"chat": ChatBackend, "jev": JevBackend}
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
# A slug rule is a vendor prefix ("anthropic/") or one exact slug ("openai/gpt-4o-mini"): never a bare wildcard.
_SLUG_RULE = re.compile(r"^[^/\s]+/[^/\s]*$")
# The directory a `reasoning_reporting` evidence path is relative to: the repository root in a checkout (this file is
# augment/backends/...). In an installed wheel that is site-packages, so (0.2.3) the wheel's byte-identical copies are
# used instead: setup.py ships each evidence file the manifest names at its repository path under
# baseagent/production/_harness/, a directory a checkout does not have (baseagent.production.conformance.EVIDENCE_ROOT
# resolves the same way and passes it explicitly). The files are still checked against the manifest's sha256.
_ROOT = pathlib.Path(__file__).resolve().parents[2]
_PACKAGED_EVIDENCE = _ROOT / "baseagent" / "production" / "_harness"
EVIDENCE_ROOT = _PACKAGED_EVIDENCE if _PACKAGED_EVIDENCE.is_dir() else _ROOT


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


def _pending(v) -> bool:
    """True when an approver (or a rule's decision) still holds a placeholder: a string containing "pending"."""
    return isinstance(v, str) and "pending" in v.lower()


def _not_yet_approved(where: str, field: str, v) -> str:
    return f"{where}: {field} {v!r} is not yet approved (a value containing 'pending' is a placeholder; fail-closed)"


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
    setting that turns reasoning off (`{'effort': 'none'}` or `{'enabled': False}`) compares as "none"; the int31 seed
    rule compares as the standard `call-identity-v1` (the same identity hash, range-narrowed)."""
    v = profile.get(param)
    if param == "reasoning" and isinstance(v, dict) and (v == {"effort": "none"} or v == {"enabled": False}):
        return "none"
    if param == "seed_policy" and v == {"rule": "call-identity-v1-int31"}:
        return {"rule": "call-identity-v1"}      # the same per-call identity hash, top bit cleared (int32 providers)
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


def _kind(v) -> str:
    """The JSON kind of a value for the recorded-value check: every non-bool number is one kind."""
    if isinstance(v, bool):
        return "bool"
    return "number" if isinstance(v, (int, float)) else type(v).__name__


def _recorded_value_ok(par, v, conditions: dict, *, undocumented_ok: bool) -> bool:
    """A policy exception's recorded provider `value`: known, and either the `UNDOCUMENTED` sentinel (only where
    `undocumented_ok`) or of the same kind as the standard's value for `par` in every condition (a number for a
    numeric parameter): a mistyped sentinel or a free-text value fails closed."""
    if v in _UNKNOWN:
        return False
    if isinstance(v, str) and v == UNDOCUMENTED:
        return undocumented_ok
    std = [c[par] for c in conditions.values() if isinstance(c, dict) and par in c]
    return all(_kind(v) == _kind(s) for s in std)


def _same(a, b) -> bool:
    """Equality that does not let True pass for 1 (JSON bool vs number)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


# ------------------------------------------------------------------------------------------ policy (data)
def _empty_policy() -> dict:
    return {"allowed": {}, "scoped": {}}


def policy_object(manifest: dict) -> dict:
    """The object the policy pin covers: `{block: manifest[block]}` for each of `POLICY_BLOCKS` present in the
    manifest (`allowed_exceptions`, `reasoning_reporting`, `provider_fixed`). An absent block is left out (absent and
    empty differ)."""
    return {k: manifest[k] for k in POLICY_BLOCKS if k in manifest}


def policy_sha256(manifest: dict) -> str:
    """sha256 of `canonical_json(policy_object(manifest))`, i.e. of
    `canonical_json({"allowed_exceptions": ..., "reasoning_reporting": ..., "provider_fixed": ...})` over the blocks
    present: the value a code-reviewed pin must equal (B2). Editing any block (a row, an approver, a note, a source)
    changes it."""
    return hashlib.sha256(canonical_json(policy_object(manifest))).hexdigest()


def _policy_pinned(manifest: dict, approved_policy_sha256, allow_unpinned_policy: bool, fail) -> bool:
    """True iff the manifest's policy blocks (`POLICY_BLOCKS`) may be honoured: none is present (nothing is allowed
    anyway), or `policy_sha256` equals the caller's out-of-manifest pin, or (tests only) the caller explicitly waives
    the pin."""
    where = "policy (" + " + ".join(POLICY_BLOCKS) + ")"
    if not policy_object(manifest):
        return True
    if approved_policy_sha256 is None:
        if allow_unpinned_policy:
            return True
        fail(f"{where}: no approved policy pin was given (approved_policy_sha256); the manifest cannot approve its "
             "own exceptions, so none is allowed (fail-closed)")
        return False
    try:
        got = policy_sha256(manifest)
    except (TypeError, ValueError):
        got = None
    if got != approved_policy_sha256:
        fail(f"{where}: sha256 {got} differs from the approved policy pin; a policy change needs operator "
             "approval and @security review of the pin, so no exception is allowed (fail-closed)")
        return False
    return True


def _check_policy(manifest: dict, fail) -> dict:
    """The allowed-exception policy from the manifest's `allowed_exceptions` block, as
    {'allowed': {parameter: frozenset({(provider_name, slug_rule)})}, 'scoped': {parameter: (condition, ...)}}.

    The block is operator-approved data: {'approver', 'date' (ISO), 'rules': [...], 'condition_scoped': {...},
    'note'?}. Each rule is {'parameter' (a standard parameter), 'provider_name' (a pinned endpoint's snapshot
    `provider_name`), 'slug_rule' (a vendor prefix ending in "/" or one exact slug), 'decision'?}: an exception is
    always bound to a (provider_name, slug rule) pair, never to free text. `condition_scoped` maps a parameter to the
    exact conditions its exception must be scoped to (such an exception must also state a known `value` and a
    `source`, R11). Absent block: no exception is allowed. A malformed rule fails and allows nothing."""
    if "allowed_exceptions" not in manifest:
        return _empty_policy()
    pol = manifest["allowed_exceptions"]
    where = "allowed_exceptions"
    out = _empty_policy()
    if not _unknown_keys(pol, _POLICY_KEYS, where, fail):
        return out
    if not _nonempty(pol.get("approver")) or not _date_ok(pol.get("date")):
        fail(f"{where}: an 'approver' and an ISO 'date' are required (the policy is operator-approved)")
        return out
    if _pending(pol.get("approver")):
        # The verdict fails; the rules are still parsed (each 'pending' rule decision fails and allows nothing) so
        # the diagnostics name exactly what awaits approval rather than cascading over every approved rule.
        fail(_not_yet_approved(where, "approver", pol.get("approver")))
    rules = pol.get("rules", [])
    if not isinstance(rules, list):
        fail(f"{where}.rules: must be a list")
        rules = []
    allowed: dict = {}
    for i, r in enumerate(rules):
        rw = f"{where}.rules[{i}]"
        if not _unknown_keys(r, _RULE_KEYS, rw, fail) or set(r) - _RULE_KEYS:
            continue                            # a rule with an unknown key (e.g. a scope it cannot hold) allows nothing
        par, name, rule = r.get("parameter"), r.get("provider_name"), r.get("slug_rule")
        if _pending(r.get("decision")):
            fail(_not_yet_approved(rw, "decision", r.get("decision")))
            continue
        if par not in STANDARD_PARAMS:
            fail(f"{rw}: parameter {par!r} is not a standard parameter")
            continue
        if not _nonempty(name):
            fail(f"{rw}: 'provider_name' is required (a snapshot provider_name)")
            continue
        if not isinstance(rule, str) or not _SLUG_RULE.match(rule):
            fail(f"{rw}: 'slug_rule' must be a vendor prefix ('vendor/') or one exact slug ('vendor/model')")
            continue
        if (name, rule) in allowed.get(par, set()):
            fail(f"{rw}: duplicate rule {(par, name, rule)}")
            continue
        allowed.setdefault(par, set()).add((name, rule))
    scoped_in = pol.get("condition_scoped", {})
    scoped: dict = {}
    if not isinstance(scoped_in, dict):
        fail(f"{where}.condition_scoped: must be an object")
    else:
        def _conds_ok(conds) -> bool:
            return isinstance(conds, list) and bool(conds) and all(isinstance(x, str) and x for x in conds) \
                and len(set(conds)) == len(conds)

        for par, conds in scoped_in.items():
            cw = f"{where}.condition_scoped.{par}"
            if par not in STANDARD_PARAMS:
                fail(f"{cw}: not a standard parameter")
                continue
            # Shape only: a scoped exception must match these names exactly, and `_scope` already refuses an
            # exception naming an unknown condition, so an unknown name here can never be satisfied (fail-closed).
            # Two forms: a list scopes every exception for the parameter; an object maps a provider_name to the
            # scope of that provider's exceptions (post-1.4.0, 16 Dec 2026: top_p is t0-only on Amazon Bedrock (R20) and
            # core-only on Anthropic for claude-haiku-5.5). In the object form an exception naming a provider with
            # no scope fails (`_index_exceptions`), so the object can only narrow, never widen.
            if isinstance(conds, dict):
                if not conds or not all(_nonempty(k) and _conds_ok(v) for k, v in conds.items()):
                    fail(f"{cw}: must map each provider_name to a non-empty list of distinct condition names")
                    allowed.pop(par, None)
                    continue
                scoped[par] = {k: tuple(v) for k, v in conds.items()}
                continue
            if not _conds_ok(conds):
                fail(f"{cw}: must be a non-empty list of distinct condition names (or an object of such lists "
                     "keyed by provider_name)")
                allowed.pop(par, None)          # malformed: the parameter's exceptions can then never be valid
                continue
            scoped[par] = tuple(conds)
    out["allowed"] = {par: frozenset(v) for par, v in allowed.items()}
    out["scoped"] = scoped
    return out


def _exception_allows(policy: dict, par: str, provider_name, slug) -> bool:
    for name, rule in policy["allowed"].get(par, ()):
        if provider_name == name and isinstance(slug, str) and (
                slug.startswith(rule) if rule.endswith("/") else slug == rule):
            return True
    return False


# ------------------------------------------------------------------------------------------ reasoning contract
def _reasoning_mandatory(ep: dict, data: dict) -> bool:
    """True when the snapshot marks reasoning mandatory, on the pinned endpoint or on the model: the same notion as
    `ChatBackend.check_profile` (openrouter.py), which refuses a profile that SENDS reasoning off in that case."""
    return any(isinstance(x.get("reasoning"), dict) and bool(x["reasoning"].get("mandatory")) for x in (ep, data))


def _check_evidence_file(ev: dict, where: str, root: pathlib.Path, fail) -> None:
    """The evidence file must exist under `root` at the stated relative path, and its sha256 must match (fail-closed).
    The path is a relative POSIX path with no '..' or '.' part, resolved inside `root` (no symlink out of it)."""
    path, want = ev.get("path"), ev.get("sha256")
    if not _nonempty(path) or not isinstance(want, str) or not _HEX64.match(want):
        return                                  # already reported by the shape checks
    parts = path.split("/")
    if path.startswith("/") or "\\" in path or any(x in ("", ".", "..") for x in parts):
        fail(f"{where}.evidence: 'path' must be a plain relative path inside the repository (no '..', '.', "
             f"leading '/' or backslash): {path!r}")
        return
    root = pathlib.Path(root).resolve()
    f = root.joinpath(*parts)
    try:
        inside = f.resolve().is_relative_to(root)
        raw = f.read_bytes() if inside and f.resolve().is_file() else None
    except OSError:
        inside, raw = True, None                # unreadable: reported as not found
    if not inside:
        fail(f"{where}.evidence: {path!r} resolves outside the repository (fail-closed)")
        return
    if raw is None:
        fail(f"{where}.evidence: file {path!r} not found (fail-closed)")
        return
    got = hashlib.sha256(raw).hexdigest()
    if got != want:
        fail(f"{where}.evidence: sha256 mismatch for {path!r} (the file hashes to {got})")


def _check_reasoning_reporting(manifest: dict, provider_names: set, fail,
                               evidence_root: pathlib.Path = EVIDENCE_ROOT) -> None:
    """The optional `reasoning_reporting` table (P3 harness-a12-v3): which providers report `reasoning_tokens`.

    Each row is {'provider_name' (a pinned endpoint's snapshot `provider_name` used by some entry),
    'reports_reasoning_tokens' (bool), 'evidence': {'path', 'sha256' (64 hex)}, 'approver', 'date' (ISO), 'note'?}.
    The evidence file must exist at `path` relative to `evidence_root` (the repository root) and hash to `sha256`.
    A row switches part of the reasoning halt off (a missing count is then tolerated), so it is operator-approved
    data; an unknown or duplicate provider_name fails. Absent table: every provider counts as reporting."""
    if "reasoning_reporting" not in manifest:
        return
    rows = manifest["reasoning_reporting"]
    if not isinstance(rows, list):
        fail("reasoning_reporting: must be a list")
        return
    seen: set = set()
    for i, r in enumerate(rows):
        where = f"reasoning_reporting[{i}]"
        if not _unknown_keys(r, _REPORTING_KEYS, where, fail):
            continue
        name = r.get("provider_name")
        if not _nonempty(name):
            fail(f"{where}: 'provider_name' is required (a snapshot provider_name)")
        elif name in seen:
            fail(f"{where}: duplicate provider_name {name!r}")
        else:
            seen.add(name)
            if name not in provider_names:
                fail(f"{where}: provider_name {name!r} is not the snapshot provider_name of any entry's pinned "
                     f"endpoint ({sorted(n for n in provider_names if isinstance(n, str))})")
        if not isinstance(r.get("reports_reasoning_tokens"), bool):
            fail(f"{where}: 'reports_reasoning_tokens' must be true or false")
        ev = r.get("evidence")
        if _unknown_keys(ev, _EVIDENCE_KEYS, f"{where}.evidence", fail):
            if not _nonempty(ev.get("path")):
                fail(f"{where}.evidence: 'path' must be a non-empty string")
            if not isinstance(ev.get("sha256"), str) or not _HEX64.match(ev["sha256"]):
                fail(f"{where}.evidence: 'sha256' must be a sha256 hex digest")
            _check_evidence_file(ev, where, evidence_root, fail)
        if not _nonempty(r.get("approver")):
            fail(f"{where}: 'approver' is required")
        elif _pending(r.get("approver")):
            fail(_not_yet_approved(where, "approver", r.get("approver")))
        if not _date_ok(r.get("date")):
            fail(f"{where}: 'date' must be an ISO date")


def reports_reasoning_tokens(manifest: dict, provider_name) -> bool:
    """Whether `provider_name` reports `reasoning_tokens`, per the manifest's `reasoning_reporting` table.

    Fail-closed: True (the provider is treated as reporting, so a missing count halts later) unless exactly one row
    names the provider, its `reports_reasoning_tokens` is literally false, and its approver is not a "pending"
    placeholder. It does not re-validate the table or its pin: run `check_manifest` first."""
    rows = manifest.get("reasoning_reporting") if isinstance(manifest, dict) else None
    if not isinstance(rows, list):
        return True
    hits = [r for r in rows if isinstance(r, dict) and r.get("provider_name") == provider_name]
    return not (len(hits) == 1 and hits[0].get("reports_reasoning_tokens") is False
                and _nonempty(hits[0].get("approver")) and not _pending(hits[0].get("approver")))


# ------------------------------------------------------------------------------------------ sections
def _check_standard(manifest: dict, fail) -> "tuple[dict, list]":
    """(conditions {name: parameter set}, ga_decided) from `standard`; each condition must be the FULL set (R1)."""
    std = manifest.get("standard")
    conditions: dict = {}
    ga_decided: list = []
    if not _unknown_keys(std, _STANDARD_KEYS, "standard", fail):
        return conditions, ga_decided
    if std.get("provisional") not in (True, False):
        fail("standard: 'provisional' must be true or false")
    ga_decided = std.get("ga_decided", [])
    if not isinstance(ga_decided, list) or not all(g in STANDARD_PARAMS for g in ga_decided):
        fail(f"standard.ga_decided: must list standard parameters {list(STANDARD_PARAMS)}")
        ga_decided = []
    conds = std.get("conditions")
    if not isinstance(conds, dict) or not conds:
        fail("standard.conditions: must be a non-empty object of named conditions")
        return conditions, ga_decided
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
    return conditions, ga_decided


def _check_precision(manifest: dict, fail):
    prec = manifest.get("precision")
    if not _unknown_keys(prec, _PRECISION_KEYS, "precision", fail):
        return None
    want_q = prec.get("open_weights")
    if not _nonempty(want_q) or want_q == "unknown":
        fail("precision.open_weights: must name the required quantization")
        return None
    return want_q


def _index_precision_exceptions(manifest: dict, want_q, fail) -> dict:
    """{(slug, endpoint): (row index, quantization)} from the optional `precision.exceptions` list (R2's named
    exceptions; baseAgent 0.2.2, Jim Caton, 18 Oct 2026).

    R2 stays one required quantization for every open-weights entry. A row names ONE model at ONE pinned endpoint at
    ONE quantization: {'slug' (an exact model slug, never a vendor prefix), 'endpoint' (the entry's pinned endpoint,
    exactly), 'quantization' (that endpoint's snapshot quantization, not the required one), 'reason', 'approver'
    (not "pending"), 'date' (ISO)}. It admits only an open-weights entry with that exact slug and endpoint whose
    snapshot quantization equals the row's; anything else still fails R2 with the usual message. A malformed or
    duplicate row is not honoured; a row that admits no entry fails (`check_manifest`). The block is outside the policy
    pin, like `precision.open_weights` itself."""
    prec = manifest.get("precision")
    if not isinstance(prec, dict) or "exceptions" not in prec:
        return {}
    rows = prec["exceptions"]
    if not isinstance(rows, list):
        fail("precision.exceptions: must be a list")
        return {}
    out: dict = {}
    for i, r in enumerate(rows):
        where = f"precision.exceptions[{i}]"
        if not _unknown_keys(r, _PRECISION_EXC_KEYS, where, fail) or set(r) - _PRECISION_EXC_KEYS:
            continue
        slug, endpoint, q = r.get("slug"), r.get("endpoint"), r.get("quantization")
        bad = []
        if not isinstance(slug, str) or not _SLUG_RULE.match(slug) or slug.endswith("/"):
            bad.append("'slug' must be one exact model slug ('vendor/model')")
        if not _nonempty(endpoint):
            bad.append("'endpoint' must name the pinned endpoint")
        if not _nonempty(q) or q == "unknown":
            bad.append("'quantization' must name a quantization")
        elif q == want_q:
            bad.append(f"'quantization' {q!r} is the required one (no exception needed)")
        if not _nonempty(r.get("reason")):
            bad.append("'reason' is required")
        if not _nonempty(r.get("approver")):
            bad.append("'approver' is required")
        if not _date_ok(r.get("date")):
            bad.append("'date' must be an ISO date")
        if bad:
            fail(f"{where}: " + "; ".join(bad))
            continue
        if _pending(r.get("approver")):
            fail(_not_yet_approved(where, "approver", r.get("approver")))
            continue
        if (slug, endpoint) in out:
            fail(f"{where}: duplicate exception for {(slug, endpoint)}")
            continue
        out[(slug, endpoint)] = (i, q)
    return out


def _index_fixed(manifest: dict, conditions: dict, fail) -> dict:
    """{(model, endpoint, parameter): [(entry index, scope, entry)]} from `provider_fixed` (R1, R11)."""
    fixed = manifest.get("provider_fixed", [])
    fixed_idx: dict = {}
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
        # N1: a row that skips a parameter the endpoint accepts (it carries a not_sendable_reason) is a decision, so
        # it needs an approver and a date like a policy exception; an unapproved row covers nothing.
        if "not_sendable_reason" in f and (not _nonempty(f.get("approver")) or not _date_ok(f.get("date"))):
            fail(f"{where}: a not_sendable_reason row needs an 'approver' and an ISO 'date' (it skips a sendable "
                 "parameter)")
            continue
        if _pending(f.get("approver")):
            fail(_not_yet_approved(where, "approver", f.get("approver")))
            continue
        fixed_idx.setdefault(key, []).append((i, scope, f))
    return fixed_idx


# A provider_fixed source citing an endpoint snapshot: "snapshot <file> (sha256 <hex prefix>…, fetched <timestamp>)".
_SNAPSHOT_CITATION = re.compile(r"snapshot (?P<file>[^\s()]+\.endpoints\.json) \(sha256 (?P<sha>[0-9a-f]{8,64})"
                                r"(?:…|\.\.\.)?(?:, fetched (?P<fetched>[0-9][0-9T:.\-]*Z))?")


def _check_fixed_sources(manifest: dict, snapshots_dir: pathlib.Path, fail) -> None:
    """AC-G1 follow-up: a `provider_fixed` row whose source cites an endpoint snapshot must cite the snapshot of the
    model entries it covers (same model and endpoint): the same file, a prefix of that entry's snapshot sha256, and,
    when it gives one, the snapshot's own `fetched_at`. A row citing another model's snapshot (a copied source) would
    otherwise pass, since R11 only asks for a non-empty source. Every row is checked, pending or not."""
    fixed = manifest.get("provider_fixed")
    models = manifest.get("models")
    if not isinstance(fixed, list) or not isinstance(models, list):
        return
    for i, f in enumerate(fixed):
        if not isinstance(f, dict) or not isinstance(f.get("source"), str):
            continue
        cites = list(_SNAPSHOT_CITATION.finditer(f["source"]))
        if not cites:
            continue
        where = f"provider_fixed[{i}]"
        entries = [m for m in models if isinstance(m, dict) and m.get("model") == f.get("model")
                   and m.get("endpoint") == f.get("endpoint") and isinstance(m.get("snapshot"), dict)]
        for m in entries:
            sn = m["snapshot"]
            fname, sha = sn.get("file"), sn.get("sha256")
            for c in cites:
                if c["file"] != fname:
                    fail(f"{where}: its source cites snapshot {c['file']!r}, not {m.get('model')}/"
                         f"{m.get('condition')}'s snapshot {fname!r}")
                if not (isinstance(sha, str) and sha.startswith(c["sha"])):
                    fail(f"{where}: its source cites snapshot sha256 {c['sha']}…, not {m.get('model')}/"
                         f"{m.get('condition')}'s snapshot sha256 {str(sha)[:16]}…")
                if c["fetched"] and c["file"] == fname and _nonempty(fname) and pathlib.Path(fname).name == fname:
                    try:
                        got = json.loads((snapshots_dir / fname).read_bytes()).get("fetched_at")
                    except (OSError, ValueError, AttributeError):
                        continue                         # the entry check reports an unreadable snapshot
                    if got != c["fetched"]:
                        fail(f"{where}: its source cites a snapshot fetched {c['fetched']}; {fname!r} was fetched "
                             f"{got}")


def _index_exceptions(manifest: dict, conditions: dict, policy: dict, fail) -> dict:
    """{parameter: [(provider_names set, scope)]} from `policy_exceptions`, each checked against `policy`."""
    excs = manifest.get("policy_exceptions", [])
    exc_idx: dict = {}
    if not isinstance(excs, list):
        fail("policy_exceptions: must be a list")
        excs = []
    allowed_by_par, scoped = policy["allowed"], policy["scoped"]
    for i, e in enumerate(excs):
        where = f"policy_exceptions[{i}]"
        if not _unknown_keys(e, _EXC_KEYS, where, fail):
            continue
        par, names = e.get("parameter"), e.get("provider_names")
        if _pending(e.get("approver")):
            fail(_not_yet_approved(where, "approver", e.get("approver")))
            continue
        if par not in allowed_by_par:
            fail(f"{where}: no policy exception is allowed for {par!r}")
            continue
        allowed = {name for name, _ in allowed_by_par[par]}
        if not isinstance(names, list) or not names or not set(names) <= allowed:
            fail(f"{where}: provider_names must be a non-empty subset of {sorted(allowed)}")
            continue
        for k in ("reason", "approver"):
            if not _nonempty(e.get(k)):
                fail(f"{where}: {k!r} is required")
        if not _date_ok(e.get("date")):
            fail(f"{where}: 'date' must be an ISO date")
        scope = _scope(e, where, conditions, fail)
        if par in scoped:
            sc = scoped[par]
            if isinstance(sc, dict):
                per = {tuple(sorted(sc[n])) if n in sc else None for n in names}
                if None in per or len(per) != 1:
                    fail(f"{where}: each provider of a {par} exception needs its own scope in "
                         "allowed_exceptions.condition_scoped, and one exception's providers must share it")
                    continue
                want = set(per.pop())
            else:
                want = set(sc)
            if scope != want:
                fail(f"{where}: a {par} exception must be scoped to exactly conditions {sorted(want)}")
                continue
            if not _recorded_value_ok(par, e.get("value"), conditions, undocumented_ok=False) \
                    or not _nonempty(e.get("source")):
                fail(f"{where}: a {par} exception must state the documented 'value' and its 'source' (R11)")
                continue
        elif "value" in e or "source" in e:
            # P3 (harness-a12-v3): an unscoped exception may RECORD a documented provider value that differs from
            # the standard (gemini's fixed top_k 64), but only as a pair: a known value and its source (R11). AC-G1b:
            # the value may instead be the UNDOCUMENTED sentinel (the provider documents no default), still with the
            # source that shows it; any other value must be of the standard value's kind.
            if not _recorded_value_ok(par, e.get("value"), conditions, undocumented_ok=True) \
                    or not _nonempty(e.get("source")):
                fail(f"{where}: an exception that records a 'value' must state a known 'value' (of the standard "
                     f"value's kind, or {UNDOCUMENTED!r}) and its 'source' together (R11)")
                continue
        exc_idx.setdefault(par, []).append((set(names), scope))
    return exc_idx


def _index_blessings(manifest: dict, ga_decided: list, fail) -> dict:
    """{parameter: blessed value} from `modeler_blessing`; only a GA-decided parameter may be blessed."""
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
        if _pending(b.get("blessed_by")):
            fail(_not_yet_approved(where, "blessed_by", b.get("blessed_by")))
            continue
        blessed[b["parameter"]] = b.get("value")
    return blessed


# ------------------------------------------------------------------------------------------ one model entry
def _load_entry_snapshot(m: dict, where: str, snapshots_dir: pathlib.Path, fail):
    """The entry's snapshot (parsed), or None; the file must be a bare name whose sha256 matches."""
    sn = m.get("snapshot")
    if not _unknown_keys(sn, _SNAPSHOT_KEYS, f"{where}.snapshot", fail):
        return None
    fname = sn.get("file")
    if not _nonempty(fname) or pathlib.Path(fname).name != fname:
        fail(f"{where}: snapshot.file must be a bare file name in the snapshots directory")
        return None
    try:
        raw = (snapshots_dir / fname).read_bytes()
    except OSError:
        fail(f"{where}: snapshot file {fname!r} not found (fail-closed)")
        return None
    if hashlib.sha256(raw).hexdigest() != sn.get("sha256"):
        fail(f"{where}: snapshot sha256 mismatch for {fname!r}")
    try:
        return json.loads(raw)
    except ValueError:
        fail(f"{where}: snapshot {fname!r} is not JSON")
        return None


def _check_params(m: dict, where: str, be, cset: dict, ep: dict, ctx: dict, fail, *, mandatory: bool = False) -> None:
    """Every standard parameter is sent at the standard value, provider-fixed at it, or an allowed exception.

    The reasoning rows here ARE the request side of the reasoning contract (report #19 §6.1 as implemented in P3
    harness-a12-v3, with no request change): a profile that sends no reasoning setting needs a `provider_fixed`
    reasoning row, which is stale while the endpoint accepts a reasoning setting unless it carries an approved
    `not_sendable_reason` (`_index_fixed`, N1). `mandatory` (the snapshot marks reasoning mandatory) refuses a
    provider-fixed reasoning "none": the provider cannot fix off what it requires on."""
    profile, endpoint, slug, cond = m["profile"], m.get("endpoint"), m.get("slug"), m.get("condition")
    sup = set(ep.get("supported_parameters") or [])
    provider_name = ep.get("provider_name")
    for par in STANDARD_PARAMS:
        if par not in cset:
            continue
        std_v = cset[par]
        sent = _sent_value(par, profile) if par in be.KEYS else None
        hits = [(j, f) for j, sc, f in ctx["fixed_idx"].get((m.get("model"), endpoint, par), ())
                if _in_scope(sc, cond)]
        fx = hits[0][1] if hits else None
        ctx["used_fixed"].update(j for j, _ in hits)
        blessed = ctx["blessed"]
        if par in ctx["ga_decided"] and not (par in blessed and _same(blessed[par], std_v)):
            fail(f"{where}: {par} is GA-decided; its default {std_v!r} needs a modeler_blessing")
        if sent is not None:
            if not _same(sent, std_v):
                fail(f"{where}: {par} is sent as {sent!r}, the standard is {std_v!r}")
            if fx is not None:
                fail(f"{where}: {par} is sent AND recorded as provider-fixed (contradictory)")
            continue
        if fx is not None:
            # @security follow-up (P3 step 14): every non-reasoning provider_fixed row is an approved reading of the
            # provider's documentation, so it needs a real approver; reasoning rows rest on the cited snapshot
            # (`_check_fixed_sources`). A "pending" approver never reaches here (`_index_fixed` drops the row).
            if par != "reasoning" and not _nonempty(fx.get("approver")):
                fail(f"{where}: provider-fixed {par} has no approver (a non-reasoning provider_fixed row needs one)")
            if not _same(fx.get("value"), std_v):
                fail(f"{where}: provider-fixed {par} = {fx.get('value')!r} != the standard {std_v!r} "
                     "(does not conform: substitute the model)")
            if par == "reasoning" and mandatory and _same(fx.get("value"), "none"):
                fail(f"{where}: reasoning is recorded as provider-fixed 'none' but the snapshot marks reasoning "
                     f"mandatory for {endpoint} (contradictory: substitute the model)")
            names = _ENDPOINT_NAMES.get(par, (par,))
            if any(n in sup for n in names) and not _nonempty(fx.get("not_sendable_reason")):
                fail(f"{where}: {par} is recorded as provider-fixed but {endpoint} accepts it "
                     "(stale; send it or give not_sendable_reason)")
            continue
        if any(provider_name in names and _in_scope(sc, cond) for names, sc in ctx["exc_idx"].get(par, ())) \
                and _exception_allows(ctx["policy"], par, provider_name, slug):
            continue
        fail(f"{where}: {par} is neither sent, nor provider-fixed with a source, nor a policy exception "
             "(unknown fails closed)")


def _check_entry(i: int, m, ctx: dict, fail) -> None:
    """One `models[]` entry: shape, snapshot, offline rebuild and digests, precision (R2), then its parameters."""
    if not isinstance(m, dict):
        fail(f"models[{i}]: must be an object")
        return
    where = f"models[{i}] ({m.get('model')}/{m.get('condition')})"
    _unknown_keys(m, _ENTRY_KEYS, where, fail)
    ident = (m.get("model"), m.get("condition"))
    if not _nonempty(m.get("model")):
        fail(f"{where}: 'model' is required")
    if ident in ctx["seen"]:
        fail(f"{where}: duplicate (model, condition)")
    ctx["seen"].add(ident)
    cset = ctx["conditions"].get(m.get("condition"))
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
        return
    slug, endpoint = m.get("slug"), m.get("endpoint")
    if profile.get("slug") != slug or not _nonempty(slug):
        fail(f"{where}: profile slug differs from the entry's slug")
    if profile.get("provider") != endpoint or not _nonempty(endpoint):
        fail(f"{where}: profile provider differs from the entry's endpoint")
    for k in ("params_digest", "context_digest"):
        if not isinstance(m.get(k), str) or not _HEX64.match(m[k]):
            fail(f"{where}: {k} must be a sha256 hex digest")
    snapshot = _load_entry_snapshot(m, where, ctx["snapshots_dir"], fail)
    if snapshot is None or cls is None:
        return
    # rebuild offline and verify the digests
    try:
        be = cls.from_profile(profile, key=None, transport=_refusing_transport, endpoint_snapshot=snapshot)
    except ProfileMismatch as exc:
        fail(f"{where}: the profile does not build against its snapshot: {exc}")
        return
    if be.params_digest != m.get("params_digest"):
        fail(f"{where}: params_digest mismatch (rebuilt {be.params_digest})")
    if be.context_digest != m.get("context_digest"):
        fail(f"{where}: context_digest mismatch (rebuilt {be.context_digest})")
    try:
        ep = pinned_endpoint(snapshot_data(snapshot), endpoint)
    except ProfileMismatch as exc:
        fail(f"{where}: {exc}")
        return
    ctx["provider_names"].add(ep.get("provider_name"))
    want_q = ctx["want_q"]
    px = ctx["precision_exc"].get((slug, endpoint))
    if m.get("open_weights") is True and want_q is not None and ep.get("quantization") != want_q \
            and px is not None and ep.get("quantization") == px[1]:
        ctx["used_precision"].add(px[0])            # R2's named exception for exactly this slug and endpoint
    elif m.get("open_weights") is True and (want_q is None or ep.get("quantization") != want_q):
        fail(f"{where}: open-weights quantization {ep.get('quantization')!r} != required {want_q!r} (R2)")
    if cset is None:
        return
    _check_params(m, where, be, cset, ep, ctx, fail, mandatory=_reasoning_mandatory(ep, snapshot_data(snapshot)))


# ------------------------------------------------------------------------------------------ X4 manifest
def check_manifest(manifest, snapshots_dir=SNAPSHOT_DIR, *, approved_policy_sha256=None,
                   allow_unpinned_policy: bool = False, evidence_root=EVIDENCE_ROOT) -> dict:
    """The verdict {'ok': bool, 'failures': [str], 'entries': n} for a uniformity manifest (dict or path).

    `evidence_root` is the directory `reasoning_reporting` evidence paths are relative to (default: this
    repository's root).

    `approved_policy_sha256` is the out-of-manifest pin of the policy blocks, `allowed_exceptions`,
    `reasoning_reporting` AND `provider_fixed` (`policy_sha256`; B2; for this project
    `experiments.harness.uniformity_policy_pin.APPROVED_POLICY_SHA256`). A mismatch fails; a present policy block with
    no pin fails unless `allow_unpinned_policy=True` (tests only). Either failure allows no policy exception.

    Rules (every one fails closed):
      * no unknown key at any level; `schema` is `MANIFEST_SCHEMA`;
      * each `standard.conditions[c]` is the FULL set `STANDARD_PARAMS`, no more, no less (R1), and no value is
        unknown;
      * each `models[]` entry names a known condition, a unique (model, condition), a snapshot file whose sha256
        matches, a profile whose slug and provider equal the entry's `slug` and `endpoint`; its backend is REBUILT
        offline from that profile and snapshot and must reproduce `params_digest` and `context_digest`;
      * `open_weights` is stated; an open-weights entry's pinned endpoint quantization must equal
        `precision.open_weights` (R2), unless a `precision.exceptions` row names exactly that entry's slug and pinned
        endpoint and the snapshot quantization equals the row's (R2's named exceptions; a row needs a reason, a
        non-"pending" approver and an ISO date, and a row that admits no entry fails);
      * every standard parameter is either SENT with exactly the standard value, or recorded in `provider_fixed`
        for (model, endpoint) with a value EQUAL to the standard's, a source and an ISO date (R1, R11), or covered
        by a policy exception that the manifest's operator-approved `allowed_exceptions` policy allows for the
        pinned endpoint's snapshot `provider_name` AND the entry's slug (see `_check_policy`); anything else —
        unknown, unsourced, unequal, missing — fails;
      * `provider_fixed` and `policy_exceptions` entries may carry `conditions` (a list of known condition names);
        absent means every condition. An entry applies to a (model, condition) only when the condition is in scope;
        two provider_fixed entries for one (model, endpoint, parameter) must have disjoint scopes. A parameter in
        the policy's `condition_scoped` must be scoped to exactly its listed conditions and state a known `value`
        and a `source`; an exception for any other parameter may record a differing documented provider `value`,
        or `UNDOCUMENTED` ("undocumented": the provider documents no default; AC-G1b), but only together with its
        `source`; a recorded value other than that sentinel must be of the standard value's kind;
      * a `provider_fixed` entry for a parameter the profile sends, or for one the endpoint accepts without a
        `not_sendable_reason`, is contradictory/stale and fails; a `not_sendable_reason` row needs an `approver` and
        an ISO `date` (N1); an entry matching no model entry within its scope fails;
      * a `provider_fixed` row that covers a non-reasoning parameter needs a real approver (non-empty, not
        "pending"): its value rests on a documentation reading someone approved. A reasoning row is backed by the
        cited endpoint snapshot instead (`_check_fixed_sources`);
      * a `provider_fixed` reasoning "none" for an endpoint whose snapshot marks reasoning mandatory fails;
      * the optional `reasoning_reporting` table: rows {provider_name, reports_reasoning_tokens (bool),
        evidence {path, sha256}, approver, date (ISO), note?}; each provider_name must be some entry's pinned
        endpoint snapshot `provider_name`, and appear once (see `reports_reasoning_tokens`, fail-closed); its
        evidence file must exist under `evidence_root` at the stated relative path with the stated sha256;
      * a GA-decided parameter (`standard.ga_decided`) needs a `modeler_blessing` for its standard value; a
        blessing for anything else fails;
      * an approver (or `blessed_by`, or an `allowed_exceptions` rule's `decision`) containing "pending" (any case)
        is a placeholder: the row fails as "not yet approved" and is not honoured.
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

    conditions, ga_decided = _check_standard(manifest, fail)
    ctx = {"conditions": conditions, "ga_decided": ga_decided, "want_q": _check_precision(manifest, fail),
           "snapshots_dir": pathlib.Path(snapshots_dir), "seen": set(), "used_fixed": set(), "provider_names": set(),
           "used_precision": set()}
    ctx["precision_exc"] = _index_precision_exceptions(manifest, ctx["want_q"], fail)
    ctx["fixed_idx"] = _index_fixed(manifest, conditions, fail)
    ctx["policy"] = _check_policy(manifest, fail)
    if not _policy_pinned(manifest, approved_policy_sha256, allow_unpinned_policy, fail):
        ctx["policy"] = _empty_policy()          # parsed above for diagnostics only; unpinned, it allows nothing
    ctx["exc_idx"] = _index_exceptions(manifest, conditions, ctx["policy"], fail)
    ctx["blessed"] = _index_blessings(manifest, ga_decided, fail)

    models = manifest.get("models")
    if not isinstance(models, list) or not models:
        fail("models: must be a non-empty list")
        models = []
    for i, m in enumerate(models):
        _check_entry(i, m, ctx, fail)
    for key, rows in sorted(ctx["fixed_idx"].items(), key=lambda kv: str(kv[0])):
        for j, _sc, _f in rows:
            if j not in ctx["used_fixed"]:
                fail(f"provider_fixed {key} (provider_fixed[{j}]): matches no model entry in its conditions")
    for (slug, endpoint), (j, _q) in sorted(ctx["precision_exc"].items(), key=lambda kv: kv[1][0]):
        if j not in ctx["used_precision"]:
            fail(f"precision.exceptions[{j}] ({slug} @ {endpoint}): admits no open-weights entry")
    _check_fixed_sources(manifest, ctx["snapshots_dir"], fail)
    _check_reasoning_reporting(manifest, ctx["provider_names"], fail, pathlib.Path(evidence_root))
    return {"ok": not failures, "failures": failures, "entries": len(models)}


# ------------------------------------------------------------------------------------------ X5 session
def assert_session(backend, manifest, model: str, condition: str, *, run_seed=None) -> dict:
    """Raise `UniformityError` unless `backend`'s `params_digest` and `context_digest` equal the manifest entry
    for (model, condition), and, when `run_seed` is given, the backend is bound (`bind_run`) to exactly that run seed
    (N5). Returns the entry's digests on success. It does not re-run `check_manifest`: check the manifest once at
    setup; each worker asserts its own backend at start and on every resumption."""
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
    if run_seed is not None:
        bound = getattr(backend, "run_seed", None)
        if bound is None or type(bound) is not type(run_seed) or bound != run_seed:
            raise UniformityError(f"session for ({model!r}, {condition!r}) is not bound to the expected run seed")
    return got
