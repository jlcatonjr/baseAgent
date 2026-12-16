"""augment.backends.openrouter_multiturn — sibling sealed multi-turn + tools backend over OpenRouter.

Experimental (`STABILITY.md` "Not covered", `baseagent.agentteams-runner/v1` Phase 1).

`augment/backends/openrouter.py` is intentionally untouched: its own bytes enter `_MODULE_SHA256`
(and therefore `context_digest`) and it is pinned in `HARNESS_FILES`. This sibling module reuses
`openrouter.py`'s frozen helpers and exceptions while adding:

  * Multi-turn `messages` + closed internal `tools` / `tool_choice` sealing (`MultiTurnChatBackend`).
  * Domain-separated `substep_call_seed(..., sub_step=..., role=...)` with tag `"agentteams-substep-v1"`.
  * Off-argv JSON payload transport (`urllib_transport`, stdlib-only, key never on argv or disk,
    CI-refusal and key-scrubbing preserved).
  * `_check_tier` counting `system` + all message content + `tools` bytes against the pinned
    endpoint's long-prompt tier floor.
"""
from __future__ import annotations

import contextvars
import hashlib
import json
import math
import os
import pathlib
import urllib.error
import urllib.request
from contextlib import contextmanager
from typing import Any, Optional

from augment.backends import openrouter as OR
from augment.backends.reply import Reply

__all__ = [
    "MultiTurnChatBackend",
    "substep_call_seed",
    "urllib_transport",
    "SUBSTEP_SEED_DOMAIN",
    "ALLOWED_ROLES",
    "_MULTITURN_MODULE_SHA256",
]

SUBSTEP_SEED_DOMAIN = "agentteams-substep-v1"
ALLOWED_ROLES = frozenset({"system", "user", "assistant", "tool"})
_MULTITURN_MODULE_SHA256 = hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()

_MULTITURN_CALL_IDENTITY: "contextvars.ContextVar[dict]" = contextvars.ContextVar(
    "openrouter_multiturn_call_identity", default={}
)


def _is_strict_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_strict_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def substep_call_seed(
    run_seed: Any,
    agent_id: Any,
    period: int,
    call_number: int,
    *,
    sub_step: int,
    role: str,
    rule: str = "call-identity-v1",
) -> int:
    """Domain-separated deterministic seed for an internal runner sub-step call.

    Hashes `[SUBSTEP_SEED_DOMAIN, run_seed, agent_id, period, call_number, sub_step, role]`
    via `openrouter.canonical_json`. Masks to 31 bits when `rule == "call-identity-v1-int31"`.
    """
    if rule not in OR.SEED_RULES:
        raise ValueError(f"unknown seed rule {rule!r}")
    if not _is_strict_int(sub_step) or sub_step < 0:
        raise ValueError(f"sub_step must be a non-negative int (got {sub_step!r})")
    if not isinstance(role, str) or not role:
        raise ValueError(f"role must be a non-empty str (got {role!r})")
    payload = OR.canonical_json(
        [SUBSTEP_SEED_DOMAIN, run_seed, agent_id, period, call_number, sub_step, role]
    )
    val = int.from_bytes(hashlib.sha256(payload).digest()[:4], "big")
    return (val & 0x7FFFFFFF) if rule == "call-identity-v1-int31" else val


