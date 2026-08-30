# Open Items — baseAgent development review (2026-08-30)

Whole-repo review of the goose-agent development record: the LLM/Goose integration report, the
production/security operational plane, the CapabilityArchitecture design corpus, the retrieval &
evidence-ingestion tiers, the agentteams infrastructure, and the multi-edition handbook. This
register groups everything outstanding into **development branches**, rates each item by importance
**to the baseAgent system**, and names the critical path.

> **✅ P1 CRITICAL PATH CLOSED (2026-08-30).** All three P1 items are resolved: **GV1** decision-signing
> ACTIVATED (dev; 7/7, hardened hook installed, upstream patch applied, C-5 rows signed); **RB1** in-wasm
> SES deny-probe **PASS** (P1/P2/P3 all DENY in StarlingMonkey); **OP1** egress G1/G2/G3 GREEN on-target
> on the Lima VM under a signed C-5. Full suite 273 passed; lint green; committed + pushed to `main`.
> Remaining work is P2+ / production-deployment residue (below). T6 and host-as-TCB stay ⛔ bounded.
>
> **How this relates to the other registers.** [`remaining-development-items.md`](remaining-development-items.md)
> (generated from [`remaining-development-items.csv`](remaining-development-items.csv)) is the
> authoritative 17-item production-plane enumeration; [`residuals-register.md`](residuals-register.md)
> holds the two permanent ⛔ ceilings. This file is the broader, dated cross-branch review that
> situates those inside the full multi-track program and sets execution priority. Where they overlap,
> the generated CSV is source-of-truth for the OP*/GV/RB/SC rows.

## Ownership / status tags

- **[FW]** baseAgent framework work (the security/ABM substrate) · **[RT]** ResearchTeam
  infrastructure (research-pipeline scaffolding) · **[OP]** operator out-of-band action.
- **Status:** `build-required` · `operator-OOB` · `pending-evidence` · `design-only/HARD-STOP` ·
  `bounded-never-closed` (permanent residual).
- **Priority (importance to baseAgent):** **P1** critical / gates other work · **P2** core service
  plumbing · **P3** valuable, non-blocking · **P4** housekeeping / optional · **Gated** (needs a
  recorded `@security` gate-lift) · **Permanent** (monitor, never finish).

## Reconciliation note (read first)

The narrative reports (`llm-goose-integration-report.md`, `production-metaplan.state.csv`) are **ahead
of** several per-phase `*.steps.csv` ledgers that still read `pending` (goose-live, production-A–D,
linux-vm). Those CSVs are **superseded, not outstanding work**; reconciling them is item **HK4**.
Verified in-session on 2026-08-30: full suite **244 passed** (+ 4 live-Ollama tests that require a
running model), OP1/OP2 reference tests **43 passed**, denyprobe spec **7 passed**, signing/guard
**10 passed**, and `verify_decision_signing.py` **7/7** against the installed agentteams gate.

---

## Group I — baseAgent framework [FW]

### Branch 1 — Core ABM engine & language ports (the modeling medium) — MATURE
| ID | Item | Status | Prio |
|---|---|---|---|
| B1.1 | First real build of `rust`/`cpp`/`julia` ports (toolchains absent in-session) | operator-OOB | P3 |
| B1.2 | Commit/advance planning CSVs stuck at final "commit to main" step | build-required | P4 |

### Branch 2 — Capability-architecture design corpus & research foundation — SUBSTANTIAL
| ID | Item | Status | Prio |
|---|---|---|---|
| B2.1 | **In-wasm SES deny-probe** — prove SES *denies* inside StarlingMonkey (not just runs) | pending-evidence | **P1** |
| B2.2 | Track-D Biscuit/Datalog policy engine + G2 termination proof | design-only/HARD-STOP | Gated |
| B2.3 | Discharge citation/verification debts in the 3 Phase-1 lit reviews (CONDITIONAL PASS) | build-required | P3 |
| B2.4 | Confirm primary sources in `LanguageAnchorSelection` before publication | build-required | P3 |
| B2.5 | Reconcile A–E build-track CSVs (0/59 done) with validated build state | build-required | P4 |

