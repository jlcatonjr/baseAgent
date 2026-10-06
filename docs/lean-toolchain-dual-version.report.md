# How baseAgent's agentic infrastructure supports Lean v4.34.1 and v4.32.1

**For:** Jim, Kevin and John, and any agent that works on baseAgent's Lean proofs.
**Date:** 2026-10-05.
**Scope:**
- mathAgents is pinned in `pyproject.toml` at commit `ec704b5` (tag `v0.2.1`).
- baseAgent's proof instance is `Projects/AgenticCapital`.
- Every claim below is checked against a file named next to it. Paths in the mathAgents repository are read at
  `ec704b5`.

**Companions:**
- `.github/agents/references/lean-version-governance.reference.md` gives the agent rules that follow from this
  report.
- `docs/lean-version-update-integration.plan.md` is the procedure for each further Lean version.

## Terms

| Term | Meaning |
|---|---|
| **harness** | mathAgents: its checking scripts (the gates), its pipeline agents, and its own Lean library |
| **instance** | a project directory the harness checks. In baseAgent: `Projects/AgenticCapital`, with Kevin's ZIT proofs in `lean/` |
| **gate** | a harness script that issues PASS or FAIL. G-KERNEL builds the proofs and replays them in Lean's kernel. G-NAME checks that every cited `[Lean: name]` exists. G-BLUEPRINT checks a proof plan's names. |
| **pin** | the exact Lean release and Mathlib commit a project builds with |
| **elan** | Lean's version manager. It installs toolchains and picks one per directory. |
| **D8, D9** | decisions in the instance's charter, `Projects/AgenticCapital/docs/charter/03-decisions.md` |
| **H5, H6** | items in `references/handoffs/to-mathagents/2026-10-05-integration-followups.md` |
| **wheel** | the installable `mathagents` package, as opposed to a checkout of its repository |

## 1. Summary

Two Lean versions are in play, one per repository:

| Repository | Lean and Mathlib | Mathlib commit | Source |
|---|---|---|---|
| mathAgents (the harness, and its own Lean library) | **v4.34.1** | `d13f23b` | mathAgents `lean/lean-toolchain`, `lean/lake-manifest.json` |
| baseAgent, `Projects/AgenticCapital` | **v4.32.1** | `520045a` | `Projects/AgenticCapital/lean/lean-toolchain`, `lake-manifest.json` |

**The gates don't hard-code a Lean version.** Each gate reads the version from the instance it checks, when it
runs. elan then supplies that toolchain, and the gate stamps the version on its report. One installed
`mathagents` therefore serves both repositories, each at its own pin.

**"Supports both" has limits.**
- The design is version-agnostic, but it has been verified on exactly these two versions. A third may work;
  nothing yet shows that it does.
- The gate records the version that actually ran, but doesn't check it against the pin (§2.2). An elan override
  on a machine could make a gate run on the wrong version without failing.

**Moving baseAgent's instance from one version to the other is a reviewed upgrade, not a routine change** (§4).

**Where agents can still be misled:** a few instruction texts name a version as fixed, and one of them is wrong
for baseAgent (§5). The companion reference sets the rules that keep agents on the right version.

## 2. How one harness serves two pins

### 2.1 The version is instance data

- **The pin is three files in the instance's `lean/` directory.**
  - `lean-toolchain` names the Lean release.
  - `lakefile.toml` names the Mathlib tag (`rev = "v4.32.1"`).
  - `lake-manifest.json` fixes the exact Mathlib commit.
- **The gates take the toolchain from `lean-toolchain`.**
  - `scripts/proof_integrity.py` (G-KERNEL) puts `~/.elan/bin` on `PATH` and runs `lake` with the instance's
    `lean/` as its working directory (lines 155–156 and 230). elan resolves `lean` and `lake` there from that
    directory's `lean-toolchain`.
  - `scripts/build_name_index.py` reads the same file directly.
  - No gate script names a Lean release.
- **Several toolchains can be installed side by side.** elan keeps them under `~/.elan/toolchains`. Jim's Mac has
  both `leanprover/lean4:v4.32.1` and `v4.34.1` (`elan toolchain list`), so the harness's own library and
  baseAgent's instance each build under their own pin.
- **CI follows the same rule.**
  - `.github/workflows/lean-gates.yml` installs elan with `--default-toolchain none`, so the toolchain comes
    only from `lean-toolchain`.
  - It caches `~/.elan/toolchains` under a key built from that file's hash, so a pin change gets a new cache.

