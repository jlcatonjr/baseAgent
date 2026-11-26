# E2-13: concurrent runs for the planning pilot and the confirmatory runner (design, draft 1)

**Status:** a design for review, 24 November 2026, baseagent-3c (Experiment 2 lane).

**Why.** The PI asks to amend X19 (decisions.csv X19, X27; his emails of 21 and 24 November) so that:
- a block's cells run at the same time;
- more than one block is in flight;
- a refused call waits before its retry.

The operator approved the design on 24 November.

**The arithmetic.** The PI's X22 pilot measured 8.6 seconds a call at medium, so a 3,000-call run at the worst case takes
about 7 hours. Run in sequence, a block of four cells at medium takes about 36 hours, a 10-block pilot about 15 days,
and 100 blocks about 150 days.

**Rests on:** `dev/main` after #481, #484, #486 and #488, and on the Experiment 2 driver as merged.

## 1. What can and can't run at the same time

- **Within a market, calls stay in order.** Each trader's turn depends on what the market did before it.
- **Runs are independent.** Each run has its own model, seed, journal, client and ledger key. The production layer
  already runs Experiment 1's runs in a thread pool (`llm_runner.Coordinator.run`, `workers`). Luna's Experiment 1
  confirmatory runs used 16 workers. A sealed backend's call identity is a context variable, so concurrent threads
  never see each other's identity (`openrouter.py:123`).
- **So the unit of concurrency is the run,** meaning one arm of one block, run in a thread. One process still holds one
  bound simulation (`baseagent.production.bind`).

## 2. The scheduler

- **New arguments** for `pilot_run` and `confirmatory_run`, with matching command-line options:
  - `workers`: runs at the same time;
  - `blocks_in_flight`: blocks open at once.
- **The default is `workers=1, blocks_in_flight=1`,** which is today's sequential behaviour, byte for byte.
- **Configuration bounds:** the configuration's `llm.concurrency` gives upper bounds, `max_workers` and
  `max_blocks_in_flight`. They're hashed into the plan's shape, so an approval bounds them. The values actually used are
  recorded in every run's `run_info` and in the summary, not in the plan's hash, so the pilot can try several.
- **Order:**
  - Blocks open in plan order.
  - When a block opens, its schedule is written first (X19), unchanged.
  - Its arms join the queue in their scheduled order.
  - A free worker takes the next queued arm.
  - When every arm of a block has finished, the block closes: the X20 control-versus-twin checks run, and the next
    block opens.
- **Rule arms and controls** call no model and take seconds, so they share the same workers.
- **Resume** (a run stopped by the provider, X17) stays per run. The worker that ran the arm resumes it, at most
  `retries` times. The gate's cap still prevents a resume after a cap hit.

## 3. What has to change for threads (from reading the code)

- **The gate's current run.** `_CellGate._run` is set in `before_request` and read by `reasoning_check()`, which takes
  no arguments. With threads, one thread could read another's run and apply the wrong cell's reasoning verdict. It
  becomes thread-local. The decider calls both in the same thread, for the same call (`decider.py:135-147`).
- **The permit.** `spend.Permit` is one counter, shared by every client of a run. Thread A could arm it and thread B
  consume it. It becomes thread-local: a reservation arms the calling thread's permit, and that same thread's transport
  consumes it, because the decider reserves and then asks synchronously. The confirmatory ledger keys every reservation
  by its run, as now.
- **The ledger.** `RunLedger` takes an exclusive `flock` on its own open file description on every reserve and settle,
  so threads contend correctly. A process-wide `threading.Lock` is added as well, for platforms where `flock` is
  per-process.
- **Stops.**
  - A breach, a served-provider halt, a settlement halt or a cap hit sets the gate's `halted` (or `capped`), which all
    threads share. Every other thread's next `before_request` refuses, so all runs in flight stop.
  - Only the breached run's journal gets the halt record (X26). The other runs' journals stay incomplete.
  - Per X17, in the PI's words, "a truncation loses only the blocks in flight". Those blocks are incomplete. A later
    invocation runs only blocks whose folders don't exist, so the blocks in flight are abandoned, reported apart, and
    not rerun.
