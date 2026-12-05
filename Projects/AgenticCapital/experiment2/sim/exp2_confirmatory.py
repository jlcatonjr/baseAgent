#!/usr/bin/env python3
"""The confirmatory runner's command line (E2-12): `python Projects/AgenticCapital/experiment2/sim/exp2_confirmatory.py
--blocks 1-N [--live]`. A sibling of the driver, so that the driver is imported once, as `ac_sim_exp2`, and never run
as `__main__` (one simulation per process). The gate lives in the driver and in `identity.require_confirmatory_exp2`;
this module only orders the steps: the dry run prints the plan, its shape and plan hashes, its worst case and whether
it is ready, and reads no key; `--live` refuses without a terminal, then runs the gate, and only then reads `.env`
(@security, e2-12-confirmatory-runner-design-2026-11-23, condition 10).

The operator's pause (E2-15), from a second terminal while the live run goes on: `/bin/bash -p
scripts/operator/exp2-pause.sh <journals>` holds the run and returns once no call is in flight ("quiescent: safe to
change networks"); `/bin/bash -p scripts/operator/exp2-resume.sh <journals>` lifts it after one unauthenticated check of
the provider's public endpoint list. <journals> is the folder the summary names (`journals`): under the main checkout,
`tmp/exp2-confirmatory/journals/<the plan_sha256's first 12 characters>/`."""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ac_sim_exp2 as S                                                       # noqa: E402  (binds the production layer)


def main(argv=None, *, isatty=None, read_key=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], allow_abbrev=False)
    ap.add_argument("--blocks", required=True, help="a range (1-100) or a comma list (1,2,5)")
    ap.add_argument("--live", action="store_true")
    args = ap.parse_args(argv)
    plan = S.confirmatory_plan(S.parse_blocks(args.blocks))
    print(f"{len(plan['blocks'])} blocks x {len(plan['cells'])} LLM cells = {plan['llm_runs']} LLM runs; at most "
          f"{plan['calls_per_run']} calls a run")
    for c, row in plan["cells"].items():
        st = row["setting"]
        print(f"  {c} ({row['family']}): {st}, ${plan['per_call_worst_case_usd'][c]:.6f} a call at worst, cap "
              f"{plan['caps'][st]!r} a run")
    print(f"worst case ${plan['total_worst_case_usd']:.2f}; the plan's cap total {plan['plan_total_cap_usd']!r}")
    print(f"draft={plan['draft']}, pending_decisions={plan['pending_decisions']}")
    print(f"shape_sha256 {plan['shape_sha256']}")
    print(f"plan_sha256 {plan['plan_sha256']}")
    if not plan["ready"]:
        print("not ready: " + "; ".join(plan["not_ready"]))
    if not args.live:
        print("dry run: no key read, no call made")
        return 0
    tty = isatty if isatty is not None else (sys.stdin.isatty() and sys.stdout.isatty())
    if not tty:
        raise SystemExit("REFUSED: --live needs a terminal (an operator runs it)")
    if not plan["ready"]:
        raise SystemExit("REFUSED: the plan is not ready")
    with S.confirmatory_scope(plan):
        S.ID.require_confirmatory_exp2(S)             # the whole gate, before the key is read
    key = (read_key or S.spend_read_key)(os.path.join(S.FRAMEWORK_CHECKOUT, ".env"))
    summary = S.confirmatory_run(plan, key)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
