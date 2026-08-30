# SOURCES — provenance for the handbook's canonical facts

Every canonical fact in [`SKELETON.md`](SKELETON.md) rests on repo evidence. This file consolidates the
per-section sources into one map, so any claim in any edition can be traced back to code, a measured
run, or an authoritative design doc. **No fact ships without a source; no number is quoted from memory
(benchmark figures come from `wasm/bench/` runs).**

Status legend: ✅ implemented & validated in-session · ⚙ design/proposal, not implemented.

## By section

| § | Topic | Primary sources | Status |
|---|---|---|---|
| S1 | Vision & purpose | `Projects/CapabilityArchitecture/01-agent-model-and-capability-augmentation.md` §1–2; `baseagent/README.md`; `.claude/CLAUDE.md` | ✅ |
| S2 | The base agent | `baseagent/agent.py`; `baseagent/scheduler.py`; `baseagent/space.py` | ✅ |
| S3 | Capabilities & endowment | `baseagent/capability.py`; `baseagent/model.py`; `wit/baseagent-abm.wit`; doc 01 §3–4 | ✅ |
| S4 | The three models | `baseagent/README.md`; the model modules; `tests/` (**46 tests, all passing**, run 2026-08-28; a stale "21 passed" was corrected to 46 across both READMEs + doc 15 this session); `ports/*/` results | ✅ |
| S5 | One framework, many languages | `ports/README.md`; `wit/baseagent-abm.wit`; `viz/trace-schema.md` | ✅ |
| S6.0 | The tier spine | `ports/README.md`; docs 04, 08 | ✅ |
| S6.1 | Plain native | `ports/README.md`; `Projects/CapabilityArchitecture/08-language-port-architecture.md` | ✅ |
| S6.2 | SES in-realm | `ports/endojs/core/harden.mjs`; `wasm/bench/README.md` | ✅ |
| S6.3 | WASM sandbox + WIT | `Projects/CapabilityArchitecture/04-wasm-metalanguage-investigation.md`; `wasm/`; `wasm/bench/README.md` | ✅ |
| S6.4 | SES inside wasm | `05-ses-wasm-composition-investigation.md`; `development/G-validation-evidence.md` (§F3 AFFIRMED: `lockdown()` runs + component validates ✅; **in-wasm deny-probe shown in-component — PASS 2026-08-30**); `wasm/bench/README.md` | ✅ (deny-probe PASS) |
| S6.5 | Policy / caveat layer | **enforcement:** `augment/caveat.py`, `augment/manager.py`, `tests/test_caveat.py` (10), `tests/test_augment_edge.py` (8); **token engine (design):** docs 06, 07, 13, `docs/specs/policy-engine-dossier.md` + `docs/specs/policy-engine-sanction-request.md` (HARD STOP honored — design captured, no engine code) | ✅ logic / ⚙ engine |
| S6.6 | model-access seam | `wit/baseagent-abm.wit` (interface `model-access`); `augment/manager.py` (`CapabilityManager`, `ModelBackend` Protocol); `tests/test_augment.py` (7); doc 01 §4; doc 03 §4.B.1; `wasm/demo/` | ✅ |
| S7 | What confinement costs | `wasm/bench/README.md`; `wasm/bench/bench.mjs`; `wasm/bench/bench-compute.mjs` | ✅ |
| S8 | Seeing it run | `viz/README.md`; `viz/index.html` | ✅ |
| S9 | How each layer secures | consolidates S2–S7 | ✅/⚙ |
| S10 | Glossary | all prior sections | ✅ |
| S11 | Sources & further reading | the repo | ✅ |
| S12 | Deployment proposal & fit | doc 01 §4; doc 03 §2; `production-readiness-report.md` | ✅ proposal |
| S13 | Server threat model | `Projects/CapabilityArchitecture/03-architecture-spec.md` §2, §4, §5 | ✅ design |
| S14 | Production readiness + residuals | `augment/manager.py`, `augment/README.md`; doc 03 §5.1, §6; **`docs/residuals-register.md`** (R1 T6 / R2 host-TCB) + **`scripts/check_no_closed_residual.py`** + `tests/test_no_closed_residual.py` (7 — the never-closed CI guard); `docs/specs/t6-bounding.spec.md`, `docs/specs/host-tcb-hardening.spec.md`; `docs/operator-oob-runbook.md`; `docs/runbooks/os-enforced-confinement-macos.md` | ✅ logic / 🔨 boundary+ops / ⛔ T6, host-TCB |
| S15 | Reference deployment & roadmap | `production-readiness-report.md` §5–6.1; **`serve/`** (app-tier reference, tested) + **`serve/deploy/operational-plane.md`** (A1–A7 index) + **`serve/deploy/egress_reference.py`** (`EgressGuard` reference, 5 gates); **`wasm/boundary-evidence.md`** (Layer-B authority-confinement, C component); `docs/modeling-vs-production.md`; doc 16; doc 03 §4.C. Full repo suite **71 passing** (46 core + 13 serve + 5 egress + 7 guard) | ✅ app-tier / 🔨 runtime-boundary+ops |

