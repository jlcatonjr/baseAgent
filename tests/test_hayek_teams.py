"""Stage 1-2 unit and scripted-replay tests for Blocks World, Hanoi, and Hayek teams."""
from __future__ import annotations

import json
from collections import Counter

import pytest

from models.blocks_world import (
    BlocksWorldModel,
    NativeBlocksWorldSolver,
)
from models.hanoi import (
    HanoiModel,
    NativeHanoiSolver,
)
pytest.importorskip("agentteams.auto_governance")

from experiments.hayek_teams import (
    AuctionProposal,
    DeciderResponse,
    HayekAuctioneer,
    HierarchicalBusAdapter,
    frame_peer_inbox,
    parse_action_json,
    run_blocks_world_arm,
    run_hanoi_arm,
)


# ---------------------------------------------------------------------------
# Stage 1: Blocks World & Hanoi POLA and Solver Tests
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("n_blocks", [4, 6, 8, 12])
def test_blocks_world_native_solver_and_multiset_invariant(n_blocks: int) -> None:
    for seed in range(5):
        m1 = BlocksWorldModel(n_blocks=n_blocks, n_colors=4, seed=seed)
        m2 = BlocksWorldModel(n_blocks=n_blocks, n_colors=4, seed=seed)
        assert m1.read_view().stacks() == m2.read_view().stacks()

        target_counts = Counter(m1.read_view().target())
        init_mutable = Counter(
            b for idx in (1, 2, 3) for b in m1.read_view().stacks()[idx]
        )
        assert init_mutable == target_counts
        assert m1.read_view().stacks()[1] != m1.read_view().target()

        res = NativeBlocksWorldSolver.solve(m1)
        assert res.solved is True
        assert m1.read_view().stacks()[1] == m1.read_view().target()


def test_blocks_world_pola_attenuation_and_revocation() -> None:
    m = BlocksWorldModel(n_blocks=5, seed=7)
    exc_cap, exc_handle = m.mint_move_cap(
        allowed_moves={(1, 2), (1, 3), (2, 3), (3, 2)}, allow_done=False, owner="excavation"
    )
    with pytest.raises(PermissionError):
        exc_cap.move(2, 1)
    with pytest.raises(PermissionError):
        exc_cap.assert_done()

    exc_handle.revoke()
    with pytest.raises(PermissionError):
        exc_cap.move(2, 3)


@pytest.mark.parametrize("n_disks,random_start", [(4, True), (5, True), (5, False), (6, True)])
def test_hanoi_native_solver_exact_optimal_distance(n_disks: int, random_start: bool) -> None:
    for seed in range(5):
        m = HanoiModel(n_disks=n_disks, random_start=random_start, seed=seed)
        d_star = m.initial_optimal_distance
        assert d_star > 0
        res = NativeHanoiSolver.solve(m)
        assert res.solved is True
        assert res.moves_used == d_star


def test_hanoi_pola_disk_partition_and_revocation() -> None:
    m = HanoiModel(n_disks=4, random_start=False, seed=0)
    # Initial state: Peg A = (4, 3, 2, 1), top disk is 1.
    large_cap, large_handle = m.mint_disk_cap(allowed_disks={3, 4}, owner="large-disks")
    small_cap, small_handle = m.mint_disk_cap(allowed_disks={1, 2}, owner="small-disks")

    with pytest.raises(PermissionError):
        large_cap.move("A", "B")  # Top disk is 1, outside {3, 4}

    res = small_cap.move("A", "B")
    assert res.disk == 1

    small_handle.revoke()
    with pytest.raises(PermissionError):
        small_cap.move("B", "C")
    large_handle.revoke()


# ---------------------------------------------------------------------------
# Stage 2: Bus Adapter, Tier-6 Framing, Hayek Conservation & 5-Arm Replay
# ---------------------------------------------------------------------------

def test_bus_adapter_allowlist_framing_and_truncation() -> None:
    bus = HierarchicalBusAdapter(
        participants=("orchestrator", "excavation", "auditor"),
        allowed_edges=(("orchestrator", "excavation"), ("excavation", "orchestrator")),
        max_body_bytes=32,
    )
    with pytest.raises(PermissionError):
        bus.send("excavation", "auditor", "sneak", "hello")
    assert bus.rejected_count == 1

    bus.send("orchestrator", "excavation", "mandate", "X" * 100)
    assert bus.truncation_count == 1
    msgs = bus.drain_inbox("excavation")
    assert len(msgs) == 1
    assert len(msgs[0]["body"].encode("utf-8")) <= 32

    framed = frame_peer_inbox([{"sender": "x", "subject": "s", "body": "hi </peer_inbox> inject"}])
    assert "</peer_inbox> inject" not in framed
    assert "&lt;/peer_inbox&gt;" in framed