- **The scope globals.** `PILOT_SCOPE` and `CONFIRMATORY_SCOPE` are set once by the entry point, before the pool
  starts, and are read-only while it runs.

## 4. The pause before a retry (rate limits)

- **Today**, the decider retries a failed attempt at once, up to `1 + infra_retries` times (`decider.py:132`).
- **The change:** a backoff before each retry of a `rate-limited` or transport-error attempt. It's exponential with
  jitter (base, cap and factor from the configuration's `llm.retry_backoff`) and honours a `Retry-After` the backend
  reports.
- **It's opt-in.** The decider reads `llm.retry_backoff` from the bound configuration, Experiment 1's configurations
  don't have it, and Experiment 1's behaviour is unchanged (tested).
- **Spend:** every attempt is still reserved first; the wait comes before the reservation of the next attempt.

## 5. X19 and the analysis

- **Unchanged:**
  - a block is one seed in every arm;
  - the schedule is random and written before the block's first run;
  - blocks open in order.
- **Changed:** cells of the same block, and of the next blocks in flight, overlap in time. `run_info.position` keeps
  the scheduled position. Each run also records its wall-clock start and end (the journal already has `wall` on every
  record), and drift is modelled on start time rather than position (E-LLM-04). The registration states the overlap.
- **Rate limits and concurrency.** If the provider throttles some cells more than others, that is a time-varying
  confound. The pilot reports retries, 429s and latency per cell and per concurrency level, and the counts (E2-6)
  record the concurrency they assume.

## 6. The pilot as a measurement of concurrency

*Superseded (25 Nov 2026): the level is found by the separate throughput probe of X27 as built to X32 (`experiments/exp2/throughput_probe.py`, #514): 20-minute holds of whole blocks, a retest once, any resume unclean; "clean" as X27 defines it. The text below is the earlier proposal.*

- **The PI's request:** the pilot shows how many runs at a time the provider takes without errors.
- **The proposal:** run the pilot's blocks in stages at increasing `workers` (for example 8, 16, 24, then 32 or 48,
  up to `max_workers`).
- **Reporting:** for each stage, 429s, transport errors, retries and the median and 95th-percentile latency per call.
- **The confirmatory runs** use the highest level with no rate-limit errors, recorded at the freeze for counts (E2-6).

## 7. Spend and safety

- **Unchanged:** the money bounds.
  - The confirmatory runner keeps its per-run caps and the plan total.
  - The pilot keeps its item ledger and approved cap under the $380 ceiling (X25, amended by the operator on 25 Nov 2026; $350 from 24 Nov).
- **The pilot's worst case is unchanged by concurrency.** Concurrency changes when the spend happens, not how much.
- **Cloudflare's abuse protection and the credit hold** (from the PI's reading of OpenRouter's limits page) are
  external. The pilot's stages find the level the provider takes, and the backoff handles 429s.

## 8. Tests (with mutation checks)

- **Determinism:** with scripted backends, a block run with `workers=8, blocks_in_flight=2` gives the same per-run
  results (events, efficiencies) as the sequential run.
- **Thread safety:** under concurrent runs of different settings,
  - each call's reasoning verdict is its own cell's;
  - each transport consumes only its own thread's permit;
  - the ledger's committed totals equal the sum of the settled amounts.
- **A stop:** a breach in one thread stops every run in flight, and only the breached journal has a halt record.
- **The backoff:**
  - it waits, with a fake clock, before a retry of a rate-limited attempt;
  - it doesn't wait when `retry_backoff` is absent (the Experiment 1 configuration);
  - the reservation precedes each attempt.
- **Bounds:** `workers` above `llm.concurrency.max_workers` is refused.

## 9. Open for the reviews and the PI

- **The X19 amendment's wording,** for the PI, using section 5 above.
- **Defaults** for `max_workers` (proposed: 48) and `max_blocks_in_flight` (proposed: 4).
- **The backoff constants** (proposed: base 2 seconds, factor 2, cap 120 seconds, jitter of plus or minus 25%).

## 10. Draft 2: the reviews and the PI's rule (24 November 2026)

Where this section and §1–9 differ, this section holds.

**Sources:**
- `@security`'s design review: CONDITIONAL PASS, conditions S1–S10.
- `@security`'s review of the drain: conditions D1–D9.
- `@abm-methodology-expert`: B1, M1–M4, m1–m3, and its review of the PI's rule.
- The PI's email of 24 November, afternoon: X19 amended, X26, X27.
- The operator's choices: X27 and X28.

**The stop rule** (X19 as amended; X26):
- **Confirmatory runs.** A reasoning breach stops only its own run. That run's journal gets the halt record, and it is
  never resumed. The gate then enters **draining**: no new block opens, the blocks in flight finish with every call
  checked, and the runner then halts until the PI rules.
- **Full stop.** Any of these stops every run in flight:
  - a breach in a second run before that halt (D3);
  - a breach in the planning pilot, where any breach is a full stop (D4);
  - a provider change;
  - a cost above its reservation;
  - the cap;
  - the drain's deadline (D5).

  *(Superseded by §11 and `STOPPING_RULES['x19']`.)* A block is in flight from the writing of its schedule until all its runs finish. A block in flight at a full stop
  counts for no family.
- **The gate's state** is `running`, `draining` or `halted`. It sits with the set of breached runs, under one lock
  (D1). Opening a block checks the state under that same lock (D2).
- **Reasons.** The first reason is kept for each run, and the summary reports every breach and the final cause (D7,
  S3). A block holding a breached run leaves that cell's family only (X26; this replaces D8's "never complete").
