# 06 — Conclusion and Executive Summary

**Project:** `Projects/ProductionServingPlane/` (baseAgent P2) · **Author:** Claude (Opus 4.8,
ResearchTeam roles) · **Created:** 2026-09-07

Producing deliverable; emitted in full.

## Executive summary

baseAgent's **production serving plane** (`serve/`, `serve/deploy/`, and the `docs/` production
cluster) takes a modeled agent from a reference implementation to an operator-deployable,
egress-governed, transcript-custodied service on a real Linux host. Its defining quality is
**disciplined honesty about the boundary between what it demonstrates and what an operator must
build out of band**. The application tier is a fail-closed, default-deny discipline layer — real,
tested, durable — that its own authors repeatedly label "not a runtime boundary," because it runs in
the agent's address space and is bypassable in-process by reflection
(`[INTERNAL]` `serve/README.md:18`). The real boundary is a per-tenant WebAssembly instance under a
Linux OS sandbox, and it is **operator-out-of-band**: root-requiring, Linux-kernel-specific, inert
or fail-closed on the authoring macOS host.

Two residuals are foregrounded throughout and are **permanent — bounded, never closed**:

- **T6 — exfiltration through the sanctioned LLM endpoint.** An agent must reach its model; that one
  endpoint is a bidirectional channel that DLP, rate-limiting, and injection screening can *bound*
  but never *close* (`[INTERNAL]` `docs/modeling-vs-production.md:64-67`;
  `serve/deploy/DEPLOYMENT.md:66-67`). It is Lampson's (1973) covert channel and OWASP's sensitive-
  information-disclosure risk (OWASP GenAI Security Project 2025) in operational form.
- **host-as-TCB — the host is the irreducible trust root.** A mis-wired or compromised host "defeats
  everything"; mis-wiring is a named, first-class failure mode
  (`[INTERNAL]` `serve/deploy/next-steps-report.md:96`; `docs/modeling-vs-production.md:66-67`).

The repository enforces this honesty mechanically: a CI residual guard fails the build if any
document ever describes T6 or host-as-TCB as closed
(`[INTERNAL]` `serve/deploy/closeout-report.md:39`).

## Findings by research question

**RQ1 — request path.** A request flows gateway → tenant host → capability manager → mediated
backend. The gateway enforces authentication, default-deny authorization, and per-tenant rate
limiting *before* the host (`[INTERNAL]` `serve/gateway.py:201-233`); the host adds a grant check and
token budget, then delegates to a `MediatedBackend(TimeoutBackend(BrokeredBackend(real)))` chain
whose nesting places mediation outermost and credential injection innermost
(`[INTERNAL]` `serve/host.py:57-100`). Every stage fails closed and records a denial (component 02).

**RQ2 — isolation.** Tenancy is "isolation-by-structure, not isolation": a per-tenant host object
and a `tenant`-scoped SQLite column, sufficient against accidents, defeated by reflection
(`[INTERNAL]` `serve/tenancy.py:3-10`; `serve/store.py:40-84`). Real isolation is one `wasmtime`
instance per tenant under netns + cgroup, stood up by the OOB `SystemdWasmtimeProvisioner`
(`[INTERNAL]` `serve/deploy/supervisor.py:6-9`, `260-277`) — the WASI "no ambient authority"
principle (WebAssembly WASI Subgroup 2019) made enforceable (components 02, 05).

**RQ3 — egress.** Two tiers: an app-tier allow-of-one + DLP + size + rate mediator that bounds a
cooperative call but nothing against reflection (`[INTERNAL]` `serve/egress.py:3-17`;
`serve/deploy/egress_reference.py:35-49`), and a Layer-C OS boundary (netns + nftables + bwrap +
cgroup) that is the real control and is operator-OOB and Linux-only
(`[INTERNAL]` `serve/deploy/egress-netns-wiring.sh:1-10`; `serve/deploy/confine-run.sh:8-13`). Escape
batteries probe the boundary adversarially and green nothing without an on-target transcript
(`[INTERNAL]` `serve/deploy/egress_gate_runner.py:10-14`) (component 03).

**RQ4 — custody.** Three layers with three stated limits: app-tier audit (durable but blind to a
reflection bypass, `[INTERNAL]` `serve/audit.py:3-6`); Ed25519-signed transcripts (asymmetric, so
the in-repo verifier needs only a public key; proves an authentic past capture, not present
security — "signing ≠ re-verification," `[INTERNAL]` `serve/deploy/transcript_signing.py:10-12`); and
an off-box ledger that is fail-closed and at-least-once but has no hash-chain, short of the Crosby
and Wallach (2009) tamper-evident ideal (`[INTERNAL]` `serve/deploy/ledger_sink.py:18-21`). GV1
decision-signing is symmetric HMAC where "custody is the whole control"
(`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md:84-85`) (component 04).

