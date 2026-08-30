"""augment/backends/goose_adapter.py — a `BackendTransport` that drives the operator's agentteams→Goose
recipe harness as the OP6 model backend.

⚠ READ THIS BEFORE WIRING IT. This is SEAM 1 of `ReferenceBackendAdapter`
(`augment/backends/reference_adapter.py`): a `BackendTransport` whose `request(endpoint, prompt,
credential)` shells out to a **headless** `goose run` and returns the final assistant text. Compose it
exactly like any other transport — `ReferenceBackendAdapter(endpoint=<recipe>, transport=GooseBackendTransport(...))`
— so the manager's fail-closed pipeline is unchanged.

Why this file needs a louder warning than a plain HTTP transport
----------------------------------------------------------------
The `ModelBackend` seam is "prompt in → string out." **Goose is not a completion endpoint; it is a full
agentic harness** (the `developer` shell extension, MCP tools, multi-turn tool use, and its own LLM
egress). Putting Goose behind the seam therefore **inverts the usual OP6 assumption**: the manager
mediates only the prompt and the returned string, while Goose's shell / tool / network activity happens
*underneath* the seam where the manager cannot see it. Consequences the operator must accept:

* **OP4 and OP1 become load-bearing for OP6, not optional.** Goose MUST run inside the per-tenant OS
  sandbox OP4 provisions (bwrap + netns + cgroup) with OP1's proxy as its *sole* egress. This transport
  only *constructs the command and the environment*; it does not itself confine anything. The real
  confinement is the OS boundary OP4/OP1 wrap around the process — the honest boundary, per
  `docs/residuals-register.md` R2 and the `GOOSE_SANDBOX`/sandbox-profile residual.
* **Strip the harness for a backend role.** A backend should not be able to shell out or reach
  arbitrary MCP servers. Pass a recipe with no `developer`/MCP extensions; `sandbox=True` also sets
  `GOOSE_SANDBOX=1` as defence-in-depth (never the primary control).
* **This closes nothing.** T6 (exfiltration through the sanctioned model endpoint) and host-as-TCB stay
  ⛔ bounded, never closed, no matter which harness or model is wired here.

Credential handling (parity with `BrokeredBackend`)
---------------------------------------------------
For **local Ollama** there is **no credential** — the model is on loopback, so `credential` is `None`
and nothing is injected (this is also the smallest-egress choice). For a keyed provider (e.g. OpenRouter)
the broker resolves the key and passes it as the `credential` parameter of THIS call; the transport
writes it into the child's environment under `provider_key_env` for that one invocation and **never
assigns it to `self`** — there is no credential slot (see `__slots__`), mirroring the reflection-honesty
note in `serve/secrets.py`. Keeping the key off this object is cooperative-safe only; true address-space
exclusion (W8) is OP4's per-tenant confinement, operator-OOB.

Fail-closed
-----------
A non-zero `goose` exit, a timeout, or a missing binary raises `GooseBackendError`. The transport lets it
propagate so `ReferenceBackendAdapter` (and the `CapabilityManager` above it) fail closed to
`backend-unavailable` — the transport never fabricates a completion.
"""
from __future__ import annotations

import os
import subprocess
from typing import Mapping, Optional, Protocol, Sequence, runtime_checkable


class GooseBackendError(RuntimeError):
    """Raised when the headless `goose run` fails (non-zero exit, timeout, or the binary is absent).

    Propagated on purpose: the `CapabilityManager` calls the backend inside a fail-closed `try`, so this
    surfaces to the agent as `backend-unavailable` — never a fabricated answer, never a crash.
    """


@runtime_checkable
class GooseRunner(Protocol):
    """The pluggable process seam (so this file has no hard dependency on a real `goose` at test time).

    Production uses :func:`subprocess_runner`; tests inject a fake. Returns ``(returncode, stdout,
    stderr)``. It MUST raise `GooseBackendError` on timeout or a missing binary rather than returning a
    success-shaped tuple, so the fail-closed contract holds.
    """

    def __call__(self, cmd: Sequence[str], env: Mapping[str, str], timeout: float) -> tuple[int, str, str]: ...


