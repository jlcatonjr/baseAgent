# Red-team round 3: adjudication

*2026-09-28. Two independent GPT-6 Pro reviews of spec Part A v2.1 and the v5 simulation (below, review 1 is the
first Kevin pasted, review 2 the second), plus review 1's probe bundle (`round3_review_probes.zip`, read as data; its
checks were reproduced with our own code rather than run). Both reached the same verdict: the market, the capacity
stop, ordinary failure handling and replay now work, but the design is not ready for paid runs, because the analysis
promised a 5% familywise guarantee that its boundary rule and calibration did not establish, it mishandled the
low-activity outcomes the simulation preserves, a malformed reply could still crash the adapter, and the recovery
record was not durable. Every finding below was checked against the code or recomputed before it was accepted. No em
dashes.*

## Verified directly

Code claims were reproduced on the v5 code (`sim/archive/ac_sim_v5.py`, `analysis/archive/analysis_v5.py`) with
Jim's real harness. Statistics were recomputed independently.

| Claim | Check | Result |
|---|---|---|
| Under the strict reading of the three-way rule, a true difference exactly at the margin gives 0.625% false equivalence plus 0.3125% false "materially higher" (both reviews) | Exact normal calculation | Confirmed: 0.9375% in total, against a claimed 0.625% |
| The v2.1 calibration held the comparator sample fixed, so it was conservative and not a repeated-sampling check (both reviews) | The reviewers' formula at n = 240, m = 500 | Confirmed: about 0.119% where 0.625% is nominal |
| A rare failure mode can go unseen: efficiency 0.95 with probability 0.97 and 0 otherwise gives all-clean samples of 60 in 16.08% of draws, and v2.1 then declared equivalence (review 1; review 2 gives 0.975 and 21.89%) | Recomputed; ran `three_way` on the clean sample | Confirmed |
| Sixty undefined prices raise an error; 59 undefined and one defined value give "equivalent"; an empty control set gives "outperforms all"; identical constant samples give "outperforms all" through a 1e-16 difference; two constant C7 samples give "equivalent" with a zero-width interval (both reviews) | Ran the v2.1 functions | Confirmed, all five |
| A 5,000-digit reply crashes the parser before anything is recorded (both reviews) | Read the parser and the adapter; checked our Python | Confirmed in the code: `int()` on an unbounded digit token, parsing outside the adapter's exception handling. Our Mac's Python 3.9.6 predates the 4,300-digit limit (added in 3.11 and in security releases of older lines), so the crash cannot happen here; it can on the Python a paid run may use |
| Invocation totals are wrong after replay (601 recorded, 600 replayed) and after resumption (1,203 calls, 1,200 reported) (both reviews) | Reran both scripted cases | Confirmed exactly |
| A tampered checkpoint is accepted (review 1) | Resumed with a changed opportunity id | Confirmed: the interrupted-prompt check only ran when the id matched |
| The grid-feasible residual pairs highest value with lowest cost and rejects feasible rosters: 10 instead of 11 for buyers 40, 33 and sellers 30, 32; 605 instead of 606 on the full lopsided schedule (both reviews) | Recomputed; exhaustive matching | Confirmed; the supplied test expected the wrong value |
| C6's attainment size is not 80% power: at a 2% all-or-nothing loss rate, n = 113 passes with probability 60.60% (both reviews) | Binomial calculation | Confirmed |
| `cell_label('materially higher', 'unresolved')` returns an unqualified "adds" (both reviews) | Ran it | Confirmed |
| The runner exports summaries even when a sampled replay, record or rerun hash disagrees (both reviews) | Read the runner | Confirmed |
| The screen cutoff: one-sided 95% Clopper-Pearson bounds 4.874% for 6 of 240 and 5.408% for 7 (review 2) | Recomputed | Confirmed |
| The single-interval alternative raises the normal planning coefficient from 14.283 to 16.128 (review 2) | Recomputed | Confirmed |

## Dispositions

