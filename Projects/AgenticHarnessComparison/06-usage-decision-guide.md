# Usage Decision Guide and Combined Conclusion:
# agentteams Alone vs. baseAgent + agentteams

Prepared by: Claude Code (ResearchTeam conclusion-expert / primary-producer roles, baseAgent)
Date: 2026-09-03
Status: **Phase-6 deliverable.** Synthesizes 01–05 into a decision framework. Grounding as in 05
(`brief.json`, `Projects/CapabilityArchitecture/**`, `01`); external comparison from `02`.

---

## 0. The decision in one sentence

**Use agentteams alone when your agents are trusted authors and the host harness already enforces the
runtime floor; add baseAgent when your agents are assumed-adversarial LLM/Goose agents that need
per-agent object-capability confinement enforced at runtime.**

## 1. The governing distinction

From 01–05, agentteams and baseAgent occupy different layers:

- **agentteams** = governance + generation (constitution, 37 roles, plan/ledger, source-grounded
  audit) **+ Layer-D confinement *provenance*** (it emits the sandbox config). Its security is mostly
  `ND→host`: **declared or emitted; something else enforces** (gap G3).
- **baseAgent** = the **runtime enforcement substrate** (four-layer ocap confinement A/B/C, durable
  revocation/budget state, VM execution persistence) for the *augmented, assumed-adversarial* agent
  tier of an ABM.

So the question is never "which is better" — it is **"does my workload need agentteams' governance
only, or also baseAgent's runtime enforcement?"**

## 2. Decision table

| If your situation is… | Then use… | Because… |
|---|---|---|
| Authoring research/reports, governed multi-agent *work product*, on a host harness (Claude Code/Copilot) that already enforces tools/permissions | **agentteams alone** | You need audited process + division of labor + source-grounding; the host supplies the runtime floor (this very report was produced this way). No adversarial per-agent confinement is needed. |
| Generating/maintaining agent-team infrastructure for a Claude Code or Copilot project | **agentteams alone** | agentteams' core job is emitting/maintaining that governance infrastructure; the consuming harness enforces at runtime. |
| Latency/overhead-sensitive, single-operator, trusted tasks | **agentteams alone (or a leaner harness)** | The plan+CSV/closeout ceremony is worth it for audited deliverables, not for fast trusted coding; baseAgent's WASM/SES/VM machinery would be pure overhead. |
| Running LLM/Goose-augmented agents that are **assumed adversarial** and must not exceed granted authority | **baseAgent + agentteams** | Only baseAgent's Layers A/B/C *enforce* per-agent POLA confinement at runtime; agentteams alone can only *declare/emit* it (G3). |
| An **ABM simulation** mixing many plain agents with some LLM-augmented agents | **baseAgent + agentteams** | baseAgent keeps plain agents native/fast (zero confinement cost) while confining only the augmented ones (`brief.json` SECURE+EFFICIENT+FLEXIBLE); agentteams governs the research/build process around it. |
| **Production deployment** of confined agents needing durable revocation/budget state + execution persistence | **baseAgent + agentteams** | baseAgent's SQLite persistence (`serve/store.py`) and Lima-VM lifecycle supply execution durability (D3e) agentteams lacks; agentteams supplies the audited governance + Layer-D emission. |
| You need the emitted OS-confinement boundary to actually confine on the target OS | **baseAgent + agentteams, then run the deny test** | agentteams emits Layer D; baseAgent enforces Layer C — but enforcement is verify-before-trust (macOS-only Goose, no pinnable tag, UNVERIFIED until deny-tested). |

## 3. What each configuration gets you (and its ceiling)

### agentteams alone
- **Gets:** audited, source-grounded, role-specialized multi-agent *process*; anti-fabrication
  citation/claim gate; living generated infrastructure; cross-provider sandbox *emission*;
  machine-checkable eval suite; durable *coordination* ledger.
- **Ceiling:** enforcement is the host's, not agentteams'. Runs adversarial agents no more safely than
  the host harness does. No per-agent ocap confinement, no execution checkpointing, no runtime span
  tracing. Appropriate when agents are trusted and the host floor suffices.

### baseAgent + agentteams
- **Gets:** everything above **plus runtime object-capability enforcement** (Layers A/B/C), durable
  revocation/budget state, VM execution persistence — i.e. **gap G3 and the execution-durability gap
  closed**. This is the configuration for **actually-adversarial** LLM/Goose agents at ABM scale.
- **Ceiling:** enforcement is **designed and partly wired, not fully proven** — macOS-only Layer D,
  BUILD-GATED Capability-Manager, deny-test-UNVERIFIED; still no runtime execution tracing; heavier
  (WASM/SES/VM). Overkill for trusted authoring.

## 4. A short heuristic

1. **Are any agents assumed adversarial (LLM/Goose-augmented, running untrusted code)?**
   - No → **agentteams alone** on your host harness.
   - Yes → continue.
2. **Do you need those agents *confined at runtime* (POLA-enforced), not just declared-governed?**
   - Yes → **baseAgent + agentteams** (baseAgent enforces; agentteams governs + emits Layer D).
   - No (host harness confinement is enough) → **agentteams alone**.
3. **Deploying to production with durable state / persistence needs?**
   - Yes → **baseAgent + agentteams**, and **run the platform deny test** before trusting the boundary.

## 5. Combined conclusion

Across the whole study (01–06): **agentteams is a governance/generation layer, not a runtime; its
security, division-of-labor bounds, and coordination are largely *declared or emitted*, real only to
the extent a host enforces them.** External agentic harnesses (Claude Agent SDK, OpenAI Agents SDK,
LangGraph, AutoGen/AG2, CrewAI, MetaGPT, Copilot) each *enforce* their own slice of D1–D4 at runtime
but offer nothing equivalent to agentteams' audited process, source-grounding, living infrastructure,
or cross-provider sandbox emission. **baseAgent is the substrate that turns agentteams' declared and
emitted controls into runtime-enforced ones** — its four-layer object-capability confinement
(A/B/C, with agentteams supplying Layer D as provenance) is **designed to close** agentteams' central
gap (G3), and its persistence the execution-durability gap (D3e) — a designed, partly-wired,
verify-before-trust posture (§4 of 05), not a deny-tested running system.

Therefore:

- **agentteams alone** is the right tool for **trusted, audited, source-grounded multi-agent work
  product** on a host harness that already enforces the runtime floor — the majority of research and
  documentation workloads, including this report.
- **baseAgent + agentteams** is the right tool when the agents themselves are **assumed adversarial**
  and must be **confined at runtime** — ABM simulations and production deployments of LLM/Goose agents
  where per-agent POLA enforcement is a hard requirement.

The honest ceiling on the stack: its enforcement is a **designed, partly-wired, verify-before-trust**
posture (macOS-only, untagged, BUILD-GATED in parts, deny-test-UNVERIFIED), and it adds no runtime
execution tracing. Neither configuration is a universal winner; the choice follows entirely from
**whether your agents are trusted authors or confined adversaries.**

*Compile discipline: this and 05 are held to the same fail-closed citation/claim gate as 01–04;
`[INTERNAL, adjacent-repo]` and UNVERIFIED items are flagged, not relied upon as proven.*
