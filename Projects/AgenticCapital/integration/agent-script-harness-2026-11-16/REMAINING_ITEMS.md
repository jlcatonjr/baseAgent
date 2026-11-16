# Script harness: remaining development and remediation, ranked (16 November 2026)

**Scoring.**
- Severity S is 1–5 and breadth B is 1–5.
- Complexity K is 1–5, converted to a cost C on the same 0–25 scale as S×B: K1=2, K2=5, K3=9, K4=14, K5=20.
- Expected value EV = S×B − C.

These are estimates, not measurements.

| # | Item | Where it came from | S | B | K | C | **EV** |
|---|---|---|---|---|---|---|---|
| 1 | **Experiment 2 registration decisions** (Jim and Kevin): the arms; whether the Tier B computed consequences and the market rules become declared card extras; tools on or off and the draws mode; which earnings the objective names (`surplus` or wealth); the comprehension gate, contamination probe, position diagnostic and new screens | EXPERIMENT2_HARNESS §2 | 5 | 5 | 3 | 9 | **16** |
| 2 | **Experiment 2 code identity and pins**: add `augment/script/*`, the seam modules and `script_trader` to the driver's composed identity; pin `template_sha256` and the Python version in the approval artifact | EXPERIMENT2_HARNESS §3 | 4 | 4 | 2 | 5 | **11** |
| 3 | **Experiment 2 production driver**: script-mode `CDAMarketModel` under the production layer (custody, budget, journal before each call, replay, resumption, approval gate) | EXPERIMENT2_HARNESS §3 | 5 | 5 | 4 | 14 | **11** |
| 4 | **ZI template correctness defects**: the quiet stop never fires; an unbooked fill is wiped at period reset (lost surplus); fractional LLM membership draws on the main stream; a stale substream comment | CONFORMITY_PLAN 1.4, 1.6 | 4 | 3 | 2 | 5 | **7** |
| 5 | **Retire or rescope the analytics lane guard** (`test_the_market_model_module_is_unchanged_by_this_lane` fails locally on any branch touching `baseagent/markets`) | this session | 2 | 4 | 1 | 2 | **6** |
| 6 | **Run the cross-language Experiment 2 card check in CI**: wire `test_script_smoke` Part B into `conformance.yml`, which already builds all seven ports | this session | 3 | 3 | 2 | 5 | **4** |
| 7 | **Prose `LLMTrader` still substitutes the ZI draw** (template fix 1.1 is only partly done) | CONFORMITY_PLAN 1.1 | 3 | 2 | 1 | 2 | **4** |
| 8 | **Shared-checkout housekeeping** (operator): the local `main` is ~350 commits behind, with uncommitted files; prunable worktrees | this session | 2 | 3 | 1 | 2 | **4** |
| 9 | **Before the repository goes public**: the operator's name and internal paths in the spec and guide (an @security advisory) | @security | 2 | 2 | 1 | 2 | **2** |
| 10 | **Governance steps**: the `dev/main` → `main` PR for this work; adding `@harness-architect` to the roster (a signed decision) | rules | 2 | 2 | 1 | 2 | **2** |
| 11 | **Experiment 2 tool arm (production)**: a decider path for the two-request exchange (S1/S2), journal fields (card hash, template hash, tool call and draw, usage) and uniformity-manifest entries for the tool profile | EXPERIMENT2_HARNESS §3 | 5 | 3 | 4 | 14 | **1** (only if a tool arm is registered; otherwise 0) |
| 12 | **Hygiene deferrals**: one seam module per model; one `ToolCallError`; shared test fixtures and helpers | @code-hygiene | 1 | 2 | 1 | 3 | **−1** |
| 13 | **Golden drift on future Python versions** (3.14+ `ast.unparse`) | spec §11 | 2 | 2 | 2 | 5 | **−1** |
| 14 | **Rules that draw more than once** (needed to script TAKE, ZIP and GD) | spec §11 | 2 | 2 | 3 | 9 | **−5** |
| 15 | **Two-good Sugarscape and controller seams** (Cobb-Douglas welfare needs a tool first) | PLAN §4 | 2 | 2 | 3 | 9 | **−5** |
| 16 | **Code that produces the inputs is shown only as values** (Axtell's `utility` and `optimal_effort`) | spec §11 | 1 | 1 | 3 | 9 | **−8** |
| 17 | **Script mode in the ports** (C, C++, Rust, Julia, Endo.js, Wasm) | smoke matrix | 2 | 3 | 5 | 20 | **−14** |
| 18 | **Evolutionary layer** (rent, exit, entry, lineage) | CONFORMITY_PLAN phase 3 | 3 | 2 | 5 | 20 | **−14** |

## The same items sorted by complexity (low to high)

- **K1:** #5, #7, #8, #9, #10, #12
- **K2:** #2, #4, #6, #13
- **K3:** #1, #14, #15, #16
- **K4:** #3, #11
- **K5:** #17, #18
