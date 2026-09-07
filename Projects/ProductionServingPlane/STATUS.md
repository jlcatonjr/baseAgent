# STATUS — Production Serving Plane

**Project:** `Projects/ProductionServingPlane/`
**Created:** 2026-09-07 · **Author:** Claude (Opus 4.8, ResearchTeam roles), on operator request
**Plan of record:** `tmp/by-week/2026-W37/missing-domain-projects.plan.md` (+ `.steps.csv`)

## Purpose

A source-grounded documentation and analysis of baseAgent's **secure-production serving and
deployment plane** — `serve/`, `serve/deploy/`, and the `docs/` production cluster — covering the
request path and isolation model, egress and Layer-C enforcement, signed-transcript custody and
audit, and VM provisioning / operator-out-of-band deployment. This is the operations end of a
design→ops arc whose design end is `Projects/CapabilityArchitecture/` and whose principle end is
`Projects/SecurityPOLA/`. See `00-topic-scoping-and-research-plan.md`.

## Phase status

| Phase | Deliverable | State | Gate |
|-------|-------------|-------|------|
| 0 Scope | `00-topic-scoping-and-research-plan.md` | **DONE** | RQ1–RQ6 fixed; scope boundaries to P4/CapArch/POLA set |
| 1 Lit review | `01-literature-review.md` | **DONE** | 4 threads; pool + 3 newly-resolved (2026-09-07); Chicago author-date; `## References` w/ URLs |
| 2 Serve arch | `02-serve-architecture.md` | **DONE** | `[INTERNAL]` path-grounded (gateway/tenancy/host/store/secrets/telemetry/limits) |
| 3 Egress/Layer-C | `03-egress-and-layer-c-enforcement.md` | **DONE** | `[INTERNAL]`; macOS-OOB ceiling stated; escape batteries enumerated |
| 4 Custody/audit | `04-signed-transcript-custody-and-audit.md` | **DONE** | `[INTERNAL]`; Ed25519 vs HMAC GV1 distinguished; ledger hash-chain gap stated |
| 5 VM/OOB | `05-vm-provisioning-and-operator-oob.md` | **DONE** | `[INTERNAL]`; battery counts + go-live gating + OpenRouter endpoint |
| 6 Conclusion | `06-conclusion-and-executive-summary.md` | **DONE** | T6 + host-as-TCB foregrounded; open items + UNVERIFIED listed |
| — Refs | `references/bibliography.bib` | **VERIFIED** | pool entries copied verbatim; 3 new resolved 2026-09-07 (METADATA-ONLY) |
| 7 Audit | `07-adversarial-conflict-audit.md` | **PENDING (orchestrator)** | left audit-ready; NOT authored here |

## Binding discipline (see plan §3)

- **Internal claims are path-grounded.** Every baseAgent claim cites a real `file:line` verified on
  disk this session, tagged `[INTERNAL]`. This is the bulk of the project.
- **No fabricated references.** External sources are cited only by copying verbatim from the verified
  pool (`Projects/SecurityPOLA`, `Projects/CapabilityArchitecture`, `Projects/AgenticHarnessComparison`)
  or by a resolver-verified fetch with a recorded date (2026-09-07). No `.bib` entry is invented.
- **Well-formed is not resolved.** Three new external sources are METADATA-ONLY (record verified, body
  not read this session) and are used only for framing claims their titles support.
- **Honest ceilings foregrounded.** T6 (exfiltration through the sanctioned LLM endpoint) and
  host-as-TCB are reported as permanent, bounded-never-closed residuals; macOS enforcement is stated
  as operator-OOB, not sandboxed.

## UNVERIFIED / open items for human resolution

1. **wasmtime pin inconsistency** — evidence pins 48.0.1; installer scripts fetch latest/unpinned
   (`serve/deploy/ubuntu-setup.sh:25-28`, `host-provision-wasmtime.sh:14-21`). Confirm whether an
   operator pin is enforced.
2. **"GV2" role** — task brief referenced GV2; only GV1 is present in the files of record. Reported
   as GV1 only.
3. **Landlock / seccomp-BPF** — named as target Layer-C primitives in
   `docs/production-deployment-spec.md:36-57` but the executed gates to date use
   bwrap/netns/cgroup/nftables/NoNewPrivs. Specified, not yet evidenced on target.
4. **Confidential-computing / TEE literature gap** — the confidential-deployment thread rests on
   vendor-engineering accounts; a primary TEE source should be added in a future pass.

## Cross-project relationships

- **Operationalizes** `Projects/CapabilityArchitecture/` (design → ops); does not duplicate the
  four-layer spec.
- **Reuses** `Projects/SecurityPOLA/` (principle → enforcement) for the POLA / confinement /
  agentic-threat literature and its verified external bibliography.
- **Hands off** the redteam methodology and per-ABM boundary batteries to
  `Projects/BoundaryRedTeamProgram/` (P4).
