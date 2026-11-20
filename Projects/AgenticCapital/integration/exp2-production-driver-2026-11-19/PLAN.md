# Experiment 2 production driver (P03): execution plan

*2026-11-19 · Jim: "I want the production driver to be integrated into Experiment 2" · the spec is
`Projects/AgenticCapital/integration/remaining-items-2026-11-16/P03-exp2-production-driver.md` (v3, approved
2026-11-16 with defaults: budget unit = successful calls; location `experiment2/sim/`; re-implement now)*

## Decisions now available (from the PI's answers)
- X4a: tools off (single request).
- X4b: aligned draws.
- X5: trader.surplus, which resets each period.
- X13: the run is the replicate.
- X17: complete blocks; retry on the same seed.
- X19: randomized blocks.
- X20: obedient replay, placebo, and the rule controls.
- X18: no temperature; 64-token cap; reasoning OPEN (the pilot decides, and the set-aside rule stays until then).
- Cells: the eight LLM cells on the `choose` cards.

## Steps (P03 §4, with the standard closing block)
1. **@security:** rule on the interposition, (a), (b) or (c), and append a row to the log.
2. **@agent-computation-expert:** review the mapping of context and events from `ac_sim02` to the CDA script path
   (read-only).
3. **`RunHalt`** in `augment/script/decide.py`, and the adapter `baseagent/production/script_custody.py` (it wraps
   every decider exception). Tests.
4. **The driver** `Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py`, the `for_run` branch, and the
   configuration's `llm` block. Tests:
   - halts, one per type;
   - journal before call;
   - custody and budget;
   - replay;
   - resume at every k;
   - parity with obedient and placebo;
   - gates.
5. **Reviews:** `@abm-methodology-expert`, `@adversarial`, `@code-hygiene`.
6. **Closing:**
   - regenerate the artifacts;
   - run the full suite;
   - run X-E1 locally;
   - run the exposure test;
   - PR to `dev/main`, CI green on the exact head, merge;
   - `@conflict-auditor` close-out;
   - daily summary.

## Out of scope
- Paid runs.
- Minting the Experiment 2 approval: the identity-freeze gate comes after this merges.
- Pin values: they wait for the X10 freeze after the battery.
- Tools (P11).
- Promoting `dev/main` to `main`.
