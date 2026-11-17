# P02: Experiment 2 code identity and card pins

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #2 of REMAINING_ITEMS.md
(EV 11) · owner group E (Experiment 2)*

**This file holds two PRs (metaplan v2).**
- **P02a — X-E1 script only, standalone first PR (W0).** `experiments/exp2/check_exp1_identity_unchanged.py` and its
  one offline run (§3 item 6). It is the first code PR of the batch; every later PR runs it locally (closing block).
- **P02 machinery (W1).** Everything else in §3 (items 1–5). Built in parallel with P07+P04 and merged after them.
  It is **excluded from the first promotion (P10a#1)**: its approval-gate change waits for P10a#2. Pin *values* follow
  in W3, after P01's decisions.

## 1. Problem and evidence
**Experiment 1's pins.** Experiment 1 is closed and reproduces only from its tag and wheels, never from `main`
(`experiment1/REPRODUCING-v1.0.md:8,25-33`; `integration/decisions-2026-11-06-exp1-closed-and-2.0.md:34-38`).
- v20 runs `v0.2.7` (`c0ee5518`, wheel `0783e29c…`); v22 runs `v0.2.9` (`6fac2e35`, wheel `375ce763…`).
- Neither tag contains `augment/script/*`, `script_seams.py`, `script_trader.py` or `script_mode.py` (`git ls-tree`
  lists nothing).
- On `dev/main`, `ac_sim02.py:102` imports `baseagent.markets.cda.model`, so Experiment 1's 0.2 closure there already
  includes the script files (#367). Its `dev/main` identity therefore differs from the pinned ones. That is
  **expected and allowed** by Jim's 6 November decision. **P02a** delivers **X-E1**, the check that the *pinned*
  identities are unchanged.

**The 0.1 lists stay unchanged.** `HARNESS_FILES` and `PARTS` (`baseagent/production/identity.py:24-40`) are pinned
by `tests/test_failure_labels.py:377-392` and `tests/test_ac_sim02.py:465-470`.
- Note: `llm_uniformity.json` and `uniformity_manifest.py` are in `HARNESS_FILES` (`identity.py:30-31`). That matters
  for P11.

**The 0.2 closure already covers the harness.** Computed offline from `baseagent.markets.cda.model`, the closure
(`identity.py:228-282`) holds 53 files, among them `augment/script/{__init__,card,contract,decide,extract,registry,tools}.py`,
`script_trader.py`, `script_seams.py` and `script_mode.py`.

**Gaps:**
1. `compose_v02` stamps only `V02_SCHEMA` (`identity.py:177,371`), and the paid check accepts only that schema
   (`identity.py:564`).
2. `APPROVAL_FIELDS` (`identity.py:423`) carries no card pin and no spend cap.
3. The template hash takes extras **by name only** (`augment/script/card.py:253`). An extra's rendered text could
   change without moving the pin.
4. `draws` is outside the template hash (`card.py:248-255`).

## 2. Goal and non-goals
**Goal:**
- an Experiment 2 identity under its own schema;
- an approval that binds the card pins, the Python version, the renderer version and a spend cap per run;
- extras whose text is covered by a hash;
- X-E1.

**Non-goals:**
- `HARNESS_FILES`, `PARTS` and `V02_SCHEMA` stay unchanged;
- no driver (P03);
- no manifest work (P11).

## 3. Design
All changes are additive.

1. **`identity.py`.**
   - `EXP2_SCHEMA = 'exp2-code-identity/0.1'`.
   - `compose_v02(..., *, schema=V02_SCHEMA)`.
   - `APPROVAL_FIELDS_EXP2 = APPROVAL_FIELDS + ('card_pins', 'python', 'renderer', 'spend_cap_usd_per_run')`.
   - New signature: `require_approval(path, *, item, config_path, required_approvers, declared_commit,
     declared_wheel_sha256, simulation_code, signature_keys=None, fields=APPROVAL_FIELDS, extra_want=None)`, all
     keyword-only. `extra_want` is a dict merged into `want`, and every key in `fields` must match. With the defaults,
     the behaviour is today's.
   - `require_paid_exp2(science)`:
     - schema `EXP2_SCHEMA`;
     - the configuration's `script` block (`pins` per arm: `{seam, tools, extras, draws, template_sha256}`, `python`,
       `renderer`) and its `spend_cap_usd_per_run`;
     - the approval fields `APPROVAL_FIELDS_EXP2`, matched;
     - each pin recomputed now;
     - `platform.python_version()` and `RENDERER_VERSION` checked;
     - a `"draft": true` configuration refused.
2. **Extras' text is hashed** (`augment/script/card.py`, needed only if X2 or X3 adopt extras). The extra's `static`
   gains `extras_text`: for each declared extra, the SHA-256 of its *extractor's source* (the code it is extracted
   from) and of its fixed wording. The state-dependent values stay in `card_sha256`.
   - The `static` dict is unchanged when `extras == ()`, so today's pins (`1faf5ca0…`, `d999db8b…`) do not move. A
     test locks this.
