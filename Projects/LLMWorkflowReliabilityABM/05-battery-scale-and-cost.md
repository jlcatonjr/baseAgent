# 05 · Battery scale & cost — 50 samples per setting

**Date:** 2026-09-20 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Status:** REVIEW (pre-spend)
**Grounding:** per-call cost from the real canary (`CANARY-2026-09-20.md`); per-run decision counts from the
seam check + harness (`llm-seam-check.mjs`, `experiments/results/harness/`). Axis A (`axis-a-equivalence-50seed.md`).

> Purpose: delineate, for the full 50-sample design, the expected periods, agents, API calls, and $ per setting
> and in total — so the scope and cap can be set deliberately. **Uncapped in-loop is infeasible; this doc shows
> the numbers that force a capped/shadow design.**

## A. Factors and levels
| Factor | Levels | Count | Note |
|---|---|---|---|
| **LLM model** | roster (`MODELS.md`) | **12** | 11 paid + `qwen3:8b` local (free) |
| **Compile-method** | C `-O0/-O2/-O3`, Rust dbg/rel, … | **1 effective** | Axis A: **bit-identical** across opt levels → nothing to vary |
| **Substrate** | python-native, wasm-{endojs, c, rust} | **4** | but for the LLM's *decision* the WASM host builds the prompt → language is a **placebo** (§C) |
| **Tool-availability** | with-tool (C2), no-tool (C1) | **2** | the math-via-tools contrast |
| **Decision seam (ABM)** | schelling, sugarscape, zi, axtell, dga | **5** | **DGA excluded** until the breed-config default is pinned |
| **Samples / setting** | — | **50** | seeds (in-loop) or harvested contexts (shadow) |

**Per-call cost (real, blended over the roster):** ≈ **$0.0004/call** (Claude-sonnet/haiku dominate; cheap-only
≈ $0.0001/call). Canary v2 measured $0.00433 over 42 calls on the cheap-heavy subset.

## B. Per-run structure, per ABM (in-loop, one sample = one full run)
| ABM | agents (approx) | periods / ticks to converge | decisions per run = **API calls/run (uncapped)** |
|---|---|---|---|
| Schelling | 720 | ~20 | **~14,400** (720 agents × ~20 ticks) |
| Sugarscape | 400→250 | 40 | **~13,000** |
| ZI traders | 40 | ~5 periods (~200 ticks) | **~8,000** |
| Axtell firms | 1000 activations/period | 40 | **~40,000** |
| DGA | 250→1800 | 40 | **~80,000** (movement + trade) |
| **Σ per (model×substrate×tool) set** | | | **~155,400 calls per sample** |

*(A "period/tick" = one scheduler sweep; a "decision" = one agent's mediated `ask`, i.e. one API call unless
budget-capped.)*

## C. Totals & cost under three execution modes
Cells = model × substrate × tool × ABM. **Shadow** substrate = 1 (prompt is model-only). **In-loop** LLM-substrate
is a placebo (host builds the prompt), so it is run at **1** (python-native) for the reasoner and the 4-way
substrate check stays in the free deterministic Axis A.

| Mode | what a "sample" is | calls / sample | cells | samples | **total API calls** | **est. $** (blended / cheap-only) | wall-clock* |
|---|---|---|---|---|---|---|---|
| **Shadow (RQ1/RQ2)** | 1 harvested context | 1 | 12×2×5 = **120** | 50 | **6,000** | **$2.4 / $0.6** | ~5–15 min |
| **In-loop capped (RQ3)** B=40/run | 1 full run, ≤40 LLM calls | 40 | 12×2×5 = **120** | 50 | **240,000** | **$96 / $24** | ~3–10 h |
| **In-loop capped + 4-substrate** | 1 full run, ≤40 LLM calls | 40 | 12×4×2×5 = **480** | 50 | **960,000** | **$384 / $96** | ~½–2 days |
| **In-loop UNCAPPED** (reference only) | 1 full run, all agents×ticks | ~155,400 (Σ ABM) | 12×2 = 24 | 50 | **~186,000,000** | **~$74,600** | months |

\*at ~20 concurrent calls, 1–3 s/call. **The uncapped row is why a per-run budget cap is mandatory** — it is
~186M calls (~$75k) even without the substrate cross, ~746M (~$298k) with it.

## D. Recommendation (the plan I'd run)
1. **Shadow first (RQ1/RQ2): 6,000 calls, ~$2–3.** This is the primary reliability + tool-contrast result
   (legality + bin-(i) parity, with vs without tool) across all 12 models × 5 seams × 50 contexts. Cheap,
   fast, and it is where the tool effect is measured cleanly (with the *real* Cobb-Douglas decision, not the
   canary's √, and a controlled answer budget so the contrast is non-trivial).
2. **In-loop RQ3: capped at B=40/run, python-native substrate: 240,000 calls, ~$96 blended (~$24 cheap-only).**
   Measures aggregate deviation; the WASM 4-substrate cross is a **placebo** for the reasoner, so it is *not*
   multiplied here — the genuine substrate signal is the free Axis A.
3. **DGA excluded** until one canonical `breeds` default is pinned across ports (else the arm is confounded).
4. **Concurrency + hard cap:** run ≤20 concurrent with a global call counter; stop at the operator's $ cap.

**Bottom line:** the full "50 × model × compiler × substrate × tool × ABM" cross is **~$75k+ uncapped and
mostly non-informative** (compiler is bit-identical; LLM-substrate is a placebo). The informative battery is
**Shadow (~$2–3) + capped in-loop (~$24–96)** — total **≈ $30–100**, which a modest operator cap covers.