### 2.2 Every result records the version it was checked under

- **The G-KERNEL report records the version.** `proof_integrity.py` writes two fields into each report (lines
  288–289):
  - `lean_version`, the output of `lean --version`;
  - `toolchain_pin`, the contents of `lean-toolchain`.
- **The latest report.** `Projects/AgenticCapital/reports/kernel/latest.json` is gitignored and was written
  2026-10-05 at 23:08 UTC. Which Python environment produced it isn't recorded; `mathagents` isn't installed in
  either environment checked for this report (§6, item 5). It reads:
  - `verdict: PASS`;
  - `lean_version`: "Lean (version 4.32.1, arm64-apple-darwin24.6.0, commit f054605…)";
  - `toolchain_pin: leanprover/lean4:v4.32.1`;
  - 661 declarations, 0 findings, 0 open markers.
- **A version change makes old results stale.**
  - `proof_integrity.py` counts `lean-toolchain`, `lakefile.toml`, `lakefile.lean` and `lake-manifest.json` as
    build inputs, so a version change invalidates earlier kernel reports (lines 143–144).
  - **G-FID approvals are not invalidated.** The comment at those lines mentions approvals, but approvals are keyed
    to `statement_fingerprint`, which stops at the Mathlib boundary. So a bump leaves them standing (mathAgents'
    `docs/kernel-gate.md`, "What the gate does not establish", and its reply to our LV handoff). Re-approval on a
    bump is a human gate; see the integration plan, step 3.5.
  - The kernel snapshot carries the same `lean_version` and `toolchain_pin` fields (`scripts/snapshot_kernel.py`,
    `PROVENANCE`).
- **The name index is tied to one toolchain.**
  - The Mathlib name index used by G-NAME and G-BLUEPRINT starts with a header line,
    `# name-index toolchain=<lean-toolchain> manifest_sha256=<…> count=<n>`.
  - The checks that read the index refuse one built for another toolchain or manifest. These are G-NAME,
    G-BLUEPRINT and the dossier validator, through `load_index` in `build_name_index.py`. The message is "stale
    name index: built for another toolchain or lake-manifest; rebuild it".
  - Running `mathagents run build_name_index` again clears the error. A build fails if either file changes
    while it runs.
- **Gap: the recorded version isn't compared with the pin.**
  - `proof_integrity.py` records `lean_version` and `toolchain_pin` side by side but never checks that they agree.
  - elan lets the `ELAN_TOOLCHAIN` environment variable override `lean-toolchain`. In the instance directory on
    Jim's Mac, `lean --version` reports 4.32.1; with `ELAN_TOOLCHAIN=leanprover/lean4:v4.34.1` set, it reports
    4.34.1.
  - A gate run with such an override would record `toolchain_pin: v4.32.1` next to a v4.34.1 `lean_version`, and
    nothing would fail on the mismatch.
  - The reference's rule R5 has agents check the two fields agree. H6 asks mathAgents to make G-KERNEL fail on a
    mismatch.

### 2.3 Where Lean versions behave differently, the harness accepts both

- **Two spellings of the `sorry` warning.**
  - Lean releases spell the "declaration uses sorry" warning differently: `'sorry'` in older ones, `` `sorry` ``
    in 4.34.
  - G-KERNEL matches both (`proof_integrity.py`, the comment at lines 233–234 and the regular expression at line
    235).
  - The vendored `Projects/AgenticCapital/docs/kernel-gate.md` records this in layer 3.
- **The two Lean templates have run on both versions.**
  - The templates are `scripts/lean/AxiomAudit.lean` and `scripts/lean/NameIndex.lean`.
  - They were written and first verified on v4.34.1.
  - They passed on baseAgent's v4.32.1 instance on 2026-10-05 (`docs/mathagents-integration-startup.md`, §6
    and §9).

### 2.4 Evidence on each version

| Version | Run | Result | Source |
|---|---|---|---|
| v4.32.1 | baseAgent instance, mathagents v0.2.1, 2026-10-05 | G-KERNEL **PASS**: 661 declarations audited (411 theorem, 238 definition and 12 structure constants), all proved. The source has 230 `theorem` declarations. | `latest.json`; startup guide §6 |
| v4.32.1 | baseAgent instance, mathagents v0.2.0, 2026-10-05 | G-KERNEL **PASS**: 649 declarations; name index 464,060 names | startup guide §6 |
| v4.34.1 | trial on a **copy** of the instance, 2026-10-04, with a one-line proof patch | G-KERNEL **PASS**: 649 declarations, 230 theorems in source, kernel replay clean, axioms within {propext, Classical.choice, Quot.sound} | mathAgents `docs/lean-toolchain-upgrade.md` §4 |

