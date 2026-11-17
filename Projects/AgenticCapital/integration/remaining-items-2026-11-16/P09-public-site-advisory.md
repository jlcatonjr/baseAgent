# P09: Public-site advisory: names and internal paths

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #9 of REMAINING_ITEMS.md (EV 2) · owner group @security / docs*

## 1. Problem and evidence
`docs.yml:105,112` deploys the site only on a push to `main` while the repository is public, so the first push after
it goes public publishes it.

I built the site from the worktree (`/opt/anaconda3/bin/python -m mkdocs build --strict -d <scratchpad>/site`; strict
and clean, 2.6 s) and grepped the output. The only hook, `docs_hooks/strip_source_comments.py:8`, strips
`<!-- source: … -->` comments and nothing else.

| pattern | HTML pages / hits | also in |
|---|---|---|
| `Jim` | 4 / 49 | search index |
| `Kevin` | 13 / 54 | `explorer/api.json` |
| `John` | 5 / 6 | `references.bib` |
| `Projects/…` | 19 / 37 | `api.json`, `references.bib` (`% source:` lines) |
| `tmp/by-week` | 1 / 8 | |
| `.claude/…` | 3 / 7 | |
| decision ids (`D9`, …) | 7 / 39 | |

**Sources.**
- **Included verbatim** through the `SNIPPET_ALLOWLIST` (`tests/test_api_site.py:135-161`):
  - `CHANGELOG.md`: Jim 21, Kevin 13, `Projects/` 10, `tmp/by-week` 8;
  - `docs/CONTRIBUTING.md`: Jim 20;
  - `docs/specs/script-card.spec.md`: Jim 3 ("live (default; Jim, 16 Nov 2026)"), plus a `Projects/…/PLAN.md` path;
  - `STABILITY.md`;
  - `docs/tutorials/zi-vs-llm-on-baseagent.md`;
  - `docs/glossary.md`;
  - `viz/trace-schema.md`.
- **Hand-written:**
  - `docs_src/guides/script-harness.md:198` (a `Projects/…/EXPERIMENT2_HARNESS.md` path) and `:202-203` (`.claude/…`
    paths);
  - `faq.md`, `who-is-it-for.md`, `guides/analytics.md`, `guides/porting.md`, `models/axtell-firms.md`,
    `models/sugarscape-exchange.md`.
- **Generated from docstrings** (`scripts/build_api_site.py`): `docs_src/api-reference/*` and `api.json`, for example
  `Projects/AgenticCapital/experiment1/sim/…`.

**The brief's concern about `docs_src/guides/_generated/script-seams.md` isn't borne out.** It has no names and no
`Projects/` paths, only code paths. It stays in the test's scope.

The citations of Vallier and Caton are scholarly attribution, not leaks. Making the repository public exposes every
tracked file anyway. The site is a subset.

## 2. Goal and non-goals
**Goal:**
- the built site has no first-name rulings, no internal paths (`Projects/`, `tmp/`, `.claude/`,
  `references/handoffs/`, `workSummaries/`) and no governance ids, except entries whitelisted by @security;
- a fail-closed test.

**Non-goals:** history rewriting; removing scholarly credit; deciding to go public.

## 3. Design
Three options:
- **A. Hook rewrites.** `on_page_markdown` and `on_post_build` regexes. They are cheap, but brittle over prose,
  invisible to source readers, and miss JSON, JS and the search index unless every file is post-processed.
- **B. Rewrite the sources.** Use role nouns ("the operator", "the Experiment 1 investigators"). Attributions and
  internal paths are **moved, not deleted**: they go into `<!-- source: … -->` comments, which the hook already
  strips from the built pages. This touches about 12 sources plus docstrings.

  **Never edited:** `CHANGELOG.md`, `references/security-decisions.log.csv` (and the copies of it under
  `.github/agents/references/` and `.claude/agents/references/`), and every decision record
  (`references/decision-specs/**`).
- **C. A gate.** `tests/test_public_site_exposure.py` builds the site into a temporary folder and scans every file
  (HTML, JSON, JS, bib), failing on a denylist:
  - `\b(Jim|John)\b`, and `Kevin` not followed by `Vallier`;
  - `Projects/`, `tmp/`, `\.claude/`, `references/handoffs`, `workSummaries/`;
  - `\bD\d{1,3}\b` in prose;
  - home paths, as the patterns `/Users/[^/]+/` and `/home/[^/]+/`, plus `getpass.getuser()` read at runtime.

  **Rule S-8:** no tracked file contains a literal OS username.

  **Fail-closed:**
  - if the build fails, the test fails, and is never skipped;
  - if it scans zero files, it fails;
  - it asserts that `search/search_index.json` and the generated `changelog-public.md` page were both scanned.

  **Exceptions** are exact strings in `docs_hooks/public_exposure_allow.txt`. Each entry carries a reason and the
  `references/security-decisions.log.csv` row id that approved it. A test checks that every cited row id exists in
  the log, and that no entry lacks one.

