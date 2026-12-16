"""augment.backends.agentteams_runner — Phase 1 `baseagent.agentteams-runner/v1` ModelBackend.

Experimental (`STABILITY.md` "Not covered"). Drives a frozen, SHA-256-verified `agentteams`
canonical export behind `baseAgent`'s `ModelBackend` / `CapabilityManager` mediation seam.

Preserved invariants:
  * Zero edits to `baseagent/` core, `augment/manager.py`, `augment/backends/openrouter.py`,
    `augment/backends/__init__.py`, or `augment/sealed.py`.
  * Stdlib-only (`baseagent/checks/_schema.py` + `augment/backends/openrouter_multiturn.py`).
  * `AgentTeamsRunnerBackend` holds NO credential slot (`__slots__` omits API keys).
  * Delegates NEVER hold tools (`delegates_have_tools: false`).
  * All Tier-6 simulation inputs and external tool results are wrapped in `<{state_tag}>…</{state_tag}>`
    with literal closing-tag escaping (C-4).
  * All relative paths are anchored to `base_dir`, checked against hidden dot-segments/traversal,
    opened single-fd with `O_NOFOLLOW`, and SHA-256 verified on the exact bytes read (CWE-367).
"""
from __future__ import annotations

import contextvars
import hashlib
import json
import os
import pathlib
import re
import stat
import time
import uuid
from contextlib import contextmanager
from typing import Any, Callable, Optional

from augment.backends import openrouter as OR
from augment.backends.openrouter_multiturn import MultiTurnChatBackend
from augment.backends.reply import Reply
from baseagent.checks import _schema

__all__ = [
    "AgentTeamsRunnerBackend",
    "ScriptedMultiTurnBackend",
    "RunnerConfigError",
    "validate_runner_config",
    "frame_tier6_data",
    "DELEGATE_TOOL_NAME",
]

DELEGATE_TOOL_NAME = "delegate"
_REL_PATH_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]*(/[A-Za-z0-9._-]+)*\Z")
_DOT_SEG_RE = re.compile(r"(^|/)\.[^/]*")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}\Z")
_AT_AGENT_RE = re.compile(r"(?<![A-Za-z0-9_-])@([a-z0-9][a-z0-9-]{0,63})(?![A-Za-z0-9_-])")
_SECTION_RE_TMPL = r"<!--\s*AGENTTEAMS:BEGIN\s+{sid}\b[^>]*-->.*?<!--\s*AGENTTEAMS:END\s+{sid}\s*-->"
_RUNNER_CALL_IDENTITY: "contextvars.ContextVar[dict]" = contextvars.ContextVar(
    "agentteams_runner_call_identity", default={}
)


class RunnerConfigError(OR.ProfileMismatch):
    """Fail-closed configuration, integrity, confinement, or semantic validation error."""


def _is_strict_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _check_rel_path(rel: str, label: str) -> str:
    if not isinstance(rel, str) or not _REL_PATH_RE.match(rel) or _DOT_SEG_RE.search(rel):
        raise RunnerConfigError(f"invalid relative path for {label!r}: {rel!r}")
    return rel


def _open_confined_dir(root: pathlib.Path, rel_dir: str, label: str) -> pathlib.Path:
    """Resolve `rel_dir` under `root`, rejecting symlinks, hidden segments, and escapes."""
    _check_rel_path(rel_dir, label)
    root_real = root.resolve(strict=True)
    cur = root_real
    for part in rel_dir.split("/"):
        if part in ("", ".", "..") or part.startswith("."):
            raise RunnerConfigError(f"disallowed path segment {part!r} in {label!r}")
        nxt = cur / part
        if nxt.is_symlink():
            raise RunnerConfigError(f"symlink rejected in {label!r}: {nxt.name!r}")
        if not nxt.is_dir():
            raise RunnerConfigError(f"directory not found for {label!r}: {rel_dir!r}")
        cur = nxt
    resolved = cur.resolve(strict=True)
    try:
        resolved.relative_to(root_real)
    except ValueError:
        raise RunnerConfigError(f"path escapes anchor root for {label!r}: {rel_dir!r}") from None
    return resolved


def _read_confined_bytes(
    root: pathlib.Path,
    rel_path: str,
    label: str,
    *,
    expected_sha256: Optional[str] = None,
) -> bytes:
    """Open `rel_path` under `root` single-fd with `O_NOFOLLOW`, verifying regular file & SHA-256."""
    _check_rel_path(rel_path, label)
    root_real = root.resolve(strict=True)
    parts = rel_path.split("/")
    cur = root_real
    for part in parts[:-1]:
        if part in ("", ".", "..") or part.startswith("."):
            raise RunnerConfigError(f"disallowed path segment {part!r} in {label!r}")
        nxt = cur / part
        if nxt.is_symlink():
            raise RunnerConfigError(f"symlink directory rejected in {label!r}: {part!r}")
        if not nxt.is_dir():
            raise RunnerConfigError(f"missing parent directory for {label!r}: {rel_path!r}")
        cur = nxt

    leaf = parts[-1]
    if leaf in ("", ".", "..") or leaf.startswith("."):
        raise RunnerConfigError(f"disallowed file name {leaf!r} in {label!r}")
    target = cur / leaf

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(os.fspath(target), flags)
    except OSError as exc:
        raise RunnerConfigError(f"cannot safely open {label!r} ({rel_path!r}): {type(exc).__name__}") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise RunnerConfigError(f"{label!r} ({rel_path!r}) is not a regular file")
        # Confirm resolved path stays inside root_real.
        try:
            target.resolve(strict=True).relative_to(root_real)
        except ValueError:
            raise RunnerConfigError(f"{label!r} ({rel_path!r}) escapes anchor root") from None
        chunks: list[bytes] = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        data = b"".join(chunks)
    finally:
        os.close(fd)

    if expected_sha256 is not None:
        actual = _sha256_bytes(data)
        if actual != expected_sha256:
            raise RunnerConfigError(
                f"SHA-256 mismatch for {label!r} ({rel_path!r}): expected {expected_sha256}, got {actual}"
            )
    return data


