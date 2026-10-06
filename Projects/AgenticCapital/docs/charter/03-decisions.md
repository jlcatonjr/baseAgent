# mathAgents — Operator Decision Record

Decisions that bind the harness. Change them only by a new dated entry, never by editing an old one.

## 2026-09-30 — Founding decisions

| # | Decision | Consequence in the repo |
|---|---|---|
| D1 | Proof standard is **Blueprint + Lean**. The Lean kernel judges validity; a human judges statement fidelity. | `scripts/check_proof_integrity.sh` (G-KERNEL); G-FID human gate |
| D2 | All five domains are in scope: applied/modeling, research-level mathematics, competition, logic/foundations, and proofs used in the philosophy of science. | `brief.json` project goal; `engines.suited_domains` enum |
| D3 | The symbolic-logic layer consists of: formal statement + fidelity, proof-strategy skeleton, explicit derivations, and tactic-level plans. | Pipeline stages 1–4 (`01-initiating-prompt.md` §4) |
| D4 | Logic choice is a **declared object logic**. Classical is the default; non-classical logics are deep embeddings. | `references/object-logics.json` |
| D5 | Human gates: statement fidelity (G-FID), axiom/assumption changes (G-AX), and counterexample verdicts (G-CX). The operator may direct *kernel-as-judge* for one conversation only. Agents offer that option whenever they request feedback at a gate. | Agent specs (Phase 2); `references/axiom-allowlist.json` |
| D6 | Engines: default to Lean automation. Offer the alternatives at session start, and whenever `@engine-advisor` judges they would help. | `references/prover-engines.json` + schema |
| D7 | Deliverables: proof dossiers, methods literature review, harness evaluation, and a reusable proof library. | `brief.json` components |
| D8 | Pin Lean + Mathlib **v4.34.1** and use stable tags only. Bump the pin in a dedicated wave that re-runs G-KERNEL. | `lean/lean-toolchain`, `lean/lakefile.toml` |
| D9 | **Kevin decides the timing** of the AgenticCapital upgrade from v4.32.1 to this pin. Kevin will be invited to this repository as a collaborator. | Done: Kevin (`selfreferencing`) is a collaborator (D16a). On 5 Oct 2026 he chose to stay on v4.32.1 (baseAgent `Projects/AgenticCapital/integration/kevin-reply-2026-10-05-update.md`) |
| D10 | Several machines with different GPUs use this repository. Engine availability is a **per-machine** fact that `scripts/probe_machine.py` writes to `.machine/profile.json` (not committed). It is never hard-coded in the registry. | probe script; the registry holds only `resource_needs` |
| D11 | Pilot set: P1 IMO 1959 P1 · P2 Lewis triviality · P3 finite Dutch book · P4 modal K/S4 soundness · P5 AgenticCapital `count_optimality`. | Phase 3 dossiers |
| D12 | Dossiers are Markdown with Chicago author-date citations, plus a generated blueprint. **Committed environment files standardize the libraries used on every machine.** | `environment.yml`, `requirements-engines.txt`, `lean/lake-manifest.json`, `scripts/bootstrap_env.sh` (Lean via `scripts/install_lean.sh`) |
| D13 | The GitHub remote is **private** for now. A public, Apache-2.0 proof-library repository will be split out once the library is stable. | `origin` |

## 2026-09-30 — Clarifications (recorded by the orchestrator; not new operator decisions)

