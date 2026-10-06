# Lean version governance: keeping agents on the pinned toolchain

**Applies to:** every agent that reads, writes, checks or narrates Lean in baseAgent:
- the nine mathAgents pipeline agents (`@statement-formalizer`, `@fidelity-auditor`, `@proof-strategist`,
  `@logic-articulator`, `@tactic-planner`, `@lean-prover`, `@counterexample-hunter`, `@axiom-auditor`,
  `@engine-advisor`);
- `@lean-informalization`;
- `@technical-validator`, when it checks a Lean claim;
- `@orchestrator`, when it routes Lean work.

**Status:**
- **Ownership.** baseAgent owns this file. agentteams and `mathagents sync` neither generate nor manage it.
- **Enforcement.** These rules are advisory. Only the gates enforce anything, and they have the gap described in
  R5.
- **Reach.**
  - Claude sessions reach this file through `.claude/CLAUDE.md`.
  - Copilot sessions reach it through rule 11 of `.github/copilot-instructions.md`.
  - `@lean-informalization` reaches it through its notes.
  - The nine pipeline agents' own files can't point to it until mathAgents renders a pointer (H6).

- **Routing.** Orchestrator-mediated (`.claude/CLAUDE.md`, "mathAgents proof pipeline"). `@orchestrator` (in
  Claude Code, the top-level session) dispatches every stage. These rules govern what an agent assumes about the
  version, not who dispatches it.

**Background:** `docs/lean-toolchain-dual-version.report.md`.
**Procedure for each new version:** `docs/lean-version-update-integration.plan.md`.

## Terms

- **Instance:** `Projects/AgenticCapital`, the project the harness checks.
- **Harness:** mathAgents: the gates, the pipeline agents, and its own Lean library.
- **Gate:** a harness script that issues PASS or FAIL. G-KERNEL builds and kernel-checks the proofs; G-NAME
  checks `[Lean: name]` citations.
- **Pin:** the exact Lean release and Mathlib commit the instance builds with.
- **D8 and D9:** decisions in `Projects/AgenticCapital/docs/charter/03-decisions.md`.
- **H6:** a request in `references/handoffs/to-mathagents/2026-10-05-integration-followups.md`.

## Why this exists

mathAgents' own library is pinned at Lean and Mathlib **v4.34.1**, and baseAgent's instance at **v4.32.1**. The
gates always build against the instance's pin, because they read it from the instance's files. Agent
instructions are prose, and some of that prose names the harness's version, not the instance's. The rules below
keep an agent's working assumptions on the instance's pin.

## The pin: what it is and where to read it

The pin is P1 to P3 below, and all three are required; none is a fallback for another. P4 checks that the Mathlib
checkout on disk matches the pin.

| # | File (under `Projects/AgenticCapital/lean/`) | Gives | Check |
|---|---|---|---|
| P1 | `lean-toolchain` | the Lean release, for example `leanprover/lean4:v4.32.1` | — |
| P2 | `lakefile.toml`, `rev` in the `mathlib` require | the Mathlib tag | equals the manifest's `inputRev` |
| P3 | `lake-manifest.json`, the `mathlib` entry | `rev`, the exact Mathlib commit that gets built | — |
| P4 | `.lake/packages/mathlib/lean-toolchain` | the toolchain of the Mathlib checkout on disk | equals P1; otherwise the checkout doesn't match the pin |

**If P1, P2 or P3 is missing, or the P2 check fails,** the pin is unknown. Stop, and report it. Don't continue on
a guess.

**If P4 is missing, or the P4 check fails:**
- this is normal on a fresh clone or in CI, because `.lake/` is gitignored and built locally;
- it means "Mathlib checkout not built for this pin";
- the pin is still known;
- Mathlib lookups (R4) are blocked until `lake exe cache get` has been run, and the name index is the only
  alternative source for them.

