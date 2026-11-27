#!/usr/bin/env python3
"""The planning pilot's command line (X15): `python Projects/AgenticCapital/experiment2/sim/exp2_pilot.py --blocks 1-5
[--live]` (each cell at its own setting, from the configuration: E2-5). A sibling of the driver so that the driver is imported once, as `ac_sim_exp2`, and never run
as `__main__` (one simulation per process). The gate lives in the driver and in `identity.require_pilot_exp2`; this
module only orders the steps, through the shared sequence of the X22 and X10 runners (`_paid_pilot.dry_run_or_live`):
the dry run prints the plan, its worst case and its sha256 and reads no key; `--live` refuses without a terminal, then
runs the gate, and only then reads `.env`.

The operator's pause (E2-15), from a second terminal while the live run goes on: `/bin/bash -p
scripts/operator/exp2-pause.sh <journals>` holds the run and returns once no call is in flight ("quiescent: safe to
change networks"); `/bin/bash -p scripts/operator/exp2-resume.sh <journals>` lifts it after one unauthenticated check of
the provider's public endpoint list. <journals> is the folder the summary names (`journals`): under the main checkout,
`tmp/exp2-planning-pilot/journals/<the plan_sha256's first 12 characters>/`."""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ac_sim_exp2 as S                                                       # noqa: E402  (binds the production layer)


def main(argv=None, *, isatty=None, read_key=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--blocks", required=True, help="a range (1-10) or a comma list (1,2,5)")
    ap.add_argument("--periods", type=int, default=None)
    ap.add_argument("--workers", type=int, default=1, help="runs at a time (E2-13; at most llm.concurrency.max_workers)")
    ap.add_argument("--blocks-in-flight", type=int, default=1, help="blocks open at once, per set (at most max_blocks_in_flight)")
    ap.add_argument("--sets", type=int, default=1,
                    help="parallel sets of blocks, each with its own gate (X29; hashed into the plan); --workers and "
                         "--blocks-in-flight are per set")
    ap.add_argument("--live", action="store_true")
    args = ap.parse_args(argv)
    S.check_concurrency(args.workers, args.blocks_in_flight)
    S.check_concurrency(args.workers * args.sets, args.blocks_in_flight * args.sets)
    plan = S.pilot_plan(S.parse_blocks(args.blocks), args.periods, sets=args.sets)
    settings = sorted(set(plan["cell_settings"].values()))
    print(f"{len(plan['blocks'])} blocks x {len(plan['cells'])} LLM cells = {plan['llm_runs']} LLM runs at settings "
          f"{settings}; at most {plan['calls_per_run']} calls a run")
    for c in plan["cells"]:
        print(f"  {c}: {plan['cell_settings'][c]}, ${plan['per_call_worst_case_usd'][c]:.6f} a call at worst")
    print(f"worst case ${plan['total_worst_case_usd']:.2f} (the cap must cover it; ceiling "
          f"${S.PILOT_CAP_CEILING_USD:.2f}); with every retry and resume ${plan['worst_case_with_retries_usd']:.2f}")
    print(f"sets={plan['sets']} {plan['set_blocks']}; resume pauses {plan['resume_pauses_s']} s")
    print(f"draft={plan['draft']}, pending_decisions={plan['pending_decisions']}")
    controls = S._pilot_controls()

    def check(p):
        with S.pilot_scope(p, args.periods):
            return S.ID.require_pilot_exp2(S)["approval"]

    def run(p, _approval, key, transport=None):
        return S.pilot_run(p, key, workers=args.workers, blocks_in_flight=args.blocks_in_flight)
    return controls.dry_run_or_live(plan, cap=S.PILOT_CAP_CEILING_USD, live=args.live, check_approval=check,
                                    run_live=run, env_path=os.path.join(S.FRAMEWORK_CHECKOUT, ".env"), isatty=isatty,
                                    read_key=read_key)


if __name__ == "__main__":
    raise SystemExit(main())
