# Bridge Quickstart Snippet

Use this as your first prompt:

```text
Use the copilot-vscode agent infrastructure through this generic bridge.
Start with the source orchestrator and follow source governance rules.
Do not bypass orchestrator for multi-step, destructive, or cross-repo work.

For 'where is X' / 'have we seen Y before' / thematic questions,
check .github/agents/references/memory-index.json directly (durable prose: work
summaries, plans, CHANGELOG) before grep, or ask a maintainer with
agentteams installed to run a query on your behalf. See
references/bridges/<src>-to-<target>/domain-boundary.md for the
boundary vs project-level retrieval contracts.
```

## No native adapter

This target has no dedicated agentteams framework adapter. The full
team is available in durable, hand-editable form under
`.agentteams/canonical/` (if present) — `team.cai.json` plus one
`agents/<slug>.md` file per agent. Read that tree directly, or generate
it with:
`agentteams --interop-from <source> --interop-source-framework copilot-vscode --framework canonical --output .agentteams/canonical`
