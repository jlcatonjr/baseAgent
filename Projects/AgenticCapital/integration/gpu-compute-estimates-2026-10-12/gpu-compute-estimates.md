---
title: "GPU compute for Experiment 1's ZI and LLM traders: what it would take, and how long"
date: 12 October 2026
css: report.css
---

**For:** Jim (harness), Kevin (simulation) and John (drafting). **Written by:** Claude, for Jim. **Status:** a
planning estimate. It changes nothing in the spec, the configuration or the harness pin, and no study call was made
to produce it.

**The question.** How many GPUs would our ZI simulations need, and how long would they take, given the GPUs
available? "The ZI simulations" is read here as Experiment 1 (zero-intelligence traders against LLM traders): its
control runs and its LLM runs. The other ZI workload, the LLM-workflow battery's ZI seam, is covered briefly in §9.

**Terms.**

- **Core campaign:** one model's whole run of the protocol: both screens, the planning pilot, the diagnostics, the
  temperature-zero cells and the confirmatory runs (Parts B to D, C1).
- **Sizes at ZI-C's spread:** the expected confirmatory sample sizes, computed in C1 from the spread of outcomes
  among the constrained random traders (ZI-C).
- **Twice that spread:** a larger planning case.
- **Protocol ceiling:** every run uses all 3,000 decision opportunities.

## Summary

1. **The ZI traders themselves need no GPU.** The control traders are pure Python and take about 14 ms per run on
   average. All 44,000 runs of the final comparator block take about 10 CPU-minutes, measured on this machine, and
   under 2 minutes on six cores (§2). This covers every non-LLM arm: ZI-C, ZI-U, ZIP, GD and the others.
2. **GPUs matter only for the LLM traders, and only for two models.** Of the five roster models, only gemma-3-27b
   and llama-3.3-70b publish their weights. gpt-4o-mini, gemini-2.5-flash-lite and jev-1.13 run only behind their
   providers' APIs (§1).
3. **The work is almost all prefill.** Prefill is the model reading the prompt. A call reads about 460 to 770 tokens
   and writes at most 8, so the work is arithmetic: about 137 GFLOP per prompt token for llama-3.3-70b and 51 for
   gemma-3-27b (§3).
4. **What it takes.** Llama-3.3-70b needs 2 H100s per copy (fp8), or one H200 or B200. Gemma-3-27b fits on one H100
   (Table 2). At the expected sizes, one model's core campaign takes:
   - about **23 hours on 2 H100s** for llama, and about **15 hours on 1 H100** for gemma;
   - on one 8-GPU H100 node, about **6 hours** for llama and **2 hours** for gemma, or about **9 hours** for both one
     after the other (Tables 3 to 5).

   Beyond about 16 GPUs the returns fall off. Each phase must wait for its last run, a chain of up to 3,000 calls.
5. **Runs in parallel, not GPUs, set the time.** Jim's setting is 4 runs in parallel per model, and 2 for llama
   (D1). After failures on 9 October, llama and gemma ran their pilots at one run in parallel. At that rate, llama's
   core takes about 16 to 17 days and gemma's about 25. At 4 runs in parallel, the API-only models take 1.6 to 3.4
   days (Table 7). At 50 runs in parallel, the APIs would also finish one model in 4 to 15 hours, if each endpoint
   sustained it (Table 8). The two open-weights endpoints failed calls even at one run in parallel. GPUs give those
   two models capacity that we control.
6. **Cost is about equal.** H100s for both open models cost about $170 to $220 at the central estimate, against $178
   through the APIs (C2). With setup, idle time, the redone pilots and a benchmark, self-hosting comes to roughly
   $250 to $400 in the central case, and up to about $750 in the pessimistic one (§6).
7. **Self-hosting is a protocol change.** A self-hosted model is a new service. It takes a harness backend, a new tag
   and a re-pin. At a re-pin, every roster model is screened again and every pilot already run is redone, the three
   API-only models' pilots included (Part A, item 23). The new runs do not pool with API runs. That decision is
   Kevin's and Jim's (§7).
8. **Two cheaper routes come first** (§8). The first needs no re-pin: raise the API-only models' runs in parallel
   within the protocol, which D1 allows once a pilot's first cell shows under 2% infrastructure failures. The
   second is the probe of AkashML against Cloudflare for llama, already agreed. Either way, measure throughput on
   one rented GPU node before deciding; that costs about $23 to $30 (§10).

