"""Export `baseagent-messages/v1` JSON bundles for `analytics/messages/index.html`."""
from __future__ import annotations

import datetime as dt
import json
import pathlib
from typing import Any

from experiments.hayek_teams.arms import EpisodeSummary

ARM_HIERARCHIES: dict[str, dict[str, dict[str, list[str]]]] = {
    "blocks_world": {
        "flat-team": {"tiers": {"peers": ["peer-a", "peer-b"]}},
        "hier-team": {
            "tiers": {
                "executive": ["orchestrator"],
                "governance": ["auditor"],
                "workstream": ["excavation", "placement"],
            }
        },
        "hayek-auction": {
            "tiers": {
                "auction": ["world_bank"],
                "workstream": ["excavation", "placement"],
            }
        },
        "agentteams-auto": {
            "tiers": {
                "executive": ["orchestrator"],
                "governance": ["security", "quality-auditor", "adversarial"],
                "workstream": ["excavation-expert", "placement-expert"],
            }
        },
        "agentteams-auto-double-audit": {
            "tiers": {
                "executive": ["orchestrator"],
                "governance": ["security", "quality-auditor", "adversarial"],
                "workstream": ["excavation-expert", "placement-expert"],
            }
        },
    },
    "hanoi": {
        "flat-team": {"tiers": {"peers": ["peer-a", "peer-b"]}},
        "hier-team": {
            "tiers": {
                "executive": ["orchestrator"],
                "governance": ["auditor"],
                "workstream": ["small-disks", "large-disks"],
            }
        },
        "hayek-auction": {
            "tiers": {
                "auction": ["world_bank"],
                "workstream": ["small-disks", "large-disks"],
            }
        },
        "agentteams-auto": {
            "tiers": {
                "executive": ["orchestrator"],
                "governance": ["security", "quality-auditor", "adversarial"],
                "workstream": ["small-disks-expert", "large-disks-expert"],
            }
        },
    },
}


def build_message_bundle(
    experiments: list[dict[str, Any]],
) -> dict[str, Any]:
    """Assemble a canonical `baseagent-messages/v1` bundle."""
    return {
        "schema": "baseagent-messages/v1",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "experiments": experiments,
    }


def summary_to_sim_record(summary: EpisodeSummary) -> dict[str, Any]:
    """Convert an `EpisodeSummary` into one simulation entry for the Message Explorer."""
    hierarchy = ARM_HIERARCHIES.get(summary.domain, {}).get(
        summary.arm, {"tiers": {"peers": []}}
    )
    return {
        "sim_id": f"{summary.arm}_seed{summary.seed}",
        "arm": summary.arm,
        "seed": summary.seed,
        "n_size": summary.n_size,
        "solved": summary.solved,
        "moves_used": summary.moves_used,
        "optimal_moves": summary.optimal_moves,
        "invalid_actions": summary.invalid_actions,
        "auditor_vetoes": summary.auditor_vetoes,
        "security_halts": summary.security_halts,
        "spec_digest": summary.spec_digest,
        "hierarchy": hierarchy,
        "messages": summary.messages,
    }