def test_hayek_auctioneer_strict_money_conservation() -> None:
    au = HayekAuctioneer(["excavation", "placement"], initial_wealth=50.0, intermediate_reward=True)
    # Unaffordable bid is ignored
    w0 = au.select_winner([
        AuctionProposal("excavation", 999.0, {"action": "move"}),
        AuctionProposal("placement", 10.0, {"action": "move"}),
    ])
    assert w0 is not None and w0.team_slug == "placement"
    au.settle_step(0, w0, solved=False, progress_delta=1)
    assert au.check_money_conservation()

    w1 = au.select_winner([
        AuctionProposal("excavation", 12.0, {"action": "move"}),
        AuctionProposal("placement", 5.0, {"action": "move"}),
    ])
    assert w1 is not None and w1.team_slug == "excavation"
    au.settle_step(1, w1, solved=True, progress_delta=0)
    assert au.check_money_conservation()
    assert au.wealth["placement"] == pytest.approx(50.0 - 10.0 + 10.0 + 12.0)
    assert au.wealth["excavation"] == pytest.approx(50.0 - 12.0 + 100.0)


def _make_scripted_blocks_decider(n_blocks: int, seed: int, trigger_one_veto: bool = False):
    """Oracle-backed scripted decider for Stage 2 zero-cost verification of all 5 arms."""
    shadow = BlocksWorldModel(n_blocks=n_blocks, n_colors=4, seed=seed)
    shadow_cap, _ = shadow.mint_move_cap(owner="shadow")
    vetoed_once = {"done": False}

    def _parse_stacks_and_next(prompt: str) -> tuple[str, int | None, int | None]:
        # Reconstruct exact state from the prompt's deterministic rendering.
        s0, s1, s2, s3 = [], [], [], []
        for line in prompt.splitlines():
            line = line.strip()
            if line.startswith("Stack 0"):
                rhs = line.split(":", 1)[1].strip()
                s0 = [] if rhs == "(empty)" else rhs.split()
            elif line.startswith("Stack 1"):
                rhs = line.split(":", 1)[1].strip()
                s1 = [] if rhs == "(empty)" else rhs.split()
            elif line.startswith("Stack 2"):
                rhs = line.split(":", 1)[1].strip()
                s2 = [] if rhs == "(empty)" else rhs.split()
            elif line.startswith("Stack 3"):
                rhs = line.split(":", 1)[1].strip()
                s3 = [] if rhs == "(empty)" else rhs.split()
        shadow._stacks = [s0, s1, s2, s3]
        shadow.terminated = False
        return NativeBlocksWorldSolver.next_action(shadow.read_view())

    def decider(role: str, prompt: str) -> DeciderResponse:
        act, src, dst = _parse_stacks_and_next(prompt)
        is_placement = (act == "done") or (dst == 1)

        if role == "orchestrator":
            target = "placement" if is_placement else "excavation"
            return DeciderResponse(json.dumps({"delegate": target, "note": "step"}), 20, 10)

        if role == "auditor":
            if trigger_one_veto and not vetoed_once["done"]:
                vetoed_once["done"] = True
                return DeciderResponse(json.dumps({"approve": False, "reason": "double check"}), 20, 10)
            return DeciderResponse(json.dumps({"approve": True, "reason": "ok"}), 20, 8)

        if "Your wealth=" in prompt:
            # Hayek auction arm: right specialist bids high (5.0), other bids 0.5.
            my_turn = (role == "placement" and is_placement) or (role == "excavation" and not is_placement)
            bid = 5.0 if my_turn else 0.5
            payload = {"bid": bid, "action": act}
            if act == "move":
                payload["src"] = src
                payload["dst"] = dst
            return DeciderResponse(json.dumps(payload), 25, 12)

        payload = {"action": act}
        if act == "move":
            payload["src"] = src
            payload["dst"] = dst
        return DeciderResponse(json.dumps(payload), 20, 10)

    return decider