| # | Clarification | Consequence in the repo |
|---|---|---|
| C1 | D7 lists the four deliverables the operator selected. The charter (§8) and `brief.json` add a fifth, the **Harness Specification**. The operator required that the harness be "derived from research", and this is the artifact that records that derivation. | `brief.json` component `harness-spec` |
| C2 | Open work lives in a separate `MathAgentsWIP` library, and G-KERNEL issues **per-declaration** verdicts (`proved`/`open`/`failed`). A theorem stub therefore never changes the status of a proved result. | `docs/kernel-gate.md`; `lean/lakefile.toml` |
| C3 | D4 says non-classical logics are deeply embedded. A probability function on a finite Boolean algebra of propositions is a **theory inside `classical-hol`**, not a non-classical object logic, so a shallow treatment is correct for it (`finite-probability`). A probabilistic **logic** over a deeply embedded language, such as probability over sentences of an embedded conditional language (pilot P2), requires a deep embedding together with that language (`stalnaker-conditional`). Recorded 2026-10-01 after the harness-spec conflict audit. | `references/object-logics.json`; spec DD-55 |
| C4 | The methodology-coverage gate applies to every `reports/dossiers/<slug>/interpretation.md` (`brief.json` `methodology_coverage`, via researchteam `07033f8`). It exits 0 when no dossier units exist, because there is nothing to gate. Its tests live upstream in researchteam (`scripts/tests/test_methodology_coverage.sh`). Recorded 2026-10-01. | `brief.json`; spec DD-45 |

## 2026-09-30 — Governance decisions (second session)

| # | Decision | Consequence in the repo |
|---|---|---|
| D14 | **Strict decision signing stays on.** Agents can never author their own clearances. This is D5's human-gate principle applied to the harness itself. | `brief.json` `enforce_decision_signing: true`. It must be `true` *before* the first signed re-render, because the brief value is re-emitted into `agent-privilege.json`: a `false` brief would switch strict signing off on the first successful render. |
| D15 | **The HMAC signing key is shared by the operator and Kevin**, who are both co-approvers. It is held outside every repository and exported only in the terminal that runs `researchteam materialize`. It is never given to an agent context. | HMAC is symmetric, so a signature shows that one of the key holders signed, not which one. The approver is recorded in each log row's `conditions` text. |
| D16 | **Kevin gets Admin access.** With Admin he can technically change visibility, so D13 (private) is upheld by agreement between the two admins rather than by repository settings. | Invitation pending Kevin's GitHub username |
| D17 | **researchteam framework fixes.** H-2 (`validate` scope), H-3 (`init` on an empty directory) and H-4 (home paths in template docs) are fixed upstream now. H-1 is fixed by (i) seeding `enforce_decision_signing: true` in the scaffold and documenting the signed first run, and (iii) proposing a pristine-scaffold exemption to agentteams through a handoff. | Fixes in researchteam; mathAgents picks them up via `researchteam update` |
| D18 | **CI runs G-KERNEL and its tests on pushes and PRs** that touch `lean/`, `scripts/` or `references/`, plus a weekly scheduled run. The estimate is about 10 runner-minutes per run, drawn from private-repo Actions minutes. | Workflow implemented with the Phase 2 harness work. Amended by D36 and D37: real runs took about 100 minutes; the G-KERNEL test suite is now conditional, and an operator-only fallback runner exists |

## 2026-09-30 — Amendments (third session)

