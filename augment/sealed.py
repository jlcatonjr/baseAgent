"""augment.sealed — the sealed-backend recipe (baseAgent 0.2, plan item T2-8; API request §2 row 3).

The documented entry points of the recipe a study follows to call a model reproducibly. The backends' internals
(`augment.backends.*`: the request seal, the snapshot layout, the uniformity rules) stay "not covered" (STABILITY.md);
only these names are public.

The recipe, in order:

1. **Freeze the model profile.** `freeze_profile(profile)` returns a deep, JSON-plain copy, and
   `profile_sha256(profile)` the SHA-256 of its canonical JSON. Record both with the study.
2. **Build the sealed backend.** `sealed_backend(profile, kind="chat")` builds `augment.backends.openrouter`'s
   `ChatBackend` (or `JevBackend` for `kind="jev"`) from the frozen profile and the frozen endpoint snapshot. It
   raises `ProfileMismatch` before any call if the profile, the request it would send and the pinned endpoint
   disagree. The backend's `params_digest` and `context_digest` are fixed at construction.
3. **Check the uniformity manifest** once at setup: `check_manifest(manifest, approved_policy_sha256=...)` returns
   `{"ok", "failures", "entries"}` (fail-closed; `ok` False on any failure).
4. **Assert each session** against its manifest entry: `assert_session(backend, manifest, model, condition,
   run_seed=...)` raises `UniformityError` when the backend's digests (or its bound run seed) differ.
5. **Mediate.** Hand the backend to ONE `augment.CapabilityManager`, its sole holder, and grant each LLM-augmented
   agent its own `ModelAccess` (`manager.grant(agent_id, budget=...)`). Agents never hold the backend. A plain agent
   gets nothing.

For tests, use `ScriptedBackend`: it answers from a script, makes no network call and needs no key.

Keys. This module reads no key and stores none. `sealed_backend(..., key=None)` leaves the key to the backend, which
resolves it at call time through its existing path (an explicit argument, or `OPENROUTER_API_KEY` in the environment);
a gateway loads it through `serve/secrets_providers.py`. A key never appears in a profile, a digest, `repr` or an
error message.

CI refusal (`@security`, gateway placement review, condition 7). When the environment marks a CI run (`CI` set to a
non-empty value other than "0"/"false"), `sealed_backend` refuses to build a backend on the default network transport
(`SealedBackendRefused`). An injected `transport` (a test double) is allowed.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Callable, Iterable, Optional, Union

from .backends import openrouter as _OR
from .backends import uniformity_manifest as _UM
from .backends.reply import Reply

ProfileMismatch = _OR.ProfileMismatch
UniformityError = _UM.UniformityError
#: The backend kinds `sealed_backend` can build: "chat" (`ChatBackend`) and "jev" (`JevBackend`).
KINDS = {"chat": _OR.ChatBackend, "jev": _OR.JevBackend}

__all__ = ["freeze_profile", "profile_sha256", "sealed_backend", "check_manifest", "assert_session",
           "ScriptedBackend", "SealedBackendRefused", "ProfileMismatch", "UniformityError", "KINDS", "is_ci_run"]


class SealedBackendRefused(RuntimeError):
    """`sealed_backend` refused to build a network backend (a CI run, or an unknown kind)."""


def is_ci_run() -> bool:
    """Whether the environment marks a CI run: `CI` set to a non-empty value other than "0", "false" or "no". A CI run
    never builds a network backend (`sealed_backend`, and the gateway in `serve/llm_gateway.py`)."""
    v = os.environ.get("CI", "")
    return bool(v) and v.strip().lower() not in ("0", "false", "no")


def freeze_profile(profile: dict) -> dict:
    """A deep, JSON-plain copy of `profile` (str keys; finite numbers, str, bool, None, list, dict). Raises
    `ProfileMismatch` when the profile is not a dict or not JSON-plain. Nothing stays shared with the caller."""
    if not isinstance(profile, dict):
        raise ProfileMismatch("the profile must be a dict")
    try:
        return json.loads(json.dumps(profile, allow_nan=False))
    except (TypeError, ValueError):
        raise ProfileMismatch("the profile must be JSON-plain (str, finite numbers, bool, None, list, dict)") from None


def profile_sha256(profile: dict) -> str:
    """The SHA-256 (hex) of the frozen profile's canonical JSON (sorted keys, compact separators)."""
    return hashlib.sha256(_OR.canonical_json(freeze_profile(profile))).hexdigest()


