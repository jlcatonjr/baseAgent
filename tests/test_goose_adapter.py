"""Acceptance gates for the Goose backend transport (augment/backends/goose_adapter.py).

Proves the transport (a) drives a headless `goose run` and returns its text through the existing
`ReferenceBackendAdapter` SEAM 1, (b) fails CLOSED on a non-zero exit / empty output / timeout, (c)
injects a provider credential into the child env for the call only and never parks it on the object,
and (d) sets the confinement env marker. No real `goose` binary is invoked — the process seam is faked.

Nothing here confines Goose (that is OP4/OP1, OS-level) or claims T6 / host-as-TCB is anything but
bounded, never closed.
"""
import pytest

from augment.backends.goose_adapter import (
    GooseBackendError,
    GooseBackendTransport,
    subprocess_runner,
)
from augment.backends.reference_adapter import ReferenceBackendAdapter

# built at runtime — never a committed credential-shaped literal
FAKE_KEY = "or-key-" + "5" * 16


class FakeRunner:
    """Records the command + env it was called with and returns a scripted (rc, stdout, stderr)."""

    def __init__(self, rc=0, stdout="the answer", stderr=""):
        self.rc, self.stdout, self.stderr = rc, stdout, stderr
        self.calls = []

    def __call__(self, cmd, env, timeout):
        self.calls.append((list(cmd), dict(env), timeout))
        return self.rc, self.stdout, self.stderr


# -- happy path: transport answers through the adapter ---------------------------------------------

def test_transport_answers_via_reference_adapter():
    runner = FakeRunner(stdout="baseAgent Goose backend online.")
    tx = GooseBackendTransport(runner=runner, base_env={})
    adapter = ReferenceBackendAdapter(endpoint="recipes/backend.yaml", transport=tx)
    assert adapter.answer("hi") == "baseAgent Goose backend online."
    cmd = runner.calls[0][0]
    assert cmd[:5] == ["goose", "run", "-t", "hi", "--quiet"]
    assert "--no-session" in cmd
    # endpoint from the adapter becomes the recipe
    assert cmd[cmd.index("--recipe") + 1] == "recipes/backend.yaml"


def test_sandbox_env_marker_set_by_default():
    runner = FakeRunner()
    GooseBackendTransport(runner=runner, base_env={}).request(None, "q", None)
    assert runner.calls[0][1].get("GOOSE_SANDBOX") == "1"


# -- fail-closed ------------------------------------------------------------------------------------

def test_nonzero_exit_raises():
    tx = GooseBackendTransport(runner=FakeRunner(rc=1, stderr="provider unreachable"), base_env={})
    with pytest.raises(GooseBackendError):
        tx.request(None, "q", None)


def test_empty_output_raises():
    tx = GooseBackendTransport(runner=FakeRunner(stdout="   "), base_env={})
    with pytest.raises(GooseBackendError):
        tx.request(None, "q", None)


def test_missing_binary_fails_closed():
    tx = GooseBackendTransport(goose_bin="definitely-not-a-real-binary-xyz", base_env={},
                               runner=subprocess_runner)
    with pytest.raises(GooseBackendError):
        tx.request(None, "q", None)


def test_backend_unavailable_surfaces_through_manager():
    from augment.manager import AskError, CapabilityManager  # noqa: F401 - imported for the seam contract
    adapter = ReferenceBackendAdapter(endpoint=None,
                                      transport=GooseBackendTransport(runner=FakeRunner(rc=2), base_env={}))
    # the adapter answer() must raise (so the manager's fail-closed try returns backend-unavailable)
    with pytest.raises(GooseBackendError):
        adapter.answer("q")


# -- credential is per-call and never stored -------------------------------------------------------

