"""``survey-manifest <project> <gate>`` (contract sections 6.1, 6.2, 7): write the gate's manifest file into the
ledger folder and print what the operator signs. It signs nothing and writes no ledger row (rule 1.4).

Exit 0 when written (or unchanged), 1 when it refuses (a malformed specification or ledger, an undeclared gate, a
covered file that cannot be hashed, an existing manifest path that is not a well-formed manifest file), 2 on a
usage error. On a refusal nothing is written (rule 1.2).

For gate S0 it also keeps the manifest's exact bytes in the append-only archive (13.12),
``<ledger>/manifests/S0/sha256-<hash>.json``, created exclusively and never rewritten: an existing archive file with
other bytes refuses the command before anything is written.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

from survey_core import (  # noqa: E402
    MAX_JSON_BYTES, SurveyUsageError, parse_args, print_findings, read_capped, reason, refuse, safe, sha256_bytes,
    symlink_components, usage_exit,
)
from survey_gates import (  # noqa: E402
    GATES, ManifestError, action, archive_rel, build_manifest, check_stored_manifest, manifest_rel, scope,
)
from survey_ledger import check_ledger  # noqa: E402
from survey_spec import load_study  # noqa: E402

PROG = "survey_manifest.py"
#: The gates whose manifests are archived (13.12): S0 only, as ruled.
ARCHIVED_GATES = ("S0",)


class ArchiveRefused(Exception):
    """The archive copy cannot be written without following a link or rewriting an archive file (13.12)."""


def check_archive(root: Path, ledger_rel: str, gate: str, data: bytes) -> tuple:
    """``(archive repo_rel, "")``, or ``("", why it is refused)`` (13.12). An existing archive file must hold exactly
    *data*; it is never rewritten or deleted. No component of the path may be a symbolic link."""
    rel = archive_rel(ledger_rel, gate, sha256_bytes(data))
    links = symlink_components(root, rel)
    if links:
        return "", f"a component of {rel} is a symbolic link: {', '.join(links)}; nothing was written"
    path = root.joinpath(*rel.split("/"))
    if os.path.lexists(path):
        try:
            old = read_capped(path, MAX_JSON_BYTES)
        except OSError as exc:
            return "", f"the archive file {rel} cannot be read: {reason(exc)}; nothing was written"
        if old != data:
            return "", (f"the archive file {rel} exists with other bytes; an archive file is never rewritten "
                        "(13.12); nothing was written")
    return rel, ""


def write_archive(root: Path, rel: str, data: bytes) -> str:
    """Create the archive file exclusively (``O_EXCL``, no symbolic link followed); ``"unchanged"`` when it already
    holds these bytes (read again here). Creates the ``manifests/<gate>`` folders as plain directories. Raises
    ArchiveRefused, or OSError when the file system refuses."""
    path = root.joinpath(*rel.split("/"))
    parts = rel.split("/")
    for i in range(len(parts) - 3, len(parts) - 1):  # <ledger>/manifests and <ledger>/manifests/<gate>
        here = "/".join(parts[: i + 1])
        folder = root.joinpath(*parts[: i + 1])
        if os.path.islink(folder):
            raise ArchiveRefused(f"{here} is a symbolic link")
        if not os.path.lexists(folder):
            os.mkdir(folder, 0o755)
        elif not os.path.isdir(folder):
            raise ArchiveRefused(f"{here} is not a directory")
    if symlink_components(root, rel):
        raise ArchiveRefused("a component of the path is a symbolic link")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags, 0o644)
    except FileExistsError:
        if read_capped(path, MAX_JSON_BYTES) != data:
            raise ArchiveRefused("the archive file exists with other bytes") from None
        return "unchanged"
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
    except BaseException:
        os.unlink(path)
        raise
    return "wrote"


def main(argv=None) -> int:
    try:
        root, project, (gate,) = parse_args(sys.argv[1:] if argv is None else argv, PROG, ("gate",))
        if gate not in GATES:
            raise SurveyUsageError(f"{gate!r} is not a gate; the gates are {', '.join(GATES)}")
        study = load_study(project, root)
    except SurveyUsageError as exc:
        return usage_exit(exc)
    if study.spec is None or not study.ok:
        print_findings(study.findings)
        return refuse(f"{study.spec_rel} is malformed; run survey-validate")
    spec = study.spec
    if gate not in spec["signoffs"]["gates"]:
        return refuse(f"gate {gate} is not declared in {study.spec_rel}")
    ledger = check_ledger(study)
    if not ledger.ok:
        print_findings(ledger.findings)
        return refuse("the ledger folder is malformed")
    try:
        data = build_manifest(study, gate)
    except ManifestError as exc:
        return refuse(f"the manifest cannot be built: {reason(exc)}")
    rel = manifest_rel(ledger.rel, spec["id"], gate)
    path = root / rel
    state = "wrote"
    if os.path.lexists(path):
        if not os.path.isfile(path) or os.path.islink(path):
            return refuse(f"{rel} exists and is not a regular file")
        try:
            old = read_capped(path, MAX_JSON_BYTES) or b""
        except OSError as exc:
            return refuse(f"{rel} cannot be read: {reason(exc)}")
        problems = check_stored_manifest(old, gate, project, rel)
        if problems:
            print_findings(problems)
            return refuse(f"{rel} exists and is not a well-formed manifest of this gate; remove it first")
        if old == data:
            state = "unchanged"
    archived = ""
    if gate in ARCHIVED_GATES:
        archived, why = check_archive(root, ledger.rel, gate, data)
        if why:
            return refuse(why)
    # The archive copy before the request: a failure here leaves the old request as it was.
    arc_state = ""
    if archived:
        try:
            arc_state = write_archive(root, archived, data)
        except (ArchiveRefused, OSError) as exc:
            return refuse(f"the archive copy {archived} was not written: {reason(exc)}; the request is unchanged")
    if state == "wrote":
        # The folder was checked above; check again just before writing that no component became a link.
        links = symlink_components(root, rel.rsplit("/", 1)[0])
        if links:
            return refuse(f"a component of {rel} is a symbolic link: {', '.join(links)}")
        fd, tmp = tempfile.mkstemp(prefix=".survey-manifest-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            os.chmod(tmp, 0o644)
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
    digest = sha256_bytes(data)
    print(safe(f"{state}: {rel}"))
    if archived:
        print(safe(f"archive {arc_state}: {archived}"))
    print(f"manifest_sha256: {digest}")
    print(f"scope: {scope(gate, spec['id'])}")
    print(f"action: {action(gate, spec['id'], digest)}")
    print(f"mode: {spec['signoffs']['gates'][gate]['mode']}")
    print("The operator signs the action above with agentteams (an Ed25519 row in the ledger folder, 6.2), from a")
    print("trusted install outside every agent's write root. This tool signs nothing and writes no ledger row.")
    act = action(gate, spec["id"], digest)
    print("sign: save this spec as <spec.json> (fill in the approver, the date and the key id):")
    print("  " + safe(json.dumps({"action_reviewed": act, "author": "<approver on the ledger's list>", "date": "<YYYY-MM-DD>",
                             "evidence": "<what was reviewed>", "key_id": "<key_id of a key in the ledger folder>"},
                            sort_keys=True)))
    print(safe(f"sign: AGENTTEAMS_DECISION_ED25519_KEYFILE=<operator key file> agentteams --sign-decision "
               f"<spec.json> --output {ledger.rel}"))
    print("sign: without a terminal, run it again with --confirm-review-sha256 <the review digest it printed>.")
    print("sign: never pass --allow-checkout-signing (such a row does not clear a study gate) and never export")
    print("      AGENTTEAMS_DECISION_SIGNING_KEY (it makes every decisions log the process touches signing-active).")
    print(safe(f"verify: agentteams --check-clearance {scope(gate, spec['id'])} --clearance-file {rel} "
               f"--output {ledger.rel}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
