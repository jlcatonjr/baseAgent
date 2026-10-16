# Handoff to agentteams: baseAgent 1.0 freeze and what it needs from agentteams 1.0 (2026-10-14)

From baseAgent's session, under Jim's decisions of 2026-10-14. Information and requests; agentteams' own session
decides, and needs Jim's go-ahead there. baseAgent pushes nothing to agentteams.

## Jim's decisions
- baseAgent freezes as **1.0.0** (semver from then on); mathAgents freezes as **v1.0.0**, built on **agentteams 1.0
  final**. agentteams completes its own upgrade wave first; Jim cuts the 1.0 tag.
- baseAgent syncs its agent infrastructure to agentteams 1.0 final for the freeze. The **confinement feature
  integrations wait for baseAgent's next release**: the current `confine-run.sh` (baseAgent's `serve/deploy` copy is
  agentteams 75ec59be, 2026-09-01; the current emission is 6779fa05 from 41082570) and `mac-escape-tests.sh`; the
  orchestrator-only write policy with the runner and the sealed status channel; readfs for goose; Codex under the
  launcher with the role gate; the #211 gate-hook outbound gating.

## What would help baseAgent and mathAgents (requests, for agentteams to weigh)
1. A **1.0 final tag** with a short release note listing the wave's consumer-visible changes (#210 refusals and
   `--interop-allow-cooperative`, #212 decision-log migration, readfs pin, enforcement classes per surface).
2. **Codex drift** (baseAgent handoff to mathAgents, 2026-10-13): baseAgent's autosync rewrites the nine
   mathagents-rendered Codex files. A way for a consumer to mark files as owned by another renderer (skipped by
   autosync) would let the freeze hold.
3. The **Goose readfs-only check** that mathAgents #44 waits on (does a readfs-only recipe stop Goose 1.37 adding
   `analyze`/`summon`?).
4. For baseAgent's next release: Linux measurement of the sealed status channel under bwrap (`--check-wiring` refuses
   Linux today), and the egress netns wiring (`egress-netns-wiring.sh` is not in the repo).
5. Stale guide text noticed: SB20 still names `confine-run.macos-ref.sh` (fixed in #87); part-viii:86 still lists
   goose as a write-policy framework (refused since #204).

## Update, later on 2026-10-14 (Jim's decision D48)
agentteams confirmed its 1.0 keeps both gates (M6 go; the injection evaluation run and reported), with no date yet.
So baseAgent 1.0.0 is now cut on the **current pins** (agentteams `b821b3d`, mathAgents v0.2.7) as soon as Kevin's
#123 merges. The agentteams 1.0 sync and the **mathAgents v1.0.0 pin move to baseAgent 1.1.0**, with the confinement
integrations. mathAgents still freezes at v1.0.0 on agentteams 1.0 (D45). baseAgent pauses its agentteams autosync
until that 1.1.0 sync (D49), which stops the Codex drift on the nine mathagents-rendered files in the meantime.
