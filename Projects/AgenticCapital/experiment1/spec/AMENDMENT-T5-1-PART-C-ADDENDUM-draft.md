# Experiment 1: amendment T5-1, Part C addendum: the cost of the redo on baseAgent 0.2 (v0.2.3) (DRAFT)

*Draft, 2026-10-13. Not approved and not in force. Prepared for Kevin Vallier and John Schuler under decision D35, as
a companion to `spec/AMENDMENT-T5-1-0.2.0-draft.md` (Section 5, item 3; decision T5-1-b, D31). It adds call counts
to Part C (`spec/EXPERIMENT_1_SPEC_PARTS_B_C_D.md`, draft v0.14) for the work that T5-1-b requires again. Kevin sets
the dollar allocation. This addendum gave no new prices; revised 2026-10-18 with Kevin's answers of 13 October
(items 1, 2a and 7), it adds the roster's new model, Gemma 4 31B, with the endpoint and the prices Kevin gave, and the
allocations Kevin set (Section 5). Every input is taken from the protocol, the configuration
or the code on branch `feat/t5-1-prep`. No result record, pilot, screen, journal, spending record or `.env` was read,
and no paid or model call was made.*

## 1. What is being costed

Decision T5-1-b (amendment, Section 5, item 3): under the 0.2 identity every model needs four things before its
confirmatory runs:
* a new cohort;
* new reliability screens at both temperatures (core and temperature zero);
* a new planning pilot;
* a newly approved plan.

The reason is that a passed screen counts only under the current `code_sha`. A plan is approved only if its
`simulation_code` is current and its pilot validates against it (`llm_runner.approve_plan`, lines 1616 to 1701 of
`baseagent/production/llm_runner.py`).

Per model, this addendum costs this package (the "T5-1-b package"):

| Item | Entry point | Model calls? |
|---|---|---|
| New cohort | `Coordinator.new_cohort` (Part B, B2 item 5) | none |
| Screen, core (temperature 1) | `run_screen_for_model(..., condition='core')` (`llm_runner.py:1515`) | yes |
| Screen, temperature 0 (chat models only) | `run_screen_for_model(..., condition='t0')` | yes |
| Planning pilot | `run_pilot` (`llm_runner.py:1584`) | yes |
| Plan frozen and approved | `planner.plan_model`, `llm_runner.approve_plan` | none |

The rest of a model's Part C campaign does not change in size. That is the reversed-menu and finer-grid diagnostics,
the temperature-zero robustness cells, the confirmatory runs and the optional extensions (Part C, C1, lines 284 to
296). They now run on 0.2, but they make the same number of calls; they are not repeated by T5-1-b. The reversed-menu
diagnostic takes its states from *this cohort's* LS-B pilot journals (Part B, B2 item 6, line 185), so it can only
run after the new pilot. It was always going to run after a pilot, and its 150 calls are already in Part C.

**Relation to Part C's existing per-model core.** Part C, C1 already includes one screen pair and one pilot per model
(lines 286 to 292, 296). For a model that was screened, or screened and piloted, under 0.1, the T5-1-b package is
**additional** to Part C. Those 0.1 calls are spent and stay with the 0.1 record (D21; amendment Section 1, line 26).
A model that is new to the roster (Gemma 4 31B, in gemma's place; llama's place is left empty for now) needs this
package in any case, as part of its Part C core. This addendum does not say which 0.1 work was carried out, because the exposure
rule keeps the 0.1 pilot and screen records closed to it. Part A, v3.5, line 241, records "the screens of 2, 5 and 6
October; no pilot or confirmatory run" as of 8 October, and the amendment (line 26) refers to a 0.1 pilot record.
The approvers know which applies.

## 2. Inputs, each with its source

