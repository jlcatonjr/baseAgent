# Experiment 1 specification, Parts B to D: Procedure, cost and time

**Zero-intelligence traders versus LLM traders, before replication**

*Draft v0.1, 2026-09-29. Companion to Part A (content), draft v2.2. Written by Claude with Kevin Vallier (simulation),
for James Caton (harness) and John Schuler (drafting). Every figure below is computed by `spec/build_parts_bcd.py`
from the control runs, the planning results, prompts rendered on recorded market states, and the public OpenRouter
price list fetched on 2026-09-29; none is typed by hand. Latencies and reasoning-token counts are Jim's
measurements, cited where used. Prices change: they are checked again before any purchase.*

**Decisions marked for Kevin and Jim:** the model roster and the frontier model's reasoning setting (C3); each
model's allocation and the reserve (C4); how the decisions-only model's backend passes our prompt (B1, item 2); how
many runs go in parallel (D1).

---

# Part B. Procedure

The order below is the protocol. Each gate must pass before the next step starts; a failed gate stops the study
until it is fixed and recorded.

## B1. Before any paid call

1. **Part A frozen.** Red-team round 4 dispositions applied; Kevin's four decisions made (the efficiency margin, the
   price-equivalence margin, the discipline tolerance, the family of eight contrasts); Jim and John approve Parts A
   to D.
2. **Harness pieces from Jim** (Part A, A12): a backend for each chosen model behind the harness's
   `CapabilityManager`, and the metadata channel on its result (tokens, latency, the upstream provider that served
   the call and the model version it reports, and for the decisions-only model its returned distribution and
   draw). For the decisions-only model (Jev-1.13) the
   backend must pass our whole prompt. Jim's two existing Jev backends differ here. The node backend
   (`experiments/battery/openrouter_backend.mjs`) cuts the prompt it sends as the decisions API's state at 4,000
   characters. The Python backend (`experiments/battery/run_inloop.py`) sends it whole, and also sends every line
   of it except the options a second time, as the question's instructions. Both backends' option parsers recover
   exactly our option list on every recorded control state checked (22,898 prompts). On these records
   the longest constrained prompt in the core cells has 3,915 characters, just under the cut; 4 of 1,598 (0.3%)
   of the unconstrained cell's prompts and 4 of 458 of the capped extensions' exceed it, and at grid spacing 1,
   610 of 934 (65%) do (the longest has 13,116 characters). Proposed, for Jim to decide: the state is the
   whole prompt, the instruction is one fixed sentence, and the criteria are our options.
3. **Model profiles frozen** for each model: provider, slug, provider-reported version where one exists,
   temperature where the model accepts one (1.0 in the core cells), maximum output tokens, and reasoning
   settings. By the price list, gpt-5-nano, gpt-6-luna and gpt-5-mini accept no temperature, and the decisions-only model takes no sampling
   settings at all. For these the profile records that the provider fixes the sampling, and the temperature-0
   extension is not run. OpenRouter can serve an open-weights model from any of several upstream providers unless
   the request pins one; the profile pins one, with fallbacks off. Jim's battery backends do not pin one today.
4. **Analysis frozen.** The hash of the analysis code (`analysis/analysis.py`, `analysis/analyze.py`,
   `config/analysis_v2.json`) is recorded in the plan file; nothing in them changes afterwards.
5. **Final comparator block** generated after the analysis hash is recorded: every control cell of A6, 1,000 runs
   each, seeds 300001 to 301000 (44,000 runs; no model calls, no cost).

## B2. For each model, in this order

1. **Reliability screen** (`sim/screen.py`): 240 prompts, seed 20261002. Pass: at most 6 unusable replies.
   Infrastructure failures are retried and do not count; if they persist, the screen stops and is rerun (A8). A
   model that fails is excluded and reported; nothing else is run on it.
2. **Planning pilot**: 10 runs in each of the five core cells (LS-B, LT-B, LL-B, LS-A, LS-U), on the pilot seeds
   (B4). Used only for planning and for the reversed-menu diagnostic's states; never in a confirmatory test.