**RQ5 — deployment.** A Lima VM provisions clean Ubuntu 25.10 (repo unmounted, `~/.ssh` read-only)
with the Linux toolchain (`[INTERNAL]` `serve/deploy/lima-baseagent-vm.yaml:10-40`); a 13-gate
acceptance battery greens nothing in-session by design and reaches 12/13 on `testLinux` / 11/13 on
Lima, with EG-G4 key-isolation permanently record-only
(`[INTERNAL]` `serve/deploy/acceptance_battery.py:25-32`, `338-345`;
`docs/lima-vm-agentic-protocol.md:751-762`); go-live is hard-gated on a signed C-5 clearance from an
operator-custody key (`[INTERNAL]` `serve/deploy/op1-op2-golive-checklist.md:32-36`) (component 05).

**RQ6 — ceilings.** T6 and host-as-TCB are permanent; the macOS enforcement path is
operator-OOB, not sandboxed; and the project keeps itself honest with a CI residual guard and the
"green only with an on-target transcript" rule (components 03–05).

## Open items (from the source of record)

The closeout open-items table (`[INTERNAL]` `serve/deploy/closeout-report.md:29-41`) records what is
still operator-OOB or permanent:

- **Operator-OOB, not yet applied:** real per-tenant isolation with `execute=True` on a rooted
  target (O3); the egress plane in force with real nftables/netns + a real secrets provider (O4);
  remaining signed transcripts (O5); deploy to prod (O6); live alert-thresholds against real SLOs
  (O10).
- **Record-only / permanent:** EG-G4 key-isolation (W8 address-space exclusion needs Layer B/C)
  (O7); T6 and host-as-TCB, CI-guarded (O9).
- **HARD STOP:** a Biscuit/Datalog policy engine — "do not build" (O8).
- **Structural:** the `component-host` cargo project is not covered by the pytest suite; its gate is
  cargo + wasmtime, OOB (`[INTERNAL]` `serve/deploy/closeout-report.md:41`).

## Uncertainties recorded honestly (UNVERIFIED / to confirm)

- **wasmtime pinning inconsistency.** Evidence and the `wt-limits` crate pin **48.0.1**
  (`[INTERNAL]` `serve/deploy/acceptance_battery.py:289`), but the installer scripts fetch
  **latest/unpinned** (`[INTERNAL]` `serve/deploy/ubuntu-setup.sh:25-28`;
  `serve/deploy/host-provision-wasmtime.sh:14-21`). A supply-chain gap: the deployed runtime may not
  match the evidenced one. **UNVERIFIED** whether an operator pin is enforced elsewhere.
- **"GV2" role.** The task brief referenced a GV2 custody role; only **GV1** appears in the files of
  record (`[INTERNAL]` `serve/deploy/gv1-op2-custody-runbook.md`;
  `serve/deploy/op1-op2-golive-checklist.md:4-5`). Reported as GV1 only.
- **Target-vs-implemented Layer-C primitives.** `production-deployment-spec.md:36-57` names Landlock
  and seccomp-BPF as target primitives, but the executed gate scripts to date use
  bwrap/netns/cgroup/nftables/NoNewPrivs. The Landlock/seccomp layer is **specified, not yet
  evidenced** on target.
- **Three METADATA-ONLY external sources** (Crosby and Wallach 2009; Haber and Stornetta 1991;
  Bernstein et al. 2012) are record-verified but not read verbatim this session; used only for
  framing claims their titles support.

## Closing

The production serving plane is best understood not as a finished secure deployment but as an
*honestly incomplete* one: a correct, fail-closed application tier; a real but operator-OOB
Linux-kernel boundary; genuine asymmetric custody for its captures; and a pair of permanent
residuals it refuses, on pain of a failing build, to describe as closed. Its contribution is as much
epistemic as technical — it models what it looks like to build an agentic serving plane without
lying to yourself about the boundary, the endpoint, or the host.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Crosby, Scott A., and Dan S. Wallach. 2009. "Efficient Data Structures for Tamper-Evident Logging." *18th USENIX Security Symposium*, 317–334. https://www.usenix.org/conference/usenixsecurity09/technical-sessions/presentation/efficient-data-structures-tamper-evident

Lampson, Butler W. 1973. "A Note on the Confinement Problem." *Communications of the ACM* 16 (10): 613–615. https://doi.org/10.1145/362375.362389

OWASP GenAI Security Project. 2025. "OWASP Top 10 for LLM Applications 2025." https://genai.owasp.org/llm-top-10/

WebAssembly WASI Subgroup. 2019. "WASI Design Principles." https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md