| # | Amendment | Consequence in the repo |
|---|---|---|
| D16a | GitHub refuses the Admin role on a repo owned by a personal account (`Cannot assign … permission of admin`). Kevin (`selfreferencing`, also a baseAgent collaborator) was therefore invited as a standard collaborator (push/pull), which is the most access such a repo allows. D13 (private) is consequently enforced by settings: only the owner can change visibility. Admin would require moving the repo to a GitHub organization. | Accepted (Kevin is a collaborator as of 5 Oct 2026) |
| D16b | **John Schuler (`jsschuler`) is invited as a standard collaborator** (push/pull), the same access as Kevin (D16a). He co-authors AgenticCapital, wrote the ZITAgda core that its Lean code ports, and is already a baseAgent collaborator. Operator instruction, 5 Oct 2026. Push access also reaches the governance files, because `main` is unprotected on this plan (IA-03). Constitutional Rule 11 covers agent authorizations, so a human collaborator grant falls outside its literal scope; this gap is flagged for the charter. | Invited 5 Oct 2026 (security log row; account checked against baseAgent's collaborator list and GitHub user id 20523600); pending acceptance |
| D19 | *(Resolved the same day: the Claude and Goose surfaces were re-rendered with operator-signed clearances.)* The first signed re-render (`researchteam materialize`) retargeted the **Copilot** surface only (`.github/agents`: 5 component experts, Lean/Mathlib/leanblueprint references). The Claude Code (`.claude/agents`) and Goose (`.goose/recipes`) surfaces are separate agentteams targets with their own decision logs, and each needs its own operator-signed render (`--framework claude|goose --materialize-native`). | Done; see the `build-log.json` item under Open items |

## 2026-09-30 — Signing-key finding

| # | Finding | Consequence in the repo |
|---|---|---|
| D15a | The three operator-signed `overwrite` clearances dated 2026-09-30 (Copilot first render; Claude and Goose native renders) were signed with the literal placeholder key `...`, because a command block pasted the placeholder verbatim. This was verified by recomputing each HMAC with that key. The signatures therefore authenticate nothing. The clearances are already used, so nothing is reversed. From now on the key is a random 256-bit secret (`openssl rand -hex 32`) held in the operators' password manager, shared with Kevin through that manager, and entered only at the hidden prompt of `scripts/operator/signed_render_all.sh`. It is never stored in a file, a shell rc file or an exported variable, where agents running as the user could read it. | Next signed render uses the real key |

## 2026-09-30 — Limitation of D14 (from the signing-layering review)

| # | Finding | Consequence |
|---|---|---|
| D14a | Strict HMAC decision signing does **not** prevent agent self-clearance. Verification takes its key from the verifying process's environment, and no key is pinned, so an agent can choose its own key, sign a row and pass the gate. This was demonstrated in a throwaway workspace. D14's goal therefore needs trust anchored where agents cannot write: Ed25519 plus committed verify keys plus a merged sandbox configuration. That work is proposed to agentteams. Until then, the operator key ritual provides an audit trail and friction only. | See `docs/reports/2026-09-30-operator-signing-layering-review.md` |

## 2026-09-30 — Signing paused; regeneration is not destruction

| # | Decision | Consequence in the repo |
|---|---|---|
| D20 | Regenerating git-tracked, generated agent files is **not** destructive under C-5, because git history makes it fully reversible. Destructive treatment remains for untracked, dirty or gitignored targets. This was submitted to agentteams as policy input (request 2026-09-30, F-5). | Renders need only a `@security` review row |
| D21 | **Key-signed clearances are paused.** `enforce_decision_signing` is false on all three surfaces, set by the operator with `scripts/operator/pause_signing_and_render.sh` (the auto-mode classifier reserved this change for a human). Each signed log was archived unchanged as `security-decisions.signed-archive-2026-09-30.csv`, with its sha256 recorded in the rotation row. Pending clearances were carried forward and later verified. Signing is to be restored when agentteams resolves trust anchoring (F-1). This supersedes D14 and D15; D14a explains why the loss is small. | `scripts/operator/signed_render_all.sh` kept, marked superseded |

## 2026-09-30 — Codex surface

| # | Decision | Consequence in the repo |
|---|---|---|
| D22 | mathAgents carries an **OpenAI Codex** agent surface, projected by agentteams' Codex adapter from the canonical Copilot team (`agentteams --interop-from .github/agents --framework codex --output . --yes`). This is the same route researchteam uses. The TOMLs are a generated, committed projection and are never hand-edited. The shared `AGENTS.md` stays Goose-owned (the adapter refuses to overwrite it). `researchteam materialize` does not refresh `.codex/`; use `scripts/refresh_agent_surfaces.sh`, which does (D23). | `.codex/agents/` (33 agents), `.codex/README.md`; `scripts/check_render_consistency.sh` step 3b |

## 2026-09-30 — Skills on every skill-capable surface

| # | Decision | Consequence in the repo |
|---|---|---|
| D23 | Skills are complete and in parity on the two surfaces that support them:
  - **Claude Code** `.claude/skills/<name>/SKILL.md`: `recall`, `code-recall`, `todo-from-plan`, `tool-lean-4`, `tool-leanblueprint`, `tool-mathlib`, `tool-pandoc`.
  - **Codex** `.agents/skills/`: the same seven, imported with `agentteams --interop-skills-only`.

  Changes made to get there:
  - Mathlib is marked `needs_specialist_agent`, since it is the library the provers use most. agentteams' default "library" tier gives it only a reference doc.
  - The four flat `.claude/skills/*.md` files were never loaded by Claude Code. `todo-from-plan` was converted to directory form; the stale flat duplicates were removed.

  Copilot and Goose have no skill concept; they receive tool reference docs instead.

  `scripts/refresh_agent_surfaces.sh` is the single repeatable refresh: sync, materialize all surfaces, Codex agents, Codex skills, then the consistency check, which now enforces skill parity. | `.agents/skills/`, `scripts/refresh_agent_surfaces.sh`, check step 3c |

## 2026-09-30 — Bespoke agents; roster hygiene

| # | Decision | Consequence in the repo |
|---|---|---|
| D24 | `interpretation-advisor` is a **bespoke** agent: agentteams has no template for it.
  - **Retargeted** to proof development (statement readings, provenance, method lineage), with mathematics-specific anti-fabrication rules. It advises G-FID and never decides it. It lists readings without ranking them, flags any hypothesis the source does not state as a G-AX candidate, and routes object-logic divergence back to intake. The rewrite was adversarially reviewed.
  - **Canonical file:** `.github/agents/interpretation-advisor.agent.md`. The Claude Code and Goose forms are derived from it with agentteams interop, and Codex through the standard projection.
  - **Roster:** it joins the rosters through `researchteam materialize --adopt-orphans` on every render, because agentteams does not persist adoption.
  - **Removed:** the orphaned `tool-doc-researcher`, which left the roster once the brief had tool metadata, and a scaffold-inherited economics methodology guide.
  - **Refresh:** `scripts/refresh_agent_surfaces.sh` is now update, then derive bespoke agents, then `materialize --adopt-orphans` (which covers every surface, Codex agents and skills, and stale-Codex pruning), then the consistency check. | `.github/agents/interpretation-advisor.agent.md`; `scripts/refresh_agent_surfaces.sh` |

## 2026-09-30 — Phase 1 evidence discipline

| # | Decision | Consequence in the repo |
|---|---|---|
| D25 | Research deliverables form the citation-audit project `reports/`, and the bibliography lives at `reports/references/bibliography.bib` (`brief.json` `reference_db_path`). The reason: `check_citation_integrity.sh` reads `.bib` files *inside* the project and treats top-level `.md` files as deliverables. Every claim in a review must trace to the **evidence layer** `references/phase1-evidence/*.jsonl`, which holds each source's retrieved abstract verbatim plus claims anchored to exact quotes, checked by `scripts/validate_evidence.py`. Sources with no retrievable abstract may be cited only for the existence of the work itself, never for a characterization of its content. | `reports/references/bibliography.bib`; `scripts/validate_evidence.py` |

## 2026-10-01 — Kernel-as-judge override scope

| # | Decision | Consequence in the repo |
|---|---|---|
| D26 | The kernel-as-judge override (D5) covers **G-FID and G-CX only** by default. A G-AX waiver is otherwise meaningless, because the kernel accepts any declared axiom. **Within a session, the operator may explicitly extend the override to G-AX** and direct the agent to proceed automatically. In that case the operator's in-session direction is the human approval. The agent records each approval in `references/axiom-allowlist.json` with `approver` = operator (in-session directive) and the conversation and plan reference, and the result carries the waiver label. Agents never extend the override on their own initiative. | Spec DD-30 |

## 2026-10-01 — Stage agents

| # | Decision | Consequence in the repo |
|---|---|---|
| D27 | The Stage 1–6 domain agents (`statement-formalizer`, `fidelity-auditor`, `proof-strategist`, `logic-articulator`, `tactic-planner`, `lean-prover`, `counterexample-hunter`) are **bespoke** agents on the D24 pattern: canonical in `.github/agents/`, listed in `BESPOKE_AGENTS`, and projected to every surface by `scripts/refresh_agent_surfaces.sh`. The operator approved this on 2026-10-01 ("proceed with items 3 and 4"). Tools postures follow §5, with one recorded amendment, cleared by `@security` (PASS WITH CONDITIONS, 2026-10-01): `statement-formalizer` also holds `execute`, limited in its body to `scripts/check_proof_integrity.sh`, `lake build MathAgentsWIP` and `lake env lean` on WIP files, because a stub must elaborate and be fingerprinted before G-FID. `counterexample-hunter` keeps "Read + Bash" and writes the counterexample log only through `scripts/log_counterexample.py`. Every agent may also hand off (`agent`) and search (`search`). `axiom-auditor`, `engine-advisor` and `lean-informalization` remain specified. | Spec DD-24, DD-25; `scripts/tests/test_stage_agents.sh` reads §5 and this amendment |

## 2026-10-01 — Remaining domain agents

| # | Decision | Consequence in the repo |
|---|---|---|
| D28 | `axiom-auditor` (Read + Bash), `engine-advisor` (Read-only) and `lean-informalization` (Write) are **bespoke** agents on the D24/D27 pattern, with the charter §5 postures unchanged. `lean-informalization` is a copy of baseAgent's agent (commit `9dcabb9`) with a provenance note (DD-31); only its team name, the provenance comment and its Project-Specific Notes differ from the origin. The operator approved building them on 2026-10-01. | Spec DD-24, DD-25, DD-31; `scripts/tests/test_stage_agents.sh` |

## 2026-10-01 — Pilot intake (operator answers, interactive)

| # | Decision | Consequence in the repo |
|---|---|---|
| D29 | **Statement of record when the primary text is inaccessible.** When a primary source is paywalled and the operator has no access, the theorem is formalized exactly as an authoritative survey states it, quoted verbatim and labelled with that survey ("per Egré and Rott 2026"). Fidelity is judged against that statement, and fidelity to the original author's wording stays a recorded open item until a primary copy is available. An openly available primary text is always used when it exists. A non-English source is quoted verbatim in its language, and any English rendering is marked "[our translation]" and is never itself quoted as the source. | P2: Lewis 1976 is paywalled, so the statement of record is the SEP version. P3: de Finetti 1937 is open (numdam, Annales de l'IHP 7(1), pp. 1–68, French); Kemeny 1955 and Lehman 1955 are paywalled, so the converse comes from Vineberg 2022. |
| D30 | **Readings are chosen at project intake.** Whoever initializes a project with mathAgents is shown the Interpretation Brief's readings and chooses; the choice goes on the problem card. The pilots, as worked examples, formalize every reading that can be formalized now, each as a separate theorem: P2 R2, R3 over all probability functions, and R3 over a class closed under conditioning; P3 R1, R2 (the rough converse, which may be refuted under G-CX) and R3. P3 R4 and R5 need Kemeny or Lehman and are deferred as open items. | An intake step that presents readings; problem cards may name several readings. |
| D31 | **Pilot intake choices.** Both pilots proceed in parallel. **P2:** object logic `classical-hol`, with `>` an uninterpreted operation on a Boolean algebra closed under it; Pr finitely additive (G-AX-P2-1); conditional probability as a ratio under Pr(A) > 0 (P2-2); Factorization a hypothesis of the theorem, not an axiom (P2-3, P2-5); R2 narrows the quantifier to one fixed Pr (P2-12); Expansion is to be proved, not assumed (P2-4). **P3:** object logic `finite-probability`, built as a reusable library before P3's Stage 1 (it is registered as planned); de Finetti's canonical bet S·(1_A − q) with stakes of either sign (P3-1, P3-2); normalization for tautologies (P3-3); X a finite Boolean algebra (P3-4, P3-7); finitely many bets, sure loss strictly negative in every state, fair bets (P3-5, P3-6, P3-8). **Engines:** `lean-builtin`, plus z3 installed for counterexample search (its output stays a hint until a Lean witness re-establishes it). **G-FID:** the operator reviews every statement; no kernel-as-judge waiver for the pilots. | Problem cards for P2 and P3; z3 via `requirements-engines.txt`; the finite-probability library. |

