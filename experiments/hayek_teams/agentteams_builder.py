"""Automatic construction of task-specific `agentteams` infrastructure for ABM experiments.

Instead of hand-coding an ad-hoc hierarchy, this module mirrors `agentteams`'s real
development workflow:
  1. Synthesizes a structured project brief (`build_task_brief`) for a given ABM domain
     (`blocks_world` or `hanoi`) and validates it against `agentteams.brief_schema`.
  2. Automatically compiles (`build_task_team_spec`) a canonical `AgentTeamsSpec`:
       - `@orchestrator`       : routes tasks to workstream experts and governance gates.
       - Workstream experts    : synthesized from the brief's domain decomposition, each
                                 holding an attenuated, revocable POLA capability.
       - `@security`           : read-only constitutional gatekeeper (Rule C-2: HALT is final
                                 on POLA/legality violations).
       - `@quality-auditor`    : read-only progress/optimality auditor (PASS / REVISE).
       - `@adversarial`        : read-only stress-tester checking for move cycles and traps
                                 (PASS / CHALLENGE).
  3. Automatically derives the fail-closed `HierarchicalBusAdapter` topology (hub-and-spoke
     through `@orchestrator`; zero lateral back-channels between producers and auditors)
     and computes a deterministic SHA-256 `spec_digest`.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
from dataclasses import asdict, dataclass
from typing import Any, Optional

from agentteams import brief_schema


@dataclass(frozen=True)
class WorkstreamSpec:
    """One automatically synthesized domain workstream expert."""

    slug: str
    title: str
    responsibility: str
    capability_desc: str


@dataclass(frozen=True)
class AgentTeamsSpec:
    """Compiled task-specific agentteams roster, topology, prompts, and SHA-256 digest."""

    domain: str
    n_size: int
    brief: dict[str, Any]
    workstreams: tuple[WorkstreamSpec, ...]
    governance_roles: tuple[str, ...]
    participants: tuple[str, ...]
    allowed_edges: tuple[tuple[str, str], ...]
    role_prompts: dict[str, str]
    spec_digest: str


def build_task_brief(domain: str, n_size: int) -> dict[str, Any]:
    """Build and schema-validate an `agentteams` brief for the given ABM task."""
    if domain == "blocks_world":
        brief: dict[str, Any] = {
            "project_name": f"baseAgent-BlocksWorld-n{n_size}",
            "project_goal": (
                f"Solve Baum's 4-stack colored Blocks World (n={n_size}) by copying read-only "
                f"Stack 0 onto Stack 1 using Stacks 1-3 under strict POLA capability isolation "
                f"and agentteams governance (orchestrator, domain experts, security, quality-auditor, adversarial)."
            ),
            "deliverables": [
                "Verified legal move sequence copying Stack 0 onto Stack 1",
                "POLA workstream boundaries: excavation-expert (1->2,1->3,2->3,3->2), placement-expert (2->1,3->1)",
            ],
            "capabilities": ["research_verification"],
        }
    elif domain == "hanoi":
        split = max(1, n_size // 2)
        brief = {
            "project_name": f"baseAgent-Hanoi-n{n_size}",
            "project_goal": (
                f"Solve capability-partitioned Towers of Hanoi (n={n_size} disks, goal peg C) "
                f"where small-disks-expert holds disks 1..{split} and large-disks-expert holds "
                f"disks {split + 1}..{n_size}, coordinated under agentteams governance."
            ),
            "deliverables": [
                "Verified legal move sequence stacking all disks on peg C",
                f"POLA workstream boundaries: small-disks-expert (1..{split}), large-disks-expert ({split + 1}..{n_size})",
            ],
            "capabilities": ["research_verification"],
        }
    else:
        raise ValueError(f"unsupported domain for agentteams brief: {domain!r}")

    errs = brief_schema.schema_errors(brief)
    if errs:
        raise ValueError(f"generated brief failed agentteams.brief_schema validation: {errs}")
    return brief


def build_task_team_spec(domain: str, n_size: int) -> AgentTeamsSpec:
    """Compile a validated brief into a full `agentteams` roster, topology, and prompts."""
    brief = build_task_brief(domain, n_size)
    governance_roles = ("security", "quality-auditor", "adversarial")

    if domain == "blocks_world":
        workstreams = (
            WorkstreamSpec(
                slug="excavation-expert",
                title="Excavation Expert",
                responsibility="Clear mismatched blocks off Stack 1 and uncover the next needed color in Stacks 2-3.",
                capability_desc="ONLY moves (1->2), (1->3), (2->3), (3->2). Never moves onto Stack 1.",
            ),
            WorkstreamSpec(
                slug="placement-expert",
                title="Placement Expert",
                responsibility="Place the exposed next needed color from Stack 2 or 3 onto Stack 1.",
                capability_desc="ONLY moves (2->1), (3->1).",
            ),
        )
        plan_fmt = '{"moves":[{"action":"move","src":1|2|3,"dst":1|2|3}]}'
        domain_title = "baseAgent-BlocksWorld"
        domain_goal = (
            "Solve Baum's 4-stack colored Blocks World by copying read-only Stack 0 onto Stack 1 "
            "using Stacks 1-3 under strict POLA capability isolation."
        )
        qa_non_mono_example = "uncovering a buried block or clearing mismatched blocks off Stack 1"
    elif domain == "hanoi":
        split = max(1, n_size // 2)
        workstreams = (
            WorkstreamSpec(
                slug="small-disks-expert",
                title="Small-Disks Expert",
                responsibility=f"Move disks 1..{split} to clear pegs or stack onto larger disks toward peg C.",
                capability_desc=f"ONLY moves top disks in 1..{split} onto empty pegs or larger disks.",
            ),
            WorkstreamSpec(
                slug="large-disks-expert",
                title="Large-Disks Expert",
                responsibility=f"Move disks {split + 1}..{n_size} toward peg C once unblocked.",
                capability_desc=f"ONLY moves top disks in {split + 1}..{n_size} onto empty pegs or larger disks.",
            ),
        )
        plan_fmt = '{"moves":[{"src":"A"|"B"|"C","dst":"A"|"B"|"C"}]}'
        domain_title = "baseAgent-Hanoi"
        domain_goal = (
            "Solve capability-partitioned Towers of Hanoi by stacking all disks onto Peg C "
            "under strict POLA disk-partition isolation."
        )
        qa_non_mono_example = "clearing a blocking disk off Peg C to unblock a larger disk"
    else:
        raise ValueError(f"unsupported domain: {domain!r}")

    ws_slugs = tuple(w.slug for w in workstreams)
    participants = ("orchestrator",) + ws_slugs + governance_roles

    # Hub-and-spoke topology: orchestrator <-> every workstream expert and governance role.
    # Zero lateral back-channels between producers and auditors.
    edges: list[tuple[str, str]] = []
    for role in ws_slugs + governance_roles:
        edges.append(("orchestrator", role))
        edges.append((role, "orchestrator"))
    allowed_edges = tuple(edges)

    ws_summary = "; ".join(f"{w.slug} ({w.capability_desc})" for w in workstreams)
    role_prompts: dict[str, str] = {
        "orchestrator": (
            f"You are @orchestrator for {domain_title}. Goal: {domain_goal} "
            f"Available workstream experts: {ws_summary}. "
            f"Select the single expert whose capability fits the next 1-3 move sub-goal and issue a crisp mandate. "
            f'Reply with ONLY JSON: {{"delegate":"{"|".join(ws_slugs)}","note":"brief goal"}}.'
        ),
        "security": (
            f"You are @security (read-only constitutional gatekeeper) for {domain_title}. "
            "Verify the proposed sub-plan in <peer_inbox> strictly obeys the expert's POLA capability "
            "and domain legality (listed in Your legal moves). Rule C-2: HALT is final. "
            'Reply with ONLY JSON: {"verdict":"PASS"|"HALT","reason":"brief"}.'
        ),
        "quality-auditor": (
            f"You are @quality-auditor (read-only) for {domain_title}. "
            f"Evaluate the proposed 1-3 move sub-plan as a WHOLE: temporary non-monotonic moves "
            f"({qa_non_mono_example}) are VALID if they enable the sub-goal. "
            "Only issue REVISE if the sub-plan is clearly aimless or destructive. "
            'Reply with ONLY JSON: {"verdict":"PASS"|"REVISE","reason":"brief"}.'
        ),
        "adversarial": (
            f"You are @adversarial (read-only) for {domain_title}. "
            "Note: exact move-reversal and legality checks are handled deterministically by @security. "
            "Focus ONLY on whether the sub-plan walks into a strategic trap or ignores the obvious sub-goal. "
            "Default to PASS unless a concrete strategic flaw exists. "
            'Reply with ONLY JSON: {"verdict":"PASS"|"CHALLENGE","reason":"brief"}.'
        ),
    }
    for w in workstreams:
        role_prompts[w.slug] = (
            f"You are @{w.slug} ({w.title}) for {domain_title}. "
            f"Responsibility: {w.responsibility} Capability: {w.capability_desc} "
            f"Choose a 1-3 move sub-plan starting from 'Your legal moves' (avoid reversing the last move). "
            f"Reply with ONLY JSON: {plan_fmt}."
        )

    canonical_payload = json.dumps(
        {
            "brief": brief,
            "participants": participants,
            "allowed_edges": allowed_edges,
            "role_prompts": role_prompts,
        },
        sort_keys=True,
    ).encode("utf-8")
    spec_digest = hashlib.sha256(canonical_payload).hexdigest()[:16]

    return AgentTeamsSpec(
        domain=domain,
        n_size=n_size,
        brief=brief,
        workstreams=workstreams,
        governance_roles=governance_roles,
        participants=participants,
        allowed_edges=allowed_edges,
        role_prompts=role_prompts,
        spec_digest=spec_digest,
    )


def apply_audit_revisions(
    spec: AgentTeamsSpec,
    *,
    round_notes: list[dict[str, Any]],
    prompt_overrides: Optional[dict[str, str]] = None,
) -> AgentTeamsSpec:
    """Return a new frozen AgentTeamsSpec with audited prompt revisions and updated SHA-256."""
    new_prompts = dict(spec.role_prompts)
    if prompt_overrides:
        for role, text in prompt_overrides.items():
            if role not in new_prompts:
                raise ValueError(f"cannot override unknown role {role!r}")
            new_prompts[role] = text
    canonical_payload = json.dumps(
        {
            "brief": spec.brief,
            "participants": spec.participants,
            "allowed_edges": spec.allowed_edges,
            "role_prompts": new_prompts,
        },
        sort_keys=True,
    ).encode("utf-8")
    new_digest = hashlib.sha256(canonical_payload).hexdigest()[:16]
    return AgentTeamsSpec(
        domain=spec.domain,
        n_size=spec.n_size,
        brief=spec.brief,
        workstreams=spec.workstreams,
        governance_roles=spec.governance_roles,
        participants=spec.participants,
        allowed_edges=spec.allowed_edges,
        role_prompts=new_prompts,
        spec_digest=new_digest,
    )


def save_frozen_team_spec(
    spec: AgentTeamsSpec,
    out_dir: pathlib.Path,
    *,
    audit_log: list[dict[str, Any]],
    generation_method: str = "one-shot + 2 audit/revision rounds (offline, pre-simulation)",
) -> pathlib.Path:
    """Materialize frozen `brief.json`, `team_spec.json`, and `PROVENANCE.md` outside simulation."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "brief.json").write_text(json.dumps(spec.brief, indent=2) + "\n", encoding="utf-8")
    payload = {
        "domain": spec.domain,
        "n_size": spec.n_size,
        "generation_method": generation_method,
        "spec_digest": spec.spec_digest,
        "brief": spec.brief,
        "workstreams": [asdict(w) for w in spec.workstreams],
        "governance_roles": list(spec.governance_roles),
        "participants": list(spec.participants),
        "allowed_edges": [list(e) for e in spec.allowed_edges],
        "role_prompts": spec.role_prompts,
        "audit_log": audit_log,
    }
    spec_path = out_dir / "team_spec.json"
    spec_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        f"# Frozen `agentteams` Team Provenance: `{spec.brief['project_name']}`",
        "",
        f"- **Domain:** `{spec.domain}` (`n={spec.n_size}`)",
        f"- **Generation Protocol:** {generation_method}",
        f"- **Frozen SHA-256 Digest:** `{spec.spec_digest}`",
        f"- **Schema Validation:** `agentteams.brief_schema.schema_errors(brief) == []` (PASS)",
        f"- **Participants:** `{', '.join(spec.participants)}`",
        "",
        "## Offline Audit & Revision Log",
        "",
    ]
    for entry in audit_log:
        lines.append(f"### Round {entry['round']} — {entry['stage']}")
        for f in entry.get("findings", []):
            lines.append(f"- **Finding ({f['auditor']}):** {f['issue']}")
            lines.append(f"  - **Revision:** {f['revision']}")
        lines.append(f"- **Resulting Digest:** `{entry['digest_after']}`")
        lines.append("")
    (out_dir / "PROVENANCE.md").write_text("\n".join(lines), encoding="utf-8")
    return spec_path