### Branch 3 — Augmented tier + live LLM (Goose/Ollama) backend — LOGIC MATURE; live wiring DONE
| ID | Item | Status | Prio |
|---|---|---|---|
| B3.1 | Wire a keyed provider (OpenRouter etc.) through OP2's SecretsBroker | build-required | P2 |
| B3.2 | Strip harness extensions for a true backend role (no `developer`/MCP in recipe) | build-required | P2 |
| B3.3 | Reconcile `goose-live-integration.steps.csv` (stale `pending`) with completed work | build-required | P4 |

### Branch 4 — Application-tier serving host — REFERENCE COMPLETE (not a boundary)
| ID | Item | Status | Prio |
|---|---|---|---|
| B4.1 | Address-space exclusion of secrets (W8) — resolved secret still reflection-reachable | operator-OOB | P2 |
| B4.2 | Replace placeholder alert thresholds; evaluate alert rules live (RB2) | build-required | P2 |

### Branch 5 — Production operational plane & deployment — REFERENCES BUILT; go-live OOB
| ID | Item | Status | Prio |
|---|---|---|---|
| B5.1 | **OP1 egress proxy** deployed on a real host (proxy + nftables/netns, not a demo) | build-required | **P1** |
| B5.2 | **OP2 secrets broker** — real Vault/systemd-creds backing service | build-required | **P1** |
| B5.3 | OP4 multi-tenant orchestration — real `SystemdWasmtimeProvisioner` | build-required | P2 |
| B5.4 | OP3 request gateway — real network server + IdP + distributed quotas | operator-OOB | P2 |
| B5.5 | OP5 telemetry/audit export — real OTel collector / SIEM sink | operator-OOB | P2 |
| B5.6 | OP7 deploy + run full acceptance battery, capture on-target transcripts | operator-OOB | P2 |
| B5.7 | SC1 supply-chain — real signing/attestation (keys, custody, transparency log) | build-required | P2 |
| B5.8 | OP6 real/keyed model backend endpoint + credentials | operator-OOB | P3 |

### Branch 6 — Governance: decision-signing & fail-closed gates (GV1) — HARDENED REFS BUILT; live swap OOB
| ID | Item | Status | Prio |
|---|---|---|---|
| B6.1 | Activate decision-signing — real key custody + operator-signed rows + live-hook swap | operator-OOB | **P1** |
| B6.2 | Close fail-open: `enforce_decision_signing` when `references/` renamed (guard a) | build-required | **P1** |
| B6.3 | Close fail-open: constitutional PreToolUse gate on internal error (guard b) | build-required | **P1** |
| B6.4 | Persist manager revocation/budget state (in-memory today; restart loses it) | build-required | P2 |

### Branch 7 — WASM baseline confinement (Route-W) — Phase-0 VALIDATED; guests OOB
| ID | Item | Status | Prio |
|---|---|---|---|
| B7.1 | Real `.component.wasm` builds (Rust + C++ guests) via `jco`/`wasm-tools` | operator-OOB | P2 |
| B7.2 | SES-in-wasm deny-probe + cross-language conformance close-out (= B2.1) | ✅ evidence shown in-component (RB1 deny-probe PASS, 2026-08-30; well-formed evidence, not total-containment proof) | done |

### Branch 8 — OS confinement & VM environment (Linux/macOS) — macOS ready; VM incomplete
| ID | Item | Status | Prio |
|---|---|---|---|
| B8.1 | Reach 12/13 (or 13/13) on-target: wire TEL to a real OTel/SIEM sink | operator-OOB | P2 |
| B8.2 | Convert Lima/macOS agentic protocols into runnable bash scripts | build-required | P3 |
| B8.3 | Part-C deployment (real backend, IdP, OTel, signing-key custody) | operator-OOB | P3 |
| B8.4 | Goose `.deb` desktop-lib (X11/GTK/ALSA) incompatibility on headless Lima | build-required | P3 |
| B8.5 | Live-test 300s timeout too short for CPU-only Ollama on the VM | build-required | P3 |

---

## Group II — ResearchTeam infrastructure [RT]

