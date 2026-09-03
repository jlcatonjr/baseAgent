# Conclusion and Executive Summary

Prepared by: Claude Code (ResearchTeam conclusion-expert / primary-producer roles, baseAgent)
Date: 2026-09-03
Status: **Phase-4 deliverable.** Synthesizes `01`–`03`. Cleared the fail-closed citation/claim gate
(`@reference-manager`, 2 blockers fixed) and the `@adversarial` bias re-audit (findings folded).

---

## Executive summary

This project compared **agentteams** — the agent-infrastructure generator this repository runs on —
against seven external agentic harnesses (OpenAI Agents SDK, Claude Agent SDK / Claude Code,
LangGraph, Microsoft AutoGen / AG2, CrewAI, MetaGPT, GitHub Copilot agents) across four dimensions
plus a symmetry axis: **security, division of labor, structured coordination, other features,** and
**each competitor's own first-class axis (D5)**. Every agentteams claim is grounded in an on-disk
repository path; every external claim was verified against official documentation fetched 2026-09-03,
or marked UNVERIFIED and excluded.

**The central finding is a category distinction, not a ranking.** agentteams is a governance-and-
artifact **generator** — it emits role personas, a constitution, reference data, and audit tooling
that run **on top of a host harness** (Claude Code today). The runtimes surveyed are that execution
substrate. The two are **complementary layers, not substitutes**:

- On the runtimes' axes — **runtime-enforced permissioning, OS sandboxing, durable stateful
  execution** — agentteams does not *enforce at runtime* and depends on its host for the actual
  boundary. **Important correction (operator-flagged):** on OS sandboxing agentteams is **not** a
  passive inheritor — it ships a **generative OS-confinement emitter** that produces the macOS
  Seatbelt profile and sandbox configuration for **both the Claude and Goose provider namespaces**
  (D1.10), i.e. harness sandboxing that *cooperates with each provider's harness*, which the host is
  *configured* to enforce (macOS-only for Goose; **no pinnable release tag**; enforcement UNVERIFIED
  until a deny test passes). The
  **Claude Agent SDK** is still the strongest enforced-at-runtime substrate surveyed (deny-beats-
  bypass, hooks-as-enforcement, OS sandbox, unliftable protected paths); **LangGraph** owns durable,
  stateful graph execution; the **OpenAI Agents SDK** owns runtime guardrail code plus default tracing.
- On agentteams' own axes — a **fail-closed anti-fabrication citation/claim audit**, a **mandatory
  planned-and-audited multi-agent process** (plan + machine-readable step ledger + consistency
  closeout), **generated/living multi-role infrastructure**, and an **auditor/producer role
  separation** — **no surveyed competitor offers an equivalent mechanism at all.** The important
  honesty qualifier, forced by the adversarial re-audit: most of these are **declared governance or
  script-assisted convention, not a runtime-enforced floor**. Only fail-closed decision signing
  (D1f), the mechanical half of the citation audit (D4a), and infrastructure regeneration (D4b) are
  actually enforced by agentteams' own code; the rest depends on agent compliance and the host.

**Practical upshot.** The strongest real configuration is **agentteams' governance layer over the
Claude Agent SDK's enforced substrate**: one supplies the audited process and division of labor, the
other supplies the runtime floor agentteams cannot enforce itself. For a fast, single-developer
coding task, agentteams' ceremony (37 role files, a plan+CSV on every multi-step request, per-step
re-audit) is **overhead a leaner harness rightly omits**; for source-grounded, audited, multi-agent
research deliverables — the workload that produced this very report — that ceremony is the point.

## Answering the research question directly

> Which systems provide the features agentteams provides, and how do they compare?

- **Security (D1):** Partially. The runtimes provide *stronger, runtime-enforced* security than
  agentteams enforces itself; agentteams contributes three things they lack — an explicit
  **instruction-authority / content-is-data** stance, **fail-closed decision signing**, and a
  **cross-provider OS-confinement emitter** (it generates the Claude/Goose sandbox boundary the host
  is configured to enforce, D1.10) — but its broader constitution is declared policy, and the
  confinement it emits is enforced by the host, not by agentteams (macOS-only for Goose, no pinnable
  tag, enforcement unverified).
