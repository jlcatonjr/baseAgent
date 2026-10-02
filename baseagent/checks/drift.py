"""python -m baseagent.checks.drift [--manifest PATH] [--live] — check the frozen OpenRouter endpoint snapshots.

The roster is the uniformity manifest's `models[].slug` plus its `coverage.declared_outside[].slug`, empty slugs
dropped: exactly `experiments/harness/check_snapshot_drift.py`'s `_roster_slugs` (K13), restated here because
`experiments/` is not packaged (a test checks the two agree). The manifest defaults to the checkout's
`experiments/harness/llm_uniformity.json`; installed outside a checkout, `--manifest` is required.

Without `--live` (OFFLINE: no network, no subprocess, no key), for each roster slug, against the snapshots the
installed or checked-out `augment.backends` reads (`augment/backends/snapshots/`):
  * the snapshot file exists and parses, and holds an endpoints list               -> else HIGH `snapshot`
  * every endpoint has a `tag` and a non-empty `provider_name`                     -> else HIGH `provider-name`
  * every endpoint's `pricing` validates (`augment.backends.openrouter.endpoint_tariff`: `prompt` and `completion`
    present, every component a finite number >= 0)                                 -> else HIGH `pricing`
  (A manifest entry's snapshot sha256 and its pinned endpoint are NOT re-checked here: `check_manifest`, run by
  `python -m baseagent.checks.manifest`, already fails on both, against the same snapshots directory.)
Snapshots outside the roster are listed in `details.unrostered` only (kept as conformance evidence).

With `--live` (the ONLY network path; never run by the tests): only from a repository checkout. It loads
`experiments/harness/check_snapshot_drift.py` by file path (`experiments/` is not packaged) and uses its pure
`compare()` and its `fetch_public()` (public unauthenticated GETs to https://openrouter.ai only, no key, no
redirects, a timeout and a size cap, one request per snapshot), so those security conditions live in one place.
Blocking drift -> HIGH `drift-blocking`; advisory drift -> LOW `drift-advisory`; a snapshot that could not be checked
-> HIGH `unchecked`. Installed outside a checkout, `--live` refuses (HIGH `live-unavailable`).

Exit (`live_exit_code`): 0 PASS, 1 HALT or an error (including an unchecked snapshot), 2 usage error, 3
CONDITIONAL_PASS or drift found. Drift found means exit 3 EVEN WHEN the verdict is HALT (blocking drift): the exit
code says "drift found", and the JSON `verdict` field, not the exit code, decides whether to block. Outside SemVer.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
from typing import Optional

from baseagent.checks._report import EXIT_CONDITIONAL, EXIT_HALT, CheckFinding, emit, note
from baseagent.checks._repo import DRIFT_REL, MANIFEST_REL, find_repo
from baseagent.errors import CheckInputError, SchemaError


def roster(manifest: dict) -> list:
    """The roster's slugs: every manifest entry's slug plus every declared-outside condition's slug (sorted, unique)."""
    m = manifest                                    # the expressions below are _roster_slugs' own, verbatim
    slugs = {e["slug"] for e in m.get("models", []) if isinstance(e, dict) and e.get("slug")}
    cov = m.get("coverage") if isinstance(m.get("coverage"), dict) else {}
    slugs |= {d["slug"] for d in cov.get("declared_outside", []) if isinstance(d, dict) and d.get("slug")}
    return sorted(slugs)


def _snapshot_file(slug: str) -> str:
    return slug.replace("/", "__") + ".endpoints.json"


def offline(manifest: dict, snapshots_dir: pathlib.Path) -> "tuple[list, dict]":
    """(findings, details) for the frozen snapshots of the manifest's roster. Reads files only."""
    from augment.backends.openrouter import (ProfileMismatch, endpoint_tariff,  # lazy: only this runner needs it
                                             snapshot_data)
    findings: list = []
    slugs = roster(manifest)
    for slug in slugs:
        fname = _snapshot_file(slug)
        try:
            snap = json.loads((snapshots_dir / fname).read_text(encoding="utf-8"))
            data = snapshot_data(snap)
        except (OSError, ValueError, AttributeError) as exc:
            findings.append(CheckFinding("snapshot", "high", f"{slug}: snapshot missing or unparseable "
                                         f"({type(exc).__name__})", fname))
            continue
        for i, ep in enumerate(data["endpoints"]):
            where = f"{fname}#/endpoints/{i}"
            if not isinstance(ep, dict):
                findings.append(CheckFinding("snapshot", "high", f"{slug}: endpoint {i} is not an object", where))
                continue
            tag = ep.get("tag")
            if not isinstance(tag, str) or not tag.strip():
                findings.append(CheckFinding("provider-name", "high", f"{slug}: endpoint {i} has no tag", where))
                continue
            if not isinstance(ep.get("provider_name"), str) or not ep["provider_name"].strip():
                findings.append(CheckFinding("provider-name", "high", f"{slug} {tag}: no provider_name", where))
            try:
                endpoint_tariff(snap, tag)
            except ProfileMismatch as exc:
                findings.append(CheckFinding("pricing", "high", f"{slug} {tag}: {exc}", where))
    present = {p.name for p in snapshots_dir.glob("*.endpoints.json")}
    details = {"roster": slugs, "snapshots_dir": str(snapshots_dir),
               "unrostered": sorted(present - {_snapshot_file(s) for s in slugs})}
    return findings, details


