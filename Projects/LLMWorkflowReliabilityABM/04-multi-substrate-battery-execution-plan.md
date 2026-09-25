# 04 · Multi-Substrate LLM-Workflow Battery — Execution Plan

**Project:** `Projects/LLMWorkflowReliabilityABM/`
**Date:** 2026-09-19 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Status:** PLAN (pre-build)
**Derived from:** `03-multi-substrate-battery-and-cost-study.md` (revised v2) · **Protocol of record:** `02-experimental-protocol-and-method.md`
**Governance plan:** `tmp/by-week/2026-W38/multi-substrate-llm-battery.plan.md`
**Path convention:** all paths are repository-root-relative.

> **Written for:** the operator/engineer who will build and run the battery. This plan turns the revised
> report's findings into a buildable, safety-gated, cheapest-first sequence. Live-LLM steps are **operator-OOB**
> (they spend money, egress, and — for S2 — need a signed clearance row); this plan specifies them but does
> **not** execute them.

## 0. Design invariants (do not weaken)
- **I-1 Two response variables.** Legality (bins, `augment/llm_choice.py`) *and* rule-parity (bin-(i) —
  **new instrument**, not yet in code). Never report one as the other.
- **I-2 Math-via-tools (operator-binding).** Every calculated value is produced by a deterministic tool; the
  model only *selects* among pre-computed outputs. Handing the model raw operands + a formula is a **contract
  violation** except in the deliberate C1 "no-tool" arm (`augment/harness.py`).
- **I-3 With-tool vs without-tool is a headline factor.** Every arithmetic-bearing seam is run C1 (no tool) /
  C1′ (format control) / C2 (tool pre-computes); the C1′→C2 recovery is a pre-committed contrast.
- **I-4 Arrangement claims are gated on prompt-byte differences.** WASM six-language cells are *null by
  construction* (host builds the prompt, `wasm/demo/model-hosts.mjs:164`). Only native / WASM-vs-native cells
  with a *demonstrated* prompt-byte difference and an a-priori MDE may support an "arrangement effect" claim.
- **I-5 No silent egress; no key in a browser-reachable module.** Backend injected via the node driver only;
  the browser viewer stays on `policy()`. `@security` clearance + signed decisions-log row before any spend.
- **I-6 Cost honesty.** Report call count as a *lower bound*; report tokens + OpenRouter cost only after
  per-call usage capture exists. Rank seams by cost-per-informative-decision.
- **I-7 C0 placebo byte-identity** is the apparatus validity gate for the whole battery.

## Phase 0 — Instrument & reconstruct (NO spend; the enabling phase)
| # | Task | Output | Gate |
|---|---|---|---|
| 0.1 | **Reconstruct + pin the six prior model slugs**; add rows to `augment/llm_params.py` registry + a `Projects/LLMWorkflowReliabilityABM/MODELS.md` | pinned model set | precondition for any bin-(i) claim (Gap 1) |
| 0.2 | **Build the shadow bin-(i)/parity comparator** — harvest seed-controlled decision contexts, query, classify into the 3 bins vs the rule's optimal set; KS/χ² for stochastic seams (Schelling/ZI) | `augment/parity.py` (+ tests) | validate vs `02` §4 definitions |
| 0.3 | **Build the tool layer (C1/C1′/C2)** for each arithmetic seam (Cobb-Douglas welfare, MRS): a deterministic tool computes candidate welfares; a switch selects the arm; log tool output beside the model pick | `augment/tools.py` + prompt builders | I-2, I-3; a tool bug must not read as model reliability |
| 0.4 | **Add per-call token + cost capture** (OpenRouter usage) → `RUN_META.json` extension | cost fields in results | I-6 (Gap 2) |
| 0.5 | **Compute a-priori MDE** over nested variance (sim seed × LLM sampling) for the arrangement contrast | power note | I-4 |
| 0.6 | Validate 0.2–0.4 on the **zero-spend stub** (`run_live.py --backend stub`) | green self-test | H4/parity wiring proven at zero cost |

