# Metaplan: implementing the positive-EV remaining items (P01–P11)

*Status: v2, **approved by Jim in session on 2026-11-16** (§9) · revised after @adversarial and @conflict-auditor audited this metaplan and its target plans
(section 8). It coordinates the plans in this folder (each at draft v3); it replaces none of them.*

## 1. The plans

| Plan | Item (EV) | K | Kind | Decides |
|---|---|---|---|---|
| P01 | Experiment 2 registration decisions (16) | 3 | decisions, memo, spec skeleton, offline prototypes | Kevin (science items, no agent defaults); Jim (engineering items) |
| P02 | Experiment 2 identity and pins (11) | 2 | production-layer code; **P02a** = the X-E1 script, as its own first PR | Jim; @security row |
| P03 | Experiment 2 production driver (11) | 4 | production-layer code | Jim; @security (interposition choice) |
| P04 | ZI template defects (7) | 2 | framework code, opt-in | Jim |
| P05 | Retire the lane-guard test (6) | 1 | test | Jim |
| P06 | Cross-language card check in CI (4) | 2 | CI workflow | Jim; @security (CONDITIONAL PASS) |
| P07 | Prose LLMTrader no-quote option (4) | 1 | framework code, opt-in | Jim |
| P08 | Shared-checkout housekeeping (4) | 1 | operator script, out of band | Jim; @security (CONDITIONAL PASS) |
| P09 | Public-site exposure (2) | 1 | docs, test, hook; role nouns only (no one's consent needed) | Jim; @security (CONDITIONAL PASS) |
| P10 | (a) dev/main → main promotions; (b) roster adoption (2) | 1 | governance, signed decisions | Jim; @security (CONDITIONAL PASS) |
| P11 | Experiment 2 tool arm in production (1, conditional) | 4 | production-layer code | runs only if X4a registers a tool arm |

## 2. Dependencies and gates

```
W0  P02a (X-E1 script) ─┬─────────────────────────────────────────────────────────┐
    P05 ────────────────┤                                                          │
    P06 ─ ─ (soft) ─ ─ ─┤                                                          │
    P10b (signed) ──────┤                                                          │
    P01 phase 1 ─── Kevin's decisions (dated gate, fallback) ──┐                   │
    P08 (out of band; blocks nothing)                          │                   │
W1  P07 → P04 (one branch) ──► INTEGRATION CHECK ──┐           │                   │
    P02 machinery (built in parallel; HELD unmerged) ─────────────┼─────────┐         │
W2  P09 (after P07+P04) ───────────────────────────┴► P10a#1      │         │         │
                                       P02 machinery merges ◄─────┘─────────┘ (after P10a#1)
W3  P03 + P02 values ◄── decisions X1–X3, X4b, X5, X8, X10, X13, X17–X20 ──┘
W4  P11 ◄── X4a = tools, X15, X18            (skipped if X4a ≠ tools)
    IDENTITY FREEZE: mint the Experiment 2 approval after the last merge that touches its closure
    P10a#2
```

**Hard edges:**
- **P02a lands first.** X-E1 must exist before any PR that touches `baseagent/` or `augment/`.
- **P05 before P07+P04.** Their branches fail the guard locally.
- **P07 then P04 on one branch.** They edit the same methods.
- **P07+P04 before P09.** P09's docstring and exposure pass then covers their text.
- **P02 machinery merges after P10a#1.** A promotion takes everything on `dev/main`, so this keeps P02's approval-gate
  change out of the first promotion. Once P09 has landed, its exposure test governs P02's docstrings.
- **P09 before any P10a.** @security requires the exposure gate to be green on the promotion head.
- **P02 machinery before P03, then P11.** They share `llm_runner.py`, `identity.py`, `experiment2_v0.json`,
  `script_custody.py`, `ac_sim_exp2.py` and `tests/test_exp2_identity.py`.
- **Identity freeze before minting the Experiment 2 approval.** P09 docstrings, P03's new modules and P11's edits all
  change the composed identity, so `simulation_code` is fixed only after the last of them.

**Soft edge:** P06 before P07+P04, so their PR exercises the cross-language port check.

**Decision gates:**
- **Kevin's science items:** X1, X2, X3, X4a, X4b, X5, X6, X7, X8, X10, X12 and X13–X20. They are sent neutrally (P01
  §5), with a target date. If the date passes, W3 and W4 wait; W0–W2 and P10a#1 don't.
- **Jim's engineering items** are collected in this review.
- **Machinery is built with neutral defaults.** Values are filled in a follow-up commit once decided.

## 3. Waves