<figure>
<img src="figures/wallclock-vs-gpus.svg" alt="Log-log chart of machine time against the number of H100 GPUs, for one model's core campaign at the expected sizes. Self-hosted llama-3.3-70b falls from about 23 hours on 2 H100s to under 2 hours on 64; gemma-3-27b from about 15 hours on 1 H100 to under an hour. Dashed reference lines show the same work through the APIs at Jim's settings: about 8 days for llama at 2 runs in parallel, 6 days for gemma at 4, and 3.4 days for gpt-4o-mini at 4." />
<figcaption>Machine time for one model's core campaign at the expected sizes (ZI-C's spread), central estimate.
Solid lines: self-hosted on H100s (fp8). Dashed lines: the same work through the pinned APIs at Jim's setting for runs
in parallel. For llama and gemma, those lines assume throughput scales with runs in parallel, which their pilots did
not show. gpt-4o-mini cannot move to GPUs; it is shown because, after llama and gemma, it is the model the study waits
on. In the HTML version, hover over a point to see its value. The numbers are in Tables 3, 4 and 7.</figcaption>
</figure>

## 1. What runs where

Experiment 1 compares LLM traders with ZI control traders in Jim's double-auction market (`models/zi_traders.py`),
driven by the simulation in `experiment1/sim/`. It has two kinds of work:

- **Control runs**, with no model call. There are seven control arms (ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned,
  GD), each in three worlds, with and without the capacity cap, plus two finer-grid cells: 44 cells in all. Each
  cell has 1,000 runs in the final comparator block (Part B, B1 item 6). This is CPU work (§2).
- **LLM runs.** A run makes one model call per decision opportunity, up to 3,000 (30 traders, 20 turns, 5 periods).
  Within a run the calls are sequential, because each decision changes the book that the next trader sees. Separate
  runs are independent (D1).

The roster of 6 October has five models (C3). Only two of them publish their weights:

| Model | Slot | Could it run on our GPUs? |
|---|---|---|
| gemma-3-27b | open weights (Parasail fp8 today) | Yes |
| llama-3.3-70b | open weights (AkashML fp8 today) | Yes |
| gpt-4o-mini | small closed (OpenAI) | No: API only |
| gemini-2.5-flash-lite | inexpensive frontier (Google AI Studio) | No: API only |
| jev-1.13 | decisions-only (TypeSafe) | No: API only |

Every GPU figure below is therefore for gemma-3-27b and llama-3.3-70b. How long the other three take depends on how
many of their runs go in parallel against their APIs. That is Jim's setting (D1, 7 October: 4 runs per model, and 2
for llama), not a question of hardware.

## 2. The ZI control runs: CPU, minutes

The control runs were timed with the experiment's own code. A scratch copy of `experiment1/sim/` was run against a
worktree of the pinned harness (`harness-a12-v5`, `281a8de`). It called `ac_sim.run_one` for five development seeds
in each of the 44 cells, on one core of an Apple M3 Max (`scripts/time_controls.py`, output
`data/control_run_timing_m3max.json`).

| Measure | Value |
|---|---|
| Mean time per run, over the 44 cells | 13.7 ms |
| Slowest cell (GD, steep world, no cap) | 47 ms per run |
| Final comparator block (44 cells × 1,000 runs), one core | about 10 minutes (604 CPU-seconds) |
| The same at `run_controls.py`'s 6 worker processes | under 2 minutes, before the event-stream replays |

Development mode adds ZIP tuning (61 candidates in stage 1, then up to 6 on 200 seeds), another few minutes. A GPU
would not help. Each run is a short sequential loop of a few thousand small decisions, with nothing to vectorize, and
a laptop finishes the block before a GPU instance would boot.

The same code also gives the simulation's own cost per LLM decision. The probe `scripts/llm_side_probes.py` drives
the five core cells with a scripted model and no network calls; its output is `data/llm_side_probes.json`. Rendering
the prompt, parsing the reply and the market's bookkeeping take **0.02 to 0.04 ms per decision**.

The production journal adds fsynced writes around each call (`journal.py`). One such write measured 0.03 ms here, but
macOS `fsync` does not force data to stable storage, so a cloud volume will cost more: typically a fraction of a
millisecond. At a GPU's rate of tens to hundreds of calls per second, the harness is not the bottleneck.

## 3. The LLM runs: how much work, and how it is estimated

**How much work.** The workload is the spec's own (Parts B to D v0.14, C1). The spec computes it from the control runs
and from prompts rendered on recorded market states. For one chat model's core campaign, including a 5% allowance for
retries:

| Scenario (C1) | Model calls | Input tokens |
|---|---|---|
| Sizes at ZI-C's spread (expected) | 1,017,398 | 607.9 million |
| Sizes at twice that spread | 1,706,684 | 950.6 million |
| Protocol ceiling | 3,002,612 | 1,746.6 million |

Tables 3 to 7 use all three rows. C1 counts four characters per token, and warns that input could be up to a third
higher; the pessimistic case below adds that third. jev-1.13 runs no temperature-zero screen or cell, so its core is
smaller: 720,229 calls at the expected sizes.