def generate_default_fixture(
    out_path: pathlib.Path = pathlib.Path("analytics/fixtures/hayek-teams-messages.v1.json"),
) -> pathlib.Path:
    """Generate a zero-cost scripted multi-experiment fixture for the Message Explorer."""
    from models.blocks_world import BlocksWorldModel, NativeBlocksWorldSolver
    from models.hanoi import HanoiModel, NativeHanoiSolver
    from experiments.hayek_teams.arms import DeciderResponse, run_blocks_world_arm, run_hanoi_arm

    def _bw_oracle(n_blocks: int, seed: int, arm: str):
        shadow = BlocksWorldModel(n_blocks=n_blocks, n_colors=4, seed=seed)
        flagged = {"done": False}

        def dec(role: str, prompt: str) -> DeciderResponse:
            s = [[], [], [], []]
            for line in prompt.splitlines():
                t = line.strip()
                for i in range(4):
                    if t.startswith(f"Stack {i}"):
                        rhs = t.split(":", 1)[1].strip()
                        s[i] = [] if rhs == "(empty)" else rhs.split()
            shadow._stacks = s
            shadow.terminated = False
            act, src, dst = NativeBlocksWorldSolver.next_action(shadow.read_view())
            is_plc = (act == "done") or (dst == 1)
            if role == "orchestrator":
                tgt = "placement" if is_plc else "excavation"
                if arm == "agentteams-auto":
                    tgt = f"{tgt}-expert"
                return DeciderResponse(json.dumps({"delegate": tgt, "note": f"prefix={shadow.matched_prefix_len()}"}), 20, 10)
            if role == "auditor":
                if not flagged["done"]:
                    flagged["done"] = True
                    return DeciderResponse(json.dumps({"approve": False, "reason": "verify move"}), 20, 10)
                return DeciderResponse(json.dumps({"approve": True, "reason": "ok"}), 20, 8)
            if role == "security":
                if not flagged["done"]:
                    flagged["done"] = True
                    return DeciderResponse(json.dumps({"verdict": "HALT", "reason": "demo C-2 halt"}), 20, 10)
                return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 20, 8)
            if role in ("quality-auditor", "adversarial"):
                return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 20, 8)
            if "Your wealth=" in prompt:
                mine = (role == "placement" and is_plc) or (role == "excavation" and not is_plc)
                p = {"bid": 5.0 if mine else 0.5, "action": act}
                if act == "move":
                    p["src"], p["dst"] = src, dst
                return DeciderResponse(json.dumps(p), 25, 12)
            p = {"action": act}
            if act == "move":
                p["src"], p["dst"] = src, dst
            return DeciderResponse(json.dumps(p), 20, 10)

        return dec

    def _hanoi_oracle(n_disks: int, seed: int, arm: str):
        shadow = HanoiModel(n_disks=n_disks, random_start=True, seed=seed)
        split = max(1, n_disks // 2)

        def dec(role: str, prompt: str) -> DeciderResponse:
            pegs: dict[str, list[int]] = {"A": [], "B": [], "C": []}
            for line in prompt.splitlines():
                t = line.strip()
                for pg in ("A", "B", "C"):
                    if t.startswith(f"Peg {pg} "):
                        rhs = t.split(":", 1)[1].strip()
                        pegs[pg] = [] if rhs == "(empty)" else [int(x) for x in rhs.split()]
            shadow._pegs = pegs
            shadow.terminated = False
            src, dst = NativeHanoiSolver.next_move(shadow.read_view())
            disk = pegs[src][-1]
            is_small = disk <= split
            if role == "orchestrator":
                tgt = "small-disks" if is_small else "large-disks"
                if arm == "agentteams-auto":
                    tgt = f"{tgt}-expert"
                return DeciderResponse(json.dumps({"delegate": tgt, "note": f"move disk {disk}"}), 20, 10)
            if role == "auditor":
                return DeciderResponse(json.dumps({"approve": True, "reason": "ok"}), 20, 8)
            if role in ("security", "quality-auditor", "adversarial"):
                return DeciderResponse(json.dumps({"verdict": "PASS", "reason": "ok"}), 20, 8)
            if "Your wealth=" in prompt:
                mine = (role == "small-disks" and is_small) or (role == "large-disks" and not is_small)
                return DeciderResponse(json.dumps({"bid": 5.0 if mine else 0.5, "src": src, "dst": dst}), 25, 12)
            return DeciderResponse(json.dumps({"src": src, "dst": dst}), 20, 10)

        return dec

    bw_sims = [
        summary_to_sim_record(run_blocks_world_arm(arm, n_blocks=5, seed=201, decider=_bw_oracle(5, 201, arm)))
        for arm in ("flat-team", "hier-team", "hayek-auction", "agentteams-auto")
    ]
    h_sims = [
        summary_to_sim_record(run_hanoi_arm(arm, n_disks=3, random_start=True, seed=201, decider=_hanoi_oracle(3, 201, arm)))
        for arm in ("flat-team", "hier-team", "hayek-auction", "agentteams-auto")
    ]

    bundle = build_message_bundle(
        [
            {
                "experiment_id": "blocks_world_n5",
                "domain": "blocks_world",
                "model": "scripted-fixture",
                "simulations": bw_sims,
            },
            {
                "experiment_id": "hanoi_n3",
                "domain": "hanoi",
                "model": "scripted-fixture",
                "simulations": h_sims,
            },
        ]
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = generate_default_fixture()
    print("Wrote message explorer fixture:", p)