| Wave | Starts when | In parallel | Lands in dev/main |
|---|---|---|---|
| **W0** | Jim's review (now) | P02a · P05 · P06 (after clearance) · P10b (after signature) · P01 phase 1 · P08 (operator, quiet time) | P02a, P05, P06, P10b |
| **W1** | P02a and P05 merged | P07+P04 branch · P02 machinery branch (built and reviewed now; held unmerged) | P07+P04 |
| **Integration** | W1 merged | on the dev/main head: full suite, script goldens, conformance, and a cross-feature test of script mode × `period_rules` × `llm_on_unusable` × `llm_membership` | (a test, if one is added) |
| **W2** | Integration green | P09 | P09 |
| **P10a#1** | W0–W2 merged, P09 gate green | promotion PR: P02a, P05, P06, P10b, P07+P04, P09 | main |
| **P02 merge** | P10a#1 merged | P02 machinery: re-merge dev/main, re-run the closure and `extras=()` pin tests, exposure test green | P02 machinery |
| **W3** | P02 machinery merged and the W3 decisions made | P03 · P02 values | P03, P02 values |
| **W4** | P03 merged and X4a = tools | P11 | P11 |
| **Freeze** | last closure-touching merge | mint the Experiment 2 approval (`simulation_code`, template pins, Python) | records |
| **P10a#2** | Freeze done (P11 merged or skipped) | second promotion | main |

A promotion PR merges everything on `dev/main` at its head. That is why P02 machinery is held unmerged until #1 has
landed. The alternative, which needs Jim's ruling, is to merge it earlier and name its approval-gate change in #1's
C-5 row (§7).

## 4. File-conflict matrix (shared files only)

| File | Plans | Rule |
|---|---|---|
| `baseagent/markets/zi_traders.py`, `baseagent/markets/cda/model.py` | P07, P04; P09 (docstrings) | P07+P04 on one branch; P09 after them |
| `baseagent/markets/cda/information.py` | P07 | |
| `baseagent/markets/script_seams.py` | P01 prototypes (if X2 or X3 adds extras); P09 (docstrings) | P01 prototypes on their own branch, after X-E1; goldens and seam page regenerated |
| `augment/script/card.py`, `augment/script/__init__.py` | P02 (pins, extras text); P01 prototypes, if they add extras machinery | rebase whichever lands second |
| `baseagent/production/llm_runner.py`, `identity.py`, `journal.py` | P02, P03, P11; P09 (docstrings) | strictly sequential; P09 is merged in by merging dev/main |
| `Projects/AgenticCapital/experiment2/**` (`config/experiment2_v0.json`, `sim/ac_sim_exp2.py`), `baseagent/production/script_custody.py`, `tests/test_exp2_identity.py` | P02 creates the config and identity test; P03 creates the driver and custody; P11 edits all of them | sequential |
| `tests/test_script_smoke.py`, `.github/workflows/conformance.yml` | P06 | |
| `tests/test_analytics_market.py` | P05 | |
| `CHANGELOG.md` | P02, P03, P04, P07, P10, P11 (bullets); P09 reads it for the generated public changelog | union of bullets; role nouns only |
| `STABILITY.md` | P02, P03, P04, P07, P09 (rewrites lines), P10, P11 | P09 lands in W2; later PRs merge dev/main first |
| `references/security-decisions.log.csv` | all | **append-only**: dev/main's exact bytes plus this branch's rows; check 0 lines removed |
| `.claude/CLAUDE.md` and its projections | P10b | regenerate with the toolchain-lock agentteams version |
| `docs_src/**`, `docs/specs/script-card.spec.md` | P09; generated pages from P01 and P02 | P09 in W2; never hand-edit generated pages |

## 5. Shared rules (each plan's §4 and §6 now carry them as a closing block)

1. **Branch and PR.** Own worktree under `~/githubrepositories/baseAgent.worktrees/<slug>`; branch from
   `origin/dev/main`; PR into `dev/main`. Never use the shared checkout, never push to `dev/main`, never force-push.
2. **Before each PR:**
   - merge `origin/dev/main`;
   - regenerate artifacts (`augment.script check|docs`, `build_api_site.py`, `build_all.py` with the evidence
     re-pointer);
   - run the full suite with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"`, a directory outside the repository (a basetemp
     inside it is refused by the analytics output gate, which caused 37 false failures in W0; corrected 2026-11-17);
   - run the strict docs build;
   - run **X-E1 locally** with its log attached to the PR. It needs the pinned wheels and is not a CI job;
   - run the exposure test once P09 has landed.
3. **Merge.** Every required check green on the exact head (a skip counts as a fail, except `pinned-guard` and the docs
   deploy). Use `gh pr merge --merge --match-head-commit <sha>`. @security's row is logged and its conditions verified.
   The security log is append-only.