**Why prefill.** Each call sends a prompt of about 460 to 770 tokens, depending on the cell. C1 gives 463 tokens in
Tier A, 517 in Tier B and 768 unconstrained, and 1,534 in the finer-grid diagnostic. The model answers with an index of
at most 8 tokens (Part A, A5).

Serving a model has two phases:

- **Prefill** reads the whole prompt in one parallel pass, and is limited by the GPU's arithmetic.
- **Decode** writes the reply one token at a time, and is limited by memory bandwidth.

With 8 output tokens against about 600 input tokens, prefill does about 99% of the arithmetic. So the estimate is

> GPU-seconds = tokens × 2 × (non-embedding parameters) ÷ (dense peak FLOP/s at the precision served × MFU),

where MFU (model FLOPs utilization) is the share of the GPU's peak that serving achieves. The parameter counts come
from each model's published configuration (Table 1).

**MFU.** For long-context prefill, Agrawal et al. (2024) report 50 to 60% MFU for Llama-3 70B on H100 GPUs. The
paper does not state the precision behind that figure, and does not mention fp8, so it is read here as bf16. Our
prompts are short, and each call also pays for 8 decode steps, so the cases here are lower:

| Precision | Pessimistic | Central | Optimistic |
|---|---|---|---|
| bf16 | 25% | 40% | 55% |
| fp8 | 15% | 30% | 45% |

fp8 doubles the arithmetic peak, but real speed-ups over bf16 are smaller. The fp8 shares are chosen to give 1.2, 1.5
and 1.6 times the bf16 throughput. All six values are judgements, not measurements; §10 says how to replace them. The
pessimistic case also adds C1's extra third of tokens. Tables show the central value in bold and the range in
brackets.

**Phases and the limits on parallel speed-up.** The campaign has two machine phases:

- **Phase 1** is the planning pilot: 50 runs.
- **Phase 2** is everything after the plan freeze: 573 runs that can be in flight together at the expected sizes
  (363 confirmatory, 180 temperature-zero, 30 finer-grid), or 903 at the larger sizes. Its calls also count the
  screens and the short diagnostics.

Between the phases come human steps: validating the pilot, then freezing and approving the plan (B2). They are not
machine time and are left out of every table.

A GPU is fastest when it processes many prompts together. Each run's calls are sequential, so prompts in flight at
once must come from different runs. Two limits follow:

- **Runs available.** Only as many calls can be in flight as there are runs. With 50 runs, the pilot cannot keep more
  than about 8 H100s busy for gemma, or about 15 for llama.
- **The tail.** The last runs to start finish one run-length later, while most GPUs sit idle. Each phase is
  therefore charged its compute time plus one longest run: 3,000 calls at an assumed 0.5 s per call for llama (25
  minutes) and 0.3 s for gemma (15 minutes), on dedicated GPUs under load. For comparison, at the shared API
  endpoints the median successful call took 0.87 s for llama and 1.09 s for gemma, network included. The mean time
  per call at one run in parallel, retries included, was about 1.4 s and 2.1 s.

## 4. What the GPUs must hold

A copy of the model must fit its weights in GPU memory, with room left for the **KV cache**: the working memory that
holds each prompt's attention keys and values while it is processed.

The sizing rule used here:

- At most 90% of memory is used, with at least 20 GB left for KV.
- A copy split across several GPUs (**tensor parallelism**) is charged a 10% loss on NVLink and 20% on PCIe.
- A100s have no fp8 arithmetic, so they serve in bf16.

<!-- table:1 -->
### Table 1. What one copy of each model needs

| Model | Parameters (text model) | Compute per prompt token (2 × non-embedding parameters) | Weights, fp8 / bf16 | KV cache per token (bf16) |
|---|---|---|---|---|
| llama-3.3-70b | 70.6 B | 137 GFLOP | 73 GB / 141 GB | 0.33 MB |
| gemma-3-27b | 27.0 B | 51 GFLOP | 28 GB / 54 GB | 0.51 MB |

<!-- /table:1 -->

Table 1's compute column counts the matrix work per prompt token. The embedding lookup is not arithmetic, and the
output head runs only on the last token, so 137 GFLOP is a little less than twice 70.6 billion.

<!-- table:2 -->
### Table 2. Smallest serving group per GPU type, and prompt tokens per second per GPU at the central MFU

| GPU | llama-3.3-70b: GPUs per copy (precision) | tokens/s per GPU | gemma-3-27b: GPUs per copy (precision) | tokens/s per GPU |
|---|---|---|---|---|
| H100 SXM 80GB | 2 (fp8) | 3,903 | 1 (fp8) | 11,596 |
| H200 SXM 141GB | 1 (fp8) | 4,337 | 1 (fp8) | 11,596 |
| B200 180GB (secondary source) | 1 (fp8) | 9,861 | 1 (fp8) | 26,369 |
| A100 SXM 80GB | 4 (bf16) | 820 | 2 (bf16) | 2,194 |
| L40S 48GB | 4 (fp8) | 1,285 | 2 (fp8) | 3,436 |