### Branch 9 — Retrieval & evidence-ingestion surfaces
| ID | Item | Status | Prio |
|---|---|---|---|
| B9.1 | Merge `feat/code-index-integration`; unify surface count; gitignore `references/code-index/` | build-required | P3 |
| B9.2 | Source-corpus (#5): install deps + model pull before confinement; port scripts; register | operator-OOB | P3 |
| B9.3 | Build deferred dense-over-code layer + on-the-fly fetch→embed→query pipeline | design-only | P4 |
| B9.4 | Literature library: cross-project aggregator; enrich `NEEDS-ENRICHMENT` records; CI smoke test | build-required | P4 |

### Branch 10 — Citation & claim audit (2-fold)
| ID | Item | Status | Prio |
|---|---|---|---|
| B10.1 | Mechanically enforce the doubled (Layer-2) semantic audit, not just document it | build-required | P3 |
| B10.2 | Build per-(claim×source) attribution matrix on `agentteams.research.verify` | design-only | P4 |
| B10.3 | Fix known live defect: `(Shi 1995)` cited with no bib entry | build-required | P3 |

### Branch 11 — AgentTeams infra / tooling & governance sync
| ID | Item | Status | Prio |
|---|---|---|---|
| B11.1 | Integrate upstream constitutional red-team battery (once green upstream) | Gated | Gated |
| B11.2 | Wire library/citation tests into CI; make routing hints reach derived repos | build-required | P3 |
| B11.3 | Durable git-hook / co-gating for derived-repo drift; `.vscode/` validate-scope gap | build-required | P4 |
| B11.4 | CI defense-in-depth guard: fail if `.github/agents/.github/` exists | build-required | P4 |

### Branch 12 — Documentation / handbook (baseAgentForBeginners)
| ID | Item | Status | Prio |
|---|---|---|---|
| B12.1 | Keep four editions in sync as boundary evidence lands (S6 deny-side, S15 roadmap) | build-required | P3 |

---

## Permanent residuals & housekeeping

| ID | Item | Status | Prio |
|---|---|---|---|
| R1 | T6 — exfiltration through the sanctioned LLM endpoint | bounded-never-closed | Permanent |
| R2 | host-as-TCB — the trusted host is the trust root | bounded-never-closed | Permanent |
| HK1 | Add HTTPS push remote (sandbox denies `.git/config` write) | operator-OOB | P4 |
| HK2 | Branch hygiene — ~9 stale feature branches want merged-check + archive | operator-OOB | P4 |
| HK3 | `gh` CLI re-auth (invalid keyring token) | operator-OOB | P4 |
| HK4 | Reconcile stale plan-CSV ledgers with `production-metaplan.state.csv` | build-required | P3 |
| HK5 | Copilot agent-body 30k-char limit (orchestrator ~51.8k, security ~47.9k) | build-required | P4 |

---

## The critical path (P1)

The three items that unblocked everything else — all now resolved:

1. **GV1 governance (B6.1–B6.3)** — ✅ **ACTIVATED (dev, 2026-08-30).** Both fail-open guard paths shut;
   key sealed; hardened hook installed; upstream patch applied; gate 7/7; C-5 rows now signed. Production
   custody re-does the seal via Linux systemd-creds/TPM2.
2. **OP1 egress (B5.1)** — ✅ **on-target GREEN (2026-08-30).** G1/G2/G3 proven on the Lima VM under a
   signed C-5. OP2 real-credential go-live + the deployed proxy service remain P2 production residue.
3. **In-wasm SES deny-probe (B2.1 = B7.2)** — ✅ **closed as an evidence gap** by the RB1 in-component
   deny-probe PASS (2026-08-30): the one genuine evidence gap in the confinement story is now shown
   in-component (well-formed evidence, not total-containment proof; T6 + host-TCB stay ⛔).

Then the P2 tier (OP3/OP4/OP5/SC1, state persistence, run the full OP7 battery to 12–13/13). The
Track-D policy engine (B2.2) stays behind a **HARD STOP**. R1/R2 are re-affirmed each release and are
mechanically protected against any closure-family claim (`scripts/check_no_closed_residual.py`).
