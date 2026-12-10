# Plan: integrating each new Lean version into baseAgent's governance agents and documentation

**For:** Jim, as operator, and `@orchestrator`, which runs each pass. Kevin decides the timing of an instance bump
(D9).
**Status:** standing procedure, adopted 2026-10-05. Run one pass per update.
**Rules it applies:** `.github/agents/references/lean-version-governance.reference.md` (R1–R10, P1–P4).
**Background:** `docs/lean-toolchain-dual-version.report.md`.

**Dispatch:** orchestrator-mediated (`.claude/CLAUDE.md`, "mathAgents proof pipeline"). `@orchestrator` (in
Claude Code, the top-level session) dispatches every agent step below, and each agent returns to it.

**Who runs what:**
- **Jim (operator):** every install, sync, bump script and cross-repository command, and every G-FID or G-AX
  decision.
- **Agents:** only what their `tools:` grant and command limits allow:
  - `@axiom-auditor` runs only the `mathagents run …` gates;
  - `@lean-prover` runs `lake` against Lean files and edits proofs;
  - `@technical-validator` only reads and searches.

## 1. What counts as an update

A Lean version reaches baseAgent in three separate ways. Each one can leave agents or documentation pointing at the
wrong version, so each gets a pass through this plan.

| Kind | What changes | Who decides | Phases |
|---|---|---|---|
| **A. The harness supports a new version** | mathAgents moves its own pin, or verifies its gates on another release | mathAgents maintainers | 0, 1, 5, 6 |
| **B. baseAgent moves the mathAgents pin** | the `proofs` pin in `pyproject.toml`, and the agent files `mathagents sync` renders | Jim | 0, 2, 5, 6 |
| **C. The instance changes Lean version** | `Projects/AgenticCapital/lean/{lean-toolchain, lakefile.toml, lake-manifest.json}`, and proofs | Kevin decides the timing; Jim signs | 0, 1, 2 if needed, 3, 4, 6 |

**Ordering:**
- **C needs A.** The harness must have verified the target before the instance moves to it (gate 3.0).
- **C needs B** when the installed mathagents version hasn't verified the target. Phase 2 then finishes first.
- **For kind C, the Phase 5 work goes in the bump pull request** (step 4.4), as R10 requires. For A and B,
  Phase 5 is a pull request of its own.

## 2. Phases

### Phase 0: Intake

- **Who:** `@orchestrator`.
- **Steps:**
  1. Open `tmp/by-week/YYYY-Www/lean-<version>-<kind>.plan.md` and `.steps.csv` from the template in §4.
  2. Create a branch.
  3. Record the current pin (P1 to P4) and the target version.
  4. Run `mathagents status`.
     - Exit 3, or `mathagents` not installed, means no gate can run.
     - Kinds B and C stop there.
     - A kind-A pass may continue with its documentation work.
- **Exit:** the plan exists, with both versions and the kind of update recorded.

### Phase 1: Harness readiness (kinds A and C)

The work happens upstream, in mathAgents. baseAgent only checks that it has been done.

- **Who:** `@repo-liaison` reads mathAgents and confirms:
  1. **Gates verified.** A mathAgents tag records G-KERNEL, the name index and G-NAME passing on the target
     version.
  2. **Templates.** The Lean templates, `scripts/lean/AxiomAudit.lean` and `NameIndex.lean`, have run on the
     target.
  3. **Version-specific messages.** The `sorry`-warning pattern in `proof_integrity.py` still matches the target's
     wording. Check this whenever Lean changes a diagnostic.
  4. **Upgrade tools.** `scripts/toolchain_bump/` has been tested against the target.
  5. **`lean_docs` and agent changes.** Check whether the tag ships `mathagents run lean_docs`, and what it
     changes in the agents' grants (as of 2026-10-05, `feat/agent-conformance-lean-version` drops `agent` from six pipeline agents,
     and D38 on `feat/researcher-agents` removes `edit`, leaving the orchestrator to write). Plan the reference and the step assignments to match.
  6. **H6 status.** An H6 item counts as shipped only once it is in the tag baseAgent pins and has been re-rendered
     here. "G-KERNEL checks the version that ran" shipped in v0.2.4 (LV1); the R5 manual check is now a cross-check.
