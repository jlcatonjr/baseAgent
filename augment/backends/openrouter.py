"""augment.backends.openrouter — the canonical harness model access for OpenRouter (A12 items 1–5).

Two `ModelBackend`s, each built from a FROZEN model profile and checked against a frozen snapshot of the
pinned endpoint before any call:

  * `ChatBackend`  — `POST /api/v1/chat/completions`, the upstream provider pinned with fallbacks off
                     (`provider: {order: [<slug>], allow_fallbacks: false, require_parameters: true}`), the
                     served provider learned from `openrouter_metadata` (header `X-OpenRouter-Metadata: enabled`).
  * `JevBackend`   — `POST /api/alpha/decisions` for the decisions-only model (Jev): the whole prompt is the
                     `state`, the fixed instruction sentence comes from the profile, the criteria are the
                     prompt's `N: description` option lines. The reply text is the returned choice key.

Both return a `Reply` (a `str` subclass, `augment/backends/reply.py`) whose `.meta` is information ABOUT the
call — tokens, cost, request size, the served provider and model version, and for Jev the returned
distribution. `CapabilityManager._ask` unwraps it into `Ask.value` (plain str) + `Ask.meta` (a fresh, validated
JSON-plain dict). In the harness the backend object is handed only to a `CapabilityManager`, which is then its
sole holder (agents hold `ModelAccess` handles, never the backend); in Python that is discipline, not a runtime
boundary (see `augment/manager.py`). `meta` confers no authority. Latency is NOT in `meta`: callers record it
themselves, and a wall-clock value in `meta` would perturb a recorded trace hash.

Key handling (@security): the key is an explicit argument or `OPENROUTER_API_KEY` from the environment,
resolved when a call is made. It never appears in `repr`, in `meta`, in `effective_settings()`, or in an
exception message (every error text is scrubbed); a response string field that echoes it (e.g. the `id` copied
to `meta['generation_id']`) is replaced by "***". The default transport passes it to curl through a config on
stdin (never argv), the same discipline as `experiments/battery/run_inloop.py`.

Accounting fields are OMITTED from `meta` when the API does not report them (never `None`): the experiment's
cost reader does `float(meta['cost'])` whenever the key is present, and falls back to the reported tokens and
then to its reservation — omission is what makes that fallback work. A field the API reports with an INVALID
value (a non-integer or negative token count, a non-numeric, negative or non-finite cost) is omitted the same way
AND named in `meta['usage_invalid']` (a sorted list of `meta` field names), so a caller can tell an invalid report
from a missing one; the key appears only when something is invalid. A Jev reply whose choice or distribution does
not match the criteria sent is surfaced as `meta['reply_invalid']` with an EMPTY reply text — the returned value
never enters `meta`, the reply or an error message (K3, red-team rounds 6–7). A chat reply's `finish_reason` and
`native_finish_reason` (strings from `choices[0]`) are omitted the same way when unreported; its boolean
`reasoning_present` (fail-closed: any non-empty reasoning field of any type, or a `<think` tag or reasoning
content part in the reply) is ALWAYS written (v3).

Parameter uniformity (K1 X1–X3): the profile and the endpoint snapshot are held as deep JSON copies and every
accessor hands out fresh copies. Two digests are fixed at construction and carried by `effective_settings()` and by
EVERY `Reply.meta`: `params_digest` — sha256 of the canonical JSON (`canonical_json`) of {url, the request body
with each prompt-derived value replaced by a fixed placeholder (each `messages[i].content`; for Jev `state` and
`criteria`) so the message roles, count and every other key are sealed, the allowlisted headers} — which
changes only when what is sent changes; and `context_digest` — sha256 of {the snapshot's canonical sha256, the
pinned endpoint tag(s), their quantization, this module's sha256} — which changes when the code or the frozen
endpoint does. The canonical settings BYTES (not only their hash) are frozen at construction, and before every
transport call the body actually built, the URL and the headers actually used are re-canonicalized and compared
with them: any difference raises `ProfileMismatch` and the transport is never touched. Headers pass an explicit
allowlist (`ALLOWED_HEADERS`); `_post` refuses to send any other, so an `Authorization` header can never enter a
request built here, a digest or `effective_settings()` (the key rides only the transport's own channel). In
Python the seal is discipline against accident and drift, not unforgeability against code in the same process.

Sampling keys and the seed (K6-D3c, R15): a chat profile may also set `top_p`, `frequency_penalty`,
`presence_penalty`, `top_k`, `min_p` (each sent only when not None, and refused unless the pinned endpoint lists it
in `supported_parameters`) and `seed_policy: {"rule": "call-identity-v1"}` (or `"call-identity-v1-int31"`, the same
hash with the top bit cleared, for providers whose seed is a signed int32). With a seed_policy every call sends
`seed = call_seed(run_seed, agent_id, period, call_number, rule=<the rule>)`: the run seed is bound once with
`bind_run(run_seed)` (recorded in `effective_settings()`, not in `params_digest`) and the call identity with the context-local (per
thread and per asyncio task) context manager `call_identity(agent_id, period, call_number)`. The seal covers the
RULE, never the per-call value; before the transport the sent seed is recomputed from the bound identity, and a
mismatch — or no bound identity — refuses the call. `Reply.meta` then also carries `seed` and `call_identity`; without a seed_policy it is unchanged.

The battery's `experiments/battery/run_inloop.py` backends stay frozen for battery reproducibility; this
module is the harness's canonical path.
"""
from __future__ import annotations

import contextvars
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
from contextlib import contextmanager
from typing import Callable, Optional

from augment.backends.reply import Reply  # re-exported: the metadata-carrying reply type

__all__ = ["Reply", "ChatBackend", "JevBackend", "ProfileMismatch", "BackendError", "load_snapshot",
           "snapshot_data", "pinned_endpoint", "endpoint_prices", "endpoint_tariff", "endpoint_tier_floor",
           "served_provider", "scrub",
           "parse_options",
           "curl_transport", "canonical_json", "CHAT_URL", "DECISIONS_URL", "SNAPSHOT_DIR", "METADATA_HEADER",
           "ALLOWED_HEADERS", "SEED_RULES", "REASONING_EFFORTS", "call_seed"]

CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
DECISIONS_URL = "https://openrouter.ai/api/alpha/decisions"
SNAPSHOT_DIR = pathlib.Path(__file__).with_name("snapshots")
METADATA_HEADER = {"X-OpenRouter-Metadata": "enabled"}
ALLOWED_HEADERS = frozenset({"X-OpenRouter-Metadata"})   # the only non-secret headers a request may carry (K1 X3)

CHAT_PROFILE_KEYS = frozenset({"provider", "slug", "temperature", "max_tokens", "reasoning", "top_p",
                               "frequency_penalty", "presence_penalty", "top_k", "min_p", "seed_policy"})
