# Kevin's decision: move AgenticCapital to Lean v4.34.1 (2026-10-06)

**Decision (D9: Kevin decides the timing):** move `Projects/AgenticCapital/lean` from Lean and Mathlib v4.32.1 to
v4.34.1, now.

**Source:**
- Kevin's request was relayed by Jim on 2026-10-06, and Jim confirmed it directly in session baseagent-aa.
- This replaces Kevin's earlier answer of 5 October, "stay on v4.32.1 for now" (`kevin-reply-2026-10-05-update.md`).

**How it's carried out:** `docs/lean-version-update-integration.plan.md`, kind C, with these gates.
- **Harness readiness:** v4.34.1 with Mathlib `d13f23b` is verified in mathagents' `verified-toolchains.json`.
- **The trial and the meaning checks** (statement-types and drift) run on a copy and must finish.
- **The G-FID re-approval gate** is recorded, even though it's vacuous today (no dossiers).
- **Every gate runs on the bump branch** before the merge.
- **The adoption of mathagents v0.2.5** (kind B) merges first.

**Not decided here:** nothing about results or theorem statements. If a statement must change, that is a G-AX
decision for a human, not part of the bump.