3. **Plan frozen**: the planner (`analysis/planner.py`) turns the pilot's run-to-run spreads and discipline rates
   into each cell's confirmatory size (at least 60 runs; C6 by attainment), and the cap rule (C4) limits the sizes
   to the model's allocation. The sizes, the seed block, the allocation and the analysis hash are written to the
   plan file, which is hashed before the first confirmatory run. A margin is never widened to fit the budget.
4. **Confirmatory runs** are started in a fixed interleaved order (run 1 of each cell, then run 2 of each, and so
   on), so that drift in the provider's model over the days of running reaches every cell alike; with several runs
   in parallel, the next run in that order starts when one finishes. Each run writes its journal and resumes from
   it after any stop (`sim/llm_runner.py`). A run with an execution violation stops the cell until the defect is
   fixed, and the affected runs are rerun on their seeds.
5. **Diagnostics**: the reversed-menu check on 50 pilot states (150 calls), and the finer-grid lopsided cell at
   spacing 1 (30 runs).
6. **Extensions**, only if the model's allocation allows after the core cells: the capped symmetric and lopsided
   cells (Tier B), the symmetric cell at temperature 0 (models that accept a temperature), and the lopsided cell
   under Tier A; all descriptive.

## B3. Checks, analysis and release

1. **Every LLM run is replayed** from its recorded replies before analysis (every event compared, every prompt hash
   matched); any mismatch is an execution defect.
2. **Provider drift.** The upstream provider and the model version it reports are recorded on every call; if
   either changes during a model's runs, the runs stop, the change is reported, and the runs on each side of it
   are analyzed separately.
3. **Analysis** (`analysis/analyze.py`): it refuses to run unless the plan was kept, then reports the eight
   contrasts, the cell labels, the institution interaction, each cell's lower tail, the pilot runs excluded and any
   shortfall against the plan.
4. **Release**: the spec, the plan file, every journal, the run records, the control runs, the analysis output,
   and the code and configuration hashes. Every screened model is reported, whatever the result.

## B4. Seeds

| Use | Seeds |
|---|---|
| Control development and calibration (used) | 100001 to 101000 |
| ZIP tuning (used) | 5001 to 5200 |
| Final comparator block | 300001 to 301000 |
| Planning pilot, cell k (k = 0 to 4 for LS-B, LT-B, LL-B, LS-A, LS-U) | 400001 + 1000k to 400010 + 1000k |
| Confirmatory runs, cell k | 500001 + 10000k onward, in order (the plan file's block is 500001 to 549999) |
| Screen prompt draw | 20261002 |

Every model uses the same seeds. No two cells share a seed, as the analysis's independent-sample intervals assume.

## B5. Roles

- **Jim (harness):** the model backends and the metadata channel, the decisions-only model's prompt passing,
  provider keys and rate limits.
- **Kevin with Claude (simulation):** the screen, pilot, plan, runs, replays, analysis and the release package.
- **John (drafting):** the paper, from the frozen spec and the analysis output.

---

# Part C. Cost

## C1. How much work one model is

A run makes one model call per decision opportunity: at most 3,000 (30 traders, 20 turns, 5 periods). The table
takes the constrained random traders' (ZI-C's) decisions per run as the central guess: 1,583 symmetric,
2,221 steep, 908 lopsided. The unconstrained cell is priced at the symmetric figure, the costlier
case, since unconstrained random traders trade out after about 277. Prompt sizes are measured on every
decision of one recorded control run per cell: 517 tokens for a typical Tier B prompt, 463 for Tier A, 768
unconstrained, 1,534 at grid spacing 1. Tokens are taken as four characters each; no tokenizer was at hand, and
number-heavy text can run denser, so input costs could be up to a third higher. The pilot's metadata replaces all of
these guesses with measurements before any confirmatory run.

| Phase | Size | Model calls | Input tokens (millions) |
|---|---|---|---|
| Reliability screen | 240 prompts | 240 | 0.2 |
| Planning pilot | 50 runs (10 per cell) | 78,799 | 44.4 |
| Reversed-menu diagnostic | 150 calls | 150 | 0.1 |
| Finer-grid diagnostic | 30 runs | 27,812 | 42.7 |
| Confirmatory, sizes at ZI-C's spread | LS-B 60, LT-B 70, LL-B 60, LS-A 60, LS-U 113 | 578,930 | 342.0 |
| Confirmatory, sizes at twice that spread | LS-B 120, LT-B 280, LL-B 60, LS-A 120, LS-U 113 | 1,235,393 | 668.4 |
| Extensions (optional, 60 runs each) | capped symmetric, capped lopsided, symmetric at temperature 0, lopsided Tier A | 175,744 | 94.6 |