## 2026-10-01 — Preferences are settings, not fixed history

| # | Decision | Consequence in the repo |
|---|---|---|
| D32 | **Every operator preference is a changeable setting.** The choices recorded in D26 and D29–D31 (and the D2/D4/D6 intake defaults) live in `references/preferences.toml` (project defaults) and `reports/dossiers/<slug>/preferences.toml` (one dossier's overrides and choices). Each setting records its `choice`, the `alternatives` that could have been chosen, and the decision that recorded it, with a comment explaining each option. The user may change any choice afterwards, for the whole project or for one dossier; the files are the source of truth, and the D-rows record the original choices. A change never rewrites past work. Settings are of two kinds, and each file and `preferences.py show` label them. **Enforced:** the problem card must agree with readings, domain, object logic and engines, so changing one fails the dossier validator until the card is updated; a fidelity record carries `intake_sha256`, the hash of the problem card and the dossier's preferences it was approved against, so updating either, including an advisory G-AX answer, lapses the approval (re-approval of a changed statement then also needs a G-AX record, DD-37); and `kernel_as_judge = never` rejects every waiver record, including D26 in-session allowlist approvals for the dossier. **Advisory:** `sources.*`, `readings.selection` and the `gax.*` answers are followed by the agents and checked at the human G-FID review, where the Lean statement shows whether it honours them. Misspelled or malformed settings fail `preferences.py check`, and a missing project file fails the validator. Operator request, 2026-10-01. | `scripts/preferences.py` (`check`, `show <slug>`); dossier-structure checks; `scripts/tests/test_preferences.sh`; CI |

## 2026-10-01 — Stage 1 hypothesis answers (G-FID review, interactive)

| # | Decision | Consequence in the repo |
|---|---|---|
| D33 | The operator's answers to the hypothesis candidates raised at Stage 1. **P2:** accept R2's two Factorization instances (G-AX-P2-13); R3 assumes Stalnaker's Hypothesis only, with Factorization derived in Stage 2 (P2-14); Stalnaker's Hypothesis over all A, C (P2-15); `>` unconstrained (P2-16); "every probability function" over the one fixed algebra (P2-7); closure under conditioning as encoded (P2-6); congruence over a Boolean algebra accepted (P2-17); the "class is trivial" corollary not now (P2-18). **P3:** no `Nonempty Ω` (P3-15); the axioms as encoded: non-negativity an axiom, pairwise additivity, quotients total (P3-11, P3-12, P3-16); books over any events, loss to the agent (P3-13, P3-14); P3-10 is a proof-route lemma, not a hypothesis. The converse's statement of record stays the flagged survey statement, with de Finetti 1937 p. 8 noted as partial primary support. All are recorded as changeable settings (D32). | `reports/dossiers/p2-lewis-triviality/preferences.toml`, `reports/dossiers/p3-dutch-book/preferences.toml` `[gax]` |
| D34 | **Capability postures and their enforcement (IA-02).** Each agent's canonical `tools:` list (`.github/agents/`) sets its posture: **read-only** (no `edit`, `execute` or `retrieval`; 14 agents), **command-running** (`execute` without `edit`; 6) or **write** (22). No surface may grant more. Enforcement by surface: Copilot and Claude Code apply the tool lists (Claude's Bash sandbox and hooks once `.claude/settings.json` is wired on a machine); Codex applies `sandbox_mode`, which agentteams documents as a default rather than a ceiling; Goose's only file tool, `developer`, also writes and runs commands. **Operator decisions, 2026-10-02:** (a) the Goose risk is accepted for now, so Goose read-only and command-running recipes keep `developer`; OS confinement is deferred; (b) postures belong in `brief.json`, once agentteams' brief schema accepts the field; (c) the operator does not use Codex, so Codex sessions run `scripts/codex_preflight.py` (rule in `AGENTS.md`), whose findings go to agentteams as drafts in `references/agentteams-feedback/`, and the fixes arrive through an agentteams or researchteam update. | `scripts/lib/agent_postures.py`; `scripts/tests/test_stage_agents.sh` (every agent on every surface; known projection gaps tracked by the request `2026-10-03-agentteams-capability-postures.md`); `scripts/codex_preflight.py`; CI path filters on every surface |