## Phase 1 — Reference + apparatus (small spend; operator-OOB)
| # | Task | Output | Gate |
|---|---|---|---|
| 1.1 | `@security` review + **signed decisions-log clearance** for the egress point (node-driver-only backend injection) | signed row (`references/security-decisions.log.csv`) | I-5; `run_live.py --check-s2-row` |
| 1.2 | **Python-native reference arm** — run the wired `augment` path (shadow parity + legality) on the **cheapest informative seams (Schelling movement; single-good Rule-M)** across the pinned models, temperature 0, k-fold, ≥6 seeds, small `n`/`steps`. NB: these are the **control / ≈0-effect arms** for the tool factor (stochastic + comparison rules); the true **arithmetic C1′→C2 recovery contrast is shadow-only** (Phase 0.3), because the Cobb-Douglas `_choose` is not wired in-loop (`02:34-42`) | reference bin-(i) + legality per model/tool | I-1, I-3, I-6 |
| 1.3 | **WASM apparatus check** — wire the LLM backend into `Model.ask` (node driver only) and run the built guest components; confirm **C0 byte-identity** and that six-language variance is sampling-only | apparatus verdict (`null by construction` confirmed) | I-4, I-5, I-7 |
| 1.4 | Report call count **and** tokens/cost per cell | cost table | I-6 |

## Phase 2 — The genuine cross-language contrast (spend; the arrangement study proper)
| # | Task | Output | Gate |
|---|---|---|---|
| 2.1 | Instrument **per-binary prompt-byte logging** in ≥2 native ports (**C vs Rust**) on the same seam | exact prompt bytes per cell | I-4 |
| 2.2 | If (and only if) a **prompt-byte difference is demonstrated**, run the native C-vs-Rust contrast (legality + bin-(i)), FDR-controlled | arrangement-effect estimate + CI | I-4 (else: report "null by construction") |
| 2.3 | Attribute any effect to prompt-formatting vs execution substrate; do not claim substrate isolation absent identical prompt bytes | attribution note | honesty ceiling (§9 of 03) |

## Phase 3 — Extension (only if Phase 2 is positive)
Full native breadth (C++, Endo.js-via-WASM, Python-native vs WASM), WASM-vs-native localization, and Julia
(DGA-only, scalar-decomposed — non-comparable at the shared seam, run as its own cell). Optional
`LLMTwoGoodAgent._choose` build to bring the arithmetic rule *in-loop* (currently shadow-only, `02:34-42`).

## Cheapest-first seam order (per §8 of 03)
1. **Schelling** (fixed pop, ~16–26 ticks, auto-stop, non-vacuous rule) — the sweet spot.
2. **S10 population-level controller** where a controller tier is used — `steps/controller_period` calls,
   population-independent.
3. **ZI** only for the distributional (KS/χ²) test — cheap but legality-follow is vacuous (bin-(i) null ≈ 1;
   `FAIL-no-change-beyond-noise` in the stub harness).
4. **Avoid** DGA per-agent trade with reproduction (population grows 250→~1800) except in Phase 3.

## Reporting discipline
Distributions over ≥6 seeds (never single numbers); provider/model/egress/seeds/budget/**tokens+cost** in
`RUN_META.json`; S4 verdicts annotated (DEGRADED/LOW-COVERAGE/CLAMP-SUSPECT); pre-committed primary contrast
(arithmetic C1 bin-(i) vs comparison C1 bin-(i); arithmetic C1′→C2) powered, all else exploratory under FDR;
HARKing fence (held-out models/seeds vs the pilot). No live run without `--confirm`, an explicit `--budget`,
and the egress posture recorded.

## Scope boundary (RQ3 in-loop)
This plan covers the **shadow** reliability profile (legality + rule-parity, RQ1/RQ2) and the **arrangement**
contrast. The **RQ3 in-loop aggregate-deviation arm** — driving agents through full ticks under both
**fail-closed and fail-open** fallback (`02` §3/§4.3/§6) — is **out of scope here**; it is deferred to the
optional `LLMTwoGoodAgent`/wired-seam build (Phase 3, Open-decision 3) and its two-fallback-arm requirement
carries over unchanged when that work is authorized.

## Open decisions for the operator
1. **Backend wiring:** in-host provider call (node driver) **vs** Python-`augment` IPC bridge (§7.5 of 03) —
   pick one; the plan assumes in-host node-driver injection.
2. **Model set size:** the six reconstructed + two pinned qwen models, or a narrower low/mid pair for cost.
3. **Whether to build `LLMTwoGoodAgent._choose`** to bring the arithmetic rule in-loop (else it stays shadow).