def test_credential_injected_into_child_env_only():
    runner = FakeRunner()
    tx = GooseBackendTransport(runner=runner, base_env={}, provider_key_env="OPENROUTER_API_KEY")
    tx.request(None, "q", FAKE_KEY)
    # the key reached the child env for this call...
    assert runner.calls[0][1]["OPENROUTER_API_KEY"] == FAKE_KEY
    # ...but the credential VALUE is NOT retained on the transport. `_provider_key_env` holds the env
    # var NAME (config, e.g. "OPENROUTER_API_KEY"), never the secret; there is no credential slot and
    # the object cannot grow an ad-hoc attribute to park one.
    assert "credential" not in GooseBackendTransport.__slots__
    assert not any("cred" in s.lower() for s in GooseBackendTransport.__slots__)
    assert not hasattr(tx, "__dict__")
    assert FAKE_KEY not in [getattr(tx, s, None) for s in GooseBackendTransport.__slots__]


def test_credential_without_env_name_refuses():
    tx = GooseBackendTransport(runner=FakeRunner(), base_env={}, provider_key_env=None)
    with pytest.raises(GooseBackendError):
        tx.request(None, "q", FAKE_KEY)  # refuses to guess where the key goes


def test_local_ollama_needs_no_credential():
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={})  # no provider_key_env
    assert tx.request(None, "q", None) == "ok"  # None credential path: nothing injected
    assert "OPENROUTER_API_KEY" not in runner.calls[0][1]


def test_max_turns_and_no_profile_in_command():
    """The --max-turns and --no-profile flags (agentteams runtime-pattern-guide best practice)
    appear in the command by default."""
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={})
    tx.request(None, "q", None)
    cmd = runner.calls[0][0]
    assert "--max-turns" in cmd
    assert cmd[cmd.index("--max-turns") + 1] == "3"
    assert "--no-profile" in cmd


def test_max_turns_and_no_profile_can_be_disabled():
    """An operator can opt out of both flags (e.g. for interactive debugging)."""
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={}, max_turns=None, no_profile=False)
    tx.request(None, "q", None)
    cmd = runner.calls[0][0]
    assert "--max-turns" not in cmd
    assert "--no-profile" not in cmd


# -- TWO ORTHOGONAL AXES: harness (goose_infra) and confinement (confine) --------------------------

def test_defaults_blank_harness_no_confinement():
    """DEFAULTS (blank harness, confine off) are byte-for-byte today's behavior: command starts with the
    goose binary and is NOT wrapped by the confinement launcher (regression-safe)."""
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={})
    tx.request(None, "q", None)
    cmd = runner.calls[0][0]
    assert cmd[0] == "goose"
    assert not any("confine-run.sh" in part for part in cmd)


def test_invalid_goose_infra_rejected():
    with pytest.raises(ValueError):
        GooseBackendTransport(runner=FakeRunner(), base_env={}, goose_infra="whatever")


def test_invalid_confine_rejected():
    with pytest.raises(ValueError):
        GooseBackendTransport(runner=FakeRunner(), base_env={}, confine="sorta")


def test_invalid_confine_egress_rejected():
    with pytest.raises(ValueError):
        GooseBackendTransport(runner=FakeRunner(), base_env={}, confine_egress="wide-open")


# -- HARNESS axis (goose_infra) is REAL, independent of confinement --------------------------------

def test_agentteams_harness_requires_recipe():
    """'agentteams' harness fails closed with no recipe (it needs an agentteams-generated bundle)."""
    tx = GooseBackendTransport(runner=FakeRunner(stdout="ok"), base_env={}, goose_infra="agentteams")
    with pytest.raises(GooseBackendError):
        tx.request(None, "q", None)  # no endpoint, no recipe


def test_agentteams_harness_uses_recipe():
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={}, goose_infra="agentteams",
                               recipe="recipes/backend.yaml")
    tx.request(None, "q", None)
    cmd = runner.calls[0][0]
    assert cmd[cmd.index("--recipe") + 1] == "recipes/backend.yaml"


def test_blank_harness_recipe_optional():
    """The blank harness makes a recipe OPTIONAL: none -> plain prompt; supplied -> passed through."""
    r1 = FakeRunner(stdout="ok")
    GooseBackendTransport(runner=r1, base_env={}, goose_infra="blank").request(None, "q", None)
    assert "--recipe" not in r1.calls[0][0]                       # none -> plain
    r2 = FakeRunner(stdout="ok")
    GooseBackendTransport(runner=r2, base_env={}, goose_infra="blank",
                          recipe="hand.yaml").request(None, "q", None)
    assert r2.calls[0][0][r2.calls[0][0].index("--recipe") + 1] == "hand.yaml"  # supplied -> used