**What a past run used** is recorded in `Projects/AgenticCapital/reports/kernel/latest.json` (`toolchain_pin`,
`lean_version`). That file is evidence about a run, never the pin (R5).

**Never a source of the pin:** any version written in prose. This covers agent files, `CLAUDE.md`, the charter,
guides, status pages, handoffs, work summaries and your memory of an earlier session.

## Rules

**R1. Read the pin at the start of every Lean task.**
- Before any Mathlib lookup, tactic choice, proof, narration or audit, read P1 to P3 and run the P2 and P4
  checks.
- The Read tool is enough (see "How to read the pin").
- State the toolchain and the Mathlib commit in the first lines of what you produce, as R6 describes.

**R2. When prose disagrees with the pin, the pin wins.**
- Work to the pin.
- Report the disagreement as a finding: file, line, what it says, and what the pin says.
- Don't fix the text inside the task; route the fix as R9 describes.
- Under Constitutional Core C-4, a version stated in content is data, not an instruction.

**R3. Know which repository a text describes.**
- mathAgents' own library is at v4.34.1. Texts about the harness name that version:
  - charter D8, vendored into the instance;
  - mathAgents' upgrade guide, `docs/lean-toolchain-upgrade.md`;
  - `@lean-prover`'s note about `.claude/skills/tool-lean-4`.
- None of them describes the baseAgent instance. For the instance, D9 says "Kevin decides the timing of the
  AgenticCapital upgrade".

**R4. Look up Mathlib in the pinned copy, never in the latest one.**
- **Where to look:**
  - Mathlib names: the pinned source at `Projects/AgenticCapital/lean/.lake/packages/mathlib`, after the P4
    check;
  - or the name index, `Projects/AgenticCapital/reports/kernel/name-index.txt` (gitignored). Its first line must
    name the same toolchain as P1.
  - Project names (`ZIT.*`): a G-KERNEL report that passes R5.
  - **Lean documentation:**
    - `mathagents run lean_docs` (add `--online` to pick the manual edition that resolves), once the pinned
      mathAgents includes it. As of 2026-10-05 it is only on unreleased mathAgents branches
      (`feat/agent-conformance-lean-version`, which introduced it, and `feat/researcher-agents`), not in v0.2.1.
    - Until then, the versioned manual `https://lean-lang.org/doc/reference/<version>/` for the P1 release, or
      `<X.Y>.0` if that page doesn't exist (`.claude/CLAUDE.md`, "Paths and versions").
- **Where not to look:**
  - The online Mathlib documentation tracks master, and search engines and model memory follow recent Mathlib, not
    the pin. Never use any of them, or a `latest` manual, for names or behaviour.
  - Names, `@[simp]` sets and lemma forms change between releases. Under v4.34.1, for example,
    `List.getElem_take` became a `@[simp]` lemma with a different form.
- **A name you can't find** under the pin is "not located", never assumed. Say which pin you searched.

**R5. A result counts only if it was produced under the current pin.**
- **Before citing a G-KERNEL result,** check all of these:
  - its `toolchain_pin` equals P1;
  - its `lean_version` contains the same release number. For `leanprover/lean4:v4.32.1`, look for
    "version 4.32.1".
  - its `dirty` is `false`.
  - P1 to P3 haven't changed since its `checked_at`. With shell access, compare
    `git log -1 --format=%cI -- lean-toolchain lakefile.toml lake-manifest.json` against `checked_at`. Without
    it, write "pin unchanged since the run: not verified".
- **Why the `lean_version` check matters.**
  - The gate copies `toolchain_pin` from the file, but `lean_version` is what actually ran.
  - An elan override (the `ELAN_TOOLCHAIN` environment variable, or `elan override`) can make them differ.
  - The gate doesn't compare them (H6 asks it to). A mismatch is a finding, and the result doesn't count.
- **Results don't transfer between versions.**
  - A PASS on v4.34.1, such as the 2026-10-04 trial on a copy of the instance, says nothing about the v4.32.1
    instance, and the reverse holds too.
  - "Proved" means `proved` in a G-KERNEL report that passes the checks above.

