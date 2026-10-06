# Handoff → mathAgents: the pipeline agents must run under an orchestrator (2026-10-05)

**From:** baseAgent (for operator Jim) · **To:** mathAgents maintainers · **Date:** 2026-10-05
**baseAgent state:** branch `fix/mathagents-orchestrator-mediation`; mathagents pinned at `v0.2.1` (`ec704b5`).

**Status (later on 2026-10-05):** M1 and the Lean-version work are being implemented upstream on mathAgents branch
`feat/agent-conformance-lean-version`, guided by the operator's rule that the pipeline agents carry the same
constraints agentteams places on its own non-orchestrator agents. Specifically:
- `agent` is dropped from the six domain agents that held it.
- Each agent gains an Invariant Core (⛔), with orchestrator return and the C-4 pointer.
- `engine-advisor` gains a return handoff.
- A new `lean_docs` gate resolves the documentation for the instance's pinned Lean and Mathlib.

Two agentteams changes back this, on agentteams branch `feat/version-sourced-tools-writer-dispatch`:
- a `version_source` field on tool entries;
- an `AR_WRITER_DISPATCH` contract check.

M2 is implemented on the same mathAgents branch:
- `sync --write` and `agents export` refuse a destination with no `orchestrator.agent.md`, before writing
  anything, and point to instantiating an agentteams team there.
- `doctor` reports a missing orchestrator as a problem.
- `doctor` lists exported agents absent from the orchestrator's `agents:` roster as an advisory line only, so
  baseAgent's CI stays green until the signed fold-in.

baseAgent adopts all of it with a pin bump and `mathagents sync --write`. baseAgent already has an orchestrator,
so the sync passes, and `doctor` will print the nine as not yet in the roster until the fold-in.

## The norm, and how the agents break it

Operator directive: only the orchestrator holds a team's write authority. A stage agent writes only its own
stage's artifact, and only when the orchestrator dispatched it. Any team that uses the pipeline agents includes
an orchestrator. Where a team has none, an agentteams team is instantiated so that it does.

The exported agents (v0.2.1, as rendered into baseAgent's `.github/agents/`) break this in two ways.

### M1. Write-capable agents can dispatch each other

Five agents hold `agent` and list a write-capable peer in `agents:`. `statement-formalizer` also holds `agent`, but
its peers are advisors (`interpretation-advisor`, `adversarial`). `axiom-auditor` and `fidelity-auditor` list
peers without holding `agent`.

| Agent | Own write grants | Write-capable peers it can dispatch |
|---|---|---|
| `proof-strategist` | edit | statement-formalizer, logic-articulator, tactic-planner, counterexample-hunter |
| `logic-articulator` | edit | proof-strategist, tactic-planner |
| `tactic-planner` | edit | lean-prover, logic-articulator |
| `lean-prover` | edit, execute | tactic-planner, statement-formalizer, counterexample-hunter |
| `counterexample-hunter` | execute | lean-prover |

All nine are `user-invocable: false`. The eight with an `agents:` line list `orchestrator` (`engine-advisor` has none). Even so, a chain such as
strategist → planner → prover runs writes with no orchestrator in the loop. The Claude copies keep `Task`, which a
Claude Code subagent cannot use anyway, so there the copies only mislead.

**Requested:**
- Drop the `agent` dispatch tool (Claude: `Task`) from every domain writer.
- *As implemented upstream:* agentteams' producers keep `agents:` and `send: false` handoffs without the dispatch
  tool, and primary-producer is the model. So the peer lists stay, as inert buttons a human or the orchestrator
  acts on. Cutting them to `['orchestrator']` was this note's first proposal; it was dropped for consistency
  with agentteams.
- Narrowing grants is not privileged (C-3), but consumers will need a re-sync.

### M2. Export doesn't check for an orchestrator

`mathagents init --agents-to` and `sync --write` export into any directory. A consumer without an
`orchestrator.agent.md`, or one whose orchestrator never dispatches the agents, gets a working pipeline with no
orchestrator. baseAgent's own `@orchestrator` roster still names none of the nine: the fold-in widens its grant
and waits for a signed decision.

**Requested:**
- Make `sync --write` and `init --agents-to` refuse, with a clear message, when the target has no orchestrator.
- Offer a path that instantiates an agentteams team there (`agentteams --description <brief> --output <dir>`).
- Have `doctor` warn when the orchestrator's roster omits the exported agents.
- Document in `docs/module.md` that consumers fold the agents into their orchestrator roster
  (`--adopt-orphans`).

## What baseAgent did meanwhile (no action for mathAgents)

- An orchestrator-mediation rule now sits in `.claude/CLAUDE.md` (mathAgents block) and in the Project-Specific
  Notes of both orchestrator files. It is mirrored in `docs/mathagents-integration-startup.md` §11. The agent
  files themselves are untouched.
- The roster fold-in is prepared for a signed `@security` decision. The guide gives the command, run in a scratch
  copy, because `--overwrite` would re-render every agent file.
