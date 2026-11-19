#!/usr/bin/env python3
"""K1 X7 drift check: compare the frozen OpenRouter endpoint snapshots with the live public endpoint metadata.

For each snapshot in `augment/backends/snapshots/` (or each slug given as an argument) it GETs the public,
unauthenticated `https://openrouter.ai/api/v1/models/<slug>/endpoints` ONCE and compares every frozen endpoint
(matched by `tag`) with its live counterpart:

  * BLOCKING drift — `provider_name`, `quantization`, `supported_parameters` (compared as a set),
    `max_completion_tokens`, any `reasoning` object (per endpoint, and the model-level one), the endpoint's `name`
    (it carries the dated model version, e.g. "OpenAI | openai/gpt-6-luna-20260922"; Jim Caton, 3 Nov 2026, baseAgent
    0.2.8), and a frozen endpoint that is no longer served.
  * ADVISORY drift — `pricing.*`, `status`, and a live endpoint the snapshot does not hold.

It never rewrites a snapshot or re-tags: after the K5 tag, blocking drift halts the screen and goes to Jim and
Kevin for a decision. Exit status: 0 = no blocking drift; 1 = blocking drift; 2 = a snapshot could not be checked
(fetch, HTTP, parse or slug failure — fail-closed: an unchecked snapshot is never reported as clean).

Security conditions (@security, K1 X7): no `Authorization` header and no key — it never loads `.env` and never
reads `OPENROUTER_API_KEY`; a timeout on every request; at most one request per snapshot; https to `openrouter.ai`
only and NO redirects (a refusing redirect handler); responses parsed as JSON only (size-capped, a JSON object
required); no file writes — the report goes to stdout and the verdict to the exit code. The fetch function is
injectable (`check(..., fetch=)`) so the comparison is tested offline.

Usage:  python experiments/harness/check_snapshot_drift.py [--all | slug ...]
        python experiments/harness/check_snapshot_drift.py --pinned slug ...

`--pinned` (Experiment 2, the operator, 19 November 2026): the slug's PINNED endpoint (the uniformity manifest's
core profile `provider`, resolved to its tag in the frozen snapshot, as the backend resolves it) keeps every
blocking check, and so does the model-level `reasoning` object; a change on any other endpoint (one the run never
calls, since provider fallbacks are off) is reported as ADVISORY, marked "not pinned". A pinned endpoint that is
no longer served still blocks. The default, without `--pinned`, is unchanged (every endpoint blocks): Experiment 1's
screens and records were made under it.

By default it checks the ROSTER: the slugs of the uniformity manifest's entries
(`experiments/harness/llm_uniformity.json` `models[].slug`) plus its declared-outside conditions
(`coverage.declared_outside[].slug`, e.g. Jev). A snapshot frozen for a model that was tried and dropped (kept as
conformance evidence) is checked only with `--all` or when named (K13, Jim 2026-10-01).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Optional

REPO = pathlib.Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from augment.backends.openrouter import (SNAPSHOT_DIR, ProfileMismatch, load_snapshot, pinned_endpoint,  # noqa: E402
                                         snapshot_data)

HOST = "openrouter.ai"
URL_FMT = "https://openrouter.ai/api/v1/models/{slug}/endpoints"
TIMEOUT_S = 20.0
MAX_BYTES = 4_000_000
BLOCKING = ("provider_name", "quantization", "supported_parameters", "max_completion_tokens", "reasoning",
            "name")                          # 0.2.8: a new dated model version behind the same tag blocks
ADVISORY = ("status",)                               # plus every pricing.* component
_SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._:-]*$")

Fetch = Callable[[str], dict]


class CheckError(RuntimeError):
    """A snapshot could not be checked (never reported as clean)."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):    # noqa: D401  (refuse every redirect)
        raise CheckError(f"HTTP {code} redirect refused")


def endpoints_url(slug: str) -> str:
    if not isinstance(slug, str) or not _SLUG.match(slug) or ".." in slug:
        raise CheckError(f"not a model slug: {slug!r}")
    return URL_FMT.format(slug=urllib.parse.quote(slug, safe="/:"))