4. **Experiment 1.** No file under `Projects/AgenticCapital/experiment1/` changes. The freeze is "X-E1 passes for v20
   (0.2.7) and v22 (0.2.9)". On dev/main, Experiment 1's identity is expected to differ, which Jim's 6 November
   decision allows. D9 binds everyone.
5. **No paid model calls** without Jim's go for that run (model, size, spend cap).
6. **Operator scripts.** `ASSUME_YES` and `CHECK_ONLY`; destructive prompts never auto-answered; @security clearance
   bound to the script's SHA-256.
7. **Rule 9.** After each step, the remaining steps go through @adversarial and @conflict-auditor; plans count these
   passes in their estimates (about 140 in total). Only Jim can change that cadence.
8. **Close-out.** @conflict-auditor runs at each plan's close, and @work-summarizer writes the daily summary.
9. **Decision ids.** Prefixed per plan: X1–X20 in P01; P08-Q*, P09-Q*, P10-Q* elsewhere. Project ids (D9, D63, …) are
   never reused.

## 6. Critical path and effort

- **Critical path:** Kevin's decisions → W3 (P03, K4) → [W4: P11, K4] → identity freeze → P10a#2.
- **Everything else** (W0–W2 and P10a#1) proceeds without Kevin.
- **Rough effort:** W0 plus W1 plus integration, about 2–3 sessions; W2 and P10a#1, about 1 session; W3, about 2–3
  sessions; W4, about 2–3 sessions if registered.

## 7. Decisions for Jim in this review

1. Approve the waves, with W0 starting now.
2. The first promotion's scope: hold P02 machinery unmerged until after P10a#1 (recommended), or merge it in W1 and
   name its approval-gate change in #1's C-5 row.
3. The Rule 9 cadence for these plans: keep per-step passes (about 140), or allow per-wave batching (needs your ruling).
4. The engineering decisions in each plan's §8 (listed in the review).
5. What goes to Kevin, and by when: the science items in §2.

## 8. Changes after audit (v1 → v2)

| Finding | Change |
|---|---|
| X-E1 had two owners and was needed before it existed (adversarial M1; conflict 3, 4) | P02a: standalone first PR in W0; runs locally with its log attached |
| Pins and approval captured before later closure-touching merges (adversarial M2) | Identity-freeze gate before minting the approval; W3 "P02 values" are template pins only |
| P09 constrains P02, P03, P11 unannounced (adversarial M3) | Exposure test and role nouns in every later plan's acceptance |
| P10a#1 wasn't "before Experiment 2"; P09 waited on Kevin (adversarial M4) | #1 excludes P02 machinery; P09 uses role nouns, no consent needed |
| Edge contradictions across P09, P10, P06, P04, P05, P07 (adversarial S1; conflict 2, 5) | One order everywhere (this metaplan); plans updated to v3 |
| P02 parallel build safety (adversarial S2) | Confirmed safe; re-merge and re-test before merging |
| P09 freeze wording; identity criterion impossible (adversarial S3; conflict 1) | "X-E1 passes for v20 and v22" in P09 and P10 |
| Shared rules lived only here (adversarial S4) | Closing block added to every plan |
| CSV missing rows and edges; matrix gaps (adversarial S5; conflict 8, 10) | Integration row, Kevin gate, freeze row, M12 proceeds if P11 is skipped; matrix completed |
| Promotion takes everything on dev/main, so P02 machinery can't be excluded once merged (plan editor, v3 pass) | P02 machinery is held unmerged until after P10a#1; P09 no longer waits for it |
| Kevin's list incomplete; draws recommended in a science item; id collisions; S-10 citation; version and name slips (conflict 6, 7, 9, 11, 12, 13) | Full science list; neutral X4b; per-plan id prefixes; current S-10 rule; 1.2.0; `require_paid_exp2` |

## 9. Decisions recorded (Jim, in session, 2026-11-16)

| Decision | Ruling |
|---|---|
| Metaplan and waves | **Approved; W0 starts now.** The plans are committed to `dev/main` by a records PR first |
| First promotion's scope | **P02 machinery is held unmerged until P10a#1 has landed** (§2, §3) |
| Rule 9 cadence for these plans | **Per-wave batching.** @adversarial and @conflict-auditor review each plan's remaining steps once per wave and at each PR, and after any step that changes a plan's scope (about 30 passes instead of about 140). This applies to these plans only |
| Engineering defaults in P02–P11 §8 | **All recommended defaults accepted.** Each plan records them as Jim's choices, and any can be revisited when its PR comes up. P03's interposition choice still goes to @security |
