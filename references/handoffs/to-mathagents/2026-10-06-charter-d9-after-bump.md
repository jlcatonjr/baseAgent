# Handoff → mathAgents: vendored charter D9 is out of date after baseAgent's v4.34.1 move (2026-10-06)

**From:** baseAgent, for operator Jim. **To:** mathAgents maintainers.

**The problem.**
- baseAgent's instance moved to Lean and Mathlib v4.34.1 on 2026-10-06, on Kevin's D9 decision
  (`Projects/AgenticCapital/integration/kevin-decision-2026-10-06-lean-4.34.1.md` in baseAgent).
- The vendored `docs/charter/03-decisions.md` D9 row still says "On 5 Oct 2026 he chose to stay on v4.32.1".
- The row carries `<!-- harness-pin -->`, so `doctor`'s version-text scan exempts it.
- baseAgent can't edit vendored files (R9).

**Requested.**
- Update D9's status to record the move to v4.34.1 (2026-10-06).
- Or make D9 instance-neutral, pointing to the instance's own decision record, so no consumer's history sits in the
  harness charter.
- Consider whether the harness-pin marker should exempt a row that records a consumer's status, as opposed to the
  harness's own pin.