**How to read the counts:**
- **411 vs 230.** The report counts theorem-kind constants as the kernel sees them (411); the source has 230
  written `theorem` declarations. The report doesn't break the difference down.
- **661 vs 649.** The v4.34.1 trial ran before v0.2.1, whose G-KERNEL report started listing structure and
  inductive types (upgrade guide §5). 661 − 649 = 12, the structure rows.
- **Unchanged:** the 230 source theorems are the same under both versions.

## 3. How agents meet the version

**How the agents reach baseAgent:**
- The nine pipeline agents are projected from mathAgents by `mathagents sync`. They are `@statement-formalizer`,
  `@fidelity-auditor`, `@proof-strategist`, `@logic-articulator`, `@tactic-planner`, `@lean-prover`,
  `@counterexample-hunter`, `@axiom-auditor` and `@engine-advisor`.
- Their Claude copies are derived with `agentteams --interop-from`.
- baseAgent keeps its own `@lean-informalization`.

**Most of their instructions name the pin, not a version:**
- `@statement-formalizer` must confirm each Mathlib name "under the pinned toolchain (`lean/lean-toolchain`, …)".
- `@tactic-planner` must locate every lemma "under the pinned Mathlib (`lean/.lake/packages/mathlib`, toolchain
  in `lean/lean-toolchain`)".
- `@logic-articulator` must confirm each Mathlib name "under the pinned toolchain".
- `@fidelity-auditor` must say "definition not located" rather than guess at a definition it can't find under the
  pinned toolchain.
- `@axiom-auditor` rebuilds the name index "after a toolchain or Mathlib change". It never touches
  `lean-toolchain`, `lakefile.toml` or `lake-manifest.json` "to make a gate pass".

This is the version-safe pattern: the agent reads the version from the instance, and the gate checks the result.

**Upstream step, now pinned (v0.2.3, merged 2026-10-06 as `aef9c6c`).** `mathagents run lean_docs`
(`scripts/lean_docs.py`) resolves the Lean manual and the Mathlib source for the instance's pin. Mathlib's online
docs track master, so it treats the pinned source as the authority. v0.2.3 also removed `@lean-prover`'s hard-coded
"v4.34.1" note (W1).

## 4. Why moving the instance between versions is a reviewed upgrade

**Lean and Mathlib releases can break proofs and shift meanings**, and the trial showed both risks:
- **A proof broke.** One proof failed under v4.34.1, at `ZITCallAuction.lean:1005`, inside the private theorem
  `settled_order_spread`. Core's `List.getElem_take` became a `@[simp]` lemma with a different form, so
  `simpa only [List.getElem_take] using hget` stopped working. The fix was one proof-local line (upgrade guide
  §4).
- **Meaning can drift silently.** A statement whose text is unchanged can still mean something different after a
  bump, if a coercion, instance, notation or Mathlib definition it depends on changes. Checking this needs the
  harness's two comparison tools:
  - `statement_types.py` compares each theorem's fully elaborated statement under the old and new toolchains;
  - `statement_drift.py` screens the Mathlib and core declarations the statements reach.
- **That check is still incomplete.** Neither comparison has finished for AgenticCapital: the old-version build
  and network access weren't available. Both must pass before a bump merges (upgrade guide §4).

**What's been decided:**
- Charter D8 pins the *harness* at v4.34.1.
- Charter D9: "Kevin decides the timing of the AgenticCapital upgrade from v4.32.1 to this pin."
- `.claude/CLAUDE.md`: "The Lean toolchain stays at v4.32.1. A bump is Kevin's decision and a separate, reviewed
  change."
- The v4.34.1 handoff was **not applied**: the operator decided not to change the Lean version (H5). The bump is
  offered to Kevin in a drafted letter that hasn't been sent.

**The upgrade process isn't part of the installed package:**
- mathAgents defines a seven-step upgrade wave by agent (upgrade guide §3), with its tools in
  `scripts/toolchain_bump/`.
- Neither the tools nor the guide is listed in `mathagents/_harness_files.py`, which decides what the wheel
  ships. A pip install can run the gates on either version but can't carry out an upgrade.
