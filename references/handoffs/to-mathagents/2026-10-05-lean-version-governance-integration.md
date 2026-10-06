# Handoff → mathAgents: make baseAgent's hand-built Lean-version governance part of the harness (2026-10-05)

**From:** baseAgent, for operator Jim. **To:** mathAgents maintainers. **Date:** 2026-10-05.

**baseAgent state:**
- mathagents is pinned at `ec704b5` (v0.2.1).
- The instance is `Projects/AgenticCapital`, on Lean and Mathlib **v4.32.1** (Mathlib `520045a`).
- G-KERNEL **PASS** on 2026-10-06 at 01:42 UTC: 661 declarations proved, `toolchain_pin` and `lean_version` both
  v4.32.1.

**mathAgents state checked:**
- `origin/main` is at `547ca93` (v0.2.2 plus one commit).
- `lean_docs` exists only on `feat/agent-conformance-lean-version` and `feat/researcher-agents`.

**Supersedes:** H6 in `2026-10-05-from-baseagent-integration-followups.md`. Every H6 item is restated below as LV1,
LV4, LV6, LV7 or LV10. H6 stays as the record.
**Companion:** the orchestrator-mediation handoff of the same day, which this one doesn't repeat.

## Why

**The harness is version-agnostic where it runs code:**
- the gates read the instance's `lean-toolchain`;
- elan supplies that toolchain;
- each report records `lean_version` and `toolchain_pin`.

**It isn't version-agnostic where it emits text, and it can't yet check which Lean actually ran.** baseAgent covered
both gaps by hand, in files the harness doesn't own:
- an agent rule set;
- a per-version procedure;
- instruction-file blocks for Claude and Copilot;
- a version register.

**These should be harness features.** Every consumer has the same problem, and the hand-written versions:
- go stale on each bump;
- can't reach the nine rendered agents, because `doctor` forbids local edits;
- can't be enforced.