- **Exit:** a mathAgents tag that verifies the target, or a recorded finding. A finding blocks kind C.

### Phase 2: Pin move and agent-text check (kind B)

- **Who:** Jim runs the commands; `@security` clears them first; `@technical-validator` checks.
- **Steps:**
  1. **Move the pin.** Follow `docs/mathagents-integration-startup.md` §10, and add a health check:
     - move the `proofs` pin;
     - `pip install -e ".[proofs]"`;
     - `mathagents sync`, review the dry run, then `mathagents sync --write`;
     - run `mathagents doctor`, which §10 doesn't list.
  2. **The agent copies.** Since v0.2.3, `mathagents sync --write` renders and locks every configured surface
     (`[agents] surfaces`; Claude, Goose and Codex since v0.2.5). Never derive them by hand. Goose and Codex are
     generated but not operational (`.claude/CLAUDE.md`).
  3. **Re-run G-KERNEL on the instance's current, unchanged version** (`@axiom-auditor`). This shows the new
     harness still works on the current pin. Apply R5: `toolchain_pin` and `lean_version` must agree.
  4. **Scan for version text.** Since mathagents v0.2.4, `mathagents doctor` warns about any Lean version in an
     exported agent or vendored doc that isn't the pin (a line marked `<!-- harness-pin -->` is exempt).
     `@technical-validator` reads the warnings. For each one, Jim or `@primary-producer` files it upstream (R9) and
     never hand-edits it.
  5. **Retire fixed rows.** For an H6 item now shipped in the pinned tag, remove its "Known misleading texts" row.
- **Exit:**
  - `doctor` passes;
  - G-KERNEL passes on the current pin;
  - both agent copies are current;
  - every hit from the version-text scan is resolved or logged.

### Phase 3: Instance trial (kind C)

The steps follow mathAgents' upgrade wave (its `docs/lean-toolchain-upgrade.md` §3). Since v0.2.4 the tools ship in
the wheel as `mathagents bump {trial,statement-types,statement-drift}`, so no mathAgents checkout is needed.
`bump trial` refuses a `--to` inside the instance or its repository. The script names below are what those
subcommands run.

| Step | Who | Action |
|---|---|---|
| 3.0 | Jim | **Gate.** Record Kevin's timing decision (D9). Confirm Phase 1 passed, and Phase 2 too if kind B applied. Get `@security` clearance, logged in `references/security-decisions.log.csv`, for running mathAgents tooling against baseAgent (a cross-repository action, C-5). Nothing below starts without this. |
| 3.1 | Jim, then `@lean-prover` | Jim runs `bump_trial.sh --from Projects/AgenticCapital/lean --to <new dir> --tag <target>`, which works on a copy and never on the instance. `@lean-prover` proposes proof-local fixes as text; its write grant covers only the instance's `lean/AgenticCapital*` sources, not a copy. Jim applies them in the copy, rebuilds, and collects them as one patch. |
| 3.2 | `@orchestrator`, `@axiom-auditor` | On the trial: the orchestrator runs the recording G-KERNEL with R5 (`check_proof_integrity`) and `build_name_index` (D41, v0.2.7); `@axiom-auditor` runs G-NAME and compares declaration and theorem counts with the current report. |
| 3.3 | Jim | Run `statement_types.py dump` on **both** an old-version build and the trial, then `compare`. Run `statement_drift.py --lean-dir <trial>/lean --old <current> --new <target> --out drift.json`. Both must finish. An unfinished comparison blocks the bump. |
| 3.4 | `@fidelity-auditor` | An advisory back-translation of every statement flagged in 3.3. |
| 3.5 | Jim (operator only) | **Gate (human policy).** The gates don't lapse G-FID approvals on a bump: approvals are keyed to `statement_fingerprint`, which stops at the Mathlib boundary. So, by policy, Jim re-approves each dossier's G-FID. From mathagents v0.2.4, a `toolchain_pin` stamp on approvals makes any approval that wasn't re-approved visible as a `validate_dossier` warning. For a flagged statement whose meaning changed: re-approve it, or, if the statement itself has to change, open a G-AX record (the upgrade guide's rule). No agent writes either. Then `mathagents run validate_dossier --require-fid <slug>` must exit 0 for every dossier on the trial. |

