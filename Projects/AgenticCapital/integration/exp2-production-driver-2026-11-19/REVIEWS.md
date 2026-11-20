# Experiment 2 production driver (P03): reviews, 19 November 2026

The record of the reviews `@security`'s ruling `p03-exp2-interposition` asks for (condition 6). The plan is
`../remaining-items-2026-11-16/P03-exp2-production-driver.md`; its execution plan is copied as `PLAN.md` beside this
file.

| Reviewer | Scope | Findings | What was done |
|---|---|---|---|
| `@security` (ruling) | interposition (a), (b) or (c) | (b) chosen; (a) widens the endowment; (c) loses halts | the decide-slot seam, conditions 1–6 |
| `@agent-computation-expert` | mapping `ac_sim02` onto the script path | for_run silently gives client custody to an unknown CUSTODY; config lacks keys the production layer reads; the context must raise on a mismatch; never continue a halted run | for_run branch; config keys; ReplayMismatch on context mismatch; a Run runs once |
| `@code-hygiene` (the re-audit of `SCRIPT_ENTRY` / `check_entry`) | SCRIPT_ENTRY still covers the branch, but the seam is read from `endowment` and `cap`, which it did not guard; docstrings; dead code; the offline controls sit in the production package | `SCRIPT_ENTRY` now also guards `cap` and `endowment`; `decide.py` and `script_custody.py` docstrings corrected; `replay_run`'s unused mode and `_pend` removed; `control_client` refuses an unknown kind; `block_seed` tested; the controls moved to `script_controls.py`; the re-implementation cited to P03 §8.4 |
| `@abm-methodology-expert` | blocks, records, comparators | the X8 sign test cannot be computed from full runs; `complete_blocks` checked only the LLM cells; no exact control comparator; the control model built apart from the run's; the X19 schedule not recorded; no pilot seed namespace | `role`, `rank_asc`, `n_menu`, `cap_hit` in the record (the state-matched X8 probe is a follow-up); `required_arms` with seeds; `control_matches_twin` at event level; one `build_model`; `write_block_schedule` before the first run; `confirmatory` and `pilot` namespaces |
| `@adversarial` | conditions 1–6, halts, controls, resume, missing P03 items | a trader without its seam fell back to its own handle; a wrongly typed seam became a no-quote; controls drift if resumed; tests proved less than claimed; pins, start record, block runner and X20(c) missing | `seam_required` (RunHalt before any call); controls refused on resume; event-level control tests over 5 periods; card-hash tamper, lost-seam, custody, pin and for_run tests; `script_record` with the pin check; `run_block`; X20(c) rule arms with Experiment 1's parameters |
| `@security` (re-review) | conditions 1–6 after the fixes | 1–4 met; 5 (X-E1, the full suite) and 6 (this record) open; one docstring overstated the custody rule | the docstring corrected; this record; X-E1 and the suite logs on the PR |

**Follow-ups, not in this change:**
- the state-matched X8 position probe (the analysis needs it);
- the reasoning set-aside rule, which depends on X18 after the reasoning pilot;
- the paid coordinator's cohort and cost accounting for Experiment 2 (`llm_runner.Coordinator` assumes Experiment 1's cells);
- the Experiment 2 approval, minted only after the identity-freeze gate.
