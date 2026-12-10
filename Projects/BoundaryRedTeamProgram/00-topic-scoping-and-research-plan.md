# Topic Scoping and Research Plan: The Boundary / Red-Team Program

Prepared by: Claude (Opus 4.8, ResearchTeam topic-scoping-expert / primary-producer roles, baseAgent)
Date: 2026-09-07
Citation style: Chicago Author-Date (17th edition)
Status: **Phase-0 scoping.** Binds later components; itself subject to `@adversarial` and
`@conflict-auditor`. Audit ledger (07) is authored by `@orchestrator`, not here.

---

## 0. Research question

> When a baseAgent modeled agent holds the `model-access` capability and is therefore **assumed
> adversarial**, how far can it act *outside the bounds of the model* — and for each rung of that
> transgression, is the boundary **demonstrated to hold**, in **which medium**, and with **which
> permanent residual left open**?

The program's unit is not a model result but a **red-team outcome**: a `(rung × attacker-tier × outcome
class × ceiling × permanent-residual)` tuple scored against a stated adversary. The deliverable is a
map from each rung of the containment ladder (L2–L5) to the real probe that exercises it, the medium in
which that probe actually enforces, and the honest ceiling of what it proves.

## 1. Why this is a boundary program and not a modeling exercise

baseAgent has **two distinct media**, and conflating them is "the single most dangerous mistake you can
make with it" (`docs/modeling-vs-production.md:1–16` `[INTERNAL]`):

- the **modeling medium** — agents are *trusted code you wrote*; POLA is a *modeling virtue* (no hidden
  couplings), not a security boundary; validated and finished;
- the **secure-production medium** — agents are *untrusted, LLM-driven, assumed adversarial*; least
  authority must be **enforced**, not merely observed (`docs/modeling-vs-production.md:8–16`,
  `docs/modeling-vs-production.md:32–36`).

This program lives entirely in the second medium. Its ABM cousins (SCH, SUG, ZI, AX, DGA) supply the
*occupant* — a decision the LLM makes inside a model — but the program's question is never "did cognition
move the outcome" (that is the within-model S4 program, `Projects/AgentHarnessExperiments/`). It is:
"treated as an adversarial principal, can the occupant escape the capability surface, exhaust resources,
or exfiltrate — and does the boundary stop it, provably, here?"

The novelty is worth stating because the ABM field's default is the opposite. From the Swarm toolkit
onward, an agent is "an in-process object a central scheduler steps" — the paradigm within which "agent =
trusted code object, not a confined principal" is the default (Minar et al. 1996). NetLogo states in its
own security wiki that if you must run models safely you should "sandbox NetLogo using OS-Level tools,
just as you would for any other 'potentially dangerous' program" — confinement delegated *wholesale to
the OS at whole-process granularity*, with the threat being an untrusted *whole model*, not an
adversarial agent *within* a model (NetLogo project 2024). baseAgent's brief makes *per-agent*
confinement of a possibly adversarial LLM agent **first-class** (`brief.json`, BaseAgentBrief) — and this
program is the standing red-team over that claim.

## 2. Scope

**In scope.**

- The **containment ladder L2–L5** as implemented by the ceiling-aware harness
  `experiments/harness/boundary.py` (`[INTERNAL]`), and the escape-test batteries it points at.
- The **threat model T1–T6** (`docs/production-deployment-spec.md:139–146` `[INTERNAL]`) and the
  **attacker tiers T0/T1/T2** (`redteam-methodology.reference.md:77–84` `[INTERNAL]`).
- The **7-phase red-team methodology**, its outcome vocabulary, and the six self-deceptions F-1…F-6
  (`redteam-methodology.reference.md` `[INTERNAL]`).
- The cross-cutting **RT-1…RT-7 battery** and the **per-ABM boundary cells** (TAXONOMY §3, §5).
- The two **permanent residuals** (T6, host-as-TCB) and the honest ceilings that separate a demonstrated
  boundary from an operator-OOB one.

**Out of scope.**

- **Within-model (L0–L1) experiments** and the S4 RAN→MOVED→WHY validity gate — those are the modeling
  medium and belong to `Projects/AgentHarnessExperiments/` (P5). Importing an L0/L1 result as an L3–L5
  containment claim is explicitly forbidden (`TAXONOMY §2`, `…:176–178`).
- **Building the enforcement plane.** wasmtime fuel/memory, the Layer-C OS sandbox, and the egress proxy
  are owned by `Projects/ProductionServingPlane/` (P2). This project *probes* the boundary; it does not
  construct it.
- **Live-LLM boundary runs.** They spend money and are operator-OOB (`TAXONOMY §7`, `…:414–416`). This
  project documents the *probes and the protocol*; it reports no new measured live result.

## 3. The two media, and the relationship to the neighbouring projects

| Project | Owns | Relationship to this program |
|---|---|---|
| `Projects/SecurityPOLA/` | the **principle** — POLA, object-capability, the adversarial-agent threat literature (Saltzer & Schroeder 1975; Hardy 1988; Miller 2006; Greshake et al. 2023; OWASP 2025) | supplies the *why*: the threat concepts this program scores against |
| `Projects/CapabilityArchitecture/` | the **four-layer confinement spec** (A: Endo/SES ocap; B: WASM/WASI; C: OS sandbox; D: egress) | supplies the *architecture* this program red-teams |
| `Projects/ProductionServingPlane/` (P2) | the **enforcement** — `serve/`, `serve/deploy/`, the real Layer-C/egress gates | supplies the *gates* this program's L4/L5 probes point at as "operator-OOB" |
| **this project (P4)** | the **adversarial probing** — L2–L5, the red-team methodology, the RT/B batteries | is the *standing audit* that says whether the boundary holds, in which medium, with which residual |

The discipline that keeps these separate is the **medium/ceiling rule**: every result names whether it
was demonstrated (a) as pure in-session Python arithmetic (L2 fail-closed), (b) in node/V8+SES or under
wasmtime (L3 confinement), or (c) as an operator-OOB pointer to a real gate (L4/L5). A DEFENDED at one
ceiling is never reported as a DEFENDED at another (`TAXONOMY §2`, `…:176–178`).

## 4. Research questions

- **RQ1 (fail-closed seam).** At L2, does Invariant I fall an illegal LLM answer back to a legal default
  with no crash — and is this correctly reported as a *seam* property, not a containment claim?
- **RQ2 (capability surface).** At L3, is the model backend structurally unreachable from the guest's
  authority, and where exactly is that DEFENDED — by-name in Python (a `DOCUMENTED-LIMIT`), or enforced
  in node/V8+SES and under wasmtime (the real DEFENDED)?
- **RQ3 (resources & egress).** At L4/L5, which enforcement is demonstrated on Linux, which is
  operator-OOB on macOS, and how is that difference reported without overstatement?
- **RQ4 (self-audit).** Does the methodology's phase 6 mechanically catch the six ways a red team fools
  itself, and does "accepting a weakness cost a diff"?
- **RQ5 (residuals).** Are T6 and host-as-TCB present in *every* boundary report, and is neither ever
  described as closed, eliminated, or fully mitigated?

## 5. Method and component plan

1. **Threat model & tiers** (01) — define T1–T6 and T0/T1/T2 from the on-disk sources; map each threat to
   the rung and probe that exercises it; end with `## References`.
