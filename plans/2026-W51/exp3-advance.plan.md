# Experiment 3: move the Wave 1 code to dev/main and draft the analysis plan (2026-12-15)

## What we found
- Wave 1 is complete: 1,620 of 1,620 runs, $2.26 settled against the $25.00 cap (status counts only).
- The frozen pre-registration (sha256 9201f1ab...) states hypotheses H1-H6 but has no analysis plan.
- The Wave 1 code is on `feat/exp3-g3-kevin-cda-driver`, which shares no history with `main` since the rewrite.
- Kevin's comparison-model caps (haiku-5.5, gemma-4-31b-it, gemini-3.1-flash-lite) await his ruling. He got the freeze pointer on 12 Dec.

## Decisions (operator picker, 2026-12-15)
1. Draft the analysis plan now. Disclose that it was written after data collection and after some counts were shown. Kevin approves it before anyone opens outcomes. The comparison waves run under it as confirmatory.
2. Port the code files to a new branch off `dev/main` by PR. Keep approvals, the pre-registration and Kevin's replies in the private repository. The old branch stays as the record of the freeze commit.

## Steps
See `exp3-advance.steps.csv`. No outcome is read at any step (D9). Nothing runs live.