| # | Input | Value | Source |
|---|---|---|---|
| I1 | Screen prompts per condition | 240 | `config/experiment1_v16.json` `screen.prompts` (line 389); Part B, B2 item 1 (line 126) |
| I2 | Screen conditions | core and t0 for a chat model; the decisions-only model is screened once | v16 `screen.conditions` (line 396); Part B, B2 item 1 (lines 144 to 150) |
| I3 | Infrastructure retries | 2, so at most 1 + 2 = 3 attempts per prompt or opportunity in one pass | v16 `llm.infra_retries` (line 277); `sim/screen02.py:94,106` (passes it to `call_record.ask`); `baseagent/production/calllog.py:116` (`for _ in range(1 + retries)`); `baseagent/production/decider.py:126` (the same loop for a market opportunity) |
| I4 | Screen restart | a stopped screen resumes, and asks only the prompts with no reply | `sim/screen02.py:13-14,94-109`; v16 `screen.restart` |
| I5 | Pilot | 10 runs in each of the 5 core cells (LS-B, LT-B, LL-B, LS-A, LS-U): 50 runs | v16 `seed_blocks.pilot.runs` (line 501) and `core_cells` (line 478); Part B, B2 item 2 (line 151) |
| I6 | Opportunities per run, at most | 3,000 = 30 traders x 20 turns x 5 periods | Part C, C1 (line 273); v16 `quote_turns_per_period` 20 (line 121), `periods_per_run` 5 (line 123), 15 buyer values and 15 seller costs per world (lines 6 to 120); `docs/specs/cda-v15.spec.md` §5 (one opportunity per active trader per turn) |
| I7 | Per-trader budget | 100 successful calls per trader per run = 20 turns x 5 periods; so at most 30 x 100 = 3,000 successes per run | v16 `llm.trader_budget_paid` (line 291); amendment Section 5, item 5 (T5-1-c, D28, D31); `llm_runner.run_trader_budget` (`llm_runner.py:287`) |
| I8 | Expected pilot calls (successes) | 78,799 per model, from ZI-C's opportunities per run (1,583 symmetric, 2,221 steep, 908 lopsided) | Part C, C1 (lines 274, 287) |
| I9 | Retry allowance | 5%: "a declared guess that the pilot's call accounting replaces" | Part C, C1 (lines 279 to 281); `spec/build_parts_bcd.py:34` (`RETRY = 0.05`) |
| I10 | Per-run attempt cap used by the plan, diagnostics, robustness cells and extensions | 3,600 ("3,000 opportunities and a fifth more for retries") | `analysis/planner.py:237`; `llm_runner.py:1223` and its uses at lines 1753, 1883 and 1923 |
| I11 | Pilot's default per-run cap | **none**: `run_pilot(..., max_calls_per_run=None)` passes no cap unless the operator gives one | `llm_runner.py:1584`, and `run_task` (lines 1031 to 1036) |
| I12 | Call ceiling | optional per model directory. If it is set, every run must have a cap, and screen calls count against the ceiling one attempt at a time | `llm_runner.py:881-895` (`admit`), lines 760 to 762; Part A, line 589; Part C, C4 item 1 (lines 358 to 361) |
| I13 | Input tokens | screen 0.2 million per 240 prompts; pilot 44.4 million per 78,799 calls; Tier B prompt 517 tokens, Tier A 463, unconstrained 768 (at 4 characters per token, and possibly up to a third higher) | Part C, C1 (lines 276 to 279, 286 to 287) |
| I14 | Output tokens | at most 8 per chat call; none billed for the decisions-only model, which is priced at two copies of the prompt | Part C, C2 (lines 300 to 306); v16 `llm.sampling_standard` (`max_tokens 8`) |
| I15 | Prices | per million input / output tokens: gpt-4o-mini 0.150 / 0.600; gemini-2.5-flash-lite 0.100 / 0.400; jev-1.13 0.042 / 0.000 | Part C, C2 table (lines 309 to 316). Part C also says that prices "are checked again before any purchase" (line 12) |
| I16 | Reservation per request | input tokens = UTF-8 bytes x copies + overhead (chat: 1 copy, 64; decisions-only: 2 copies, 128), plus the maximum output tokens (chat 8, decisions-only 0), at the recipe's rates | Part C, C4 item 1 (lines 343 to 346); `llm_runner.py:342-344` (`_cost_of`), line 2298 |

## 3. Per-model call counts for the T5-1-b package

Notation: S = 240 prompts per screen (I1); r = 2 retries (I3); P = 50 pilot runs (I5); O = 3,000 opportunities per
run (I6); a = 0.05 (I9).

### 3.1 Expected (Part C's central guess)

