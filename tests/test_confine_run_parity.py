"""Drift guard — `serve/deploy/confine-run.sh` is the SINGLE SOURCE OF TRUTH that agentteams emits
VERBATIM (byte-for-byte) as repo-root `sandbox/confine-run.sh` (framework-neutral Linux OS-sandbox;
agentteams `frameworks/_linux_sandbox_emit.py`). This pins the launcher's sha256 so any change on
EITHER side that is not coordinated fails LOUDLY.

To change the launcher: edit it here, re-run agentteams emission, confirm the emitted bytes match, then
update `AGENTTEAMS_EMITTED_SHA256` below — coordinated with agentteams' emitter. Never edit one copy
alone. Agreed hash from the agentteams-83 handoff (2026-08-31); re-pinned after agentteams PR #2
(bb2ecea) genericized the launcher header — executable body byte-identical, header comments only.
Re-pinned again 2026-W36 after the macOS augmentation landed in agentteams (build_macos Tier-A/B/C +
the @security backslash SBPL-escape rejection): the emitted bytes now differ from the prior pin by
two lines (NETNS default + the backslash case). See
`.github/agents/references/cross-orchestrator-requests/2026-W36-agentteams-macos-sandbox-augmentation.RESPONSE.md`.
"""
import hashlib
import pathlib

CONFINE_RUN = pathlib.Path(__file__).resolve().parents[1] / "serve" / "deploy" / "confine-run.sh"

# The exact bytes agentteams emits to repo-root sandbox/confine-run.sh (verbatim). Changing the launcher
# means coordinating with agentteams frameworks/_linux_sandbox_emit.py and re-pinning this value.
AGENTTEAMS_EMITTED_SHA256 = "688a5cbc19fe6aae8e568f22b8b51f499910ddb0aef5576dc1f790509b65c95b"


def test_confine_run_matches_agentteams_emitted_bytes():
    digest = hashlib.sha256(CONFINE_RUN.read_bytes()).hexdigest()
    assert digest == AGENTTEAMS_EMITTED_SHA256, (
        f"confine-run.sh ({digest}) drifted from the agentteams-emitted single-source-of-truth "
        f"({AGENTTEAMS_EMITTED_SHA256}). Coordinate the change with agentteams "
        "frameworks/_linux_sandbox_emit.py and re-pin AGENTTEAMS_EMITTED_SHA256."
    )


def test_confine_run_is_executable_bash():
    assert CONFINE_RUN.read_bytes().startswith(b"#!/usr/bin/env bash"), (
        "the launcher must stay an executable bash script (shebang) — agentteams emits it as one."
    )