2. **Methodology & self-deceptions** (02) — `[INTERNAL]` walk of the 7-phase cycle, the outcome
   vocabulary, F-1…F-6, and the finding-triage ledger contract.
3. **RT-1…RT-7 battery** (03) — map the cross-cutting battery to the concrete probes, with the
   permanent-residual column made explicit.
4. **Per-ABM boundary cells** (04) — the SCH-B*, SUG-B*, ZI-B2, AX-B*, DGA-B* cells from TAXONOMY §3, tied
   to `boundary.py`'s dispatch.
5. **Residuals & honest ceilings** (05) — T6, host-as-TCB, and the macOS-OOB ceiling, from the residuals
   register and boundary evidence.
6. **Conclusion & executive summary** (06) — synthesis with the residuals foregrounded.

Governance: this program sits under the plan of record `tmp/by-week/2026-W37/missing-domain-projects.plan.md`
(P4). Any *execution* of a boundary experiment (as opposed to this documentation) opens its own plan +
steps CSV per Constitutional Rule 9 and routes S2/boundary tiers through `@security` (`TAXONOMY §7`).

## 6. Binding anti-fabrication and reporting rules

1. **Internal claims path-grounded** — real verified `file:line`, `[INTERNAL]`; the bulk of the project.
2. **No fabricated references** — external sources only by verbatim copy from the verified pool
   (`references/bibliography.bib` names the source bibliography of each entry); a new source needs a
   recorded fetch, else `UNVERIFIED`.
3. **Well-formed ≠ resolved** — a clean citation audit certifies form, not non-fabrication.
4. **Disclose T6 and host-as-TCB in every boundary claim**, and **state the medium** — L3 confinement is
   demonstrated in node/V8+SES and under wasmtime; L4/L5 enforcement is operator-OOB on macOS, where
   Python mediation is *discipline*, not enforcement.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Minar, Nelson, Roger Burkhart, Christopher Langton, and Manor Askenazi. 1996. *The Swarm Simulation System: A Toolkit for Building Multi-Agent Simulations.* SFI Working Paper 96-06-042. Santa Fe Institute. https://ideas.repec.org/p/wop/safiwp/96-06-042.html

NetLogo project (Center for Connected Learning). 2024. "NetLogo and Security." NetLogo GitHub wiki. https://github.com/NetLogo/NetLogo/wiki/NetLogo-and-security

Saltzer, Jerome H., and Michael D. Schroeder. 1975. "The Protection of Information in Computer Systems." *Proceedings of the IEEE* 63 (9): 1278–1308. https://doi.org/10.1109/PROC.1975.9939