| Item | Chat model | Decisions-only model |
|---|---|---|
| Screen, core | 240 | 240 |
| Screen, t0 | 240 | none |
| Pilot | 78,799 | 78,799 |
| **Sum** | **79,279** | **79,039** |
| **With Part C's 5% allowance** (x 1.05) | **83,243** (83,242.95) | **82,991** (82,990.95) |

The 5% allowance is Part C's own convention (I9). The screens are counted at one call per prompt, as Part C counts
them (line 286).

### 3.2 Upper bounds

Three bounds apply, from tightest to loosest.

**(U1) Successful calls: the protocol ceiling.** Each screen gets at most S successes, one per prompt. Each pilot run
gets at most O successes, and under v16 the per-trader budget enforces that bound in code (I7: 30 x 100).

* Chat: 2 x 240 + 50 x 3,000 = 480 + 150,000 = **150,480** successes.
* Decisions-only: 240 + 150,000 = **150,240** successes.
* With Part C's 5% allowance (as Part C states its own ceiling, line 296): **158,004** (chat) and **157,752**
  (decisions-only).

**(U2) Attempts, a hard bound, if the pilot is run with the 3,600 cap and each screen completes in one pass.** A
screen prompt gets at most 1 + r = 3 attempts in a pass (I3). Each pilot run's lifetime attempts are capped at 3,600
when the operator passes `max_calls_per_run=3600` to `run_pilot`. That is the same cap that every other market phase
uses (I10).

* Chat: 2 x (240 x 3) + 50 x 3,600 = 1,440 + 180,000 = **181,440** attempts.
* Decisions-only: 720 + 180,000 = **180,720** attempts.

**(U3) Attempts, with no operator cap.** The code gives no finite bound here:
* **The pilot.** `run_pilot` sets no per-run cap by default (I11). Each pass allows at most 3 attempts per
  opportunity (3 x 3,000 = 9,000 per run). But an infrastructure halt is resumed by re-driving the run, and each
  resumption allows up to 3 more attempts at the interrupted opportunity (`decider.py:111-126`).
* **The screens.** A restart re-asks every unanswered prompt, with up to 3 attempts each (I4).

So the attempt count is bounded only by a call ceiling (I12), the dollar allocation (Part C, C4), the 5% reporting
rule (Part B, B2 item 1, lines 133 to 135; item 2, line 154), or the operator's choice to stop. **Recommendation:** run
the 0.2 pilot with `max_calls_per_run=3600` and set a call ceiling. Then U2 is a hard bound in code, not a convention.

### 3.3 Input tokens (for the dollar formulas)

* **Expected.** For a chat model: 1.05 x (0.2 + 0.2 + 44.4) = 1.05 x 44.8 = **47.04 million**. For the
  decisions-only model, per copy: 1.05 x 44.6 = 46.83 million. Billed at two copies (I14), that is **93.66 million**.
* **At U1 (approximate).** The pilot at 3,000 opportunities per run comes to 10 x 3,000 x (3 x 517 + 463 + 768) =
  30,000 x 2,782 = 83.46 million.

  This is approximate in two ways. Part C states 517 only as "a typical Tier B prompt", and its build script prices
  each world's Tier B prompt separately (`spec/build_parts_bcd.py`, `cell_volume`). The exact figure needs the
  recorded control streams, which this addendum did not open.

  Chat: 83.46 + 0.4 = **83.86 million**. Decisions-only, per copy: 83.66 million; at two copies, 167.32 million.

## 4. Totals as a function of the roster

Let N_c be the number of chat models and N_d the number of decisions-only models (0 or 1: jev-1.13). N = N_c + N_d.

| Bound | Formula | v15's shape (N_c = 4, N_d = 1, N = 5) |
|---|---|---|
| Expected, with the 5% allowance | 83,243 N_c + 82,991 N_d | 415,963 |
| U1, successes | 150,480 N_c + 150,240 N_d | 752,160 |
| U1 with the 5% allowance | 158,004 N_c + 157,752 N_d | 789,768 |
| U2, attempts (pilot cap 3,600, single-pass screens) | 181,440 N_c + 180,720 N_d | 906,480 |
| U3 | no finite bound without a ceiling (Section 3.2) | none |