# The sampling keys a chat profile may set, in serialization order, each with its endpoint parameter name and its
# accepted range (K1 X4/K6-D3c). Each is sent only when not None; a non-None key the pinned endpoint's
# `supported_parameters` lacks is refused at construction (`require_parameters` semantics).
SAMPLING_KEYS = ("temperature", "top_p", "frequency_penalty", "presence_penalty", "top_k", "min_p")
_SAMPLING_RANGE = {"temperature": (0, 2), "top_p": (0, 1), "frequency_penalty": (-2, 2),
                   "presence_penalty": (-2, 2), "min_p": (0, 1)}
# R15: seed = H(run seed, agent id, period, call number). `-int31` is the same identity hash with the top bit cleared,
# for providers whose `seed` is a signed 32-bit integer (Google AI Studio rejects seeds >= 2**31 with HTTP 400; P3 probe,
# 2 Oct 2026). Both satisfy A5's "a seed per call, a hash of the run seed, the trader, the period and the call number".
SEED_RULES = frozenset({"call-identity-v1", "call-identity-v1-int31"})
JEV_PROFILE_KEYS = frozenset({"provider", "slug", "temperature", "max_tokens", "jev_instruction"})
REASONING_KEYS = frozenset({"effort", "max_tokens", "exclude", "enabled"})
# The `reasoning.effort` values OpenRouter documents (OpenRouter API docs, "Reasoning Tokens"); any other value is
# refused at construction rather than forwarded for the provider to reinterpret (K10, Kevin round 6 f7).
REASONING_EFFORTS = frozenset({"none", "minimal", "low", "medium", "high", "xhigh"})
# N2: the seal replaces each prompt-derived VALUE with this placeholder and seals everything else (roles, the message
# count, every other key); nothing is removed from the body before the comparison.
PROMPT_PLACEHOLDER = "<prompt>"
MAX_BODY_BYTES = 100_000          # argv-safe bound for the default curl transport
# 0.2.8: the tokens a chat template may add around the prompt, counted against a long-prompt tier (`_check_tier`)
TIER_MARGIN_TOKENS = 64

_MODULE_SHA256 = hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
_OPTION_LINE = re.compile(r"^(\d+): (.+)$")
_PRICE_STR = re.compile(r"^\d+(\.\d+)?([eE][-+]?\d+)?$")    # a non-negative decimal; no sign, nan or inf

# The bound call identities (R15), per execution context: {backend key: (agent_id, period, call_number)}. A
# ContextVar is per thread AND per asyncio task, so concurrent workers never see each other's identity (N5). One
# module-level variable (the contextvars guidance) holding an immutable-by-convention mapping, copied on each bind.
_CALL_IDENTITY: "contextvars.ContextVar[dict]" = contextvars.ContextVar("openrouter_call_identity", default={})

# transport(url, body_bytes, headers, key, timeout_s) -> (http_status or None, response_bytes)
Transport = Callable[[str, bytes, dict, Optional[str], float], "tuple[Optional[int], bytes]"]


class ProfileMismatch(ValueError):
    """The frozen profile, the serialized request and the pinned endpoint's snapshot disagree (or the profile
    carries an unknown key). Raised before any call is made."""


class BackendError(RuntimeError):
    """A transport or API failure. The manager maps it to `backend-unavailable`. Its text never holds the key."""


# ------------------------------------------------------------------------------------------ helpers
def load_snapshot(slug: str, directory: pathlib.Path = SNAPSHOT_DIR) -> dict:
    """The frozen `/api/v1/models/{slug}/endpoints` snapshot for `slug` (wrapper with `fetched_at`)."""
    p = pathlib.Path(directory) / (slug.replace("/", "__") + ".endpoints.json")
    if not p.is_file():
        raise ProfileMismatch(f"no frozen endpoint snapshot for {slug!r} in {p.parent.name}/ (fail-closed)")
    return json.loads(p.read_text())


def snapshot_data(snapshot: dict) -> dict:
    data = snapshot.get("response", snapshot)
    data = data.get("data", data)
    if not isinstance(data, dict) or not isinstance(data.get("endpoints"), list):
        raise ProfileMismatch("endpoint snapshot has no endpoints list")
    return data


def pinned_endpoint(data: dict, pin: str) -> dict:
    """The snapshot endpoint the pin names: an exact endpoint tag (`deepinfra/fp8`), or a bare provider slug
    that names exactly one endpoint."""
    eps = data["endpoints"]
    exact = [e for e in eps if e.get("tag") == pin]
    if len(exact) == 1:
        return exact[0]
    bare = [e for e in eps if str(e.get("tag", "")).split("/")[0] == pin]
    if len(bare) == 1:
        return bare[0]
    served = sorted(str(e.get("tag")) for e in eps)
    if not bare:
        raise ProfileMismatch(f"pinned provider {pin!r} does not serve {data.get('id')!r} in the snapshot "
                              f"(served by: {served})")
    raise ProfileMismatch(f"pinned provider {pin!r} is ambiguous ({len(bare)} endpoints); pin an endpoint tag "
                          f"from {served}")


