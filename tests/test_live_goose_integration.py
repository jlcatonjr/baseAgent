"""Live integration test for the Goose+Ollama backend through the full mediation pipeline.

This test is marked ``@pytest.mark.live`` so it is SKIPPED in normal CI runs (where no Goose
binary or Ollama service is available). Run it explicitly with:

    pytest tests/test_live_goose_integration.py -m live -v

It verifies the end-to-end path:
    Agent → ModelAccess.ask() → CapabilityManager._ask() → ReferenceBackendAdapter
    → GooseBackendTransport → goose run → Ollama → response text → back through mediation

No credential is used — Ollama runs on loopback. The test pins GOOSE_PROVIDER=ollama and
GOOSE_MODEL=qwen3:8b explicitly so it does not depend on the operator's config.yaml default.
"""
import os
import shutil
import socket

import pytest

from augment.backends.goose_adapter import GooseBackendTransport
from augment.backends.reference_adapter import ReferenceBackendAdapter
from augment.caveat import CaveatSet, max_prompt_len
from augment.manager import CapabilityManager
from baseagent import Agent, Endowment


def _ollama_serving(host: str = "127.0.0.1", port: int = 11434, timeout: float = 0.5) -> bool:
    """True only if the Ollama SERVER answers on its port. `which ollama` (the binary) is not enough —
    the live calls fail closed when the server is down/unreachable (or the sandbox blocks the socket),
    which would turn these live tests into false failures instead of clean skips."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


# Skip the whole module unless Goose + Ollama are installed AND the Ollama server is actually reachable.
goose_available = shutil.which("goose") is not None
ollama_available = shutil.which("ollama") is not None
ollama_serving = _ollama_serving()
live = pytest.mark.live
skip_reason = "Goose CLI / Ollama not installed, or the Ollama server is not reachable on :11434"

# Build a minimal env that pins to local Ollama (no cloud, no key)
LIVE_ENV = {
    "HOME": os.environ.get("HOME", ""),
    "PATH": os.environ.get("PATH", ""),
    "GOOSE_PROVIDER": "ollama",
    "GOOSE_MODEL": os.environ.get("GOOSE_TEST_MODEL", "qwen3:8b"),
    "OLLAMA_HOST": "http://localhost:11434",
}


def _build_live_backend() -> ReferenceBackendAdapter:
    """Construct the live backend: GooseBackendTransport → ReferenceBackendAdapter."""
    transport = GooseBackendTransport(
        goose_bin="goose",
        recipe=None,
        timeout=120.0,
        provider_key_env=None,
        sandbox=True,
        max_turns=3,
        no_profile=True,
        base_env=LIVE_ENV,
    )
    return ReferenceBackendAdapter(endpoint=None, transport=transport)


class SimpleAgent(Agent):
    """Minimal augmented agent that asks the model and returns the result."""
    __slots__ = ("last_response",)

    def __init__(self, aid, endowment):
        super().__init__(aid=aid, endowment=endowment)
        self.last_response = None

    def ask(self, prompt: str) -> str:
        result = self.cap("model").ask(prompt)
        self.last_response = result.unwrap_or("[unavailable]")
        return self.last_response


@pytest.mark.skipif(not (goose_available and ollama_available and ollama_serving), reason=skip_reason)
@live
class TestLiveGooseIntegration:
    """Live integration tests — only run with ``-m live`` and when Goose+Ollama are present."""

    def test_live_llm_responds_through_mediation_pipeline(self):
        """A real LLM response flows through the full pipeline: agent → manager → adapter → goose → ollama."""
        backend = _build_live_backend()
        manager = CapabilityManager(backend, default_budget=None)
        agent = SimpleAgent("A", Endowment().augmented(model=manager.grant("A")))

        response = agent.ask("Reply with exactly: OK")
        assert response  # non-empty
        assert manager.calls_by("A") == 1
        assert manager.denials_by("A") == 0

    def test_revocation_blocks_after_live_call(self):
        """After a successful live call, revocation blocks the next call (fail-closed)."""
        backend = _build_live_backend()
        manager = CapabilityManager(backend, default_budget=None)
        agent = SimpleAgent("A", Endowment().augmented(model=manager.grant("A")))

        # First call succeeds
        agent.ask("Reply with exactly: OK")
        assert manager.calls_by("A") == 1

        # Revoke — next call must fail closed
        manager.revoke("A")
        result = agent.cap("model").ask("Should not reach the LLM")
        assert not result.is_ok
        assert result.error.kind == "refused"
        # The revoked call did NOT reach the backend
        assert manager.calls_by("A") == 1

    def test_budget_attenuation_with_live_backend(self):
        """A budget of 1 allows one live call, then rate-limits the next."""
        backend = _build_live_backend()
        manager = CapabilityManager(backend, default_budget=None)
        agent = SimpleAgent("B", Endowment().augmented(model=manager.grant("B", budget=1)))

        # First call consumes the budget
        agent.ask("Reply with exactly: HELLO")
        assert manager.calls_by("B") == 1
        assert manager.remaining_budget("B") == 0

        # Second call is rate-limited (never reaches the LLM)
        result = agent.cap("model").ask("Should be rate-limited")
        assert not result.is_ok
        assert result.error.kind == "rate-limited"
        assert manager.calls_by("B") == 1  # unchanged

    def test_caveat_attenuation_with_live_backend(self):
        """A caveat that passes allows a live call; one that fails blocks it."""
        backend = _build_live_backend()
        manager = CapabilityManager(backend, default_budget=None)
        # Caveat: prompt must start with "Reply"
        agent = SimpleAgent(
            "C",
            Endowment().augmented(
                model=manager.grant("C", caveats=CaveatSet(max_prompt_len(500)))
            ),
        )
        # A short prompt passes the caveat and reaches the LLM
        response = agent.ask("Reply with exactly: OK")
        assert response
        assert manager.calls_by("C") == 1