def live(repo: pathlib.Path, manifest: dict) -> "tuple[list, dict, bool]":
    """(findings, details, drift_found) from one live GET per roster slug, via the checkout's drift checker."""
    spec = importlib.util.spec_from_file_location("_baseagent_snapshot_drift", repo / DRIFT_REL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    findings: list = []
    drift = False
    slugs = roster(manifest)
    for slug in slugs:
        try:
            res = mod.compare(mod.load_snapshot(slug), mod.fetch_public(mod.endpoints_url(slug)))
        except (mod.CheckError, mod.ProfileMismatch) as exc:
            findings.append(CheckFinding("unchecked", "high", f"{slug}: {exc} (not checked)", slug))
            continue
        for kind, sev in (("blocking", "high"), ("advisory", "low")):
            for d in res[kind]:
                drift = drift or kind == "blocking"
                findings.append(CheckFinding(f"drift-{kind}", sev, f"{slug} {d['tag']} {d['field']}: "
                                             f"{json.dumps(d['frozen'], sort_keys=True)[:200]} -> "
                                             f"{json.dumps(d['live'], sort_keys=True)[:200]}", slug))
    return findings, {"roster": slugs, "live": True, "drift_checker": str(repo / DRIFT_REL)}, drift


def live_exit_code(findings: list, drift_found: bool) -> Optional[int]:
    """The `--live` exit code: 1 when a snapshot could not be checked; 3 when drift was found (even with verdict
    HALT: the verdict decides whether to block); otherwise None (the verdict's own code). Pure."""
    if any(f.code == "unchecked" for f in findings):
        return EXIT_HALT
    if drift_found or any(f.code.startswith("drift-") for f in findings):
        return EXIT_CONDITIONAL
    return None


def run(manifest_path: Optional[str], is_live: bool) -> int:
    repo = find_repo(DRIFT_REL)
    if manifest_path is None:
        if repo is None:
            raise CheckInputError("no --manifest given and no repository checkout to default from")
        manifest_path = str(repo / MANIFEST_REL)
    try:
        manifest = json.loads(pathlib.Path(manifest_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CheckInputError(f"manifest unreadable: {type(exc).__name__}") from None
    if not isinstance(manifest, dict):
        raise CheckInputError("the manifest is not a JSON object")
    if is_live:
        if repo is None or not (repo / DRIFT_REL).is_file():
            return emit("drift", [CheckFinding("live-unavailable", "high", f"--live needs a repository checkout "
                                               f"holding {DRIFT_REL}; experiments/ is not installed", "")],
                        {"manifest": manifest_path, "live": True})
        note(f"LIVE: one public unauthenticated GET per roster snapshot via {repo / DRIFT_REL}")
        findings, details, drift = live(repo, manifest)
        details["manifest"] = manifest_path
        return emit("drift", findings, details, exit_override=live_exit_code(findings, drift))
    from augment.backends.openrouter import SNAPSHOT_DIR   # lazy: only this runner needs augment
    findings, details = offline(manifest, pathlib.Path(SNAPSHOT_DIR))
    details.update(manifest=manifest_path, live=False)
    return emit("drift", findings, details)


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(prog="python -m baseagent.checks.drift",
                                description="Check the frozen endpoint snapshots (offline unless --live).")
    p.add_argument("--manifest", metavar="PATH", help="the uniformity manifest that names the roster (default: the "
                                                      "checkout's experiments/harness/llm_uniformity.json)")
    p.add_argument("--live", action="store_true", help="compare with the live public endpoint metadata (network; "
                                                       "public unauthenticated GETs only, no key; checkout only)")
    args = p.parse_args(argv)
    note("drift check (" + ("LIVE: network" if args.live else "offline, no network, no key") + ")")
    try:
        return run(args.manifest, args.live)
    except (CheckInputError, SchemaError) as exc:
        return emit("drift", [CheckFinding(type(exc).__name__, "high", str(exc), "")], {"live": args.live})


if __name__ == "__main__":
    raise SystemExit(main())