**Exit:** the trial passes G-KERNEL; the meaning check has finished; every G-FID decision for the new version is
recorded.

### Phase 4: Apply, gated before the merge (kind C)

Every check runs on the bump branch. The merge comes last.

| Step | Who | Action |
|---|---|---|
| 4.1 | Jim | On the bump branch (never `main`), apply the patch, `lean-toolchain`, the lakefile `rev` and `lake-manifest.json`. Run `lake exe cache get`. |
| 4.2 | `@orchestrator`, `@axiom-auditor` | On the branch: the orchestrator runs the recording G-KERNEL, where R5 must show the target in both `toolchain_pin` and `lean_version`, and `build_name_index` (D41, v0.2.7); `@axiom-auditor` runs G-NAME on every dossier and narration and `validate_dossier`. |
| 4.3 | `@lean-informalization` | Re-check every `[Lean: …]` binding in `Projects/LeanProofNarration` and `Projects/AgenticCapital`. Re-narrate only what 3.5 found had changed meaning. |
| 4.4 | `@primary-producer` | Do the Phase 5 documentation work in the same branch. |
| 4.5 | `@technical-validator`, then `@git-operations` | Check the 4.4 documentation changes against disk. Then open the pull request: CI (`lean-gates.yml`) must pass on it. The cache key follows `lean-toolchain`, so the first run builds a fresh toolchain cache. |
| 4.6 | `@security` | Clear the merge once 4.2–4.5 and the close-out reviews (6.1, 6.2) pass. Log it. |
| 4.7 | `@git-operations` | Merge with a merge commit, no force. |

**Exit:** merged, with G-KERNEL, G-NAME, the dossier validator and CI all passing on the target before the
merge.

### Phase 5: Documentation and agent guidance (every kind)

- **Who:** `@primary-producer` edits; `@technical-validator` checks each change against disk.
- **Steps:**
  1. **Version register:** the harness publishes it (`references/verified-toolchains.json`; `mathagents status`
     shows the pin against it). If a new version was verified here, send the evidence upstream so mathAgents can
     add an entry. Record the instance's own adoption in the report addendum.
  2. **Version texts** (kind C), via R10's list:
     - the startup guide;
     - `STATUS.md`;
     - `lean/README.md`;
     - the `.claude/CLAUDE.md` toolchain lines;
     - rule 11 of `.github/copilot-instructions.md`;
     - `@lean-informalization`'s notes, in both copies.
     Find them by searching for `v4\.[0-9]+\.[0-9]+`, and update each to the new pin.
  3. **Report addendum.** Add a dated section to `docs/lean-toolchain-dual-version.report.md` covering the new
     version, evidence and gaps. Don't rewrite the earlier text.
  4. **"Known misleading texts"** in the reference: add or retire rows from Phase 2.
  5. **Each machine** that runs `@engine-advisor`: Jim re-runs `mathagents run probe_machine`.
     `.machine/profile.json` isn't committed.
- **Exit:** the version search finds no stale instance version outside dated history sections.

### Phase 6: Close-out (every kind)

1. `@adversarial`, then `@conflict-auditor`, over every changed file. For kind C this runs on the bump branch,
   before the merge (4.6 depends on it).
2. `@work-summarizer` appends to `workSummaries/daily/YYYY-MM-DD.md`.
3. `@repo-liaison` adds anything for mathAgents to the open handoff in `references/handoffs/to-mathagents/`.
4. For A and B: `@security` clears the commit, push and merge, and `@git-operations` merges with a merge commit,
   no force. For C this happened in 4.6–4.7.

## 3. Standing checks between updates

These catch drift that arrives without a planned update.

- **On every `mathagents sync`:** run Phase 2, steps 2 and 4.
- **On every new dossier or narration:** R1 and R6 apply, so the stamp must match the pin.
- **On every `@technical-validator` check of Lean work:** a version claim is checked against P1–P4 (R2).

