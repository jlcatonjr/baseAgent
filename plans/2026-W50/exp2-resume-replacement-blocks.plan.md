# Plan: resume the Experiment 2 confirmatory battery with replacement blocks 176–212

- **Date:** 2026-12-11. **Branch:** `records/exp2-resume-replacement-blocks-2026-12-11`, off `origin/main` `d899bcee`.
- **Basis:** the PI's ruling of 11 December 2026 (resume under X19; replacement blocks under D4-03; log the stops; endpoint check under D5-08).
- **Finding:** under v1.3.0 the journal folder and the spend-ledger scope are both keyed to `plan_sha256`. The new plan (1–212, `b7580b77…`) would rerun blocks 1–53, and its code ceiling is $8,225.60 in a new scope, not $6,790.
- **Steps:**
  1. Dry-run both plans (no key read).
  2. Endpoint drift check.
  3. Copy the journals into `b7580b770597`.
  4. Log Deviation 2.
  5. Ask the PI to rule on the ceiling and send him the new hash.
  6. After his ruling: update `EXP2-APPROVED.json` (`plan_sha256`, `resume_after_stop`) and add the `@security` row for the new hash. The operator merges, then launches `--blocks 1-212`.