<!-- /table:2 -->

KV room is not a constraint at these sizes. A 600-token prompt for llama-3.3-70b needs about 0.2 GB of KV, so two
H100s hold a few hundred prompts in flight, more than the runs available can ever supply.

## 5. How long it takes, given the GPUs

Tables 3 and 4 give the time for **one model's core campaign** on H100s: phase 1 and phase 2, with no human steps.
The pilot is included because a self-hosted model is a new service and would need a pilot of its own (§7). The two
models can run at the same time on separate GPUs, or one after the other on the same GPUs.

<!-- table:3 -->
### Table 3. llama-3.3-70b on H100 SXM (fp8): machine time for one model's whole core campaign

Central estimate in bold; optimistic to pessimistic in brackets. Both phases (pilot, then everything after the plan freeze), excluding the human steps between them.

| H100s | Sizes at ZI-C's spread | Sizes at twice that spread | Protocol ceiling (every run uses all 3,000 opportunities) |
|---|---|---|---|
| 1 | does not fit | does not fit | does not fit |
| 2 | **22.8 h** (15.4 h to 2.5 days) | **35.1 h** (23.7 h to 3.8 days) | **2.7 days** (42.8 h to 7.0 days) |
| 4 | **11.8 h** (8.1 h to 30.0 h) | **18.0 h** (12.3 h to 46.4 h) | **32.3 h** (21.8 h to 3.5 days) |
| 8 | **6.3 h** (4.5 h to 15.4 h) | **9.4 h** (6.6 h to 23.6 h) | **16.6 h** (11.3 h to 42.7 h) |
| 16 | **3.6 h** (2.7 h to 8.1 h) | **5.1 h** (3.8 h to 12.2 h) | **8.7 h** (6.2 h to 21.8 h) |
| 32 | **2.3 h** (1.9 h to 4.5 h) | **3.1 h** (2.4 h to 6.5 h) | **5.0 h** (3.8 h to 11.3 h) |
| 64 | **1.7 h** (1.5 h to 2.7 h) | **2.1 h** (1.7 h to 3.8 h) | **3.1 h** (2.5 h to 6.2 h) |

<!-- /table:3 -->

<!-- table:4 -->
### Table 4. gemma-3-27b on H100 SXM (fp8): machine time for one model's whole core campaign

Central estimate in bold; optimistic to pessimistic in brackets. Both phases (pilot, then everything after the plan freeze), excluding the human steps between them.

| H100s | Sizes at ZI-C's spread | Sizes at twice that spread | Protocol ceiling (every run uses all 3,000 opportunities) |
|---|---|---|---|
| 1 | **15.3 h** (10.3 h to 39.7 h) | **23.6 h** (15.9 h to 2.6 days) | **42.9 h** (28.8 h to 4.7 days) |
| 2 | **7.9 h** (5.4 h to 20.1 h) | **12.0 h** (8.2 h to 31.2 h) | **21.7 h** (14.6 h to 2.4 days) |
| 4 | **4.2 h** (3.0 h to 10.3 h) | **6.3 h** (4.3 h to 15.8 h) | **11.1 h** (7.6 h to 28.7 h) |
| 8 | **2.3 h** (1.8 h to 5.4 h) | **3.4 h** (2.5 h to 8.2 h) | **5.8 h** (4.1 h to 14.6 h) |
| 16 | **1.5 h** (1.2 h to 3.0 h) | **2.0 h** (1.6 h to 4.3 h) | **3.3 h** (2.4 h to 7.5 h) |
| 32 | **1.1 h** (55 min to 1.8 h) | **1.3 h** (1.1 h to 2.5 h) | **2.0 h** (1.6 h to 4.1 h) |
| 64 | **51 min** (47 min to 1.2 h) | **59 min** (52 min to 1.5 h) | **1.4 h** (1.2 h to 2.4 h) |

<!-- /table:4 -->

How to read them:

- **Up to about 8 to 16 GPUs, doubling the GPUs nearly halves the time.** In this range the arithmetic is the limit.
- **Beyond that, the tail dominates.** Each phase still waits for its longest run, so 64 H100s give about 1.7 hours
  for llama and 51 minutes for gemma. Extra GPUs then mostly sit idle.
- **A sensible rental is one 8-GPU node.** An 8 × H100 node runs both models one after the other in about 9 hours of
  machine time at the expected sizes. The elapsed time also includes however long the pilot validation and the plan
  freeze take.

Other GPU types, at 8 GPUs and the expected sizes:

<!-- table:5 -->
### Table 5. Every GPU type at 8 GPUs, sizes at ZI-C's spread (central estimate)

