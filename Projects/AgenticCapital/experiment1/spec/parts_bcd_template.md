# Experiment 1 specification, Parts B to D: Procedure, cost and time

**Zero-intelligence traders versus LLM traders, before replication**

*Draft v0.6, {{DATE}}. Companion to Part A (content), draft v2.7. Written by Claude with Kevin Vallier (simulation),
for James Caton (harness) and John Schuler (drafting). Every figure below is computed by `spec/build_parts_bcd.py`
from the control runs, the planning results, prompts rendered on recorded market states, and the public OpenRouter
price list fetched on {{PRICE_DATE}}; none is typed by hand. Latencies and reasoning-token counts are Jim's
measurements, cited where used. Prices change: they are checked again before any purchase.*

**Decisions marked for Kevin and Jim:** the model roster and each model's reasoning setting (C2, C3); each model's
allocation, pricing rule and the reserve (C4); the decisions-only model's instruction sentence (B1, item 2); how many
runs go in parallel (D1).

---

# Part B. Procedure

The order below is the protocol. Each gate must pass before the next step starts; a failed gate stops the study
until it is fixed and recorded.

## B1. Before any study call

A study call is any call of the screen, the pilot, the plan's runs, the diagnostics or the extensions. Jim's
integration preflight made a few paid calls with inexpensive models (about $0.0002 in all); none was a study call.

1. **Part A frozen.** The last red-team round's dispositions applied; Kevin's five decisions made (29 September: the efficiency
   margin, the price-equivalence margin, the discipline tolerance, the family of eight contrasts, and the protection
   sought against unseen failure mixtures, all as the reviewers recommended); Jim and John approve Parts A to D.