**Recommendation: B + C, plus a narrow A.**
- C runs in `docs.yml`'s `build` job on every PR, and it is required before `deploy`.
- A is limited to `on_post_build`, removing `% source:` lines from the copied `references.bib`.
- The two largest sources stay intact in the repository:
  - **CONTRIBUTING:** the site links to GitHub instead of including it;
  - **CHANGELOG:** the site includes a generated public edition, `docs_src/project/_generated/changelog-public.md`,
    with rulings attributed to roles, produced in `build_api_site.py` and checked current. `CHANGELOG.md` itself is
    untouched.
- **`SNIPPET_ALLOWLIST` changes are limited.** They may only remove entries (`CHANGELOG.md`, `docs/CONTRIBUTING.md`)
  and add the generated `changelog-public.md`. The exposure test scans that generated page too.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | orchestrator | build and produce an exposure report (pattern, file, line), kept in gitignored `tmp/by-week/2026-W47/` | worktree | report (untracked) | |
| 2 | @security | rule on the denylist and the allowed attributions | report | row | 1 |
| 3 | Jim (and Kevin) | decisions §8 | | | 2 |
| 4 | primary-producer | rewrite sources and docstrings; regenerate the API pages | ruling | edits | 3 |
| 5 | orchestrator | test, allowlist, hook backstop, `docs.yml` wiring | ruling | test | 3 |
| 6 | technical-validator | `mkdocs build --strict`; `pytest tests/test_api_site.py tests/test_public_site_exposure.py`; mutation check | | PASS | 4, 5 |
| 7 | @security, @code-hygiene | review (a workflow change, so C-5) | PR | rows | 6 |
| 8 | orchestrator | PR to `dev/main` | | PR | 7 |
| C1 | @orchestrator | closing block (standard, every plan) (for P09, C5 is the exposure test this PR creates): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 8 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- create: `tests/test_public_site_exposure.py`, `docs_hooks/public_exposure_allow.txt`,
  `docs_src/project/_generated/changelog-public.md`
- never edited: `CHANGELOG.md`, `references/security-decisions.log.csv` (and its copies),
  `references/decision-specs/**`
- edit:
  - `docs_hooks/strip_source_comments.py`, `.github/workflows/docs.yml`, `tests/test_api_site.py` (allowlist:
    removals plus `changelog-public.md` only),
    `scripts/build_api_site.py`;
  - `docs_src/changelog.md`, `docs_src/project/contributing.md`;
  - `docs/specs/script-card.spec.md`, `docs_src/guides/script-harness.md`, `STABILITY.md`,
    `docs/tutorials/zi-vs-llm-on-baseagent.md`, `docs/glossary.md`, `viz/trace-schema.md`;
  - `docs_src/{faq,who-is-it-for}.md`, `docs_src/guides/{analytics,porting}.md`,
    `docs_src/models/{axtell-firms,sugarscape-exchange}.md`;
  - docstrings in `baseagent/__init__.py`, `baseagent/markets/cda*.py` and `production/*.py`, and the regenerated
    `docs_src/api-reference/*`.
- read: `mkdocs.yml`

This plan overlaps P07+P04 (CDA docstrings), P02 machinery (`production/` docstrings, the spec) and the generated
pages. **Metaplan v2 order:** it runs in W2, after P07+P04 and P02 machinery have merged, and before P10a#1.
- **`STABILITY.md`** is edited here (role nouns in place of names; it is included verbatim through the
  `SNIPPET_ALLOWLIST`); it is also touched by P02, P04 and P07, so conflicts resolve as a union of bullets.

## 6. Acceptance
- `mkdocs build --strict` is clean.
- The exposure test passes on `dev/main`, and fails on a mutation (a fixture page containing "Jim").
- `test_api_site.py` is green.
- The `SNIPPET_ALLOWLIST` diff shows only removals, plus `changelog-public.md`.
- **No-edit check:** `git diff --name-only origin/dev/main...HEAD` lists none of `CHANGELOG.md`,
  `references/security-decisions.log.csv` (or its copies) and `references/decision-specs/**`.
