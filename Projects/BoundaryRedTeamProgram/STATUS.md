# STATUS — Boundary / Red-Team Program

**Project:** `Projects/BoundaryRedTeamProgram/`
**Created:** 2026-09-07 · **Author:** Claude (Opus 4.8, ResearchTeam roles), on operator request
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md` (+ `.steps.csv`), row **P4**

## Purpose

A source-grounded account of baseAgent's **adversarial boundary / red-team experiment program** — the
part of the framework that treats a modeled agent holding `model-access` as an *assumed-adversarial
principal* and asks, on a standing cadence, whether the containment ladder (rungs L2–L5) actually holds.
It documents:

1. the **threat model** (T1–T6) and the **attacker tiers** (T0/T1/T2) the program scores against;
2. the **7-phase red-team methodology** and the six self-deceptions (F-1…F-6) that audit the audit;
3. the cross-cutting **RT-1…RT-7 battery** and the **per-ABM boundary cells** (SCH-B*, SUG-B*, ZI-B2,
   AX-B*, DGA-B*), each mapped to a real probe on disk;
4. the two **permanent residuals** — **T6** (exfiltration through the sanctioned LLM endpoint) and
   **host-as-TCB** — foregrounded, never reported as closed.

Source of record on disk: `experiments/harness/boundary.py`,
`.github/agents/references/redteam-methodology.reference.md`, the escape-test batteries
(`sandbox/mac-escape-tests.sh`, `sandbox/confine-run.sh`, `serve/deploy/layerc-escape-tests.sh`,
`serve/deploy/vm-ontarget-egress.sh`), the wasm probes (`wasm/endojs/deny-probe.mjs`,
`wasm/harness/run.mjs`, `wasm/harness/mock-guest.mjs`, `wasm/host/host.mjs`,
`wasm/boundary-evidence.md`), and `docs/residuals-register.md` / `docs/modeling-vs-production.md`.

## Phase status

| Phase | Deliverable | State | Gate |
|-------|-------------|-------|------|
| 0 Scope | `00-topic-scoping-and-research-plan.md` | **DONE** | audit-ready (07 pending orchestrator) |
| 1 Threat model | `01-threat-model-and-attacker-tiers.md` | **DONE** | external-citing; `## References` present |
| 2 Methodology | `02-redteam-methodology-and-self-deceptions.md` | **DONE** | `[INTERNAL]` path-grounded |
| 3 Battery | `03-boundary-battery-RT1-RT7.md` | **DONE** | `[INTERNAL]`; external-citing (RT-5) |
| 4 Per-ABM | `04-per-abm-boundary-experiments.md` | **DONE** | `[INTERNAL]` path-grounded |
| 5 Residuals | `05-residuals-and-honest-ceilings.md` | **DONE** | external-citing; `## References` present |
| 6 Conclusion | `06-conclusion-and-executive-summary.md` | **DONE** | external-citing; `## References` present |
| — Refs | `references/bibliography.bib` | **VERIFIED-BY-COPY** | 20 external entries copied verbatim from the verified pool |
| 7 Audit | `07-adversarial-conflict-audit.md` | **PENDING** | authored by `@orchestrator` — NOT written here |

## Binding discipline (see plan §Binding discipline)

- **Internal claims are path-grounded.** Every claim about baseAgent's boundary program cites a real
  file (and line where apt), verified on disk 2026-09-07, tagged `[INTERNAL]` — the source of record.
  Because this is baseAgent's own subsystem, path-grounded internal evidence is the bulk of the project.
- **No fabricated references.** Every external citation was copied verbatim from an already-verified
  baseAgent bibliography (`Projects/SecurityPOLA/`, `Projects/CapabilityArchitecture/`,
  `Projects/ABMFrameworks/`). No `.bib` entry was invented. `references/bibliography.bib` names the pool
  each entry came from.
- **Well-formed ≠ resolved.** A clean run means WELL-FORMED, not proof of non-fabrication.
- **BINDING REPORTING RULE.** Every boundary claim discloses **T6** (bounded, never closed) and
  **host-as-TCB**. Every reported result states its **medium and ceiling**: L3 confinement is DEFENDED
  in node/V8+SES and under wasmtime; **L4/L5 enforcement is operator-OOB on macOS** (Python mediation is
  *discipline*, not enforcement). An L0/L1 modeling result is never imported as an L3–L5 containment claim.

## Honest-ceiling banner (repeated in every component)

> The in-session probes demonstrate the *boundary tier's confinement property*; they do **not** make
> baseAgent production-ready. L3 confinement + mediation are shown in node/V8+SES and under wasmtime 48;
> **L4/L5 enforcement is the operator's build** (wasmtime fuel/memory, the OS sandbox, the egress proxy —
> absent in-session on macOS). **T6 and host-as-TCB are ⛔ permanent** (`docs/residuals-register.md`).

## Cross-project relationships

- **Reuses** `Projects/SecurityPOLA/` (the *principle* — POLA / object-capability / adversarial-agent
  threat literature) and `Projects/CapabilityArchitecture/` (the four-layer confinement spec A–D). This
  program is the *empirical red-team* over that architecture; it does not restate it.
- **Complements** `Projects/ProductionServingPlane/` (P2), which owns the *enforcement* plane
  (`serve/`, `serve/deploy/`). This project owns the *adversarial probing* of the boundary; the
  Layer-C/egress enforcement it points at lives there.
- **Shares** the containment ladder and RT battery with
  `Projects/TAXONOMY-agent-harness-experiments-across-ABMs.md` §3, §5 (the taxonomy home of the B-cells).
