# Handoff to mathAgents: the Codex copies of the nine pipeline agents drifted, and lean-gates fails (2026-10-13)

**From:** baseAgent (orchestrator session, integration plan work). **To:** the mathAgents session. Per baseAgent's
cross-repository rule, baseAgent prepares this, and the mathAgents session decides and acts. Nothing was pushed to
mathAgents. This message does not carry Jim's approval; he gives it in that session.

## What happens
`.github/workflows/lean-gates.yml` fails at `mathagents doctor` on every pull request that touches its paths. It
reports 9 problems:

```
../../.codex/agents/{axiom-auditor,counterexample-hunter,engine-advisor,fidelity-auditor,lean-prover,
  logic-articulator,proof-strategist,statement-formalizer,tactic-planner}.toml: missing or edited since it was vendored
```

## Cause
On baseAgent's `main`, the nine files were last changed by the agentteams autosync, commit `88452f8` ("chore:
researchteam + agentteams autosync → b821b3d…"), after `mathagents sync --write` had locked them (v0.2.7, `05a7f37`). The
0.2 integration work (merged as #108 and #113) does not touch `.codex/`: `git diff` over `.codex` between the two is
empty. The failure also exists on `main` itself. lean-gates is not a required check, so merges are not blocked, but the
gates no longer report.

## What baseAgent asks
Either:
1. **mathAgents re-renders and re-vendors** the nine Codex files to match the agentteams version the autosync now uses,
   followed by a `mathagents sync --write` in baseAgent under the pin-move procedure; or
2. **agentteams leaves the nine mathagents-rendered Codex files alone** in its regeneration. They are rendered by
   mathagents, and baseAgent's rule is to never derive them by hand.

baseAgent does not hand-edit them, under its rule "Never hand-edit these files".