## 4. Template steps CSV

Copy it into `tmp/by-week/YYYY-Www/lean-<version>-<kind>.steps.csv`. Delete the rows for phases the kind skips
(§1).

```csv
step,agent,action,inputs,outputs,status,notes,depends_on
0.1,orchestrator,Open plan + branch; record pin P1-P4 and target; mathagents status,pin files,plan; steps.csv,pending,exit 3 stops B and C,
1.1,repo-liaison,Confirm a mathAgents tag verifies gates + templates + sorry wording + bump tools on target; H6 status,mathAgents tag,readiness finding,pending,kinds A and C; a finding blocks C,0.1
2.1,security,Clear pin move,diff,log row,pending,kind B,0.1
2.2,operator,Move proofs pin; pip install; mathagents sync (dry run then --write); doctor,pyproject.toml,synced agents + lock,pending,Jim,2.1
2.3,operator,Re-derive .claude/agents copies (Claude only) with agentteams --interop-from,.github/agents,.claude/agents,pending,Goose/Codex deferred,2.2
2.4,axiom-auditor,G-KERNEL on current pin with R5,instance,latest.json,pending,,2.3
2.5,technical-validator,Version-text scan (Grep) of both agent surfaces; route per R9,agent files,findings,pending,,2.3
3.0,operator,GATE: record Kevin's timing decision; confirm 1.1 (and 2.4 if B); security clearance for cross-repo tooling,decision; 1.1; 2.4,log row,pending,kind C,1.1
3.1,operator; lean-prover,bump_trial.sh on a copy (Jim); lean-prover proposes proof-local fixes as text; Jim applies + builds one patch,instance lean/,trial dir; patch,pending,,3.0
3.2,orchestrator;axiom-auditor,orchestrator: recording G-KERNEL (R5) + build_name_index (D41); auditor: G-NAME on trial; compare counts,trial,reports,pending,,3.1
3.3,operator,statement_types dump old+new and compare; statement_drift,both builds,tsv; drift.json,pending,must finish,3.1
3.4,fidelity-auditor,Advisory back-translation of flagged statements,3.3,notes,pending,,3.3
3.5,operator,GATE: G-FID re-approval for every dossier (G-AX if a statement must change); validate_dossier --require-fid passes,3.2; 3.4,records,pending,operator only,3.2;3.4
4.1,operator,Apply patch + pin files on bump branch; lake exe cache get,patch,branch,pending,never on main,3.5
4.2,orchestrator;axiom-auditor,On branch: orchestrator recording G-KERNEL (R5: target in both fields) + build_name_index (D41); auditor G-NAME + validate_dossier,branch,reports,pending,,4.1
4.3,lean-informalization,Re-check [Lean: ...] bindings; re-narrate changed meaning only,narrations,findings,pending,,4.2
4.4,primary-producer,Phase 5 docs in the same branch (register; R10 texts; report addendum; misleading texts),steps above,doc changes,pending,,4.2
4.5,technical-validator; git-operations,Check doc changes vs disk + version scan clean; open PR; CI must pass,4.4,verdict; PR,pending,,4.4
4.6,security,Clear merge after 4.2-4.5 + CI + close-out reviews,PR,log row,pending,,4.3;4.5;6.2
4.7,git-operations,Merge (merge commit; no force),PR,merged,pending,,4.6
5.1,primary-producer,(Kinds A and B) Phase 5 docs,findings,doc changes,pending,,1.1;2.5
5.2,technical-validator,(Kinds A and B) check doc changes vs disk,5.1,verdict,pending,,5.1
6.1,adversarial,Presupposition review,all changed files,findings,pending,kind C: on the bump branch before 4.6,4.5;5.2
6.2,conflict-auditor,Close-out consistency check,all changed files,verdict,pending,,6.1
6.3,work-summarizer,Daily summary,plan,workSummaries entry,pending,kind C: after 4.7,6.2
6.4,security,(Kinds A and B) clear commit + push + merge,diff,log row,pending,,6.3
6.5,git-operations,(Kinds A and B) commit; push; PR; merge,branch,merged,pending,no force,6.4
```
