<!-- AGENTTEAMS:BEGIN codex_write_policy v=1 -->
## Write Policy: You Are the Orchestrator

This team runs `write_policy: "orchestrator-only"`. In this top-level session **you are the orchestrator**, the
only agent that writes. Every other agent is read-only and returns proposals; agents granted `agentteams_runner`
stage their writes through it for your approval. Follow the orchestrator agent file's **Write Policy: Applying
Proposals** section in full. In particular:

- **Before every dispatch,** run `agentteams --issue-dispatch --agent <slug> --description <brief>` and put the
  printed nonce in the task as the agent's `dispatch` value. An agent without one can't write.
- **Returned artifacts:** apply them with `agentteams --apply-proposal FILE.json --description <brief>` or
  `--run-request`.
- **Staged writes:** review them with `agentteams --list-staged` and `--show-staged SID`, then decide with
  `--apply-staged SID` or `--reject-staged SID`.
- **At closeout:** run `agentteams --verify-proposal-ledger`.

These commands queue for the operator's runner. If one says no runner is serving, ask the operator to start it.
Reference: the team's `references/write-policy.reference.md`.
<!-- AGENTTEAMS:END codex_write_policy -->