| GPU | llama-3.3-70b | gemma-3-27b | Both, one after the other on the same 8 GPUs |
|---|---|---|---|
| H100 SXM 80GB | 6.3 h | 2.3 h | 8.7 h |
| H200 SXM 141GB | 5.8 h | 2.3 h | 8.1 h |
| B200 180GB | 3.1 h | 1.4 h | 4.5 h |
| A100 SXM 80GB | 26.9 h | 10.2 h | 37.2 h |
| L40S 48GB | 17.5 h | 6.7 h | 24.2 h |

<!-- /table:5 -->

An H200 has the same arithmetic as an H100. Its gain is memory: llama fits on one GPU, which avoids the loss from
splitting a copy. The B200 has about twice the arithmetic; its figures come from spec aggregators, not NVIDIA's own
datasheet. A100s are four to five times slower than H100s here, since they lack fp8 and have a third of the bf16 peak.
They are still far faster than the APIs at today's settings.

## 6. What it costs

<!-- table:6 -->
### Table 6. Busy GPU-hours and rental cost, both open-weights models together

Compute-bound GPU-hours (central; pessimistic in brackets) times the listed hourly range. Idle time while runs drain, setup and model download are extra.

| GPU | Sizes at ZI-C's spread | Sizes at twice that spread | Protocol ceiling (every run uses all 3,000 opportunities) | $ per GPU-hour |
|---|---|---|---|---|
| H100 SXM 80GB | 59 GPU-h (156); $170 to $587 | 92 GPU-h (244); $266 to $919 | 168 GPU-h (448); $488 to $1,687 | 2.90 to 3.77 |
| H200 SXM 141GB | 54 GPU-h (144); $190 to $634 | 85 GPU-h (225); $297 to $992 | 156 GPU-h (414); $545 to $1,822 | 3.50 to 4.40 |
| B200 180GB | 24 GPU-h (63); $179 to $515 | 37 GPU-h (99); $280 to $806 | 69 GPU-h (182); $514 to $1,480 | 7.50 to 8.13 |
| A100 SXM 80GB | 287 GPU-h (609); $301 to $908 | 449 GPU-h (953); $471 to $1,420 | 824 GPU-h (1,751); $865 to $2,609 | 1.05 to 1.49 |
| L40S 48GB | 183 GPU-h (486); $177 to $530 | 286 GPU-h (761); $278 to $829 | 526 GPU-h (1,397); $510 to $1,523 | 0.97 to 1.09 |

<!-- /table:6 -->

**Against the APIs.** The APIs cost $178 for the two open models at the expected sizes, and $279 at twice the spread
(C2: llama $126 and $197, gemma $52 and $82). At the central estimate, H100 compute for both comes to about $170 to
$220, about the same.

**What Table 6 leaves out:**

- **Setup, model download and idle time** while runs drain and around the plan freeze: allow 2 to 4 hours of an
  8-GPU node, about $45 to $120.
- **The redone screens and pilots** of the three API-only models after the re-pin (§7): about $16 for the three,
  from C1's pilot workload at C2's prices. This is an estimate from the spec, not the pilot's ledger, which falls under
  the exposure rule.
- **The throughput benchmark** that should come first (§10): about $23 to $30.
- **A host that passes the `@security` review** (§7). The prices above are one index's cheapest and median current
  offers on 12 October. A secure-cloud or hyperscaler host costs more.

With these items, self-hosting comes to roughly $250 to $400 in the central case, and up to about $750 in the
pessimistic one.

Whether the Acton grant may pay for GPU rental, and how a GPU budget is held outside the harness's spending control
(C4), are questions for Kevin.

## 7. The API route, and what self-hosting would change

**The baseline.** The baseline is the same work through today's pinned endpoints. Its rates come from the planning
pilot of 9 to 10 October, using only its call accounting (`failure-explorer-2026-10-11/data/pilot_summary.json`):
calls settled per hour, and latency.

Under the exposure rule, only rates are used here. Settled totals and durations are not copied: with the count of
published runs they would give calls per run, which depends on trading. For the same reason, if these tables are later
rescaled from the pilot's measured use, the rescaled version should go to Kevin, not to Jim, before release.

<!-- table:7 -->
### Table 7. The same work through the pinned API endpoints, at the pilot's measured throughput

| Model (endpoint) | Measured | Whole core, ZI-C's spread | After the pilot, ZI-C's spread | After the pilot, twice that |
|---|---|---|---|---|
| gpt-4o-mini (OpenAI) | 12,450 calls/h at 4 runs in parallel | 3.4 days | 3.1 days | 5.4 days |
| gemini-2.5-flash-lite (Google AI Studio) | 17,153 calls/h at 4 runs in parallel | 2.5 days | 2.3 days | 3.9 days |
| jev-1.13 (TypeSafe, decisions-only) | 18,709 calls/h at 4 runs in parallel † | 38.5 h | 34.1 h | 3.0 days |
| llama-3.3-70b (AkashML fp8) | 2,565 calls/h at 1 run in parallel | 16.5 days at 1; 8.3 days at 2* | 15.2 days at 1; 7.6 days at 2* | 26.4 days at 1; 13.2 days at 2* |
| gemma-3-27b (Parasail fp8) | 1,715 calls/h at 1 run in parallel (before its pilot was halted on 9 October) | 24.7 days at 1; 6.2 days at 4* | 22.7 days at 1; 5.7 days at 4* | 39.5 days at 1; 9.9 days at 4* |

