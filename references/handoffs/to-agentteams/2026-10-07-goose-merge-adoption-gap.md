# Handoff to agentteams: Goose `sub_recipes` aren't updated by merge-mode `--adopt-orphans` (2026-10-07)

**From:** baseAgent (orchestrator session). **Decision:** Jim, 2026-10-07: hand this to agentteams and wait. Goose
stays blocked in baseAgent (launcher and deny test pending), so there's no urgency.

## Reproduction (read-only, in a git-less scratch copy of baseAgent `origin/main`)
```
agentteams --description .github/agents/_build-description.json --update --merge --shrink-policy preserve \
  --framework goose --project . --materialize-native --adopt-orphans --dry-run --yes
```
Tested on agentteams `729a0ad` (baseAgent's provenance-checked install) and on `main` `da0d674`.

## What happens
1. **Merge mode doesn't adopt on Goose.** No adoption line is printed. The nine mathAgents recipes are reported as
   "orphaned by past team-config changes … not updated by --update". The `orchestrator.yaml` merge touches only fences
   (`authority_hierarchy`, `constitutional_core`, `update_compatibility_source_pack`); `sub_recipes` is never changed.
2. **The overwrite render (`--update --overwrite … --adopt-orphans`, dry run) does adopt,** but it names 10 agents: the
   nine, plus `bridge-orchestrator`, which is bridge-managed and shouldn't become a sub_recipe. A real overwrite run
   is (correctly) blocked by `SEC-GATE/DESTRUCTIVE:overwrite-update`.
3. **The bespoke agents have no Goose recipe.** `lean-informalization`, `wasm-wat-expert`, `ztree-expert` and
   `interpretation-advisor` have none (`interpretation-advisor` is warned about as skipped). On Goose, the adoption
   set is the nine.

## Asks
- **A.** Make gated merge-mode adoption (`adopt-orphans-merge`) update a Goose orchestrator's `sub_recipes`, as #108
  does for the Copilot `agents:` front matter, so no overwrite is needed.
- **B.** Exclude bridge-managed recipes (`bridge-orchestrator.yaml`) from orphan adoption.
- **C.** Keep and extend the orchestrator recipe's existing `## Project-Specific Notes` region (in the template-era
  instructions, at line 323), so baseAgent can add the D39 duties there.

When A–C land, baseAgent will run the gated adoption under a new signed decision. Its `derives_from` will name a
`@security` review row in the team log.

## Correction (agentteams-5c's diagnosis, 2026-10-07)
- **Point 1's cause was wrong.** The merge path does reconcile `sub_recipes` (`goose_recipe_merge.reconcile_sub_recipes`,
  run on every merged `.yaml`). The real cause is in `agentteams/cli/adopt_step.py`:
  - in merge mode, `--adopt-orphans` only fills the routing-rows placeholder (`set_adopted_rows`);
  - it never records `manifest["adopted_agents"]`, so the roster, and therefore the freshly rendered `sub_recipes`,
    lacks the nine.
  - Copilot and Claude look adopted because their routing rows come from the placeholder, while `sub_recipes` is
    derived from the roster.
- **Ask B** is a consistency gap. Adoption's exclusions don't include `bridge_subagents_goose._RESERVED_SLUGS`, which
  the Goose sub_recipe exclusions already use. It's a narrow fix.
- **Ask C** is probably done already (P5a's `ensure_recipe_notes` applies to merged output). It needs a regression
  test, and a check here after a re-render.
- **Ask A widens what a signed decision grants.** A signed `adopt-orphans-merge` row would grant roster membership
  and dispatch targets in `sub_recipes`, not just routing rows, with the slugs unchanged. So the `effect_grants`
  exact-match check wouldn't notice the widening. That is **Jim's decision with `@security`**, raised in agentteams-5c's
  session; agentteams implements nothing until he decides.