With jev-1.13 kept, the total is about **83,243 N - 252** calls expected, and at most **181,440 N - 720** attempts
under U2. The column "v15's shape" only illustrates the formulas. The roster (Kevin, 13 October; amendment Section 1;
D36): llama-3.3-70b-instruct is left out for now, and Gemma 4 31B takes gemma's place, so with jev-1.13 kept N_c = 3
(gpt-4o-mini, gemini-2.5-flash-lite, Gemma 4 31B) and N_d = 1. It goes into v16 before the approval artifact.

## 5. How the counts plug into Part C's dollar method

**Part C's estimate.** Part C prices a phase as calls x (input tokens per call x input price + output tokens per
call x output price). Input tokens are at 4 characters per token. Output is 8 tokens per chat call, as an upper bound.
The decisions-only model is priced at two copies of the prompt and no output (C2, lines 300 to 306). For the T5-1-b
package, with p_in and p_out in dollars per million tokens:

* chat, expected: 1.05 x (44.8 p_in + 0.634 p_out), where 0.634 = 79,279 x 8 / 10^6;
* chat, at U1 (approximate): 1.05 x (83.86 p_in + 1.204 p_out), where 1.204 = 150,480 x 8 / 10^6;
* decisions-only, expected: 1.05 x 2 x 44.6 p_in = 93.66 p_in; at U1 (approximate): 1.05 x 167.32 p_in.

**At Part C's own stated prices (I15),** for the models whose roster place is not in question. The method is checked
against Part C: the same formula gives gpt-4o-mini's Part C core at ZI-C's spread as about $96 (C2, line 313).

| Model | Expected, with the 5% allowance | At U1, with the 5% allowance (approximate) |
|---|---|---|
| gpt-4o-mini | 1.05 x (44.8 x 0.150 + 0.634 x 0.600) = $7.46 | 1.05 x (83.86 x 0.150 + 1.204 x 0.600) = $13.97 |
| gemini-2.5-flash-lite | 1.05 x (44.8 x 0.100 + 0.634 x 0.400) = $4.97 | 1.05 x (83.86 x 0.100 + 1.204 x 0.400) = $9.31 |
| jev-1.13 | 93.66 x 0.042 = $3.93 | 1.05 x 167.32 x 0.042 = $7.38 |
| Gemma 4 31B (`google/gemma-4-31b-it`, `crusoe/bf16`), at Kevin's prices of 13 October (Crusoe's: 0.14 / 0.40 per million input / output tokens); endpoint snapshot in baseAgent since v0.2.2 (commit `00375bbd`), and in the pinned v0.2.3 (commit `3b4306df`) | 1.05 x (44.8 x 0.14 + 0.634 x 0.40) = $6.85 | 1.05 x (83.86 x 0.14 + 1.204 x 0.40) = $12.83 |
| llama-3.3-70b-instruct's place | left out for now (Kevin, 13 October): no model, no cost | none |

**The allocations (Kevin, 13 October, item 2a).** Part C's existing allocations, by its rule: gpt-4o-mini $250,
gemini-2.5-flash-lite $200, jev-1.13 $100; and Gemma 4 31B, by the same rule at Crusoe's prices ($0.14 and $0.40 per
million tokens), $250. Kevin will top up the account once the amendment is approved. Gemma 4 31B's endpoint snapshot is
in baseAgent since v0.2.2 (commit `00375bbd`), and in the pinned v0.2.3 (commit `3b4306df`); its price is checked against that snapshot, as every price is checked again before any
purchase (Part C, line 12).

**The allocation basis (Kevin, 19 October; consolidated report item 2e: C).** In Kevin's words: "The basis is the 5%
rule. Each model's allocation must cover its plan's expected cost with failed attempts charged at their full
reservation at the 5% failure share (the expected cost times 1.15), plus the reservations in flight (one per worker).
The allocations in the Part C addendum already do so by a wide margin. At each plan freeze, Kevin's Claude checks the
plan against this basis; if a plan exceeds it, that one allocation is raised then, with Kevin's approval and a
recorded reason. Kevin has topped up the account: the balance is $1,426.40, above the sum of the allocations
($800)."

