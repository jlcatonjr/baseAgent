# Decisions packet — AgenticCapital integration (final draft for Jim; nothing here is decided)

- **For:** James Caton (Jim, harness), Kevin Vallier (simulation), John Schuler (drafting)
- **Date:** 2026-09-29 · **Plan:** `P0-decisions-packet.plan.md`
- Nothing below is decided. Each row states the decision, the options, who decides, and, separately, a
  recommendation from the integration work where one is useful.

## A. Gates on Experiment 1's paid runs (spec Part B §B1)

| Decision | Options | Who | Recommendation (not a decision) |
|---|---|---|---|
| Approve Parts A–D | approve / request changes | Jim, John | — |
| Model roster and reasoning settings (C2, C3) | Kevin's recommendation (Jim's five + claude-haiku-4.5, reasoning off) / other | Kevin, Jim | — |
| Cap and spending control (C4) | per Part C options | Kevin, Jim | — |
| Parallel runs (D1); dates (D2) | — | Kevin, Jim | — |
| How the Jev backend passes the prompt (B1 item 2) | Kevin's proposal (state = whole prompt, one fixed instruction, criteria = options) / Jim's battery behavior | Jim | P2 implements Kevin's proposal as a profile setting so either can be frozen |
| The exact `jev_instruction` sentence | — | Jim, Kevin | — |
| Red-team round 6 (A13) | — | all | — |

## B. Harness changes and Kevin's pin

| Decision | Options | Who | Recommendation (not a decision) |
|---|---|---|---|
| Re-pin Experiment 1 to `harness-a12-v1`, and when | re-pin before the screen / stay on `7cc1600` (then A12 items 1–6 are unavailable) | Kevin | Re-pin before any screen or paid run. Editing `harness.commit` changes `CODE_ID`; the pre-registration cites the config hash. |
| Add `augment/backends/openrouter.py` and `augment/backends/reply.py` to `HARNESS_FILES` | add / leave | Kevin | Add, so local edits to the backend fail the dirty check |
| Profile key names added by P2 (`reasoning`, `jev_instruction`) | accept / rename | Kevin, Jim | — |
| Adopt Kevin's `run_period` fixes into the harness (A12 item 7: end-of-period settlement, capacity stop, transition check) | adopt (edits a pinned file; needs a coordinated re-pin) / decline | Jim | — |
| Timing of the re-pin relative to pilots and plan freezes | before any pilot or plan freeze / after | Kevin | Before: re-pinning changes `CODE_ID`, so `code_sha` changes and `analyze.py` rejects pilot or plan rows frozen under the old one |
| A receipt whose served provider is unreported (`meta.provider = None`) | refuse at the first such receipt / accept and let the drift check lock to `[None, model]` | Kevin, Jim | Refuse: otherwise a missing first report locks the drift check onto `None`, and a later properly reported receipt halts the model's directory; or, if reports are always missing, the drift check silently checks nothing |
| Marking receipts settled from estimates | Kevin's runner records which source settled each receipt (`meta.cost`, reported tokens × price, or the reservation) / leave as is | Kevin | Record it: when the provider reports no cost, `recorded_usage` today reports estimated dollars as actual spend |

## C. Offers to Kevin (their choice; nothing is done for them)

| Offer | Consequence | Who |
|---|---|---|
| Wire the new information views into Kevin's renderer | changes the pre-registered `prompts.py` and golden prompts | Kevin |
| Point Experiment 1 at the in-repo harness instead of a nested clone | changes their import path and pin procedure | Kevin |
| Use the Codex entry file (`AGENTS.override.md`) | none for the experiment | Kevin |
| Code-hygiene findings on Experiment 1 (advisory; one is a bug in `run_controls.py`) | refactors change `CODE_ID`; best after the paid runs | Kevin |

## D. Research-program decisions

