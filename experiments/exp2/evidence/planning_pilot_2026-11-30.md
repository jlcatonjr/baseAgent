# Experiment 2: the planning pilot (X15), its bounds, counts and X23 calendar (30 November 2026)

Plan `e118adf8208d0466b8b60596a6418fe05b876e6fb58bcfd337ecac187db7a9cb`, at dev/main `6036e5b1` (the EP5 freeze),
blocks 1–10 in two sets of five (X29), 24 workers and 1 block in flight per set (D5-16). Approval
`Projects/AgenticCapital/experiment2/approvals/X15-planning-pilot.json` (main, #552); @security rows
2026-11-29T13:28:00Z and 14:10:00Z. Run by the operator from a terminal, 29 Nov 18:02 to 30 Nov 17:48 EST.

This note reports variances, times and counts only. It reports no mean and no mean difference: the pilot's effect
estimates play no part in the counts or the X23 cut (registration §2, D4-07).

## Outcome of the run

- **Status:** all ten blocks closed; every family complete on all ten (`complete`), so the pilot's loss share is 0
  in every family and the allowance takes its 5% floor. No breach, no stop, no halt, no abandoned run, cap not
  reached.
- **Spend:** $23.82 settled (124,298 reservations, each settled), against the $360 cap and the $327.27 worst case:
  about $2.38 a block.
- **Provider errors:** 71 `backend-unavailable` attempts (24 reasoning-off, 47 medium) in about 124,000 calls
  (0.06%), each retried and answered; most in blocks 9–10 on the afternoon of 30 November. The level held clean
  (under 1% of attempts retried).
- **An infrastructure event: the Mac slept.** On battery, it entered low-power sleep at 03:19:43 EST on 30 Nov (1%
  charge) and woke at 06:41:11 when plugged in (`pmset -g log`). Six medium calls (blocks 5 and 6) were in flight;
  each failed on wake (`backend-unavailable`, latency about 12,170 s by the wall clock) and was retried and answered.
  Blocks 5 and 6 took about 7 hours instead of about 3. Not an operator pause and not a network change by the
  operator; recorded here for the drift analysis's spirit (a split block). The calls in flight across the window are
  excluded from the bounds below, and the window is subtracted from run times. **Lesson for the confirmatory runs:
  mains power and no system sleep (`caffeinate`), checked by the launcher.**

## The per-call bound (D5-17)

Seconds per successful call, from the decision's first request to its successful receipt (retries and waits
included; the probe's definition), over every period of all ten blocks, the six sleep-spanning calls excluded:

| setting | n | p99.9 | maximum | frozen (probe, provisional) | set (D5-17) |
|---|---|---|---|---|---|
| none | 74,416 | 14.362 s | 80.1 s | 15.031 s | **15.031 s** |
| medium | 49,805 | 36.352 s | 94.7 s | 35.829 s | **36.352 s** |

The maxima are a 60-second client timeout followed by a retry. Applied to all 3,000 calls of a run, they put a single
reasoning-off run at about 67 hours, so the 48-hour drain would fail at every number of blocks in flight (133 h at 3,
97.5 h at 1). The operator set the bound at the larger of the probe's value and the pilot's p99.9 (D5-17), a departure
from "the worst observed" that the PI may overrule. With it the worst-case drain at 48 workers and 3 blocks is
**45.4 h**, within 48 h, so B stays 3. (Superseded by the PI's 96 h with 12 blocks: see "Amended after the PI's
answers" below.)

## The counts (X15; registration §9)

`experiments/exp2/planning_counts.py` (pure Python; its chi-square and t routines are tested against reference values,
`tests/test_exp2_planning_counts.py`). The plain ZI-C and ZI-U efficiencies on the pilot's seeds were recomputed
offline at `6036e5b1` (no model call) and are in `planning_pilot_2026-11-30.rule_arms.json`; the pilot's seeds were
checked against `block_seed(b, 'pilot')`. k = 10 for every contrast; σ_U = 1.4695·s (s the pilot's SD).

| contrast | family | α | SD of paired differences | σ_U | required n |
|---|---|---|---|---|---|
| LC-0 vs ZI-C | primary | 1.25% | 0.0280 | 0.0411 | 25 |
| LU-0 vs ZI-U | primary | 1.25% | 0.0729 | 0.1071 | 146 |
| LC-R vs LC-0 | primary | 1.25% | 0.0207 | 0.0305 | 15 |
| **LU-R vs LU-0** | primary | 1.25% | 0.0778 | 0.1144 | **166** |
| LC-0-M vs ZI-C | secondary | 1.25% | 0.0400 | 0.0588 | 46 |
| LU-0-M vs ZI-U | secondary | 1.25% | 0.0427 | 0.0628 | 52 |
| LC-R-M vs LC-0-M | secondary | 1.25% | 0.0700 | 0.1029 | 135 |
| LU-R-M vs LU-0-M | secondary | 1.25% | 0.0482 | 0.0709 | 66 |

Families: primary n_f 166 → ⌈166/0.95⌉ = 175 blocks; secondary n_f 135 → 143. **Count: 175 blocks** (the larger;
D4-04). Plain ZI-U's efficiency was the same on all ten seeds (SD 0), as the CRN probe found.

## The X23 calendar and cut (registration §2; level fixed before the pilot, D5-15)

Simulated confirmatory schedule at 48 workers and 3 blocks in flight, blocks in plan order, each block's runs queued
in its recorded schedule order, each LLM run's time drawn from that cell's ten pilot runs (awake time), 500
repetitions: **median 11.7 days, 90th percentile 11.9 days**, under the four-week limit. **All four medium cells stay**
(had the pair been dropped, the count would still be 175, set by the primary family).

Awake run hours per cell (median / maximum): reasoning-off 0.2–0.5 / up to 3.8; medium LC-0-M 3.26 / 5.52, LC-R-M
3.66 / 5.78, LU-0-M 2.98 / 5.19, LU-R-M 3.12 / 5.41.

## Cost of the confirmatory runs (planning figure)

At the pilot's $2.38 a block, 175 blocks cost about **$417**. The plan's total of per-run caps is $6,790 (8 cells at
$1.10 and 4 at $7.50, per block); the ledger reserves each call's worst case before it is sent.

## Amended after the PI's answers (D5-18, 30 November 2026)

- **The level:** the PI's ruling of 29 November 2026 stands: a drain limit of **96 hours** with **12 blocks in
  flight** (48 workers). The 48-hour limit and 3 blocks used above are superseded. With the D5-17 bounds the
  worst-case drain at 48/12 is **88.4 h**, within 96.
- **The X23 calendar at the runs' level (48/12):** median **3.6 days**, 90th percentile 3.7 (same method, same
  draws, 175 blocks). All four medium cells stay.
- **Accepted by the PI:** D5-17 (the bound) and the count of **175 blocks**. The spending is approved separately, on
  the final plan, its hash and its cap.
- The configuration carries these values from the counts PR (EP8): `drain_deadline_hours` 96,
  `confirmatory.blocks_in_flight` 12, the bounds, and `draft` false.

## Pending

Answered by the PI (D5-18, above). Next: the counts PR (`draft: false`), the final registration, v1.3.0, and the D26
for the confirmatory runs.

Reproduce: `python3 -I experiments/exp2/planning_counts.py tmp/exp2-planning-pilot/journals/e118adf8208d
experiments/exp2/evidence/planning_pilot_2026-11-30.rule_arms.json --sleep 2026-11-30T03:19:43 2026-11-30T06:41:11`
(from the operator's main checkout, which holds the journals). It prints the counts, the per-call bounds (D5-17, the
sleep-spanning calls excluded), the worst-case drain and the X23 calendar at the level given by `--workers` and
`--blocks-in-flight` (default 48 and 12, the PI's level; `--blocks-in-flight 3` gives the 11.7 days above).
