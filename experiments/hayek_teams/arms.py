"""Unified 5-arm runner for Blocks World and Towers of Hanoi team experiments.

Arms:
  1. `native-rule`   : Optimal deterministic solver (ground-truth ceiling).
  2. `solo`          : Single LLM agent with full move capability.
  3. `flat-team`     : Peer agents with equal access, no hierarchy, no auction.
  4. `hier-team`     : Repository-style `agentteams` hierarchy (`orchestrator` ->
                       specialized `TeamDomain`s + read-only `auditor`, communicating
                       exclusively via `HierarchicalBusAdapter` with 1-pass veto cap).
  5. `hayek-auction` : Specialized `TeamDomain`s bidding in `HayekAuctioneer` for
                       1-step revocable ownership of the world capability.

All LLM calls pass through a pluggable `DeciderFn(role, prompt) -> DeciderResponse`
so Stage 2 runs at $0 with scripted deciders and Stage 3-4 plug directly into
OpenRouter/Qwen backends.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Literal, Optional

from models.blocks_world import (
    BlocksWorldModel,
    BlocksWorldMoveCap,
    BlocksWorldReadView,
    NativeBlocksWorldSolver,
)
from models.hanoi import (
    HanoiDiskCap,
    HanoiModel,
    HanoiReadView,
    NativeHanoiSolver,
)
from agentteams.auto_governance import Verdict
from experiments.hayek_teams.agentteams_builder import AgentTeamsSpec, build_task_team_spec
from experiments.hayek_teams.hayek_auction import AuctionProposal, HayekAuctioneer
from experiments.hayek_teams.team_domain import (
    HierarchicalBusAdapter,
    TeamDomain,
    WritePrivilegePolicy,
    frame_peer_inbox,
    parse_action_json,
)

ArmName = Literal[
    "native-rule",
    "solo",
    "solo-det-retry",
    "flat-team",
    "hier-team",
    "hayek-auction",
    "hayek-auction-learned",
    "agentteams-auto",
    "agentteams-auto-double-audit",
    "agentteams-1move",
]


@dataclass(frozen=True)
class DeciderResponse:
    """Output of one LLM (or scripted) call with token accounting."""

    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    truncated: bool = False


DeciderFn = Callable[[str, str], DeciderResponse]


@dataclass
class EpisodeSummary:
    """Structured per-episode metrics for runs.jsonl logging."""

    domain: str
    arm: ArmName
    seed: int
    n_size: int
    solved: bool
    moves_used: int
    optimal_moves: int
    optimality_ratio: Optional[float]
    llm_calls: int
    tokens_in: int
    tokens_out: int
    invalid_actions: int
    auditor_vetoes: int
    bus_events: int
    auction_conserved: Optional[bool] = None
    final_wealth: dict[str, float] = field(default_factory=dict)
    security_halts: int = 0
    truncation_halts: int = 0
    format_errors: int = 0
    cycle_halts: int = 0
    pola_halts: int = 0
    spec_digest: Optional[str] = None
    runtime_sandbox: str = "none"
    orchestrator_only_writes: bool = True
    max_prefix_reached: Optional[int] = None
    final_prefix: Optional[int] = None
    final_optimal_dist: Optional[int] = None
    messages: list[dict[str, Any]] = field(default_factory=list)


def _extract_bus_messages(journal: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract ordered inter-agent messages from an agentteams.message_bus journal."""
    out: list[dict[str, Any]] = []
    seq = 0
    tick = 0
    for entry in journal:
        op = entry.get("op")
        if op == "advance":
            tick += int(entry.get("seconds", 1))
            continue
        if op != "enqueue":
            continue
        msg = entry.get("message") or entry
        seq += 1
        out.append(
            {
                "seq": seq,
                "tick": tick,
                "from": str(msg.get("from", entry.get("endpoint", "unknown"))),
                "to": str(msg.get("to", msg.get("recipient", "unknown"))),
                "subject": str(msg.get("subject", "message")),
                "body": str(msg.get("body", "")),
                "kind": "bus",
            }
        )
    return out


def _extract_auction_messages(auctioneer: HayekAuctioneer) -> list[dict[str, Any]]:
    """Convert HayekAuctioneer ledger steps into explorer-ready message records."""
    out: list[dict[str, Any]] = []
    for i, rec in enumerate(auctioneer.ledger, start=1):
        out.append(
            {
                "seq": i,
                "tick": rec.step,
                "from": rec.winner or "none",
                "to": rec.prev_owner or "world_bank",
                "subject": "auction_settle",
                "body": (
                    f"bid={rec.winning_bid:.2f} reward={rec.world_reward:.2f} "
                    f"wealth={rec.wealth_after}"
                ),
                "kind": "auction",
            }
        )
    return out


def _is_blocks_proposal_legal(
    action: Optional[dict[str, Any]],
    view: BlocksWorldReadView,
    allowed_moves: frozenset[tuple[int, int]],
    allow_done: bool,
) -> bool:
    if not action or not isinstance(action, dict):
        return False
    kind = action.get("action")
    if kind == "done":
        return allow_done and view.stacks()[1] == view.target()
    if kind == "move":
        src, dst = action.get("src"), action.get("dst")
        return isinstance(src, int) and isinstance(dst, int) and (src, dst) in allowed_moves and (src, dst) in view.legal_moves()
    return False


def _is_hanoi_proposal_legal(
    action: Optional[dict[str, Any]],
    view: HanoiReadView,
    allowed_disks: frozenset[int],
) -> bool:
    if not action or not isinstance(action, dict):
        return False
    src, dst = action.get("src"), action.get("dst")
    if not isinstance(src, str) or not isinstance(dst, str):
        return False
    if (src, dst) not in view.legal_moves():
        return False
    pegs = view.pegs()
    return bool(pegs.get(src)) and pegs[src][-1] in allowed_disks


def _extract_move_plan(raw_text: str, *, max_steps: int = 3) -> list[dict[str, Any]]:
    """Extract a 1..max_steps move plan from JSON (`{\"moves\":[...]}` or single move dict)."""
    text = raw_text.strip()
    obj: Optional[dict[str, Any]] = None
    try:
        parsed = __import__("json").loads(text)
        if isinstance(parsed, dict):
            obj = parsed
    except Exception:
        pass
    if obj is None:
        # Try finding outer JSON object including nested list for {"moves":[...]}.
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = __import__("json").loads(text[start : end + 1])
                if isinstance(parsed, dict):
                    obj = parsed
            except Exception:
                obj = parse_action_json(raw_text)
    if not obj:
        return []
    moves = obj.get("moves")
    if isinstance(moves, list):
        return [m for m in moves if isinstance(m, dict)][:max_steps]
    return [obj]


def _parse_governance_verdict(raw: Any, *, default: Verdict = Verdict.PASS) -> Verdict:
    """Parse an LLM governance verdict via upstream `agentteams.auto_governance.Verdict.parse`.

    Maps legacy ``"HALT"`` to ``Verdict.SECURITY_HALT``; unknown or malformed strings fail closed
    to ``Verdict.FORMAT_ERROR``.
    """
    if raw is None:
        return default
    text = str(raw).strip().upper()
    if text == "HALT":
        return Verdict.SECURITY_HALT
    return Verdict.parse(text)


