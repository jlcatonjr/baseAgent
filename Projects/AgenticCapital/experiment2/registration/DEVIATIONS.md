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