| # | Finding (source) | Disposition | What changed |
|---|---|---|---|
| 1 | The three-way rule's boundary belongs to no category, so the claimed per-contrast error bound fails at a margin (review 1 Blocking 1; review 2 B1) | Accepted, with review 1's fix | The boundary now belongs to the material categories: equivalent means \|D\| < margin, materially higher D >= margin, materially lower D <= -margin (C5: adds materially D <= -5). With intervals of nominal coverage, every wrong classification then needs a one-sided bound to fail, at most 0.625% per contrast. Review 2's alternative (one 99.375% interval for everything) is equally valid but costs about 13% more runs for the equivalence claims; the calibration below checks both margins |
| 2 | The stated reason for not using Holm is wrong (both) | Accepted | The Holm argument is withdrawn. Bonferroni is kept because it is transparent: a fixed level for each of the eight contrasts |
| 3 | The calibration held the comparator fixed and counted only false equivalence (both) | Accepted | `analysis/calibration.py` draws both samples afresh in every replication from populations whose gap is fixed beforehand, uses the production functions, and counts every false claim. Scenarios: both margins, larger spreads, runs without trades, rare failures, C6, C7, C8 (results below) |
| 4 | Bootstrap-t is not a finite-sample guarantee; rare failure modes can go unseen (both) | Accepted | The spec now calls the intervals approximate and states the limitation with numbers. A distribution-free guarantee at a 0.02 margin would need about 7,211 runs per cell, which is not affordable |
| 5 | Degenerate samples become point intervals (both) | Accepted | Samples with fewer than two distinct values, or with more than 1% of bootstrap resamples of zero spread, use distribution-free Chernoff-Hoeffding bounds on the outcome's known range. Two constant C7 cells are now unresolved; an all-failure cell is materially lower |
| 6 | Undefined or single observations crash or certify (both) | Accepted | Fewer than two defined observations on either side: unassessable. The price contrasts C2, C4 and C5 are assessed only if at least 80% of a cell's runs trade |
| 7 | C8 succeeds vacuously on an empty control set and on a floating-point tie (both) | Accepted | C8 requires exactly the five declared informed controls, each with at least two defined values; means are centred before differencing; differences below 1e-9 are ties |
| 8 | A long numeric reply can crash the parser outside the adapter (both) | Accepted | `classify_reply` never raises (a digit token too long to convert is out of range), and the raw reply is written to the journal before it is parsed. Tested on this Python and with the 3.11 limit emulated |
| 9 | Model-call totals are wrong after replay and resumption (both) | Accepted | `model_calls` is derived from the record (every failed attempt plus the call that returned), so an original, replayed and resumed run agree; `calls_this_session` counts calls made by the current process. Tested: 601 and 601; 1,203 |
| 10 | The checkpoint is not validated (review 1) | Accepted | The first opportunity after the committed prefix must equal the interrupted one in every field (opportunity, period, turn, slot, trader, book, trades so far, learning state, prompt hash) before anything is asked. Tested for seven tampered fields, each refused with no model call |
| 11 | Recovery is not durable: the interrupted attempts live only in memory (both) | Accepted | Every LLM run writes a journal: each emitted event, a request record before each model call and a receipt after it, each synced to disk. A resume reads the journal: a reply already received is applied without asking again; a request with no receipt is recorded as an attempt of unknown outcome and asked again once; a torn last line is ignored. Tested by cutting a journal after a receipt and after a request |
| 12 | The model's identity and settings are not bound to the record (both) | Accepted | An LLM arm now needs a frozen profile (provider, slug, temperature, maximum tokens, and any other settings); it is in the start event and hashed with the stream; the client must carry the same profile or the run refuses to start or resume |
| 13 | The decisions-only model's distribution and draw cannot be recorded (review 1) | Accepted | Reply metadata (tokens, latency, a returned distribution and the draw) is recorded whenever the backend supplies it; the harness's mediation layer needs a channel for it (A12) |
| 14 | Budgets reset on resumption (both) | Accepted | An optional per-run cap on model calls is enforced from the record, so a resumed run cannot get a fresh allowance; per-trader budgets in the mediated client are charged with the calls already made |
| 15 | The grid-feasible residual is wrong (both) | Accepted | For each number of further trades, the highest values and lowest costs are paired in increasing order to test feasibility (review 1's repair). The test now expects 11, checks 606 on the lopsided schedule, and agrees with exhaustive matching on 1,956 random rosters. All controls rerun: every other cell mean unchanged; the residual changed in 8 cells |
| 16 | C6's combined claim assumes ZI-U's true rates exceed 10%, and its sizes are not power (both) | Accepted | "Disciplined" now needs both LLM upper bounds below min(10%, ZI-U's lower bound), which needs no premise. C6's sizes are labelled attainment sizes, with the worst-case power beside them |
| 17 | An unresolved companion outcome is labelled as if not worse (both) | Accepted | Labels are qualified: "adds on efficiency; price unresolved". An unqualified "adds" needs the other outcome equivalent or also improved; mirrored for "subtracts" |
| 18 | The sizes are normal approximations, not the procedure's power, and there is no model-level driver (both) | Accepted | `analysis/planner.py` sizes each contrast against the actual procedure by simulation (both samples drawn afresh); `analysis/analyze.py` runs a whole model's analysis and refuses to start unless the plan is respected: one model profile, pilot runs excluded, seeds inside the declared block, no more runs than planned, every comparator present, the frozen analysis code |
| 19 | The runner exports despite replay or hash mismatches (both) | Accepted | Any replay, record or rerun mismatch now stops the runner before any summary is written |
| 20 | The code identity omits harness dependencies (both) | Accepted | Every harness file the simulation imports is hashed into the start event; the checkout must be the declared commit with those files unmodified, or the simulation refuses to run; the Python version is recorded |
| 21 | The crossing trader's immediate booking is not an event (review 1) | Accepted | The trade record names the trader booked at once (`booked_now`) |
| 22 | Building a model replaces a module global (both) | Accepted | Construction is serialized by a lock |
| 23 | The screen and diagnostic drivers are paper-only (both) | Accepted | `sim/screen.py` draws the 240 prompts with the declared seed (verified: 30 per combination, no shortfall) and runs the screen; `sim/diagnostics.py` selects the reversed-menu states, reports a stratum as unavailable below 10 states, and computes both diagnostics; `sim/llm_runner.py` is the paid-run writer. All tested with scripted backends |
| 24 | The evaluation block is no longer a clean holdout (review 1) | Accepted | The confirmatory comparator is a fresh block, 300001 to 301000, generated only after the analysis code is frozen |
| 25 | "Within two percentage points of the maximum gains" misreads (both) | Accepted | Now "within 0.02 of ZI-C's efficiency, where efficiency is a fraction of maximum gains" |
| 26 | C7 is signed but labelled as if it described Tier A (review 1) | Accepted | Reported as "Tier B minus Tier A" |
| 27 | The runner drops the wealth vector (review 2) | Accepted | Saved for every run |
| 28 | The calibration script used a different bootstrap than the analysis (review 2) | Accepted | The calibration now calls the production functions |
| 29 | Tier B should say a standing quote can be replaced (review 2) | Accepted | "...if a seller accepts it before it is replaced, cleared or expires" |
| 30 | The finer-grid rule is point-estimate agreement (review 2) | Accepted | Said so |
| 31 | The price-equivalence margin cannot detect improvement where ZI-C is already accurate (review 1) | Accepted | Stated: C2 and C4 test conformity or deterioration; the lopsided world is the price-improvement test |
| 32 | Affordability needs a persistent whole-study budget; the protocol allows up to 3,000 decisions per run (both) | Noted for Part C | The per-run cap exists; the study-wide budget belongs to Part C |

## Found in our own recalibration

- **C8 was slightly liberal at its boundary.** With the LLM population equal to GD's, the level-0.625% version of
  the all-controls rule claimed superiority in 1.05% of 2,000 replications (about two Monte Carlo standard errors
  above 0.625%), GD's efficiency being left-skewed and bounded near 1. C8 now requires the lower end of the 99.375%
  interval (one-sided 0.3125%) against every control: 0.55% false claims, with 99% power against a true lead of
  0.01 over GD. Being stricter than the intersection-union test needs is conservative.
- **A floating-point boundary.** One calibration scenario set a population gap to exactly the margin, and rounding
  left it a hair inside; the truth check now treats a gap within 1e-9 of a boundary as on it, and the scenario was
  rerun (C4: 0.73% at 60 runs, 0.57% at 120 runs false claims).

Nothing was rejected. One fix departs from a reviewer's suggestion: finding 1 uses review 1's boundary convention
rather than review 2's single interval, for the reason given there.

## What the recalibration shows

- **Boundary and stress scenarios** (both margins, larger spreads, runs without trades, C5 at 0 and just above -5, C6 at the tolerance and against itself, C7, C8): the largest false-claim rate over 34 scenario sizes is 0.80% (C1 symmetric efficiency, gap +0.02, 240 runs), against 0.625% per contrast; Monte Carlo error is about 0.2 points.
- **C1 rare failures: 3% of runs at zero efficiency**: false claims 16.4% at 60 runs, 2.2% at 120 runs, 0.1% at 240 runs. This is the rare-failure limitation the spec now states.
- **C1 rare failures: 5% of runs at zero efficiency**: false claims 5.5% at 60 runs, 0.1% at 120 runs, 0.0% at 240 runs. This is the rare-failure limitation the spec now states.