def _deterministic_blocks_security_check(
    plan: list[dict[str, Any]],
    view: BlocksWorldReadView,
    allowed_moves: frozenset[tuple[int, int]],
    allow_done: bool,
    last_move: Optional[tuple[int, int]],
    *,
    truncated: bool = False,
) -> tuple[bool, Verdict, str, str]:
    """Zero-token deterministic @security POLA + reversal gate (WASM/sandbox auto-mode).

    Returns ``(ok, verdict, detail_code, reason)`` using upstream ``agentteams.auto_governance.Verdict``.
    """
    if not plan:
        v = Verdict.INFRA_TRUNCATED if truncated else Verdict.FORMAT_ERROR
        return False, v, v.value, "empty or unparseable move plan"
    first = plan[0]
    if not _is_blocks_proposal_legal(first, view, allowed_moves, allow_done):
        return False, Verdict.SECURITY_HALT, "POLA_VIOLATION", f"first move {first} violates POLA scope or domain legality"
    if first.get("action") == "move" and last_move is not None:
        pair = (first.get("src"), first.get("dst"))
        if pair == (last_move[1], last_move[0]):
            return False, Verdict.SECURITY_HALT, "CYCLE_DETECTED", f"move {pair[0]}->{pair[1]} is exact reverse of last move {last_move[0]}->{last_move[1]}"
    return True, Verdict.PASS, "PASS", "PASS (deterministic POLA & cycle check)"


def _deterministic_hanoi_security_check(
    plan: list[dict[str, Any]],
    view: HanoiReadView,
    allowed_disks: frozenset[int],
    last_move: Optional[tuple[str, str]],
    *,
    truncated: bool = False,
) -> tuple[bool, Verdict, str, str]:
    """Zero-token deterministic @security POLA + reversal gate (WASM/sandbox auto-mode).

    Returns ``(ok, verdict, detail_code, reason)`` using upstream ``agentteams.auto_governance.Verdict``.
    """
    if not plan:
        v = Verdict.INFRA_TRUNCATED if truncated else Verdict.FORMAT_ERROR
        return False, v, v.value, "empty or unparseable move plan"
    first = plan[0]
    if not _is_hanoi_proposal_legal(first, view, allowed_disks):
        return False, Verdict.SECURITY_HALT, "POLA_VIOLATION", f"first move {first} violates disk POLA scope or Hanoi ordering"
    pair = (first.get("src"), first.get("dst"))
    if last_move is not None and pair == (last_move[1], last_move[0]):
        return False, Verdict.SECURITY_HALT, "CYCLE_DETECTED", f"move {pair[0]}->{pair[1]} is exact reverse of last move {last_move[0]}->{last_move[1]}"
    return True, Verdict.PASS, "PASS", "PASS (deterministic POLA & cycle check)"


def _execute_blocks_action(
    action: Optional[dict[str, Any]],
    cap: BlocksWorldMoveCap,
) -> tuple[bool, int, bool]:
    """Execute a parsed Blocks World action under POLA cap; return (ok, progress_delta, solved)."""
    if not action or not isinstance(action, dict):
        return False, 0, False
    kind = action.get("action")
    try:
        if kind == "done":
            res = cap.assert_done()
            return True, 0, res.solved
        if kind == "move":
            src = action.get("src")
            dst = action.get("dst")
            if not isinstance(src, int) or not isinstance(dst, int):
                return False, 0, False
            res = cap.move(src, dst)
            return True, res.prefix_after - res.prefix_before, res.solved
    except (ValueError, PermissionError):
        return False, 0, False
    return False, 0, False


def _execute_hanoi_action(
    action: Optional[dict[str, Any]],
    cap: HanoiDiskCap,
) -> tuple[bool, int, bool]:
    """Execute a parsed Hanoi move under POLA cap; return (ok, progress_delta, solved)."""
    if not action or not isinstance(action, dict):
        return False, 0, False
    src = action.get("src")
    dst = action.get("dst")
    if not isinstance(src, str) or not isinstance(dst, str):
        return False, 0, False
    try:
        res = cap.move(src, dst)
        return True, res.optimal_dist_before - res.optimal_dist_after, res.solved
    except (ValueError, PermissionError):
        return False, 0, False