def fetch_public(url: str, *, timeout: float = TIMEOUT_S) -> dict:
    """One unauthenticated GET, no redirects, a timeout, JSON-object-only. No key is read or sent."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname != HOST:
        raise CheckError("only https://openrouter.ai is fetched")
    opener = urllib.request.build_opener(_NoRedirect())
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json",
                                                             "User-Agent": "baseAgent-snapshot-drift/1"})
    try:
        with opener.open(req, timeout=timeout) as r:
            if r.status != 200:
                raise CheckError(f"HTTP {r.status}")
            raw = r.read(MAX_BYTES + 1)
    except CheckError:
        raise
    except urllib.error.HTTPError as e:
        raise CheckError(f"HTTP {e.code}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise CheckError(f"fetch failed: {type(e).__name__}") from None
    if len(raw) > MAX_BYTES:
        raise CheckError("response exceeds the size cap")
    try:
        d = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise CheckError("response is not JSON") from None
    if not isinstance(d, dict):
        raise CheckError("response is not a JSON object")
    return d


def _data(obj: dict) -> dict:
    try:
        return snapshot_data(obj)
    except ProfileMismatch as e:
        raise CheckError(str(e)) from None


def _norm(field: str, v):
    if field == "supported_parameters" and isinstance(v, list):
        return sorted(set(map(str, v)))
    return v


def compare(frozen: dict, live: dict, pinned: Optional[str] = None) -> dict:
    """{'blocking': [...], 'advisory': [...]} — each item {'tag', 'field', 'frozen', 'live'}. Pure.

    `pinned` (a frozen endpoint tag): drift on any other endpoint is demoted to advisory and marked "not pinned"; the
    pinned endpoint and the model-level reasoning object keep their blocking checks. None (the default): every
    endpoint's blocking fields block."""
    fd, ld = _data(frozen), _data(live)
    out = {"blocking": [], "advisory": []}
    if pinned is not None and pinned not in {e.get("tag") for e in fd["endpoints"] if isinstance(e, dict)}:
        raise CheckError(f"pinned endpoint {pinned!r} is not in the frozen snapshot")

    def add(kind, tag, field, a, b):
        if kind == "blocking" and pinned is not None and tag not in (pinned, "*"):
            kind, field = "advisory", f"{field} (not pinned)"
        out[kind].append({"tag": tag, "field": field, "frozen": a, "live": b})

    if fd.get("reasoning") != ld.get("reasoning"):                          # the model-level reasoning object
        add("blocking", "*", "reasoning", fd.get("reasoning"), ld.get("reasoning"))
    fe = {e.get("tag"): e for e in fd["endpoints"] if isinstance(e, dict)}
    le = {e.get("tag"): e for e in ld["endpoints"] if isinstance(e, dict)}
    for tag in sorted(set(fe) | set(le), key=str):
        if tag not in le:
            add("blocking", tag, "endpoint", "served", "absent")
            continue
        if tag not in fe:
            add("advisory", tag, "endpoint", "absent", "served")
            continue
        a, b = fe[tag], le[tag]
        for f in BLOCKING:
            if _norm(f, a.get(f)) != _norm(f, b.get(f)):
                add("blocking", tag, f, a.get(f), b.get(f))
        for f in ADVISORY:
            if a.get(f) != b.get(f):
                add("advisory", tag, f, a.get(f), b.get(f))
        pa = a.get("pricing") if isinstance(a.get("pricing"), dict) else {}
        pb = b.get("pricing") if isinstance(b.get("pricing"), dict) else {}
        for k in sorted(set(pa) | set(pb)):
            if pa.get(k) != pb.get(k):
                add("advisory", tag, f"pricing.{k}", pa.get(k), pb.get(k))
    return out


def _snapshot_slugs() -> list:
    return sorted(json.loads(p.read_text()).get("slug") or p.name[: -len(".endpoints.json")].replace("__", "/")
                  for p in pathlib.Path(SNAPSHOT_DIR).glob("*.endpoints.json"))


