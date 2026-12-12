# Experiment 2 Registration Deviations Log

This file records post-freeze deviations and sequence departures for Experiment 2 beside `REGISTRATION_SPEC_DRAFT.md` (which remains untouched so the frozen `shape_sha256` and `plan_sha256` stand, per PI ruling of 7 December 2026).

---

## Deviation 1: X9 Card-Screen Execution Order

- **Date recorded:** 2026-12-07
- **Item:** X9 report-only card screen (`experiments/exp2/card_screen.py`)
- **Registered sequence:** After the battery freeze (`EP5`, 2026-11-28) and before the planning pilot (`X15`).
- **Actual sequence:** The planning pilot (`X15`, `blocks 1-10`) ran on 29–30 November 2026 prior to X9. The X9 card screen (`plan_sha256` `0d872c5f7ade59f8b8fd21e2b4dbb810cf79eed97c10568dbe0c0c0c52972140`) ran live on 6 December 2026 on `origin/main` (`d806c8a1`) before the confirmatory battery (`blocks 1-175`).
- **X9 outcome (report-only, D3-01):** 240/240 replies completed; `$0.0414` settled cost (vs `$0.2091` worst-case / `$0.50` cap); 0 reasoning-off breaches across all 160 `none` calls (`157/160` usable, 98.1%; `69/80` `medium` usable, 86.25%; 24 transient `BackendError` retries); no blocking finding.
- **PI confirmation:** Confirmed by Kevin Vallier (PI) in his D26 approval of 7 December 2026 (`Projects/AgenticCapital/integration/reply-from-kevin-2026-12-07-exp2-confirmatory-d26.md`), directing that this departure be logged beside the registration without modifying `REGISTRATION_SPEC_DRAFT.md`.

---

## Deviation 2: Confirmatory stops, abandoned blocks and replacement blocks 176–212 (D4-03, X19)

- **Date recorded:** 2026-12-11 (drafted; final once the PI rules on the ceiling below)
- **Plan stopped:** `plan_sha256` `504a97a227219a745d6818420de172ec1f2449a4fa891d573d0d28ad7a20bd60` (blocks 1–175, v1.3.0 wheel).
- **Stops**, reconstructed from the block folders' creation times and the operator launch log. Only the third wrote a summary; the first two processes ended without one, so their cause is recorded as an unrecorded process end (operator reports laptop disconnects):

| Stop | Invocation started (UTC) | Last block activity (local, EST) | Cause | Blocks abandoned |
|---|---|---|---|---|
| 1 | 2026-12-08 00:51 | 2026-12-08 14:05 | Process ended without a summary (local disconnect) | 13–24 (12) |
| 2 | 2026-12-08 23:04 | 2026-12-09 18:58 | Process ended without a summary (local disconnect) | 29–41 (13) |
| 3 | 2026-12-10 06:04 | 2026-12-10 19:10 (halt) | `identity.require_confirmatory_exp2` halted at `49/LC-V`: the v1.4.0 history rewrite left the run's commit `a2f3ec99` off `origin/main`. No breach, no cap hit (`breaches: []`, `capped: false`) | 42–53 (12) |

  Two later launches (2026-12-11 13:50Z and 14:14Z) were refused by the prior-stop gate, as designed, and ran no block.
- **Complete blocks at the stop:** 1–12 and 25–28 (16). **Abandoned:** 37 (13–24, 29–53); they are not rerun and count for no family.
- **Replacement (the PI's ruling of 11 December 2026, under D4-03 section 9):** the 37 abandoned blocks are replaced by blocks 176–212, with `resume_after_stop` = `a24190ea66cce33795d6b70c5b81eb370e51a736bf32a3fc0b92831f1abe20d5` (the sha256 of the stopped plan's `summary.json`). *Which plan resumes is pending the PI's choice:*
  - **(A) blocks 54–212**: `plan_sha256` `d71aa9000e1317012f32a63f18628e999f5c3c7f497db553c294206fb469fc8b`, `shape_sha256` `45ed8193b044a594d1c7684636191a18605a17e9af9cd41216f1a5afed44304c`. Code ceiling $6,169.20 (worst case $5,203.59), so at most $6,236.21 with the $67.01 already spent, within $6,790.00. The analysis joins this plan's journals with blocks 1–12 and 25–28 of `504a97a2…`.
  - **(B) blocks 1–212**: `plan_sha256` `b7580b770597e212f0792b716b4f941af8dffbc8112763a7c038cb094159074c`, `shape_sha256` `baacc5e4d719bcedc0ee28c12c4ea3f2979293c1df2dfe43f65e1c2ff3f895de`. The journals and ledger are keyed to the plan hash, so the stopped plan's journals were copied byte-identical to `journals/b7580b770597/` (the original is kept) and blocks 1–53 are skipped as on disk. Code ceiling $8,225.60 (worst case $6,938.12) in a new ledger scope, so $6,790.00 would be held only by a manual stop.
- **Endpoint check (D5-08), 2026-12-11:** `check_snapshot_drift.py --pinned openai/gpt-6-luna` found 0 blocking drifts (frozen 2026-11-03; pinned endpoint `openai`). Five advisory changes on unpinned providers. The resume is not refused.
- **Pause (D5-06, D5-07):** the run is paused from 2026-12-10 19:10 EST until the resume. The PI gave his word to resume past 24 hours. The pause is flagged for the drift analysis.