- Every attribution removed from the spec and guides is present in a `<!-- source: -->` comment, and none appears in
  `_site`.
- `git grep` of the test files finds no literal username or home path.
- The exposure test fails when the build fails, when zero files are scanned, and when an allowlist entry cites a
  missing row.
- The `docs` workflow is green on the PR head.
- A manual grep of `_site` finds only allowlisted strings.
- **Experiment 1 freeze:** X-E1 passes for v20 and v22.
- **Closing block (standard, every plan).** For P09, the exposure test is the one this PR creates.
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    the PR, with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
- Rule 9 applies to this plan.
- @security owns the denylist and the allowlist.
- C-5 for the workflow change.
- dev/main PR path.
- **Experiment 1 freeze:** X-E1 passes for v20 and v22. Docstring edits under `cda/` and `production/` change the
  `dev/main` identity, which is expected and allowed; the pinned identities must not move.
- D9: the report quotes no LLM-arm content, and it stays in gitignored `tmp/`.
- Rule S-8: no literal OS username in a tracked file.
- SemVer: docs only.

## 8. Decisions needed from Jim (and Kevin)
- **P09-Q1. Names:** (a) roles only; (b) full names with consent; (c) keep first names. *This PR proceeds with (a),
  role nouns only, which needs no one's consent.* Full-name scholarly credit (for example for the model's author) is
  deferred to a later PR, which would need that person's consent.
- **P09-Q2. CHANGELOG and CONTRIBUTING:** (a) a generated public edition, (b) a link to GitHub, (c) rewrite the sources.
  *Recommended: (a) for the CHANGELOG and (b) for CONTRIBUTING.*
- **P09-Q3. Gate:** (a) fail on every PR, (b) fail only when deploying. *Recommended: (a).*
- **P09-Q4. Decision ids:** (a) strip them, (b) keep them, with a glossary entry. *Recommended: (a).*

## 9. Risks
- **The regex over- or under-matches** (a cited "John"; `D3` the library). The exact-string allowlist handles this.
- **Docstring edits ripple** into the `dev/main` identity of Experiment 1 (allowed); X-E1 must still pass for v20 and
  v22.
- **The public changelog drifts.** Its check-current test covers it.
- **The repository itself**, once public, exposes far more than the site does. Raise that with Jim separately.

## 10. Estimate
- K 2. About half a day.
- **Metaplan v2 order:** W2, after P07+P04 and P02 machinery have merged; before P10a#1. P08 runs out of band
  alongside.
- **It is a hard prerequisite of P10a.** Its gate must be green on the promotion head (P10a#1, and again on P10a#2).
- **Rule 9 passes:** 16 steps including the closing block C1–C8, so 15 passes of the remaining steps through @adversarial and 15 through @conflict-auditor (30 read-only reviews), one after each step but the last.


## 11. Changes after audit
| # | @security condition | how v2 meets it |
|---|---|---|
| 1 | no literal OS username in tracked tests (S-8) | §3 C: `/Users/[^/]+/` and `/home/[^/]+/` patterns plus `getpass.getuser()`; §6 `git grep` check |
| 2 | never edit `CHANGELOG.md`, the security log or decision records; move attributions, don't delete them | §3 B; §5 "never edited"; §6 no-edit and moved-attribution checks |
| 3 | allowlist: removals only, plus `changelog-public.md`, which is scanned | §3 recommendation; §5; §6 |
| 4 | each allowlist entry cites a security-log row id, checked by a test | §3 C exceptions; §6 |
| 5 | fail on a build failure or zero files; cover `search_index.json` | §3 C fail-closed; §6 |
| 6 | the exposure report stays in gitignored `tmp/` | §4 step 1; §7 |

## Changes after metaplan audit
- Local decision ids renamed D1–D4 → P09-Q1–P09-Q4 (the `D3` library mention in §9 and the project's D9 unchanged).
- §5, §10: sequencing set to the metaplan order: W2, after P07+P04 and P02 machinery; before P10a#1.
- §6, §7, §9: the freeze restated as "X-E1 passes for v20 and v22" (not "no change to the v0.2.7 identity files").
- §5: `STABILITY.md` confirmed in the files touched, with its union-merge note.
- P09-Q1: this PR proceeds with role nouns only, which needs no one's consent; full-name credit deferred to a later PR.
- §4: step 8 is the PR only; the standard closing block (C1–C8) added; §6 gains its acceptance; §10: Rule 9 pass
  count.