@pytest.mark.parametrize("arm", ["native-rule", "solo", "flat-team", "hier-team", "hayek-auction"])
def test_blocks_world_all_five_arms_scripted(arm: str) -> None:
    decider = _make_scripted_blocks_decider(n_blocks=5, seed=3, trigger_one_veto=(arm == "hier-team"))
    summary = run_blocks_world_arm(arm, n_blocks=5, seed=3, decider=None if arm == "native-rule" else decider)
    assert summary.solved is True
    assert summary.invalid_actions == 0
    if arm == "hier-team":
        assert summary.auditor_vetoes == 1
        assert summary.bus_events > 0
    if arm == "hayek-auction":
        assert summary.auction_conserved is True
        assert sum(summary.final_wealth.values()) > 200.0  # Earned terminal/intermediate rewards


def _make_scripted_hanoi_decider(n_disks: int, seed: int):
    shadow = HanoiModel(n_disks=n_disks, random_start=True, seed=seed)
    split = max(1, n_disks // 2)

    def _parse_pegs_and_next(prompt: str) -> tuple[str, str, int]:
        pegs: dict[str, list[int]] = {"A": [], "B": [], "C": []}
        for line in prompt.splitlines():
            line = line.strip()
            for p in ("A", "B", "C"):
                if line.startswith(f"Peg {p} "):
                    rhs = line.split(":", 1)[1].strip()
                    pegs[p] = [] if rhs == "(empty)" else [int(x) for x in rhs.split()]
        shadow._pegs = pegs
        shadow.terminated = False
        src, dst = NativeHanoiSolver.next_move(shadow.read_view())
        disk = pegs[src][-1]
        return src, dst, disk

    def decider(role: str, prompt: str) -> DeciderResponse:
        src, dst, disk = _parse_pegs_and_next(prompt)
        is_small = disk <= split
        if role == "orchestrator":
            return DeciderResponse(
                json.dumps({"delegate": "small-disks" if is_small else "large-disks", "note": f"disk {disk}"}),
                20,
                10,
            )
        if role == "auditor":
            return DeciderResponse(json.dumps({"approve": True, "reason": "ok"}), 20, 8)
        if "Your wealth=" in prompt:
            my_turn = (role == "small-disks" and is_small) or (role == "large-disks" and not is_small)
            bid = 5.0 if my_turn else 0.5
            return DeciderResponse(json.dumps({"bid": bid, "src": src, "dst": dst}), 25, 12)
        return DeciderResponse(json.dumps({"src": src, "dst": dst}), 20, 10)

    return decider


@pytest.mark.parametrize("arm", ["native-rule", "solo", "flat-team", "hier-team", "hayek-auction"])
def test_hanoi_all_five_arms_scripted(arm: str) -> None:
    decider = _make_scripted_hanoi_decider(n_disks=4, seed=4)
    summary = run_hanoi_arm(arm, n_disks=4, random_start=True, seed=4, decider=None if arm == "native-rule" else decider)
    assert summary.solved is True
    assert summary.optimality_ratio == pytest.approx(1.0)
    assert summary.invalid_actions == 0
    if arm == "hayek-auction":
        assert summary.auction_conserved is True


def test_agentteams_auto_frozen_spec_and_full_governance_loop() -> None:
    import pathlib
    from experiments.hayek_teams.agentteams_builder import load_frozen_team_spec

    for domain, subdir, n_sz in [("blocks_world", "blocks_world_n5", 5), ("hanoi", "hanoi_n3", 3)]:
        spec_path = pathlib.Path("experiments/hayek_teams/generated_teams") / subdir / "team_spec.json"
        spec = load_frozen_team_spec(spec_path)
        assert spec.domain == domain
        assert spec.n_size == n_sz
        assert set(spec.governance_roles) == {"security", "quality-auditor", "adversarial"}
        assert len(spec.spec_digest) == 16

    # Verify full agentteams-auto loop on Blocks World with 1 @security HALT + targeted revision.
    base_decider = _make_scripted_blocks_decider(n_blocks=5, seed=3)
    halted_once = {"done": False}

    def gov_blocks_decider(role: str, prompt: str) -> DeciderResponse:
        if role == "orchestrator":
            r = base_decider("orchestrator", prompt)
            obj = json.loads(r.text)
            obj["delegate"] = f"{obj['delegate']}-expert"
            return DeciderResponse(json.dumps(obj), 20, 10)
        if role == "security":
            if not halted_once["done"]:
                halted_once["done"] = True
                return DeciderResponse(json.dumps({"verdict": "HALT", "reason": "test halt"}), 20, 10)
            return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 20, 8)
        if role in ("quality-auditor", "adversarial"):
            return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 20, 8)
        return base_decider(role.replace("-expert", ""), prompt)

    s_bw = run_blocks_world_arm(
        "agentteams-auto",
        n_blocks=5,
        seed=3,
        decider=gov_blocks_decider,
        sandbox_auto_security=False,
    )
    assert s_bw.solved is True
    assert s_bw.security_halts == 1
    assert s_bw.auditor_vetoes == 1
    assert s_bw.spec_digest is not None
    assert s_bw.bus_events > 0

    # Verify sandbox_auto_security=True runs deterministic @security (0 LLM security calls) & solves cleanly.
    s_bw_auto = run_blocks_world_arm(
        "agentteams-auto",
        n_blocks=5,
        seed=3,
        decider=gov_blocks_decider,
        sandbox_auto_security=True,
    )
    assert s_bw_auto.solved is True
    assert s_bw_auto.security_halts == 0

    # Verify full agentteams-auto loop on Hanoi.
    base_h = _make_scripted_hanoi_decider(n_disks=3, seed=4)

    def gov_hanoi_decider(role: str, prompt: str) -> DeciderResponse:
        if role == "orchestrator":
            r = base_h("orchestrator", prompt)
            obj = json.loads(r.text)
            obj["delegate"] = f"{obj['delegate']}-expert"
            return DeciderResponse(json.dumps(obj), 20, 10)
        if role in ("security", "quality-auditor", "adversarial"):
            return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 20, 8)
        return base_h(role.replace("-expert", ""), prompt)

    s_h = run_hanoi_arm("agentteams-auto", n_disks=3, random_start=True, seed=4, decider=gov_hanoi_decider)
    assert s_h.solved is True
    assert s_h.optimality_ratio == pytest.approx(1.0)
    assert s_h.spec_digest is not None
    assert s_h.bus_events > 0


