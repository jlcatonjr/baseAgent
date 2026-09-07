# 07 — 2-Fold Citation & Claim Audit (doubled, adversarial) `[AUDIT]`

**Project:** `Projects/ProductionServingPlane/` · **Auditor:** Claude (Opus 4.8, ResearchTeam
`@reference-manager` + `@technical-validator` + `@adversarial` + `@conflict-auditor` roles) ·
**Date:** 2026-09-07 · **Protocol:** `docs/citation-claim-audit-protocol.md`

**Binding ceiling:** *WELL-FORMED ≠ RESOLVED.* Detection + escalation, not certification. This project
introduced **4 new external sources** (not from the pool) and makes strong **security-enforcement**
claims, so Dimension A scrutinizes the new sources and Dimension B scrutinizes every "enforced" claim
against the medium (macOS-OOB vs Linux) and the two permanent residuals.

Scope: `00`–`06` + `references/bibliography.bib`.

---

## Layer 1 — mechanical detector

- **Initial:** 38 DEFECT — 33 `[REFURL]` (line-wrapped lists) + 2 `[META]` + 2 `[LINK]` + 1 `[META]`.
- **Remediation:**
  - Reference lists in `00`–`06` collapsed to single-line entries with embedded URL/DOI.
  - `claudecodesandboxing2026` (@online) given `author = {{Anthropic}}`.
  - `securitypolalitreview`, `capabilityarchitecturespec` — uncited INTERNAL pointer entries; **removed**
    from the `.bib` (they appear only as `[INTERNAL]` path mentions in prose), replaced by a comment.
- **Final:** `DEFECT: 0 | NEEDS-REVIEW: 14`. **GATE PASSED.**

## Layer 2 — Round 1 (baseline)

### Dimension A — citation integrity (incl. new-source scrutiny)
- 14 of 18 keys confirmed **verbatim** in the pool (`SecurityPOLA`, `CapabilityArchitecture`,
  `AgenticHarnessComparison`). **4 new external sources**, each well-formed and honestly labeled
  **METADATA-ONLY / VERIFIED** (body not read):
  - `HaberStornetta1991` — *How to Time-Stamp a Digital Document*, DOI `10.1007/BF00196791` (real).
  - `Bernstein2012Ed25519` — *High-Speed High-Security Signatures*, DOI `10.1007/s13389-012-0027-1`
    (real; the Ed25519 scheme the transcript signer uses).
  - `CrosbyWallach2009` — *Efficient Data Structures for Tamper-Evident Logging*, USENIX Security '09
    (real; the tamper-evident ideal the append-only ledger is measured against).
  - `ClaudeCodeSandboxing2026` — Anthropic engineering blog (BLOG, not load-bearing alone).
  All four carry `url`/`doi` + a `urldate`/verification note. No entry invented; the secret-scanner
  false-positive on a copied POLA note (`DESIGNATION-vs-BEARER`) was resolved by dropping that uncited
  entry, not by weakening a cited one.

### Dimension B — enforcement-claim integrity (spot-checked against disk)

| Claim (doc) | Cited locus | Disk check | Verdict |
|---|---|---|---|
| Transcript signing is **asymmetric Ed25519**, private key OOB / public key in-repo; "Signing ≠ re-verification" (04) | `serve/deploy/transcript_signing.py`:1–15 | exact | ✔ |
| Tenancy is **ISOLATION-BY-STRUCTURE, NOT ISOLATION**; reflection crosses tenants in-process (02) | `serve/tenancy.py`:1–7 | exact | ✔ |
| Egress proxy only *re-allows* one endpoint; real deny-network is Seatbelt/kernel-level; T6 residual (03) | `serve/egress.py`:1–12 | exact | ✔ |
| Reference ledger is append-only, **not hash-chained** (04) | `serve/audit.py`, `serve/deploy/ledger_sink.py` | append JSON lines; no merkle/hash-chain | ✔ (gap real) |
| wasmtime installer fetches **latest/unpinned** (supply-chain finding) (05) | `serve/deploy/host-provision-wasmtime.sh`:14–15 | `releases/latest` | ✔ |
| **GV2 does not exist on disk** — only GV1 (04,STATUS) | `serve/deploy/` | GV1 files present; no GV2 | ✔ |

Every enforcement claim states its **medium**: macOS in-process = discipline/OOB (inert), the enforced
boundary is Linux (netns/Landlock/cgroup/nftables). **T6** (LLM-endpoint exfiltration) and
**host-as-TCB** are foregrounded in `03`/`06` as bounded-never-closed. No modeling result imported as
containment.

## Layer 2 — Round 2 (adversarial)

**Premise:** *assume an "enforced" claim is actually discipline-only, or a residual is hidden — find it.*

- **Attack 1 — a macOS "boundary" passed as enforced.** `02`/`03`/`05` mark macOS as OOB/inert
  throughout; the real boundary is Linux-only. No overclaim.
- **Attack 2 — T6 or host-as-TCB dropped from a boundary claim.** Both present in `03`/`06`. No omission.
- **Attack 3 — a new source over-supports its claim.** The 4 new sources are METADATA-ONLY and used as
  *ideals to measure against* (tamper-evidence, timestamping) or non-load-bearing (blog); none is
  quoted beyond metadata. Honest.
- **Attack 4 — a codebase defect softened.** The three findings (unpinned wasmtime, phantom GV2,
  structure-not-isolation) are reported as gaps, not smoothed over. No softening.
- **Round 2 vs Round 1 diff:** convergence-clean.

---

## Residual `UNVERIFIED` (disclosed; non-load-bearing)
1. wasmtime pin inconsistency — evidence pins 48.0.1 but installers fetch latest (supply-chain gap).
2. Landlock / seccomp-BPF named as *target* Layer-C primitives; executed gates use
   bwrap/netns/cgroup/nftables/NoNewPrivs — specified, not yet evidenced.
3. Crosby–Wallach, Haber–Stornetta, Bernstein Ed25519 are METADATA-ONLY (bodies not read);
   confidential-computing/TEE literature gap noted.
4. macOS enforcement operator-OOB; T6 + host-as-TCB permanent bounded-never-closed residuals.

## Verdict
- **Layer 1:** PASS (0 DEFECT). **Layer 2:** no unresolved `CU`/`FU`/`AE`; convergence-clean; new
  sources verified to metadata; no enforcement claim outruns its medium.
- **Status: COMPILE-READY**, subject to the four disclosed `UNVERIFIED` residuals (none load-bearing).