def frame_tier6_data(text: str, state_tag: str) -> str:
    """Wrap untrusted Tier-6 simulation input or tool output in `<{state_tag}>…</{state_tag}>`.

    Neutralizes any literal closing tag `</{state_tag}>` (case-insensitive) inside `text` so
    untrusted content cannot break out of the data frame (C-4).
    """
    if not isinstance(text, str):
        text = str(text)
    closing_pat = re.compile(rf"</\s*{re.escape(state_tag)}\s*>", re.IGNORECASE)
    safe_text = closing_pat.sub(f"&lt;/{state_tag}&gt;", text)
    return f"<{state_tag}>\n{safe_text}\n</{state_tag}>"


def _check_strict_ints(cfg: dict) -> None:
    """Reject Python `bool` and integer-valued `float` (e.g. `2.0`) on every integer schema field."""
    caps = cfg["caps"]
    for k in ("max_depth", "max_children", "max_internal_calls", "per_request_tokens", "provider_retries"):
        if not _is_strict_int(caps[k]):
            raise RunnerConfigError(f"caps.{k} must be a strict int (got {type(caps[k]).__name__})")
    if "deliberation" in cfg:
        delib = cfg["deliberation"]
        if not _is_strict_int(delib["critics_per_turn"]):
            raise RunnerConfigError("deliberation.critics_per_turn must be a strict int")
        sel = delib["selector"]
        if sel["kind"] == "catalog-enum-v1":
            for k in ("max_specialists", "max_skills"):
                if not _is_strict_int(sel[k]):
                    raise RunnerConfigError(f"deliberation.selector.{k} must be a strict int")
    inner = cfg["inner_backend"]
    if inner["kind"] == "sealed" and isinstance(inner["profile"], dict):
        prof = inner["profile"]
        if not _is_strict_int(prof["max_tokens"]):
            raise RunnerConfigError("inner_backend.profile.max_tokens must be a strict int")
        if prof.get("top_k") is not None and not _is_strict_int(prof["top_k"]):
            raise RunnerConfigError("inner_backend.profile.top_k must be a strict int")
        if isinstance(prof.get("reasoning"), dict) and "max_tokens" in prof["reasoning"]:
            if not _is_strict_int(prof["reasoning"]["max_tokens"]):
                raise RunnerConfigError("inner_backend.profile.reasoning.max_tokens must be a strict int")


def validate_runner_config(cfg: dict) -> dict:
    """Validate a `baseagent.agentteams-runner/v1` config against schema + all spec §3 semantic rules."""
    if not isinstance(cfg, dict):
        raise RunnerConfigError("runner config must be a JSON object")
    schema = _schema.load_schema("agentteams-runner")
    errors = list(_schema.iter_errors(cfg, schema))
    if errors:
        fmt = "; ".join(f"{e[0]}: {e[1]}" if isinstance(e, tuple) else str(e) for e in errors[:5])
        raise RunnerConfigError(f"schema validation failed: {fmt}")

    _check_strict_ints(cfg)

    mode = cfg["mode"]
    team = cfg["team"]
    caps = cfg["caps"]
    acct = cfg["accounting"]
    orch = team["orchestrator"]
    delegates = team["delegates"]

    if team["environment"] == "non-repo" and team["cuts"]:
        raise RunnerConfigError("team.environment == 'non-repo' requires team.cuts == []")

    if orch in delegates:
        raise RunnerConfigError(f"team.orchestrator {orch!r} must not appear in team.delegates")

    for cut in team["cuts"]:
        if cut["kind"] == "agent-body" and cut["source"] == f"agent:{orch}":
            raise RunnerConfigError(f"agent-body cut cannot target orchestrator {orch!r}")

    if mode == "one":
        if delegates or caps["max_depth"] != 0 or caps["max_children"] != 0 or "deliberation" in cfg:
            raise RunnerConfigError(
                "mode='one' requires delegates=[], max_depth=0, max_children=0, and no deliberation block"
            )
    elif mode == "clones":
        if delegates or caps["max_depth"] != 1 or caps["max_children"] < 1 or "deliberation" in cfg:
            raise RunnerConfigError(
                "mode='clones' requires delegates=[], max_depth=1, max_children>=1, and no deliberation block"
            )
    elif mode == "clones-delib":
        if delegates or caps["max_depth"] != 1 or caps["max_children"] < 1 or "deliberation" not in cfg:
            raise RunnerConfigError(
                "mode='clones-delib' requires delegates=[], max_depth=1, max_children>=1, and deliberation block"
            )
    elif mode == "team-voluntary":
        if not delegates or caps["max_depth"] != 1 or caps["max_children"] < 1:
            raise RunnerConfigError(
                "mode='team-voluntary' requires non-empty delegates, max_depth=1, and max_children>=1"
            )
    elif mode == "team-delib":
        if not delegates or caps["max_depth"] != 1 or caps["max_children"] < 1 or "deliberation" not in cfg:
            raise RunnerConfigError(
                "mode='team-delib' requires non-empty delegates, max_depth=1, max_children>=1, and deliberation block"
            )

    if "deliberation" in cfg:
        delib = cfg["deliberation"]
        if delib["critics_per_turn"] > caps["max_children"]:
            raise RunnerConfigError("deliberation.critics_per_turn cannot exceed caps.max_children")
        sel = delib["selector"]
        if sel["kind"] == "fixed":
            fixed = sel["fixed_delegates"]
            if delib["critics_per_turn"] > len(fixed):
                raise RunnerConfigError("deliberation.critics_per_turn cannot exceed len(fixed_delegates)")
            if mode == "team-delib":
                unknown = [s for s in fixed if s not in delegates]
                if unknown:
                    raise RunnerConfigError(f"fixed_delegates not in team.delegates: {unknown}")
            elif mode == "clones-delib":
                bad = [s for s in fixed if s != orch]
                if bad:
                    raise RunnerConfigError(f"clones-delib fixed_delegates must equal orchestrator {orch!r}: {bad}")
        elif sel["kind"] == "catalog-enum-v1":
            if delib["critics_per_turn"] > sel["max_specialists"]:
                raise RunnerConfigError("deliberation.critics_per_turn cannot exceed selector.max_specialists")

    if caps["max_internal_calls"] < 1 + caps["max_children"]:
        raise RunnerConfigError("caps.max_internal_calls must be >= 1 + caps.max_children")
    if float(caps["delegation_reserve_s"]) >= float(caps["deadline_s"]):
        raise RunnerConfigError("caps.delegation_reserve_s must be < caps.deadline_s")

    if acct["record_internal_transcripts"] and not acct.get("transcript_dir"):
        raise RunnerConfigError("accounting.transcript_dir is required when record_internal_transcripts is true")

    return json.loads(json.dumps(cfg, allow_nan=False))


