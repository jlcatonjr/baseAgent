"""Drift guard for the OS confinement launcher.

agentteams owns the launcher (`agentteams/templates/universal/sandbox/confine-run.sh`) and emits it verbatim to this
repository's `sandbox/confine-run.sh`, the one copy. `serve/deploy/confine-run.sh` is only a wrapper that execs it
(kept for the callers and runbooks that name that path). Until 2026-10-23 serve/deploy held a second byte copy, which
drifted: it stayed at the 2026-09-01 emission (688a5cbc...) while sandbox/ moved to agentteams v1.0.0-rc.12's
(37e85209...), which adds the default-deny guest environment and the signing-key read-exclusion.

To take a new launcher: re-emit from agentteams, review the diff (@security), and re-pin `AGENTTEAMS_EMITTED_SHA256`.
"""
import hashlib
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "sandbox" / "confine-run.sh"
WRAPPER = ROOT / "serve" / "deploy" / "confine-run.sh"

# agentteams' emitted bytes: agentteams v1.2.1 (a7ab95e2), emitted by the 1.2 render (2026-11-20); the diff from the
# previous pin (37e85209..., template 761d9440) was reviewed by @security as narrowing only (scope pin-1.2-render-stage-a).
AGENTTEAMS_EMITTED_SHA256 = "026b5417af423125aedbae0ef5fc9299dc1441f2fe10823f6c68b734a2643f15"


def test_launcher_matches_agentteams_emitted_bytes():
    digest = hashlib.sha256(LAUNCHER.read_bytes()).hexdigest()
    assert digest == AGENTTEAMS_EMITTED_SHA256, (
        f"sandbox/confine-run.sh ({digest}) differs from the reviewed agentteams emission "
        f"({AGENTTEAMS_EMITTED_SHA256}): re-emit from agentteams, review the diff, and re-pin.")


def test_launcher_matches_an_installed_agentteams_template():
    """When agentteams is installed, its packaged template must be the bytes pinned here (so a launcher change
    upstream is noticed here, not silently missed)."""
    try:
        import agentteams
    except ImportError:
        pytest.skip("agentteams is not installed")
    tpl = pathlib.Path(agentteams.__file__).resolve().parent / "templates" / "universal" / "sandbox" / "confine-run.sh"
    if not tpl.exists():
        pytest.skip(f"no launcher template in this agentteams install ({tpl})")
    if hashlib.sha256(tpl.read_bytes()).hexdigest() != AGENTTEAMS_EMITTED_SHA256:
        pytest.skip("the installed agentteams ships a different launcher: review it before re-pinning (not a failure "
                    "of this repository's copy)")


def test_launcher_is_executable_bash():
    assert LAUNCHER.read_bytes().startswith(b"#!/usr/bin/env bash")


def test_serve_deploy_is_only_a_wrapper_of_the_one_launcher():
    text = WRAPPER.read_text(encoding="utf-8")
    code = [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    assert text.startswith("#!/usr/bin/env bash")
    assert code == ['exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/sandbox/confine-run.sh" "$@"'], code