- **Breaches** are counted for each cell over every run, including runs in abandoned blocks.

**Threads:**
- **The settlement halt** is per run and thread-local, and its halt record goes into that run's own journal (S1).
- **The pilot gate** refuses every call once it is capped (S2).
- **The scheduler and the resume loop** check `halted` and `capped` before each resume, each queued arm and each block.
  A peer's `Halted` is recorded as stopped by a peer (S3).
- **The permit** is thread-local and bound to the reservation's id and run key, and it is disarmed after each attempt
  (S4). Reservation ids are random (S9).
- **`reasoning_check`** fails closed when the current run is unset (S5).
- **The pool** joins inside the scope's `with` block, before the summary is written (S6).

**Backoff (S7).**
- Opt-in, through `llm.retry_backoff`; Experiment 1's configurations don't have it.
- A `Retry-After` is honoured up to the cap, and malformed values are ignored.
- Attempts stay at `1 + infra_retries`.
- There is never a backoff after a breach or a served-provider halt, and `halted` is checked after each wait.

**Hashes (S8).** The shape hash covers `llm.concurrency` (`max_workers`, `max_blocks_in_flight`, the drain deadline)
and `llm.retry_backoff`. The confirmatory runs' exact `workers` and `blocks_in_flight` are configuration values fixed at
the freeze, so they are hashed too. The pilot takes them from its command line, within the bounds.