Core total for one model (screen, pilot, diagnostics and confirmatory runs): 685,932 calls and 429.3 million input tokens at ZI-C's spread; 1,342,395 calls and 755.7 million at twice it; 2,186,002 calls and 1,231.9 million if every confirmatory run at the larger sizes used all 3,000 opportunities. LS-U's size is its attainment size at a 2% loss rate (113).

## C2. What that costs

Prices per million tokens from OpenRouter on 2026-09-29. The three small open-weights models answer with an
index and are capped at 8 output tokens, as in Jim's battery. Reasoning models also bill hidden reasoning tokens:
Jim's canary of 20 September measured 256 and 640 for gpt-5-nano (run with a limit of 2,000) and 192 and 384 for
gpt-5-mini. For the newer frontier models the table assumes 5 output tokens (reasoning off or minimal) and 1,005
(1,000 reasoning tokens), a range the pilot replaces with a measurement. The decisions-only model bills input only;
it is priced with the prompt sent once and, in brackets, twice (Jim's Python backend repeats it). Batch prices do
not apply: each call depends on the market state the previous call produced.

| Model | $ per million input / output | Output tokens per call | Core, ZI-C's spread | Core, twice that | Core, every run at 3,000 calls |
|---|---|---|---|---|---|
| mistral-nemo | 0.019 / 0.030 | at most 8 | $8 | $15 | $24 |
| llama-3.1-8b | 0.050 / 0.080 | at most 8 | $22 | $39 | $63 |
| qwen-2.5-7b | 0.100 / 0.200 | at most 8 | $44 | $78 | $127 |
| gpt-5-nano | 0.050 / 0.400 | 261 to 645 | $93 to $198 | $178 to $384 | $290 to $626 |
| jev-1.13 | 0.042 / 0.000 | none billed | $18 ($36) | $32 ($63) | $52 ($103) |
| gpt-6-luna | 0.100 / 0.500 | 5 to 1,005 | $45 to $388 | $79 to $750 | $129 to $1,222 |
| gpt-5-mini | 0.250 / 2.000 | 5 to 1,005 | $114 to $1,486 | $202 to $2,887 | $330 to $4,702 |
| deepseek-v4.1-flash | 0.300 / 1.200 | 5 to 1,005 | $133 to $956 | $235 to $1,846 | $383 to $3,006 |
| gemini-3.8-flash | 0.750 / 3.750 | 5 to 1,005 | $335 to $2,907 | $592 to $5,626 | $965 to $9,162 |
| claude-haiku-4.5 | 1.000 / 5.000 | 5 to 1,005 | $446 to $3,876 | $789 to $7,501 | $1,287 to $12,217 |

## C3. A roster that fits

Part A asks for at least one small open-weights model, one small closed model, one inexpensive frontier model, and
the decisions-only model as its own condition. Jim's battery already runs five models that cover all but the
frontier slot (mistral-nemo, llama-3.1-8b, qwen-2.5-7b, gpt-5-nano, jev-1.13); at the high token assumptions the five together cost about $309 at ZI-C's spread and $579 at twice it. The frontier slot decides the budget. Against the Acton grant of
$10,000:

| Frontier model added to Jim's five | Total, ZI-C's spread | Total, twice that | Left of $10,000 at twice that |
|---|---|---|---|
| gpt-6-luna, reasoning off or minimal | $353 | $658 | $9,342 |
| gpt-6-luna, 1,000 reasoning tokens | $696 | $1,329 | $8,671 |
| gpt-5-mini, reasoning off or minimal | $423 | $781 | $9,219 |
| gpt-5-mini, 1,000 reasoning tokens | $1,795 | $3,466 | $6,534 |
| deepseek-v4.1-flash, reasoning off or minimal | $442 | $813 | $9,187 |
| deepseek-v4.1-flash, 1,000 reasoning tokens | $1,265 | $2,424 | $7,576 |
| gemini-3.8-flash, reasoning off or minimal | $644 | $1,171 | $8,829 |
| gemini-3.8-flash, 1,000 reasoning tokens | $3,216 | $6,205 | $3,795 |
| claude-haiku-4.5, reasoning off or minimal | $755 | $1,368 | $8,632 |
| claude-haiku-4.5, 1,000 reasoning tokens | $4,185 | $8,080 | $1,920 |

The optional extensions add about 175,744 calls and 94.6 million input tokens per model: at most about $50 for each of Jim's five, and $99 to $978 for the dearest frontier candidate (claude-haiku-4.5).

**Recommendation (Kevin's decision):** Jim's five plus one frontier model that Jim has already measured,
claude-haiku-4.5 with reasoning off or gpt-5-mini at minimal reasoning effort; either fits with more than a third
of the grant in reserve. A second frontier model, or the extensions, come out of the reserve only after the first
model's pilot has measured its real token use.

## C4. The cap

Part A (A6) sizes each cell by the planner, at least 60 runs and at most the cap set here. Proposed rule, for Kevin
and Jim to fix before the first pilot:

1. Each model has a dollar allocation, recorded in the plan file before its first confirmatory run. The reserve is
   never allocated in advance.
2. At the plan freeze, the pilot's measured cost per run in each cell prices the planned sizes. If they exceed the
   allocation, every cell's size is limited to the largest value n on the planner's grid (60 to 400) at which the
   limited sizes fit; cells planned below n keep their size.
3. If even 60 runs per cell do not fit, the model is dropped before any confirmatory run and reported.
4. A contrast whose cell was cut is reported as run below its planned size, and may end unresolved (A6, item 4).

Proposed allocations, each the model's core cost at twice ZI-C's spread under the high token assumption plus half
again, rounded up to $50: mistral-nemo $50, llama-3.1-8b $100, qwen-2.5-7b $150, gpt-5-nano $600, jev-1.13 $100, together $1,000. With the reserve at a third of the grant ($3,334), $5,666 remains for the frontier model, whose allocation is set after its pilot from the measured cost.

---

# Part D. Time

## D1. Machine time

Within a run the calls are sequential, because each decision changes the book the next one sees; runs are
independent and can proceed in parallel. With a per-call latency L and C runs in parallel, a model's core cells
take about calls × L / C. Latencies are Jim's measurements of 21 September.

| Latency group | Sizes | 10 runs in parallel | 50 runs in parallel |
|---|---|---|---|
| Jim's three open-weights models (measured 0.5 to 2 s) | ZI-C's spread | 10 to 38 hours | 2 to 8 hours |
| Jim's three open-weights models (measured 0.5 to 2 s) | twice that | 19 to 75 hours | 4 to 15 hours |
| gpt-5-nano, gpt-5-mini, claude-haiku-4.5, gpt-5.6-luna (measured 3 to 6 s) | ZI-C's spread | 57 to 114 hours | 11 to 23 hours |
| gpt-5-nano, gpt-5-mini, claude-haiku-4.5, gpt-5.6-luna (measured 3 to 6 s) | twice that | 112 to 224 hours | 22 to 45 hours |
| qwen3.8-flash, the slowest reasoning model Jim measured (18 s) | ZI-C's spread | 343 hours | 69 hours |
| qwen3.8-flash, the slowest reasoning model Jim measured (18 s) | twice that | 671 hours | 134 hours |

The decisions-only model's latency has not been measured.

How many runs go in parallel is set by the provider account's rate limits, Jim's setting. Different models can run
at the same time.

## D2. Calendar

| Step | Who | Duration |
|---|---|---|
| Round-4 red team, dispositions, Part A frozen | Kevin, Claude | about a day after the round-4 reviews |
| Kevin's four decisions; the roster, allocations and reserve | Kevin, with Jim | Kevin's call |
| Approval of Parts A to D | Jim, John | theirs |
| Model backends, metadata channel, decisions-only prompt passing | Jim | Jim's estimate |
| Analysis hash recorded; final comparator block | Claude | under a day |
| Screen, pilot and plan, per model | Kevin, Claude | hours of machine time (D1) |
| Confirmatory runs and diagnostics, per model | Kevin, Claude | D1 |
| Replays and analysis | Claude | under a day |
| Paper | John | John's estimate |

Machine time is D1's. The other durations belong to the people named, who set them.