- The upgrade needs a mathAgents checkout.

## 5. Version texts and gaps that can mislead an agent

| # | Text | What it says | Problem | Owner |
|---|---|---|---|---|
| W1 | `@lean-prover`, Project-Specific Notes (`.github/agents/lean-prover.agent.md:111–112`, `.claude/agents/lean-prover.md:92–93`) | "Lean and Mathlib are pinned at v4.34.1; see `.claude/skills/tool-lean-4/SKILL.md` and `.claude/skills/tool-mathlib/SKILL.md`." | **Wrong for baseAgent.** It's mathAgents' own pin, carried over verbatim; neither skill exists in baseAgent. | mathAgents (a local edit breaks `doctor`) |
| W2 | Charter D8, vendored at `Projects/AgenticCapital/docs/charter/03-decisions.md` | "Pin Lean + Mathlib **v4.34.1**" | **Correct about the harness, misleading in the instance.** Read without D9, it seems to name the instance's version. | mathAgents (vendored, hash-locked) |
| W3 | `.github/copilot-instructions.md` | (had no mathAgents section) | **A coverage gap: closed.** `.claude/CLAUDE.md` corrects W1 for Claude sessions. Copilot agents had no such correction until rule 11 was added (see the addendum). | baseAgent |
| W4 | `docs/mathagents-integration-startup.md`, `Projects/AgenticCapital/STATUS.md`, `lean/README.md`, the `.claude/CLAUDE.md` toolchain lines, `.github/copilot-instructions.md` rule 11, `@lean-informalization`'s notes | "v4.32.1" | **Correct today, but hand-maintained.** They go stale on a bump unless the bump updates them. | baseAgent |
| W5 | `.machine/profile.json`, written by `probe_machine.py` | `lean_version` | **A different fact.** The probe runs `lean --version` without setting a directory, so it records the default toolchain where it ran, not the instance's pin. | mathAgents |

**What W1 can and can't do.**
- **Wrong text alone can't produce a false PASS.** G-KERNEL builds under `lean-toolchain`. The one way a gate
  runs on the wrong version is an environment override (§2.2), which is a machine setting, not prose.
- **It can mislead people and agents.** An agent that trusts W1 might:
  - look up Mathlib names or tactic behaviour as of v4.34.1, for example by assuming the `@[simp]` form of
    `List.getElem_take`;
  - report a lemma that exists only in v4.34.1 as "not located". That claim would then reach the human fidelity
    review, which only the operator decides;
  - quote the wrong version in a dossier;
  - look for skills that don't exist.
- **Remedies:**
  - in baseAgent, rule R1 of the companion reference: read the version from the pin files, never from prose;
  - upstream, render the note from the instance (H6).

## 6. Recommendations

1. **Rules in baseAgent (this change, branch `docs/lean-version-governance`).**
   - Adopt `.github/agents/references/lean-version-governance.reference.md` as the rule set for every agent that
     reads, writes or checks Lean.
   - Point to it from `.claude/CLAUDE.md` and from `@lean-informalization`.
   - Follow `docs/lean-version-update-integration.plan.md` for each further version.
2. **Fixes in mathAgents (requested as H6).**
   - Render `@lean-prover`'s version note from the instance's `lean-toolchain`, or drop the number and the
     skill paths.
   - Mark charter D8 as the harness's pin.
   - Ship `scripts/toolchain_bump/` and `docs/lean-toolchain-upgrade.md` in the wheel, so an upgrade doesn't
     need a checkout.
   - Run `probe_machine.py`'s `lean --version` from the instance's `lean/`, or label the field "default
     toolchain".
   - Make G-KERNEL fail when `lean_version` doesn't match `toolchain_pin`.
3. **Copilot coverage: done (see the addendum).** Rule 11 of `.github/copilot-instructions.md`, in its
   user-editable Constitutional Rules, points to the reference and corrects W1.
