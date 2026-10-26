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
import shutil
import subprocess
import re
import tempfile
from pathlib import Path
from typing import Callable, Mapping, Optional, Protocol, Sequence, runtime_checkable

# Default location of the provider-agnostic confinement launcher: agentteams' emission at sandbox/confine-run.sh, the
# one copy (serve/deploy/confine-run.sh only execs it). Resolved relative to this file (…/augment/backends/ -> root).
_DEFAULT_CONFINE_WRAPPER = str(Path(__file__).resolve().parents[2] / "sandbox" / "confine-run.sh")
# The launcher gives the guest a DEFAULT-DENY environment (PATH, HOME, USER, locale, TZ, TMPDIR, SHELL only). Goose's
# non-secret provider settings are forwarded by name when present, so the provider the caller chose is the one that
# answers (without them goose would silently fall back to ~/.config/goose/config.yaml).
_GOOSE_SETTINGS = ("GOOSE_PROVIDER", "GOOSE_MODEL", "OLLAMA_HOST")
_ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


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
                 "_max_turns", "_no_profile", "_runner", "_base_env",
                 "_goose_infra", "_confine", "_confine_wrapper", "_confine_scratch",
                 "_confine_egress", "_confine_netns", "_confine_env_allow", "_accept_open_egress")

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
        # -- TWO ORTHOGONAL AXES (operator directive 2026-08-31) --------------------------------------
        # (A) goose_infra = which HARNESS: "blank" (simpler self-built Goose infra, plain `-t prompt`,
        #     no emitted recipe) vs "agentteams" (an agentteams-GENERATED recipe bundle — pass it via
        #     `recipe`). This selects recipe infrastructure; it does NOT by itself confine anything.
        # (B) confine = the PROVIDER-AGNOSTIC OS sandbox, independent of the harness: "off" (no OS
        #     boundary from this transport — regression-safe DEFAULT) vs "auto" (wrap the command in
        #     serve/deploy/confine-run.sh, which OS-dispatches: Linux bwrap / macOS sandbox-exec / else
        #     FAIL CLOSED). The same launcher confines ANY provider; it does not *claim* enforcement —
        #     that is earned only by the on-target deny test (layerc-escape-tests.sh [5][6]).
        goose_infra: str = "blank",
        confine: str = "off",
        confine_wrapper: Optional[str] = None,
        confine_scratch: Optional[str] = None,
        confine_egress: str = "proxy",   # production posture: sole-proxy egress (root+applied netns, OOB)
        confine_netns: str = "baseagent-egress",
        # Confined mode only. Extra environment NAMES (not values) the guest may see, beyond the provider key (forwarded
        # only when a credential is present) and Goose's provider settings. Each must be a bare variable name.
        confine_env_allow: Sequence[str] = (),
        # Confined mode only. egress="host" with a forwarded provider key is the exfiltration shape (any host is
        # reachable while the key is in the guest), so it is refused unless the caller opts in explicitly.
        accept_open_egress: bool = False,
    ) -> None:
        if goose_infra not in ("blank", "agentteams"):
            raise ValueError(f"goose_infra must be 'blank' or 'agentteams' (got {goose_infra!r})")
        if confine not in ("off", "auto"):
            raise ValueError(f"confine must be 'off' or 'auto' (got {confine!r})")
        if confine_egress not in ("deny", "proxy", "host"):
            raise ValueError(f"confine_egress must be deny|proxy|host (got {confine_egress!r})")
        self._goose_infra = goose_infra
        self._confine = confine
        self._confine_wrapper = confine_wrapper or _DEFAULT_CONFINE_WRAPPER
        self._confine_scratch = confine_scratch
        self._confine_egress = confine_egress
        self._confine_netns = confine_netns
        bad = [n for n in confine_env_allow if not isinstance(n, str) or not _ENV_NAME.match(n)]
        if bad:
            raise ValueError(f"confine_env_allow takes bare environment variable names (got {bad!r})")
        if provider_key_env is not None and not _ENV_NAME.match(provider_key_env):
            raise ValueError(f"provider_key_env must be a bare environment variable name (got {provider_key_env!r})")
        self._confine_env_allow = tuple(confine_env_allow)
        self._accept_open_egress = bool(accept_open_egress)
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
        # HARNESS axis (orthogonal to confinement): "agentteams" REQUIRES an agentteams-generated recipe
        # (fail-closed if none) — that is what makes it the agentteams harness. "blank" is the simpler
        # self-built path: a recipe is OPTIONAL (plain `-t prompt`, or a hand-written recipe if supplied).
        if self._goose_infra == "agentteams" and recipe is None:
            raise GooseBackendError(
                "goose_infra='agentteams' requires an agentteams-generated recipe (none provided via "
                "endpoint or recipe=) — fail-closed. Use goose_infra='blank' for the simpler harness."
            )
        cmd = [self._goose_bin, "run", "-t", prompt, "--quiet", "--no-session"]
        if recipe is not None:
            cmd += ["--recipe", recipe]
        if self._max_turns is not None:
            cmd += ["--max-turns", str(self._max_turns)]
        if self._no_profile:
            cmd += ["--no-profile"]

        env = dict(self._base_env)  # a copy — the per-call secret never lands on shared/persistent state
        if self._sandbox:
            env["GOOSE_SANDBOX"] = "1"  # defence-in-depth in BOTH branches — never the primary control
        if credential is not None:
            if not self._provider_key_env:
                raise GooseBackendError(
                    "a credential was supplied but no provider_key_env is configured — refusing to "
                    "guess where Goose reads its key (fail-closed)."
                )
            env[self._provider_key_env] = credential  # local to this call's env only

        # confinement axis (orthogonal to the harness): wrap the command in the OS boundary when on.
        cleanup: Callable[[], None] = lambda: None
        if self._confine != "off":
            key_forwarded = bool(self._provider_key_env and env.get(self._provider_key_env))
            cmd, cleanup = self._confined_cmd(cmd, env, key_forwarded)
        try:
            returncode, stdout, stderr = self._runner(cmd, env, self._timeout)
        finally:
            cleanup()
        if returncode != 0:
            # stderr is named, not the credential (which was never echoed into the command line).
            raise GooseBackendError(
                f"goose run exited {returncode}: {stderr.strip()[:500] or '(no stderr)'}"
            )
        text = stdout.strip()
        if not text:
            raise GooseBackendError("goose run produced empty output (fail-closed)")
        return text

    def _confined_cmd(self, cmd: Sequence[str], env: Optional[Mapping[str, str]] = None,
                      key_forwarded: bool = False) -> tuple[list[str], Callable[[], None]]:
        """Wrap `cmd` in the provider-agnostic confinement launcher (serve/deploy/confine-run.sh).

        Returns the wrapped command and a cleanup callable (removes a per-call scratch dir if we created
        one). The launcher OS-dispatches (Linux bwrap / macOS sandbox-exec / else FAIL CLOSED), so this
        method is OS-neutral and fails closed only when the launcher itself is missing — the wrapper never
        runs a command unconfined while labeled confined. The XDG state/data/cache redirect below is
        Goose's per-provider profile (a read-only-root guest needs writable state); the generic launcher
        stays provider-agnostic. The model config stays readable from the real `~/.config/goose`.
        """
        wrapper = self._confine_wrapper
        if not wrapper or not os.path.exists(wrapper):
            raise GooseBackendError(f"confinement launcher not found: {wrapper!r} (fail-closed)")
        if key_forwarded and self._confine_egress == "host" and not self._accept_open_egress:
            raise GooseBackendError(
                "refusing a confined run with egress='host' while a provider key is forwarded: every host is "
                "reachable with the key in the guest. Use egress='proxy' (or 'deny'), or pass "
                "accept_open_egress=True to accept it (fail-closed).")

        created: Optional[str] = None
        scratch = self._confine_scratch
        if scratch is None:
            scratch = created = tempfile.mkdtemp(prefix="goose-confine-")
        xs = os.path.join(scratch, "xdg-state")
        xd = os.path.join(scratch, "xdg-data")
        xc = os.path.join(scratch, "xdg-cache")
        for d in (xs, xd, xc):
            os.makedirs(d, exist_ok=True)

        wrapped = [
            wrapper, "--scratch", scratch, "--egress", self._confine_egress,
            "--setenv", f"XDG_STATE_HOME={xs}",
            "--setenv", f"XDG_DATA_HOME={xd}",
            "--setenv", f"XDG_CACHE_HOME={xc}",
            # The launcher drops the inherited environment, so these are set explicitly in the guest.
            "--setenv", "GOOSE_DISABLE_KEYRING=1",   # the keyring is unreachable in the sandbox; the key comes in by env
        ]
        if self._sandbox:
            wrapped += ["--setenv", "GOOSE_SANDBOX=1"]
        # Names only: the launcher reads the values from this process's environment. The provider key goes in only when
        # a credential is present (a keyless provider such as local Ollama gets none). RESIDUAL: the launcher passes the
        # value on to bwrap (--setenv) or env -i on their command lines, so it is visible in `ps` to other users of the
        # host: run confined, keyed agents on a single-tenant host.
        env = env or {}
        allow = [n for n in _GOOSE_SETTINGS if env.get(n)] + list(self._confine_env_allow)
        if key_forwarded:
            allow.append(self._provider_key_env)
        for n in dict.fromkeys(allow):
            wrapped += ["--env-allow", n]
        # Goose stores secrets in plain text here when the keyring is off: keep the file out of the guest's view.
        secrets = os.path.expanduser("~/.config/goose/secrets.yaml")
        if os.path.exists(secrets):
            wrapped += ["--exclude", secrets]
        if self._confine_egress == "proxy":
            wrapped += ["--netns", self._confine_netns]
        wrapped += ["--", *cmd]

        def cleanup() -> None:
            if created:
                shutil.rmtree(created, ignore_errors=True)

        return wrapped, cleanup