## Authoritative design docs (the `Projects/CapabilityArchitecture/` spine)

| Doc | Title | Used for |
|---|---|---|
| 01 | The Agent Model & capability augmentation | S1, S3, S6.6 — the vision and the augmentation relation |
| 03 | Architecture spec | S6 — the Capability-Manager enforcement site |
| 04 | WASM metalanguage investigation | S6.3 — why wasm, the boundary |
| 05 | SES–WASM composition investigation | S6.4 — SES inside wasm (§F3) |
| 06 | Policy-expression layer design | S6.5 — the "third axis" (design) |
| 07 | Caveat-policy layer spec | S6.5 — caveat data proposal (design) |
| 08 | Language-port architecture | S5, S6.1 — the ports and their POLA properties |
| 13 | Caveat / Datalog termination | S6.5 — policy termination (design) |
| 14 | Architecture graphs & integration | cross-cutting |
| 15, 16 | Development / wasm-baseline metaplans | project structure |
| — | `development/G-validation-evidence.md` | S6.4 — §F3 affirmation + Route-W validation |

## Measured evidence

All performance figures (S7, and the cost notes in S6.2/6.3/6.4) come from running the benchmark
battery, not from memory: `node wasm/bench/bench.mjs` (actuator throughput incl. the SES-lockdown row)
and `node wasm/bench/bench-compute.mjs` (in-guest compute). See `wasm/bench/README.md` for the tables
and the honest note that absolute nanoseconds vary by host while the ratios are structural.

## The augmented/confined tier — what is realized, precisely (audit 2026-08-28)

A recurring subtlety the editions must keep straight (see `SKELETON.md` S6.0 fact 3):

- **Logic tier — ✅ implemented & tested (Python `augment/`).** Complete mediation
  (`manager.py`: the `CapabilityManager` is the *sole importer* of the model backend; every `ask`
  routes through `_ask` — verify-before-trust) and caveat enforcement (`caveat.py`: attenuation-as-data
  over a pinned finite vocabulary, monotonic, fail-closed). 25 tests across
  `test_augment.py` / `test_augment_edge.py` / `test_caveat.py`.
- **Runtime boundary — ✅ built.** SES in-realm (`lockdown`/`harden`) and the WASM components
  (Route-W, C/Rust/Endo.js); the in-wasm SES **deny-probe is now shown in-component — PASS, 2026-08-30** (S6.4).
- **Portable policy-token engine — ⚙ design-only.** The Biscuit/Datalog token + G2 termination proof
  (docs 06/07/13's "hard stop"). The caveat *enforcement* logic above is **not** part of this hold. The
  hold is now documented in a formal **design dossier** (`docs/specs/policy-engine-dossier.md`) with an
  **UNSIGNED, operator-confirmed sanction request** (`docs/specs/policy-engine-sanction-request.md`) —
  the guardrail was honored, so no engine code exists.
- **The two ⛔ permanent residuals — on a standing register, mechanically guarded.**
  `docs/residuals-register.md` (R1 T6, R2 host-as-TCB) + `scripts/check_no_closed_residual.py`
  (+ `tests/test_no_closed_residual.py`, 7 tests): a CI lint that **fails if "closed/eliminated/resolved"
  attaches to T6 or host-TCB** in any repo prose. The operational-plane blueprint (reference, not a
  deployment): `serve/deploy/operational-plane.md` (A1–A7) + `serve/deploy/egress_reference.py`
  (`EgressGuard`, 5 gates) + the handoff specs `docs/specs/{t6-bounding,host-tcb-hardening}.spec.md`.

> Maintainer note: when a fact changes, update it in `SKELETON.md` first, adjust its row here if the
> source moves, then re-project into the editions (see `_meta/projection-guide.md`).