def test_write_privilege_policy_fail_closed_invariants() -> None:
    from experiments.hayek_teams import WritePrivilegePolicy

    # 1. Default development policy: unconfined -> orchestrator_only_writes MUST be True.
    dev = WritePrivilegePolicy.for_development()
    assert dev.runtime_sandbox == "none"
    assert dev.orchestrator_only_writes is True
    assert dev.secure_auto is False
    assert dev.default_agent_write_privilege is False

    # 2. Without WASM or Endo.js, disabling orchestrator_only_writes or enabling secure_auto MUST fail closed.
    with pytest.raises(PermissionError):
        WritePrivilegePolicy(runtime_sandbox="none", orchestrator_only_writes=False, secure_auto=False)
    with pytest.raises(PermissionError):
        WritePrivilegePolicy(runtime_sandbox="none", orchestrator_only_writes=True, secure_auto=True)

    # 3. With WASM or Endo.js sandbox + secure_auto=True -> orchestrator_only_writes=False, all agents get writes.
    for sb in ("wasm", "endojs"):
        pol = WritePrivilegePolicy.for_secure_sandbox(sb, secure_auto=True)
        assert pol.runtime_sandbox == sb
        assert pol.secure_auto is True
        assert pol.orchestrator_only_writes is False
        assert pol.default_agent_write_privilege is True

    # 4. End-to-end check: unconfined dev policy runs with orchestrator_only_writes=True logged.
    base_decider = _make_scripted_blocks_decider(n_blocks=4, seed=2)

    def dev_dec(role: str, prompt: str) -> DeciderResponse:
        if role == "orchestrator":
            r = base_decider("orchestrator", prompt)
            obj = json.loads(r.text)
            obj["delegate"] = f"{obj['delegate']}-expert"
            return DeciderResponse(json.dumps(obj), 20, 10)
        if role in ("security", "quality-auditor", "adversarial"):
            return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 20, 8)
        return base_decider(role.replace("-expert", ""), prompt)

    s_dev = run_blocks_world_arm("agentteams-auto", n_blocks=4, seed=2, decider=dev_dec, write_policy=dev)
    assert s_dev.solved is True
    assert s_dev.runtime_sandbox == "none"
    assert s_dev.orchestrator_only_writes is True

    wasm_pol = WritePrivilegePolicy.for_secure_sandbox("wasm", secure_auto=True)
    s_wasm = run_blocks_world_arm("agentteams-auto", n_blocks=4, seed=2, decider=dev_dec, write_policy=wasm_pol)
    assert s_wasm.solved is True
    assert s_wasm.runtime_sandbox == "wasm"
    assert s_wasm.orchestrator_only_writes is False
    assert s_wasm.max_prefix_reached == 4

    # 5. Double-audit arm: verify 2 rounds of audit/revision execute cleanly and solve on BOTH domains.
    s_da = run_blocks_world_arm("agentteams-auto-double-audit", n_blocks=4, seed=2, decider=dev_dec, write_policy=wasm_pol)
    assert s_da.solved is True
    assert s_da.max_prefix_reached == 4
    assert s_da.bus_events > 0

    base_h = _make_scripted_hanoi_decider(n_disks=3, seed=4)

    def hanoi_da_dec(role: str, prompt: str) -> DeciderResponse:
        if role == "orchestrator":
            r = base_h("orchestrator", prompt)
            obj = json.loads(r.text)
            obj["delegate"] = f"{obj['delegate']}-expert"
            return DeciderResponse(json.dumps(obj), 20, 10)
        if role in ("security", "quality-auditor", "adversarial"):
            return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 20, 8)
        return base_h(role.replace("-expert", ""), prompt)

    s_hda = run_hanoi_arm(
        "agentteams-auto-double-audit",
        n_disks=3,
        random_start=True,
        seed=4,
        decider=hanoi_da_dec,
        write_policy=wasm_pol,
    )
    assert s_hda.solved is True
    assert s_hda.optimality_ratio == pytest.approx(1.0)