def sealed_backend(profile: dict, *, kind: str = "chat", key: Optional[str] = None,
                   transport: Optional[Callable] = None, endpoint_snapshot: Optional[dict] = None,
                   timeout: float = 60.0):
    """The sealed backend for the frozen `profile` (`kind` "chat" or "jev"). `transport` replaces the network
    transport (tests); `endpoint_snapshot` replaces the frozen snapshot shipped in `augment/backends/snapshots/`.
    Raises `ProfileMismatch` (a profile the snapshot does not support) or `SealedBackendRefused`."""
    cls = KINDS.get(kind)
    if cls is None:
        raise SealedBackendRefused(f"unknown backend kind {kind!r}; known: {sorted(KINDS)}")
    if transport is None and is_ci_run():
        raise SealedBackendRefused("a CI run never builds a network backend (gateway review, condition 7); "
                                   "inject a transport or use ScriptedBackend")
    return cls.from_profile(freeze_profile(profile), key=key, transport=transport,
                            endpoint_snapshot=endpoint_snapshot, timeout=timeout)


def check_manifest(manifest, *, approved_policy_sha256: Optional[str] = None, snapshots_dir=None,
                   allow_unpinned_policy: bool = False, evidence_root=None) -> dict:
    """The uniformity manifest's verdict `{"ok": bool, "failures": [str], "entries": int}` (a dict or a path). Every
    backend is rebuilt offline from its profile and snapshot and must reproduce the recorded digests. Never raises
    for a bad manifest: an unreadable one is `ok` False."""
    kw = {"approved_policy_sha256": approved_policy_sha256, "allow_unpinned_policy": allow_unpinned_policy}
    if snapshots_dir is not None:
        kw["snapshots_dir"] = snapshots_dir
    if evidence_root is not None:
        kw["evidence_root"] = evidence_root
    return _UM.check_manifest(manifest, **kw)


def assert_session(backend, manifest, model: str, condition: str, *, run_seed=None) -> dict:
    """Raise `UniformityError` unless `backend`'s digests equal the manifest entry for (model, condition) and, with
    `run_seed`, it is bound to that run seed. Returns the digests."""
    return _UM.assert_session(backend, manifest, model, condition, run_seed=run_seed)


class ScriptedBackend:
    """A `ModelBackend` for tests: answers from a script, with no network and no key.

    `script` is either an iterable of replies (each a str, used in order; an `Exception` instance in it is raised for
    that call) or a callable `prompt -> str`. When the iterable is exhausted the backend raises `RuntimeError`, which
    the `CapabilityManager` turns into a `backend-unavailable` Ask error (fail-closed). `prompts` records every prompt
    received. `params_digest` and `context_digest` are optional fixed strings, so `assert_session` can be exercised.
    `meta`, when given, is attached to each reply as `Reply.meta` (a fresh copy per call).
    """

    def __init__(self, script: Union[Iterable, Callable[[str], str]], *, params_digest: Optional[str] = None,
                 context_digest: Optional[str] = None, meta: Optional[dict] = None) -> None:
        self._fn = script if callable(script) else None
        self._it = None if callable(script) else iter(list(script))
        self.params_digest = params_digest
        self.context_digest = context_digest
        self.run_seed = None
        self._meta = None if meta is None else freeze_profile(meta)
        self.prompts: list[str] = []

    def __repr__(self) -> str:
        return f"ScriptedBackend(calls={len(self.prompts)})"

    def bind_run(self, run_seed) -> None:
        """Bind the backend to `run_seed`, which `assert_session(..., run_seed=)` checks."""
        self.run_seed = run_seed

    def answer(self, prompt: str, *, sampling: object = None) -> str:
        """The next scripted reply to `prompt` (or the callable's result), with `prompt` recorded in `prompts`. An
        `Exception` in the script is raised; an exhausted script raises `RuntimeError`; `meta`, when set, is attached
        as `Reply.meta`. `sampling` is ignored."""
        self.prompts.append(prompt)
        if self._fn is not None:
            out = self._fn(prompt)
        else:
            try:
                out = next(self._it)
            except StopIteration:
                raise RuntimeError("ScriptedBackend: the script is exhausted") from None
        if isinstance(out, BaseException):
            raise out
        out = str(out)
        return out if self._meta is None else Reply(out, json.loads(json.dumps(self._meta)))