def _parse_sha256sums(raw_bytes: bytes) -> dict[str, str]:
    """Parse standard `<64-hex>  <rel_path>` lines from SHA256SUMS."""
    entries: dict[str, str] = {}
    for lineno, line in enumerate(raw_bytes.decode("utf-8").splitlines(), start=1):
        s = line.strip()
        if not s:
            continue
        parts = s.split(None, 1)
        if len(parts) != 2:
            raise RunnerConfigError(f"malformed SHA256SUMS line {lineno}")
        digest, rel = parts[0].strip(), parts[1].strip()
        if rel.startswith("*"):
            rel = rel[1:]
        if rel.startswith("./"):
            rel = rel[2:]
        if not _SHA256_RE.match(digest):
            raise RunnerConfigError(f"invalid sha256 digest in SHA256SUMS line {lineno}")
        _check_rel_path(rel, f"SHA256SUMS[{lineno}]")
        if rel in entries:
            raise RunnerConfigError(f"duplicate entry {rel!r} in SHA256SUMS")
        entries[rel] = digest
    if not entries:
        raise RunnerConfigError("SHA256SUMS is empty")
    return entries


def _apply_cut(text: str, cut: dict) -> str:
    kind = cut["kind"]
    want = cut["sha256"]
    if kind == "agent-body":
        if _sha256_bytes(text.encode("utf-8")) != want:
            raise RunnerConfigError(f"agent-body cut SHA-256 mismatch for {cut['source']!r}")
        return ""
    if kind == "section":
        sid = re.escape(cut["section_id"])
        pat = re.compile(_SECTION_RE_TMPL.format(sid=sid), re.DOTALL)
        m = pat.search(text)
        if not m:
            raise RunnerConfigError(f"section cut {cut['section_id']!r} not found in {cut['source']!r}")
        matched = m.group(0)
        if _sha256_bytes(matched.encode("utf-8")) != want:
            raise RunnerConfigError(f"section cut SHA-256 mismatch for {cut['source']!r}:{cut['section_id']!r}")
        return text[:m.start()] + text[m.end():]
    if kind == "span":
        start_s, end_s = cut["start"], cut["end"]
        i = text.find(start_s)
        if i < 0:
            raise RunnerConfigError(f"span cut start marker not found in {cut['source']!r}")
        j = text.find(end_s, i + len(start_s))
        if j < 0:
            raise RunnerConfigError(f"span cut end marker not found in {cut['source']!r}")
        end_pos = j + len(end_s)
        matched = text[i:end_pos]
        if _sha256_bytes(matched.encode("utf-8")) != want:
            raise RunnerConfigError(f"span cut SHA-256 mismatch for {cut['source']!r}")
        return text[:i] + text[end_pos:]
    raise RunnerConfigError(f"unsupported cut kind {kind!r}")