\* If throughput scaled linearly with runs in parallel, which the pilot did not test: both endpoints failed calls in bursts at more than one run in parallel on 9 October.

† jev-1.13 runs no temperature-zero screen or cell (C1), so its core is smaller: 720,229 calls at ZI-C's spread and 1,409,514 at twice that.

<!-- /table:7 -->

<!-- table:8 -->
### Table 8. The API route at more runs in parallel, if each endpoint sustained its pilot rate per run

Whole core at ZI-C's spread, with the same phases and tail as Tables 3 and 4. The pilot did not test these settings; rate limits and burst failures decide whether an endpoint sustains them.

| Model (endpoint) | Seconds per call, one run | 4 runs in parallel | 10 runs | 50 runs |
|---|---|---|---|---|
| gpt-4o-mini (OpenAI) | 1.2 | 3.5 days | 34.6 h | 8.5 h |
| gemini-2.5-flash-lite (Google AI Studio) | 0.8 | 2.5 days | 25.1 h | 6.1 h |
| jev-1.13 (TypeSafe, decisions-only) | 0.8 | 39.8 h | 16.7 h | 4.4 h |
| llama-3.3-70b (AkashML fp8) | 1.4 | 4.2 days | 42.0 h | 10.3 h |
| gemma-3-27b (Parasail fp8) | 2.1 | 6.3 days | 2.6 days | 15.4 h |

<!-- /table:8 -->

Read together, Tables 7 and 8 show two things:

- **At today's settings the open-weights endpoints are the slow ones.** They need two to four weeks, or about a week
  if Jim's settings scaled cleanly. At 50 runs in parallel, every model would finish in 4 to 15 hours, about what
  GPUs give. The open question is whether an endpoint sustains that.
- **The evidence is uneven.** On 9 October AkashML and Parasail failed calls in bursts at 2 and 4 runs in parallel,
  and they kept failing at one run in parallel, which points to limits upstream rather than to our load.
  - Llama's pilot finished at one run in parallel, with 3.3% infrastructure failures: under the 5% trigger for the
    Cloudflare move.
  - Gemma's pilot was halted early. Its retry windows of 11 October passed: 6 failures in 1,000 scored attempts, as
    Kevin reported them. It resumes at one run in parallel (item 24, recorded in the reply of 12 October). Its rate in
    Table 7 is from 9 October and is the least certain there.
  - OpenAI, Google AI Studio and TypeSafe ran at 4 runs in parallel with few or no infrastructure failures.

**What self-hosting would change.** None of the following is in the spec today, and each is a decision or a piece of
work:

1. **A new service, and a re-pin for everyone.** Part A pins each open-weights model to a named provider's fp8
   endpoint, and the service-identity rule (B3 item 2) checks it on every call. A self-hosted copy has its own
   quantization recipe, kernels and numerics, which are not Parasail's or AkashML's. It needs:
   - a harness backend;
   - a frozen profile, with the equivalent of a snapshot;
   - a new tag and a re-pin.

   Part A item 23 sets the cost of a re-pin, for the Cloudflare move: "every roster model is screened again and any
   pilot already run is redone." That includes the API-only models' pilots. D1 plans about 5½ hours for a pilot at
   about one second per call and 4 runs in parallel, and §6 puts the three at about $16. The self-hosted runs form a
   new cohort and never pool with API runs.
2. **The spending control.** The coordinator prices each call from the endpoint's frozen snapshot (C4). A self-hosted
   endpoint has no token price, so it needs a recipe of its own, such as zero per call, with a GPU budget held outside
   the harness.
3. **Sampling settings and seeds.** vLLM accepts the uniform parameters: temperature, `top_p`, the penalties,
   `top_k`, `min_p`, at most 8 tokens, no reasoning, and the per-call seed. Today the provider fixes them; self-hosted,
   we would have to show them. Whether a batching server gives the same reply to the same seeded request at different
   batch sizes has not been checked here. The replay checks recorded replies rather than regenerating them, so this is
   not a defect, but it should be tested on a fixed panel and written down.
4. **Runs in parallel.** The times in Tables 3 and 4 need tens to hundreds of runs in parallel, not 2 to 4. That is a
   recorded change of Jim's setting (D1), keeping the interleaved start order (B2 item 4).
