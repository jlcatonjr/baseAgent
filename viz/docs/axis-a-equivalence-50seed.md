# Axis A — Language × Compiler Equivalence at 50 Seeds

**Date:** 2026-09-19 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Cost:** $0 (deterministic; no LLM)
**Plan:** `tmp/by-week/2026-W38/llm-substrate-battery.plan.md` · **Driver:** 50 seeds × 5 ABMs × 8 build variants
**Written for:** engineers deciding whether the ports are a sound substrate for the LLM battery.

## Method
Each ABM run at seeds 1–50 via the shared `baseagent-stream/v1 --seed --steps` CLI, final-tick `scalars`
extracted. **Cross-compiler:** C at `-O0/-O2/-O3` and Rust `debug`/`release` compared per seed. **Cross-language:**
Python, C(`-O2`), C++, Rust(release), Julia compared on the mean over 50 seeds (averaging cancels per-seed RNG
noise, isolating *systematic* differences). Endo.js runs via its own node path (fixed seeds) and the WASM tier
via components — both covered separately (`cross-port-equivalence-battery.md`, `llm-seam-check`), not in this CLI matrix.

## Result 1 — Cross-compiler: EXACT (50/50 bit-identical, every model)
| Model | C `-O0=-O2=-O3` | Rust debug=release |
|---|---|---|
| Schelling | 50/50 | 50/50 |
| Sugarscape | 50/50 | 50/50 |
| ZI traders | 50/50 | 50/50 |
| Axtell firms | 50/50 | 50/50 |
| DGA | 50/50 | 50/50 |

**Compiler and optimization level are a non-factor for reproducibility** — bit-identical even at `-O3`
(the earlier check also covered `-Ofast`). The models are integer-dominated with no float-reassociation-sensitive
reductions. This means the "compiler" axis of the requested battery collapses to a single value per language:
there is nothing to vary.

## Result 2 — Cross-language: 4 of 5 comparable; DGA systematically divergent
Mean over 50 seeds; "spread" = (max−min)/|mean| across languages.

| Model | Metric | Python | C | C++ | Rust | Julia | Spread |
|---|---|---|---|---|---|---|---|
| Schelling | segregation | 0.913 | 0.854 | 0.915 | 0.915 | 0.914 | 6.8% |
| Schelling | unhappy | 0 | 0 | 0 | 0 | 0 | 0% |
| Sugarscape | population | 254.5 | 254.5 | 254.5 | 256.3 | 257.2 | 1.1% |
| Sugarscape | gini | 0.354 | 0.350 | 0.350 | 0.353 | 0.353 | 1.2% |
| ZI | mean price (CE=105) | — | 103.8 | 102.8 | 103.9 | 102.9 | 1.0% |
| Axtell | mean_effort | — | 0.305 | 0.305 | 0.306 | 0.307 | 0.7% |
| Axtell | free_rider_share | — | 0.510 | 0.511 | 0.510 | 0.506 | 1.1% |
| Axtell | n_firms | — | 373.1 | 373.2 | 376.2 | 377.5 | 1.2% |
| **DGA** | population | 1466.9 | 1564.5 | 1564.5 | 1573.4 | 1461.0 | **7.4%** |
| **DGA** | average_price | 0.582 | 0.532 | 0.532 | 0.580 | 0.523 | **10.7%** |
| **DGA** | gini_wealth | 0.669 | 0.689 | 0.689 | 0.689 | 0.683 | 2.9% |
| **DGA** | basic_share | 1.000 | 0.777 | 0.777 | 0.793 | 1.000 | **25.7%** |

(— = Python `--stream` does not implement ZI/Axtell; a small `stream_model.py` addition would close that gap.)

**Findings:**
1. **Schelling / Sugarscape / ZI / Axtell agree to ~1% on the tight metrics** across all five languages; the
   only larger gap is **Schelling segregation for C (0.854 vs ~0.914)** — a consistent ~7% low bias worth a look,
   though all languages still reach `unhappy=0` (full quiescence).
2. **C ≡ C++ exactly on DGA** (shared core); the DGA divergence is between language *families*.
3. **DGA `basic_share` is a systematic 25.7% split** — Python/Julia converge all-Basic (1.00), C/C++/Rust ~0.78 —
   which drives the price (10.7%) and population (7.4%) spreads. This is the **default breed-configuration
   mismatch** documented in `workflow-graphs/workflow-conformance.md` (Python `breeds="optimizer"`, native
   binaries `breeds="evolve"`, Endo.js `breeds="basic"`), now confirmed at 50 seeds as a *systematic* effect
   that seed-averaging does **not** wash out (unlike the single-seed 847–1819 population swing, which was mostly noise).

## Implications for the LLM battery
- **The "compiler" factor is empty** — nothing to vary; report it as "compiler-invariant (bit-identical)".
- **The substrate is sound for 4 of 5 models**; **DGA must not be used for cross-substrate comparison until a
  single canonical `breeds` default is pinned across ports** (else any LLM-arm difference on DGA is confounded
  by the breed-config gap, not the reasoner).
- The WASM-host LLM seam (validated zero-spend, `llm-seam-check.mjs`) runs the LLM decision through a
  host-built prompt identical across guest languages — so the paid in-loop pilot's **language axis is an
  apparatus/placebo check for the LLM's decisions**; the genuine substrate signal is this deterministic Axis A.