def urllib_transport(
    url: str,
    body_bytes: bytes,
    headers: dict,
    key: Optional[str],
    timeout_s: float,
) -> "tuple[Optional[int], bytes]":
    """Off-argv HTTPS POST transport using stdlib `urllib.request`.

    Refuses execution inside CI (`augment.sealed.is_ci_run`), never places the API key on argv
    or plaintext disk, and scrubs the key from any error message.
    """
    from augment.sealed import SealedBackendRefused, is_ci_run

    if is_ci_run():
        raise SealedBackendRefused("live OpenRouter transport is refused in CI (is_ci_run() == True)")
    if not key:
        raise OR.BackendError("OPENROUTER_API_KEY is not set")
    if not url.startswith("https://"):
        raise OR.ProfileMismatch("only https:// URLs are permitted for OpenRouter transport")

    req_headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    for k, v in headers.items():
        if k not in OR.ALLOWED_HEADERS:
            raise OR.ProfileMismatch(f"disallowed header {k!r}")
        req_headers[k] = v

    req = urllib.request.Request(url, data=body_bytes, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return getattr(resp, "status", 200), resp.read()
    except urllib.error.HTTPError as exc:
        try:
            err_body = exc.read()
        except Exception:
            err_body = b""
        return exc.code, err_body
    except Exception as exc:
        raise OR.BackendError(OR.scrub(f"urllib {type(exc).__name__}: {exc}", key)[:240]) from None


def _validate_profile(profile: dict) -> dict:
    """Validate a closed `CHAT_PROFILE_KEYS` dict (strict Python ints, no unknown keys)."""
    if not isinstance(profile, dict):
        raise OR.ProfileMismatch("profile must be a JSON object")
    extra = set(profile) - OR.CHAT_PROFILE_KEYS
    if extra:
        raise OR.ProfileMismatch(f"unknown profile keys: {sorted(extra)}")
    for req in ("provider", "slug", "max_tokens"):
        if req not in profile:
            raise OR.ProfileMismatch(f"profile missing required key {req!r}")
    if not isinstance(profile["provider"], str) or not profile["provider"].strip():
        raise OR.ProfileMismatch("profile 'provider' must be a non-empty string")
    if not isinstance(profile["slug"], str) or "/" not in profile["slug"]:
        raise OR.ProfileMismatch("profile 'slug' must be 'owner/model'")
    if not _is_strict_int(profile["max_tokens"]) or profile["max_tokens"] < 1:
        raise OR.ProfileMismatch("profile 'max_tokens' must be a positive int")

    for k, (lo, hi) in OR._SAMPLING_RANGE.items():
        v = profile.get(k)
        if v is not None:
            if not _is_strict_number(v) or not (lo <= float(v) <= hi):
                raise OR.ProfileMismatch(f"profile {k!r} out of range [{lo}, {hi}]")
    top_k = profile.get("top_k")
    if top_k is not None and (not _is_strict_int(top_k) or top_k < 1):
        raise OR.ProfileMismatch("profile 'top_k' must be a positive int")

    reasoning = profile.get("reasoning")
    if reasoning is not None:
        if not isinstance(reasoning, dict):
            raise OR.ProfileMismatch("profile 'reasoning' must be an object or null")
        bad_r = set(reasoning) - OR.REASONING_KEYS
        if bad_r:
            raise OR.ProfileMismatch(f"unknown reasoning keys: {sorted(bad_r)}")
        if "effort" in reasoning and reasoning["effort"] not in OR.REASONING_EFFORTS:
            raise OR.ProfileMismatch(f"unknown reasoning.effort {reasoning['effort']!r}")
        if "max_tokens" in reasoning and (not _is_strict_int(reasoning["max_tokens"]) or reasoning["max_tokens"] < 0):
            raise OR.ProfileMismatch("reasoning.max_tokens must be a non-negative int")
        for bk in ("exclude", "enabled"):
            if bk in reasoning and not isinstance(reasoning[bk], bool):
                raise OR.ProfileMismatch(f"reasoning.{bk} must be a bool")

    seed_policy = profile.get("seed_policy")
    if seed_policy is not None:
        if not isinstance(seed_policy, dict) or set(seed_policy) != {"rule"}:
            raise OR.ProfileMismatch("profile 'seed_policy' must be {'rule': ...}")
        if seed_policy["rule"] not in OR.SEED_RULES:
            raise OR.ProfileMismatch(f"unknown seed_policy rule {seed_policy['rule']!r}")

    return json.loads(json.dumps(profile, allow_nan=False))


def _validate_tools(tools: Optional[list], tool_choice: Optional[str]) -> "tuple[Optional[list], Optional[str]]":
    if tools is None:
        if tool_choice is not None:
            raise OR.ProfileMismatch("tool_choice cannot be set when tools is None")
        return None, None
    if not isinstance(tools, list):
        raise OR.ProfileMismatch("tools must be a list")
    cleaned = json.loads(json.dumps(tools, allow_nan=False))
    seen: set[str] = set()
    for i, t in enumerate(cleaned):
        if not isinstance(t, dict) or t.get("type") != "function":
            raise OR.ProfileMismatch(f"tools[{i}] must be a function tool definition")
        fn = t.get("function")
        if not isinstance(fn, dict) or not isinstance(fn.get("name"), str) or not fn["name"]:
            raise OR.ProfileMismatch(f"tools[{i}].function.name must be a non-empty string")
        if fn["name"] in seen:
            raise OR.ProfileMismatch(f"duplicate tool name {fn['name']!r}")
        seen.add(fn["name"])
    if cleaned:
        tc = "auto" if tool_choice is None else tool_choice
        if tc not in ("auto", "none", "required"):
            raise OR.ProfileMismatch(f"unsupported tool_choice {tc!r}")
        return cleaned, tc
    return None, None


def validate_messages(messages: list[dict], *, expected_system: Optional[str] = None) -> list[dict]:
    """Validate allowlisted roles, role transitions, and pinned system prompt before transport."""
    if not isinstance(messages, list) or not messages:
        raise OR.ProfileMismatch("messages must be a non-empty list")
    out: list[dict] = []
    pending_tool_ids: set[str] = set()

    for idx, msg in enumerate(messages):
        if not isinstance(msg, dict):
            raise OR.ProfileMismatch(f"messages[{idx}] must be an object")
        role = msg.get("role")
        if role not in ALLOWED_ROLES:
            raise OR.ProfileMismatch(f"messages[{idx}] has disallowed role {role!r}")

        if role == "system":
            if idx != 0:
                raise OR.ProfileMismatch("system message is only permitted at messages[0]")
            content = msg.get("content")
            if not isinstance(content, str):
                raise OR.ProfileMismatch("system message content must be a string")
            if expected_system is not None and content != expected_system:
                raise OR.ProfileMismatch("system message does not match pinned system prompt")
            out.append({"role": "system", "content": content})
            continue

        if idx == 0 and expected_system is not None:
            raise OR.ProfileMismatch("pinned system prompt missing at messages[0]")

        if role == "user":
            if pending_tool_ids:
                raise OR.ProfileMismatch("user message cannot interrupt unresolved tool_calls")
            content = msg.get("content")
            if not isinstance(content, str):
                raise OR.ProfileMismatch(f"messages[{idx}] user content must be a string")
            out.append({"role": "user", "content": content})
            continue

        if role == "assistant":
            if pending_tool_ids:
                raise OR.ProfileMismatch("assistant message cannot interrupt unresolved tool_calls")
            content = msg.get("content")
            if content is not None and not isinstance(content, str):
                raise OR.ProfileMismatch(f"messages[{idx}] assistant content must be str or null")
            item: dict[str, Any] = {"role": "assistant", "content": content}
            tcs = msg.get("tool_calls")
            if tcs is not None:
                if not isinstance(tcs, list) or not tcs:
                    raise OR.ProfileMismatch(f"messages[{idx}] assistant tool_calls must be non-empty list")
                cleaned_tcs = []
                for tc in tcs:
                    if not isinstance(tc, dict) or tc.get("type") != "function":
                        raise OR.ProfileMismatch(f"messages[{idx}] malformed tool_call entry")
                    tc_id = tc.get("id")
                    fn = tc.get("function")
                    if not isinstance(tc_id, str) or not tc_id or not isinstance(fn, dict):
                        raise OR.ProfileMismatch(f"messages[{idx}] tool_call missing id/function")
                    if not isinstance(fn.get("name"), str) or not isinstance(fn.get("arguments"), str):
                        raise OR.ProfileMismatch(f"messages[{idx}] tool_call function requires str name/arguments")
                    pending_tool_ids.add(tc_id)
                    cleaned_tcs.append({
                        "id": tc_id,
                        "type": "function",
                        "function": {"name": fn["name"], "arguments": fn["arguments"]},
                    })
                item["tool_calls"] = cleaned_tcs
            out.append(item)
            continue

        if role == "tool":
            tc_id = msg.get("tool_call_id")
            content = msg.get("content")
            if not isinstance(tc_id, str) or tc_id not in pending_tool_ids:
                raise OR.ProfileMismatch(f"messages[{idx}] tool message has unmatched tool_call_id {tc_id!r}")
            if not isinstance(content, str):
                raise OR.ProfileMismatch(f"messages[{idx}] tool content must be a string")
            pending_tool_ids.remove(tc_id)
            out.append({"role": "tool", "tool_call_id": tc_id, "content": content})

    if pending_tool_ids:
        raise OR.ProfileMismatch(f"unresolved tool_calls remaining before transport: {sorted(pending_tool_ids)}")
    if out[-1]["role"] not in ("user", "tool"):
        raise OR.ProfileMismatch(f"last message role must be 'user' or 'tool' (got {out[-1]['role']!r})")
    return out


class MultiTurnChatBackend:
    """Sealed multi-turn + tools chat backend over OpenRouter.

    Holds frozen settings bytes at construction and compares every outgoing request's non-message
    envelope against those frozen bytes before touching the transport.
    """

    __slots__ = (
        "_profile",
        "_snapshot",
        "_endpoint",
        "_tier_floor",
        "_key",
        "_transport",
        "_timeout",
        "_tools",
        "_tool_choice",
        "_team_profile_sha256",
        "_settings",
        "_headers",
        "_frozen",
        "_params_digest",
        "_context_digest",
        "_run_seed",
        "_ident",
    )

    URL = OR.CHAT_URL

    def __init__(
        self,
        profile: dict,
        *,
        snapshot: Optional[dict] = None,
        snapshot_dir: pathlib.Path = OR.SNAPSHOT_DIR,
        key: Optional[str] = None,
        transport: Optional[OR.Transport] = None,
        timeout_s: float = 60.0,
        tools: Optional[list] = None,
        tool_choice: Optional[str] = None,
        team_profile_sha256: Optional[str] = None,
    ) -> None:
        self._profile = _validate_profile(profile)
        self._snapshot = (
            json.loads(json.dumps(snapshot, allow_nan=False))
            if snapshot is not None
            else OR.load_snapshot(self._profile["slug"], directory=snapshot_dir)
        )
        self._endpoint = OR.pinned_endpoint(OR.snapshot_data(self._snapshot), self._profile["provider"])
        self._tier_floor = OR.endpoint_tier_floor(self._snapshot, self._profile["provider"])
        self._key = key
        self._transport = transport if transport is not None else urllib_transport
        self._timeout = float(timeout_s)
        self._tools, self._tool_choice = _validate_tools(tools, tool_choice)
        if team_profile_sha256 is not None and (
            not isinstance(team_profile_sha256, str) or len(team_profile_sha256) != 64
        ):
            raise OR.ProfileMismatch("team_profile_sha256 must be a 64-char hex digest")
        self._team_profile_sha256 = team_profile_sha256
        self._run_seed: Any = None
        self._ident = id(self)

        self._check_endpoint_support()
        self._settings = self._build_settings()
        self._headers = dict(OR.METADATA_HEADER)
        self._frozen = self._canonical_envelope(self.URL, self._settings, self._headers, self._profile.get("seed_policy"))
        self._params_digest = _sha256_bytes(self._frozen)
        self._context_digest = _sha256_bytes(OR.canonical_json(self._context()))

    def __repr__(self) -> str:
        return (
            f"MultiTurnChatBackend(slug={self._profile['slug']!r}, "
            f"provider={self._profile['provider']!r}, "
            f"params_digest={self._params_digest[:12]!r})"
        )

    def _check_endpoint_support(self) -> None:
        sup = set(self._endpoint.get("supported_parameters") or [])
        for k in OR.SAMPLING_KEYS:
            if self._profile.get(k) is not None and k not in sup:
                raise OR.ProfileMismatch(f"{self._endpoint.get('tag')} does not support parameter {k!r}")
        if self._profile.get("reasoning") is not None and "reasoning" not in sup:
            raise OR.ProfileMismatch(f"{self._endpoint.get('tag')} does not support 'reasoning'")
        if self._profile.get("seed_policy") is not None and "seed" not in sup:
            raise OR.ProfileMismatch(f"{self._endpoint.get('tag')} does not support 'seed'")
        cap = self._endpoint.get("max_completion_tokens")
        if _is_strict_int(cap) and self._profile["max_tokens"] > cap:
            raise OR.ProfileMismatch("max_tokens exceeds pinned endpoint max_completion_tokens")
        if self._tools:
            if "tools" not in sup:
                raise OR.ProfileMismatch(f"{self._endpoint.get('tag')} does not support 'tools'")
            if self._tool_choice is not None and "tool_choice" not in sup:
                raise OR.ProfileMismatch(f"{self._endpoint.get('tag')} does not support 'tool_choice'")

    def _build_settings(self) -> dict:
        provider_slug = str(self._endpoint.get("tag", self._profile["provider"])).split("/")[0]
        s: dict[str, Any] = {
            "model": self._profile["slug"],
            "max_tokens": self._profile["max_tokens"],
            "provider": {
                "order": [provider_slug],
                "allow_fallbacks": False,
                "require_parameters": True,
            },
        }
        for k in OR.SAMPLING_KEYS:
            if self._profile.get(k) is not None:
                s[k] = self._profile[k]
        if self._profile.get("reasoning") is not None:
            s["reasoning"] = json.loads(json.dumps(self._profile["reasoning"], allow_nan=False))
        if self._tools:
            s["tools"] = json.loads(json.dumps(self._tools, allow_nan=False))
            s["tool_choice"] = self._tool_choice
        return s

    @staticmethod
    def _canonical_envelope(url: str, settings: dict, headers: dict, seed_policy: Optional[dict]) -> bytes:
        return OR.canonical_json({
            "url": url,
            "settings": settings,
            "headers": headers,
            "seed_policy": seed_policy,
        })

    def _context(self) -> dict:
        ctx: dict[str, Any] = {
            "snapshot_sha256": _sha256_bytes(OR.canonical_json(self._snapshot)),
            "endpoint_tags": [self._endpoint.get("tag")],
            "quantizations": [self._endpoint.get("quantization")],
            "openrouter_module_sha256": OR._MODULE_SHA256,
            "multiturn_module_sha256": _MULTITURN_MODULE_SHA256,
        }
        if self._team_profile_sha256 is not None:
            ctx["team_profile_sha256"] = self._team_profile_sha256
        return ctx

    @property
    def params_digest(self) -> str:
        return self._params_digest

    @property
    def context_digest(self) -> str:
        return self._context_digest

    def effective_settings(self) -> dict:
        out: dict[str, Any] = {
            "url": self.URL,
            "settings": json.loads(json.dumps(self._settings)),
            "headers": dict(self._headers),
            "params_digest": self._params_digest,
            "context_digest": self._context_digest,
            "run_seed": self._run_seed,
        }
        if self._team_profile_sha256 is not None:
            out["team_profile_sha256"] = self._team_profile_sha256
        return out

    def bind_run(self, run_seed: Any) -> None:
        self._run_seed = run_seed

    @contextmanager
    def call_identity(self, agent_id: Any, period: int, call_number: int):
        bound = dict(_MULTITURN_CALL_IDENTITY.get())
        bound[self._ident] = (agent_id, period, call_number)
        token = _MULTITURN_CALL_IDENTITY.set(bound)
        try:
            yield
        finally:
            _MULTITURN_CALL_IDENTITY.reset(token)

    def _seed_for_substep(self, sub_step: int, role: str) -> "tuple[Optional[int], Optional[tuple]]":
        policy = self._profile.get("seed_policy")
        if policy is None:
            return None, None
        ident = _MULTITURN_CALL_IDENTITY.get().get(self._ident)
        if self._run_seed is None or ident is None:
            raise OR.ProfileMismatch(
                "profile has seed_policy but no run_seed / call_identity is bound (bind_run + call_identity)"
            )
        return substep_call_seed(self._run_seed, *ident, sub_step=sub_step, role=role, rule=policy["rule"]), ident

    def _check_tier(self, body: dict, *, per_request_tokens: Optional[int] = None) -> None:
        # Count UTF-8 bytes of all messages (including system) + tools JSON as a conservative upper bound on tokens.
        n_bytes = len(json.dumps(body["messages"], ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        if "tools" in body:
            n_bytes += len(json.dumps(body["tools"], ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        if self._tier_floor is not None and (n_bytes + OR.TIER_MARGIN_TOKENS) >= self._tier_floor:
            raise OR.ProfileMismatch(
                f"request payload ({n_bytes} UTF-8 bytes + {OR.TIER_MARGIN_TOKENS} margin) could reach "
                f"pinned endpoint long-prompt tier floor {self._tier_floor} (no call made)"
            )
        if per_request_tokens is not None and _is_strict_int(per_request_tokens):
            # Conservative check: UTF-8 bytes // 4 cannot exceed per_request_tokens if full bytes <= per_request_tokens * 4;
            # enforce strict byte <= per_request_tokens * 4 upper bound so clearly oversized prompts fail closed.
            if n_bytes > per_request_tokens * 4:
                raise OR.ProfileMismatch(
                    f"request payload ({n_bytes} UTF-8 bytes) exceeds per_request_tokens budget ({per_request_tokens})"
                )

    def _resolve_key(self) -> Optional[str]:
        return self._key if self._key is not None else os.environ.get("OPENROUTER_API_KEY")

    def _parse_response(self, data: dict, nbytes: int, key: Optional[str], *, seed: Optional[int], sub_step: int, role: str) -> Reply:
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise OR.BackendError("API response missing choices[0]")
        ch0 = choices[0]
        msg = ch0.get("message")
        if not isinstance(msg, dict):
            raise OR.BackendError("API response missing choices[0].message")

        raw_content = msg.get("content")
        text = raw_content if isinstance(raw_content, str) else ""

        # Parse tool_calls if present.
        raw_tcs = msg.get("tool_calls") or []
        tool_calls: list[dict] = []
        if isinstance(raw_tcs, list):
            for tc in raw_tcs:
                if not isinstance(tc, dict):
                    continue
                fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
                tool_calls.append({
                    "id": tc.get("id"),
                    "name": fn.get("name"),
                    "arguments": fn.get("arguments"),
                })

        # Token & cost accounting: omit unreported or invalid numeric fields (never null/0).
        meta: dict[str, Any] = {
            "params_digest": self._params_digest,
            "context_digest": self._context_digest,
            "request_bytes": nbytes,
            "sub_step": sub_step,
            "role": role,
            "tool_calls": tool_calls,
        }
        if self._team_profile_sha256 is not None:
            meta["team_profile_sha256"] = self._team_profile_sha256
        if seed is not None:
            meta["seed"] = seed
        # The model and provider the reply reports (E-LLM-01): the served provider from openrouter_metadata (the
        # request carries METADATA_HEADER), as the chat backend records it; omitted when unreported.
        served = OR.served_provider(data)
        if isinstance(served, str) and served:
            meta["provider"] = served
        if isinstance(data.get("model"), str) and data.get("model"):
            meta["model"] = data["model"]

        for fk in ("finish_reason", "native_finish_reason"):
            fv = ch0.get(fk)
            if isinstance(fv, str) and fv:
                meta[fk] = OR.scrub(fv, key)

        gen_id = data.get("id")
        if isinstance(gen_id, str) and gen_id:
            meta["generation_id"] = "***" if (key and key in gen_id) else gen_id

        # Reasoning presence (fail-closed boolean).
        reasoning_present = bool(msg.get("reasoning")) or ("<think" in text)
        usage = data.get("usage")
        invalid: list[str] = []
        if isinstance(usage, dict):
            for src_key, dst_key in (
                ("prompt_tokens", "prompt_tokens"),
                ("completion_tokens", "completion_tokens"),
            ):
                if src_key in usage and usage[src_key] is not None:
                    v = usage[src_key]
                    if _is_strict_int(v) and v >= 0:
                        meta[dst_key] = v
                    else:
                        invalid.append(dst_key)

            # Reasoning tokens: either top-level or nested under completion_tokens_details.
            rt = usage.get("reasoning_tokens")
            if rt is None and isinstance(usage.get("completion_tokens_details"), dict):
                rt = usage["completion_tokens_details"].get("reasoning_tokens")
            if rt is not None:
                if _is_strict_int(rt) and rt >= 0:
                    meta["reasoning_tokens"] = rt
                    if rt > 0:
                        reasoning_present = True
                else:
                    invalid.append("reasoning_tokens")

            # Optional cached_prompt_tokens (nested under prompt_tokens_details.cached_tokens or top-level).
            ct = usage.get("cached_prompt_tokens")
            if ct is None and isinstance(usage.get("prompt_tokens_details"), dict):
                ct = usage["prompt_tokens_details"].get("cached_tokens")
            if ct is not None:
                if _is_strict_int(ct) and ct >= 0:
                    meta["cached_prompt_tokens"] = ct
                else:
                    invalid.append("cached_prompt_tokens")

            if "cost" in usage and usage["cost"] is not None:
                c = usage["cost"]
                if _is_strict_number(c) and float(c) >= 0:
                    meta["cost"] = float(c)
                else:
                    invalid.append("cost")

        meta["reasoning_present"] = reasoning_present
        if invalid:
            meta["usage_invalid"] = sorted(set(invalid))

        # Tier breach post-check (matching openrouter.py).
        pt = meta.get("prompt_tokens")
        if self._tier_floor is not None and _is_strict_int(pt) and pt >= self._tier_floor:
            del meta["prompt_tokens"]
            meta["usage_invalid"] = sorted(set(meta.get("usage_invalid") or ()) | {"prompt_tokens"})
            meta["tier_breach"] = {"prompt_tokens": pt, "tier_floor": self._tier_floor}

        return Reply(text, meta=meta)

    def answer_messages(
        self,
        messages: list[dict],
        *,
        sub_step: int = 0,
        role: str = "orchestrator",
        expected_system: Optional[str] = None,
        sampling: object = None,
        per_request_tokens: Optional[int] = None,
    ) -> Reply:
        """Send a sealed multi-turn request and return a `Reply` with parsed `tool_calls` and accounting `meta`."""
        if sampling:
            raise OR.ProfileMismatch("per-handle sampling override is refused: the frozen profile is authoritative")
        clean_messages = validate_messages(messages, expected_system=expected_system)
        seed, _ident = self._seed_for_substep(sub_step, role)

        body = json.loads(json.dumps(self._settings))
        body["messages"] = clean_messages
        if seed is not None:
            body["seed"] = seed

        # Verify seal before touching transport: strip messages & seed and compare envelope bytes.
        envelope_settings = {k: v for k, v in body.items() if k not in ("messages", "seed")}
        if self._canonical_envelope(self.URL, envelope_settings, self._headers, self._profile.get("seed_policy")) != self._frozen:
            raise OR.ProfileMismatch("outgoing request settings differ from frozen seal (no call made)")

        self._check_tier(body, per_request_tokens=per_request_tokens)

        raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        key = self._resolve_key()
        if key and any(key in k or key in v for k, v in self._headers.items()):
            raise OR.ProfileMismatch("request headers contain key; refused (no call made)")

        try:
            status, out = self._transport(self.URL, raw, dict(self._headers), key, self._timeout)
        except OR.BackendError as exc:
            raise OR.BackendError(OR.scrub(str(exc), key)) from None
        except Exception as exc:
            raise OR.BackendError(f"transport {type(exc).__name__}: {OR.scrub(str(exc), key)[:160]}") from None

        try:
            data = json.loads(out.decode("utf-8") if isinstance(out, (bytes, bytearray)) else out)
        except (ValueError, UnicodeDecodeError):
            raise OR.BackendError(f"HTTP {status}: response is not JSON") from None
        if not isinstance(data, dict):
            raise OR.BackendError(f"HTTP {status}: response is not a JSON object")
        if data.get("error") is not None or (status is not None and status != 200):
            err = data.get("error")
            code = err.get("code") if isinstance(err, dict) else None
            emsg = err.get("message") if isinstance(err, dict) else err
            raise OR.BackendError(OR.scrub(f"HTTP {status}: API error {code}: {emsg}", key)[:300])

        return self._parse_response(data, len(raw), key, seed=seed, sub_step=sub_step, role=role)
