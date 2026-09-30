"""augment.backends.uniformity — pure checks of what served a call against what was pinned (K1 X8).

Stdlib only, no network, no key. The receipt checks do no I/O: they take plain dicts and return fresh dicts. The
manifest checker (K1 X4/X5: `check_manifest`, `assert_session`, `load_manifest`, `UniformityError`,
`STANDARD_PARAMS`, `MANIFEST_SCHEMA`) lives in `augment.backends.uniformity_manifest` since K10 step 4; it is
re-exported here unchanged, so existing imports keep working.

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

  * `check_manifest`, `assert_session` — re-exported from `augment.backends.uniformity_manifest` (see there).
"""
from __future__ import annotations

import datetime
import re
from typing import Optional

from augment.backends.openrouter import ProfileMismatch, pinned_endpoint, snapshot_data
# Backward-compatible re-exports of the manifest checker (split out in K10 step 4).
from augment.backends.uniformity_manifest import (MANIFEST_SCHEMA, STANDARD_PARAMS, UniformityError,  # noqa: F401
                                                  _refusing_transport, assert_session, check_manifest,
                                                  load_manifest)

__all__ = ["expected_service", "check_receipt", "model_matches", "check_manifest", "assert_session",
           "load_manifest", "UniformityError", "STANDARD_PARAMS", "MANIFEST_SCHEMA"]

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
