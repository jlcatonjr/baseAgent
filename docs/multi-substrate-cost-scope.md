# Cost scope — the multi-substrate LLM battery

**Date:** 2026-09-23 · **Written for:** whoever budgets/approves the paid battery.

## ⚠ MEASURED CORRECTION (2026-09-23, from the live paid schelling run)
The forward estimate below (~$117 full, gpt-5-nano dominant) was built on the python runs' per-call
price, which assumed **2000-token completions**. The actual battery decision is a **single index
(~1 token)**, so real per-call cost is ~15-50× lower. Measured per-cell (200 billed calls, schelling):
**gpt-5-nano $0.0018 · qwen $0.0046 · llama $0.0020 · mistral $0.0008 · jev $0.0000 (free completion)**.
→ **Full schelling × all 12 substrates × 5 LLMs × 50 seeds ≈ $4–6**, not $20. gpt-5-nano is NOT the
dominant model here (its completions are tiny); qwen is actually the priciest. Scale the other seams'
figures below down by a similar factor (roughly ÷4 to ÷8) — sugarscape/zi/dga cost more only via more
calls/cell, not price. The tables below are kept as the token-heavy upper bound.

**Basis (original estimate):** measured billed-call counts (`llm_decisions`) from the completed runs
(min-noclaude-capped500 + tuned-jev) and per-call prices from those runs (2000-tok completions).

## The one structural fact that shapes everything
**$ cost is set by LLM calls × per-call price × tool overhead — NOT by the substrate language or
compile-type.** The ABM runs locally (C, Rust, WASM, …); the billed event is the OpenRouter call, which
is the identical HTTP request whatever substrate drives it. Consequences:
- **Per-cell $ is substrate-invariant.** A schelling cell costs the same on c-native, rust-wasm, or
  julia-wasm. What the substrate changes is **wall-clock / local compute** (native C fast; Python/WASM
  slower), not dollars.
- **The substrate axis multiplies the CELL COUNT, not the per-cell price.** Running the battery on N
  substrates = N× the LLM calls = N× the cost.
- **Cost-rational split:** the **WASM row is seam-fidelity** — a stub already proves each guest relays the
  decision (done, $0). Paying real LLM to re-drive the *same shared host model* 6× buys little. The
  **native row is model-math** — each language computes its own trajectory, so its LLM decisions genuinely
  differ; that is where paid spend adds signal. So: **pay for native substrates; validate WASM with the
  stub.**

## Measured inputs
Billed LLM calls/cell (median `llm_decisions`, `--budget 500`): schelling **224**, sugarscape **500**
(budget-capped), zi **437**, dga **269**. Per-call price ($/call, measured avg): gpt-5-nano **1.02e-4**,
qwen-2.5-7b **1.1e-5**, llama-3.1-8b **1.1e-5**, mistral-nemo **2e-6**, jev-1.13 **2e-5**.

## A. Per-CELL cost by LLM × seam (substrate-invariant, no-tool)
| seam | calls | gpt-5-nano | qwen | llama | mistral | jev | 5-LLM cell |
|------|------:|-----------:|-----:|------:|--------:|----:|-----------:|
| schelling | 224 | $0.0228 | $0.0025 | $0.0025 | $0.0004 | $0.0045 | **$0.033** |
| sugarscape | 500 | $0.0510 | $0.0055 | $0.0055 | $0.0010 | $0.0100 | **$0.073** |
| zi | 437 | $0.0446 | $0.0048 | $0.0048 | $0.0009 | $0.0087 | **$0.064** |
| dga | 269 | $0.0274 | $0.0030 | $0.0030 | $0.0005 | $0.0054 | **$0.039** |

**gpt-5-nano is ~85–90% of every cell's cost** (10–50× the others). The four open models together are
noise next to it. Jev is the second priciest but still ~5× under gpt-nano.

## B. Per-SUBSTRATE cost (all 5 LLMs × 4 seams × 50 seeds), no-tool
schelling $1.64 · sugarscape $3.65 · zi $3.19 · dga $1.96 → **$10.44 per substrate.**

## C. Compile-type / language / tool dimensions
- **language (6) & compile-type (2):** **no per-cell $ effect.** Each substrate you *add* costs another
  ~$10.44 (all seams, 50 seeds) — but only the native ones buy new signal (see the split above).
- **tool-setting (tool vs no-tool):** tool mode adds a function-calling tool schema (~50–100 tok/call)
  plus a round-trip when the LLM elects the calculator — **≈ +40% tokens on affected cells**. It applies
  only to (a) numeric-value decisions (the trade markup / a price seam) and (b) LLMs that actually emit
  tool calls (gpt-nano yes; qwen/llama/mistral partial; **jev has no function-calling** → tool ≡ no-tool
  for jev). Running a tool ablation **doubles** the affected cells, and the tool arm is ~1.4× its no-tool
  arm. For the discrete-movement seams (schelling, sugarscape-move, dga-move) the tool factor is N/A.

## D. Scenario totals (50 seeds)
| scenario | cost |
|---|---|
| **FULL** paid: all substrates × all 4 seams | **~$125** |
| **Native-only paid (6 langs) + WASM via stub ($0)** — recommended | **~$63** |
| **Single substrate** (e.g. python-native), all 4 seams | **~$10.4** |
| **Cheapest seam (schelling)** across all 12 substrates | **~$20** |
| Cheapest seam, python-native only (first pilot) | **~$1.6** |

Add ~+40% to the affected numeric-seam cells if a tool/no-tool ablation is included (roughly +$5–15
depending on scope; negligible for schelling-only).

## Recommendation
1. **Pilot:** schelling on python-native, 50 seeds — **~$1.6**, proves the paid backend end-to-end.
2. **Model-math comparison:** all 4 seams across the **6 native** substrates — **~$63** — the scientifically
   meaningful spend (per-language trajectories differ).
3. **WASM seam-fidelity:** keep on the **stub ($0)** unless a specific reason to pay for live-LLM guest
   relay; the full paid 12-substrate run is **~$117** and mostly re-buys identical host-model decisions.
Set the cap at each tier's number + ~30% headroom. gpt-5-nano dominates; dropping it (open models + jev
only) cuts any figure by ~85%.
