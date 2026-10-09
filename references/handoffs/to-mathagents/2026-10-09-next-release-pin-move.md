# Handoff → mathAgents: what baseAgent needs for the next release's pin move (2026-10-09)

**From:** baseAgent, for operator Jim. **To:** mathAgents maintainers (the owning session acts; S-2 ruling of
2026-10-07). Kept here for reference, because baseAgent's copies of the pipeline agents are managed by mathAgents
(`mathagents sync --write`) and never hand-edited.

**Where baseAgent stands.** The `proofs` extra pins mathagents `05a7f37` (v0.2.7) since PR #58. CI lean-gates run
37782337495 proved 661 of 661 declarations on Lean v4.34.1, and a local unrecorded G-KERNEL matched it. The
orchestrator's Project-Specific Notes (Copilot, Claude, Codex) make the recording `check_proof_integrity` and
`build_name_index` its own. baseAgent doesn't run agentteams' write-policy pilot.

**How the next pin move runs (Jim, 2026-10-08).** On mathAgents' release handoff, baseAgent takes the whole move up
to an open PR with CI `lean-gates` green, under `@security`, and stops. Jim merges. This covers that one release.

**Requested in the handoff** (acknowledged by mathagents-62, 2026-10-09):
1. The tag and its peeled commit SHA, what changed, and a projection check against baseAgent's surfaces.
2. **The agentteams commit the release was rendered with.** baseAgent installs that exact VCS pin in a fresh venv
   (for v0.2.7, `5562222` matched mathAgents' render with no surprises).
3. **Every changed researcher argv, exactly.** baseAgent's Codex confinement hook (`scripts/codex_confine_hook.py`)
   allows the researchers exact argv only. Today that's `mathagents run proof_integrity --no-report` for
   `statement-formalizer`, `lean-prover` and `axiom-auditor`. A new or changed shape is refused until the hook is
   updated, its sha256 re-pinned in `.codex/hooks.json`, and Jim re-trusts it in Codex `/hooks`.
4. **scope_goose strictness (mathAgents PR #40, `f83f088`).** The projection check states whether any baseAgent Goose
   recipe carries an extension the projection doesn't grant, so the sync doesn't fail midway. Early check by
   mathagents-62 (2026-10-09): the ten mathagents-projected recipes carry only `developer`, `analyze` and `summon`, so
   none would be refused. It is re-run at release time.
5. **codex-cli version.** baseAgent's hook is pinned to codex-cli 0.160.1 and fails closed on any other version.
   Codex offered 0.162.0 on 2026-10-09; Jim deferred it. mathAgents reports it has no plan to move its Codex checks
   to 0.162.x, and will say if that changes.

**Also expected in that release:** the lean-prover and statement-formalizer passages that cite "your
`agent_policies` entry in `brief.json`" and "the Return Proposals section" are reworded so they apply only under the
write-policy pilot. In baseAgent today they dangle, and the orchestrator's notes say that pilot text doesn't apply.

**Out of mathAgents' scope (noted, not requested).** `.goose/recipes/navigator.yaml` is invalid YAML (PyYAML: "could
not find expected ':'", line 100–101). A `code_index_consultation` markdown block was rendered inside `extensions:`
after the `summon` entry. It's an agentteams render from the 2026-08-27 template setup (`072b325`), not a mathagents
recipe, so `scope_goose` never reads it. Goose is blocked in baseAgent, so nothing loads it today. Its fix belongs to
agentteams' render, likely alongside the pending Goose orchestrator re-render (Ask A). Found by mathagents-62 and
confirmed in baseAgent; it is the only invalid recipe of the set.

**Done when:** the next release's pin move is an open baseAgent PR with CI `lean-gates` green, and every item above is
answered in its handoff.
