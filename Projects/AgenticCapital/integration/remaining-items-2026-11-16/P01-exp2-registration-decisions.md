# P01: Experiment 2 registration decisions (Jim and Kevin)

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #1 of REMAINING_ITEMS.md
(EV 16) · owner group E (Experiment 2)*

## 1. Problem and evidence
**Experiment 1's pins (common to P01, P02, P03 and P11).** Experiment 1 is closed
(`Projects/AgenticCapital/integration/decisions-2026-11-06-exp1-closed-and-2.0.md:1-18`). Each cohort ran the wheel
its own configuration pins, v16–v22 → `v0.2.3`–`v0.2.9` (`experiment1/REPRODUCING-v1.0.md:25-33`). The rules'
"v0.2.7 pin" is v20's (`c0ee5518`); the last is v22 → `v0.2.9` (`6fac2e35`, `config/experiment1_v22.json` `harness`).
Reproduction runs from the tag `exp1-v1.0` and those wheels, never from `main` (REPRODUCING:8).

None of those tags contains `augment/script/*`, `script_seams.py`, `script_trader.py` or `script_mode.py`:
`git ls-tree` on `v0.2.7` and `v0.2.9` lists nothing. Even so, `ac_sim02.py:102` imports
`baseagent.markets.cda.model`, so on `dev/main` Experiment 1's 0.2 closure already contains the script files (#367).
That makes **Experiment 1's identity on `dev/main` differ from every pinned one, which is expected and allowed**:
Jim's 6 November decision says reproduction uses the pinned wheel (decisions doc, lines 34-38). The check that guards
this, **X-E1** (`experiments/exp2/check_exp1_identity_unchanged.py`), belongs to **P02a**, a standalone first PR in
W0; this plan owns no part of it. X-E1 checks that the identity composed from the pinned v20 and v22 wheels still equals the
`simulation_code` in those cohorts' approvals.

**What is still open.**
- `EXPERIMENT2_HARNESS.md:22-45` lists 11 open items.
- The proposal §4 (`experiment1/proposals/SCRIPT_PROMPT_PROPOSAL_2026-10-27.md:247-347`) and conformity phase 2
  (`CONFORMITY_PLAN.md:211-224`) add the validity items.

**Code facts the decisions depend on.**
- `cda.zi` declares no extras (`baseagent/markets/script_seams.py:55-80`).
- Script mode refuses information views (`baseagent/markets/cda/model.py:148-150`).
- The template hash covers extras by **name only** (`augment/script/card.py:253`), so extras' text needs hashing (P02).
- `draws` is not in the template hash (`card.py:248-255`).
- The objective is `trader.surplus`, which **resets every period** (`script_seams.py:74`;
  `EXPERIMENT2_HARNESS.md:38-39`). The card states no horizon.
- The 8-token output cap hurt code-shaped replies (proposal §4.4, lines 289-293).
- Aligned draws have been tested per decision only (`EXPERIMENT2_HARNESS.md:16`).

## 2. Goal and non-goals
**Goal:** every decision recorded, with a decider and a date, and a registration draft that P02, P03 and P11 can
implement.

**Non-goals:**
- no change to the seam's default card;
- no model calls;
- no change to Experiment 1.

## 3. Design
**Deliverables:**
- `experiment2/registration/DECISION_MEMO_2026-11.md`: neutral options for the science items; defaults only for the
  engineering ones.
- `REGISTRATION_SPEC_DRAFT.md`: the skeleton of the registration draft. It has sections for:
  - the purpose and target patterns (**E-DOC-04**: the question and the patterns the model must reproduce);
  - the arms;
  - the information criterion;
  - pins;
  - outcomes and analysis;
  - sensitivity (**E-PAR-01**: which parameters vary, such as Q, worlds and the sampling settings, and how);
  - screens;
  - diagnostics;
  - spend;
  - "never pooled with Experiment 1".
- `decisions.csv`.

**Decision mechanism.** Jim answers in the session. Kevin's answer counts when Jim relays it, naming its date and
channel, or when it carries an Ed25519 signature. Paid-run approvals list a **spend cap per run**.

**Offline prototypes.** They run only if X2, X3, X7 or X8 lean "yes", and are **gated on X-E1 having landed** (P02a)
before any edit to `script_seams.py`:
- extras extracted from code;
- the `cda.zi.neutral` and `cda.zi.reversed` variants, each with its own pin;
- `experiments/exp2/comprehension_battery.py`;
- `experiments/exp2/index_misreads.py`;
- `experiments/exp2/probe_crn_divergence.py`. It compares the plain twin with the script arm under a stub model, on
  seeds 0–29, and reports `first_divergence_step` and `matched_share` per draws mode.

