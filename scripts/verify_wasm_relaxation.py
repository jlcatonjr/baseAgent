#!/usr/bin/env python3
"""Ask agentteams' own sandbox relaxation gate whether a signed decision lowers the battery's WASM floor for a run.

Reader: experiments/battery/wasm_switch.mjs (verifyRelaxation) spawns this when an argv ``--wasm off`` meets a projected
model-substrate ``on`` (.agentteams/sandbox-state.json). The operator's decision of 2026-11-19 (Jim, Q3): that lowering
is allowed ONLY when an operator-signed decision row authorizes it. This helper re-implements nothing: it calls
``agentteams.cli.sandbox_relaxation_gate.authorize`` for the relaxation ``sandbox-wasm-off:model-substrate-run``
(kind ``sandbox-wasm-off``, not standing) with ``consume=False``. That gate requires a decision row whose scope and
effect are exactly that action, that is not a waiver, that carries the operator's Ed25519 signature with a traceable
lineage, and that no unretracted HALT blocks (C-2).

Fail closed. It prints one JSON line and exits 0 only when the gate returns ``authorization == "ed25519-decision"``.
Everything else exits 2 with ``{"ok": false, "why": ...}``: agentteams (or its gate) not importable, the gate refusing,
an unexpected record, and an UNGOVERNED workspace, where the gate would return ``notice-only`` without any decision.
Notice-only is not a signed decision, so it never lowers the floor here.

TODO(@security ruling pending, 2026-11-19): ``consume=False`` means one signed row authorizes every run until it is
retracted or HALTed. Whether a per-run relaxation should spend its row is for baseAgent's @security to rule.

Usage: python -I scripts/verify_wasm_relaxation.py [--team-dir .claude/agents]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KIND = "sandbox-wasm-off"
QUALIFIER = "model-substrate-run"
ACTION = f"{KIND}:{QUALIFIER}"
ROOT = Path(__file__).resolve().parents[1]


def _emit(obj: dict, code: int) -> int:
    print(json.dumps(obj, sort_keys=True))
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--team-dir", default=".claude/agents", help="the agentteams team directory, repository-relative")
    args = parser.parse_args(argv)
    team = (ROOT / args.team_dir).resolve()
    if not team.is_relative_to(ROOT) or not team.is_dir():
        return _emit({"ok": False, "action": ACTION, "why": f"team directory {args.team_dir!r} is not a directory inside the repository"}, 2)
    try:
        from agentteams.cli.sandbox_relaxation_gate import Relaxation, authorize
    except Exception as exc:  # noqa: BLE001 - any import failure refuses
        return _emit({"ok": False, "action": ACTION,
                      "why": f"agentteams' sandbox relaxation gate is not importable ({type(exc).__name__}: {exc})"}, 2)
    try:
        records = authorize(team, [Relaxation(KIND, QUALIFIER, standing=False)], consume=False)
    except Exception as exc:  # noqa: BLE001 - SandboxRelaxationError or anything else refuses
        return _emit({"ok": False, "action": ACTION, "why": f"{type(exc).__name__}: {exc}"}, 2)
    if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
        return _emit({"ok": False, "action": ACTION, "why": f"unexpected gate result {records!r}"[:300]}, 2)
    rec = records[0]
    if rec.get("authorization") != "ed25519-decision" or rec.get("action") != ACTION:
        return _emit({"ok": False, "action": ACTION,
                      "why": f"authorization {rec.get('authorization')!r} is not an operator-signed (Ed25519) decision"}, 2)
    key_id, sig = str(rec.get("key_id") or ""), str(rec.get("signature_prefix") or "")
    if not key_id or not sig:
        return _emit({"ok": False, "action": ACTION, "why": "the gate's record names no key id or signature"}, 2)
    return _emit({"ok": True, "action": ACTION, "decision": f"{key_id}@{sig}",
                  "decision_date": str(rec.get("decision_date") or ""), "authorization": rec["authorization"]}, 0)


if __name__ == "__main__":
    sys.exit(main())