def subprocess_runner(cmd: Sequence[str], env: Mapping[str, str], timeout: float) -> tuple[int, str, str]:
    """Default `GooseRunner`: run `goose` as a child, capturing text stdout/stderr. Timeout / a missing
    binary become `GooseBackendError` (fail-closed), never a blank success."""
    try:
        proc = subprocess.run(
            list(cmd), env=dict(env), timeout=timeout,
            capture_output=True, text=True, check=False,
        )
    except FileNotFoundError as exc:  # goose binary not on PATH
        raise GooseBackendError(f"goose binary not found: {cmd[0]!r}") from exc
    except subprocess.TimeoutExpired as exc:
        raise GooseBackendError(f"goose run timed out after {timeout}s") from exc
    return proc.returncode, proc.stdout, proc.stderr


class GooseBackendTransport:
    """A `BackendTransport` (SEAM 1) that answers a prompt by running the operator's Goose recipe harness
    headlessly. Compose it into `ReferenceBackendAdapter(endpoint=<recipe>, transport=this)`.

    Holds NO credential slot by design. `endpoint` (from the adapter) is the recipe to run; it falls back
    to the configured `recipe`. When neither is set, Goose runs with just its `-t <prompt>` instruction
    (its config's provider/model — e.g. ollama/qwen3:8b).
    """

    # No credential field BY DESIGN — a provider key must never be retainable on this object.
    __slots__ = ("_goose_bin", "_recipe", "_timeout", "_provider_key_env", "_sandbox",
                 "_max_turns", "_no_profile", "_runner", "_base_env")

    def __init__(
        self,
        *,
        goose_bin: str = "goose",
        recipe: Optional[str] = None,
        timeout: float = 180.0,
        provider_key_env: Optional[str] = None,
        sandbox: bool = True,
        max_turns: Optional[int] = 3,
        no_profile: bool = True,
        base_env: Optional[Mapping[str, str]] = None,
        runner: GooseRunner = subprocess_runner,
    ) -> None:
        self._goose_bin = goose_bin
        self._recipe = recipe
        self._timeout = timeout
        # env var name Goose reads its provider key from (e.g. "OPENROUTER_API_KEY"); None for local Ollama.
        self._provider_key_env = provider_key_env
        self._sandbox = sandbox
        # Bounded agentic loop (agentteams runtime-pattern-guide best practice): hard upper bound on
        # tool-call turns so a headless run is finite. Default 3; None leaves it to Goose's default.
        self._max_turns = max_turns
        # Suppress the global developer/summon tool loop (agentteams best practice): loads ONLY the
        # recipe's extensions (none if no recipe), so GOOSE_MODE=auto cannot spin an open-ended tool loop.
        self._no_profile = no_profile
        self._runner = runner
        # a frozen base environment (defaults to the current process env at construction); the per-call
        # credential is layered on top of a COPY of this — never mutated into it.
        self._base_env = dict(base_env) if base_env is not None else dict(os.environ)

    def request(self, endpoint: Optional[str], prompt: str, credential: Optional[str]) -> str:
        """Run `goose run -t <prompt> --quiet --no-session [--recipe <recipe>]` and return its stdout.

        `credential`, if present, is written into the child env under `provider_key_env` for THIS call
        only and is never stored on `self`. Any failure raises `GooseBackendError` (propagates → the
        manager fails closed)."""
        recipe = endpoint if endpoint is not None else self._recipe
        cmd = [self._goose_bin, "run", "-t", prompt, "--quiet", "--no-session"]
        if recipe is not None:
            cmd += ["--recipe", recipe]
        if self._max_turns is not None:
            cmd += ["--max-turns", str(self._max_turns)]
        if self._no_profile:
            cmd += ["--no-profile"]

        env = dict(self._base_env)  # a copy — the per-call secret never lands on shared/persistent state
        if self._sandbox:
            env["GOOSE_SANDBOX"] = "1"
        if credential is not None:
            if not self._provider_key_env:
                raise GooseBackendError(
                    "a credential was supplied but no provider_key_env is configured — refusing to "
                    "guess where Goose reads its key (fail-closed)."
                )
            env[self._provider_key_env] = credential  # local to this call's env only

        returncode, stdout, stderr = self._runner(cmd, env, self._timeout)
        if returncode != 0:
            # stderr is named, not the credential (which was never echoed into the command line).
            raise GooseBackendError(
                f"goose run exited {returncode}: {stderr.strip()[:500] or '(no stderr)'}"
            )
        text = stdout.strip()
        if not text:
            raise GooseBackendError("goose run produced empty output (fail-closed)")
        return text