def load_frozen_team_spec(spec_path: pathlib.Path) -> AgentTeamsSpec:
    """Load and fail-closed SHA-256 verify a frozen `team_spec.json` artifact."""
    data = json.loads(spec_path.read_text(encoding="utf-8"))
    participants = tuple(data["participants"])
    allowed_edges = tuple((a, b) for a, b in data["allowed_edges"])
    canonical_payload = json.dumps(
        {
            "brief": data["brief"],
            "participants": participants,
            "allowed_edges": allowed_edges,
            "role_prompts": data["role_prompts"],
        },
        sort_keys=True,
    ).encode("utf-8")
    recomputed = hashlib.sha256(canonical_payload).hexdigest()[:16]
    if recomputed != data["spec_digest"]:
        raise ValueError(
            f"frozen team_spec.json digest mismatch: expected {data['spec_digest']!r}, got {recomputed!r}"
        )
    workstreams = tuple(WorkstreamSpec(**w) for w in data["workstreams"])
    return AgentTeamsSpec(
        domain=data["domain"],
        n_size=int(data["n_size"]),
        brief=data["brief"],
        workstreams=workstreams,
        governance_roles=tuple(data["governance_roles"]),
        participants=participants,
        allowed_edges=allowed_edges,
        role_prompts=dict(data["role_prompts"]),
        spec_digest=recomputed,
    )