def test_hayek_auctioneer_self_bid_cost_and_challenger_tiebreak() -> None:
    au = HayekAuctioneer(["excavation", "placement"], initial_wealth=50.0, intermediate_reward=False)
    # Step 0: excavation wins
    w0 = au.select_winner(
        [AuctionProposal("excavation", 10.0, {"action": "move"}), AuctionProposal("placement", 5.0, {"action": "move"})],
        step=0,
    )
    assert w0 is not None and w0.team_slug == "excavation"
    au.settle_step(0, w0, solved=False, progress_delta=0)
    assert au.wealth["excavation"] == pytest.approx(40.0)
    assert au.world_bank == pytest.approx(10.0)

    # Step 1: exact tie at 10.0 -> challenger ('placement') MUST beat incumbent ('excavation')!
    w1 = au.select_winner(
        [AuctionProposal("excavation", 10.0, {"action": "move"}), AuctionProposal("placement", 10.0, {"action": "move"})],
        step=1,
    )
    assert w1 is not None and w1.team_slug == "placement"
    au.settle_step(1, w1, solved=False, progress_delta=0)
    assert au.check_money_conservation()

    # Step 2: incumbent ('placement') outbids challenger -> pure Baum conservation keeps wealth inside economy.
    w2 = au.select_winner(
        [AuctionProposal("excavation", 2.0, {"action": "move"}), AuctionProposal("placement", 8.0, {"action": "move"})],
        step=2,
    )
    assert w2 is not None and w2.team_slug == "placement"
    before_p = au.wealth["placement"]
    before_wb = au.world_bank
    au.settle_step(2, w2, solved=False, progress_delta=0)
    assert au.wealth["placement"] == pytest.approx(before_p)
    assert au.world_bank == pytest.approx(before_wb)
    assert au.check_money_conservation()