def _load_canonical_team(cfg: dict, base_dir: pathlib.Path) -> dict[str, Any]:
    """Load and SHA-256-verify the frozen canonical export, cuts, contract, and optional catalog."""
    team = cfg["team"]
    render_dir = _open_confined_dir(base_dir, team["render_dir"], "team.render_dir")

    sums_bytes = _read_confined_bytes(
        render_dir, "SHA256SUMS", "team.SHA256SUMS", expected_sha256=team["sha256sums_sha256"]
    )
    manifest = _parse_sha256sums(sums_bytes)

    # Determine required checked subdirs.
    checked_dirs = ["canonical"]
    if team["include_skills"]:
        checked_dirs.append("skills")
    if team["include_references"]:
        checked_dirs.append("references")

    verified_files: dict[str, bytes] = {}
    for sub in checked_dirs:
        sub_path = _open_confined_dir(render_dir, sub, f"render_dir/{sub}")
        for dirpath, dirnames, filenames in os.walk(os.fspath(sub_path), followlinks=False):
            dp = pathlib.Path(dirpath)
            for dn in list(dirnames):
                if dn.startswith(".") or (dp / dn).is_symlink():
                    raise RunnerConfigError(f"disallowed hidden/symlink directory {dn!r} under {sub}/")
            for fn in filenames:
                if fn.startswith(".") or (dp / fn).is_symlink():
                    raise RunnerConfigError(f"disallowed hidden/symlink file {fn!r} under {sub}/")
                rel = (dp / fn).relative_to(render_dir).as_posix()
                if rel not in manifest:
                    raise RunnerConfigError(f"unlisted file {rel!r} in {sub}/ (not in SHA256SUMS)")
                verified_files[rel] = _read_confined_bytes(
                    render_dir, rel, f"canonical:{rel}", expected_sha256=manifest[rel]
                )

    # Also verify every manifest entry under the checked subdirs actually existed.
    for rel in manifest:
        top = rel.split("/", 1)[0]
        if top in checked_dirs and rel not in verified_files:
            raise RunnerConfigError(f"SHA256SUMS lists missing file {rel!r}")

    if "canonical/team.cai.json" not in verified_files:
        raise RunnerConfigError("canonical/team.cai.json missing from render_dir")
    try:
        cai = json.loads(verified_files["canonical/team.cai.json"].decode("utf-8"))
    except ValueError as exc:
        raise RunnerConfigError(f"canonical/team.cai.json is not valid JSON: {exc}") from None
    if not isinstance(cai, dict):
        raise RunnerConfigError("canonical/team.cai.json must be a JSON object")
    # Spec §3.4: ignore/strip source_dir (agentteams #697).
    cai.pop("source_dir", None)

    known_roster: set[str] = set()
    if isinstance(cai.get("agents"), list):
        for entry in cai["agents"]:
            if isinstance(entry, str):
                known_roster.add(entry)
            elif isinstance(entry, dict) and isinstance(entry.get("slug"), str):
                known_roster.add(entry["slug"])

    instructions = ""
    if "canonical/instructions.md" in verified_files:
        instructions = verified_files["canonical/instructions.md"].decode("utf-8")

    orch_slug = team["orchestrator"]
    active_slugs = [orch_slug] + list(team["delegates"])
    agent_bodies: dict[str, str] = {}
    for slug in active_slugs:
        rel_agent = f"canonical/agents/{slug}.md"
        if rel_agent not in verified_files:
            raise RunnerConfigError(f"missing agent spec {rel_agent!r} in canonical export")
        agent_bodies[slug] = verified_files[rel_agent].decode("utf-8")
        known_roster.add(slug)

    # Apply hash-verified cuts.
    for cut in team["cuts"]:
        src = cut["source"]
        if src == "instructions":
            instructions = _apply_cut(instructions, cut)
        elif src.startswith("agent:"):
            target_slug = src.split(":", 1)[1]
            if target_slug not in agent_bodies:
                raise RunnerConfigError(f"cut targets unloaded agent {target_slug!r}")
            agent_bodies[target_slug] = _apply_cut(agent_bodies[target_slug], cut)

    # Routing closure check (spec §3.3).
    if team["require_routing_closure"]:
        allowed_set = set(active_slugs)
        orch_text = instructions + "\n" + agent_bodies[orch_slug]
        for m in _AT_AGENT_RE.finditer(orch_text):
            mentioned = m.group(1)
            if mentioned in known_roster and mentioned not in allowed_set:
                raise RunnerConfigError(
                    f"routing closure violation: kept orchestrator text references excluded agent @{mentioned}"
                )

    contract_text = ""
    if team["contract"] is not None:
        cbytes = _read_confined_bytes(
            base_dir,
            team["contract"]["path"],
            "team.contract",
            expected_sha256=team["contract"]["sha256"],
        )
        contract_text = cbytes.decode("utf-8")

    catalog_data: Optional[dict[str, Any]] = None
    if "deliberation" in cfg and cfg["deliberation"]["selector"]["kind"] == "catalog-enum-v1":
        sel = cfg["deliberation"]["selector"]
        cat_bytes = _read_confined_bytes(
            base_dir,
            sel["catalog_path"],
            "deliberation.selector.catalog_path",
            expected_sha256=sel["catalog_sha256"],
        )
        try:
            cat = json.loads(cat_bytes.decode("utf-8"))
        except ValueError as exc:
            raise RunnerConfigError(f"catalog manifest is not valid JSON: {exc}") from None
        if not isinstance(cat, dict) or not isinstance(cat.get("specialists"), dict):
            raise RunnerConfigError("catalog manifest must be an object with a 'specialists' map")
        loaded_specs: dict[str, str] = {}
        for spec_id, spec_meta in cat["specialists"].items():
            if not isinstance(spec_meta, dict) or "path" not in spec_meta or "sha256" not in spec_meta:
                raise RunnerConfigError(f"catalog specialist {spec_id!r} must pin 'path' and 'sha256'")
            sbytes = _read_confined_bytes(
                base_dir,
                spec_meta["path"],
                f"catalog.specialist:{spec_id}",
                expected_sha256=spec_meta["sha256"],
            )
            loaded_specs[spec_id] = sbytes.decode("utf-8")
        loaded_skills: dict[str, str] = {}
        for skill_id, skill_meta in (cat.get("skills") or {}).items():
            if not isinstance(skill_meta, dict) or "path" not in skill_meta or "sha256" not in skill_meta:
                raise RunnerConfigError(f"catalog skill {skill_id!r} must pin 'path' and 'sha256'")
            kbytes = _read_confined_bytes(
                base_dir,
                skill_meta["path"],
                f"catalog.skill:{skill_id}",
                expected_sha256=skill_meta["sha256"],
            )
            loaded_skills[skill_id] = kbytes.decode("utf-8")
        catalog_data = {"specialists": loaded_specs, "skills": loaded_skills}

    # Build deterministic system prompts.
    system_prompts: dict[str, str] = {}
    for slug in active_slugs:
        parts = [p for p in (instructions.strip(), agent_bodies[slug].strip(), contract_text.strip()) if p]
        system_prompts[slug] = "\n\n".join(parts)

    profile_sha = _sha256_bytes(
        OR.canonical_json({
            "mode": cfg["mode"],
            "sha256sums_sha256": team["sha256sums_sha256"],
            "orchestrator": orch_slug,
            "delegates": team["delegates"],
            "system_prompts": system_prompts,
            "catalog_ids": sorted(catalog_data["specialists"]) if catalog_data else [],
        })
    )
    return {
        "system_prompts": system_prompts,
        "catalog": catalog_data,
        "team_profile_sha256": profile_sha,
    }


def _delegate_tool_spec(allowed_agents: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": DELEGATE_TOOL_NAME,
            "description": "Delegate a bounded advisory sub-task to an allowed team specialist (no tools).",
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "required": ["agent", "task"],
                "properties": {
                    "agent": {"type": "string", "enum": list(allowed_agents)},
                    "task": {"type": "string", "minLength": 1},
                },
            },
        },
    }


