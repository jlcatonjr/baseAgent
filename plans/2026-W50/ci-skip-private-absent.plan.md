# Plan: main CI passes without private material (2026-12-12)

The public repository omits private material by design: the integration data under
`Projects/AgenticCapital/integration/`, the Experiment 3 G2 approval artifact, the earlier
@security log history, and tags before v1.4.0. Four tests required them, and the generated copy of the
Experiment 1 bibliography was stale, so CI failed on every PR to main.

- Tests that need private inputs skip with a stated reason when the inputs are absent; where present,
  they still run in full. The G2 field-validation checks always run.
- `scripts/build_api_site.py` regenerated the stale bibliography copy.
- Nothing private is published. Operator choice: "Skip when private absent".
