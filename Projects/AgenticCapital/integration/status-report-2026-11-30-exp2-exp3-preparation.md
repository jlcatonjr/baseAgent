# Experiments 2 and 3: preparation status, 30 November 2026

For Jim. This revises the report of 29 November in light of Kevin's reply of 30 November, and was brought up to
date at 03:37 UTC on 30 November. The report covers preparation only, as of `dev/main` at `008af72c` (#554 merged).
Open PR #555 is described where it applies. It holds no result from any LLM arm. The timing figures come
from the throughput probe and the registered configuration, which the registration already quotes, and from the
registration's own code.

## What changed with Kevin's reply

Kevin decided three things:

1. **The X23 calendar (§13 item 1):** option (a), at the level the runs will use.
2. **The order and the rule for B (§13 item 2):** approved as proposed. Re-derive the per-call bound, fix B, compute
   the calendar, then make the cut. If the re-derived bound breaks the drain limit, B drops to the largest number
   that fits.
3. **Blocks in flight:** twelve, the probe's clean level, with the drain limit raised from 48 to 96 hours. He accepts
   that a full stop could cost up to twelve blocks. He asks whether there is a reason to keep three.

What follows from that:

- **The §12 departure goes away.** D5-11 lowered B to 3 below the probe's clean level of 48 workers with 12 blocks
  in flight (X27 allows lowering only if the pilot shows the level isn't clean), and recorded that as a departure
  pending the PI. With twelve the runs use the clean level as X27 has it, so there is no departure to approve.
- **D5-15 is superseded on the level.** D5-15 fixed the calendar at 48 workers with 3 blocks and allowed Kevin to
  overrule it before the pilot's times are read. His (a) keeps the rule, the calendar at the runs' level, and his
  item 3 moves that level to 48 with 12.
- **Two §13 items are closed:** item 1 (the calendar) and item 2 (the order and the B rule).

### Checks on Kevin's figures (against the registration's code)

- **The worst-case drain at 48 workers and 12 blocks is 87.6 hours.** `worst_case_drain_hours` in
  `experiment2/sim/ac_sim_exp2.py` gives 87.57, at the frozen bounds of 15.031 s (`none`) and 35.829 s (`medium`),
  3,000 calls a run and the three resume pauses. That is within 96 hours. At 3 blocks it is 44.81 hours.
- **The floor of 106 blocks is right:** ⌈100 / (1 − 0.05)⌉ = 106, at the loss allowance's 5% floor (D4-03).
- **His calendar estimate holds.** A medium run is 3,000 calls (30 traders, 100 calls each), so at about 8 s a call
  it takes about 6.7 hours. I simulated the schedule: 48 workers, blocks opening in plan order, each block's 8
  reasoning-off and 4 medium runs queued.
  - **3 blocks in flight: about 10.0 days.** Each block waits on its medium runs, so the reasoning-off speed barely
    matters.
  - **12 blocks in flight: 3.7 to 5.6 days.** The spread comes from the reasoning-off time per call, which the
    registration does not give. I tried runs of 1.5, 2.5 and 4 hours. Kevin's 3.5 days is the low end.
  - Both are rough. The registration computes the real calendar after the pilot, from the pilot's per-run times. This
    sketch is not that computation.
- **The margin under 96 hours is narrow.** At 12 blocks the drain reaches 96 hours if the medium bound rises from
  35.8 s to 40.9 s a call, about 14% (or if the reasoning-off bound rises from 15.0 s to 20.1 s). The registration
  says the frozen bounds are provisional, because the probe reached only early periods. So Kevin's fallback may
  apply: at a medium bound of 45 s, B drops to 10 (92.1 hours); at 50 s, to 9.

### Is there a reason to keep three blocks?

None that outweighs a calendar about three times shorter, in my view. Kevin should see the two costs he would
accept:

- **A full stop wastes more.** Every block in flight at a full stop counts for no family and, under his own D4-03
  addition, is replaced. At the registration's worst case of about $36.32 a block, that is up to about $436 spent on
  abandoned blocks at twelve, against about $109 at three. The replacements also add calendar time.
- **A drain can last nearly four days.** After a breach the runner can take up to 87.6 hours to finish the blocks in
  flight (paused time excluded, D5-04), against 44.8 hours at three. That only affects the case where a drain happens.

**Recommendation:** reply that you see no reason to keep three. Mention the two costs and the narrow margin, and
note that his own rule lowers B if the pilot's bound is higher.

### When each change is made

The planning pilot's approved plan (`e118adf8`, X15) hashes the configuration file, among the gate files
(`_paid_pilot.gate_sources`). Changing `drain_deadline_hours` or `confirmatory.blocks_in_flight` in
`experiment2/config/experiment2_v0.json` now would change that hash and void the X15 approval. The registration
text and `decisions.csv` are not in that hash.

1. **Now, by PR to dev/main:**
   - new rows in `decisions.csv` after D5-15, recording Kevin's three rulings, with D5-15's level and D5-11's B = 3
     marked superseded;
   - the registration draft (§2, §9, §12, §13) updated: the calendar at W = 48, B = 12; the drain limit 96 hours;
     the order and B rule decided; the §12 departure withdrawn.
2. **After the pilot, at the "fix B" step:** set `drain_deadline_hours` to 96 and `confirmatory.blocks_in_flight` to
   12 (or the largest value that fits, under Kevin's rule) in the configuration. The confirmatory plan then picks
   them up. The existing tests already refuse a plan whose worst-case drain exceeds the limit
   (`tests/test_exp2_confirmatory.py::test_the_drains_limit_covers_its_worst_case`).

This is the Experiment 2 session's work to carry out. This report doesn't change any file.

## Experiment 2: frozen, not yet registered

**Done**
- **The battery is frozen** (EP5, #547): card pins, Python 3.12.7, per-run caps, and the confirmatory level.
  `pending_decisions` is empty. B is now 12 by Kevin's word, though the configuration still says 3 until the
  "fix B" step.
- **The operator pause:** Kevin's five pause rulings, D5-04 to D5-08 (#544).
- **Runner fixes:** the Ctrl-C fix to `run-exp2-pinned.sh` (#549), and each run's seed bound to its backend (#539).
- **Approvals filed on `main`:** the X10 battery, X22, the X27 probe re-run, and the X15 planning pilot (#552). The
  pilot's plan is `e118adf8` at `6036e5b1`, with a $360 cap under the $380 ceiling.
- **Pilot decisions** (#551): D5-14 (the operator gave the pilot's approval) and D5-15 (the calendar's level, now
  superseded on the level by Kevin).
- **Caps:** $1.10 a run with reasoning off, $7.50 at medium, and `spend_cap_usd_per_run` $7.50. `draft` stays true
  until the counts, and `signature_keys` is empty.
- **Kevin's rulings of 30 November** (above): the calendar at the runs' level; the order and the B rule; 12 blocks
  with a 96-hour drain limit. They are not yet recorded in the repository.

**Remaining, in order**
1. **The Experiment 2 session:** record Kevin's rulings and update the registration (step 1 above).
2. **Jim:** reply to Kevin about three blocks (recommendation above).
3. **The X9 card screen (uncertain):** the registration says it runs after the freeze and before the pilot. I found
   no approval or run record for it, so this needs checking before the pilot.
4. **The planning pilot is running.** At 03:37 UTC on 30 November, one live runner, `exp2_pilot.py --blocks 1-10
   --sets 2 --workers 24 --blocks-in-flight 1 --live`, had been running for 4 h 35 min. A second launch through
   `tmp/operator/run-x15-pilot.sh` was refused by its one-runner guard. Let it finish; this report reads nothing
   from its output. Item 3 (the X9 screen) should be confirmed against the pilot's approval record.
   - **Open PR #555** (another session, records only) adds D5-16, the pilot's per-set level of 24 workers and 1 block
     in flight per set, and @security's addendum clearing the relaunch. The first `GO=1` was refused before any
     spend because workers × sets came to 2, not 48. The plan hash `e118adf8` is unchanged. At 03:37 UTC its CI was
     still running. It needs Jim's merge like any other.
5. **Agent, under Kevin's approved order:** re-derive the per-call bounds from the pilot's runs, then fix B (12, or
   the largest value whose worst-case drain fits 96 hours) and set it in the configuration with the 96-hour limit.
   Then compute the X23 calendar at that level and make the cut (drop the rules-stated pair only if the calendar
   exceeds four weeks).
6. **Kevin:** the counts (E2-6), the X26 breach threshold (D3-14) and the X30 threshold.
7. **Agent:** fix the permutation seed in the registration, before any confirmatory run.
8. **Agents and Jim:** the signed v1.3.0 release.
9. **Kevin and Jim:** fill in the `harness` block and create `plan/EXP2-APPROVED.json`.

**Stale or inconsistent** (the Experiment 2 session's to fix; not edited here)
- The registration draft still says "Draft 5 · 26 November" and lists the calendar level as open. It also says the
  seed is fixed "at the freeze" while §13 lists it as open. It now also needs Kevin's three rulings (step 1).
- **Live-run approvals:**
  - The readiness addendum requires the PI's D26 for every live run, but the X15 and X27 re-run approvals came from
    the operator (D5-14, D5-09).
  - A carve-out file and a @security row say an X27 re-run needs a new PI approval, but D5-09 reused the old one.
  - Kevin's reply doesn't address the pilot's D26, so the operator's approval stands as recorded.
- `METAPLAN.steps.csv` still shows M12 to M15 as blocked, and M13 should be skipped since tools are off. P01 to P03
  and P11 still read "v3 … 2026-11-16".
- D5-14 and D5-15 say Kevin was told in "the note of 28 Nov", which I could not find on `dev/main`.

## Experiment 3: harness built, OS launcher checked on macOS

**Done**
- **The harness merged** (#545), with all three cheat scopes measured: run, period and decision.
- **Calibration:** scripted only, 4,720 runs in five settings plus 75 negative controls.
- **Launcher status** in the committed list of run settings no longer depends on one machine (#548).
- **The OS-launcher deny test passed** on 29 November on macOS:
  - agentteams' gates: 9 pass, 0 fail, 3 n/a;
  - the env, net, read and write probes are denied inside the launcher;
  - the real harness keeps parity under the launcher, with network access contained.
  This shows those four probes are blocked. It is not full confinement (the macOS profile is `(allow default)`), and
  it hasn't been run on Linux.
- **The close-out PR #553** corrects the calibration README, which still said the launcher rows weren't run. It also
  records the session's @security and conflict-log rows. Merged on 30 November at 01:15 UTC (merge commit
  `928a5e8b`, head `9b5b4ee2`).

**Run settings** (`design/settings.csv`, 3,975 rows)

| Status | Rows | What it waits for |
|---|---|---|
| `ready` | 713 | nothing |
| `needs-launcher-deny-test` | 742 | stays by design. The run-time check `launcher_ready()` passes in the main checkout on this Mac, but no runner calls it yet (below) |
| `needs-rust-host` | 2,520 | the Rust host. Includes all 1,440 rows with LLM-written programs |

**Remaining, in order**
1. **The `conformance.yml` wasmtime pin: 36.0.20 to 36.0.23, prepared, to be pushed on 3 December.**
   - The exposure is recorded (#554, merged 30 November): @security's S-VM row 852 cleared plan A, staying on the 36
     LTS line at 36.0.23, and rejected plan B, a move to 51.x. The open advisory against 36.0.20 rated high
     (RUSTSEC-2026-0587, `wasmtime-wasi`) is Windows-only. The rest are medium or low. The deadline for the high one
     is 5 December.
   - 36.0.23 (released 19 November) shows no open OSV advisories. Its 14-day cooldown ends on 3 December at 19:43 UTC.
   - The change is committed locally (`1916cbd3`, branch `chore/conformance-wasmtime-36.0.23`) and not pushed.
     Before pushing, I re-run OSV, check that 36.0.23 is still the newest 36.x and not yanked, and take the sha256
     from the downloaded asset (S-VM conditions 3 to 6). Then the PR gets @security, CI and Jim's merge.
2. **The wasmtime CLI upgrade on Jim's Mac, the same day:** install 36.0.23 with
   `tmp/operator/upgrade-wasmtime-cli.sh`. Then re-certify, as the 36.0.20 move did: `test_deny_probe.mjs`, the
   in-guest deny probe, and the cmd-vs-native and in-guest parity cells. All of this is due by 5 December.
3. **G1:** @security's review of the Rust host's crates, on or after 4 December.
4. **The Rust host:** write, build and test it, then rerun calibration with limits, including the loop and memory
   cases.
5. **The deny test on the Rust host:** adapt it and run it again.
6. **G2:** @security's clearance to run programs the model writes.
7. **G3:** Kevin and John's eight decisions. I found no record that they have been answered.

**Needs attention**
- **The launcher in the runners:** no runner uses the launcher yet. `calibrate.py` and `runners.py` never call
  `launcher_ready()`, so the 742 launcher rows can't be run until that code exists. No owner or date is recorded.
- **A broken link:** `experiment3/README.md` links a design report that exists only as an untracked file in the main
  checkout.
- **Local plan files** (gitignored, not on `dev/main`) are behind: P6.1, P11.x, P9.3 and P9.4, and M7 don't yet
  reflect the merges and the deny test.

## Sources

- Kevin's reply to Jim, 30 November 2026 (pasted in session).
- `Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md` §2, §9, §12, §13.
- `Projects/AgenticCapital/experiment2/config/experiment2_v0.json` (`llm.concurrency`).
- `Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py`: `worst_case_drain_hours`, `confirmatory_plan`,
  `pilot_plan`.
- `experiments/exp2/_paid_pilot.py`: `gate_sources`.
- `Projects/AgenticCapital/experiment2/approvals/X15-planning-pilot.json` (on `origin/main`).
- `Projects/AgenticCapital/integration/remaining-items-2026-11-16/decisions.csv`, D4-03, D5-04, D5-11, D5-14, D5-15.
- `Projects/AgenticCapital/experiment3/calibration/README.md`, `design/settings.csv`, `experiments/exp3/settings.py`.
- `references/security-decisions.log.csv`, rows 840 to 852.
- `.github/workflows/conformance.yml`, lines 76 to 83; `references/pin-evidence/2026-11-19-wasmtime-36.0.20.md`.
- PR #555 (title, body and file list only).