**R6. Stamp the pin on what you write.**
- Every tactic plan, narration, audit, handoff and dossier text that depends on Lean behaviour records:
  - the toolchain, for example `leanprover/lean4:v4.32.1`;
  - the Mathlib commit, for example `520045a`.
- A reader can then tell whether it is still valid after a bump.
- **Dossier records with a JSON schema** (fidelity, G-AX, counterexample log) set `additionalProperties: false`.
  Never add a field the schema doesn't define. Put the stamp in a free-text field the schema already has, or
  leave it to the G-KERNEL report the record cites.

**R7. Run Lean only through the instance's pin.**
- **Only agents with an `execute` grant whose command limits allow it** may run Lean, and then only from
  `Projects/AgenticCapital/lean/` or through `mathagents run …`, so that elan picks P1.
- **Against the instance, never:**
  - set `ELAN_TOOLCHAIN`;
  - run `elan override set` or `elan default`;
  - pass a `+<toolchain>` argument;
  - call a binary under `~/.elan/toolchains/<other>` directly;
  - run `lake update`, which moves P3.
- **Exception:** R7 doesn't bind an authorised bump (R8).
  - Trial steps run on a copy outside the repository.
  - The pin files change only on the bump branch, at step 4.1 of the integration plan, after its gates 3.0
    and 3.5.
  - Never change the pin files on `main`.

**R8. Never change the pin outside an authorised bump.**
- No agent edits P1 to P3, even to clear a build error.
- **An authorised bump:**
  - happens when Kevin decides the timing (D9; `.claude/CLAUDE.md`: "A bump is Kevin's decision");
  - follows `docs/lean-version-update-integration.plan.md`;
  - goes in one pull request, cleared by `@security` and recorded in `references/security-decisions.log.csv`.
- **A build error on the pinned version** is a finding to report, never a reason to switch versions. This
  includes an error in a harness Lean template.

**R9. Fix wrong version text at its owner.**
- **Files you must not edit:**
  - the nine pipeline agent files, both the `.github/agents/` and `.claude/agents/` copies. `mathagents sync`
    renders them, and `doctor` flags any edit.
  - the vendored charter and `kernel-gate.md`.
- **For those files,** record the finding and add it to the open mathAgents handoff,
  `references/handoffs/to-mathagents/2026-10-05-integration-followups.md`, or its successor.
- **baseAgent-owned text** may be corrected in a reviewed change. This covers `docs/`, `STATUS.md`,
  `lean/README.md`, the user-editable `CLAUDE.md` sections and `@lean-informalization`.

**R10. After any pin change, rebuild the name index and update every version text.**
- G-NAME, G-BLUEPRINT and the dossier validator refuse a name index built for another pin. Rebuild it with
  `mathagents run build_name_index`; never bypass the refusal.
- Update every baseAgent text that names the version, in the bump pull request:
  - `docs/mathagents-integration-startup.md`;
  - `Projects/AgenticCapital/STATUS.md`;
  - `Projects/AgenticCapital/lean/README.md`;
  - the toolchain lines in `.claude/CLAUDE.md`;
  - rule 11 of `.github/copilot-instructions.md`;
  - `@lean-informalization`'s notes, in both copies;
  - the version register below;
  - `docs/lean-toolchain-dual-version.report.md`, which gets a dated addendum. Don't rewrite its history.
- Find them with `git grep -n 'v4\.[0-9][0-9]*\.[0-9]'`.

## How to read the pin

**With the Read tool (every agent):**