def canonical_json(obj) -> bytes:
    """The canonical bytes the digests hash: sorted keys, no spaces, UTF-8, finite numbers only."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def call_seed(run_seed, agent_id, period: int, call_number: int, rule: str = "call-identity-v1") -> int:
    """R15 (`call-identity-v1`): the first 4 bytes, big-endian, of sha256(canonical_json([run_seed, agent_id,
    period, call_number])). Deterministic across processes and resumptions; no counter state.
    `call-identity-v1-int31`: the same value with the top bit cleared (0 <= seed < 2**31)."""
    if rule not in SEED_RULES:
        raise ValueError(f"unknown seed rule {rule!r}")
    v = int.from_bytes(hashlib.sha256(canonical_json([run_seed, agent_id, period, call_number])).digest()[:4], "big")
    return v & 0x7FFFFFFF if rule == "call-identity-v1-int31" else v


_ABSENT = object()


def _merge(base: dict, extra: dict) -> dict:
    """A fresh deep merge of two JSON-plain dicts (`extra` wins on a non-dict collision)."""
    out = json.loads(json.dumps(base))
    for k, v in extra.items():
        out[k] = _merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) \
            else json.loads(json.dumps(v))
    return out


def _walk(obj, path: tuple):
    """The value at `path` (dict keys / list indices) in `obj`, or `_ABSENT`."""
    for k in path:
        if isinstance(obj, dict) and isinstance(k, str) and k in obj:
            obj = obj[k]
        elif isinstance(obj, list) and isinstance(k, int) and not isinstance(k, bool) and 0 <= k < len(obj):
            obj = obj[k]
        else:
            return _ABSENT
    return obj


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _price(k: str, v) -> float:
    if isinstance(v, bool) or not (isinstance(v, (int, float)) or (isinstance(v, str) and _PRICE_STR.match(v))):
        raise ProfileMismatch(f"pricing component {k!r} is not a valid price (fail-closed)")
    x = float(v)
    if not math.isfinite(x) or x < 0:
        raise ProfileMismatch(f"pricing component {k!r} is negative or non-finite (fail-closed)")
    return x


# 0.2.8 (Jim Caton, 3 Nov 2026): OpenRouter lists a long-prompt tariff as `pricing.overrides`, a list of tiers that each
# apply from `min_prompt_tokens` prompt tokens (openai/gpt-6-luna: from 272,000). The harness prices every call at the
# base rate and refuses any call whose prompt could reach the lowest tier (`endpoint_tier_floor`; `_Base._check_tier`
# before the call, `_Base._tier_breach` after it), so a tier is never charged at the base rate unnoticed.
_OVERRIDES = "overrides"
_TIER_FLOOR_KEY = "min_prompt_tokens"


def _tier_floors(p: dict) -> list:
    """The validated `min_prompt_tokens` of each tier in a pricing dict's `overrides` ([] when it has none): a
    non-empty list of dicts, each with an int `min_prompt_tokens` > 0 and every other key a valid price. Anything else
    fails closed."""
    if _OVERRIDES not in p:
        return []
    tiers = p[_OVERRIDES]
    if not isinstance(tiers, list) or not tiers:
        raise ProfileMismatch("pricing 'overrides' must be a non-empty list of tiers (fail-closed)")
    floors = []
    for i, t in enumerate(tiers):
        if not isinstance(t, dict):
            raise ProfileMismatch(f"pricing 'overrides'[{i}] is not an object (fail-closed)")
        f = t.get(_TIER_FLOOR_KEY)
        if not isinstance(f, int) or isinstance(f, bool) or f <= 0:
            raise ProfileMismatch(f"pricing 'overrides'[{i}] needs an int {_TIER_FLOOR_KEY!r} > 0 (fail-closed)")
        for k, v in t.items():
            if k != _TIER_FLOOR_KEY:
                _price(f"overrides[{i}].{k}", v)
        floors.append(f)
    return floors


def _pinned_pricing(snapshot: dict, pin: str):
    return pinned_endpoint(snapshot_data(snapshot), pin).get("pricing")


def endpoint_tariff(snapshot: dict, pin: str) -> dict:
    """Every tariff component of the pinned endpoint in a frozen snapshot, validated: each a finite number >= 0
    (USD per unit, as the API states it). `prompt` and `completion` are required; anything absent, negative,
    non-finite or non-numeric fails closed rather than reading as 0. A long-prompt tier list (`overrides`) is
    validated (`_tier_floors`) but is not a priced component: the tariff is the base rate, and a call that could
    reach a tier is refused (`endpoint_tier_floor`)."""
    p = _pinned_pricing(snapshot, pin)
    if not isinstance(p, dict):
        raise ProfileMismatch("the pinned endpoint has no pricing (fail-closed)")
    for k in ("prompt", "completion"):
        if k not in p:
            raise ProfileMismatch(f"the pinned endpoint's pricing lacks {k!r} (fail-closed)")
    _tier_floors(p)
    return {k: _price(k, v) for k, v in p.items() if k != _OVERRIDES}


def endpoint_tier_floor(snapshot: dict, pin: str) -> Optional[int]:
    """The lowest `min_prompt_tokens` of the pinned endpoint's long-prompt tiers (`pricing.overrides`, validated), or
    None when it lists none (or lists no pricing at all: `endpoint_tariff` refuses that where a price is needed)."""
    p = _pinned_pricing(snapshot, pin)
    floors = _tier_floors(p) if isinstance(p, dict) else []
    return min(floors) if floors else None


def endpoint_prices(snapshot: dict, pin: str) -> "tuple[float, float]":
    """(prompt, completion) USD per million tokens of the pinned endpoint in a frozen snapshot (validated)."""
    t = endpoint_tariff(snapshot, pin)
    return t["prompt"] * 1e6, t["completion"] * 1e6


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _count_ok(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _cost_ok(v) -> bool:
    return _is_number(v) and math.isfinite(v) and v >= 0


def _usage_field(meta: dict, invalid: list, name: str, src: dict, key: str, ok) -> None:
    """Copy `src[key]` into `meta[name]` if valid; if present (non-null) but invalid, omit it and record `name`."""
    if key not in src or src[key] is None:
        return
    v = src[key]
    if ok(v):
        meta[name] = float(v) if ok is _cost_ok else v
    else:
        invalid.append(name)


def scrub(text: str, key: Optional[str]) -> str:
    text = str(text)
    if key:
        text = text.replace(key, "***")
    return re.sub(r"(?i)(bearer\s+)\S+", r"\1***", text)


CAUSE_CHARS = 200
# Shapes a credential can take in an error message: `sk-...` keys, and any run of 32 or more key characters. The
# second also removes long identifiers (request ids, sha256 digests); that loss is accepted, since a key's bare body
# would otherwise pass (tests/test_decider_failure_cause.py pins it).
_CREDENTIAL_SHAPES = (re.compile(r"\bsk-[A-Za-z0-9_-]{6,}"), re.compile(r"[A-Za-z0-9_-]{32,}"))


def scrub_cause(exc: BaseException, key: Optional[str] = None) -> str:
    """The cause of a failed call, safe to print and to record: `scrub` (the given key, any bearer token), then every
    credential-shaped run, on one line, at most CAUSE_CHARS characters, with control characters removed (provider text
    is untrusted). Without a key (a caller that holds none), the shape patterns alone apply."""
    text = scrub(str(exc), key)
    for pat in _CREDENTIAL_SHAPES:
        text = pat.sub("***", text)
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return text[:CAUSE_CHARS] if text else "(no message)"


def _scrub_key(obj, key: str):
    """A fresh copy of a JSON-plain `obj` in which every string (dict key or value, at any depth) containing `key`
    is "***". Two keys that both scrub to "***" collapse to one: the value is dropped, never the secret echoed."""
    if isinstance(obj, str):
        return "***" if key in obj else obj
    if isinstance(obj, dict):
        return {_scrub_key(k, key): _scrub_key(v, key) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_scrub_key(v, key) for v in obj]
    return obj


def curl_transport(url: str, body: bytes, headers: dict, key: Optional[str], timeout: float):
    """Default transport: curl (the sandbox egress proxy honours it). The key rides a curl config on stdin, so it
    is never on argv / the process table; only the non-secret payload and headers are on argv. `-q` is argv[1], so
    no `.curlrc` can add data, headers or a URL to the sealed request."""
    if not key:
        raise BackendError("no OpenRouter key (pass key= or set OPENROUTER_API_KEY)")
    if any(c in key for c in '"\\\r\n'):
        raise BackendError("the OpenRouter key has characters a curl config cannot carry safely")
    if len(body) > MAX_BODY_BYTES:
        raise BackendError(f"request body of {len(body)} bytes exceeds the argv-safe bound")
    # `-q` MUST stay the first argument: it stops curl reading ~/.curlrc, whose `data=`/`header=`/`url=` lines
    # would otherwise alter the request after the seal (post-merge @adversarial B1).
    argv = ["curl", "-q", "-sS", "-m", str(int(timeout)), url, "-H", "Content-Type: application/json"]
    for k, v in headers.items():
        argv += ["-H", f"{k}: {v}"]
    argv += ["--config", "-", "-d", body.decode("utf-8"), "-w", "\n%{http_code}"]
    cfg = f'header = "Authorization: Bearer {key}"\n'
    r = subprocess.run(argv, input=cfg, capture_output=True, text=True)
    if r.returncode != 0:
        raise BackendError(f"curl exit {r.returncode}: {scrub(r.stderr, key)[:160]}")
    out, _, code = r.stdout.rpartition("\n")
    try:
        status = int(code)
    except ValueError:
        status = None
    return status, out.encode("utf-8")


class _Base:
    """Shared request/response mechanics. Subclasses define `_request(prompt)` and `_parse(d, ...)`."""

    __slots__ = ("_profile", "_key", "_transport", "_snapshot", "_timeout", "_settings", "_frozen",
                 "_params_digest", "_context_digest", "_run_seed", "_ident", "_tier_floor")
    URL = ""
    KEYS: frozenset = frozenset()
    PROMPT_SHAPE: dict = {}          # the request's prompt-derived part, every prompt value as PROMPT_PLACEHOLDER

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        # N2: the prompt strip is part of the seal; a subclass names prompt PATHS (`_prompt_paths`), never the strip.
        if "_strip_prompt" in cls.__dict__:
            raise TypeError(f"{cls.__name__} may not override _strip_prompt (the seal); define _prompt_paths")

    def __init__(self, profile: dict, *, key: Optional[str] = None, transport: Optional[Transport] = None,
                 endpoint_snapshot: Optional[dict] = None, timeout: float = 60.0) -> None:
        if not isinstance(profile, dict):
            raise ProfileMismatch("the profile must be a dict")
        unknown = sorted(set(profile) - self.KEYS)
        if unknown:
            raise ProfileMismatch(f"unknown profile key(s) {unknown}; accepted: {sorted(self.KEYS)} (fail-closed)")
        try:                                              # deep, JSON-plain copy: nothing stays shared with the caller
            self._profile = json.loads(json.dumps(profile, allow_nan=False))
        except (TypeError, ValueError):
            raise ProfileMismatch("the profile must be JSON-plain (str, finite numbers, bool, None, list, dict)") from None
        self._key = key
        self._transport = transport or curl_transport
        slug = profile.get("slug")
        if not isinstance(slug, str) or not slug:
            raise ProfileMismatch("profile 'slug' must be a non-empty string")
        snapshot = endpoint_snapshot if endpoint_snapshot is not None else load_snapshot(slug)
        try:                                              # deep, JSON-plain copy of the snapshot too (K1 X1)
            self._snapshot = json.loads(json.dumps(snapshot, allow_nan=False))
        except (TypeError, ValueError):
            raise ProfileMismatch("the endpoint snapshot must be JSON-plain") from None
        if not isinstance(self._snapshot, dict):
            raise ProfileMismatch("the endpoint snapshot must be a JSON object")
        self._timeout = float(timeout)
        self._run_seed = None
        self._ident = object()          # this backend's key into the context-local call identities (R15, N5)
        self._settings = self._serialize_settings()
        self._frozen = self._params_digest = self._context_digest = None
        self.check_profile()
        # 0.2.8: the lowest long-prompt tier of the pinned endpoint (None: no tiers); a malformed tier list fails here
        self._tier_floor = endpoint_tier_floor(self._snapshot, self._profile["provider"])
        # The seal (K1 X2): the canonical settings bytes are frozen here; `_post` compares every request with them.
        # N2: the sealed body is the prompt-free settings merged with the class's declared PROMPT_SHAPE (prompt
        # values already the placeholder), independent of `_request`: message roles, their count and every other key
        # are sealed, and a `_request` that drifts from the settings or the shape is refused in `_post`.
        self._frozen = self._canonical_params(self.URL, _merge(self._settings, self.PROMPT_SHAPE),
                                              self._checked_headers(self._headers()), self._seed_policy())
        self._params_digest = _sha256(self._frozen)
        self._context_digest = _sha256(canonical_json(self._context()))

    @classmethod
    def from_profile(cls, profile: dict, *, key: Optional[str] = None, transport: Optional[Transport] = None,
                     endpoint_snapshot: Optional[dict] = None, **kw):
        """Build the backend from a frozen profile; raises `ProfileMismatch` before any call if the profile,
        the serialized request and the pinned endpoint's frozen snapshot disagree."""
        return cls(profile, key=key, transport=transport, endpoint_snapshot=endpoint_snapshot, **kw)

    def __repr__(self) -> str:                          # never the key
        return (f"{type(self).__name__}(slug={self._profile.get('slug')!r}, "
                f"provider={self._profile.get('provider')!r})")

    __str__ = __repr__

    @property
    def profile(self) -> dict:
        return json.loads(json.dumps(self._profile))

    def effective_settings(self) -> dict:
        """The serialized request settings (everything but the prompt), the allowlisted headers, the endpoint,
        this module's sha256 and the two digests — what a paid run actually sends, for comparison with the frozen
        profile. Every call returns fresh copies. (During construction, before the seal, the digests are None.)"""
        return {"endpoint": self.URL, "request": json.loads(json.dumps(self._settings)),
                "headers": {k: v for k, v in self._headers().items() if k in ALLOWED_HEADERS},
                "module_sha256": _MODULE_SHA256,
                "snapshot_fetched_at": self._snapshot.get("fetched_at"),
                "seed_policy": self._seed_policy(), "run_seed": self._run_seed,
                "params_digest": self._params_digest, "context_digest": self._context_digest}

    @property
    def params_digest(self) -> str:
        return self._params_digest

    @property
    def context_digest(self) -> str:
        return self._context_digest

    def _headers(self) -> dict:
        return {}

    @staticmethod
    def _checked_headers(headers) -> dict:
        """The headers a request may carry: every name must be in `ALLOWED_HEADERS` (fail-closed). The refused
        names are not echoed — a misplaced secret could sit in a name as easily as in a value."""
        if not isinstance(headers, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                                    for k, v in headers.items()):
            raise ProfileMismatch("request headers must be a dict of str to str")
        extra = set(headers) - ALLOWED_HEADERS
        if extra:
            raise ProfileMismatch(f"{len(extra)} request header(s) outside the allowlist "
                                  f"{sorted(ALLOWED_HEADERS)}; refused (fail-closed)")
        return dict(headers)

    @staticmethod
    def _canonical_params(url: str, settings: dict, headers: dict, seed_policy: Optional[dict] = None) -> bytes:
        # The seed RULE is sealed (and so in `params_digest`); the per-call seed VALUE never is (R15). A profile
        # without a seed_policy canonicalizes exactly as before the seed was added.
        obj = {"url": url, "body": settings,
               "headers": {k: v for k, v in headers.items() if k in ALLOWED_HEADERS}}
        if seed_policy is not None:
            obj["seed_policy"] = seed_policy
        return canonical_json(obj)

    # ---------------------------------------------------------------------------------- R15 seed
    def _seed_policy(self) -> Optional[dict]:
        sp = self._profile.get("seed_policy")
        return json.loads(json.dumps(sp)) if sp is not None else None

    @property
    def run_seed(self):
        """The run seed bound by `bind_run` (None until bound)."""
        return self._run_seed

    def bind_run(self, run_seed) -> None:
        """Bind this backend to one run's seed (once per run; rebinding the SAME value is a no-op, so a resumed run
        may bind again). Recorded in `effective_settings()['run_seed']`, never in `params_digest`."""
        if isinstance(run_seed, bool) or not (isinstance(run_seed, int) or (isinstance(run_seed, str) and run_seed)):
            raise ProfileMismatch("run_seed must be an int or a non-empty string")
        if self._run_seed is not None and self._run_seed != run_seed:
            raise ProfileMismatch("this backend is already bound to a different run seed (one backend per run)")
        self._run_seed = run_seed

    @contextmanager
    def call_identity(self, agent_id, period: int, call_number: int):
        """Bind the identity of the call(s) made inside the block, for THIS execution context only (a
        `contextvars.ContextVar`: worker threads and concurrent asyncio tasks never see each other's identity).
        Nesting restores the outer identity on exit."""
        if isinstance(agent_id, bool) or not (isinstance(agent_id, int) or (isinstance(agent_id, str) and agent_id)):
            raise ProfileMismatch("agent_id must be an int or a non-empty string")
        for name, v in (("period", period), ("call_number", call_number)):
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                raise ProfileMismatch(f"{name} must be a non-negative int")
        bound = dict(_CALL_IDENTITY.get())
        bound[self._ident] = (agent_id, period, call_number)
        token = _CALL_IDENTITY.set(bound)
        try:
            yield
        finally:
            _CALL_IDENTITY.reset(token)

    def _bound_identity(self) -> Optional[tuple]:
        return _CALL_IDENTITY.get().get(self._ident)

    def _seed_for_call(self) -> "tuple[Optional[int], Optional[tuple]]":
        """(seed, identity) for the call about to be made: (None, None) without a seed_policy; with one, the bound
        run seed and this context's bound call identity are required (fail-closed)."""
        if self._seed_policy() is None:
            return None, None
        ident = self._bound_identity()
        if self._run_seed is None or ident is None:
            raise ProfileMismatch("the profile has a seed_policy but no run seed / call identity is bound "
                                  "(bind_run + call_identity); no call made")
        return call_seed(self._run_seed, *ident, rule=self._seed_policy()["rule"]), ident

    def _prompt_paths(self, body: dict) -> list:
        """The paths (tuples of keys/indices) of the body's prompt-derived values; the subclass names them."""
        raise NotImplementedError

    def _strip_prompt(self, body: dict) -> dict:
        """A fresh copy of `body` with each prompt-derived value replaced by `PROMPT_PLACEHOLDER` (N2). Final: it never
        removes a key, and a prompt path may not name anything the prompt-free settings hold (a sealed key), so the
        strip cannot hide a sealed field from the comparison (fail-closed)."""
        b = json.loads(json.dumps(body))
        for path in self._prompt_paths(b):
            if not isinstance(path, tuple) or not path or _walk(self._settings, path) is not _ABSENT:
                raise ProfileMismatch(f"prompt path {path!r} names a sealed settings key (fail-closed)")
            parent = _walk(b, path[:-1])
            if _walk(b, path) is not _ABSENT:              # absent: left as is, so the seal comparison fails
                parent[path[-1]] = PROMPT_PLACEHOLDER
        return b

    def _pinned_endpoints(self) -> list:
        return [pinned_endpoint(snapshot_data(self._snapshot), self._profile["provider"])]

    def _context(self) -> dict:
        eps = self._pinned_endpoints()
        return {"snapshot_sha256": _sha256(canonical_json(self._snapshot)),
                "endpoint_tags": [e.get("tag") for e in eps],
                "quantizations": [e.get("quantization") for e in eps],
                "module_sha256": _MODULE_SHA256}

    def _resolve_key(self) -> Optional[str]:
        return self._key if self._key is not None else os.environ.get("OPENROUTER_API_KEY")

    def _post(self, body: dict) -> "tuple[dict, int]":
        # The seal (K1 X2/X3), before the transport is touched: the URL and headers used here and the body
        # actually built (minus the prompt) must canonicalize to exactly the bytes frozen at construction.
        url = self.URL
        headers = self._checked_headers(self._headers())
        stripped = self._strip_prompt(body)
        policy = self._seed_policy()
        if policy is not None:
            # R15: the per-call seed must equal the recomputation from the run seed and this context's bound call
            # identity; it is then removed, so only the sealed rule is compared below.
            want, _ = self._seed_for_call()
            sent = stripped.pop("seed", None)
            if not isinstance(sent, int) or isinstance(sent, bool) or sent != want:
                raise ProfileMismatch("the request's seed differs from the seed of the bound call identity "
                                      "(no call made)")
        if self._frozen is None or self._canonical_params(url, stripped, headers, policy) != self._frozen:
            raise ProfileMismatch("the request to be sent differs from the settings sealed at construction "
                                  "(no call made)")
        raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        key = self._resolve_key()
        if key and any(key in k or key in v for k, v in headers.items()):
            raise ProfileMismatch("a request header carries the key; refused (no call made)")
        try:
            status, out = self._transport(url, raw, headers, key, self._timeout)
        except BackendError as exc:
            raise BackendError(scrub(str(exc), key)) from None
        except Exception as exc:                           # noqa: BLE001  (transport failure → unavailable)
            raise BackendError(f"transport {type(exc).__name__}: {scrub(str(exc), key)[:160]}") from None
        try:
            d = json.loads(out.decode("utf-8") if isinstance(out, (bytes, bytearray)) else out)
        except (ValueError, UnicodeDecodeError):
            raise BackendError(f"HTTP {status}: response is not JSON") from None
        if not isinstance(d, dict):
            raise BackendError(f"HTTP {status}: response is not a JSON object")
        if d.get("error") is not None or (status is not None and status != 200):
            e = d.get("error")
            code = e.get("code") if isinstance(e, dict) else None
            msg = e.get("message") if isinstance(e, dict) else e
            raise BackendError(scrub(f"HTTP {status}: API error {code}: {msg}", key)[:300])
        return d, len(raw)

    def _check_tier(self, body: dict) -> None:
        """0.2.8, before the call: refuse a request whose prompt could reach the pinned endpoint's lowest long-prompt
        tier. The bound cannot undercount: a byte-level tokeniser's token is at least one UTF-8 byte, so the prompt
        values' UTF-8 bytes bound their tokens; TIER_MARGIN_TOKENS covers the message template's own tokens."""
        if self._tier_floor is None:
            return
        n = 0
        for path in self._prompt_paths(body):
            v = _walk(body, path)
            if v is not _ABSENT:
                n += len((v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)).encode("utf-8"))
        if n + TIER_MARGIN_TOKENS >= self._tier_floor:
            raise ProfileMismatch(f"the prompt ({n} UTF-8 bytes, + {TIER_MARGIN_TOKENS} template tokens) could reach "
                                  f"the pinned endpoint's long-prompt tier at {self._tier_floor} prompt tokens, which "
                                  "the harness does not price (no call made)")

    def _tier_breach(self, meta: dict) -> None:
        """0.2.8, after the call: a reported prompt_tokens at or above the lowest tier is a pricing breach. It is never
        priced at the base rate: `prompt_tokens` is moved out of `meta` and named in `usage_invalid` (the coordinator
        settles an invalid usage at its reservation and halts the directory), and the evidence is kept as
        `meta['tier_breach']`."""
        pt = meta.get("prompt_tokens")
        if self._tier_floor is None or not _count_ok(pt) or pt < self._tier_floor:
            return
        del meta["prompt_tokens"]
        meta["usage_invalid"] = sorted(set(meta.get("usage_invalid") or ()) | {"prompt_tokens"})
        meta["tier_breach"] = {"prompt_tokens": pt, "tier_floor": self._tier_floor}

    def build_request(self, prompt: str) -> dict:
        """The exact JSON body `answer(prompt)` would send (no key, no headers); for spend reservations. With a
        seed_policy it needs the same bound run seed and call identity as `answer` (fail-closed)."""
        body = self._request(str(prompt))
        self._check_tier(body)
        seed, _ = self._seed_for_call()
        if seed is not None:
            body["seed"] = seed
        return body

    def answer(self, prompt: str, *, sampling: object = None) -> Reply:
        if sampling:
            # A handle's sampling profile could override the frozen profile; refused (fail-closed).
            raise ProfileMismatch("a per-handle sampling profile is refused: the frozen profile is authoritative")
        seed, ident = self._seed_for_call()
        body = self._request(str(prompt))
        self._check_tier(body)
        if seed is not None:
            body["seed"] = seed
        d, nbytes = self._post(body)
        r = self._parse(d, nbytes, body)
        self._tier_breach(r.meta)
        r.meta["params_digest"] = self._params_digest       # always on (K6-D3b): constant within a run
        r.meta["context_digest"] = self._context_digest
        if seed is not None:                                 # only with a seed_policy: meta is otherwise unchanged
            r.meta["seed"] = seed
            r.meta["call_identity"] = {"agent_id": ident[0], "period": ident[1], "call_number": ident[2]}
        # Last, over the whole meta: a string that echoes the key (e.g. a response `id` -> `generation_id`) never
        # reaches `meta`; it is replaced by "***" (K10, Kevin round 6 n2) at EVERY depth, in keys as well as values
        # (post-merge @adversarial N6). Well-formed values are untouched.
        key = self._resolve_key()
        if key:
            clean = _scrub_key(r.meta, key)
            r.meta.clear()
            r.meta.update(clean)
        return r


