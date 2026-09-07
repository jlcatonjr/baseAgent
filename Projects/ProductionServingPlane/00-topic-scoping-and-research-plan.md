# 00 — Topic Scoping and Research Plan

**Project:** `Projects/ProductionServingPlane/` (baseAgent P2)
**Component:** Topic scoping, research questions, method, scope boundaries
**Author:** Claude (Opus 4.8, ResearchTeam roles), baseAgent · **Created:** 2026-09-07
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md` (+ `.steps.csv`)

Terse-mode exempt: this is a producing deliverable, emitted in full.

## 1. Purpose

This project documents, from the source of record on disk, **baseAgent's secure-production
serving and deployment plane** — the code and runbooks under `serve/`, `serve/deploy/`, and the
`docs/` production cluster that take a modeled-agent from a reference implementation to an
operator-deployable, egress-governed, transcript-custodied service on a real Linux host.

It is a **descriptive and analytical** research report, not a deployment. Every claim about
baseAgent is grounded in a verified file and line (`[INTERNAL]`), and the report is scrupulous
about the difference between what the repository *demonstrates* and what an operator must still
*build out of band*. That distinction is not incidental; the repository itself makes it the
central discipline (`docs/modeling-vs-production.md:3-5` calls conflating the two "the single most
dangerous mistake you can make").

## 2. Scope

**In scope (source of record):**

- The application-tier request path: `serve/gateway.py`, `serve/tenancy.py`, `serve/host.py`,
  `serve/store.py`, `serve/limits.py`, `serve/secrets.py`, `serve/secrets_providers.py`,
  `serve/telemetry.py`, `serve/audit.py`, `serve/egress.py`, and `serve/README.md`.
- The egress plane and "Layer C" OS enforcement: `serve/egress.py`,
  `serve/deploy/egress_reference.py`, `egress_proxy.py`, `egress_gate_runner.py`,
  `egress-netns-wiring.sh`, `confine-run.sh`, `layerc-escape-tests.sh`, `vm-ontarget-egress.sh`,
  `vm-ontarget-layerc.sh`.
- Signed-transcript custody and audit: `serve/audit.py`, `serve/deploy/transcript_signing.py`,
  `sign_transcript.py`, `sign-all-transcripts.sh`, `verify-signed-battery.sh`, `ledger_sink.py`,
  `tel_capture.py`, `gen-signing-key.sh`, `gv1-op2-custody-runbook.md`.
- VM provisioning and operator out-of-band (OOB) deployment: `lima-baseagent-vm.yaml`,
  `ubuntu-setup.sh`, `host-provision-wasmtime.sh`, `supervisor.py`, `acceptance_battery.py`,
  `op1-op2-golive*.sh` and checklist, and the `docs/` runbooks
  (`operator-oob-runbook.md`, `production-deployment-spec.md`, `lima-vm-agentic-protocol.md`,
  `live-openrouter-vm-runbook.md`, `track1-security-enforcement-runbook.md`,
  `linux-vm-development-plan.md`, `partC-operator-decisions.md`, `modeling-vs-production.md`).

**Out of scope (owned elsewhere):**

- The *design* of the four-layer confinement model — Endo/SES (Layer A), WASM/WASI (Layer B),
  OS mechanisms (Layer C), agentteams sandbox emission (Layer D). That is
  `Projects/CapabilityArchitecture/` (see §5).
- The *principle-level* POLA / object-capability / agentic-threat literature. That is
  `Projects/SecurityPOLA/`.
- The redteam methodology and per-ABM boundary batteries. That is
  `Projects/BoundaryRedTeamProgram/` (P4).
- The logic tier (`augment/`) and the `baseagent/` capability primitives, except where the serve
  plane composes them.

## 3. Research questions

- **RQ1 (request path).** What is the actual request path through the serve plane, and where in
  it does each control (authentication, authorization, per-tenant rate limiting, token budgeting,
  secrets injection, mediation, audit) sit? (Component 02.)
- **RQ2 (isolation model).** What separates tenants, and what is the honest strength of that
  separation *in the reference* versus *in the operator-built runtime*? (Component 02.)
- **RQ3 (egress).** How does the plane bound outbound data flow — the allow-of-one endpoint, DLP,
  size, and rate controls — and where does the app-tier control end and the OS boundary ("Layer
  C") begin? (Component 03.)
- **RQ4 (custody).** How are transcripts and audit records made tamper-evident, what cryptography
  is used, and what does a valid signature actually prove? (Component 04.)
- **RQ5 (deployment).** How is the plane provisioned and taken live, why is enforcement
  operator-OOB (especially on macOS), and what are the two-operator / two-VM custody procedures?
  (Component 05.)
- **RQ6 (ceilings).** What are the permanent, bounded-never-closed residuals, and how does the
  repository keep itself honest about them? (Components 03–06.)

## 4. Method

1. **Path-grounded internal evidence is the bulk.** Because the serve plane is baseAgent's own
   subsystem, most evidence is a verified `file:line`. Each such claim is tagged `[INTERNAL]`.
2. **External literature is cited only from the verified pool** (`Projects/SecurityPOLA`,
   `Projects/CapabilityArchitecture`, `Projects/AgenticHarnessComparison`) or newly resolved and
   dated. No `.bib` entry is invented (Constitutional Rule 5; C-4).
3. **Well-formed is not resolved.** A clean local run is never reported as a passed on-target
   gate; a resolving DOI is navigation, not proof.
4. **Honest ceilings are foregrounded, not buried.** T6 (exfiltration through the sanctioned LLM
   endpoint) and host-as-TCB are reported as permanent residuals wherever they bear on a claim.

## 5. Relationship to adjacent projects

The serve plane is the **operations** end of a design→ops arc:

- `Projects/CapabilityArchitecture/` specifies the four-layer confinement model
  (`[INTERNAL]` `Projects/CapabilityArchitecture/`). P2 documents how that design is
  *operationalized* — how Layer C becomes a bubblewrap + netns + cgroup boundary on a real Linux
  host, and how the "host explicitly grants" principle of WASI (WebAssembly WASI Subgroup 2019)
  becomes a per-tenant `wasmtime` instance.
- `Projects/SecurityPOLA/` establishes the principles — least privilege (Saltzer and Schroeder
  1975), the confused deputy (Hardy 1988), confinement and covert channels (Lampson 1973),
  indirect prompt injection (Greshake et al. 2023). P2 is the **enforcement** end: where those
  principles meet a kernel, an operator, and a signing key.

This project deliberately does **not** redo either; it cites them and grounds the operational
plane on disk.

## 6. Deliverables

| Component | Title | Grounding |
|-----------|-------|-----------|
| 00 | Topic scoping and research plan | this file |
| 01 | Literature review | pool + newly resolved external sources |
| 02 | Serve architecture | `[INTERNAL]` `serve/*.py` |
| 03 | Egress and Layer-C enforcement | `[INTERNAL]` `serve/egress.py`, `serve/deploy/*` |
| 04 | Signed-transcript custody and audit | `[INTERNAL]` `serve/audit.py`, `serve/deploy/*` |
| 05 | VM provisioning and operator-OOB | `[INTERNAL]` `serve/deploy/*`, `docs/*` |
| 06 | Conclusion and executive summary | synthesis |
| — | `references/bibliography.bib` | verified pool + 3 newly resolved |
| — | `STATUS.md` | phase tracker |

Component 07 (the adversarial/conflict audit ledger) is authored by the orchestrator, not here.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Greshake, Kai, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz. 2023. "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection." *AISec '23.* https://doi.org/10.1145/3605764.3623985

Hardy, Norm. 1988. "The Confused Deputy." *ACM SIGOPS Operating Systems Review* 22 (4): 36–38. https://doi.org/10.1145/54289.871709

Lampson, Butler W. 1973. "A Note on the Confinement Problem." *Communications of the ACM* 16 (10): 613–615. https://doi.org/10.1145/362375.362389

Saltzer, Jerome H., and Michael D. Schroeder. 1975. "The Protection of Information in Computer Systems." *Proceedings of the IEEE* 63 (9): 1278–1308. https://doi.org/10.1109/PROC.1975.9939

WebAssembly WASI Subgroup. 2019. "WASI Design Principles." https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md