## 2026-10-04 — mathAgents as an importable module

| # | Decision | Consequence in the repo |
|---|---|---|
| D35 | **mathAgents is an installable, private Python package, so another repository can use its gates and pipeline agents.** This reverses the 2026-10-01 withdrawal of the Python API (plan `mathagents-python-api`, `workSummaries/daily/2026-10-01.md`; its branch `feat/python-api` is now merged into `feat/importable-module`) for an in-house consumer (baseAgent), not a public release: the package is classified "Private :: Do Not Upload". The package ships the **harness** (gate scripts, Lean templates, record schemas, the object-logic and engine registries, this charter, `docs/kernel-gate.md` and the eleven bespoke pipeline agents). A consuming repository holds an **instance** (`lean/`, `reports/dossiers/`, `references/preferences.toml`, `references/axiom-allowlist.json`), marked by `mathagents.toml`. The gate scripts take the instance root from `MATHAGENTS_ROOT`, so running a gate against an instance, including the Stage 8 snapshot into a declared instance (`mathagents.toml`), is a product path; `snapshot_kernel.py --root` and a snapshot into any other tree stay test-only (`MATHAGENTS_TEST=1`), as cleared for D28. An instance in a subdirectory of a git work tree gets the same append-only G-CX/G-FID comparison as a work-tree root. The G-KERNEL report records `harness_sha256`, the gate logic that produced it. Harness files vendored into an instance are hash-locked (`mathagents.lock.json`), and `mathagents sync` refuses to overwrite a locally edited one. The base axiom envelope cannot be widened by an instance (`scripts/axiom_allowlist.py`). **Per-machine switch:** the architecture is on by default; a machine switches it off with `MATHAGENTS_ENABLED=0` in its gitignored `.env` (the process environment overrides it). Switched off, `mathagents run` exits 3 without running, never 0, so no gate or stage precondition passes vacuously; `mathagents status` tells agents not to dispatch. Operator requests, 2026-10-04. | `pyproject.toml`, `setup.py`, `mathagents/cli.py`, `mathagents/config.py`, `scripts/instance_root.py`, `docs/module.md`, `docs/baseagent-integration-plan.md`; `tests/test_module_packaging.py` |

