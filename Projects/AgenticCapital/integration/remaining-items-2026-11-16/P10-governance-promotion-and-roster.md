# P10: Promote `dev/main` to `main`; adopt `@harness-architect` into the roster

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #10 of REMAINING_ITEMS.md (EV 2) · owner group governance (Jim, @security)*

## 1. Problem and evidence

### (a) Promotion
- **The rule** (`.claude/CLAUDE.md`, the `dev/main` section): a PR into `main`, merged with a merge commit (never a
  squash), with @security C-5 and green CI on the exact head.
- **GitHub compare** `main...dev/main`: **ahead 15, behind 0** (`dev/main` `b2fc4074`, #372; `main` `3dc542cb`).
  The 15 are the script harness (6 commits, `edbbaba2`…`7b309c77`), 5 merges (#367, #371, #372 and two syncs) and 4
  records commits.
- **CI.** No push runs exist on `dev/main`; CI runs on PRs only. The promotion head needs its own run.
- No open PR targets `dev/main`.
- **Log hygiene.** In `references/security-decisions.log.csv` at `b2fc4074`, row 686 (`2026-11-16T20:45:00Z`)
  verifies row 685 (`23:30:00Z`) but carries an earlier time.

### (b) Roster
- **Who's outside it.** `@harness-architect` exists only as `.claude/agents/harness-architect.md`
  (`tools: Read, Grep, Glob`) and is unrostered "until Jim's signed decision". Five more read-only bespoke agents are
  in the same state, all Claude-only:
  - `@d3-expert`;
  - `@data-exploration-expert`;
  - `@ux-designer`;
  - `@abm-methodology-expert`;
  - `@agent-computation-expert`.
- **Precedent** (PR #39 `cade1c5`, 2026-10-07; `workSummaries/daily/2026-10-07.md`): agentteams' gated merge mode
  (gate `adopt-orphans-merge`) ran in a git-less scratch copy, and only the +13 `agents:` lines, the consumed decision
  and the receipt came back.
- **Trust root:** `.github/agents/references/authorized-verify-keys/jim-operator-2026-10.pub.pem`. `op-2026.pub.pem`
  is also present.
- **Signed row:** `.github/agents/references/security-decisions.log.csv`, rows 2 and 4. Scope
  `adopt-orphans-merge`, `effect_grants=agents:<slug>…`, lineage `security-review-roster-fold-in-13`, minted by Jim
  with `agentteams --sign-decision`.
- **Receipt:** `.github/agents/references/adopt-orphans-merge.log.csv`.
- **Clearance:** `references/security-decisions.log.csv:144-145`. Its conditions: a dry run listing exactly the
  slugs; Jim mints the decision in his own terminal; a post-run diff of exactly N appended lines; doctor PASS; DD-30
  stays disabled.
- **A narrower mode now exists.** agentteams `--adopt-only SLUG[,…]` (help text, v1.1.3):
  - no render;
  - it rewrites only the named rows in the `routing_table_rows` fence;
  - it extends `agents:` through the same signed gate where that list exists (Copilot);
  - `--dry-run --json` flags any tool wider than read-only;
  - the slug's file must exist in the target dir.
- **The Claude orchestrator has no `agents:` list.** On Claude, adoption is a routing row only, and its team dir
  holds no `authorized-verify-keys/`.
- **Copilot has no file for these agents.** Its orchestrator has a 39-entry `agents:` list, but no
  `harness-architect` file.
- **Toolchain skew.** `toolchain.lock` pins agentteams v1.1.4. The shared `.venv` has 1.1.0, and the researchteam
  venv has 1.1.3.

## 2. Goal and non-goals
**Goal:**
- (a) one promotion PR, merged with a merge commit;
- (b) the chosen bespoke agents routed by `@orchestrator` under a signed decision.

**Non-goals:**
- deciding whether `dev/main` becomes agentteams' integration branch (open);
- widening any agent's tools (C-3);
- Codex copies (D63);
- deleting `dev/main`.

## 3. Design

### (a) Readiness, then merge
**Two promotions (metaplan v2).**
- **P10a#1** carries the W0–W2 items **except P02 machinery**: P02a, P05, P06, P10b, P07+P04 and P09 (plus P01's
  documents and prototypes PRs if they have merged). P02 machinery's approval-gate change waits for P10a#2.
- **P10a#2** carries P02 machinery, P03 with P02's pin values (W3), and P11 if X4a = tools (W4). It runs only after
  the **identity-freeze gate**: the Experiment 2 approval (`simulation_code`) is minted after the last merge touching
  the Experiment 2 closure. If P11 is skipped (X4a ≠ tools), the freeze and P10a#2 proceed after W3 (M12) alone.
- **Mechanism, open (flagged to the metaplan):** a promotion merges a `dev/main` head with all its ancestors. Since
  P02 machinery merges into `dev/main` in W1, before P09 (W2), excluding it from P10a#1 needs either (i) holding the
  machinery's merge until after P10a#1, or (ii) promoting a head on which it is reverted (re-applied for P10a#2).
  Under either, P10a#1's "0/0 afterwards" check does not hold while (ii) is in force; this plan does not choose.
  **Metaplan v2 resolves this as (i): the machinery is held unmerged until P10a#1 has landed** (Jim may rule (ii) instead).

**Readiness criteria (each promotion):**
1. The plans in that promotion's scope (above) are merged into `dev/main`, and nothing outside its scope is on the
   promotion head.
2. `main` has been synced into `dev/main` if it moved (behind = 0).
3. `tests`, `docs`, `conformance` and `lean-gates` are green on the exact head. A skip counts as a fail, except
   `pinned-guard` and `deploy`.
4. **The row-order anomaly is annotated, never fixed.** An appended correcting row records the true order. Existing
   rows are never edited or reordered.
5. X-E1 passes for v20 and v22 on the promotion head (run locally; log attached).
6. `CHANGELOG.md` and `STABILITY.md` are updated: additive, with `augment.script` marked experimental.
7. **No alignment-only commits.** Check against the alignment bundle
   (`tmp/operator/backups/dev-agenticcapital-alignment-d3ed102f.bundle`): no commit in
   `git rev-list origin/main..<head>` is reachable from `d3ed102f` without being in `origin/main`.
8. **P09 is a hard prerequisite.** P09's exposure gate (`tests/test_public_site_exposure.py`) is green on the
   promotion head.

**Merge.** @security logs a CONDITIONAL PASS naming the head SHA. Jim runs
`tmp/operator/merge-promote-dev-main-<date>.sh`, modelled on `merge-pr371.sh`. The script:
- re-checks the SHA, CI and the row;
- runs `gh pr merge --merge --match-head-commit <sha>`;
- supports `ASSUME_YES` and `CHECK_ONLY`, and reaches GitHub over SSH.

`ASSUME_YES` may answer the merge prompt. `--match-head-commit` and the SHA re-check always stay. Afterwards, verify
0/0 and log a row.

### (b) Adoption
1. **Copilot copy, if P10-Q2 is (b).** Generate it with `build_team.py --interop-from .claude/agents --framework
   copilot-vscode`, as the Codex `ztree-expert` was.
   - Its `tools:` must be exactly `['read','search']`: no fetch, web, edit, execute or MCP.
   - Diff its body against the Claude source. D9 and the Experiment 1 exposure rule must carry into each body.
2. **Toolchain preflight.** Use only the bootstrap venv (`scripts/bootstrap_toolchain.sh`, pinned v1.1.4). Run
   `python3 scripts/lib/agentteams_provenance.py`, which must exit 0. Confirm against agentteams' changelog or tests
   that the three 10-07 minter bugs (log header, lineage, `prev_digest`) are fixed in v1.1.4. **Stop before signing**
   if any of these fails.
3. **Dry run** in a scratch copy:
   `agentteams --description brief.json --framework <fw> --output <dir> --adopt-only <slugs> --dry-run --json`.
   `--adopt-only` is a new mode compared with the 10-07 precedent, so the dry run must show all of the following:
   - it goes through the `adopt-orphans-merge` gate, under the 10-07 conditions;
   - exactly the chosen slugs, all read-only;
   - numstat `+N/−0` on the `agents:` list;
   - only the named rows changed in the routing fence.
4. **@security** logs a CONDITIONAL PASS with the precedent's conditions.
5. **Jim alone** runs `agentteams --output .github/agents --sign-decision SPEC.json`. The spec:
   - `action_reviewed=adopt-orphans-merge`;
   - `effect_grants=agents:<slug>;…`;
   - `derives_from=<clearance id>`;
   - `key_id` per P10-Q4.

   The key stays in `~/.config/agentteams/keys/`. **Every surface needs Jim's signed decision**, Claude routing-only
   adoption included.
6. **The real run** in the scratch copy. Carry back only the `agents:` lines and routing rows, the consumed decision
   and the receipt.
7. Update CLAUDE.md's Project-Specific Rules ("adopted", with the date and receipt). Then run
   `scripts/sync_project_rules.py --write` and `--refresh-index`. PR to `dev/main`.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| a1 | orchestrator | readiness checklist (criteria 1–8), per promotion | §3a | report | P10a#1: P02a, P05, P06, P10b, P07+P04, P09 merged; P10a#2: identity-freeze gate passed |
| a2 | orchestrator | sync PR if needed; append the row-order correcting row | | PR | a1 |
| a3 | orchestrator | open the promotion PR; CI on its head | | PR, SHA | a2 |
| a4 | @security | C-5 row naming the head SHA and **listing what the promotion carries** (P10a#1: P02a, P05, P06, P10b, P07+P04, P09; P10a#2: P02 machinery, P03, P02 values, P11 if run) | SHA | row | a3 |
| a5 | Jim | merge script (`CHECK_ONLY` first) | script | merge commit | a4 |
| a6 | orchestrator | verify 0/0 (or the stated exception, §3a mechanism); row | | row | a5 |
| C1 | @orchestrator | closing block (standard, every plan) (per promotion; for the promotion PR, C1 is criterion 2's sync of `origin/main` into `dev/main`): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | a6 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the promotion PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |
| b1 | Jim | decisions P10-Q2–P10-Q4 | | | |
| b2 | orchestrator | bootstrap venv only; provenance check; confirm the minter fixes; optional Copilot copy (`['read','search']`); dry run | | JSON | b1 |
| b3 | @security | review the dry run; CONDITIONAL PASS | JSON | row | b2 |
| b4 | Jim | `--sign-decision` | spec | signed row | b3 |
| b5 | orchestrator | gated run; carry back; rules sync; PR to `dev/main` | | PR | b4 |
| C1 | @orchestrator | closing block (standard, every plan) (for (b)): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | b5 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the adoption PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
**(a)**
- edit: `references/security-decisions.log.csv`, `CHANGELOG.md`, `STABILITY.md`
- create: `tmp/operator/merge-promote-dev-main-<date>.sh`

**(b)**
- edit:
  - `.github/agents/orchestrator.agent.md`, `.claude/agents/orchestrator.md` (routing fence);
  - `.github/agents/references/{security-decisions,adopt-orphans-merge}.log.csv`;
  - `references/security-decisions.log.csv`;
  - `.claude/CLAUDE.md`;
  - `.github/copilot-instructions.md`, `.goosehints`, `AGENTS.override.md`;
  - `references/agent-surface-matrix.md`;
  - three `memory-index.json` files.
- create (P10-Q2b): `.github/agents/<slug>.agent.md` for each adopted agent.

## 6. Acceptance
**(a)**
- The merge commit on `main` has the reviewed head as its second parent.
- `main...dev/main` is 0/0.
- CI green on that head, linked in the row.
- X-E1 passes for v20 and v22.
- No promotion commit is unique to the alignment branch.
- P09's exposure gate is green on the head.
- The security log diff is append-only: no existing row is changed or moved.
- The C-5 row lists what the promotion carries; P10a#1 carries no P02 machinery; P10a#2 follows the identity-freeze
  gate.

**(b)**
- The diff is exactly N `agents:` lines and routing rows (numstat N/0 on the front matter).
- The receipt row is present, and the decision is consumed.
- `mathagents doctor` PASS, with DD-30 untouched.
- `tests/test_project_rules_projection.py` green.
- `tools:` unchanged. Any new `.github/agents` copy has exactly `['read','search']`, and its body diff against the
  Claude source shows that D9 and the Experiment 1 exposure rule are kept.
- The dry-run JSON shows the `adopt-orphans-merge` gate under the 10-07 conditions.
- The signed decision exists for every surface adopted.

**Both parts**
- **Closing block (standard, every plan).**
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    each PR (each promotion; the adoption PR), with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
- Rule 9 applies to this plan.
- **C-5** for both parts.
- **C-3:** no tools are widened.
- dev/main PR path; merge commit only.
- Only Jim signs, and no agent reads the key.
- Experiment 1 freeze.
- SemVer: additive.
- The operator-script rule.
- D9 binds the adopted agents.
- agentteams fixes go upstream by handoff.

## 8. Decisions needed from Jim
- **P10-Q1. When to promote:** (a) now; (b) in two promotions, in the metaplan's order: P10a#1 after W0–W2 (P02a,
  P05, P06, P10b, P07+P04, P09; not P02 machinery), and P10a#2 after W3 (and W4 if X4a = tools) and the
  identity-freeze gate; (c) at the next release cut. *Recommended: (b).* The open mechanism for excluding P02
  machinery from P10a#1 (§3a) is the orchestrator's to settle in the metaplan.
- **P10-Q2. Surfaces:** (a) Claude routing only; (b) plus a generated Copilot copy and `agents:` entry; (c) plus Goose.
  *Recommended: (b). Goose's `sub_recipes` adoption gap remains.*
- **P10-Q3. Which agents:** (a) `harness-architect` only, (b) all six read-only bespoke agents in one decision.
  *Recommended: (b).*
- **P10-Q4. Key:** `jim-operator-2026-10` (the precedent) or `op-2026`. *Recommended: `jim-operator-2026-10`.*

## 9. Risks
- **The gated run's template merges leak** into the repository. Use a scratch copy and carry back only the allowed
  lines.
- **The 1.1.0 venv may lack `--adopt-only`.** Use the pinned v1.1.4.
- **The minter's 10-07 bugs** (header, lineage, `prev_digest`): confirmed fixed before signing (step 2), or stop.
- **A delayed promotion PR grows large.** Don't let it age past a release.
- A moved head is refused by `--match-head-commit`.

## 10. Estimate
- (a) K 1, about 1 h plus CI. (b) K 2, about 3 h plus Jim's signing.
- **Metaplan v2 order:** P10b in W0. P10a#1 after W0–W2 (P09 last), excluding P02 machinery. P10a#2 after W3/W4 and
  the identity-freeze gate; if P11 is skipped (X4a ≠ tools), after W3 (M12) alone.
- **Rule 9 passes:** each promotion has 14 steps (a1–a6 plus C1–C8), so 13 passes through @adversarial and 13 through
  @conflict-auditor, twice (52 reviews); (b) has 13 steps (b1–b5 plus C1–C8), so 12 and 12 (24). Total 76 read-only
  reviews.
- P08 is independent of this plan.

## 11. Changes after audit
| # | @security condition | how v2 meets it |
|---|---|---|
| 1 | never "fix" the log's row order; append a correcting row | §3a criterion 4; step a2; §6 append-only check |
| 2 | promotion head has no commits unique to the alignment branch | §3a criterion 7; §6 |
| 3 | P09's gate green on the promotion head; P09 a hard prerequisite | §3a criterion 8; step a1; §10 |
| 4 | every surface needs Jim's signed decision | §3b step 5; §6 |
| 5 | `--adopt-only` dry run shows the gate, the 10-07 conditions, `+N/−0`, and only the named rows | §3b step 3; §6 |
| 6 | new copies get exactly `['read','search']`, diffed against the Claude source; D9 and exposure rule carried | §3b step 1; §6 |
| 7 | minter bugs confirmed fixed in v1.1.4; `agentteams_provenance.py`; bootstrap venv only | §3b step 2; step b2 |
| 8 | `ASSUME_YES` may answer the merge prompt; keep `--match-head-commit` and the SHA re-check | §3a merge |

## Changes after metaplan audit
- Local decision ids renamed D1–D4 → P10-Q1–P10-Q4 (all references, incl. "D2b" and "D2–D4"); D9 and D63 unchanged.
- "Experiment 1 identity diff empty" (§3a criterion 5, §6) replaced by "X-E1 passes for v20 and v22".
- §3a: two promotions. P10a#1 = the W0–W2 items excluding P02 machinery; P10a#2 after the identity-freeze gate; if P11
  is skipped (X4a ≠ tools), the freeze and P10a#2 proceed after W3 (M12) alone.
- Step a4: the C-5 promotion row lists what each promotion carries.
- P10-Q1 rewritten to the metaplan's order.
- §3a flags an open mechanism: excluding P02 machinery from a dev/main promotion when P09 merges after it needs a held
  merge or a revert; not chosen here.
- §4, §6: the standard closing block (C1–C8) per promotion and for (b); old b6 folded into C7; §10: Rule 9 pass count.