| Decision | Options | Who | Recommendation (not a decision) |
|---|---|---|---|
| Confirm attribution and terms for porting Kevin's strategies into `models/cda/` | confirm / adjust | Kevin | P4 proceeds under Jim's directive with attribution to Kevin's commit `84042e9`; not a merge gate |
| Public timestamp (OSF or arXiv) for priority on the entry/exit design | OSF / arXiv / later | all | Time-sensitive (Struski review §9) |
| Ratify capacity Q with rent c, σ and the price band; attribution fence; four drills | per `HARNESS_ALIGNMENT.md` | all | — |
| Exit rule for entry/exit work | `HARNESS_ALIGNMENT` (rent c; exit at bankroll ≤ 0; spawn at cost σ) / ZI reproduction plan (wealth floor held for N periods) | Jim, Kevin | — |
| Hayek predictions (pre-declared) | — | Kevin, John | — |
| Call-market price pair: `HARNESS_ALIGNMENT.md` §1 says "marginal cleared pair"; Lean `ZITCallAuction` prices on the marginal pair of the untruncated prefix (they differ only when Q < m*) | ratify Lean as the default and amend the §1 wording / ratify the §1 wording and change the code default | Jim, Kevin | Ratify Lean and amend §1: §1 itself asks the harness to match the formal institution exactly, and the theorems cover Lean's rule. `models/cda` defaults to Lean and offers `price_pair="cleared"` |
| Call-market tie-break: `models/cda` breaks equal quotes by population order; Lean by (bankroll, lineage) | accept for now / match Lean | Jim, Kevin | Accept for P4 (the cleared count, price and profit sum are unchanged); match Lean before any entry/exit work, where which trader clears at the margin affects survival |

## E. Answers to Kevin's questions (completed after P3 and P4)

- *Can the Hayek information treatment be an endowment grant without new code?* — No, but almost. The grant is
  one hook call and changes no pinned harness file. It also needs views, a renderer and a trader that reads them
  (`InformedLLMTrader`), because the existing ZI seam's prompt is fixed. Treatments: `none`, `private`,
  `complete:aggregate`, `complete:named`, each arm optionally `+tierb`. See the memo §5.
- *Which complete-information content matches Smith (1982)?* — aggregate curves or named per-trader schedules.
  Unverified (closed access). The code requires an explicit choice. Who decides: Kevin, John, whenever the paper's treatment
  description is available.
- *What would posted-offer and conspiracy stages cost in time?* — posted offer was deferred in this effort;
  estimates to follow.
- *Favorite Smith papers* — for Jim and John.

## F. Addendum: Kevin's answers and the decisions that followed (2026-09-30)

Recorded from Kevin's letters of 2026-09-30: five answers to rows that were open in this packet, plus three items already decided or closed (the cost-source marking, `run_controls.py`, attribution). Nothing above is rewritten.

| Row (above) | Kevin's answer (2026-09-30) | Status |
|---|---|---|
| Timing of the re-pin | Re-pinned to `harness-a12-v1`; all 44,000 control runs rerun, every cell mean identical | closed; the next re-pin follows `harness-a12-v2` (K5) |
| Unreported served provider | A missing report is counted but neither fixes nor changes the recorded value; only a *reported*, different provider or model halts. Jev must always report both | Kevin's rule, accepted by Jim (K6-D2) |
| Marking receipts settled from estimates | Every receipt records its cost source; the ledger reports estimated dollars separately | closed |
| `run_controls.py` bug (offer §C) | Fixed: the regression step runs only when the previous summary is present | closed |
| Attribution for `models/cda` (§D) | Confirmed: commit `84042e9` | closed |
| A12 item 7 (`run_period` fixes) | Deferring is fine | deferred by Jim (K6-D1) |
| Jev instruction sentence | Proposed: "Choose the option that maximizes your own earnings this period, given the rules above." | adopted (K6-D6) |
| Hayek (Smith 1982 content) | Kevin will find out what the complete-information subjects saw | open, owned by Kevin |

Kevin's second letter: red-team round 8 is held, and Kevin asked who should own the production layer. Jim chose
to take it over, then converge it with the harness (K9). The decisions that followed (R1–R20: the strict
parameter standard, the roster, the policy exceptions and the seed rule) are **provisional, for Kevin to
approve or edit**. They are recorded in `kevin-2026-09-30/K6-decisions-2026-09-30.md` and summarized for Kevin
in `memo-to-kevin-2026-09-30-early.md`.