## 2026-10-05 — CI cost and the fallback runner

| # | Decision | Consequence in the repo |
|---|---|---|
| D36 | **The long G-KERNEL gate-test suite runs only when it can matter (IA-08).** A `changes` job runs it when `lean/`, `scripts/` or the workflow changed since the last verified commit (`scripts/ci_base.sh`), and always on the weekly schedule and on manual dispatch. If that decision job does not succeed (for example, cancelled by a runner outage), the suite runs anyway (fail closed). G-KERNEL itself and every other gate run on every push. Operator decision, 2026-10-05. | `.github/workflows/gates.yml` (`changes` job; `kernel-gate-tests` condition); `scripts/ci_base.sh`; `scripts/tests/test_ci_workflow.py` |
| D37 | **An operator-only self-hosted fallback runner for GitHub runner outages.** On 2026-10-05 a GitHub incident ("delays in assigning GitHub-hosted runners") cancelled CI jobs. The operator chose a self-hosted runner on the operator's Mac: a dedicated account, callable only from that machine (peers use GitHub's runners), manual fallback only. A job reaches it only through a `workflow_dispatch` with `runner=operator-mac` started, and if re-run re-run, by `jlcatonjr`. It runs as a hidden non-admin account with its own group and no access to the operator's home folder. The runner (actions/runner v2.337.0, S-10 vetted, SHA-256 pinned, self-update off) is registered single-use per job by `ci_fallback_run.sh`, never as a service. Its token never appears on a command line. Every exit cleans credentials, the work folder and leftover registrations, and verifies `~/.elan` against a baseline. **Residual risk:** a personal-account repository cannot restrict which workflows use a runner, so a collaborator's branch workflow queued for the label in the window before the runner takes a job could run there, inside the isolated account. The script reports it, and a GitHub organization would close it. `@security`: CONDITIONAL PASS (rows A–D, 2026-10-05). | `scripts/operator/setup_ci_runner.sh`, `scripts/operator/ci_fallback_run.sh`, `docs/ci-fallback-runner.md`; `gates.yml` routing and guard; `scripts/tests/test_ci_workflow.py` |