4. **On a bump (timing is Kevin's decision).** Follow the integration plan, which wraps the upgrade wave. In
   short:
   - run the wave from a mathAgents checkout;
   - update every W4 text in the same pull request;
   - rebuild the name index;
   - re-run G-KERNEL and confirm both `toolchain_pin` and `lean_version` in the new report.
5. **On Jim's Mac today.**
   - `mathagents` isn't installed in the active interpreter (the researchteam venv) or in the repository's
     `.venv` (`pip show mathagents`). Under the on/off rule in `.claude/CLAUDE.md`, the pipeline therefore counts
     as off in those environments.
   - Install the `proofs` extra into the environment that runs the gates before relying on them.

## Addendum, 2026-10-05 (later): remediation

- **Copilot coverage (W3, recommendation 3): closed.** Rule 11 was added to the user-editable Constitutional Rules
  of `.github/copilot-instructions.md`, outside every AGENTTEAMS fence. It points to the reference, corrects
  `@lean-prover`'s v4.34.1 note, and restates orchestrator mediation.
- **`mathagents` on Jim's Mac (recommendation 5): done.** It is installed into the repository's `.venv`,
  following startup guide §3 (`pip install -e ".[proofs]"`, pinned at `ec704b5`). Activate it with
  `. .venv/bin/activate` before running gates. The researchteam environment is left as it is; it serves a
  different toolchain.
- **The merged branch `docs/lean-version-governance`:** it is deleted after this change merges. The deletion
  falls under branch-lifecycle rule 6 (Merged), is cleared by `@security` first, and its outcome is recorded in
  `references/branch-deletions.log.csv`.

## Sources (local, checked 2026-10-05)

- **mathAgents at `ec704b5`:**
  - `lean/lean-toolchain`, `lean/lakefile.toml`, `lean/lake-manifest.json`;
  - `scripts/proof_integrity.py`, `scripts/build_name_index.py`, `scripts/snapshot_kernel.py`,
    `scripts/probe_machine.py`;
  - `mathagents/_harness_files.py`;
  - `docs/lean-toolchain-upgrade.md`.
- **baseAgent instance:**
  - `Projects/AgenticCapital/lean/{lean-toolchain, lakefile.toml, lake-manifest.json}`;
  - `Projects/AgenticCapital/reports/kernel/latest.json`;
  - `Projects/AgenticCapital/docs/{charter/03-decisions.md, kernel-gate.md}`;
  - `Projects/AgenticCapital/mathagents.toml`.
- **baseAgent repository:**
  - `pyproject.toml` (`proofs` extra);
  - `docs/mathagents-integration-startup.md`;
  - `.github/workflows/lean-gates.yml`;
  - `.claude/CLAUDE.md`, `.github/copilot-instructions.md`;
  - `references/handoffs/to-mathagents/2026-10-05-integration-followups.md`;
  - the nine pipeline agent files under `.github/agents/` and `.claude/agents/`.
- **Commands, on Jim's Mac:**
  - `elan toolchain list`;
  - `lean --version` in the instance's `lean/`, with and without `ELAN_TOOLCHAIN=leanprover/lean4:v4.34.1`;
  - `python -m pip show mathagents`, in both environments.
- **Audit:** `@technical-validator`, `@adversarial`, `@conflict-auditor` and `@quality-auditor`, 2026-10-05. Their
  findings are applied in this revision.

## Addendum, 2026-10-06: mathagents v0.2.3 adopted

- **PR #18 merged** (`aef9c6c`), pinning mathagents v0.2.3 (`ba3abd1`, tag `v0.2.3`).
  - **W1 is closed:** `@lean-prover` no longer names a version.
  - **`lean_docs` is available.** This covers the documentation half of LV3 and LV4.
- **Verification was local.** The hosted `lean-gates` job was killed partway through G-KERNEL three times (exit 143,
  on `main` too), probably by the runner's memory limit. At PR #18's head `f421b80`, in a scratch worktree:
  - `doctor` PASS;
  - G-KERNEL PASS: 661 proved, both version fields 4.32.1;
  - `lean_docs` resolves 4.32.1 and Mathlib `520045a`.
- **Still open upstream:** LV1, LV2, LV5–LV11, and the vendored-rules and per-agent-pointer parts of LV3.

## Addendum, 2026-10-06 (later): the instance moves to Lean v4.34.1

- **The decision.** Kevin decided the timing (D9): Jim relayed it and confirmed it on 2026-10-06
  (`Projects/AgenticCapital/integration/kevin-decision-2026-10-06-lean-4.34.1.md`). The bump ran as kind C of
  `docs/lean-version-update-integration.plan.md`, after the mathagents v0.2.5 adoption (kind B, `8c952d4`).
- **The trial (steps 3.1–3.4).** mathagents-06 ran it on copies only, in its own scratchpad, under harness v0.2.4:
  - **Build:** OK, with one proof-local patch at `ZITCallAuction.lean:1005`, the fix first found in the 2026-10-04
    trial.
  - **G-KERNEL:** 661 of 661 proved on v4.34.1.
  - **Statement types:** 249 statements on each side, 0 changed, removed or added.
  - **Drift screen:** finished. 188 constants from the new build's dependencies: 20 changed, 4 unknown
    (`_sizeOf_inst`), 164 unchanged. The old build's dependencies were extracted too; the union is 190.
    - Only in the old build: the old `Ω3` instance path (`SimplexCategory`).
    - Only in the new build: `Fin.fintype` and `PProd`. Both were screened, and neither was flagged.
  - **The 20 flagged constants were compared by kernel term** (type, plus value or constructor types), after
    `@adversarial` noted that the first, text-based pass hadn't diffed six of them:
    - 18 are byte-identical between the two builds;
    - `of_decide_eq_true` has the same statement, and only its proof changed;
    - `Bool.not` and `Bool.and` are re-defined through `Bool.rec`. In both builds each is proved pointwise equal to
      the classic definition, with no axioms, so they denote the same functions.
  - **No meaning change.** Separately, `Ω3 = Finset.univ` under any `Fintype` instance is kernel-checked in both
    builds, via `Subsingleton.elim`, with only the three standard axioms.
- **Step 3.5 (G-FID re-approval) was vacuous.** `Projects/AgenticCapital/reports/dossiers/` holds no dossiers, so no
  approval existed to re-approve. It is recorded, not skipped.
- **On the bump branch, under v0.2.5** (`0f8ca7f`, in a scratch environment):
  - **The pin:** `lean_pin` reports "known and consistent" (P1–P4 all v4.34.1, Mathlib `d13f23b`), and `status`
    reports "pin v4.34.1: verified".
  - **Health:** `doctor` PASS.
  - **G-KERNEL:** PASS, 661 of 661 proved, 0 findings, `toolchain_pin` and `lean_version` both 4.34.1.
  - **The other gates:** name index 473,806 names; G-NAME and the dossier validator PASS (0 dossiers).
- **Compared with the v4.32.1 report:**
  - the same 661 declarations, all proved;
  - the same axioms: {propext, Classical.choice, Quot.sound};
  - four `statement_fingerprint` changes: `ZIT.marketL0TradeCount`, `ZIT.marketL3TradeCount`,
    `ZIT.witnessL0TradeCount` and `ZIT.witnessL3TradeCount`.
- **Why those fingerprints changed.** All four depend on `ZIT.Ω3 := Finset.univ`. Its `Fintype (Fin (3+1))` instance
  now resolves to the canonical `Fin.fintype` rather than through Mathlib's `SimplexCategory` instance. `Fintype`
  is a subsingleton (`Fintype.subsingleton`, `Mathlib/Data/Fintype/Defs.lean:262` under the pin), so the set is the
  same. The counts are kernel-proved with the same numbers under both versions, which supports this independently.
  The elaborated statement types alone wouldn't settle it: `pp.all` can't see a definition reached by name, such as
  `Ω3`. The conclusion rests on the definition-hash check and the drift screen together. Also worth noting: the
  old instance path ran through `SimplexCategory` by accident of instance search, a fragility the move removes.
  No G-FID approval keyed to those fingerprints existed.
- **Charter D9 (vendored) is now out of date.** It still records Kevin's 5 October choice to stay on v4.32.1. It's
  vendored and carries `<!-- harness-pin -->`, so `doctor` doesn't flag it. It's filed upstream rather than edited
  here (R9): `references/handoffs/to-mathagents/2026-10-06-charter-d9-after-bump.md`.
- **The worked example now carries a pin stamp** (`Projects/LeanProofNarration/agent-docs/worked-example-ZITSinglePair.md`,
  §H). `@lean-informalization` re-checked it at step 4.3:
  - the four narrated trade counts (10/16, 0/16, 10/16, 3/16) still match their theorems;
  - all 46 cited names resolve;
  - nothing needs re-narrating.
- **Disk.** The v4.34.1 Mathlib packages are about 4.4 GB smaller than v4.32.1's (7.6 GB against 12 GB, measured
  locally), which helps the hosted CI runner (see PR #24).
- **Historical texts kept as they are.** These record what was true on v4.32.1 and still say so:
  - the `*_MANIFEST.md` referee records and `lean/README.md`'s dated referee line;
  - `Projects/AgenticCapital/docs/lean-companion.tex`;
  - charter D9 (vendored);
  - this report's earlier sections.