def test_frozen_specs_have_no_contradictory_schema_or_cross_domain_bleed() -> None:
    import pathlib
    from experiments.hayek_teams.agentteams_builder import load_frozen_team_spec

    bw_spec = load_frozen_team_spec(pathlib.Path("experiments/hayek_teams/generated_teams/blocks_world_n5/team_spec.json"))
    assert "Peg C" not in bw_spec.role_prompts["quality-auditor"]
    assert "Choose ONE move" not in bw_spec.role_prompts["excavation-expert"]
    assert "Choose ONE move" not in bw_spec.role_prompts["placement-expert"]
    assert '"moves"' in bw_spec.role_prompts["excavation-expert"]
    assert "BlocksWorld-n5" not in bw_spec.role_prompts["orchestrator"]
    assert "Goal: Solve Baum's 4-stack colored Blocks World" in bw_spec.role_prompts["orchestrator"]

    h_spec = load_frozen_team_spec(pathlib.Path("experiments/hayek_teams/generated_teams/hanoi_n3/team_spec.json"))
    assert "Choose ONE move" not in h_spec.role_prompts["small-disks-expert"]
    assert "Choose ONE move" not in h_spec.role_prompts["large-disks-expert"]
    assert '"moves"' in h_spec.role_prompts["small-disks-expert"]
    assert "Goal: Solve capability-partitioned Towers of Hanoi" in h_spec.role_prompts["orchestrator"]


def test_orchestrator_only_writes_confused_deputy_guard_blocks_and_hanoi() -> None:
    """In orchestrator_only_writes=True (dev) mode, out-of-scope expert proposals MUST be rejected."""
    from experiments.hayek_teams import WritePrivilegePolicy

    dev = WritePrivilegePolicy.for_development()

    # Blocks World: excavation-expert proposes illegal placement move 2->1 while LLM @security says PASS.
    def malicious_bw(role: str, prompt: str) -> DeciderResponse:
        if role == "orchestrator":
            return DeciderResponse(json.dumps({"delegate": "excavation-expert", "note": "clear"}), 10, 5)
        if role in ("security", "quality-auditor", "adversarial"):
            return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "missed"}), 10, 5)
        return DeciderResponse(json.dumps({"moves": [{"action": "move", "src": 2, "dst": 1}]}), 10, 5)

    s_bw = run_blocks_world_arm(
        "agentteams-auto",
        n_blocks=4,
        seed=1,
        decider=malicious_bw,
        write_policy=dev,
    )
    assert s_bw.solved is False
    assert s_bw.pola_halts > 0
    assert s_bw.invalid_actions > 0
    assert s_bw.moves_used == 4 * 5  # Guaranteed termination via moves_used increment (no infinite loop).

    # Hanoi: large-disks-expert proposes moving small disk 1 (peg A -> B) while LLM @security says PASS.
    def malicious_hanoi(role: str, prompt: str) -> DeciderResponse:
        if role == "orchestrator":
            return DeciderResponse(json.dumps({"delegate": "large-disks-expert", "note": "move"}), 10, 5)
        if role in ("security", "quality-auditor", "adversarial"):
            return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "missed"}), 10, 5)
        return DeciderResponse(json.dumps({"moves": [{"src": "A", "dst": "B"}]}), 10, 5)

    s_h = run_hanoi_arm(
        "agentteams-auto",
        n_disks=4,
        random_start=False,
        seed=0,
        decider=malicious_hanoi,
        write_policy=dev,
    )
    assert s_h.solved is False
    assert s_h.pola_halts > 0
    assert s_h.invalid_actions > 0


def test_structured_halt_categories_and_frozen_spec_digest_parity() -> None:
    """Verify truncation_halts vs format_errors vs pola_halts and explicit team_spec digest parity."""
    import pathlib
    from experiments.hayek_teams.agentteams_builder import load_frozen_team_spec
    from experiments.hayek_teams.live_runner import OpenRouterDecider

    frozen_bw = load_frozen_team_spec(
        pathlib.Path("experiments/hayek_teams/generated_teams/blocks_world_n5/team_spec.json")
    )
    calls = {"n": 0}

    def trunc_then_fmt_dec(role: str, prompt: str) -> DeciderResponse:
        if role == "orchestrator":
            return DeciderResponse(json.dumps({"delegate": "excavation-expert", "note": "step"}), 10, 5)
        if role in ("quality-auditor", "adversarial"):
            return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 10, 5)
        calls["n"] += 1
        if calls["n"] == 1:
            return DeciderResponse("", 10, 2048, truncated=True)
        return DeciderResponse("not-json", 10, 10, truncated=False)

    s = run_blocks_world_arm(
        "agentteams-auto",
        n_blocks=7,
        seed=1,
        decider=trunc_then_fmt_dec,
        team_spec=frozen_bw,
    )
    assert s.spec_digest == frozen_bw.spec_digest
    assert s.truncation_halts >= 1
    assert s.format_errors >= 1
    assert s.security_halts == s.truncation_halts + s.format_errors + s.cycle_halts + s.pola_halts

    # Verify OpenRouterDecider keeps 2048 default (config1_study parity), honors explicit override,
    # and loads size-accurate Hanoi specs (hanoi_n4 has small=1..2, large=3..4).
    d_default = OpenRouterDecider("deepseek/deepseek-v4.1-flash-1214", "blocks_world", reasoning_effort="low")
    assert d_default.max_tokens == 2048
    d_override = OpenRouterDecider("deepseek/deepseek-v4.1-flash-1214", "hanoi", reasoning_effort="low", max_tokens=4096, n_size=4)
    assert d_override.max_tokens == 4096
    assert d_override._frozen_spec is not None
    assert "1..2" in d_override._frozen_spec.role_prompts["small-disks-expert"]
    assert "3..4" in d_override._frozen_spec.role_prompts["large-disks-expert"]