2. **Harness pieces from Jim** (Part A, A12): items 1 to 6 delivered on 29 September in `harness-a12-v1`: a backend
   for each model behind the harness's `CapabilityManager`, built from the frozen profile and checked against it and
   a frozen endpoint snapshot before any call; the call's metadata on its result (tokens, cost, the served provider
   and the model version, and for the decisions-only model its returned distribution and choice); the provider
   pinned with fallbacks off for the chat models (the decisions API has no provider routing, so the decisions-only
   model's replies must each report their provider and model: Part A, A5); no temperature sent to a model that
   accepts none; the decisions-only model (Jev-1.13) given our whole prompt as its state, one fixed instruction
   sentence and our options as criteria (the battery's
   node backend, which cut the state at 4,000 characters, is not used: {{OVER_U}} of the unconstrained cell's
   prompts and, at grid spacing 1, {{OVER_FG}} are longer); the registry's prompt-regime rows. Still open: the
   instruction sentence, to be agreed with Jim (proposed, and fixed in the configuration: "Choose the option that
   maximizes your own earnings this period, given the rules above."); a frozen endpoint snapshot for each chosen
   model's pinned provider (the tag holds llama-3.1-8b's and Jev-1.13's only); and item 7, adopting the simulation's
   period-driver fixes into the harness, which is Jim's decision and would need another re-pin.
3. **Model profiles frozen** for each model: provider, slug, provider-reported version where one exists,
   temperature where the model accepts one (1.0 in the core cells), maximum output tokens, and reasoning
   settings. By the price list, {{NO_TEMP}} accept no temperature, and the decisions-only model takes no sampling
   settings at all. For these the profile records that the provider fixes the sampling, and the temperature-0
   extension is not run. OpenRouter can serve an open-weights model from any of several upstream providers unless
   the request pins one; the profile pins one, with fallbacks off, and the harness refuses a profile whose pinned
   endpoint has no frozen snapshot or does not accept a setting the profile gives. The profile may carry only the
   declared keys (provider, slug, temperature, maximum tokens, and where they apply the reasoning setting and the
   instruction sentence).
4. **Harness and simulation frozen, then the analysis.** Jim's integration (item 2) came first and was tested with
   real calls in a bounded preflight; the simulation is now pinned to `harness-a12-v1` (v11), and its development
   control runs were rerun under the new pin, and again for v10 and v11, every cell mean unchanged. A new snapshot or item 7 would be a new
   harness commit and another re-pin, made before any screen. Then `analysis/freeze_analysis.py` records the
   analysis identity (`analysis/analysis.py`, `analysis/analyze.py`, `config/analysis_v6.json`, the experiment
   configuration `config/experiment1_v11.json`, which the analysis reads, and `sim/service.py`, the service-identity
   rule it shares with the coordinator); nothing in them changes afterwards.
5. **One frozen execution configuration per model**: the profile (with the pinned provider and the reasoning
   setting), the call ceiling, the dollar allocation (finite and positive: production work refuses to start
   without one) with its pricing recipe, the number of parallel runs, and the execution identity the production
   screen records (the frozen profile, the backend's effective settings, the snapshot's content hash, the expected
   service, the pricing recipe derived from the snapshot, and the simulation identity), which every later production
   entry point checks under the directory lock before it starts; the frozen plan (B2, item 3) adds the
   exact seeds and the per-run call cap. Changes after that need a recorded reason.
6. **Final comparator block** generated after the analysis hash is recorded (`analysis/freeze_analysis.py` writes
   the freeze marker): `sim/run_controls.py --final` runs every control cell of A6, 1,000 runs each, seeds 300001 to
   301000 (44,000 runs; no model calls, no cost), into `results/final/`. It refuses to run without the marker, with
   analysis code that differs from the frozen code, or without a verified harness checkout, and never overwrites.

## B2. For each model, in this order

1. **Reliability screen** (`llm_runner.run_screen_for_model`, `sim/screen.py`): 240 prompts, seed 20261002. Pass:
   at most 6 unusable replies. The production screen builds its own client from the frozen profile, makes its checks
   under the directory lock, and binds its result to the model, the cohort, the simulation identity, the prompt panel
   and its record's hash; the result is recomputed from the record whenever it is used, and only that model, in that
   cohort, may then enter the pilot. Infrastructure failures are retried and do not count; if they persist, the screen
   stops with its durable record, and a restart asks only the prompts without a reply (A8). A model that fails is
   excluded and reported; nothing else is run on it: the pilot refuses to start without a passed screen.
2. **Planning pilot** (`llm_runner.run_pilot`): 10 runs in each of the five core cells (LS-B, LT-B, LL-B, LS-A, LS-U), on the pilot seeds
   (B4). Used only for planning and for the reversed-menu diagnostic's states; never in a confirmatory test.
3. **Plan frozen** (`planner.plan_model`, Part A, A6 item 3): the pilot validated; each cell's confirmatory size
   from the pilot's spreads, trading shares and loss rates (at least 60 runs; C6 by attainment), rechecked at the
   analysis settings; the cap rule (C4) limiting the sizes to the model's allocation at the pilot's measured cost per
   run. The plan lists every cell's exact seeds, the allocation, and the identities of the analysis code, planner,
   planning engine, development controls and pilot runs, the cohort the pilot came from and the screen record and
   execution identity it was made under; it is hashed, published atomically and never overwritten. The pilot must be
   of one cohort and one service identity, the expected one. `llm_runner.approve_plan` records its hash as the
   model's approved plan, under the directory lock, only if the plan names the current cohort, simulation identity,
   screen record and execution identity and every pilot run it cites is this cohort's published pilot run; the approval records the screen's record and the execution identity it was granted under. A margin is
   never widened to fit the budget.
4. **Confirmatory runs** (`llm_runner.run_confirmatory`, which refuses to start, under the directory lock, without
   a passed screen and the approved plan of the current cohort with the same screen record and execution identity,
   verified on loading, whose simulation identity must be the current one, and takes its seeds and per-run cap only
   from it) are started in a fixed
   interleaved order (run 1 of each cell, then run 2 of each, and so on), so that drift in the provider's model over
   the days of running reaches every cell alike. The coordinator runs them on its worker threads: the next run in
   that order starts when a worker is free. Each run writes its journal and resumes from it after any stop, keeping
   its recorded call cap; its result is published only from the reconciled journal, after a replay from disk.
5. **A defect found after collection has begun.** A run with an execution violation is published as invalid and
   stops the work. The code is corrected, which changes the simulation identity; since the analysis pools only runs
   and comparators of the plan's simulation identity, the invalid run is set aside with its record, the final
   comparator block is regenerated under the corrected code, and the correction starts a new cohort
   (`Coordinator.new_cohort`, with its reason): the earlier records are kept apart, the screen, the plan and the
   execution identity are withdrawn, and the model is screened, piloted and planned again under the corrected
   identity. Nothing made under the old identity is pooled with the new.
6. **Diagnostics**, mandatory and reserved in the budget before the confirmatory runs are sized, each through its
   protected entry point under the same checks as the pilot: the reversed-menu check on 50 LS-B pilot states
   (`llm_runner.run_reversed_menu_for_model`: 150 calls, the states from this cohort's published LS-B pilot journals,
   the client built from the frozen profile, a cohort-specific durable record; a stop resumes), and the finer-grid
   lopsided cell at spacing 1 (`llm_runner.run_finer_grid`: 30 runs, cell LL-B-g1, seeds 600001 to 600030).
7. **Extensions** (`llm_runner.run_extensions`), only if the model's allocation allows after the core cells: the
   capped symmetric and lopsided cells (Tier B), the symmetric cell at temperature 0 (models that accept a
   temperature; the same model directory and budget, under its own recorded execution identity), and the lopsided
   cell under Tier A; 60 runs each on their declared seeds (B4); all descriptive.

## B3. Checks, analysis and release

1. **Every LLM run is replayed** from its recorded replies before analysis (every event compared, every prompt hash
   matched); any mismatch is an execution defect.
2. **Provider drift.** The upstream provider and the model version are recorded on every call and checked by the
   one service-identity rule (`sim/service.py`) at every receipt and, rebuilt from every record, whenever the model's
   directory is opened: each field on its own (a value counts only as a non-empty string) against the first ones
   reported in the cohort and, from the production screen on, against the expected service of the execution identity
   (the provider named for the pinned endpoint in its snapshot, and the model slug, exactly or with a dated suffix). For the chat models a
   receipt that does not report a value neither fixes nor changes the recorded one and is counted (OpenRouter omits
   the served provider on some replies; the provider is pinned with fallbacks off, so a missing report cannot hide a
   switch); the decisions-only model must report both. A reported change, or a missing identity from the
   decisions-only model, halts the model's directory at that receipt (kept in the record); every later start, skip,
   resume or saved reply is refused until a resolution with its reason is recorded. The resolution starts a new
   cohort (refused while work is in flight): the screen, the approved plan and the execution identity are withdrawn,
   the earlier records are kept apart (and stay in the ledger), every handle opened in the earlier cohort is refused,
   and no run spans two cohorts. The runs
   before the change are the planned cohort (a cell left incomplete is not analysed confirmatorily); the runs after
   it are a new cohort, descriptive unless a new prospective plan governs it. The plan is never shrunk after the
   fact to whichever runs remain.
3. **Analysis** (`analysis/analyze.py`, through its production entry point `analyze_directory`, which loads the
   model directory's approved plan of its current cohort and the expected service of its execution identity): it
   checks the plan, every run (identity, execution, replay, measures, seeds, the service-identity rule with identity
   evidence and the expected service, one cohort, the pilot the plan cites), the diagnostic and extension runs
   against their own cells and seeds (reported beside the family, never in it), and the comparator block, and refuses
   to run otherwise; then it reports the eight contrasts, the cell
   labels with their collapse sensitivity, the institution interaction, each cell's lower tail, the pilot runs
   excluded, and any planned cell not completed (reported descriptively, never analysed confirmatorily).
4. **Release**: the spec, the plan file, every journal, the run records, the control runs, the analysis output,
   and the code and configuration hashes. Every screened model is reported, whatever the result.

## B4. Seeds

| Use | Seeds |
|---|---|
| Control development and calibration (used) | 100001 to 101000 |
| ZIP tuning (used) | 5001 to 5200 |
| Final comparator block | 300001 to 301000 |
| Planning pilot, cell k (k = 0 to 4 for LS-B, LT-B, LL-B, LS-A, LS-U) | 400001 + 1000k to 400010 + 1000k |
| Confirmatory runs, cell k | 500001 + 10000k onward, in order; the plan lists them exactly |
| Finer-grid diagnostic (LL-B-g1) | 600001 to 600030 |
| Extensions: capped symmetric, capped lopsided, temperature 0, lopsided Tier A | 610001, 620001, 630001 and 640001 onward, 60 each |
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
takes the constrained random traders' (ZI-C's) decisions per run as the central guess: {{DEC_SYM}} symmetric,
{{DEC_ST}} steep, {{DEC_LOP}} lopsided. The unconstrained cell is priced at the symmetric figure, the costlier
case, since unconstrained random traders trade out after about {{DEC_ZIU}}. Prompt sizes are measured on every
decision of one recorded control run per cell: {{TOK_B}} tokens for a typical Tier B prompt, {{TOK_A}} for Tier A, {{TOK_U}}
unconstrained, {{TOK_FG}} at grid spacing 1. Tokens are taken as four characters each; no tokenizer was at hand, and
number-heavy text can run denser, so input costs could be up to a third higher. Infrastructure retries and
attempts of unknown outcome also cost calls: the tables add a {{RETRY_PCT}} allowance for them, a declared guess
that the pilot's call accounting replaces. The pilot's metadata replaces all of these guesses with measurements
before any confirmatory run.

{{VOLUME_TABLE}}

## C2. What that costs

Prices per million tokens from OpenRouter on {{PRICE_DATE}}. The three small open-weights models answer with an
index and are capped at 8 output tokens, as in Jim's battery. Reasoning models also bill hidden reasoning tokens as
output. The catalog's own reasoning entries decide what the low end can be: {{REASONING}} Jim's canary of
20 September measured 256 and 640 reasoning tokens for gpt-5-nano (at a limit of 2,000) and 192 and 384 for
gpt-5-mini, and his battery backend records a measured usage of about 169 output tokens for gpt-5-nano on his own
shorter prompt, so gpt-5-nano is priced at 169 to 645 billed output tokens and gpt-5-mini at 197 to 389. For a frontier model whose
reasoning can be switched off the low end is 5 output tokens; where reasoning is mandatory there is no such setting,
and only the 1,005-token scenario (1,000 reasoning tokens) is priced. These are scenarios, not forecasts; the pilot
measures each model's real usage. The decisions-only model bills input only, and its request carries the prompt as
state, the options again as criteria and one fixed instruction sentence: it is priced at two copies of the prompt,
an upper bound. Batch prices do not apply: each call depends on the
market state the previous call produced.

{{COST_TABLE}}

## C3. A roster that fits

Part A asks for at least one small open-weights model, one small closed model, one inexpensive frontier model, and
the decisions-only model as its own condition. Jim's battery already runs five models that cover all but the
frontier slot ({{JIM_FIVE}}); {{JIM_ROSTER}}. The frontier slot decides the budget. Against the Acton grant of
$10,000:

{{ROSTER_TABLE}}

{{EXT_NOTE}}

**Recommendation (Kevin's decision):** Jim's five plus one frontier model whose reasoning can be switched off,
chosen only after a bounded preflight has measured its effective setting, serialized input, token use, latency and
rate limit: claude-haiku-4.5 with reasoning off is the candidate Jim has already measured. gpt-5-mini cannot switch
reasoning off; at its measured usage it also fits. The 5-token scenario is not an affordability guarantee, and the
high-reasoning Gemini and Haiku rows show why: at the protocol ceiling they exceed the grant. A second frontier
model, or the extensions, come out of the reserve only after the first model's pilot has measured its real use.

## C4. The cap and the spending control

Part A (A6) sizes each cell by the planner, at least 60 runs and at most the cap set here. The rule, for Kevin and
Jim to fix before the first pilot:

1. **Each model has a dollar allocation for its whole campaign** (screen, pilot, diagnostics, confirmatory runs and
   any extensions), with its pricing rule, recorded in the model's directory state before the screen. The reserve
   is never allocated in advance. The coordinator enforces the allocation as a spending control, not only a call
   count: before every request it reserves a conservative cost (the request's UTF-8 bytes, times the copies the
   backend sends, plus an overhead, as input tokens, and the profile's maximum output tokens) and refuses the
   request if the spending already recorded, the reservations in flight and this one would exceed the allocation;
   each receipt settles its reservation at the provider's reported cost or tokens, and a request without a
   receipt keeps its reservation. A token-based settlement needs every priced component reported; an unreported
   component keeps the reservation. An invalid accounting value (a cost that is negative or not finite, a token count
   that is not a whole number) keeps the reservation and halts the directory, as does a settled cost above its reservation. Every receipt records the
   source of its settled cost (reported, tokens, reservation, denied, invalid), and the ledger reports estimated
   dollars apart from reported ones; the spending control counts all of them, and the ledger is recomputed from the
   receipts whenever the directory is opened. For a production model the pricing recipe is derived from the pinned
   endpoint's frozen snapshot and the profile (the snapshot must state both prices, each finite and nonnegative); a
   recipe's rates must be finite and nonnegative and its limits whole numbers, and a change of recipe is a new
   revision with its reason: every priced request records the revision in force, and its receipt is settled, and
   recomputed, under that revision only. Each raw response is read before the backend parses it, so an invalid usage
   field the backend would drop silently halts the directory instead of settling at a fallback. Production work
   refuses to start without a finite, positive allocation. Screen and diagnostic calls count against the call
   ceiling, one attempt at a time. The ledger covers every call record in the directory: market journals, the screen
   and the diagnostic, and runs set aside. A separate call ceiling, if set, limits attempts, with each admitted
   run's remaining cap reserved atomically. Changes need a recorded reason.
2. **At the plan freeze** the confirmatory budget is the allocation less what the model has already spent and less
   the reserve for the mandatory diagnostics (B2, item 6), and the pilot's measured cost per run in each cell prices
   the planned sizes. If they exceed that budget, every cell's size is limited to the largest value n on the
   planner's grid (60 to 400) at which the limited sizes fit; cells planned below n keep their size.
3. If even 60 runs per cell do not fit, the model is dropped before any confirmatory run and reported.
4. A contrast whose cell was cut is run at the cut size, which is what the frozen plan lists, and may end
   unresolved. A planned cell left incomplete at the end is not analysed confirmatorily (Part A, A6 item 5); the
   reserve may complete planned runs, never add runs.

Proposed allocations, each the model's core cost at twice ZI-C's spread under the high token assumption plus half
again, rounded up to $50: {{ALLOC}}.

---

# Part D. Time

## D1. Machine time

Within a run the calls are sequential, because each decision changes the book the next one sees; runs are
independent and proceed in parallel on the coordinator's worker threads. With a per-call latency L and C runs in
parallel, a model's core cells take about calls × L / C: an idealized throughput figure, before phase barriers,
long-tail latency, rate limits, retries and durable-write overhead, which the pilot measures end to end. The rows are
per model: models on independent capacity can run at the same time. Latencies are Jim's measurements of
21 September for the models he measured (gpt-5.6-luna and qwen3.8-flash are his measured models, not the candidates
gpt-6-luna and gemini-3.8-flash of C2); the candidates' latencies, and the decisions-only model's, are measured in
the preflight and the pilot.

{{TIME_TABLE}}

How many runs go in parallel is set by the provider account's rate limits, Jim's setting. Different models can run
at the same time.

## D2. Calendar

{{CALENDAR_TABLE}}

Machine time is D1's. The other durations belong to the people named, who set them.