MANIFEST = pathlib.Path(__file__).with_name("llm_uniformity.json")


def _roster_slugs(manifest_path: pathlib.Path = MANIFEST) -> list:
    """The roster's slugs: every manifest entry's slug plus every declared-outside condition's slug (deduplicated)."""
    m = json.loads(pathlib.Path(manifest_path).read_text())
    slugs = {e["slug"] for e in m.get("models", []) if isinstance(e, dict) and e.get("slug")}
    cov = m.get("coverage") if isinstance(m.get("coverage"), dict) else {}
    slugs |= {d["slug"] for d in cov.get("declared_outside", []) if isinstance(d, dict) and d.get("slug")}
    return sorted(slugs)


def _short(v) -> str:
    s = json.dumps(v, sort_keys=True, ensure_ascii=True)
    return s if len(s) <= 120 else s[:117] + "..."


def pinned_tag(slug: str, frozen: dict, manifest_path: pathlib.Path = MANIFEST) -> str:
    """The tag of `slug`'s pinned endpoint: the manifest's core profile `provider`, resolved in the frozen snapshot
    exactly as the backend resolves it (`pinned_endpoint`). Fails closed (CheckError) when it cannot be resolved."""
    m = json.loads(pathlib.Path(manifest_path).read_text())
    provs = {e["profile"]["provider"] for e in m.get("models", [])
             if isinstance(e, dict) and e.get("slug") == slug and e.get("condition") == "core"
             and isinstance(e.get("profile"), dict) and isinstance(e["profile"].get("provider"), str)}
    if len(provs) != 1:
        raise CheckError(f"{slug}: the manifest names {len(provs)} core providers; --pinned needs exactly one")
    try:
        return str(pinned_endpoint(_data(frozen), provs.pop()).get("tag"))
    except ProfileMismatch as e:
        raise CheckError(str(e)) from None


def check(slugs: Optional[list] = None, *, fetch: Fetch = fetch_public, out=sys.stdout, pinned: bool = False,
          manifest_path: pathlib.Path = MANIFEST) -> int:
    """Check each slug's frozen snapshot against one live fetch; print the report; return the exit status."""
    slugs = list(slugs) if slugs else _roster_slugs(manifest_path)
    blocking = errors = 0
    for slug in slugs:
        try:
            url = endpoints_url(slug)
            frozen = load_snapshot(slug)
            pin = pinned_tag(slug, frozen, manifest_path) if pinned else None
            res = compare(frozen, fetch(url), pin)                         # exactly one request per snapshot
        except (CheckError, ProfileMismatch) as e:
            errors += 1
            print(f"ERROR     {slug}: {e} (not checked)", file=out)
            continue
        nb, na = len(res["blocking"]), len(res["advisory"])
        blocking += nb
        print(f"{'BLOCKING' if nb else 'ok':9s} {slug}: {nb} blocking, {na} advisory "
              f"(frozen {frozen.get('fetched_at')}{'; pinned endpoint ' + pin if pin else ''})", file=out)
        for kind in ("blocking", "advisory"):
            for d in res[kind]:
                print(f"  {kind:8s} {d['tag']} {d['field']}: {_short(d['frozen'])} -> {_short(d['live'])}", file=out)
    status = 1 if blocking else (2 if errors else 0)
    print(f"summary: {len(slugs)} snapshot(s), {blocking} blocking drift(s), {errors} unchecked -> exit {status}",
          file=out)
    return status


def main(argv: Optional[list] = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if args and args[0] == "--pinned":
        if len(args) < 2 or "--all" in args:
            print("--pinned takes one or more slugs", file=sys.stderr)
            return 2
        return check(args[1:], pinned=True)
    if args == ["--all"]:
        return check(_snapshot_slugs())
    if "--all" in args:
        print("--all takes no slugs", file=sys.stderr)
        return 2
    return check(args)


if __name__ == "__main__":
    sys.exit(main())
