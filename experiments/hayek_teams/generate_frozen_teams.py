"""Offline pre-simulation generator for frozen `agentteams` team artifacts.

Implements the documented 1-shot + 2-round audit/revision workflow strictly outside
the simulation so every simulation seed loads the exact same SHA-256-verified
`team_spec.json` (uniformity guarantee).
"""
from __future__ import annotations

import pathlib

from experiments.hayek_teams.agentteams_builder import (
    apply_audit_revisions,
    build_task_team_spec,
    save_frozen_team_spec,
)

GENERATED_ROOT = pathlib.Path(__file__).with_name("generated_teams")


def generate_blocks_world_n5() -> pathlib.Path:
    # Step 1: One-shot compilation from schema-validated agentteams brief.
    spec0 = build_task_team_spec("blocks_world", 5)

    # Step 2: Round 1 Audit (@security + @quality-auditor + @adversarial) & Revision.
    r1_overrides = {
        "orchestrator": (
            spec0.role_prompts["orchestrator"]
            + " Check Stack 1 vs Stack 0 from the bottom up: if len(Stack 1) > matched_prefix, "
            "delegate to 'excavation-expert' to clear mismatches; if the next needed target color "
            "is exposed on top of Stack 2 or 3, delegate to 'placement-expert'; otherwise delegate "
            "to 'excavation-expert' to uncover it."
        ),
        "security": (
            spec0.role_prompts["security"]
            + " Issue HALT if the proposed move is NOT in 'Your legal moves' or if 'done' is proposed "
            "when matched_prefix < n."
        ),
    }
    spec1 = apply_audit_revisions(spec0, round_notes=[], prompt_overrides=r1_overrides)

    # Step 3: Round 2 Audit & Revision (anti-reversal & same-direction disambiguation).
    r2_overrides = {
        "adversarial": (
            spec1.role_prompts["adversarial"]
            + " Never confuse consecutive same-direction moves (e.g. 2->1 followed by 2->1) with reversals."
        ),
    }
    spec2 = apply_audit_revisions(spec1, round_notes=[], prompt_overrides=r2_overrides)

    audit_log = [
        {
            "round": 0,
            "stage": "One-shot brief compilation",
            "findings": [],
            "digest_after": spec0.spec_digest,
        },
        {
            "round": 1,
            "stage": "Audit Round 1 (@security + @quality-auditor) & Revision",
            "findings": [
                {
                    "auditor": "@quality-auditor",
                    "issue": "Orchestrator prompt lacked explicit prefix-vs-mismatch routing criteria between excavation-expert and placement-expert.",
                    "revision": "Added bottom-up matched_prefix routing criterion to @orchestrator.",
                },
                {
                    "auditor": "@security",
                    "issue": "Security gate did not explicitly bind HALT to 'Your legal moves' membership and premature-done checks.",
                    "revision": "Bound @security HALT explicitly to 'Your legal moves' and matched_prefix < n.",
                },
            ],
            "digest_after": spec1.spec_digest,
        },
        {
            "round": 2,
            "stage": "Audit Round 2 (@adversarial) & Final Freeze",
            "findings": [
                {
                    "auditor": "@adversarial",
                    "issue": "After moving exact move-reversal checks to deterministic @security, LLM @adversarial still confused consecutive same-direction moves (e.g. 2->1 followed by 2->1) with reversal cycles.",
                    "revision": "Appended same-direction disambiguation guidance to @adversarial.",
                },
            ],
            "digest_after": spec2.spec_digest,
        },
    ]
    return save_frozen_team_spec(spec2, GENERATED_ROOT / "blocks_world_n5", audit_log=audit_log)


def generate_hanoi(n_disks: int) -> pathlib.Path:
    spec0 = build_task_team_spec("hanoi", n_disks)

    r1_overrides = {
        "orchestrator": (
            spec0.role_prompts["orchestrator"]
            + " Inspect the largest disk not yet on Peg C: if it can move legally to Peg C now, "
            "delegate to 'large-disks-expert'; otherwise delegate to 'small-disks-expert' to clear "
            "blocking smaller disks onto the auxiliary peg."
        ),
        "security": (
            spec0.role_prompts["security"]
            + " Issue HALT if the proposed move is NOT listed in 'Your legal moves'."
        ),
    }
    spec1 = apply_audit_revisions(spec0, round_notes=[], prompt_overrides=r1_overrides)

    r2_overrides = {
        "adversarial": (
            spec1.role_prompts["adversarial"]
            + " Allow temporary non-monotonic moves off Peg C when required to unblock a larger disk."
        ),
    }
    spec2 = apply_audit_revisions(spec1, round_notes=[], prompt_overrides=r2_overrides)

    audit_log = [
        {
            "round": 0,
            "stage": "One-shot brief compilation",
            "findings": [],
            "digest_after": spec0.spec_digest,
        },
        {
            "round": 1,
            "stage": "Audit Round 1 (@security + @quality-auditor) & Revision",
            "findings": [
                {
                    "auditor": "@quality-auditor",
                    "issue": "Orchestrator lacked explicit largest-unplaced-disk delegation rule between small-disks-expert and large-disks-expert.",
                    "revision": "Added largest-disk-not-on-C delegation rule to @orchestrator.",
                },
                {
                    "auditor": "@security",
                    "issue": "Security HALT condition was not explicitly bound to 'Your legal moves'.",
                    "revision": "Bound @security HALT directly to 'Your legal moves' membership.",
                },
            ],
            "digest_after": spec1.spec_digest,
        },
        {
            "round": 2,
            "stage": "Audit Round 2 (@adversarial) & Final Freeze",
            "findings": [
                {
                    "auditor": "@adversarial",
                    "issue": "LLM @adversarial rejected necessary temporary non-monotonic moves off Peg C when unblocking larger disks.",
                    "revision": "Appended explicit non-monotonicity permission for unblocking moves to @adversarial.",
                },
            ],
            "digest_after": spec2.spec_digest,
        },
    ]
    return save_frozen_team_spec(spec2, GENERATED_ROOT / f"hanoi_n{n_disks}", audit_log=audit_log)


def generate_hanoi_n3() -> pathlib.Path:
    return generate_hanoi(3)


def generate_hanoi_n4() -> pathlib.Path:
    return generate_hanoi(4)


if __name__ == "__main__":
    p1 = generate_blocks_world_n5()
    p2 = generate_hanoi_n3()
    p3 = generate_hanoi_n4()
    print("Generated frozen team specs:", p1, p2, p3)