## Open items

- ~~**Kevin's invitation.** Needs his GitHub username. Owner: operator.~~ Done: Kevin accepted (D16a); John was invited on 5 Oct 2026 (D16b).
- **Agent-team retargeting.** The initial `researchteam materialize` overwrite is blocked. The
  template ships with strict decision signing (`agent-privilege.json`) while `brief.json` has it
  off, so the gate needs an operator-signed clearance. Until that clearance exists, the generated
  agents still carry template-generic research content.
- **Gate follow-ups (code-hygiene advisories, deferred to Phase 2):**
  - ~~Add the CI workflow; the cadence is settled by D18.~~ Done 2026-10-01: `.github/workflows/gates.yml`.
  - ~~Keep the base axiom set once, in `axiom-allowlist.json`.~~ Done 2026-10-01 (`base_axioms`, DD-38).
  - ~~Share allowlist loading between the gate and `validate_registries.py`.~~ Done 2026-10-01: `scripts/axiom_allowlist.py`.
  - Derive the probe's engine list from `prover-engines.json`.
  - Add tests for `unsafe`/`implemented_by`/`extern`, namespaced and `_root_` axioms, and the registry's duplicate-id and default-id checks.
  - Assign doc owners to the bootstrap scripts.
- **Upstream framework issues** (scaffold signing mismatch, `validate` scope, `init` on an empty directory, home paths in template docs). These are recorded as a handoff for the researchteam repository, not patched here.
- **Template home paths in generated indexes.** `.claude/agents/references/build-log.json` and `.goose/recipes/references/memory-index.json` came from the scaffold carrying `/Users/<operator>/…` paths. They are generated artifacts, so the first signed `materialize` should regenerate them. Re-check with a home-path grep after that render. (The two hand-written docs with the same problem were fixed directly in this repo.)
- **Orphaned template agents** (`topic-scoping-expert`, `literature-review-expert`, `main-analysis-expert`, `conclusion-expert`, `interpretation-advisor`, `references/ref-bibtex-reference.md`) remain on disk after the re-render. agentteams reports them but cannot prune them. Removing them is a destructive cleanup that needs `@cleanup` with `@security` clearance.
- **SETUP-REQUIRED:** 14 tool-metadata placeholders (docs URL, API surface, common patterns for Lean 4, Mathlib, Pandoc, leanblueprint), plus `PIP_PACKAGE_NAME` and `DOC_SITE_CONFIG_FILE`. Fill them via `brief.json` `tools` fields; this is `@tool-doc-researcher` work at the start of Phase 1.
- **`.claude/agents/references/build-log.json` is excluded from commits.** agentteams writes absolute, username-bearing skill paths into it (S-8). An upstream request has been filed (`.github/agents/references/cross-orchestrator-requests/2026-09-30-agentteams-absolute-skill-paths-in-build-log.md`). The committed copy is stale (template era) until the fix lands, and local checkouts keep their own regenerated copy.
- **Orphaned agents across surfaces:**
  - `.claude/agents`: 7, including `workstream-expert` and `visual-designer`.
  - `.goose/recipes`: 6, including `bridge-orchestrator` and `tool-pandoc.yaml`.
  - All three surfaces: `references/ref-bibtex-reference.md`.

  Delete them in one `@cleanup` pass with `@security` clearance.
- ~~**Methodology-coverage gate:** retarget from `Projects/<p>/interpretation/interpretive-map.md`.~~ **Resolved 2026-10-01:** the gate is configurable upstream (researchteam `07033f8`) and checks `reports/dossiers/<slug>/interpretation.md` here.
- **agentteams `--adopt-orphans` on Claude Code** adopts `SETUP-REQUIRED.md` as an agent, because it treats every `*.md` in `.claude/agents` as an agent file. The only effect is on the build-log record: Claude Code has no roster list. Reported upstream.