class ScriptedMultiTurnBackend:
    """Sibling offline multi-turn scripted backend (leaves `augment.sealed.ScriptedBackend` untouched).

    Replays a sequence of `scripted_turn` items (plain strings or `{"content": ..., "tool_calls": [...]}`)
    and records every call for test assertions.
    """

    __slots__ = ("_turns", "_meta", "_index", "calls")

    def __init__(self, turns: list, meta: Optional[dict] = None) -> None:
        if not isinstance(turns, list) or not turns:
            raise RunnerConfigError("scripted replies must be a non-empty list")
        self._turns = json.loads(json.dumps(turns, allow_nan=False))
        self._meta = json.loads(json.dumps(meta, allow_nan=False)) if meta is not None else {}
        self._index = 0
        self.calls: list[dict[str, Any]] = []

    def answer_messages(
        self,
        messages: list[dict],
        *,
        sub_step: int = 0,
        role: str = "orchestrator",
        expected_system: Optional[str] = None,
        sampling: object = None,
        per_request_tokens: Optional[int] = None,
        tools: Optional[list] = None,
    ) -> Reply:
        if sampling:
            raise OR.ProfileMismatch("per-handle sampling override is refused")
        if self._index >= len(self._turns):
            raise OR.BackendError("scripted multi-turn replies exhausted")
        turn = self._turns[self._index]
        self._index += 1
        self.calls.append({
            "messages": json.loads(json.dumps(messages)),
            "sub_step": sub_step,
            "role": role,
            "tools": json.loads(json.dumps(tools)) if tools is not None else None,
        })

        meta = json.loads(json.dumps(self._meta))
        meta["sub_step"] = sub_step
        meta["role"] = role
        meta.setdefault("reasoning_present", False)

        if isinstance(turn, str):
            meta["tool_calls"] = []
            return Reply(turn, meta=meta)

        text = turn.get("content") or ""
        tcs = []
        for tc in turn["tool_calls"]:
            args = tc["arguments"]
            tcs.append({
                "id": tc["id"],
                "name": tc["name"],
                "arguments": json.dumps(args, sort_keys=True, separators=(",", ":")) if isinstance(args, dict) else str(args),
            })
        meta["tool_calls"] = tcs
        return Reply(text, meta=meta)