5. **Confinement.** A rented GPU host is a new place where prompts are processed. The `@security` review that covered
   the API backends would have to cover it too: egress, who controls the host, and the disposal of journals.

## 8. Cheaper routes to the same end

- **Raise runs in parallel for the API-only models, within the protocol.** D1 allows a model's count to be raised
  once the first cell of its pilot shows under 2% infrastructure failures, with the change recorded. gpt-4o-mini,
  gemini-2.5-flash-lite and jev-1.13 met that bar in the pilot. Raising them takes no re-pin, and Table 8 shows the
  gain, subject to each provider's rate limits.
- **The agreed probe and fallback for llama.** Cloudflare's fp8 endpoint (Part A, item 23) would also be a re-pin,
  but one already agreed and priced: $200 more in allocation. Llama's pilot stayed under its 5% trigger. A short
  probe of AkashML against Cloudflare, at 1, 2 and 4 runs in parallel, is agreed under a rule recorded in item 24. That
  item is on the v3.6 branch and not yet merged. The probe will show whether either endpoint sustains more runs in
  parallel.
- **A dedicated deployment from a pinned provider.** Parasail or AkashML might offer capacity reserved for us. That
  would probably still be a new endpoint and a re-pin. Its cost and identity have not been checked.

## 9. The battery's ZI seam

The LLM-workflow battery (`Projects/LLMWorkflowReliabilityABM`) also runs ZI traders, and it is the larger ZI
workload. Doc 11 prices the ZI seam's full cross at about $18,750, at 8,000 calls per simulation. Its open-weights
models are small (7 to 12 billion parameters), and their ZI prompts are short: 53 to 79 tokens on average in the
lean-2026-10 wave (`battery_cells.jsonl`, an open dataset).

<!-- table:9 -->
### Table 9. The battery's ZI seam: approximate prefill compute per million calls on H100s (fp8, central MFU)

| Model | Prompt tokens per call (measured mean) | Parameters (nominal, embeddings included) | H100-hours per million calls, prefill only |
|---|---|---|---|
| llama-3.1-8b | 66 | 8 B | 0.49 |
| qwen-2.5-7b | 79 | 7.6 B | 0.56 |
| mistral-nemo | 53 | 12.2 B | 0.61 |

<!-- /table:9 -->

The prefill compute is therefore roughly half an H100-hour per million calls. One GPU of any recent kind holds these
models. Table 9 is approximate in both directions:

- It counts all parameters, embeddings included, which overstates the work.
- It assumes the MFU of the roster's longer prompts, which may overstate the speed on prompts this short.
- It leaves out decode. The battery's output lengths were not measured here, and with prompts this short the decode
  steps may cost as much as the prefill. The battery is not bound by Experiment 1's service-identity pin, so
self-hosting it would be a smaller change. If it is wanted, it deserves its own estimate from its own call records.

## 10. Limits, and how to firm this up

- **MFU and latency are assumed, not measured on our prompts.** One hour on one 8 × H100 node would replace both with
  measurements, at about $23 to $30. The test is vLLM's serving benchmark (`vllm bench serve`), run on prompts
  rendered by the simulation (`scripts/llm_side_probes.py` renders them) at the planned concurrency, for both
  models. Every table then rescales through `data/inputs.json`. This is worth doing before the numbers are used to
  decide anything: the central case could still be optimistic.
- **Prefix caching is not counted.** In the Tier A and Tier B cells, 95 to 99% of each prompt's characters repeat,
  from the start, the same trader's previous prompt (the rules and the trader's role come first; only the market state
  at the end changes). In the unconstrained cell the figure is 48% (`data/llm_side_probes.json`). Servers with prefix
  caching (vLLM's automatic prefix caching, SGLang's radix cache) can skip recomputing a shared start, which could cut
  prefill several-fold.
  - The cache has to hold 30 traders' contexts per run, about 6 GB of KV per run for llama in bf16, so it competes
    with the runs in flight.
  - The measurement used a scripted model, whose market paths differ from an LLM's.
  - Measure it with the benchmark, and check that cached and uncached serving give the same replies.
- **The workload totals are spec estimates.** The pilot measures each model's real calls per run and tokens per call,
  and those replace C1's guesses at the plan freeze. Rescaling from them falls under the exposure note in §7.
- **GPU prices** are one index's snapshot of 12 October 2026, from the cheapest current offer to the median. They
  move weekly.
- **B200 figures are secondary.** The aggregators disagree on its memory (180 or 192 GB). Llama fits on one GPU either
  way.
- **Not covered:**
  - the optional extensions: about 80,700 calls and 45.5 million tokens per model (C1), roughly 8% more;
  - a new roster model;
  - the battery beyond §9.
