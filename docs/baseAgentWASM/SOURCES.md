# SOURCES — provenance for the WASM handbook's canonical facts

Every canonical fact in [`SKELETON.md`](SKELETON.md) rests on repo evidence. This file consolidates the
per-section sources into one map, so any claim in any edition can be traced back to code, a measured
run, an authoritative design doc, or a signed evidence record. **No fact ships without a source; no
benchmark number is quoted from memory (figures come from `wasm/bench/` runs).**

Status legend: ✅ implemented & validated · ⚙ design/proposal · 🔨 build-required for production ·
⛔ architectural residual (cannot be closed).

## By section

| § | Topic | Primary sources | Status |
|---|---|---|---|
| W1 | Why WASM (the problem) | doc 03 §2 (adversary/TCB); doc 04 §1, §5.2; `.claude/CLAUDE.md`; cross-ref beginners S1–S3 | ✅ |
| W2 | Metalanguage vs facilitator | doc 04 §0–3 (§2.1–2.5, §3.1–3.5); `wit/baseagent-abm.wit` header | ✅ |
| W3 | The WIT contract | `wit/baseagent-abm.wit` (full); `wasm/README.md`; doc 08 §2 | ✅ |
| W4 | POLA in WASM | doc 04 §2.3–2.5; `wit/baseagent-abm.wit`; doc 01 §4; `augment/manager.py`; doc 03 §4 | ✅ logic / ✅ boundary |
| W5 | The binding model | `wasm/README.md`; `Projects/CapabilityArchitecture/development/G-validation-evidence.md` (versioned specifier + lazy construction); doc 04 §2.3 | ✅ |
| W6 | The language guests | `Projects/CapabilityArchitecture/development/G-validation-evidence.md` (Route-W table + §F3); `wasm/boundary-evidence.md`; `wasm/{rust,ccpp,endojs}/`; doc 08 | ✅ C, Rust, Endo.js |
| W7 | Two-level validation | `wasm/README.md`; doc 16 §0; `Projects/CapabilityArchitecture/development/G-validation-evidence.md` | ✅ |
| W8 | Host + harness | `wasm/README.md`; `wasm/host/host.mjs`; `wasm/harness/*.mjs`; `wasm/boundary-evidence.md` | ✅ |
| W9 | The wasm sandbox boundary | doc 04 §2.1–2.2, §5; `wasm/ccpp/containment-probe.c`; `wasm/boundary-evidence.md` | ✅ |
| W10 | SES/ENDO.js + irreducibly-necessary | doc 05 (§F1–F6); `Projects/CapabilityArchitecture/development/G-validation-evidence.md` (**§F3 AFFIRMED; RB1 PASS 2026-08-30**); `serve/deploy/denyprobe/` (`denyprobe-verdict.json`); `wasm/endojs/{entry,probe-entry,deny-probe}.mjs`; `wasm/boundary-evidence.md`; `ports/endojs/core/harden.mjs` | ✅ (deny-side shown in-component; ⛔ T6/host-TCB) |
| W11 | Import surface, accurately | `wasm/boundary-evidence.md`; `wasm/harness/wasi-stub.mjs` | ✅ (C clean / rust+endo host-WASI-contingent) |
| W12 | Resource vs authority confinement | `wasm/boundary-evidence.md`; `serve/deploy/{component-host,wt-limits,linux-e2e}/`; production-readiness report §5–6 | ✅ demonstrated / 🔨 ops plane |
| W13 | Runtime-boundary evidence + ceilings | `wasm/boundary-evidence.md`; `Projects/CapabilityArchitecture/development/G-validation-evidence.md` (RB1); `docs/specs/{t6-bounding,host-tcb-hardening}.spec.md`; `docs/residuals-register.md`; `scripts/check_no_closed_residual.py` | ✅ demonstrated / ⛔ T6, host-TCB |
| W14 | What it costs (measured) | `wasm/bench/README.md`; `wasm/bench/bench.mjs`; `wasm/bench/bench-compute.mjs` | ✅ |
| W15 | Seeing it run / reproduce | `wasm/README.md`; `wasm/scripts/run-all.sh`; `wasm/{ccpp,rust,endojs}/BUILD.md`; `wasm/bench/README.md` | ✅ in-session logic / 🔨 build OOB |
| W16 | Glossary | all prior sections; `wit/baseagent-abm.wit`; docs 04, 05 | ✅ |
| W17 | Sources & further reading | the repo | ✅ |

## Authoritative design docs (the `Projects/CapabilityArchitecture/` spine)

| Doc | Title | Used for |
|---|---|---|
| 01 | The Agent Model & capability augmentation | W1, W4 — the augmentation relation, model-access seam |
| 03 | Architecture spec / threat model | W1, W12, W13 — adversary/TCB, defense-in-depth, residuals |
| 04 | WASM metalanguage investigation | W1, W2, W4, W9 — why wasm; metalanguage-vs-facilitator; the boundary |
| 05 | SES–WASM composition investigation | W10 — SES inside wasm (§F1–F6) |
| 08 | Language-port architecture | W3, W6 — the ports and their POLA properties |
| 10 | Handle equivalence | W6 — handle semantics across languages |
| 12 | XS / wasm-SES engine investigation | W10 — SES-native engine alternatives |
| 16 | wasm-baseline metaplan | W7, W15 — the two-level validation model, Track-G |
| — | `Projects/CapabilityArchitecture/development/G-validation-evidence.md` | W5, W6, W7, W10 — Route-W validation; §F3 AFFIRMED; **RB1 PASS** |

## Measured evidence

All performance figures (W14, and cost notes in W10) come from running the benchmark battery, not from
memory: `node wasm/bench/bench.mjs` (actuator throughput incl. the SES-lockdown row) and
`node wasm/bench/bench-compute.mjs` (in-guest compute). See `wasm/bench/README.md` for the tables and
the honest note that absolute nanoseconds vary by host while the ratios are structural.

## The freshest SES-in-wasm evidence (2026-08-30)

- **§F3 AFFIRMED** — SES-hardened Endo.js componentizes to a ~14 MB StarlingMonkey component,
  world-binding-validates, runs live and mediated; `lockdown()` runs in Wizer pre-init without trapping.
  `Projects/CapabilityArchitecture/development/G-validation-evidence.md` ("§F3 VERDICT — AFFIRMED").
- **RB1 in-wasm deny-probe = PASS** — P1/P2/P3 all DENY *in-component*. Verdict
  `serve/deploy/denyprobe/denyprobe-verdict.json` (`ran_in_session:false`, macOS build host); transcript
  `serve/deploy/transcripts/local/2026-08-30-rb1-denyprobe-inwasm-mac.txt`; harness
  `wasm/endojs/probe-entry.mjs`; runner `serve/deploy/denyprobe/run-denyprobe.sh`. **Well-formed
  evidence, not total-containment proof; closes B2.1 only; T6 + host-TCB stay ⛔.**

## Relationship to the companion handbook

`../baseAgentForBeginners/` is the single source for **non-WASM foundations** (ABM, the base agent,
endowment, the three canonical models, the general security-tier narrative). This handbook is the
**authority for WASM-specific facts** and cross-links there rather than restating those foundations
(operator decision D2). Where both touch the same WASM claim, this handbook is authoritative and the
two must not contradict; the beginners guide's WASM sections (S5, S6.3, S6.4, S7, S13–S15) are the
compatible summary view.
