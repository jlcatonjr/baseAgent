# Addendum to the GPT-6 Luna amendment: configuration v22 (draft, 3 November 2026)

**Status:** DRAFT, for Kevin Vallier's acceptance in his entry of the v22 approval file (`plan/T5-1-APPROVED-v22.json`). It
takes effect only if he decides to run Luna under v22. **Applies to:** `gpt-6-luna` only. **Reads with:**
`spec/AMENDMENT-T5-1-gpt-6-luna-draft.md`, as Kevin accepted it in `plan/T5-1-APPROVED-v21.json`, including his two
changes below.

## 1. What changes

- **Framework and configuration.** Luna runs under v22 and baseAgent 0.2.9, in place of v21 and 0.2.8. Wherever the
  amendment names those, read these.
- **The profile.** Luna's manifest profile states `"temperature": null`. The 0.2.8 entry left out a key the configuration
  requires, so a market run's manifest refused it (`integration/report-2026-11-03-luna-temperature-key.md`).

## 2. What doesn't change

The request Luna sends, its digests and the policy pin. Temperature is still not sent, and Luna still runs at OpenAI's
documented default, with no temperature-zero cells. Section 7 of the amendment stands, as do the prompts, parser, screens,
decision rules and the registered analysis (`881628d9`).

## 3. The v21 cohort

- It is withdrawn by the runner's `new-cohort`, for the reason in section 1, and kept in `cohort1/`. Its spending counts
  toward Luna's allocation.
- The screen under v22 governs Luna's runs. It is run once, and isn't repeated for a preferred result.
- The paper discloses the withdrawn cohort and the reason.

## 4. Kevin's two changes, carried forward

From his entry in `plan/T5-1-APPROVED-v21.json`:

- **Section 4.** The 26 October and 2 November default-temperature checks used the same seeds (their reply limits of 1,024
  and 8 tokens did not bind, every reply being five tokens). So same-seed reproducibility was tested once and did not hold
  (the same answer on 125 of 240), which is the reason no reproducibility claim is made.
- **Section 5, item 4.** It reports Luna's repeat agreement alone, as a check made outside the harness, unless a comparable
  figure for the other core models is identified.

## 5. Reporting the temperature-zero label

The frozen analysis labels Luna's contrasts `not checked at T=0: the temperature-zero screen has no recorded outcome`. The
paper gives the actual reason: Luna has no temperature-zero variant.