class AgentTeamsRunnerBackend:
    """`ModelBackend` driving a frozen `agentteams` canonical export behind `CapabilityManager`.

    Holds NO credential slot (`__slots__` omits keys). Supports all 5 modes (`one`, `clones`,
    `clones-delib`, `team-voluntary`, `team-delib`) with fail-closed validation, C-4 framing,
    and strict token/cost rollup.
    """

    __slots__ = (
        "_config",
        "_base_dir",
        "_system_prompts",
        "_catalog",
        "_team_profile_sha256",
        "_inner_kind",
        "_inner_scripted",
        "_sealed_profile",
        "_sealed_snapshot",
        "_sealed_snapshot_dir",
        "_sealed_transport",
        "_sealed_orch_no_tools",
        "_sealed_orch_delegate",
        "_sealed_delegate",
        "_run_seed",
        "_cancel_check",
    )

    def __init__(
        self,
        config: dict,
        *,
        base_dir: pathlib.Path,
        snapshot: Optional[dict] = None,
        snapshot_dir: pathlib.Path = OR.SNAPSHOT_DIR,
        key: Optional[str] = None,
        transport: Optional[OR.Transport] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> None:
        self._config = validate_runner_config(config)
        self._base_dir = pathlib.Path(base_dir).resolve(strict=True)
        loaded = _load_canonical_team(self._config, self._base_dir)
        self._system_prompts: dict[str, str] = loaded["system_prompts"]
        self._catalog: Optional[dict[str, Any]] = loaded["catalog"]
        self._team_profile_sha256: str = loaded["team_profile_sha256"]
        self._run_seed: Any = None
        self._cancel_check = cancel_check

        inner = self._config["inner_backend"]
        self._inner_kind: str = inner["kind"]
        self._inner_scripted: Optional[ScriptedMultiTurnBackend] = None
        self._sealed_profile: Optional[dict] = None
        self._sealed_snapshot = snapshot
        self._sealed_snapshot_dir = snapshot_dir
        self._sealed_transport = transport
        self._sealed_orch_no_tools: Optional[MultiTurnChatBackend] = None
        self._sealed_orch_delegate: Optional[MultiTurnChatBackend] = None
        self._sealed_delegate: Optional[MultiTurnChatBackend] = None

        if self._inner_kind == "scripted":
            self._inner_scripted = ScriptedMultiTurnBackend(inner["replies"], inner.get("meta"))
        else:
            prof = inner["profile"]
            if isinstance(prof, str):
                pbytes = _read_confined_bytes(self._base_dir, prof, "inner_backend.profile")
                try:
                    prof = json.loads(pbytes.decode("utf-8"))
                except ValueError as exc:
                    raise RunnerConfigError(f"inner_backend.profile is not valid JSON: {exc}") from None
            self._sealed_profile = prof
            timeout_s = float(self._config["caps"]["deadline_s"])
            common_kw = dict(
                snapshot=snapshot,
                snapshot_dir=snapshot_dir,
                key=key,
                transport=transport,
                timeout_s=timeout_s,
                team_profile_sha256=self._team_profile_sha256,
            )
            self._sealed_orch_no_tools = MultiTurnChatBackend(prof, **common_kw)
            self._sealed_delegate = MultiTurnChatBackend(prof, **common_kw)
            allowed = self._allowed_delegate_slugs()
            if allowed and self._config["mode"] in ("clones", "team-voluntary"):
                self._sealed_orch_delegate = MultiTurnChatBackend(
                    prof, tools=[_delegate_tool_spec(allowed)], tool_choice="auto", **common_kw
                )

    def __repr__(self) -> str:
        return (
            f"AgentTeamsRunnerBackend(mode={self._config['mode']!r}, "
            f"team_profile_sha256={self._team_profile_sha256[:12]!r})"
        )

    @property
    def team_profile_sha256(self) -> str:
        return self._team_profile_sha256

    @property
    def scripted_backend(self) -> Optional[ScriptedMultiTurnBackend]:
        return self._inner_scripted

    def _allowed_delegate_slugs(self) -> list[str]:
        mode = self._config["mode"]
        if mode in ("clones", "clones-delib"):
            return [self._config["team"]["orchestrator"]]
        return list(self._config["team"]["delegates"])

    def bind_run(self, run_seed: Any) -> None:
        self._run_seed = run_seed
        for b in (self._sealed_orch_no_tools, self._sealed_orch_delegate, self._sealed_delegate):
            if b is not None:
                b.bind_run(run_seed)

    @contextmanager
    def call_identity(self, agent_id: Any, period: int, call_number: int):
        bound = dict(_RUNNER_CALL_IDENTITY.get())
        bound[id(self)] = (agent_id, period, call_number)
        tok = _RUNNER_CALL_IDENTITY.set(bound)
        backends = [b for b in (self._sealed_orch_no_tools, self._sealed_orch_delegate, self._sealed_delegate) if b is not None]
        cms = [b.call_identity(agent_id, period, call_number) for b in backends]
        entered = []
        try:
            for cm in cms:
                cm.__enter__()
                entered.append(cm)
            yield
        finally:
            for cm in reversed(entered):
                cm.__exit__(None, None, None)
            _RUNNER_CALL_IDENTITY.reset(tok)

    def _check_budget_and_deadline(self, start_mono: float, calls_made: int, *, for_delegation: bool = False) -> None:
        if self._cancel_check is not None and self._cancel_check():
            raise OR.BackendError("cancelled before inner call")
        caps = self._config["caps"]
        if calls_made >= caps["max_internal_calls"]:
            raise OR.BackendError("max_internal_calls exhausted")
        elapsed = time.monotonic() - start_mono
        limit = float(caps["deadline_s"]) - (float(caps["delegation_reserve_s"]) if for_delegation else 0.0)
        if elapsed >= limit:
            raise OR.BackendError("deadline exceeded before inner call")

    def _invoke_inner(
        self,
        messages: list[dict],
        *,
        role: str,
        sub_step: int,
        expected_system: str,
        use_delegate_tool: bool = False,
        extra_tools: Optional[list] = None,
    ) -> Reply:
        per_req = self._config["caps"]["per_request_tokens"]
        if self._inner_kind == "scripted":
            assert self._inner_scripted is not None
            tools = None
            if use_delegate_tool or extra_tools:
                tools = []
                if use_delegate_tool:
                    tools.append(_delegate_tool_spec(self._allowed_delegate_slugs()))
                if extra_tools:
                    tools.extend(extra_tools)
            return self._inner_scripted.answer_messages(
                messages,
                sub_step=sub_step,
                role=role,
                expected_system=expected_system,
                per_request_tokens=per_req,
                tools=tools,
            )

        if extra_tools:
            # Build a temporary sealed backend with the caller's mediated tools + optional delegate tool.
            tools_all = list(extra_tools)
            if use_delegate_tool:
                tools_all.insert(0, _delegate_tool_spec(self._allowed_delegate_slugs()))
            backend = MultiTurnChatBackend(
                self._sealed_profile,  # type: ignore[arg-type]
                snapshot=self._sealed_snapshot,
                snapshot_dir=self._sealed_snapshot_dir,
                transport=self._sealed_transport,
                timeout_s=float(self._config["caps"]["deadline_s"]),
                tools=tools_all,
                tool_choice="auto",
                team_profile_sha256=self._team_profile_sha256,
            )
            if self._run_seed is not None:
                backend.bind_run(self._run_seed)
            ident = _RUNNER_CALL_IDENTITY.get().get(id(self))
            if ident is not None:
                with backend.call_identity(*ident):
                    return backend.answer_messages(
                        messages,
                        sub_step=sub_step,
                        role=role,
                        expected_system=expected_system,
                        per_request_tokens=per_req,
                    )
            return backend.answer_messages(
                messages,
                sub_step=sub_step,
                role=role,
                expected_system=expected_system,
                per_request_tokens=per_req,
            )

        if role != "orchestrator":
            backend = self._sealed_delegate
        elif use_delegate_tool and self._sealed_orch_delegate is not None:
            backend = self._sealed_orch_delegate
        else:
            backend = self._sealed_orch_no_tools
        assert backend is not None
        return backend.answer_messages(
            messages,
            sub_step=sub_step,
            role=role,
            expected_system=expected_system,
            per_request_tokens=per_req,
        )

    def _rollup_meta(self, replies: list[Reply], *, delegations: int) -> dict[str, Any]:
        """Aggregate inner call metadata using strict openrouter.py omission/invalidity semantics."""
        meta: dict[str, Any] = {
            "mode": self._config["mode"],
            "budget_unit": self._config["accounting"]["budget_unit"],
            "team_profile_sha256": self._team_profile_sha256,
            "internal_calls": len(replies),
            "delegations": delegations,
            "reasoning_present": any(bool((r.meta or {}).get("reasoning_present")) for r in replies),
        }
        usage_invalid: set[str] = set()
        for r in replies:
            for k in (r.meta or {}).get("usage_invalid") or ():
                usage_invalid.add(k)

        for field in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "cached_prompt_tokens"):
            if field in usage_invalid:
                continue
            vals = [(r.meta or {}).get(field) for r in replies if field in (r.meta or {})]
            if vals and all(_is_strict_int(v) and v >= 0 for v in vals):
                meta[field] = sum(vals)

        if "cost" not in usage_invalid:
            costs = [(r.meta or {}).get("cost") for r in replies if "cost" in (r.meta or {})]
            if costs and all(isinstance(c, (int, float)) and not isinstance(c, bool) and c >= 0 for c in costs):
                meta["cost"] = sum(float(c) for c in costs)

        if usage_invalid:
            meta["usage_invalid"] = sorted(usage_invalid)
        # What the provider reported, and how many sub-calls carried a per-call seed (sealed inner backend only).
        for src, dst in (("model", "reported_models"), ("provider", "reported_providers")):
            got = sorted({str((r.meta or {})[src]) for r in replies if (r.meta or {}).get(src)})
            if got:
                meta[dst] = got
        meta["seeded_calls"] = sum(1 for r in replies if (r.meta or {}).get("seed") is not None)
        return meta

    def _maybe_write_transcript(self, record: dict[str, Any]) -> None:
        acct = self._config["accounting"]
        if not acct["record_internal_transcripts"]:
            return
        tdir_rel = acct["transcript_dir"]
        _check_rel_path(tdir_rel, "accounting.transcript_dir")
        # Walk every segment under base_dir BEFORE creating anything, rejecting symlinks and dotfiles.
        cur = self._base_dir
        for part in tdir_rel.split("/"):
            if part in ("", ".", "..") or part.startswith("."):
                raise RunnerConfigError(f"disallowed segment {part!r} in accounting.transcript_dir")
            nxt = cur / part
            if nxt.is_symlink():
                raise RunnerConfigError(f"symlink rejected in accounting.transcript_dir: {part!r}")
            if not nxt.exists():
                os.mkdir(os.fspath(nxt), 0o700)
            elif not nxt.is_dir():
                raise RunnerConfigError(f"non-directory component {part!r} in accounting.transcript_dir")
            cur = nxt
        resolved_dir = cur.resolve(strict=True)
        try:
            resolved_dir.relative_to(self._base_dir)
        except ValueError:
            raise RunnerConfigError("transcript_dir escapes base_dir") from None
        os.chmod(resolved_dir, 0o700)
        fname = f"turn-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}.json"
        fpath = resolved_dir / fname
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(os.fspath(fpath), flags, 0o600)
        try:
            payload = json.dumps(record, ensure_ascii=False, sort_keys=True).encode("utf-8") + b"\n"
            os.write(fd, payload)
        finally:
            os.close(fd)

    def _run_turn(
        self,
        prompt: str,
        *,
        external_tools: Optional[list] = None,
        tool_exec: Optional[Callable] = None,
        sampling: object = None,
    ) -> "tuple[Reply, bool]":
        if sampling:
            raise OR.ProfileMismatch("per-handle sampling override is refused: the frozen profile is authoritative")

        mode = self._config["mode"]
        orch = self._config["team"]["orchestrator"]
        orch_sys = self._system_prompts[orch]
        state_tag = self._config["data_framing"]["state_tag"]
        framed_prompt = frame_tier6_data(str(prompt), state_tag)

        start_mono = time.monotonic()
        replies: list[Reply] = []
        sub_step = 0
        delegations = 0
        external_tool_called = False
        transcript_events: list[dict[str, Any]] = []

        if mode == "one":
            if external_tools:
                raise RunnerConfigError("external tools require a tool-capable mode ('clones' or 'team-voluntary')")
            self._check_budget_and_deadline(start_mono, len(replies))
            msgs = [{"role": "system", "content": orch_sys}, {"role": "user", "content": framed_prompt}]
            r = self._invoke_inner(
                msgs, role="orchestrator", sub_step=sub_step, expected_system=orch_sys
            )
            replies.append(r)
            transcript_events.append({"sub_step": sub_step, "role": "orchestrator", "reply": str(r)})
            final_text = str(r)

        elif mode in ("clones", "team-voluntary"):
            allowed = self._allowed_delegate_slugs()
            msgs: list[dict[str, Any]] = [
                {"role": "system", "content": orch_sys},
                {"role": "user", "content": framed_prompt},
            ]
            final_text = ""
            while True:
                self._check_budget_and_deadline(start_mono, len(replies))
                can_delegate = delegations < self._config["caps"]["max_children"]
                r = self._invoke_inner(
                    msgs,
                    role="orchestrator",
                    sub_step=sub_step,
                    expected_system=orch_sys,
                    use_delegate_tool=can_delegate,
                    extra_tools=external_tools,
                )
                replies.append(r)
                tcs = list((r.meta or {}).get("tool_calls") or [])
                transcript_events.append({"sub_step": sub_step, "role": "orchestrator", "reply": str(r), "tool_calls": tcs})
                sub_step += 1

                if not tcs:
                    final_text = str(r)
                    break

                # Append assistant tool_calls turn.
                msgs.append({
                    "role": "assistant",
                    "content": str(r) if str(r) else None,
                    "tool_calls": [
                        {
                            "id": str(tc["id"]),
                            "type": "function",
                            "function": {"name": str(tc["name"]), "arguments": str(tc["arguments"])},
                        }
                        for tc in tcs
                    ],
                })

                for tc in tcs:
                    tc_id = str(tc["id"])
                    tc_name = str(tc["name"])
                    raw_args = tc.get("arguments")
                    try:
                        args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                    except ValueError:
                        raise OR.BackendError(f"malformed JSON arguments for tool {tc_name!r}") from None

                    if tc_name == DELEGATE_TOOL_NAME:
                        if not can_delegate or delegations >= self._config["caps"]["max_children"]:
                            raise OR.BackendError("delegate cap exceeded")
                        if not isinstance(args, dict) or set(args) != {"agent", "task"}:
                            raise OR.BackendError("delegate tool requires exact keys {'agent', 'task'}")
                        target_agent = args["agent"]
                        task_text = args["task"]
                        if target_agent not in allowed or not isinstance(task_text, str) or not task_text:
                            raise OR.BackendError(f"invalid delegate target or task: {target_agent!r}")

                        self._check_budget_and_deadline(start_mono, len(replies), for_delegation=True)
                        del_sys = self._system_prompts[target_agent]
                        del_msgs = [
                            {"role": "system", "content": del_sys},
                            {"role": "user", "content": frame_tier6_data(task_text, state_tag)},
                        ]
                        # Hard POLA invariant: delegates NEVER hold tools.
                        dr = self._invoke_inner(
                            del_msgs, role=target_agent, sub_step=sub_step, expected_system=del_sys
                        )
                        replies.append(dr)
                        delegations += 1
                        transcript_events.append({"sub_step": sub_step, "role": target_agent, "reply": str(dr)})
                        sub_step += 1
                        msgs.append({
                            "role": "tool",
                            "tool_call_id": tc_id,
                            "content": frame_tier6_data(str(dr), state_tag),
                        })
                    elif external_tools is not None and tool_exec is not None:
                        external_tool_called = True
                        res = tool_exec(tc_name, args)
                        res_str = res if isinstance(res, str) else json.dumps(res, ensure_ascii=False)
                        msgs.append({
                            "role": "tool",
                            "tool_call_id": tc_id,
                            "content": frame_tier6_data(res_str, state_tag),
                        })
                    else:
                        raise OR.BackendError(f"unrecognized tool call {tc_name!r}")

        elif mode in ("clones-delib", "team-delib"):
            # Step 1: orchestrator initial proposal.
            self._check_budget_and_deadline(start_mono, len(replies))
            prop_msgs = [{"role": "system", "content": orch_sys}, {"role": "user", "content": framed_prompt}]
            prop = self._invoke_inner(prop_msgs, role="orchestrator", sub_step=sub_step, expected_system=orch_sys)
            replies.append(prop)
            transcript_events.append({"sub_step": sub_step, "role": "orchestrator-proposal", "reply": str(prop)})
            sub_step += 1

            # Step 2: select critics_per_turn critics (fixed or finite catalog-enum-v1).
            delib = self._config["deliberation"]
            k = delib["critics_per_turn"]
            sel = delib["selector"]
            critics: list[tuple[str, str]] = []
            if sel["kind"] == "fixed":
                for slug in sel["fixed_delegates"][:k]:
                    critics.append((slug, self._system_prompts[slug]))
            else:
                assert self._catalog is not None
                for spec_id in sorted(self._catalog["specialists"])[:k]:
                    critics.append((spec_id, self._catalog["specialists"][spec_id]))

            critiques: list[str] = []
            for critic_id, critic_sys in critics:
                self._check_budget_and_deadline(start_mono, len(replies), for_delegation=True)
                critique_prompt = (
                    "Review the following proposed decision and state any errors or improvements.\n\n"
                    + frame_tier6_data(f"INPUT:\n{prompt}\n\nPROPOSAL:\n{prop}", state_tag)
                )
                c_msgs = [{"role": "system", "content": critic_sys}, {"role": "user", "content": critique_prompt}]
                # Hard POLA invariant: delegates/critics NEVER hold tools.
                cr = self._invoke_inner(c_msgs, role=critic_id, sub_step=sub_step, expected_system=critic_sys)
                replies.append(cr)
                delegations += 1
                critiques.append(f"[{critic_id}]: {cr}")
                transcript_events.append({"sub_step": sub_step, "role": critic_id, "reply": str(cr)})
                sub_step += 1

            # Step 3: orchestrator final synthesis.
            if external_tools:
                raise RunnerConfigError("external tools require a tool-capable mode ('clones' or 'team-voluntary')")
            self._check_budget_and_deadline(start_mono, len(replies))
            synth_msgs = [
                {"role": "system", "content": orch_sys},
                {"role": "user", "content": framed_prompt},
                {"role": "assistant", "content": str(prop)},
                {
                    "role": "user",
                    "content": "Synthesize your final decision after considering the following critiques:\n\n"
                    + frame_tier6_data("\n\n".join(critiques), state_tag),
                },
            ]
            final_r = self._invoke_inner(
                synth_msgs, role="orchestrator", sub_step=sub_step, expected_system=orch_sys
            )
            replies.append(final_r)
            transcript_events.append({"sub_step": sub_step, "role": "orchestrator-final", "reply": str(final_r)})
            final_text = str(final_r)

        else:
            raise RunnerConfigError(f"unsupported mode {mode!r}")

        meta = self._rollup_meta(replies, delegations=delegations)
        self._maybe_write_transcript({
            "mode": mode,
            "team_profile_sha256": self._team_profile_sha256,
            "events": transcript_events,
            "meta": meta,
        })
        return Reply(final_text, meta=meta), external_tool_called

    def answer(self, prompt: str, *, sampling: object = None) -> Reply:
        """`ModelBackend.answer`: run one bounded `agentteams` decision turn and return `Reply`."""
        reply, _ = self._run_turn(prompt, sampling=sampling)
        return reply

    def answer_with_tools(
        self,
        prompt: str,
        *,
        tools: object,
        tool_exec: object,
        sampling: object = None,
    ) -> "tuple[Reply, bool]":
        """Optional mediated tool interface called by `CapabilityManager._ask` when `ask_tool()` is used."""
        if not self._config["data_framing"]["allow_orchestrator_ask_tool"]:
            raise RunnerConfigError("allow_orchestrator_ask_tool is false; external tools refused")
        if not isinstance(tools, list) or not callable(tool_exec):
            raise RunnerConfigError("tools must be a list and tool_exec must be callable")
        for t in tools:
            fn = t.get("function") if isinstance(t, dict) else None
            name = fn.get("name") if isinstance(fn, dict) else None
            if name == DELEGATE_TOOL_NAME:
                raise RunnerConfigError("external tool name 'delegate' is reserved (collision refused)")
        return self._run_turn(prompt, external_tools=tools, tool_exec=tool_exec, sampling=sampling)