- **Division of labor (D2):** Yes, broadly. Every system has first-class roles; agentteams and
  MetaGPT uniquely ship an **auditor/producer separation**. agentteams' 37-role governance hierarchy
  is the richest default, but its per-role capability limits are the host harness's `tools:`
  enforcement, not its own.
- **Structured coordination (D3):** Two different senses. Runtimes coordinate *execution* (Runner
  loops, state graphs, group chats — all runtime-enforced); agentteams coordinates *process* (a
  planned, ledgered, audited workflow) that **no competitor offers natively**, but as convention. Its
  coordination *state* is durable and resumable (the steps-CSV status lifecycle and the `.coord.csv`
  "durable source of truth"); what it lacks is **execution checkpointing** of a running agent (a
  genuine gap vs. LangGraph).
- **Other (D4):** agentteams' most differentiated territory — **source-verification auditing**,
  **living generated infrastructure**, and a **machine-checkable eval/verification suite** (D4.8, CI
  enforcement unverified) are unmatched in the set; its cross-framework portability claim is currently
  **stale**; and its
  observability is generation/governance/delivery provenance (a *different kind*), with no runtime
  span-tracing (the OpenAI SDK leads on that axis).
- **D5 (competitors' own axes):** agentteams scores **Absent** on emergent conversational
  coordination (AutoGen), durable graph execution (LangGraph), enforced runtime/OS substrate (Claude/
  OpenAI), and software-factory pipelines (MetaGPT) — recorded as real losses, not reframed as
  virtues.

## Where agentteams is behind (carried from 03 §7, unsoftened)

1. No runtime/OS *enforcement* of its own; the hard runtime floor is executed by the host (gap G3) —
   though agentteams does *emit* the cooperating confinement boundary (D1.10), macOS-only for Goose,
   with no pinnable release tag and enforcement-unverified until a deny test.
2. No *execution*-durable state — its coordination ledger is durable and resumable (steps-CSV status +
   `.coord.csv`), but it has no execution checkpointer/resume of a running agent (LangGraph, Claude
   SDK lead on that sub-axis).
3. Cross-framework portability is **stale** (framework-watch snapshot 29 days overdue; gap G2).
4. Observability is coarse logs, not span-level tracing.
5. Release-candidate maturity (`1.0.0rc6`, open CLI remediation items; gap G1).

## Threats to validity

1. **Self-referential bias.** agentteams is the home system. Mitigated by neutral pre-frozen
   dimensions, a symmetry axis (D5) on which agentteams is scored as losing, an enforced-vs-declared
   split that downgraded several agentteams cells from NE to ND after adversarial challenge, an
   overhead score, and an equal-depth external pass (OpenAI SDK). Residual bias cannot be claimed
   zero, but two independent `@adversarial` passes materially corrected it.
2. **Source-type asymmetry.** agentteams is grounded in on-disk paths (directly checkable); external
   systems in vendor DOCS (one PRIMARY: MetaGPT). DOCS describe intended behavior, not observed
   behavior — "well-formed is not resolved." No runtime behavior of any external system was executed
   or tested; claims are documentary.
3. **Snapshot/version risk.** External docs fetched on a single date (2026-09-03); frameworks version
   rapidly (the AutoGen/AG2 fork is a live example). Every external entry carries a fetch date.
4. **Coverage gaps.** MetaGPT and Copilot were surveyed to lighter depth; several items are UNVERIFIED
   (`02` §8) and were excluded from load-bearing use — a sourcing limitation of this study, not a
   capability claim about those systems.
5. **Out of scope.** No latency/token-cost benchmark; on that axis agentteams' ceremony would show as
   a liability, which this map does not measure and does not deny.

## Recommendation for follow-on work

- Treat agentteams and a chosen runtime as a **stack**; document the exact enforcement each layer
  contributes (which agentteams ND items become NE under Claude Code vs. Copilot).
- Refresh the framework-watch snapshot before any live portability claim (clears G2).
- If durable multi-agent runs are needed, integrate a checkpointing runtime (LangGraph-style) rather
  than extending agentteams' declarative layer to do it.

*Compile gate: PASSED after remediation. A clean pass means the deliverables are WELL-FORMED and
source-traceable — not proof that any external framework behaves exactly as its documentation states.*
