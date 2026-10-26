"""augment/backends/augmented_goose_backend.py — the blessed backend for a MODEL-AUGMENTED agent.

baseAgent's augmented tier uses **Goose** (brief.json names "an agentic Goose harness" as the optional,
POLA-governed capability an agent MAY be endowed with). This factory constructs that backend so callers
don't hand-wire the transport every time.

READ THIS — what "baseAgent defaults to Goose" does and does NOT mean:

* It means: **when an agent is endowed with the model capability, the default backend behind it is
  Goose** (not Anthropic-direct, not a stub). This factory is that blessed default.
* It does NOT mean Goose is the base. Per brief.json, LLM/Goose access is an **optional à-la-carte
  capability, never the base class**; a plain agent runs native and fast with no LLM or confinement
  cost. So this is NOT re-exported as an ambient global default, and `augment/example.py` deliberately
  keeps `StubBackend` for the plain path. Do not wire this into a code path that plain agents traverse.

Two orthogonal choices (see `goose_adapter.py`):
  * `goose_infra` — the HARNESS: "blank" (simpler self-built, plain prompt) or "agentteams" (an
    agentteams-generated recipe bundle; you MUST pass `recipe`).
  * `confine` — the provider-agnostic OS sandbox: "auto" wraps `goose run` in `confine-run.sh`
    (Linux bwrap / macOS sandbox-exec / else fail-closed); "off" applies no OS boundary here.

Egress honesty (do not skip): the factory defaults `confine="auto"` with `confine_egress="host"` — the
filesystem / read / no-new-privs boundary is enforced, but **egress is NOT confined** in that mode. The
fully egress-confined posture is `confine_egress="proxy"`, which needs a root-applied netns
(`egress-netns-wiring.sh --apply`) and is **operator-OOB** — `proxy` fails closed until that exists, and
`deny` blocks the model outright. So `host` is the runnable default, and its incompleteness is stated,
never hidden. T6 and host-as-TCB stay bounded, never closed.
"""
from __future__ import annotations

import os
from typing import Mapping, Optional, Sequence

from augment.backends.goose_adapter import GooseBackendTransport, subprocess_runner, GooseRunner
from augment.backends.reference_adapter import ReferenceBackendAdapter


def augmented_goose_backend(
    *,
    goose_infra: str = "blank",
    recipe: Optional[str] = None,
    confine: str = "auto",
    confine_egress: str = "host",
    confine_scratch: Optional[str] = None,
    confine_wrapper: Optional[str] = None,
    confine_netns: str = "baseagent-egress",
    confine_env_allow: Sequence[str] = (),
    accept_open_egress: bool = False,
    provider_key_env: Optional[str] = None,
    timeout: float = 120.0,
    max_turns: Optional[int] = 3,
    base_env: Optional[Mapping[str, str]] = None,
    runner: GooseRunner = subprocess_runner,
) -> ReferenceBackendAdapter:
    """Build the Goose-backed `ReferenceBackendAdapter` for a model-augmented agent.

    Defaults follow the operator's Goose config (`~/.config/goose/config.yaml` — provider/model) because
    `base_env` defaults to the process environment; pass a minimal `base_env` to pin a provider (e.g.
    local Ollama on loopback for the smallest egress surface). `provider_key_env` names the env var Goose
    reads a keyed provider's secret from (e.g. "OPENROUTER_API_KEY"); leave None for keyless local Ollama.

    `confine="auto"` + `confine_egress="host"` gives an fs/read/NNP-confined run whose egress is NOT
    confined (see the module docstring); choose `confine_egress="proxy"` for the OOB egress-confined
    posture, or `confine="off"` to apply no OS boundary from this transport.
    """
    transport = GooseBackendTransport(
        goose_bin="goose",
        recipe=recipe,
        timeout=timeout,
        provider_key_env=provider_key_env,
        sandbox=True,            # GOOSE_SANDBOX=1 defence-in-depth (never the primary control)
        max_turns=max_turns,
        no_profile=True,
        base_env=base_env if base_env is not None else dict(os.environ),
        runner=runner,
        goose_infra=goose_infra,
        confine=confine,
        confine_egress=confine_egress,
        confine_scratch=confine_scratch,
        confine_wrapper=confine_wrapper,
        confine_netns=confine_netns,
        confine_env_allow=confine_env_allow,
        accept_open_egress=accept_open_egress,
    )
    # endpoint carries the recipe for the agentteams harness; None for the blank harness.
    return ReferenceBackendAdapter(endpoint=recipe, transport=transport)