# ------------------------------------------------------------------------------------------ chat
def served_provider(d: dict) -> Optional[str]:
    """The provider that served the call, from `openrouter_metadata`: the last successful attempt, else the
    selected available endpoint, else the summary's `selected=`."""
    md = d.get("openrouter_metadata")
    if not isinstance(md, dict):
        return None
    attempts = md.get("attempts")
    if isinstance(attempts, list):
        ok = [a for a in attempts if isinstance(a, dict) and a.get("provider") and a.get("status") in (200, None)]
        if ok:
            return str(ok[-1]["provider"])
    eps = (md.get("endpoints") or {}).get("available") if isinstance(md.get("endpoints"), dict) else None
    if isinstance(eps, list):
        sel = [e for e in eps if isinstance(e, dict) and e.get("selected") and e.get("provider")]
        if len(sel) == 1:
            return str(sel[0]["provider"])
    m = re.search(r"selected=([^,]+)", str(md.get("summary") or ""))
    return m.group(1).strip() if m else None


def _put(meta: dict, k: str, v) -> None:
    """Accounting fields are omitted when unreported (see the module docstring)."""
    if v is not None:
        meta[k] = v


class ChatBackend(_Base):
    """An OpenRouter chat model, pinned to one upstream provider with fallbacks off."""

    __slots__ = ()
    URL = CHAT_URL
    KEYS = CHAT_PROFILE_KEYS
    PROMPT_SHAPE = {"messages": [{"role": "user", "content": PROMPT_PLACEHOLDER}]}

    def _headers(self) -> dict:
        return dict(METADATA_HEADER)

    def _serialize_settings(self) -> dict:
        p = self._profile
        s = {"model": p.get("slug"), "max_tokens": p.get("max_tokens")}
        for k in SAMPLING_KEYS:                           # None ⇒ omitted; 0 / 0.0 is sent
            if p.get(k) is not None:
                s[k] = p[k]
        if p.get("reasoning") is not None:
            s["reasoning"] = json.loads(json.dumps(p["reasoning"]))
        s["provider"] = {"order": [p.get("provider")], "allow_fallbacks": False, "require_parameters": True}
        return s

    def check_profile(self) -> dict:
        """(a) the serialized request against the profile; (b) the profile against the pinned endpoint's frozen
        snapshot. Raises `ProfileMismatch`; returns `effective_settings()` on success."""
        p, s = self._profile, self._settings
        for k in ("provider", "slug", "max_tokens"):
            if k not in p:
                raise ProfileMismatch(f"profile lacks {k!r}")
        if not isinstance(p["provider"], str) or not p["provider"]:
            raise ProfileMismatch("profile 'provider' must name the pinned upstream provider slug")
        mt = p["max_tokens"]
        if not isinstance(mt, int) or isinstance(mt, bool) or mt <= 0:
            raise ProfileMismatch("profile 'max_tokens' must be a positive int")
        t = p.get("temperature")
        for k, (lo, hi) in _SAMPLING_RANGE.items():
            v = p.get(k)
            if v is not None and (not _is_number(v) or not lo <= v <= hi):
                raise ProfileMismatch(f"profile {k!r} must be None or a number in [{lo}, {hi}]")
        tk = p.get("top_k")
        if tk is not None and (not isinstance(tk, int) or isinstance(tk, bool) or tk < 0):
            raise ProfileMismatch("profile 'top_k' must be None or a non-negative int (0 = off)")
        sp = p.get("seed_policy")
        if sp is not None and (not isinstance(sp, dict) or set(sp) != {"rule"} or sp["rule"] not in SEED_RULES):
            raise ProfileMismatch(f"profile 'seed_policy' must be None or {{'rule': one of {sorted(SEED_RULES)}}}")
        r = p.get("reasoning")
        if r is not None:
            if not isinstance(r, dict) or not r or set(r) - REASONING_KEYS:
                raise ProfileMismatch(f"profile 'reasoning' must be a non-empty dict over {sorted(REASONING_KEYS)}")
            # the VALUES too (K10, Kevin round 6 f7): an invalid setting is refused, never forwarded
            if "effort" in r and r["effort"] not in REASONING_EFFORTS:
                raise ProfileMismatch(f"profile reasoning 'effort' must be one of {sorted(REASONING_EFFORTS)}")
            rmt = r.get("max_tokens", 1)
            if not isinstance(rmt, int) or isinstance(rmt, bool) or rmt <= 0:
                raise ProfileMismatch("profile reasoning 'max_tokens' must be a positive int")
            for k in ("exclude", "enabled"):
                if k in r and not isinstance(r[k], bool):
                    raise ProfileMismatch(f"profile reasoning {k!r} must be a bool")
        # (a) request == profile
        want = {"model": p["slug"], "max_tokens": mt,
                "provider": {"order": [p["provider"]], "allow_fallbacks": False, "require_parameters": True}}
        for k in SAMPLING_KEYS:
            if p.get(k) is not None:
                want[k] = p[k]
        if r is not None:
            want["reasoning"] = r
        if s != want or any((k in s) != (p.get(k) is not None) for k in SAMPLING_KEYS):
            raise ProfileMismatch(f"serialized request {s} differs from the profile {want}")
        # (b) profile vs frozen snapshot of the pinned endpoint
        data = snapshot_data(self._snapshot)
        if data.get("id") not in (None, p["slug"]):
            raise ProfileMismatch(f"snapshot is for {data.get('id')!r}, profile names {p['slug']!r}")
        ep = pinned_endpoint(data, p["provider"])
        sup = set(ep.get("supported_parameters") or [])
        if "max_tokens" not in sup:
            raise ProfileMismatch(f"{ep.get('tag')} does not accept max_tokens")
        cap = ep.get("max_completion_tokens")
        if isinstance(cap, int) and mt > cap:
            raise ProfileMismatch(f"max_tokens {mt} exceeds {ep.get('tag')}'s max_completion_tokens {cap}")
        for k in SAMPLING_KEYS:                          # require_parameters semantics, checked before any call
            if p.get(k) is not None and k not in sup:
                raise ProfileMismatch(f"{ep.get('tag')} does not accept {k}: the profile must set None "
                                      "(the provider fixes it; record the fixed value in the manifest)")
        if sp is not None and "seed" not in sup:
            raise ProfileMismatch(f"{ep.get('tag')} does not accept seed: the profile must not set a seed_policy")
        if r is not None:
            if "reasoning" not in sup and "include_reasoning" not in sup:
                raise ProfileMismatch(f"{ep.get('tag')} does not accept a reasoning setting")
            mandatory = any(isinstance(x.get("reasoning"), dict) and bool(x["reasoning"].get("mandatory"))
                            for x in (ep, data))
            if mandatory and (r.get("effort") == "none" or r.get("enabled") is False):
                raise ProfileMismatch(f"{p['slug']} requires reasoning; the profile disables it")
        return self.effective_settings()

    def _request(self, prompt: str) -> dict:
        body = json.loads(json.dumps(self._settings))
        body["messages"] = [{"role": "user", "content": prompt}]
        return body

    def _prompt_paths(self, body: dict) -> list:
        # only each message's `content` is prompt-derived; the roles and the message count are sealed (N2)
        msgs = body.get("messages")
        if not isinstance(msgs, list):
            return []
        return [("messages", i, "content") for i, m in enumerate(msgs) if isinstance(m, dict) and "content" in m]

    def _parse(self, d: dict, nbytes: int, body: Optional[dict] = None) -> Reply:
        try:
            msg = d["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise BackendError("chat response has no choices[0].message") from None
        text = msg.get("content") if isinstance(msg, dict) else None
        text = text if isinstance(text, str) else ""
        invalid: list = []
        u = d.get("usage")
        if u is not None and not isinstance(u, dict):
            invalid.append("usage")
        u = u if isinstance(u, dict) else {}
        det = u.get("completion_tokens_details")
        if det is not None and not isinstance(det, dict):
            invalid.append("reasoning_tokens")
        det = det if isinstance(det, dict) else {}
        meta = {"provider": served_provider(d), "provider_requested": self._profile["provider"],
                "model": d.get("model") if isinstance(d.get("model"), str) else None}
        _put(meta, "system_fingerprint", d.get("system_fingerprint") if isinstance(d.get("system_fingerprint"), str) else None)
        ch = d["choices"][0]
        for k in ("finish_reason", "native_finish_reason"):     # strings only; unreported -> omitted (v3)
            _put(meta, k, ch.get(k) if isinstance(ch.get(k), str) else None)
        for k in ("prompt_tokens", "completion_tokens"):
            _usage_field(meta, invalid, k, u, k, _count_ok)
        _usage_field(meta, invalid, "reasoning_tokens", det, "reasoning_tokens", _count_ok)
        # v3 reasoning contract: ALWAYS written for a chat reply. Only this boolean is kept, never the raw reasoning
        # fields (they may be large or encrypted); the token count is `reasoning_tokens` above. 0.2.5: a reply whose
        # only reasoning field is an opaque signature, with reasoning_tokens reported as exactly 0, is not reasoning;
        # it is marked `reasoning_signature_only: True` (written only then, like `usage_invalid`, so every other reply's
        # meta is unchanged).
        sig_only = _signature_only(msg, meta.get("reasoning_tokens"))
        meta["reasoning_present"] = False if sig_only else _reasoning_present(msg, text)
        if sig_only:
            meta["reasoning_signature_only"] = True
        _usage_field(meta, invalid, "cost", u, "cost", _cost_ok)
        if invalid:
            meta["usage_invalid"] = sorted(set(invalid))
        meta["request_bytes"] = nbytes
        _put(meta, "generation_id", d.get("id") if isinstance(d.get("id"), str) else None)
        return Reply(text, meta)


def _filled(v) -> bool:
    # fail-closed: only None, "", [] and {} count as empty; any other value (a malformed int, bool or dict too) counts
    return v is not None and not (isinstance(v, (str, list, dict)) and len(v) == 0)


# The keys OpenRouter gives a normalised reasoning.encrypted entry. Any other key (text, summary, content, thinking, a
# new field) withholds the exemption (fail-closed).
_SIGNATURE_KEYS = frozenset({"type", "data", "format", "index", "id"})


def _signature_only(msg, reasoning_tokens) -> bool:
    """0.2.5 (Experiment 1, gemini-3.1-flash-lite at Google Vertex, halt of 21 Oct 2026): True only when ALL hold,
    otherwise False, so `_reasoning_present` decides as before:
      * `reasoning_tokens` was reported and is exactly 0 (an int, not a bool; unreported or invalid never qualifies);
      * `reasoning` and `reasoning_content` are empty or absent;
      * `reasoning_details` is a non-empty list, and every entry is a dict of type "reasoning.encrypted" whose keys are
        all in _SIGNATURE_KEYS (type, data, format, index, id): an opaque signature (Gemini 3.x's thought signature, as
        OpenRouter normalises it), not reasoning content;
      * the content is a plain string without `<think`.
    The model reported no reasoning tokens and returned no reasoning text, so the reply is not reasoning; a signature
    beside reasoning tokens, or any readable reasoning, still is."""
    if not (isinstance(reasoning_tokens, int) and not isinstance(reasoning_tokens, bool) and reasoning_tokens == 0):
        return False
    if not isinstance(msg, dict):
        return False
    if any(_filled(msg.get(k)) for k in ("reasoning", "reasoning_content")):
        return False
    rd = msg.get("reasoning_details")
    if not isinstance(rd, list) or not rd:
        return False
    if not all(isinstance(x, dict) and x.get("type") == "reasoning.encrypted" and set(x) <= _SIGNATURE_KEYS for x in rd):
        return False
    content = msg.get("content")
    return isinstance(content, str) and "<think" not in content.lower()


def _reasoning_present(msg, text: str) -> bool:
    """v3 (fail-closed): a `reasoning` / `reasoning_content` / `reasoning_details` field that is not empty, of ANY
    type; a case-insensitive `<think` in the content; or a list content with a part whose type names reasoning or
    thinking (or whose text carries `<think`)."""
    if "<think" in text.lower():
        return True
    if not isinstance(msg, dict):
        return False
    if any(_filled(msg.get(k)) for k in ("reasoning", "reasoning_content", "reasoning_details")):
        return True
    parts = msg.get("content")
    if isinstance(parts, list):
        for x in parts:
            if not isinstance(x, dict):
                continue
            t = x.get("type")
            if isinstance(t, str) and ("reasoning" in t.lower() or "thinking" in t.lower()):
                return True
            if isinstance(x.get("text"), str) and "<think" in x["text"].lower():
                return True
    return False


# ------------------------------------------------------------------------------------------ Jev (decisions)
def parse_options(prompt: str) -> dict:
    """The prompt's option lines `N: description` as the decisions API's criteria, keyed "0".."n-1". The indices
    must be exactly 0..n-1 in order (the experiment's option list); anything else fails closed before a call."""
    crit = {}
    for line in prompt.splitlines():
        m = _OPTION_LINE.match(line)
        if m:
            if m.group(1) in crit:
                raise BackendError(f"option {m.group(1)} appears twice in the prompt")
            crit[m.group(1)] = m.group(2)
    if not crit or list(crit) != [str(i) for i in range(len(crit))]:
        raise BackendError("the prompt's option lines are not exactly 0..n-1 (no decisions call made)")
    return crit


class JevBackend(_Base):
    """The decisions-only model (Jev) via `/api/alpha/decisions`. The API returns the argmax choice and its
    probabilities; it samples nothing, so `meta.draw` is the returned choice and `meta.distribution` the returned
    probabilities."""

    __slots__ = ()
    URL = DECISIONS_URL
    KEYS = JEV_PROFILE_KEYS
    PROMPT_SHAPE = {"state": PROMPT_PLACEHOLDER, "questions": {"choice": {"criteria": PROMPT_PLACEHOLDER}}}

    def _serialize_settings(self) -> dict:
        # exactly what `_request` sends besides the prompt-derived `state` and `criteria`
        p = self._profile
        return {"model": p.get("slug"),
                "questions": {"choice": {"type": "choice", "instructions": p.get("jev_instruction")}}}

    def check_profile(self) -> dict:
        p = self._profile
        for k in ("provider", "slug", "jev_instruction"):
            if k not in p:
                raise ProfileMismatch(f"profile lacks {k!r}")
        if not isinstance(p["jev_instruction"], str) or not p["jev_instruction"].strip():
            raise ProfileMismatch("profile 'jev_instruction' must be the fixed, non-empty instruction sentence")
        if not isinstance(p["provider"], str) or not p["provider"]:
            raise ProfileMismatch("profile 'provider' must name the upstream provider")
        data = snapshot_data(self._snapshot)
        if data.get("id") not in (None, p["slug"]):
            raise ProfileMismatch(f"snapshot is for {data.get('id')!r}, profile names {p['slug']!r}")
        pinned_endpoint(data, p["provider"])
        # The decisions API takes no sampling or length settings and this backend never sends them, so a
        # non-None value would be a frozen setting that is silently not applied: refused.
        for k in ("temperature", "max_tokens"):
            if p.get(k) is not None:
                raise ProfileMismatch(f"{p['slug']} (decisions API) sends no {k}: the profile must set None")
        want = {"model": p["slug"],
                "questions": {"choice": {"type": "choice", "instructions": p["jev_instruction"]}}}
        if self._settings != want:
            raise ProfileMismatch(f"serialized request {self._settings} differs from the profile {want}")
        return self.effective_settings()

    def _request(self, prompt: str) -> dict:
        body = json.loads(json.dumps(self._settings))
        body["state"] = prompt
        body["questions"]["choice"]["criteria"] = parse_options(prompt)
        return body

    def _prompt_paths(self, body: dict) -> list:
        return [("state",), ("questions", "choice", "criteria")]

    def _parse(self, d: dict, nbytes: int, body: Optional[dict] = None) -> Reply:
        ans = ((d.get("answers") or {}).get("choice")) if isinstance(d.get("answers"), dict) else None
        if not isinstance(ans, dict) or ans.get("choice") is None:
            raise BackendError("decisions response has no answers.choice.choice")
        try:
            criteria = body["questions"]["choice"]["criteria"]
        except (TypeError, KeyError):
            raise BackendError("decisions reply cannot be checked: the criteria sent are unknown") from None
        bad: list = []
        c = ans["choice"]
        if isinstance(c, int) and not isinstance(c, bool):
            c = str(c)
        # A choice outside the options sent is an unusable reply, not an infrastructure error: the reply text is
        # EMPTY (the experiment's strict parser rejects it; no retry, no extra spend) and the value is dropped.
        choice = c if isinstance(c, str) and c in criteria else ""
        if not choice:
            bad.append("choice")
        invalid: list = []
        u = d.get("usage")
        if u is not None and not isinstance(u, dict):
            invalid.append("usage")
        u = u if isinstance(u, dict) else {}
        meta = {"provider": d.get("provider") if isinstance(d.get("provider"), str) else None,
                "provider_requested": self._profile["provider"],
                "model": d.get("model") if isinstance(d.get("model"), str) else None}
        for mk, uk in (("prompt_tokens", "input_tokens"), ("completion_tokens", "output_tokens")):
            _usage_field(meta, invalid, mk, u, uk, _count_ok)
        _usage_field(meta, invalid, "cost", u, "cost", _cost_ok)
        if invalid:
            meta["usage_invalid"] = sorted(set(invalid))
        probs = ans.get("probabilities")
        if probs is not None:
            if (isinstance(probs, dict) and set(probs) <= set(criteria)
                    and all(_is_number(v) and math.isfinite(v) and 0 <= v <= 1 for v in probs.values())):
                meta["distribution"] = {k: probs[k] for k in probs}
            else:
                bad.append("distribution")                 # keys outside the options, a non-probability, a list …
        meta["draw"] = choice
        conf = ans.get("confidence")
        if conf is not None:
            if _is_number(conf) and math.isfinite(conf) and 0 <= conf <= 1:
                meta["confidence"] = conf
            else:
                bad.append("confidence")
        if bad:
            meta["reply_invalid"] = sorted(set(bad))
        meta["request_bytes"] = nbytes
        _put(meta, "generation_id", d.get("id") if isinstance(d.get("id"), str) else None)
        return Reply(choice, meta)