### Decisions
S marks a science item (Kevin's; options neutral, no agent default). E marks an engineering item (default given).

| id | kind | Question | Options | Evidence |
|---|---|---|---|---|
| X1 | S | Arms | ZI-C and ZI-U script arms against their rules (2×2) / add mixed populations / ZI-C only | A1 (§4.1); cost |
| X2 | S | Tier B computed consequences | an extra and its own arm (a *new* contrast, not C7, §4.9) / later registration / drop | extras prototype |
| X3 | S | Market rules stated | none (§4.2) / an extra in the X2 arm / in every arm | §4.2 against §4.3 |
| X4a | S | Tools (a treatment) | off / on (P11) / both as arms | battery design; P11 cost |
| X4b | S+E | Draws (a design device, not a treatment) | aligned: common random numbers and `matched_rule` / live: the October battery's semantics. Neither is an Experiment 2 default: Jim's live default is the *framework's* default, not a choice for this registration. One consideration (the methodologist's argument): aligned draws pair each script decision with the rule's on the same stream, which sharpens the arm contrast; live draws keep the arm's own stream and the battery's comparability. Recorded in run parameters, not in `template_sha256` | `probe_crn_divergence.py` |
| X5 | S | Objective | `surplus` (resets each period; stated as such in the registration) / wealth across periods (new text, new pin) | horizon not shown (§4.2) |
| X6 | S | Comprehension gate | a gate before paid runs with a pass rule fixed in advance / diagnostic only. Cost: excluding models narrows generalisation to models that read code. Gate states are disjoint from run states. Re-gate if X10 changes the wording | §4.6; battery |
| X7 | S | Contamination probe | a neutral-identifier variant, reported per model (the model × variant interaction) / none | §4.5 |
| X8 | S | Position diagnostic | a reversed menu (its own pin), with the sign test restated for price replies: per state, the sign of (reply's menu rank under the reversed order − rank under the original order) / none | §4.8 |
| X9 | E | Screens | **default:** new screens keyed to `template_sha256` (the prose screens don't transfer) | `EXPERIMENT2_HARNESS.md:33-34` |
| X10 | S | Wording | freeze after the gate / revise first | gate |
| X11 | E | Index misreads | **default:** report, per arm and model, the share of usable replies that equal a menu price that is also a valid index | `EXPERIMENT2_HARNESS.md:44-45` |
| X12 | S | Roster and spend | the manifest roster / a subset that passes X6; the spend cap per run is Jim's | `manifest_preflight.py --pricing-check` (offline) |
| X13 | S | Unit of analysis | the run is the replicate (decisions nest in the run) / other | E-catalogue OUT items |
| X14 | S | Primary outcomes and analysis | efficiency per period / price path / no-quote rate. Also to fix: warm-up handling; the denominator with no-quotes; intention-to-treat for unusable replies | §4.4; E-DOC-04 |
| X15 | S | Replications and power | the minimum detectable effect; a planning pilot on fresh seeds (never Experiment 1 seeds) | §4.9 |
| X16 | S | Multiplicity | one primary family, the rest exploratory / a correction across all | — |
| X17 | S | Stopping rules | fixed counts; a rule for truncation by budget or rate limit (complete blocks only / report partial) | Experiment 1's reserve practice |
| X18 | S | Sampling | temperature; the snapshot or provider; the output-token cap (8 / larger for code-shaped replies) | §4.4; E-PAR-01 |
| X19 | S | Run order | randomized and interleaved across models and arms (against model-by-time confounding) / blocked | — |
| X20 | S | Controls | an obedient exact-replay control re-run under the registered pins / a minimal-harness placebo returning the rule's own value through the mediated path / random and informed controls | parity tests (`tests/test_script_seams.py`) |

**What each decision blocks:**
- **P02** waits on X1, X2, X3, the X8 variants, X10 and X18, and on hashing the extras' text.
- **P03** waits on X4b, X5, X13, X17, X19 and the X20 placebo.
- **P11** waits on X4a, X15 and X18.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | @orchestrator | Rule 9 plan and CSV | this | plan | |
| 2 | @abm-methodology-expert | validity notes for X6–X8 and X13–X20 (read-only) | §1 | text | 1 |
| 3 | @primary-producer | memo, spec skeleton, `decisions.csv` | 2 | files | 2 |
| 4 | @orchestrator | prototypes, after P02a (X-E1) has landed | leanings | code, goldens | 3, P02a |
| 5 | @adversarial, @conflict-auditor | audit | 3, 4 | findings | 3 |
| 6 | Jim, Kevin, John | decide, by the mechanism above | memo | `decisions.csv` | 5 |
| C1 | @orchestrator | closing block (standard, every plan): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 6 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before each PR this plan opens (the documents PR; the prototypes PR), log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- **create:**
  - `Projects/AgenticCapital/experiment2/registration/{DECISION_MEMO_2026-11.md,REGISTRATION_SPEC_DRAFT.md,decisions.csv}`;
  - (optional) `experiments/exp2/{comprehension_battery,index_misreads,probe_crn_divergence}.py`;
  - `tests/test_exp2_offline_tools.py`.
- **edit (optional prototypes, gated on P02a):**
  - `baseagent/markets/script_seams.py` (the extras and the `cda.zi.neutral` / `cda.zi.reversed` variants are
    declared and registered there);
  - `tests/test_script_seams.py`;
  - new golden folders under `tests/golden/script_cards/` (one per variant), written by `python -m augment.script
    check --write`;
  - the regenerated `docs_src/guides/_generated/script-seams.md` (`python -m augment.script docs`).
- **not edited by the prototypes:** `augment/script/card.py` and `augment/script/__init__.py`. `ScriptSpec.extras`
  (`card.py:103`) and `render`'s extras loop (`card.py:285-286`) already support declared extras; hashing their text
  is P02 machinery's change, not this plan's.
- **read:** `card.py`, `decide.py`, `model.py`, the proposal, `CONFORMITY_PLAN.md`, `EXPERIMENT2_HARNESS.md`,
  `REPRODUCING-v1.0.md`, the 6 November decisions.

## 6. Acceptance
- Every one of X1–X20 is decided, or deferred with a reason, with its decider and date. No `TBD` remains for X13–X20.
- The registration draft covers E-DOC-04 and E-PAR-01.
- Any prototypes:
  - pass X-E1 (run locally, as in the closing block);
  - keep the default `cda.zi` pins unchanged;
  - give each variant its own pin;
  - pass the goldens, the transformation check and the full suite.
- The probe reports `first_divergence_step` and `matched_share` for both draws modes (offline).
- **Closing block (standard, every plan).**
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    each PR this plan opens, with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
- Rule 9.
- Prototypes reach `dev/main` by PR.
- D9: no Experiment 1 outcomes are cited; the misread metric runs on fixtures.
- No paid calls.
- Kevin owns the science; a paid run needs the D26 approval with a spend cap per run, and Jim's go for each run.

## 8. Decisions needed from Jim (and Kevin)
- X1–X20 above.
- Jim, engineering: may prototypes start before Kevin's answers? (a) yes, offline, by PR, gated on P02a (X-E1);
  (b) no.
  Default **(a)**.

## 9. Risks
- **Decisions stall.** P02 and P03 parameterize on the `llm_script` options meanwhile.
- **Tier B can't be extracted as code.** X2 then falls to "later".
- **Gate exclusion biases the roster.** This is stated in X6.
- **Pins move with Python** (item #13).

## 10. Estimate
K3, about 3 sessions of documents plus 2 of prototypes. **Metaplan v2 wave:** phase 1 (memo to Kevin, engineering
questions to Jim) is in W0. The prototypes wait for P02a (X-E1) and land on their own branch; they gate parts of P02,
P03 and P11, as mapped above.
- **Rule 9 passes:** 14 steps including the closing block C1–C8, so 13 passes of the remaining steps through @adversarial and 13 through @conflict-auditor (26 read-only reviews), one after each step but the last.


## Changes after audit
| Finding | Fix |
|---|---|
| Experiment 1's closure on `dev/main` already holds the script files (`ac_sim02.py:102`); the wheel was unstated | §1 states the v16–v22 → v0.2.3–v0.2.9 mapping and that no tag has the script files; X-E1 is defined; prototypes are gated on it |
| Agent defaults on science items | Science items (S) have neutral options; defaults only for X9 and X11 and the engineering question in §8 |
| Missing unit, outcomes, power, multiplicity, stopping, sampling, order, controls | X13–X20 added |
| Tools and draws were conflated | X4a (treatment) and X4b (design device, both views, recorded in run parameters); probe specified |
| F5: extras are hashed by name | stated in §1; P02 hashes their text |
| X8 sign test assumed indices; the variant was unpinned | restated for price replies; the variant has its own pin |
| X6 cost and leakage | generalisation cost stated; disjoint states; re-gate on wording change |
| Surplus reset not stated | stated in §1 and X5 |
| Contamination interaction | per model, the model × variant interaction |
| Ids collided with D9 and D26 | renamed X1–X20 |
| Decision mechanism | Jim in session; Kevin relayed with date and channel, or signed |
| E-DOC-04, E-PAR-01 | added to the registration draft |
| Blocking map | added |
| Spend cap per run | added to the approvals |

## Changes after metaplan audit
- X-E1 belongs to P02a (the standalone first PR, W0); every ownership claim for it removed from this plan (§1, §3,
  steps, §8, §10).
- X4b: the "recommended by @abm-methodology-expert" default removed. Options are neutral; Jim's live default is
  stated as the framework's default, not an Experiment 2 default, and the methodologist's argument is given as one
  consideration.
- §5: the prototypes' files listed accurately: `script_seams.py`, `tests/test_script_seams.py`, new golden folders and
  the regenerated seam page; `card.py` and `__init__.py` are not edited by the prototypes (`card.py:103,285-286`
  already support extras).
- §4 and §6: the standard closing block (C1–C8) added; the old step 7 (daily summary) folded into C8.
- §10: metaplan v2 wave (phase 1 in W0) and the Rule 9 pass count.