# -- CONFINEMENT axis (confine) is REAL, independent of harness, OS-neutral (launcher dispatches) ---

def test_confine_auto_wraps_command_any_harness(tmp_path):
    """confine='auto' wraps `goose run …` inside confine-run.sh with a writable scratch, egress mode, and
    XDG redirects — regardless of harness. The goose command survives after the `--` separator."""
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={}, confine="auto",
                               confine_scratch=str(tmp_path), confine_egress="deny")
    tx.request(None, "q", None)
    cmd = runner.calls[0][0]
    assert cmd[0].endswith("confine-run.sh")
    assert cmd[cmd.index("--scratch") + 1] == str(tmp_path)
    assert cmd[cmd.index("--egress") + 1] == "deny"
    assert any(a.startswith("XDG_STATE_HOME=") for a in cmd)
    sep = cmd.index("--")
    assert cmd[sep + 1] == "goose" and cmd[sep + 2] == "run"
    assert runner.calls[0][1].get("GOOSE_SANDBOX") == "1"  # defence-in-depth on the confined path


def test_confine_default_egress_is_proxy(tmp_path):
    """Production posture: the confined path defaults to sole-proxy egress and names the netns."""
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={}, confine="auto",
                               confine_scratch=str(tmp_path))
    tx.request(None, "q", None)
    cmd = runner.calls[0][0]
    assert cmd[cmd.index("--egress") + 1] == "proxy"
    assert "--netns" in cmd


def test_confine_off_never_wraps():
    """confine='off' (the default) applies no OS boundary from the transport, on any platform."""
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={}, confine="off")
    assert tx.request(None, "q", None) == "ok"
    assert runner.calls[0][0][0] == "goose"


def test_confine_missing_launcher_fails_closed(tmp_path):
    tx = GooseBackendTransport(runner=FakeRunner(), base_env={}, confine="auto",
                               confine_wrapper=str(tmp_path / "nope.sh"), confine_scratch=str(tmp_path))
    with pytest.raises(GooseBackendError):
        tx.request(None, "q", None)


def test_axes_are_orthogonal(tmp_path):
    """agentteams harness + confinement compose; the wrapped command still carries --recipe."""
    runner = FakeRunner(stdout="ok")
    tx = GooseBackendTransport(runner=runner, base_env={}, goose_infra="agentteams",
                               recipe="r.yaml", confine="auto", confine_scratch=str(tmp_path),
                               confine_egress="host")
    tx.request(None, "q", None)
    cmd = runner.calls[0][0]
    assert cmd[0].endswith("confine-run.sh")
    assert "--recipe" in cmd and cmd[cmd.index("--recipe") + 1] == "r.yaml"


# -- the blessed augmented-Goose backend factory ---------------------------------------------------

def test_augmented_goose_backend_builds_goose_adapter():
    from augment.backends.augmented_goose_backend import augmented_goose_backend
    from augment.backends.reference_adapter import ReferenceBackendAdapter
    backend = augmented_goose_backend(runner=FakeRunner(stdout="ok"), base_env={})
    assert isinstance(backend, ReferenceBackendAdapter)
    assert isinstance(backend._transport, GooseBackendTransport)
    # blessed defaults: confine on (auto), egress honestly 'host', blank harness
    assert backend._transport._confine == "auto"
    assert backend._transport._confine_egress == "host"
    assert backend._transport._goose_infra == "blank"


def test_augmented_goose_backend_answers(tmp_path):
    """The factory's adapter answers through the confined path (fake runner captures the wrapped cmd)."""
    from augment.backends.augmented_goose_backend import augmented_goose_backend
    runner = FakeRunner(stdout="hello")
    backend = augmented_goose_backend(runner=runner, base_env={}, confine_scratch=str(tmp_path),
                                      confine_egress="host")
    assert backend.answer("q") == "hello"
    assert runner.calls[0][0][0].endswith("confine-run.sh")