- **This machine cannot do it.** The Apple M3 Max here (64 GB) could hold a 4-bit llama, but its arithmetic is far
  below one H100's, and a 4-bit build is not the pinned fp8 service. The RTX 4050 machine in the operator setup
  (`docs/partC-operator-decisions.md`, OP6) has 6 GB (`serve/deploy/HANDOFF-macM3.md`): too little for either roster model, though enough for the
  battery's small models at 4-bit.

## Reproduce

From this folder:

1. `python3 scripts/estimate.py` reads `data/inputs.json` and the measured timings. It writes `data/estimates.json`,
   `tables.md` and `figures/wallclock-vs-gpus.svg`.
2. `python3 scripts/build.py` copies the tables into this file and builds the self-contained
   `gpu-compute-estimates.html`.
3. `node tests/report_e2e.mjs` serves the HTML over HTTP and checks it with Playwright in light, dark and phone
   layouts: no failed or external request, no console error, no horizontal scroll. It writes `tests/e2e-report.json`
   with the page's hash.

The probes need `E1_SIM` set to a copy of `experiment1/sim` whose `../baseAgent` is a checkout at `harness-a12-v5`:

- `scripts/time_controls.py 5` writes `data/control_run_timing_m3max.json`;
- `scripts/llm_side_probes.py` writes `data/llm_side_probes.json`.

Neither makes a network or model call.

## Sources

- Experiment 1 specification, Parts B to D, draft v0.14 (8 October 2026): B1, B2, B3, C1 (workload), C2 (API cost),
  C3, C4 and D1. `Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PARTS_B_C_D.md`.
- Experiment 1 specification, Part A, draft v3.5: A5 and items 22 and 23.
  `Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`.
- Planning pilot call accounting, as of 11 October 2026, 02:15 EDT (rates only, under the exposure rule).
  `Projects/AgenticCapital/integration/failure-explorer-2026-10-11/data/pilot_summary.json`.
- Battery records and cost study: `Projects/AgenticCapital/integration/failure-explorer-2026-10-11/data/battery_cells.jsonl`;
  `Projects/LLMWorkflowReliabilityABM/11-cost-update-50-per-setting.md` (21 September 2026).
- Operator setup: `docs/partC-operator-decisions.md`, OP6; `serve/deploy/HANDOFF-macM3.md` (the RTX 4050's 6 GB).
- Gemma's retry and the llama probe: `Projects/AgenticCapital/integration/reply-to-kevin-2026-10-12-three-points.md`
  (12 October 2026), §§1 and 3. Part A item 24 is on the v3.6 branch, not yet on `main`.
- Agrawal, Amey, Haoran Qiu, Junda Chen, Íñigo Goiri, Chaojie Zhang, Rayyan Shahid, Ramachandran Ramjee, Alexey
  Tumanov, and Esha Choukse. 2024. "No Request Left Behind: Tackling Heterogeneity in Long-Context LLM Inference with
  Medha." arXiv:2409.17264 (v5). <https://arxiv.org/abs/2409.17264>. Prefill MFU of 50 to 60% for Llama-3 70B, on 16
  DGX-H100 servers. The precision is not stated.
- NVIDIA. "H100 Tensor Core GPU," "H200 Tensor Core GPU," "L40S GPU," and "A100 Tensor Core GPU" product pages.
  Accessed 12 October 2026. <https://www.nvidia.com/en-us/data-center/h100/>,
  <https://www.nvidia.com/en-us/data-center/h200/>, <https://www.nvidia.com/en-us/data-center/l40s/>,
  <https://www.nvidia.com/en-us/data-center/a100/>. Their Tensor Core figures are with sparsity; dense is half.
- B200 (secondary sources). flopper.io, "NVIDIA HGX B200 8-GPU" spec sheet,
  <https://flopper.io/system/nvidia-hgx-b200-8-gpu>. Spheron, "NVIDIA B200 complete guide,"
  <https://www.spheron.network/blog/nvidia-b200-complete-guide/>.
- Model configurations: the `config.json` of Llama-3.3-70B-Instruct and of gemma-3-27b-it, read from the public
  mirrors <https://huggingface.co/unsloth/Llama-3.3-70B-Instruct> and <https://huggingface.co/unsloth/gemma-3-27b-it>.
  The originals, `meta-llama/Llama-3.3-70B-Instruct` and `google/gemma-3-27b-it`, are gated. The battery models'
  sizes are nominal, taken from their names.
- GPU prices. gpuperhour.com, "Cloud GPU Price Index," snapshot of 12 October 2026,
  <https://gpuperhour.com/gpu-price-index>. Cross-checked against Spheron, "GPU Cloud Pricing Comparison 2026," rates
  live as of 17 September 2026, <https://www.spheron.network/blog/gpu-cloud-pricing-comparison-2026/>.
- Serving software named in §7, §8 and §10 (vLLM, its serving benchmark and automatic prefix caching; SGLang's radix
  cache): described from their public documentation. They were not run or benchmarked for this report.