**The spending control's reservation (I16).** The allocation is enforced against reservations, not against Part C's
estimate:
* Before each request, the coordinator reserves ((bytes x copies + overhead) x p_in + max output tokens x p_out) /
  10^6.
* Most receipts settle at the provider's reported cost or tokens.
* Three kinds of attempt keep their full reservation in the ledger: a request with no receipt, an error that the
  mediation layer did not deny, and a receipt with an unreported priced component (`llm_runner.py:369-384`).

The worst-case ledger charge for the package is therefore the sum of reservations over U2's attempts.

For ASCII prompt text, bytes equal characters, so a chat pilot attempt reserves about 4 x 563 + 64 = 2,318 input
tokens and 8 output tokens. Here 563 = 44.4 million / 78,799 (I13), and the ASCII assumption was not checked here.
That is about four times Part C's token estimate on input. An allocation sized to Part C's estimate alone can
therefore be refused while attempts are failing, before the estimate is reached.

The allocation must also cover the reservations in flight. That is one request per worker, since calls within a run
are sequential: 4 workers per model, and 2 for llama-3.3-70b while it remained on the roster (Part D, D1, line 407).

## 6. What this addendum could not find, or leaves open

1. **The roster.** Set by Kevin on 13 October (amendment Section 1): llama's place left empty for now, and Gemma 4
   31B (`google/gemma-4-31b-it`, `crusoe/bf16`) in gemma's place. Its price and allocation are in Section 5, at
   Kevin's prices; its endpoint snapshot is in baseAgent since v0.2.2 (commit `00375bbd`) and in the pinned v0.2.3 (commit
   `3b4306df`), and Part C does not yet list it.
2. **No configured per-run cap for the pilot.** v16 has no `max_calls_per_run` key; the 3,600 cap is a code constant
   (I10). `run_pilot` defaults to no cap (I11). The bound U2 holds only if the operator passes the cap. To be decided
   with the execution configuration (Part B, B1 item 5).
3. **No call-ceiling value.** Neither v16 nor Parts B and C give a per-model call ceiling. Part C, C4 says "if set"
   (line 360). Without one, U3 applies.
4. **The 0.2 cohorts and the 0.1 ledger.** A model directory's ledger covers every record in it, earlier cohorts
   included, and a new cohort's records stay in the ledger (v16 `llm.cohorts`; Part C, C4 item 1, lines 358 to 360).
   If the 0.2 cohorts open in the 0.1 model directories, the 0.1 calls and dollars count against the same call ceiling
   and allocation. If they open in new directories, they do not. Neither the amendment nor the configuration says
   which. The answer changes how much allocation is left, not the call counts above.
5. **What 0.1 work was spent.** This is not read here (exposure rule). Section 1 explains how the answer changes
   whether the package is additional to Part C.
6. **Exact token counts.** The screen panel's mean prompt size (Part C rounds it to 0.2 million per 240 prompts) and
   the per-world Tier B sizes need the recorded streams (`results/events_v11`, `results/events_v8`). These were not
   opened, so the U1 token figures are approximate.
7. **The retry rate.** The 5% allowance is Part C's declared guess (I9). The 0.1 screens' failure rates are quoted in
   Part B (line 139: AkashML 18 of 258, 7.0%) and Part D (lines 394 to 395: Parasail 1 of 481; AkashML 1.2% at
   temperature 0). Those figures are from endpoints that are leaving or under review. No rate is assumed for a new
   endpoint. **Capacity caution for Gemma 4 31B at `crusoe/bf16`** (Kevin, 13 and 18 October; call accounting only):
   in Kevin's exploratory screen of 13 October, run outside the harness at one call at a time, Crusoe refused 176
   attempts. Capacity for the main runs is an open question, to be measured in the pilot under the 5% rule.
8. **A stale sentence in Part A.** Part A, line 582, says "Paid runs set no per-trader budget". Under v16 they do
   (100; T5-1-c). The sentence should be amended with T5-1. It does not change any count here, because the budget
   only confirms the 3,000-success bound.
9. **Part C's price basis.** C2's text says that the prices are from the snapshots at `harness-a12-v3` (line 300).
   Part C's head note says `harness-a12-v5` (lines 7 to 9). The two sentences disagree. The prices used in Section 5
   are the C2 table's as stated, to be checked again before purchase in any case.
