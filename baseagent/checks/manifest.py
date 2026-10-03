"""python -m baseagent.checks.manifest [PATH] [--pin SHA] — check the LLM uniformity manifest. Offline; no key.

1. The manifest must validate against `baseagent/schemas/llm-uniformity-manifest.schema.json` (each violation is a
   HIGH `schema` finding).
2. Then the existing `check_manifest` (imported lazily from `augment.backends.uniformity`) runs with the policy pin;
   each of its `failures` is a HIGH `manifest-rule` finding.

The policy pin (the out-of-manifest sha256 of the manifest's policy blocks, `allowed_exceptions` and
`reasoning_reporting`: `uniformity_manifest.policy_sha256`) is resolved in this order:
  1. `--pin SHA` (64 lowercase hex);
  2. else `APPROVED_POLICY_SHA256` read with `ast` (never imported) from `experiments/harness/uniformity_policy_pin.py`
     in the repository checkout that holds the RUNNING `baseagent` package (and nowhere else: not the current
     directory, a parent, or the manifest's directory, so a manifest or a directory cannot bring its own approval);
  3. else (installed in site-packages) a HIGH `pin-missing` finding: no exception is honoured without a pin.
PATH defaults to `experiments/harness/llm_uniformity.json` in the same checkout; with no checkout it is required.

Exit: 0 PASS, 1 HALT or an error, 2 usage error. Outside SemVer (see STABILITY.md).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
from typing import Optional

from baseagent.checks._report import CheckFinding, emit, note
from baseagent.checks._repo import HEX64, MANIFEST_REL, PIN_REL, find_repo, read_policy_pin
from baseagent.checks._schema import iter_errors, load_schema
from baseagent.errors import CheckInputError, SchemaError



def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m baseagent.checks.manifest",
                                description="Validate the LLM uniformity manifest (schema, then check_manifest).")
    p.add_argument("path", nargs="?", help="the manifest (default: the checkout's experiments/harness/"
                                           "llm_uniformity.json)")
    p.add_argument("--pin", metavar="SHA", help="the approved policy pin (64 lowercase hex); required when run "
                                                "outside a repository checkout")
    return p


def run(path: Optional[str], pin: Optional[str]) -> int:
    findings: list = []
    details: dict = {}
    repo = find_repo(PIN_REL)
    details["checkout"] = str(repo) if repo else None

    if path is None:
        if repo is None:
            raise CheckInputError("no manifest PATH given and no repository checkout to default from")
        path = str(repo / MANIFEST_REL)
    p = pathlib.Path(path)
    details["manifest"] = str(p)
    try:
        raw = p.read_bytes()
        manifest = json.loads(raw)
    except (OSError, ValueError) as exc:
        raise CheckInputError(f"manifest unreadable: {type(exc).__name__}") from None
    details["manifest_sha256"] = hashlib.sha256(raw).hexdigest()

    for loc, msg in iter_errors(manifest, load_schema("llm-uniformity-manifest")):
        findings.append(CheckFinding("schema", "high", msg, loc))
    details["schema_errors"] = len(findings)

    if pin is not None:
        details["pin_source"] = "--pin"
    elif repo is not None:
        pin = read_policy_pin(repo / PIN_REL)
        details["pin_source"] = str(repo / PIN_REL)
    else:
        details["pin_source"] = None
        findings.append(CheckFinding("pin-missing", "high", "no --pin and no repository checkout holding "
                                     f"{PIN_REL}; no policy exception can be honoured", ""))
    details["pin"] = pin

    from augment.backends.openrouter import SNAPSHOT_DIR      # lazy: only this runner needs augment
    from augment.backends.uniformity import check_manifest
    details["snapshots_dir"] = str(SNAPSHOT_DIR)
    verdict = check_manifest(manifest, SNAPSHOT_DIR, approved_policy_sha256=pin)
    details["entries"] = verdict.get("entries", 0)
    details["check_manifest_ok"] = bool(verdict.get("ok"))
    for f in verdict.get("failures", []):
        findings.append(CheckFinding("manifest-rule", "high", str(f), ""))
    return emit("manifest", findings, details)


def main(argv: Optional[list] = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.pin is not None and not HEX64.fullmatch(args.pin):
        parser.error("--pin must be 64 lowercase hex characters")
    note(f"manifest check (offline, no key); baseagent at {pathlib.Path(__file__).resolve().parent.parent}")
    try:
        return run(args.path, args.pin)
    except (CheckInputError, SchemaError) as exc:
        return emit("manifest", [CheckFinding(type(exc).__name__, "high", str(exc), "")], {})


if __name__ == "__main__":
    raise SystemExit(main())