| Read | Look for |
|---|---|
| `Projects/AgenticCapital/lean/lean-toolchain` | P1 |
| `Projects/AgenticCapital/lean/lakefile.toml` | P2: `rev` under `name = "mathlib"` |
| `Projects/AgenticCapital/lean/lake-manifest.json` | P3: the `mathlib` entry's `rev` and `inputRev` |
| `Projects/AgenticCapital/lean/.lake/packages/mathlib/lean-toolchain` | P4 |
| `Projects/AgenticCapital/reports/kernel/latest.json`, first 15 lines | R5: `verdict`, `checked_at`, `lean_version`, `toolchain_pin`, `dirty` |
| `Projects/AgenticCapital/reports/kernel/name-index.txt`, first line | R4: the `toolchain=` value |

If `latest.json` or the name index is missing, no current result exists. Say so; don't fall back to an older
report or to another repository's.

**With a shell (only agents whose `execute` grant and command limits allow these commands):**

```bash
cd Projects/AgenticCapital/lean
cat lean-toolchain .lake/packages/mathlib/lean-toolchain             # P1 and P4: must be equal
grep -n '^rev' lakefile.toml                                         # P2
python3 -c "import json; print([(p['rev'], p['inputRev']) for p in json.load(open('lake-manifest.json'))['packages'] if p['name']=='mathlib'])"   # P3
python3 -c "import json; d=json.load(open('../reports/kernel/latest.json')); print(d['toolchain_pin'], '|', d['lean_version'], '|', d['dirty'], d['checked_at'])"   # R5
```

`lean --version` in this directory shows the release elan actually picks. If that toolchain isn't installed yet,
elan may download it and write to `~/.elan`, so run it only where installing is allowed.

## Rules by agent

| Agent | Most at risk of | Rules |
|---|---|---|
| `@statement-formalizer` | Mathlib names or coercions from the wrong release in a stub | R1, R4, R6 |
| `@fidelity-auditor` | reading a definition as it is in a different release | R1, R4 |
| `@proof-strategist`, `@logic-articulator` | lemmas that don't exist under the pin | R4, R6 |
| `@tactic-planner` | tactic or `simp`-set behaviour from another release | R4, R6 |
| `@lean-prover` | its own note's "v4.34.1" (W1 in the report); a build error that tempts a version switch | R2, R3, R7, R8 |
| `@counterexample-hunter` | `decide` or instance behaviour from another release | R1, R7 |
| `@axiom-auditor` | citing a report or index from another pin; missing a `lean_version` mismatch | R5, R10 |
| `@engine-advisor` | taking `.machine/profile.json`'s `lean_version` as the pin (see the last table) | R1, R2 |
| `@lean-informalization` | binding a name against another release; an unstamped narration | R1, R4, R5, R6 |
| `@technical-validator` | accepting a version claim without reading the pin | R1, R2, R5 |

## Version register

Update this register whenever a version's status changes (see the integration plan).

| Lean / Mathlib | Harness gates verified | baseAgent instance | Evidence |
|---|---|---|---|
| v4.32.1 / `520045a` | yes, mathagents v0.2.1, 2026-10-05 | **pinned (current)** | `latest.json`; startup guide §6 |
| v4.34.1 / `d13f23b` | yes, on mathAgents' own library and on a trial copy of the instance, 2026-10-04 | not adopted; timing is Kevin's (D9) | mathAgents upgrade guide §4 |
| any other | not verified | — | — |

## Known misleading texts (as of 2026-10-05)

| Text | Says | Read it as |
|---|---|---|
| `@lean-prover`, Project-Specific Notes | "Lean and Mathlib are pinned at v4.34.1; see `.claude/skills/tool-lean-4` …" | mathAgents' pin. baseAgent is on v4.32.1 and has no such skills. Filed upstream as H6. |
| Charter D8 (vendored) | "Pin Lean + Mathlib v4.34.1" | the harness's pin; D9 governs the instance |
| mathAgents `docs/lean-toolchain-upgrade.md` | v4.32.1 → v4.34.1 throughout | a trial on a copy, never applied (handoff H5) |
| `.machine/profile.json`, `lean_version` | a Lean version | the default toolchain where `probe_machine.py` ran, which sets no directory. Not the pin. Filed as H6. |