def run_blocks_world_arm(
    arm: ArmName,
    *,
    n_blocks: int = 6,
    n_colors: int = 4,
    seed: int = 0,
    decider: Optional[DeciderFn] = None,
    intermediate_reward: bool = True,
    sandbox_auto_security: bool = True,
    write_policy: Optional[WritePrivilegePolicy] = None,
    team_spec: Optional[AgentTeamsSpec] = None,
) -> EpisodeSummary:
    """Run one episode of Baum's 4-Stack Blocks World under the specified arm."""
    # Compute ground-truth native baseline moves on an identical seeded clone.
    ref = BlocksWorldModel(n_blocks=n_blocks, n_colors=n_colors, seed=seed)
    ref_res = NativeBlocksWorldSolver.solve(ref)
    optimal_moves = ref_res.moves_used

    model = BlocksWorldModel(n_blocks=n_blocks, n_colors=n_colors, seed=seed)
    view: BlocksWorldReadView = model.read_view()

    if arm == "native-rule":
        res = NativeBlocksWorldSolver.solve(model)
        return EpisodeSummary(
            domain="blocks_world",
            arm=arm,
            seed=seed,
            n_size=n_blocks,
            solved=res.solved,
            moves_used=res.moves_used,
            optimal_moves=optimal_moves,
            optimality_ratio=1.0 if res.solved and optimal_moves > 0 else None,
            llm_calls=0,
            tokens_in=0,
            tokens_out=0,
            invalid_actions=0,
            auditor_vetoes=0,
            bus_events=0,
        )

    if decider is None:
        raise ValueError(f"arm {arm!r} requires a decider function")

    llm_calls = 0
    tokens_in = 0
    tokens_out = 0
    invalid_actions = 0
    auditor_vetoes = 0
    bus_events = 0
    auction_conserved: Optional[bool] = None
    final_wealth: dict[str, float] = {}
    security_halts = 0
    truncation_halts = 0
    format_errors = 0
    cycle_halts = 0
    pola_halts = 0
    spec_digest: Optional[str] = None
    messages: list[dict[str, Any]] = []
    policy = (
        write_policy
        if write_policy is not None
        else (
            WritePrivilegePolicy.for_secure_sandbox("wasm", secure_auto=True)
            if sandbox_auto_security
            else WritePrivilegePolicy.for_development()
        )
    )

    def _call(role: str, prompt: str) -> DeciderResponse:
        nonlocal llm_calls, tokens_in, tokens_out
        resp = decider(role, prompt)
        llm_calls += 1
        tokens_in += resp.tokens_in
        tokens_out += resp.tokens_out
        return resp

    if arm == "solo":
        cap, handle = model.mint_move_cap(owner="solo")
        while not view.is_terminated():
            prompt = f"{view.render_text()}\nReturn JSON: {{\"action\":\"move\",\"src\":1..3,\"dst\":1..3}} or {{\"action\":\"done\"}}."
            resp = _call("solo", prompt)
            ok, _, _ = _execute_blocks_action(parse_action_json(resp.text), cap)
            if not ok:
                invalid_actions += 1
                # Count invalid turn toward move budget to guarantee termination.
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
        handle.revoke()

    elif arm == "flat-team":
        # Two peer agents with identical full capabilities; alternate proposing, peer critiques.
        cap, handle = model.mint_move_cap(owner="flat-team")
        bus = HierarchicalBusAdapter(
            participants=("peer-a", "peer-b"),
            allowed_edges=(("peer-a", "peer-b"), ("peer-b", "peer-a")),
        )
        while not view.is_terminated():
            inbox_a = frame_peer_inbox(bus.drain_inbox("peer-a"))
            resp_a = _call("peer-a", f"{view.render_text()}\n{inbox_a}\nSuggest next JSON move.")
            bus.send("peer-a", "peer-b", "proposal", resp_a.text)
            inbox_b = frame_peer_inbox(bus.drain_inbox("peer-b"))
            resp_b = _call("peer-b", f"{view.render_text()}\n{inbox_b}\nReturn final JSON move.")
            bus.send("peer-b", "peer-a", "chosen", resp_b.text)
            bus.advance_tick(1)
            ok, _, _ = _execute_blocks_action(parse_action_json(resp_b.text), cap)
            if not ok:
                invalid_actions += 1
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
        handle.revoke()
        bus_events = len(bus.journal())
        messages = bus.messages()

    elif arm == "hier-team":
        # Repository-style hierarchy:
        #   orchestrator -> {excavation, placement} + read-only auditor (1-pass veto cap).
        exc_moves = {(1, 2), (1, 3), (2, 3), (3, 2)}
        plc_moves = {(2, 1), (3, 1)}
        exc_cap, exc_handle = model.mint_move_cap(
            allowed_moves=exc_moves, allow_done=False, owner="excavation"
        )
        plc_cap, plc_handle = model.mint_move_cap(
            allowed_moves=plc_moves, allow_done=True, owner="placement"
        )
        _domains = {
            "orchestrator": TeamDomain("orchestrator", "Executive planner", model.endow(view=view)),
            "auditor": TeamDomain("auditor", "Read-only verifier", model.endow(view=view), read_only=True),
            "excavation": TeamDomain("excavation", "Clear/uncover blocks", model.endow(view=view, move=exc_cap)),
            "placement": TeamDomain("placement", "Place on Stack 1 / done", model.endow(view=view, move=plc_cap)),
        }
        bus = HierarchicalBusAdapter(
            participants=tuple(_domains.keys()),
            allowed_edges=(
                ("orchestrator", "excavation"),
                ("orchestrator", "placement"),
                ("excavation", "orchestrator"),
                ("placement", "orchestrator"),
                ("orchestrator", "auditor"),
                ("auditor", "orchestrator"),
            ),
        )
        while not view.is_terminated():
            inbox_o = frame_peer_inbox(bus.drain_inbox("orchestrator"))
            o_resp = _call(
                "orchestrator",
                f"{view.render_text()}\n{inbox_o}\nDelegate to 'excavation' or 'placement' as JSON {{\"delegate\":\"...\",\"note\":\"...\"}}.",
            )
            o_obj = parse_action_json(o_resp.text) or {}
            target_team = o_obj.get("delegate")
            if target_team not in ("excavation", "placement"):
                target_team = "excavation"
            bus.send("orchestrator", target_team, "mandate", str(o_obj.get("note", "")))

            sub_inbox = frame_peer_inbox(bus.drain_inbox(target_team))
            sub_allowed = exc_moves if target_team == "excavation" else plc_moves
            sub_done = target_team == "placement"
            sub_resp = _call(
                target_team,
                f"{view.render_text(allowed_moves=sub_allowed, allow_done=sub_done)}\n{sub_inbox}\nReturn JSON move within your capability.",
            )
            bus.send(target_team, "orchestrator", "proposal", sub_resp.text)

            # Read-only auditor check (1-pass veto cap).
            bus.send("orchestrator", "auditor", "check", sub_resp.text)
            aud_inbox = frame_peer_inbox(bus.drain_inbox("auditor"))
            aud_resp = _call(
                "auditor",
                f"{view.render_text()}\n{aud_inbox}\nReturn JSON {{\"approve\":true|false,\"reason\":\"...\"}}.",
            )
            aud_obj = parse_action_json(aud_resp.text) or {"approve": True}
            bus.send("auditor", "orchestrator", "verdict", aud_resp.text)
            bus.drain_inbox("orchestrator")

            chosen_action = parse_action_json(sub_resp.text)
            if aud_obj.get("approve") is False:
                auditor_vetoes += 1
                # Single revision pass (hard 1-pass veto cap).
                bus.send("orchestrator", target_team, "revise", str(aud_obj.get("reason", "")))
                rev_inbox = frame_peer_inbox(bus.drain_inbox(target_team))
                rev_resp = _call(
                    target_team,
                    f"{view.render_text(allowed_moves=sub_allowed, allow_done=sub_done)}\n{rev_inbox}\nRevised JSON move after auditor veto.",
                )
                chosen_action = parse_action_json(rev_resp.text)

            sub_cap = exc_cap if target_team == "excavation" else plc_cap
            ok, _, _ = _execute_blocks_action(chosen_action, sub_cap)
            if not ok:
                invalid_actions += 1
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
            bus.advance_tick(1)

        exc_handle.revoke()
        plc_handle.revoke()
        bus_events = len(bus.journal())
        messages = bus.messages()

    elif arm == "hayek-auction":
        # Baum's Hayek Machine: specialized teams bid for 1-step revocable capability ownership.
        exc_moves = {(1, 2), (1, 3), (2, 3), (3, 2)}
        plc_moves = {(2, 1), (3, 1)}
        specs = {
            "excavation": (exc_moves, False),
            "placement": (plc_moves, True),
        }
        auctioneer = HayekAuctioneer(
            specs.keys(),
            initial_wealth=100.0,
            intermediate_reward=intermediate_reward,
        )
        step_idx = 0
        while not view.is_terminated():
            proposals: list[AuctionProposal] = []
            last_bid = auctioneer.ledger[-1].winning_bid if auctioneer.ledger else 0.0
            cur_owner = auctioneer.prev_owner or "none"
            for slug in ("excavation", "placement"):
                w = auctioneer.wealth[slug]
                allowed_m, allow_d = specs[slug]
                resp = _call(
                    slug,
                    f"{view.render_text(allowed_moves=allowed_m, allow_done=allow_d)}\n"
                    f"Your wealth={w:.2f} (current_owner={cur_owner}, last_winning_bid={last_bid:.2f}). "
                    'Return JSON {"bid":number,"action":...}.',
                )
                obj = parse_action_json(resp.text)
                if obj is None or not isinstance(obj.get("bid"), (int, float)):
                    proposals.append(AuctionProposal(slug, 0.0, {}, valid=False))
                else:
                    is_legal = _is_blocks_proposal_legal(obj, view, frozenset(allowed_m), allow_d)
                    proposals.append(AuctionProposal(slug, float(obj["bid"]), obj, valid=is_legal))

            winner = auctioneer.select_winner(proposals, step=step_idx)
            if winner is None:
                invalid_actions += 1
                auctioneer.settle_step(step_idx, None)
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
            else:
                allowed, allow_done = specs[winner.team_slug]
                cap, handle = model.mint_move_cap(
                    allowed_moves=allowed, allow_done=allow_done, owner=winner.team_slug
                )
                ok, delta, solved = _execute_blocks_action(winner.action, cap)
                handle.revoke()  # Immediately revoke single-step world property handle.
                if not ok:
                    invalid_actions += 1
                    auctioneer.settle_step(step_idx, winner, solved=False, progress_delta=0)
                    model.moves_used += 1
                    if model.moves_used >= model.max_moves:
                        model.terminated = True
                else:
                    auctioneer.settle_step(step_idx, winner, solved=solved, progress_delta=delta)
            step_idx += 1

        auction_conserved = auctioneer.check_money_conservation()
        final_wealth = dict(auctioneer.wealth)
        messages = _extract_auction_messages(auctioneer)

    elif arm in ("agentteams-auto", "agentteams-auto-double-audit"):
        # Plan-level agentteams loop with deterministic sandbox auto-security:
        #   - `agentteams-auto`             : max 1 revision round per sub-plan.
        #   - `agentteams-auto-double-audit`: max 2 revision rounds per sub-plan (exits early
        #                                     after round 1 if no revision is triggered).
        max_audit_rounds = 2 if arm == "agentteams-auto-double-audit" else 1
        spec = team_spec if team_spec is not None else build_task_team_spec("blocks_world", n_blocks)
        spec_digest = spec.spec_digest
        exc_moves = frozenset({(1, 2), (1, 3), (2, 3), (3, 2)})
        plc_moves = frozenset({(2, 1), (3, 1)})
        use_auto_sec = policy.secure_auto
        if policy.orchestrator_only_writes:
            # Unconfined / development mode: ONLY @orchestrator holds write authority.
            orch_cap, orch_handle = model.mint_move_cap(owner="orchestrator")
            exc_cap = plc_cap = orch_cap
            exc_handle = plc_handle = orch_handle
        else:
            # WASM / Endo.js secure-auto mode: all workstream agents get default write privileges.
            exc_cap, exc_handle = model.mint_move_cap(
                allowed_moves=exc_moves, allow_done=False, owner="excavation-expert"
            )
            plc_cap, plc_handle = model.mint_move_cap(
                allowed_moves=plc_moves, allow_done=True, owner="placement-expert"
            )
        bus = HierarchicalBusAdapter(
            participants=spec.participants,
            allowed_edges=spec.allowed_edges,
        )
        while not view.is_terminated():
            inbox_o = frame_peer_inbox(bus.drain_inbox("orchestrator"))
            o_resp = _call(
                "orchestrator",
                f"{view.render_text()}\n{inbox_o}\nDelegate next 1-3 move sub-goal to 'excavation-expert' or 'placement-expert' as JSON.",
            )
            o_obj = parse_action_json(o_resp.text) or {}
            target_ws = o_obj.get("delegate")
            if target_ws not in ("excavation-expert", "placement-expert"):
                target_ws = "excavation-expert"
            bus.send("orchestrator", target_ws, "mandate", str(o_obj.get("note", "")))

            ws_allowed = exc_moves if target_ws == "excavation-expert" else plc_moves
            ws_done = target_ws == "placement-expert"
            sub_inbox = frame_peer_inbox(bus.drain_inbox(target_ws))
            sub_resp = _call(
                target_ws,
                f"{view.render_text(allowed_moves=ws_allowed, allow_done=ws_done)}\n{sub_inbox}\n"
                'Return JSON 1-3 move sub-plan: {"moves":[{"action":"move","src":...,"dst":...}, ...]}',
            )
            bus.send(target_ws, "orchestrator", "proposal", sub_resp.text)
            plan = _extract_move_plan(sub_resp.text, max_steps=3)

            last_mv: Optional[tuple[int, int]] = None
            if model.history and model.history[-1].action == "move":
                last_mv = (model.history[-1].src, model.history[-1].dst)  # type: ignore[assignment]

            # 1..max_audit_rounds governance + revision loop (max_revision_rounds=2 for double-audit).
            cur_resp_text = sub_resp.text
            cur_truncated = bool(sub_resp.truncated)
            for audit_round in range(1, max_audit_rounds + 1):
                halted = False
                findings: list[str] = []
                if use_auto_sec:
                    sec_ok, sec_verdict_enum, sec_cat, sec_reason = _deterministic_blocks_security_check(
                        plan, view, ws_allowed, ws_done, last_mv, truncated=cur_truncated
                    )
                    bus.send("orchestrator", "security", f"audit-r{audit_round}", cur_resp_text)
                    bus.drain_inbox("security")
                    bus.send("security", "orchestrator", f"verdict-r{audit_round}", f'{{"verdict":"{sec_verdict_enum.value}","category":"{sec_cat}","reason":"{sec_reason}"}}')
                    if not sec_ok:
                        halted = True
                        security_halts += 1
                        if sec_verdict_enum is Verdict.INFRA_TRUNCATED:
                            truncation_halts += 1
                        elif sec_verdict_enum is Verdict.FORMAT_ERROR:
                            format_errors += 1
                        elif sec_cat == "CYCLE_DETECTED":
                            cycle_halts += 1
                        elif sec_verdict_enum is Verdict.SECURITY_HALT:
                            pola_halts += 1
                        findings.append(f"@security {sec_verdict_enum.value} ({sec_cat}): {sec_reason}")
                else:
                    bus.send("orchestrator", "security", f"audit-r{audit_round}", cur_resp_text)
                    g_inbox = frame_peer_inbox(bus.drain_inbox("security"))
                    g_resp = _call("security", f"{view.render_text(allowed_moves=ws_allowed, allow_done=ws_done)}\n{g_inbox}\nReturn governance verdict JSON.")
                    bus.send("security", "orchestrator", f"verdict-r{audit_round}", g_resp.text)
                    g_obj = parse_action_json(g_resp.text) or {}
                    sec_v = _parse_governance_verdict(g_obj.get("verdict"), default=Verdict.PASS)
                    if sec_v.is_halt:
                        halted = True
                        security_halts += 1
                        pola_halts += 1
                        findings.append(f"@security {sec_v.value}: {g_obj.get('reason', 'violation')}")

                llm_objections: list[str] = []
                if not halted:
                    for gov_role in ("quality-auditor", "adversarial"):
                        bus.send("orchestrator", gov_role, f"audit-r{audit_round}", cur_resp_text)
                        g_inbox = frame_peer_inbox(bus.drain_inbox(gov_role))
                        round_hint = (
                            f"Round {audit_round}/{max_audit_rounds} double-audit pass: verify sub-plan quality carefully."
                            if max_audit_rounds > 1
                            else "Audit this sub-plan (JSON verdict)."
                        )
                        g_resp = _call(
                            gov_role,
                            f"{view.render_text(allowed_moves=ws_allowed, allow_done=ws_done)}\n{g_inbox}\n{round_hint}",
                        )
                        bus.send(gov_role, "orchestrator", f"verdict-r{audit_round}", g_resp.text)
                        g_obj = parse_action_json(g_resp.text) or {}
                        verdict = _parse_governance_verdict(g_obj.get("verdict"), default=Verdict.PASS)
                        if verdict in (Verdict.REVISE, Verdict.CHALLENGE, Verdict.SECURITY_HALT):
                            llm_objections.append(f"@{gov_role} {verdict.value}: {g_obj.get('reason', 'revise')}")

                # Drain all tick-t verdicts inside tick t so stale approvals never leak to tick t+1!
                bus.drain_inbox("orchestrator")

                need_revision = halted or (len(llm_objections) >= 2)
                if not need_revision:
                    break
                auditor_vetoes += 1
                rev_msg = "; ".join(findings + llm_objections)
                bus.send("orchestrator", target_ws, f"revise-r{audit_round}", rev_msg)
                rev_inbox = frame_peer_inbox(bus.drain_inbox(target_ws))
                rev_resp = _call(
                    target_ws,
                    f"{view.render_text(allowed_moves=ws_allowed, allow_done=ws_done)}\n{rev_inbox}\nRevise sub-plan addressing findings (round {audit_round}/{max_audit_rounds}).",
                )
                bus.send(target_ws, "orchestrator", f"revised-r{audit_round}", rev_resp.text)
                bus.drain_inbox("orchestrator")
                cur_resp_text = rev_resp.text
                cur_truncated = bool(rev_resp.truncated)
                plan = _extract_move_plan(cur_resp_text, max_steps=3)

            # Execute the audited sub-plan step-by-step under POLA until done, solved, or invalid.
            sub_cap = exc_cap if target_ws == "excavation-expert" else plc_cap
            executed_any = False
            for step_act in plan:
                if view.is_terminated():
                    break
                # Confused-deputy guard: when @orchestrator executes via an unattenuated cap,
                # strictly validate each proposed step against the proposing expert's POLA scope.
                if policy.orchestrator_only_writes and not _is_blocks_proposal_legal(
                    step_act, view, ws_allowed, ws_done
                ):
                    security_halts += 1
                    pola_halts += 1
                    if not executed_any:
                        invalid_actions += 1
                        model.moves_used += 1
                        if model.moves_used >= model.max_moves:
                            model.terminated = True
                    break
                ok, _, _ = _execute_blocks_action(step_act, sub_cap)
                if not ok:
                    if not executed_any:
                        invalid_actions += 1
                        model.moves_used += 1
                        if model.moves_used >= model.max_moves:
                            model.terminated = True
                    break
                executed_any = True
            if not plan:
                invalid_actions += 1
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
            bus.advance_tick(1)

        exc_handle.revoke()
        plc_handle.revoke()
        bus_events = len(bus.journal())
        messages = bus.messages()

    else:
        raise ValueError(f"unknown arm: {arm!r}")

    ratio = (model.moves_used / optimal_moves) if (model.solved and optimal_moves > 0) else None
    final_pref = model.matched_prefix_len()
    max_pref = max(
        [final_pref] + [max(r.prefix_before, r.prefix_after) for r in model.history]
    )
    return EpisodeSummary(
        domain="blocks_world",
        arm=arm,
        seed=seed,
        n_size=n_blocks,
        solved=model.solved,
        moves_used=model.moves_used,
        optimal_moves=optimal_moves,
        optimality_ratio=ratio,
        llm_calls=llm_calls,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        invalid_actions=invalid_actions,
        auditor_vetoes=auditor_vetoes,
        bus_events=bus_events,
        auction_conserved=auction_conserved,
        final_wealth=final_wealth,
        security_halts=security_halts,
        truncation_halts=truncation_halts,
        format_errors=format_errors,
        cycle_halts=cycle_halts,
        pola_halts=pola_halts,
        spec_digest=spec_digest,
        runtime_sandbox=policy.runtime_sandbox,
        orchestrator_only_writes=policy.orchestrator_only_writes,
        max_prefix_reached=max_pref,
        final_prefix=final_pref,
        messages=messages,
    )