**The baseAgent sources** (on baseAgent `main`: PR #16, plus the remediation PR that delivers this handoff):

| baseAgent file | What it is |
|---|---|
| `.github/agents/references/lean-version-governance.reference.md` | the rules: pin files P1–P4, rules R1–R10, Read-tool checks, the version register, known misleading texts |
| `docs/lean-version-update-integration.plan.md` | the procedure for each new version (kinds A/B/C, phases 0–6, a template steps CSV) |
| `docs/lean-toolchain-dual-version.report.md` | the analysis: how one harness serves v4.34.1 and v4.32.1; W1–W5; the evidence |
| `.claude/CLAUDE.md` ("Paths and versions") and `.github/copilot-instructions.md` (rule 11) | the instruction-file blocks |
| `@lean-informalization` Project-Specific Notes (both copies) | the Lean-version bullet |

## Requested integrations

Each item gives what baseAgent did by hand, what the harness should do instead, and how to tell it's done.

### LV1. G-KERNEL checks the Lean that actually ran (correctness; highest priority)

- **The problem.**
  - `scripts/proof_integrity.py` (lines 288–289 at `ec704b5` and at `547ca93`) records `lean_version` and
    `toolchain_pin` but never compares them.
  - elan's `ELAN_TOOLCHAIN` overrides `lean-toolchain`. In baseAgent's instance, `lean --version` reports 4.32.1,
    and with `ELAN_TOOLCHAIN=leanprover/lean4:v4.34.1` it reports 4.34.1.
  - A gate run under that override records a v4.32.1 pin and still passes.
- **By hand:** reference rule R5 tells agents to check that `lean_version` contains the release in
  `toolchain_pin`, and to reject the result otherwise.
- **Requested:**
  - G-KERNEL fails, or emits a blocking finding, when the release parsed from `lean_version` differs from
    `toolchain_pin`.
  - The snapshot validator (`snapshot_kernel.py` provenance) applies the same check.
- **Done when:** a test that runs the gate with `ELAN_TOOLCHAIN` set to another installed release gets FAIL, with
  a finding that names both versions.

### LV2. Pin-consistency checks (P2/P3/P4)

- **By hand:** reference "The pin" table.
  - The lakefile `rev` must equal the manifest's `inputRev`.
  - `.lake/packages/mathlib/lean-toolchain` must equal the instance's `lean-toolchain`.
  - A missing `.lake` checkout means "Mathlib not built", not "pin unknown".
- **Requested:**
  - `doctor`, or G-KERNEL's config scan, reports both mismatches.
  - `build_name_index` and G-NAME refuse to run against a Mathlib checkout built for another toolchain, as they
    already refuse a stale index.
- **Done when:**
  - a fixture where `lakefile.toml` `rev` ≠ manifest `inputRev` is flagged;
  - a fixture with a mismatched `.lake/packages/mathlib/lean-toolchain` is flagged;
  - a missing `.lake` gives a clear "not built" message.

### LV3. Ship the version-governance rules with the harness, and point every agent at them

- **By hand:** baseAgent's reference, which it owns, and pointers from `.claude/CLAUDE.md`, the Copilot
  instructions and `@lean-informalization`. The nine rendered agents can't carry a pointer, because a local edit
  fails `doctor`.
- **Requested:**
  - Ship a generalised copy of the rules as a harness doc that `mathagents sync` vendors into the instance:
    - P1–P4 and R1–R10, with paths relative to the instance root;
    - the per-agent risk table;
    - "a version in prose is never the pin".
  - Have `mathagents agents export` render a short Lean-version note into each pipeline agent, pointing at that
    doc. In each agent's body, name the rules most relevant to it (the per-agent table).
  - Fold in `lean_docs`, from your branches, as the documentation source in R4. It already matches baseAgent's
    rule: the versioned manual, else `X.Y.0`; Mathlib by its pinned source, never the master docs.
- **Done when:** a fresh `mathagents init` instance has the vendored rules, and every exported agent references
  them.

### LV4. Agent text renders the instance's version, never the harness's

- **The problem.**
  - `@lean-prover`'s Project-Specific Notes still say "Lean and Mathlib are pinned at v4.34.1; see
    `.claude/skills/tool-lean-4/SKILL.md` …" (lines 104–105 of `.github/agents/lean-prover.agent.md` at `547ca93`).
  - An instance has neither that version nor those skills.
- **Requested:** render that note from the instance's `lean-toolchain` and manifest at export, as `[agents]
  namespace` is rendered. Or drop the number and the skill paths in favour of LV3's pointer.
- **Done when:** baseAgent's exported `@lean-prover` names v4.32.1, or no version at all.

### LV5. `doctor` scans emitted text for a stale version

- **By hand:** plan Phase 2 step 4, and §3 "On every `mathagents sync`". After each sync, a person or agent greps
  both agent surfaces for `v4\.[0-9]+\.[0-9]+` and logs each hit naming a version other than the pin.
- **Requested:**
  - `doctor` (and therefore CI) warns when any exported agent file, or any vendored doc, names a Lean or Mathlib
    version other than the instance's pin.
  - An allow-marker covers text that deliberately describes the harness's own pin (see LV6).
- **Done when:** `doctor` on baseAgent today reports the `@lean-prover` note and charter D8, and stops reporting
  them once LV4 and LV6 land.

### LV6. Charter D8 states its scope

- **The problem:**
  - the vendored `docs/charter/03-decisions.md` D8 reads "Pin Lean + Mathlib **v4.34.1**";
  - D9 follows it in the vendored copy, but an agent quoting D8 alone (or a search hit on it) appears to name the
    instance's version.
- **Requested:** say that D8 is the harness's own pin, and that an instance follows its own `lean-toolchain` (D9
  governs a consumer's timing). Give it LV5's allow-marker.

### LV7. Make the upgrade wave installable, and carry baseAgent's gates

- **The problem:**
  - `scripts/toolchain_bump/` and `docs/lean-toolchain-upgrade.md` aren't in `_harness_files.py`, at `ec704b5`
    or at `547ca93`;
  - so a pip-installed consumer can't run the wave without a checkout.
- **By hand:** baseAgent's plan Phases 3–4 wrap your §3 wave with these gates:
  - **Consumer decision gate (3.0).** The instance owner's timing decision is recorded, and the harness has
    verified the target. Running harness tooling against the consumer is cleared before it starts.
  - **Every earlier G-FID approval goes stale on a bump** (`proof_integrity.py` already invalidates on build
    inputs). The operator re-approves each one (3.5), and `validate_dossier --require-fid` must pass on the trial.
    *Corrected 2026-10-06 by mathAgents' reply: kernel reports go stale, but approvals don't. Approvals are keyed
    to `statement_fingerprint`, so the gates leave them standing. Re-approval stays a human gate, and v0.2.4's
    `toolchain_pin` stamp makes a missing re-approval visible.*
  - **Every gate runs on the bump branch before the merge (4.2–4.6):** G-KERNEL with the LV1 check, the name
    index, G-NAME, `validate_dossier`, and CI.
  - **Version text** is updated in the same pull request.
  - `statement_drift.py` needs `--lean-dir` (correct in your guide; easy to drop).
- **Requested:**
  - Ship the bump tools and the guide in the wheel, perhaps behind a `mathagents bump` subcommand that runs the
    trial on a copy.
  - Add the gates above to the guide's §3 table, so every consumer gets them.
- **Done when:** a wheel-only install can run the trial, and the guide lists the decision and G-FID gates before
  "apply".

### LV8. A schema field for the pin stamp

- **The problem:**
  - R6 asks every Lean-dependent record to carry the toolchain and Mathlib commit;
  - but the fidelity, G-AX and counterexample-log schemas set `additionalProperties: false` and have no such
    field;
  - so baseAgent tells agents to put the stamp in free text, or to rely on the cited G-KERNEL report.
- **Requested:**
  - Add optional `toolchain_pin` and `mathlib_rev` fields to those schemas.
  - Have `validate_dossier` warn when a record's stamp differs from the current pin. Such a record predates a
    bump and needs re-approval (LV7).
- **Done when:** a record stamped with an old pin produces a validator warning after a bump.

### LV9. A version register the harness publishes

- **By hand:** a "Version register" table in baseAgent's reference. It records, for each Lean/Mathlib version,
  whether the harness gates are verified on it, whether the instance has adopted it, and the evidence.
- **Requested:**
  - Publish the verified toolchains from the harness, for example `references/verified-toolchains.json`.
  - Have `mathagents status` (or `doctor`) print the instance pin next to that list, and warn when the pin isn't
    verified.
  - Today's evidence:
    - v4.34.1: mathAgents' own library, and a trial on a copy of AgenticCapital (your upgrade guide §4);
    - v4.32.1: baseAgent's instance, G-KERNEL PASS with v0.2.1.
- **Done when:** `mathagents status` in baseAgent shows "pin v4.32.1: verified".

### LV10. `probe_machine.py` records the instance's Lean

- **The problem:** `probe_machine.py` (line 71 at `547ca93`) runs `<elan bin>/lean --version` through `_run`,
  which sets no working directory. So
  `.machine/profile.json` records the default toolchain wherever it ran, and `@engine-advisor` can mistake that
  for the pin.
- **Requested:** run it in the instance's `lean/`, or name the field `default_lean_version`.

### LV11. `@lean-informalization`'s Lean-version bullet

- **The situation:** baseAgent keeps `@lean-informalization` as its own canonical copy (excluded from export), and
  added this bullet to its notes:
  - read the pin;
  - resolve Mathlib names in the pinned copy;
  - resolve project names against a G-KERNEL report whose two version fields match the pin;
  - stamp each narration;
  - a result from another pin doesn't count.
- **Requested:** add the same rule to the harness's own `lean-informalization` copy, so the two copies don't
  diverge on version handling.

## What stays in baseAgent

- **Instance decisions:** the instance's pin value, Kevin's timing decision (D9), and baseAgent's
  signed-decision regime.
- **The analysis:** `docs/lean-toolchain-dual-version.report.md` stays as the record.
- **The instruction-file blocks** in `.claude/CLAUDE.md` and `.github/copilot-instructions.md` stay. Once LV3
  ships, baseAgent shortens them to a pointer to the vendored rules. If `mathagents sync` could maintain a
  managed block in a consumer's instruction files, with the version filled from the pin, baseAgent would adopt it.
  That's optional, and would remove W4's hand-maintained version strings.

## How baseAgent retires its hand-written copies

When baseAgent's pin includes an item, baseAgent removes or shortens its counterpart, through its integration plan
(kind B):

| Item | baseAgent counterpart retired |
|---|---|
| LV1 | R5's manual `lean_version` check becomes "the gate enforces it" |
| LV2 | the P2 and P4 checks in the reference's table |
| LV3, LV4 | the reference becomes a pointer to the vendored rules; the "Known misleading texts" row for `@lean-prover` goes |
| LV5 | plan Phase 2 step 4 and the §3 manual scan |
| LV6 | the charter D8 row in "Known misleading texts" |
| LV7 | plan Phases 3–4 point at your guide instead of restating it |
| LV8 | R6's free-text instruction |
| LV9 | the reference's version register |
| LV10 | the `.machine/profile.json` row in "Known misleading texts" |
| LV11 | nothing to remove; the copies stop diverging |

Reply in `references/handoffs/to-mathagents/`, in baseAgent, or with a mathAgents issue or pull request that
names the LV items it covers.

## Delivery record

- **2026-10-05/06:**
  - Jim delivered this handoff from his own terminal as mathAgents PR #14 (branch
    `docs/from-baseagent-lean-version-governance`, commit `7c1eb22`, off `914d433` = v0.2.3).
  - Agent delivery was HALTed by `@security` (S-2).
- **Already covered by v0.2.3:**
  - LV4: `@lean-prover` no longer names v4.34.1;
  - the documentation half of LV3: `lean_docs` ships, in `_harness_files.py`.
- **Still open:** LV1, LV2, LV5–LV11, and the vendored rules and per-agent pointer from LV3.
- **Picked up:** a mathAgents session has started a local branch, `feat/lean-version-governance`, from the handoff
  commit.