3. **`augment/script/pins.py`** (new):
   - `TemplatePin`;
   - `pin_for(spec, options)`;
   - `require_pin(spec, options, pin)`, which raises `PinMismatch`.

   **There is no per-decision `check_choice`.** The identity hashes every file the template is built from, the
   approval fixes the configuration's options, and `harness.python` and `RENDERER_VERSION` are checked at start. So,
   given the configuration, the template hash is already determined, and a per-decision check would add no assurance
   (@adversarial). P03 *records* `tpl` per decision for audit only.
4. **`llm_runner.require_verified`** (lines 286-298): add an `EXP2_SCHEMA → ID.require_paid_exp2(S)` branch.
5. **Configuration skeleton** `Projects/AgenticCapital/experiment2/config/experiment2_v0.json`:
   - `"draft": true`;
   - `harness` as in Experiment 1 v16+;
   - `script`;
   - `spend_cap_usd_per_run`.
6. **P02a: the X-E1 check** `experiments/exp2/check_exp1_identity_unchanged.py` (offline; standalone first PR). For
   v20 and v22:
   1. in a throwaway venv, install the pinned wheel with `--require-hashes` from a local file;
   2. set `EXP1_FRAMEWORK=installed` and `EXP1_CONFIG=experiment1_v2X.json`;
   3. import `ac_sim02` from the `exp1-v1.0` tag's tree (`git worktree`, read-only);
   4. compare the sha256 of the canonical `CODE_ID` with `simulation_code` in `plan/T5-1-APPROVED-v20.json` and
      `-v22.json`.

   It also prints, for information only, that the `dev/main` identity differs. Approval files are configuration, not
   D9 records. It is run locally, never as a CI job, because it needs the pinned wheels.

**Identity-freeze gate.** The Experiment 2 approval (its `simulation_code`) is minted only after the **last** merge that
touches the Experiment 2 closure (after W3, and W4 if P11 runs). P02 machinery, P03 and P11 each change that closure,
so an approval minted earlier would be stale. No agent mints it; P10a#2 follows the gate.

## 4. Steps
**P02a (W0, standalone first PR).**

| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| a1 | @orchestrator | Rule 9 plan for P02a | this | plan | |
| a2 | @orchestrator | X-E1 check script, run once offline (this is the step that creates the closing block's C4 tool) | REPRODUCING, approvals | script, log | a1 |
| a3 | @code-hygiene, @adversarial | review | a2 | findings | a2 |
| a4 | @orchestrator | PR to `dev/main` | a3 | PR | a3 |
| C1 | @orchestrator | closing block (standard, every plan) (for P02a, C4 runs the script this PR creates): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | a4 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the P02a PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

**P02 machinery (built and reviewed in W1; held unmerged until P10a#1 has landed, metaplan v2).**

| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | @orchestrator | Rule 9 plan for the machinery | this | plan | P02a |
| 3 | @orchestrator | `pins.py` and the extras-text hashing, with tests | `card.py` | code | 1 |
| 4 | @orchestrator | the `identity.py` additions and the `require_verified` branch | 3 | code | 3 |
| 5 | @orchestrator | configuration skeleton | P01 | json | 1 |
| 6 | @security | clearance; appends a row to `references/security-decisions.log.csv` (approval-gate change) | 3-5 | row | 5 |
| 7 | @code-hygiene, @adversarial | review | 3-5 | findings | 5 |
| 8 | @orchestrator | PR to `dev/main` | 6, 7 | PR | 7 |
| 9 | @orchestrator | **before merging:** wait for P07+P04 to merge; merge `origin/dev/main` again; re-run the closure test and the "`extras=()` pins unchanged" test | P07+P04 merged | log | 8 |
| C1 | @orchestrator | closing block (standard, every plan): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 9 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the machinery merge, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

Pin values (W3, after P01's X1, X2, X3, X8, X10, X18) go in a follow-up commit with their own closing block.
## 5. Files touched
- **create (P02a):** `experiments/exp2/check_exp1_identity_unchanged.py`.
- **create (machinery):**
  - `augment/script/pins.py`;
  - `Projects/AgenticCapital/experiment2/config/experiment2_v0.json` (P03 and P11 edit it);
  - `tests/test_exp2_identity.py`, `tests/test_script_pins.py`.
- **edit:**
  - `augment/script/__init__.py`;
  - `augment/script/card.py` (extras-text hashing);
  - `baseagent/production/identity.py`;
  - `baseagent/production/llm_runner.py` (lines 286-298);
  - `CHANGELOG.md` and `STABILITY.md` (additive bullets: `augment.script.pins`, the new schema and keywords; role
    nouns, not personal names);
  - `references/security-decisions.log.csv` (append only, @security).
- **read:** `REPRODUCING-v1.0.md`, `plan/T5-1-APPROVED-v20.json` and `-v22.json`, `ac_sim02.py`, the tests listed
  in §1.

## 6. Acceptance
- **X-E1 (P02a).** For v20 and v22, the identity composed from the pinned wheel equals the approval's
  `simulation_code`. The `dev/main` identity of `ac_sim02` differs, which is recorded as expected and allowed.
- **The closure** from `baseagent.markets.cda.model` contains the 10 script-harness files. Mutating `script_seams.py`
  or `strategies.py` in a temporary copy changes the Experiment 2 identity, and `require_paid_exp2` refuses.
- **Defaults are unchanged:**
  - `compose_v02` without `schema` gives the same output as before;
  - `require_approval` with the defaults behaves as before (the existing tests pass);
  - with `extras=()`, today's pins are unchanged.
- **Extras' text is pinned.** With a test-declared extra, changing its extractor's source changes `template_sha256`.
- **`require_paid_exp2` refuses** each of these:
  - a draft configuration;
  - a pin mismatch;
  - another Python version;
  - another renderer version;
  - a missing spend cap;
  - an Experiment 1 approval.
- **Unchanged guards.** `HARNESS_FILES` and `PARTS` are unchanged; `test_ac_sim02.py`, `test_failure_labels.py` and
  the full suite pass.
- **Re-merge before the machinery merges.** After P10a#1 has merged (and so P07+P04 and P09), `origin/dev/main` is merged in again, and the
  closure test and the "`extras=()` pins unchanged" test pass on that head.
- **Identity-freeze gate.** No Experiment 2 approval is minted until the last merge touching the Experiment 2 closure.
- **Closing block (standard, every plan).** For P02a, X-E1 is the script this PR creates.
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    each PR (P02a; the machinery; the values commit), with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
- Rule 9.
- `dev/main` by PR.
- @security clearance, with a decisions-log row (C-5 when merged toward `main`).
- **Promotion:** P02a is in P10a#1. **P02 machinery is excluded from the first promotion**; its approval-gate change
  goes to `main` in P10a#2, after the identity-freeze gate.
- The Experiment 1 freeze holds through X-E1.
- No agent creates an approval artifact.
- SemVer: additive.
- D9: approvals and configurations only.
- No paid calls.

## 8. Decisions needed from Jim (and Kevin)
1. **Experiment 2 schema.** (a) a new schema; (b) reuse the 0.2 schema with a key. Default **(a)**.
2. **Pin granularity.** (a) per arm; (b) per seam. Default **(a)**.
3. **Approvers** (named by role). (a) the science owner, the co-investigator and the operator; (b) the science owner
   and the operator. Default **(a)**.
4. **The draws mode in the configuration pin** (P01 X4b). (a) yes, it's a run parameter in the pin record, not in
   `template_sha256`; (b) no. Default **(a)**.
5. **Where the spend cap lives.** (a) in both the approval and the configuration; (b) in the configuration only.
   Default **(a)**.

## 9. Risks
- **Installing the wheel offline** needs the wheel file locally. If it's absent, X-E1 reports "unverified" and fails
  closed.
- **Python 3.14 moves the pins** (item #13).

## 10. Estimate
- K2–3, about 2 sessions (P02a about an hour of it).
- **Metaplan v2 waves:** P02a in W0 (the first code PR). P02 machinery in W1, built in parallel with P07+P04 and merged
  after them; excluded from P10a#1. Pin values in W3, after P01 (X1, X2, X3, X8, X10, X18). Identity-freeze gate after
  W3/W4, then P10a#2.
- It shares `experiment2_v0.json` and `llm_runner.py` with P03 and P11.
- P02a (X-E1) gates P01's prototypes.
- **Rule 9 passes:** P02a has 12 steps (a1–a4 plus C1–C8), so 11 passes through @adversarial and 11 through
  @conflict-auditor; the machinery has 16 (1, 3–9 plus C1–C8), so 15 and 15. Total 52 read-only reviews (the values
  commit adds its own).

## Changes after audit
| Finding | Fix |
|---|---|
| Experiment 1's closure on `dev/main` holds the script files; the wheel was unstated | §1 states the wheels; X-E1 check and acceptance added; the `dev/main` difference is allowed by the 6 November decision |
| `check_choice` adds nothing beyond the identity and `harness.python` | dropped, with the reason; P03 records `tpl` for audit |
| `require_approval` signature unspecified | spelled out, keyword-only, with defaults |
| Extras hashed by name only (`card.py:253`) | extras-text hashing, with a no-move test for `extras=()` |
| No @security log row | step 6 |
| No spend cap per run | added to the approval fields and the configuration |

## Changes after metaplan audit
- Step 2 (X-E1, `experiments/exp2/check_exp1_identity_unchanged.py`) split out as **P02a — standalone first PR** (W0),
  with its own steps a1–a4 and closing block; the rest is "P02 machinery" (W1).
- §6: `require_verified_v02` corrected to `require_paid_exp2`.
- §5: `CHANGELOG.md` and `STABILITY.md` added to the files touched.
- §8 decision 3: approvers named by role, not by person.
- §7, §10: P02 machinery excluded from the first promotion (P10a#1); its approval-gate change waits for P10a#2.
- §4, §6: before the machinery merges, `origin/dev/main` is merged again and the closure test and the
  "`extras=()` pins unchanged" test re-run.
- §3, §6: the identity-freeze gate (the Experiment 2 approval is minted only after the last closure-touching merge).
- §4, §6: the standard closing block (C1–C8) for each PR; §10: Rule 9 pass count.
