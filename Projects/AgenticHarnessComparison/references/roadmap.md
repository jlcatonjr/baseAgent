# Research Roadmap — Agentic Harness Comparison

Status as of 2026-09-03. Phases 0–1 drafted this session; Phases 2–4 are **scoped and gated here
but deferred** (they require network-backed source verification, one framework at a time).

## Phase 2 — Literature / documentation review (`02-literature-review.md`)

For each candidate system in `00-topic-scoping-and-research-plan.md` §5, before any claim is written:

1. Locate the **official documentation** (and any primary literature) for the specific mechanism
   under each dimension D1–D4.
2. **Verify existence** against an authoritative record; **read** the relevant section where
   fetchable; record a **fetch date** and a source-type label (`PRIMARY`/`DOCS`/`BLOG`).
3. Replace the corresponding NOT-YET-GROUNDED placeholder in `references/bibliography.bib` with a
   real, stamped entry. **A placeholder may not be cited.**
4. **Prune** any candidate for which no adequate source exists — do not pad the comparison with
   guessed capabilities.

5. **Equal-depth pass (anti-bias, folded from `@adversarial`).** Survey **at least one competitor
   to full D1–D5 mechanism depth** before Phase 3 applies the rubric, to break the
   agentteams-favoring grounding-density gradient. Thin sourcing on a dimension is reported as a
   *sourcing limitation of this study*, not a capability gap of the system.

**Gate:** `@reference-manager` fail-closed verification + the 2-fold citation/claim audit
(`docs/citation-claim-audit-protocol.md`). Well-formed ≠ non-fabricated.

### NOT-YET-GROUNDED checklist (mirror of the bib register)

| Target | Dimension focus | Status |
|--------|-----------------|--------|
| LangGraph | D3 coordination (graph/state), D2 roles | NOT-YET-GROUNDED |
| Microsoft AutoGen / AG2 | D3 group-chat coordination, D2 roles | NOT-YET-GROUNDED |
| CrewAI | D2 role/crew model, D3 process | NOT-YET-GROUNDED |
| MetaGPT | D2 SOP roles, D4 artifacts | NOT-YET-GROUNDED |
| OpenAI Agents SDK / Swarm | D3 handoffs, D1 guardrails | NOT-YET-GROUNDED |
| Claude Agent SDK | D1 permissions, D2 subagents | NOT-YET-GROUNDED |
| Claude Code sub-agents | D2 subagents, D1 permission model | NOT-YET-GROUNDED |
| GitHub Copilot agents | D2 chat modes, D3 tasks | NOT-YET-GROUNDED |

## Phase 3 — Comparative analysis (`03-comparative-analysis.md`)

Fill the (system × sub-mechanism) matrix under the frozen §4 rubric (Native-Enforced /
Native-Declared / Composable / Library-dependent / Absent-by-design / Absent-gap), one citation per
cell, `UNVERIFIED` where no source exists. Score overhead/ceremony alongside presence. Write the
dimension-by-dimension discussion; explicitly record where **agentteams is behind** (see inventory
gaps G1–G3). **Gate:** `@adversarial` bias re-audit + claim/source audit.

## Phase 4 — Conclusion + executive summary (`04-conclusion-and-executive-summary.md`)

Synthesize the parity map; state agentteams' honest position; note threats to validity. **Gate:**
unresolved citation/claim findings block compilation (project Rule 6, fail-closed).

## Standing risks (from plan §8)

- **R1 self-referential bias** — neutral dimensions, symmetric verification, agentteams gaps in scope.
- **R2 fabrication temptation** — hard NOT-YET-GROUNDED gate; nothing external from memory.
- **R3 moving targets** — every external claim carries a fetch date; framework-watch staleness noted.