def run_hanoi_arm(
    arm: ArmName,
    *,
    n_disks: int = 4,
    random_start: bool = True,
    seed: int = 0,
    decider: Optional[DeciderFn] = None,
    intermediate_reward: bool = True,
    sandbox_auto_security: bool = True,
    write_policy: Optional[WritePrivilegePolicy] = None,
    team_spec: Optional[AgentTeamsSpec] = None,
    bid_multipliers: Optional[dict[str, float]] = None,
) -> EpisodeSummary:
    """Run one episode of Capability-Partitioned Towers of Hanoi under the specified arm."""
    model = HanoiModel(n_disks=n_disks, random_start=random_start, seed=seed)
    optimal_moves = model.initial_optimal_distance
    view: HanoiReadView = model.read_view()

    if arm == "native-rule":
        res = NativeHanoiSolver.solve(model)
        return EpisodeSummary(
            domain="hanoi",
            arm=arm,
            seed=seed,
            n_size=n_disks,
            solved=res.solved,
            moves_used=res.moves_used,
            optimal_moves=optimal_moves,
            optimality_ratio=1.0 if res.solved and optimal_moves > 0 else None,
            llm_calls=0,
            tokens_in=0,
            tokens_out=0,
            invalid_actions=0,
            auditor_vetoes=0,
            bus_events=0,
            final_optimal_dist=view.optimal_distance(),
        )

    if decider is None:
        raise ValueError(f"arm {arm!r} requires a decider function")

    split = max(1, n_disks // 2)
    small_disks = frozenset(range(1, split + 1))
    large_disks = frozenset(range(split + 1, n_disks + 1))

    llm_calls = 0
    tokens_in = 0
    tokens_out = 0
    invalid_actions = 0
    auditor_vetoes = 0
    bus_events = 0
    auction_conserved: Optional[bool] = None
    final_wealth: dict[str, float] = {}
    security_halts = 0
    truncation_halts = 0
    format_errors = 0
    cycle_halts = 0
    pola_halts = 0
    spec_digest: Optional[str] = None
    messages: list[dict[str, Any]] = []
    policy = (
        write_policy
        if write_policy is not None
        else (
            WritePrivilegePolicy.for_secure_sandbox("wasm", secure_auto=True)
            if sandbox_auto_security
            else WritePrivilegePolicy.for_development()
        )
    )

    def _call(role: str, prompt: str) -> DeciderResponse:
        nonlocal llm_calls, tokens_in, tokens_out
        resp = decider(role, prompt)
        llm_calls += 1
        tokens_in += resp.tokens_in
        tokens_out += resp.tokens_out
        return resp

    if arm == "solo":
        cap, handle = model.mint_disk_cap(owner="solo")
        while not view.is_terminated():
            resp = _call("solo", f"{view.render_text()}\nReturn JSON {{\"src\":\"A|B|C\",\"dst\":\"A|B|C\"}}.")
            ok, _, _ = _execute_hanoi_action(parse_action_json(resp.text), cap)
            if not ok:
                invalid_actions += 1
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
        handle.revoke()

    elif arm == "solo-det-retry":
        # Ablation arm (REV-HT-04): solo agent with the exact zero-token deterministic legality
        # and 2-cycle retry gate (up to 2 free pre-execution retries, matching double-audit).
        cap, handle = model.mint_disk_cap(owner="solo-det-retry")
        all_disks = frozenset(range(1, n_disks + 1))
        while not view.is_terminated():
            last_mv_h: Optional[tuple[str, str]] = (
                (model.history[-1].src, model.history[-1].dst) if model.history else None
            )
            resp = _call("solo", f"{view.render_text()}\nReturn JSON {{\"src\":\"A|B|C\",\"dst\":\"A|B|C\"}}.")
            act = parse_action_json(resp.text)
            plan_1 = [act] if act else []
            cur_trunc = bool(resp.truncated)
            final_ok = False
            for retry_round in range(1, 3):
                sec_ok, sec_v, sec_cat, sec_reason = _deterministic_hanoi_security_check(
                    plan_1, view, all_disks, last_mv_h, truncated=cur_trunc
                )
                if sec_ok:
                    final_ok = True
                    break
                security_halts += 1
                auditor_vetoes += 1
                if sec_v is Verdict.INFRA_TRUNCATED:
                    truncation_halts += 1
                elif sec_v is Verdict.FORMAT_ERROR:
                    format_errors += 1
                elif sec_cat == "CYCLE_DETECTED":
                    cycle_halts += 1
                elif sec_v is Verdict.SECURITY_HALT:
                    pola_halts += 1
                resp = _call(
                    "solo",
                    f"{view.render_text()}\nPrevious proposal rejected ({sec_cat}: {sec_reason}). "
                    f"Retry {retry_round}/2: return a legal non-reversing JSON move {{\"src\":\"A|B|C\",\"dst\":\"A|B|C\"}}.",
                )
                act = parse_action_json(resp.text)
                plan_1 = [act] if act else []
                cur_trunc = bool(resp.truncated)
            if not final_ok:
                sec_ok, sec_v, sec_cat, _ = _deterministic_hanoi_security_check(
                    plan_1, view, all_disks, last_mv_h, truncated=cur_trunc
                )
                final_ok = sec_ok
                if not final_ok:
                    security_halts += 1
            if final_ok and plan_1:
                ok, _, _ = _execute_hanoi_action(plan_1[0], cap)
            else:
                ok = False
            if not ok:
                invalid_actions += 1
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
        handle.revoke()

    elif arm == "flat-team":
        cap, handle = model.mint_disk_cap(owner="flat-team")
        bus = HierarchicalBusAdapter(
            participants=("peer-a", "peer-b"),
            allowed_edges=(("peer-a", "peer-b"), ("peer-b", "peer-a")),
        )
        while not view.is_terminated():
            inbox_a = frame_peer_inbox(bus.drain_inbox("peer-a"))
            resp_a = _call("peer-a", f"{view.render_text()}\n{inbox_a}\nSuggest JSON move.")
            bus.send("peer-a", "peer-b", "proposal", resp_a.text)
            inbox_b = frame_peer_inbox(bus.drain_inbox("peer-b"))
            resp_b = _call("peer-b", f"{view.render_text()}\n{inbox_b}\nReturn final JSON move.")
            bus.send("peer-b", "peer-a", "chosen", resp_b.text)
            bus.advance_tick(1)
            ok, _, _ = _execute_hanoi_action(parse_action_json(resp_b.text), cap)
            if not ok:
                invalid_actions += 1
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
        handle.revoke()
        bus_events = len(bus.journal())
        messages = bus.messages()

    elif arm == "hier-team":
        small_cap, small_handle = model.mint_disk_cap(allowed_disks=small_disks, owner="small-disks")
        large_cap, large_handle = model.mint_disk_cap(allowed_disks=large_disks, owner="large-disks")
        bus = HierarchicalBusAdapter(
            participants=("orchestrator", "auditor", "small-disks", "large-disks"),
            allowed_edges=(
                ("orchestrator", "small-disks"),
                ("orchestrator", "large-disks"),
                ("small-disks", "orchestrator"),
                ("large-disks", "orchestrator"),
                ("orchestrator", "auditor"),
                ("auditor", "orchestrator"),
            ),
        )
        while not view.is_terminated():
            inbox_o = frame_peer_inbox(bus.drain_inbox("orchestrator"))
            o_resp = _call(
                "orchestrator",
                f"{view.render_text()}\n{inbox_o}\nDelegate to 'small-disks' or 'large-disks' as JSON.",
            )
            o_obj = parse_action_json(o_resp.text) or {}
            target_team = o_obj.get("delegate")
            if target_team not in ("small-disks", "large-disks"):
                target_team = "small-disks"
            bus.send("orchestrator", target_team, "mandate", str(o_obj.get("note", "")))

            sub_inbox = frame_peer_inbox(bus.drain_inbox(target_team))
            sub_disks = small_disks if target_team == "small-disks" else large_disks
            sub_resp = _call(target_team, f"{view.render_text(allowed_disks=sub_disks)}\n{sub_inbox}\nReturn JSON move.")
            bus.send(target_team, "orchestrator", "proposal", sub_resp.text)

            bus.send("orchestrator", "auditor", "check", sub_resp.text)
            aud_inbox = frame_peer_inbox(bus.drain_inbox("auditor"))
            aud_resp = _call("auditor", f"{view.render_text()}\n{aud_inbox}\nApprove move?")
            aud_obj = parse_action_json(aud_resp.text) or {"approve": True}
            bus.send("auditor", "orchestrator", "verdict", aud_resp.text)
            bus.drain_inbox("orchestrator")

            chosen = parse_action_json(sub_resp.text)
            if aud_obj.get("approve") is False:
                auditor_vetoes += 1
                bus.send("orchestrator", target_team, "revise", str(aud_obj.get("reason", "")))
                rev_inbox = frame_peer_inbox(bus.drain_inbox(target_team))
                rev_resp = _call(target_team, f"{view.render_text(allowed_disks=sub_disks)}\n{rev_inbox}\nRevised JSON move.")
                chosen = parse_action_json(rev_resp.text)

            sub_cap = small_cap if target_team == "small-disks" else large_cap
            ok, _, _ = _execute_hanoi_action(chosen, sub_cap)
            if not ok:
                invalid_actions += 1
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
            bus.advance_tick(1)

        small_handle.revoke()
        large_handle.revoke()
        bus_events = len(bus.journal())
        messages = bus.messages()

    elif arm in ("hayek-auction", "hayek-auction-learned"):
        specs = {
            "small-disks": small_disks,
            "large-disks": large_disks,
        }
        mults = bid_multipliers if (arm == "hayek-auction-learned" and bid_multipliers is not None) else {
            "small-disks": 1.0,
            "large-disks": 1.0,
        }
        auctioneer = HayekAuctioneer(
            specs.keys(),
            initial_wealth=100.0,
            intermediate_reward=intermediate_reward,
        )
        step_idx = 0
        while not view.is_terminated():
            proposals: list[AuctionProposal] = []
            last_bid = auctioneer.ledger[-1].winning_bid if auctioneer.ledger else 0.0
            cur_owner = auctioneer.prev_owner or "none"
            for slug in ("small-disks", "large-disks"):
                w = auctioneer.wealth[slug]
                m_hint = f" (learned_bid_scale={mults.get(slug, 1.0):.2f})" if arm == "hayek-auction-learned" else ""
                resp = _call(
                    slug,
                    f"{view.render_text(allowed_disks=specs[slug])}\n"
                    f"Your wealth={w:.2f}{m_hint} (current_owner={cur_owner}, last_winning_bid={last_bid:.2f}). "
                    'Return JSON {"bid":number,"src":...,"dst":...}.',
                )
                obj = parse_action_json(resp.text)
                if obj is None or not isinstance(obj.get("bid"), (int, float)):
                    proposals.append(AuctionProposal(slug, 0.0, {}, valid=False))
                else:
                    is_legal = _is_hanoi_proposal_legal(obj, view, specs[slug])
                    scaled_bid = float(obj["bid"]) * float(mults.get(slug, 1.0)) if arm == "hayek-auction-learned" else float(obj["bid"])
                    proposals.append(AuctionProposal(slug, scaled_bid, obj, valid=is_legal))

            winner = auctioneer.select_winner(proposals, step=step_idx)
            if winner is None:
                invalid_actions += 1
                auctioneer.settle_step(step_idx, None)
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
            else:
                cap, handle = model.mint_disk_cap(
                    allowed_disks=specs[winner.team_slug], owner=winner.team_slug
                )
                ok, delta, solved = _execute_hanoi_action(winner.action, cap)
                handle.revoke()
                if not ok:
                    invalid_actions += 1
                    auctioneer.settle_step(step_idx, winner, solved=False, progress_delta=0)
                    model.moves_used += 1
                    if model.moves_used >= model.max_moves:
                        model.terminated = True
                    if arm == "hayek-auction-learned":
                        mults[winner.team_slug] = max(0.25, mults.get(winner.team_slug, 1.0) * 0.90)
                else:
                    auctioneer.settle_step(step_idx, winner, solved=solved, progress_delta=delta)
                    if arm == "hayek-auction-learned":
                        cur_m = mults.get(winner.team_slug, 1.0)
                        if delta > 0:
                            mults[winner.team_slug] = min(4.0, cur_m * 1.05)
                        elif delta < 0:
                            mults[winner.team_slug] = max(0.25, cur_m * 0.92)
            step_idx += 1

        auction_conserved = auctioneer.check_money_conservation()
        final_wealth = dict(auctioneer.wealth)
        messages = _extract_auction_messages(auctioneer)

    elif arm in ("agentteams-auto", "agentteams-auto-double-audit", "agentteams-1move"):
        # Plan-level agentteams loop for Hanoi with deterministic sandbox auto-security
        # (`agentteams-auto-double-audit` and `agentteams-1move` allow up to 2 revision rounds;
        # `agentteams-1move` caps each sub-plan to 1 move to de-confound batching per REV-HT-06).
        max_audit_rounds = 2 if arm in ("agentteams-auto-double-audit", "agentteams-1move") else 1
        max_plan_steps = 1 if arm == "agentteams-1move" else 3
        spec = team_spec if team_spec is not None else build_task_team_spec("hanoi", n_disks)
        spec_digest = spec.spec_digest
        use_auto_sec = policy.secure_auto
        if policy.orchestrator_only_writes:
            # Unconfined / development mode: ONLY @orchestrator holds write authority.
            orch_cap, orch_handle = model.mint_disk_cap(owner="orchestrator")
            small_cap = large_cap = orch_cap
            small_handle = large_handle = orch_handle
        else:
            # WASM / Endo.js secure-auto mode: all workstream agents get default write privileges.
            small_cap, small_handle = model.mint_disk_cap(
                allowed_disks=small_disks, owner="small-disks-expert"
            )
            large_cap, large_handle = model.mint_disk_cap(
                allowed_disks=large_disks, owner="large-disks-expert"
            )
        bus = HierarchicalBusAdapter(
            participants=spec.participants,
            allowed_edges=spec.allowed_edges,
        )
        while not view.is_terminated():
            inbox_o = frame_peer_inbox(bus.drain_inbox("orchestrator"))
            step_desc = "next 1 move" if max_plan_steps == 1 else "next 1-3 move sub-goal"
            part_desc = (
                f"Disk partition: small-disks-expert={sorted(small_disks)}, "
                f"large-disks-expert={sorted(large_disks)}."
            )
            o_resp = _call(
                "orchestrator",
                f"{view.render_text()}\n{part_desc}\n{inbox_o}\nDelegate {step_desc} to 'small-disks-expert' or 'large-disks-expert' as JSON.",
            )
            o_obj = parse_action_json(o_resp.text) or {}
            target_ws = o_obj.get("delegate")
            if target_ws not in ("small-disks-expert", "large-disks-expert"):
                target_ws = "small-disks-expert"
            bus.send("orchestrator", target_ws, "mandate", str(o_obj.get("note", "")))

            ws_disks = small_disks if target_ws == "small-disks-expert" else large_disks
            sub_inbox = frame_peer_inbox(bus.drain_inbox(target_ws))
            plan_hint = (
                'Return JSON 1-move plan: {"moves":[{"src":"A"|"B"|"C","dst":"A"|"B"|"C"}]}'
                if max_plan_steps == 1
                else 'Return JSON 1-3 move sub-plan: {"moves":[{"src":"A"|"B"|"C","dst":"A"|"B"|"C"}, ...]}'
            )
            sub_resp = _call(
                target_ws,
                f"{view.render_text(allowed_disks=ws_disks)}\n{sub_inbox}\n{plan_hint}",
            )
            bus.send(target_ws, "orchestrator", "proposal", sub_resp.text)
            plan = _extract_move_plan(sub_resp.text, max_steps=max_plan_steps)

            last_mv_h: Optional[tuple[str, str]] = None
            if model.history:
                last_mv_h = (model.history[-1].src, model.history[-1].dst)

            cur_resp_text = sub_resp.text
            cur_truncated = bool(sub_resp.truncated)
            did_revise_last = False
            for audit_round in range(1, max_audit_rounds + 1):
                halted = False
                findings = []
                if use_auto_sec:
                    sec_ok, sec_verdict_enum, sec_cat, sec_reason = _deterministic_hanoi_security_check(
                        plan, view, ws_disks, last_mv_h, truncated=cur_truncated
                    )
                    bus.send("orchestrator", "security", f"audit-r{audit_round}", cur_resp_text)
                    bus.drain_inbox("security")
                    bus.send("security", "orchestrator", f"verdict-r{audit_round}", f'{{"verdict":"{sec_verdict_enum.value}","category":"{sec_cat}","reason":"{sec_reason}"}}')
                    if not sec_ok:
                        halted = True
                        security_halts += 1
                        if sec_verdict_enum is Verdict.INFRA_TRUNCATED:
                            truncation_halts += 1
                        elif sec_verdict_enum is Verdict.FORMAT_ERROR:
                            format_errors += 1
                        elif sec_cat == "CYCLE_DETECTED":
                            cycle_halts += 1
                        elif sec_verdict_enum is Verdict.SECURITY_HALT:
                            pola_halts += 1
                        findings.append(f"@security {sec_verdict_enum.value} ({sec_cat}): {sec_reason}")
                else:
                    bus.send("orchestrator", "security", f"audit-r{audit_round}", cur_resp_text)
                    g_inbox = frame_peer_inbox(bus.drain_inbox("security"))
                    g_resp = _call("security", f"{view.render_text(allowed_disks=ws_disks)}\n{g_inbox}\nReturn governance verdict JSON.")
                    bus.send("security", "orchestrator", f"verdict-r{audit_round}", g_resp.text)
                    g_obj = parse_action_json(g_resp.text) or {}
                    sec_v = _parse_governance_verdict(g_obj.get("verdict"), default=Verdict.PASS)
                    if sec_v.is_halt:
                        halted = True
                        security_halts += 1
                        pola_halts += 1
                        findings.append(f"@security {sec_v.value}: {g_obj.get('reason', 'violation')}")

                llm_objections = []
                if not halted:
                    for gov_role in ("quality-auditor", "adversarial"):
                        bus.send("orchestrator", gov_role, f"audit-r{audit_round}", cur_resp_text)
                        g_inbox = frame_peer_inbox(bus.drain_inbox(gov_role))
                        round_hint = (
                            f"Round {audit_round}/{max_audit_rounds} double-audit pass: verify sub-plan quality carefully."
                            if max_audit_rounds > 1
                            else "Audit this sub-plan (JSON verdict)."
                        )
                        g_resp = _call(
                            gov_role,
                            f"{view.render_text(allowed_disks=ws_disks)}\n{g_inbox}\n{round_hint}",
                        )
                        bus.send(gov_role, "orchestrator", f"verdict-r{audit_round}", g_resp.text)
                        g_obj = parse_action_json(g_resp.text) or {}
                        verdict = _parse_governance_verdict(g_obj.get("verdict"), default=Verdict.PASS)
                        if verdict in (Verdict.REVISE, Verdict.CHALLENGE, Verdict.SECURITY_HALT):
                            llm_objections.append(f"@{gov_role} {verdict.value}: {g_obj.get('reason', 'revise')}")

                # Same-tick inbox drain prevents stale approvals from leaking to tick t+1.
                bus.drain_inbox("orchestrator")

                need_revision = halted or (len(llm_objections) >= 2)
                if not need_revision:
                    did_revise_last = False
                    break
                did_revise_last = True
                auditor_vetoes += 1
                bus.send("orchestrator", target_ws, f"revise-r{audit_round}", "; ".join(findings + llm_objections))
                rev_inbox = frame_peer_inbox(bus.drain_inbox(target_ws))
                rev_resp = _call(
                    target_ws,
                    f"{view.render_text(allowed_disks=ws_disks)}\n{rev_inbox}\nRevise sub-plan addressing findings (round {audit_round}/{max_audit_rounds}).",
                )
                bus.send(target_ws, "orchestrator", f"revised-r{audit_round}", rev_resp.text)
                bus.drain_inbox("orchestrator")
                cur_resp_text = rev_resp.text
                cur_truncated = bool(rev_resp.truncated)
                plan = _extract_move_plan(cur_resp_text, max_steps=max_plan_steps)

            # Fix H-1: Re-run deterministic @security gate on any final-round revised plan;
            # abort with 0 moves executed on a second HALT so revised plans never bypass @security.
            final_sec_blocked = False
            if use_auto_sec and did_revise_last:
                f_ok, f_v, f_cat, f_reason = _deterministic_hanoi_security_check(
                    plan, view, ws_disks, last_mv_h, truncated=cur_truncated
                )
                bus.send("orchestrator", "security", "audit-final", cur_resp_text)
                bus.drain_inbox("security")
                bus.send("security", "orchestrator", "verdict-final", f'{{"verdict":"{f_v.value}","category":"{f_cat}","reason":"{f_reason}"}}')
                bus.drain_inbox("orchestrator")
                if not f_ok:
                    final_sec_blocked = True
                    security_halts += 1
                    if f_v is Verdict.INFRA_TRUNCATED:
                        truncation_halts += 1
                    elif f_v is Verdict.FORMAT_ERROR:
                        format_errors += 1
                    elif f_cat == "CYCLE_DETECTED":
                        cycle_halts += 1
                    elif f_v is Verdict.SECURITY_HALT:
                        pola_halts += 1

            sub_cap = small_cap if target_ws == "small-disks-expert" else large_cap
            executed_any = False
            if final_sec_blocked:
                invalid_actions += 1
                model.moves_used += 1
                if model.moves_used >= model.max_moves:
                    model.terminated = True
            else:
                for step_act in plan:
                    if view.is_terminated():
                        break
                    # Confused-deputy guard: when @orchestrator executes via an unattenuated cap,
                    # strictly validate each proposed step against the proposing expert's disk POLA scope.
                    if policy.orchestrator_only_writes and not _is_hanoi_proposal_legal(
                        step_act, view, ws_disks
                    ):
                        security_halts += 1
                        pola_halts += 1
                        if not executed_any:
                            invalid_actions += 1
                            model.moves_used += 1
                            if model.moves_used >= model.max_moves:
                                model.terminated = True
                        break
                    ok, _, _ = _execute_hanoi_action(step_act, sub_cap)
                    if not ok:
                        if not executed_any:
                            invalid_actions += 1
                            model.moves_used += 1
                            if model.moves_used >= model.max_moves:
                                model.terminated = True
                        break
                    executed_any = True
                if not plan:
                    invalid_actions += 1
                    model.moves_used += 1
                    if model.moves_used >= model.max_moves:
                        model.terminated = True
            bus.advance_tick(1)

        small_handle.revoke()
        large_handle.revoke()
        bus_events = len(bus.journal())
        messages = bus.messages()

    else:
        raise ValueError(f"unknown arm: {arm!r}")

    ratio = (model.moves_used / optimal_moves) if (model.solved and optimal_moves > 0) else None
    return EpisodeSummary(
        domain="hanoi",
        arm=arm,
        seed=seed,
        n_size=n_disks,
        solved=model.solved,
        moves_used=model.moves_used,
        optimal_moves=optimal_moves,
        optimality_ratio=ratio,
        llm_calls=llm_calls,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        invalid_actions=invalid_actions,
        auditor_vetoes=auditor_vetoes,
        bus_events=bus_events,
        auction_conserved=auction_conserved,
        final_wealth=final_wealth,
        security_halts=security_halts,
        truncation_halts=truncation_halts,
        format_errors=format_errors,
        cycle_halts=cycle_halts,
        pola_halts=pola_halts,
        spec_digest=spec_digest,
        runtime_sandbox=policy.runtime_sandbox,
        orchestrator_only_writes=policy.orchestrator_only_writes,
        final_optimal_dist=view.optimal_distance(),
        messages=messages,
    )