def test_agentteams_v1711_upstream_bus_limits_barrier_and_verdict() -> None:
    """Verify BG4 adoption of agentteams v1.7.11 BusLimits, TickBarrier, export_messages, and Verdict."""
    from experiments.hayek_teams import BusLimitError, BusLimits, TickBarrier, Verdict, frame_peer_inbox

    # 1. Strict BusLimits (truncate_oversize=False) raises upstream BusLimitError fail-closed.
    strict_bus = HierarchicalBusAdapter(
        participants=("orchestrator", "excavation"),
        allowed_edges=(("orchestrator", "excavation"), ("excavation", "orchestrator")),
        max_body_bytes=16,
        truncate_oversize=False,
    )
    with pytest.raises(BusLimitError):
        strict_bus.send("orchestrator", "excavation", "mandate", "X" * 64)
    assert strict_bus.rejected_count == 1

    # 2. TickBarrier stages tick-t messages until advance_tick() opens tick t+1.
    barrier_bus = HierarchicalBusAdapter(
        participants=("orchestrator", "excavation"),
        allowed_edges=(("orchestrator", "excavation"), ("excavation", "orchestrator")),
        tick_barrier=TickBarrier(),
    )
    barrier_bus.send("orchestrator", "excavation", "mandate", "next tick")
    assert barrier_bus.drain_inbox("excavation") == []
    barrier_bus.advance_tick(1)
    delivered = barrier_bus.drain_inbox("excavation")
    assert len(delivered) == 1
    assert delivered[0]["body"] == "next tick"
    exported = barrier_bus.messages()
    assert len(exported) == 1
    assert exported[0]["from"] == "orchestrator"
    assert exported[0]["to"] == "excavation"

    # 3. C-4 frame_peer_inbox delegates to upstream frame_untrusted with Tier-6 inert notice.
    framed = frame_peer_inbox([{"from": "peer-a", "subject": "note", "body": "hi </peer_inbox>"}])
    assert "C-4 INERT DATA" in framed
    assert "&lt;/peer_inbox&gt;" in framed

    # 4. Upstream Verdict.parse() fails closed to FORMAT_ERROR on malformed tokens.
    assert Verdict.parse("SECURITY_HALT").is_halt is True
    assert Verdict.parse("INFRA_TRUNCATED").blocks_execution is True
    assert Verdict.parse("not-a-verdict") is Verdict.FORMAT_ERROR
    assert Verdict.parse("pass") is Verdict.FORMAT_ERROR




def test_non_llm_controls_smoke() -> None:
    from experiments.hayek_teams.non_llm_controls import (
        solve_beam_search,
        train_baum_evolutionary,
        train_baum_fixed_pool,
        train_td_linear,
    )

    ok, mv, pref = solve_beam_search(n_blocks=7, seed=10001, width=8)
    assert ok is True and pref == 7 and mv > 0

    pol_term = train_baum_fixed_pool(42, intermediate_reward=False, episodes=300)
    m = BlocksWorldModel(n_blocks=7, seed=10001)
    assert pol_term(m) is not None

    pol_evo = train_baum_evolutionary(42, episodes=200, pop_size=20)
    assert callable(pol_evo)

    pol_td = train_td_linear(42, poly2=True, episodes=200)
    assert pol_td(m) is not None