**Completeness (B(a), the PI's reading).** Each family's contrasts use that family's complete blocks. Comparisons
across families use the blocks complete in both. Losses are reported by cell and by cause (M1, M2).

**The level (X27).**
- A separate throughput probe finds the highest clean level: no run stopped by a provider error, and under 1% of
  attempts retried.
- The pilot and the confirmatory runs use that level. It may be lowered, never raised, before the counts are set.
- The probe's plan is separate work, and it needs the PI's D26.

**Tests (S10, D9, m1, m2):**
- **Determinism:** the results, the schedules and the set of complete blocks are the same sequentially and
  concurrently.
- **Thread safety:** the verdict, the permit and the ledger totals.
- **The drain:** a breach drains; a second breach is a full stop; a breach in the pilot is a full stop; a cap hit
  during a drain is a full stop.
- **Races and resumes:** a block opening at the moment of a breach; a breached run's resume refused while its peers
  finish.
- **Backoff:** tested with a fake clock, and absent in Experiment 1's configuration.
- **Bounds:** values above them are refused.
- **The X20 checks** still close a block whose arms all finished, even after a halt.
- All of them are mutation-checked.

## 11. Final wording and the drain's limit (24 November 2026, evening)

The PI made the X19 wording final with two changes (`email-2026-11-24-x19-final-wording.md`):

- A block is in flight "until none of its runs is running or waiting". A failed or breached run counts as done.
  `run_blocks` already counts a block down when a run's task returns, whatever the outcome.
- The full stops listed in the wording now include a drain reaching its time limit, and in the planning pilot, any
  breach.

The wording is hashed in `STOPPING_RULES['x19']`.

**The drain's limit.** The PI asked that the limit be long enough for the open blocks to finish at the worst case. So
`confirmatory_plan` is not ready unless `llm.concurrency.drain_deadline_hours` covers `worst_case_drain_hours`. That is
the LLM runs of `blocks_in_flight` blocks at the operator's per-setting `seconds_per_call_bound`, divided among the
`workers`, and never less than the longest single run. The operator sets the bounds at the freeze, from the throughput
probe (X28).

## 12. The PI's conformance review (24 November 2026, night)

The PI had dev/main at 464d757c read against X19's final wording. All seven findings were confirmed in the code and are
fixed on `fix/exp2-x19-conformance-2026-11-24`. @security gave a CONDITIONAL PASS, and its conditions 1-3 are met. The
@abm-methodology-expert review found two blockers and two should-fixes, all now fixed.

| # | Finding | Now |
|---|---------|-----|
| 1 | The drain's worst case was max(longest, total/W) | total/W + longest: the run that ends last starts by (total - p)/W. Eight equal runs on three workers need 3 lengths, and the bound gives 3.67 |
| 2 | The limit was checked only when a run asked for its next call | Also checked as each run ends, and by the scheduler, which wakes at the limit. It is a full stop only while a run of an open block is running or waiting, so a drain whose runs all ended in time is not one |
| 3 | Pilot: a cost above its reservation stopped nothing; the estimate took abandoned blocks; there was no restart check | The settlement halt is a full stop, as in the confirmatory runs. The estimate uses every closed block of the plan over all invocations, and the abandoned runs are reported apart, with the variance shown both with and without them. A restart needs `resume_after_stop` in the X15 approval. The summary is written in a `finally` |
| 4 | No count by cell; the summary was overwritten; a breach found at a resume was not counted | `halts_by_cell` and `runs_by_cell` (X26's numerator and denominator) are read from every journal. Every summary is appended to `summaries.jsonl`. A breach found at a resume goes through the same state rule |
| 5 | Whether a block was in flight at a stop was judged when its last result was processed | Each run's end is recorded in its own worker, under the gate's lock |
| 6 | Nothing computed the blocks complete in both families | `comparison_blocks`: for each pair of families, the blocks complete in both |
| 7 | A test assert had a precedence error | Parenthesised |

New tests cover each finding and the three gaps the PI named. There are 32 mutants (§8, MUTATION-E2-13.md).

**Departure for the PI to rule on.** A fault (an exception that is not a stop, such as a code error or a control
mismatch) is a full stop, and the block it happened in is abandoned even when the faulty run was the block's last. X19
does not list a fault among the full stops, so this goes beyond its letter. It is kept because it fails closed: a
block that held a fault is not counted. If the PI prefers the letter, that block would close and count for every
family the faulty run doesn't touch.

**Open for the counts (X15).** The registered contrasts are within-block, so the planning pilot's power should come
from the variance of the paired differences, not from each cell's variance (@abm-methodology-expert). Both are
computable from the summary, and the choice belongs in the counts plan.
