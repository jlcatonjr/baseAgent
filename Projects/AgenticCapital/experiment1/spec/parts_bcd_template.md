# Experiment 1 specification, Parts B to D: Procedure, cost and time

**Zero-intelligence traders versus LLM traders, before replication**

*Draft v0.14, {{DATE}}. Companion to Part A (content), draft v3.5. Written by Claude with Kevin Vallier (simulation),
for James Caton (harness) and John Schuler (drafting). Every figure below is computed by `spec/build_parts_bcd.py`
from the control runs, the planning results, prompts rendered on recorded market states, and the prices of each
model's pinned endpoint in the harness's frozen snapshots at `harness-a12-v5` (copied to
`results/pricing/snapshots_20261006/`, each file's hash checked against the re-pin manifest; the snapshots of
5 October and 30 September, for the earlier endpoints and roster, stay in `results/pricing/snapshots_20261005/` and
`results/pricing/snapshots_20260930/`); none is typed by hand. Latencies are Jim's measurements, cited where used.
Prices change: they are checked again before any purchase.*

**Settled** (Part A, the decisions of 30 September to 8 October), each by Kevin and Jim: the roster of 6 October (C3);
the uniform model parameters, with the absent-sampler rule and gemini-2.5-flash-lite's two recorded deviations; the temperature-zero robustness cells, the screen at both
temperatures and the rules for a failed temperature-zero screen (B2); the decisions-only model's instruction sentence;
the allocations, by the rule of C4, and the reserve (adopted by Jim on 30 September), with the reserve for the
temperature-zero cells at a margin of 1.25 (B2); llama-3.3-70b's endpoint after its screens, with its fallback (B2,
item 1; C4). How many runs go in parallel (D1) is Jim's setting: since 7 October, 4 per model and 2 for
llama-3.3-70b.

---

# Part B. Procedure

The order below is the protocol. Each gate must pass before the next step starts; a failed gate stops the study
until it is fixed and recorded.

## B1. Before any study call

A study call is any call of the screen, the pilot, the plan's runs, the diagnostics, the temperature-zero cells or
the extensions. Jim's integration preflight of 29 September (about $0.0002), his conformance preflight of 30 September
($0.0042), the check of haiku's temperature-zero variant ($0.0030) and gemma-3-27b's preflight ($0.0002) made a few
paid calls; none was a study call. The screens of 2 October at `harness-a12-v2` were study calls (Part A, A8); they are
void at the re-pin of 5 October, and every roster model is screened again. The exploratory screens of 14 other models and two
diagnostic calls to gemma-3-27b the same day were made outside the harness ($0.86 in all, with the screens), and Jim's
conformance probe of 2 October ($0.0012) and live preflight of 4 October ($0.005) checked the v13 roster's settings;
none of these was a study call. The check screens of 5 October at `harness-a12-v3` (five models, $0.14; Part A, A0)
were study calls; they are void at the re-pin to `harness-a12-v4`. The screens of 6 October at `harness-a12-v4` (the
record for that pin; Part A, A0 and item 21) were study calls: qwen3-30b-a3b failed at temperature 1 and left the
roster, and the others passed. They are void at the re-pin to `harness-a12-v5`. Every roster model was screened
again there the same day, at both temperatures, and passed (the record for the current pin; Part A, A0 and item 23;
{{SCREENS_V5_COST}}): these are the only study calls in force.

1. **Part A frozen.** The dispositions of red-team rounds 1 to 7 applied (round 8 is held: Part A, A13); Kevin's
   five decisions made (29 September: the efficiency margin, the price-equivalence margin, the discipline tolerance,
   the family of eight contrasts, and the protection sought against unseen failure mixtures, all as the reviewers
   recommended); the decisions of 30 September to 8 October made; Jim approves Parts A to D (he approved v2.9 and
   v0.8 on 1 October, with corrections made in v3.0 and v0.9, and his approval carried over to them on 2 October).
   John's approval was required before any study call until 2 October, when Kevin moved it to before the pilot (B2,
   item 2), because the screens cost a few dollars, test only whether replies are usable on a fixed panel, and are
   rerun if John's review changes anything they depend on. On 8 October Kevin moved it again (Part A, item 23): the
   pilot goes ahead alongside John's review and no longer waits for his approval, because it is used only for
   planning, never enters a confirmatory test, and is rerun if his review changes anything it depends on.
2. **Harness pieces from Jim** (Part A, A12): items 1 to 6 delivered on 29 September in `harness-a12-v1`: a backend
   for each model behind the harness's `CapabilityManager`, built from the frozen profile and checked against it and
   a frozen endpoint snapshot before any call; the call's metadata on its result (tokens, cost, the served provider
   and the model version, and for the decisions-only model its returned distribution and choice); the provider
   pinned with fallbacks off for the chat models (the decisions API has no provider routing, so the decisions-only
   model's replies must each report their provider and model: Part A, A5); no temperature sent to a model that
   accepts none; the decisions-only model (Jev-1.13) given our whole prompt as its state, one fixed instruction
   sentence and our options as criteria (the battery's
   node backend, which cut the state at 4,000 characters, is not used: {{OVER_U}} of the unconstrained cell's
   prompts and, at grid spacing 1, {{OVER_FG}} are longer); the registry's prompt-regime rows. Settled on 30
   September: the instruction sentence ("Choose the option that maximizes your own earnings this period, given the
   rules above.", fixed in the configuration and adopted by Jim), and item 7, deferred (Experiment 1 keeps the
   simulation's own period driver). Delivered on the harness's main branch on 30 September, for its next tag
   `harness-a12-v2`: a frozen endpoint snapshot for every model in the roster, the four backend findings of rounds 6
   and 7 fixed at the source, the sealed backends with their parameter fingerprints, the uniformity manifest, and the
   later hardening (Part A, A12). For the roster of 2 October, `harness-a12-v3` (tagged 5 October) adds the new
   models' snapshots, the reasoning check with its halt, the int31 seed rule and the screen failure labels (Part A,
   A12); `harness-a12-v4`, tagged the same day, extends R28 to the audio, image and audio-cache prices a text-only
   request cannot trigger, which gemini-2.5-flash-lite's endpoint charges, and builds every roster and reserve model's
   pricing recipe in the preflight, offline (Part A, A5 and A12). `harness-a12-v5` (6 October) moves gemma-3-27b to
   Parasail's fp8 endpoint and llama-3.3-70b to AkashML's fp8 endpoint, away from DeepInfra, and marks qwen3-30b-a3b
   excluded (Part A, item 22 and A12).
3. **Model profiles frozen** for each model, to the uniform standard of Part A (A5): the pinned provider and slug,
   the provider-reported version where one exists, temperature 1.0 (0 in the temperature-zero cells), `top_p` 1,
   frequency and presence penalties 0, `top_k` and `min_p` off, at most 8 output tokens, no reasoning, and the
   per-call seed rule (`call-identity-v1-int31` for every chat model), under the absent-sampler rule and with
   gemini-2.5-flash-lite's two recorded deviations; for gemma-3-27b at Parasail, OpenRouter does not forward `min_p`,
   so it takes vLLM's documented default 0, a provider-fixed value equal to the standard (Part A, A5); the
   decisions-only model takes no sampling settings at all. A value the provider fixes must be known and equal the standard; the harness's uniformity manifest records
   each one with its source. OpenRouter can serve an open-weights model from any of several upstream providers unless
   the request pins one; the profile pins one, with fallbacks off, at the stated fp8 precision for the open-weights
   models, and the harness refuses a profile whose pinned endpoint has no frozen snapshot or does not accept a
   setting the profile gives. The profile may carry only the declared keys; the new keys (`top_p`, the penalties,
   `top_k`, `min_p`, the seed rule) entered the configuration at the re-pin of 2 October (item 4). Each model of the
   v13 roster and the reserve passed Jim's live preflight of 4 October at both temperatures, and at `harness-a12-v4`
   each one's pricing recipe builds at both temperatures in the preflight's offline check. At `harness-a12-v5` the two
   moved models passed Jim's capped live probe (4 of 4 calls each, with reasoning tokens 0).
4. **Harness and simulation frozen, then the analysis.** Jim's integration (item 2) came first and was tested with
   real calls in bounded preflights. The development control runs were rerun for every change of the simulation's
   identity (v9 to v15, and the production move), every cell mean unchanged. The harness took over the production
   layer on 30 September and converged it on 1 October (Part A, A12). On 2 October it tagged `harness-a12-v2`
   (`c748d41`), with gemma-3-27b's snapshot, and the experiment re-pinned to it once: the configuration became v12
   (the new profile keys, the temperature-zero robustness cells and their seeds, the screen at both temperatures),
   read by the simulation, the analysis and the planner alike, and the control runs were rerun; the robustness labels
   and the decisions-only model's argmax check are in the analysis (v3.0; v3.1 makes the check fail closed and adds
   C5's nested robustness rule). On 5 October Jim tagged `harness-a12-v3` (`8778721`) for the roster of 2 October,
   and the experiment re-pinned to it: configuration v13, the control runs rerun with every cell mean unchanged, and
   the freeze of 2 October archived with its reason. The same day Jim tagged `harness-a12-v4` (`f3e034f`) for
   gemini-2.5-flash-lite's pricing (Part A, item 20), and the experiment re-pinned again: configuration v14, the control
   runs rerun with every cell mean unchanged, and the freeze of the v13 re-pin archived with its reason. On 6 October
   Jim tagged `harness-a12-v5` (`281a8de`) for the open-weights models' new endpoints (Part A, item 22), and the
   experiment re-pinned to it: configuration v15, the control runs rerun with every cell mean unchanged, and the
   freeze of the v14 re-pin archived with its reason. Then `analysis/freeze_analysis.py` recorded the analysis identity (`analysis/analysis.py`, `analysis/analyze.py`, the
   analysis configuration, the experiment configuration, which the analysis reads, and the service-identity rule it
   shares with the production layer, `service.py` in the production package); nothing in them changes afterwards.
5. **One frozen execution configuration per model**: the profile (with the pinned provider and the reasoning
   setting), the call ceiling, the dollar allocation (finite and positive: production work refuses to start
   without one) with its pricing recipe, the number of parallel runs, and the execution identity the production
   screen records (the frozen profile, the backend's effective settings, the snapshot's content hash, the expected
   service, the pricing recipe derived from the snapshot, and the simulation identity), which every later production
   entry point checks under the directory lock before it starts; the frozen plan (B2, item 3) adds the
   exact seeds and the per-run call cap. Changes after that need a recorded reason.
6. **Final comparator block** generated after the analysis hash is recorded (`analysis/freeze_analysis.py` writes
   the freeze marker): `sim/run_controls.py --final` runs every control cell of A6, 1,000 runs each, seeds 300001 to
   301000 (44,000 runs; no model calls, no cost), into `results/final/` (generated on 2 October, and again on 5 and 6 October
   under the analysis frozen at each re-pin). It refuses to run
   without the marker, with analysis code that differs from the frozen code, or without a verified harness checkout,
   and never overwrites.

## B2. For each model, in this order

1. **Reliability screen** (`llm_runner.run_screen_for_model`, `sim/screen.py`): 240 prompts, seed 20261002. Pass:
   at most 6 unusable replies. The production screen builds its own client from the frozen profile, makes its checks
   under the directory lock, and binds its result to the model, the cohort, the simulation identity, the prompt panel
   and its record's hash; the result is recomputed from the record whenever it is used, and only that model, in that
   cohort, may then enter the pilot. Infrastructure failures are retried and do not count; if they persist, the screen
   stops with its durable record, and a restart asks only the prompts without a reply (A8). A model that fails is
   excluded and reported; nothing else is run on it: the pilot refuses to start without a passed screen. At a re-pin
   every roster model is screened again; a model that has left the roster is not (Part A, item 21). Two rules of
   6 October (Part A, item 22): an endpoint with more than 5% infrastructure failures in its screen, or in the pilot,
   is reported to Kevin and Jim before anything more runs on it; and if gemma-3-27b or llama-3.3-70b fails its
   temperature-1 screen at `harness-a12-v5`, then with one open-weights model left the study goes ahead with it, and
   with none left it stops, and Kevin and Jim choose a named alternate from the exploratory screens of 2 October (not
   qwen3-30b-a3b) before anything runs. At `harness-a12-v5` every roster model passed both screens on 6 October
   (Part A, A8; `results/screens_20261006_v5/summary.json`). AkashML failed {{AKASH_T1}} in llama-3.3-70b's
   temperature-1 screen and was reported under the first rule. Jim and Kevin agreed on 7 October that llama-3.3-70b
   stays at AkashML with fewer runs in parallel (D1), and that the 5% rule applies again over its pilot. If AkashML
   exceeds 5% there, llama-3.3-70b moves to Cloudflare's fp8 endpoint (proposed by Jim on 7 October and agreed by
   Kevin on 8 October; Part A, item 23; C4). That move takes a new harness tag and a re-pin, at which every roster
   model is screened again and any pilot already run is redone. Every chat
   model is also screened at temperature 0 (`run_screen_for_model(..., condition='t0')`): the same 240 prompts with
   its temperature-zero profile, its own record and the same pass rule. The temperature-zero cells need that screen;
   a model that fails it runs its core cells but no temperature-zero cell (Part A, A8). Both screens run before the
   plan is frozen, and both are reported. A temperature-zero screen stopped by infrastructure can be closed as not
   completed, with its reason (`close_t0_screen`); the core cells then go ahead. The decisions-only model is screened
   once.
2. **Planning pilot** (`llm_runner.run_pilot`): 10 runs in each of the five core cells (LS-B, LT-B, LL-B, LS-A, LS-U), on the pilot seeds
   (B4). Used only for planning and for the reversed-menu diagnostic's states; never in a confirmatory test. By
   Kevin's decision of 8 October it goes ahead alongside John's review (B1, item 1). Each model's pilot runs at
   Jim's setting for runs in parallel (D1), and the 5% rule (item 1) applies over it.
3. **Plan frozen** (`planner.plan_model`, Part A, A6 item 3): the pilot validated; each cell's confirmatory size
   from the pilot's spreads, trading shares and loss rates (at least 60 runs; C6 by attainment), rechecked at the
   analysis settings; the cap rule (C4) limiting the sizes to the model's allocation at the pilot's measured cost per
   run. The plan lists every cell's exact seeds, the allocation, and the identities of the analysis code, planner,
   planning engine, development controls and pilot runs, the cohort the pilot came from and the screen record and
   execution identity it was made under; it is hashed, published atomically and never overwritten. The pilot must be
   of one cohort and one service identity, the expected one. `llm_runner.approve_plan` records its hash as the
   model's approved plan, under the directory lock, only if the plan names the current cohort, simulation identity,
   screen record and execution identity and every pilot run it cites is this cohort's published pilot run; the approval records the screen's record and the execution identity it was granted under. A margin is
   never widened to fit the budget. The plan also reserves the temperature-zero cells' cost (their remaining declared
   runs, at the pilot's cost per run with a margin of 1.25), and its approval needs the temperature-zero screen's
   recorded outcome; money a failed temperature-zero screen frees goes to the unallocated funds, never into larger
   confirmatory cells.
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
   lopsided cell at spacing 1 (`llm_runner.run_finer_grid`: 30 runs, cell LL-B-g1, seeds 600001 to 600030). For every
   chat model whose temperature-zero screen passed, the temperature-zero robustness cells are mandatory in the same
   way: LS-B-t0, LT-B-t0 and LL-B-t0 at temperature 0, 60 runs each on their declared seeds (B4), in the model's
   directory and budget, under the execution identity recorded at the temperature-zero screen, through their own
   entry point (`llm_runner.run_robustness`), which runs only after a passed temperature-zero screen and checks that
   every cell finished; they give the robustness labels of Part A, A10.
7. **Extensions** (`llm_runner.run_extensions`), only if the model's allocation allows after the core cells: the
   capped symmetric and lopsided cells (Tier B) and the lopsided cell under Tier A; 60 runs each on their declared
   seeds (B4); all descriptive.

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
   evidence and the expected service, one cohort, the pilot the plan cites), the diagnostic, temperature-zero and
   extension runs against their own cells and seeds (reported beside the family, never in it), and the comparator
   block, and refuses to run otherwise; then it reports the eight contrasts, the cell labels with their collapse
   sensitivity, the temperature-zero robustness label of C1 to C5 and C8 (agrees at T=0, not contradicted at T=0,
   temperature-dependent, or why it is not checked), the institution interaction, each cell's lower tail, the pilot
   runs excluded, and any planned cell not completed (reported descriptively, never analysed confirmatorily). The
   decisions-only model's results carry their own label, and every usable reply of its runs is checked to be an argmax
   of its recorded probabilities (Part A, A10).
4. **Spending reconciled.** Before any result is reported, every receipt flagged `cost_unreported_r28` (settled
   without the provider's cost, for a model with a price component left out under R28: gemini-2.5-flash-lite in the
   roster, gpt-4.1-mini in reserve) is reconciled against OpenRouter's generation records by its generation id, and any
   charge above its reservation is reported (Part A, A5; a condition of the harness's security review of
   `harness-a12-v4`). Jim runs the reconciliation (`experiments/harness/reconcile_r28.py`) at the end of each model's
   runs and signs its report; a charge above its reservation, or one that cannot be reconciled, blocks reporting until
   it is resolved with a reason, and does not stop further runs (Kevin, 6 October).
5. **Release**: the spec, the plan file, every journal, the run records, the control runs, the analysis output,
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
| Temperature-zero robustness cells: LS-B-t0, LT-B-t0, LL-B-t0 | 630001, 650001 and 660001 onward, 60 each |
| Extensions: capped symmetric, capped lopsided, lopsided Tier A | 610001, 620001 and 640001 onward, 60 each |
| Screen prompt draw (the same panel at both temperatures) | 20261002 |

Every model uses the same seeds. No two cells share a seed, as the analysis's independent-sample intervals assume.

## B5. Roles

- **Jim (harness):** the model backends and the metadata channel, the decisions-only model's prompt passing,
  provider keys and rate limits, and, from 30 September, the production layer: the coordinator, journal, spending
  control, service identity and call records, moved from the simulation and converged with the harness, with the
  simulation's tests as the acceptance gate (Part A, A12). From 5 October he also monitors the study's results and the
  OpenRouter account as the runs proceed.
- **Kevin with Claude (science):** the market worlds, the prompts, the per-period checks that mirror the Lean
  theorems and the pre-registered analysis; the screen, pilot, plan, runs, replays, analysis and the release package.
  Kevin's Claude starts the paid runs on the harness's production layer, on Kevin's go.
- **John (drafting):** the paper, from the frozen spec and the analysis output, beginning with the method paper once
  he has approved the spec.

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

Prices per million tokens are those of each model's pinned endpoint in the frozen snapshots at `harness-a12-v3`, the
prices the spending control's pricing recipe reads (Part A, A5). Every chat model answers with an index, with
reasoning off and at most 8 output tokens (Part A, A5), so its output is priced at 8 tokens per call, an upper bound.
A chat model's core includes its screen at both temperatures and the temperature-zero robustness cells (B2). The
decisions-only model bills input only, and its request carries the prompt as state, the options again as criteria and
one fixed instruction sentence: it is priced at two copies of the prompt, an upper bound; it runs no temperature-zero
screen or cell. The pilot measures each model's real usage. Batch prices do not apply: each call depends on the market
state the previous call produced.

{{COST_TABLE}}

## C3. The roster and the grant

Part A asks for at least one small open-weights model, one small closed model, one inexpensive frontier model, and
the decisions-only model as its own condition. The roster of 6 October fills them with {{ROSTER_NAMES}}; qwen3-30b-a3b
left the roster on 6 October (Part A, item 21). Against
the Acton grant of $10,000:

{{ROSTER_TABLE}}

{{EXT_NOTE}}

With every chat model's output capped at 8 tokens and reasoning off, the scenarios of earlier drafts, in which a
reasoning model billed hundreds of hidden tokens per call, no longer arise. A model added later, or the extensions,
come out of the unallocated funds (C4) only after a model's pilot has measured its real use.

## C4. The cap and the spending control

Part A (A6) sizes each cell by the planner, at least 60 runs and at most the cap set here. The rule, adopted by Kevin
and Jim on 30 September:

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
   run's remaining cap reserved atomically. Changes need a recorded reason. For claude-haiku-4.5 on Bedrock, the
   tariff components a sealed request cannot reach (cache writes, web search) are left out of the recipe under a
   guard (Part A, A5; R28, approved 1 October); haiku is excluded since 2 October.
2. **At the plan freeze** the confirmatory budget is the allocation less what the model has already spent and less
   the reserve for the mandatory diagnostics (B2, item 6), and the pilot's measured cost per run in each cell prices
   the planned sizes. If they exceed that budget, every cell's size is limited to the largest value n on the
   planner's grid (60 to 400) at which the limited sizes fit; cells planned below n keep their size.
3. If even 60 runs per cell do not fit, the model is dropped before any confirmatory run and reported.
4. A contrast whose cell was cut is run at the cut size, which is what the frozen plan lists, and may end
   unresolved. A planned cell left incomplete at the end is not analysed confirmatorily (Part A, A6 item 5); the
   reserve may complete planned runs, never add runs.

Allocations, by the rule adopted by Jim on 30 September: each model's core cost at twice ZI-C's spread with 8 output
tokens per call, plus half again, rounded up to $50: {{ALLOC}}.

{{FALLBACK}}.

---

# Part D. Time

## D1. Machine time

Within a run the calls are sequential, because each decision changes the book the next one sees; runs are
independent and proceed in parallel on the coordinator's worker threads. With a per-call latency L and C runs in
parallel, a model's core cells take about calls × L / C: an idealized throughput figure, before phase barriers,
long-tail latency, rate limits, retries and durable-write overhead, which the pilot measures end to end. The rows are
per model: models on independent capacity can run at the same time. No model of the roster has a measured
latency yet: the table shows the two ranges Jim measured on 21 September for earlier models (0.5 to 2 seconds for
llama-3.1-8b and mistral-nemo, 3 to 6 seconds for claude-haiku-4.5), and the pilot measures each model's own.
DeepInfra rate-limited some of gemma-3-27b's and llama-3.3-70b-instruct's preflight calls and, in the screens of 5 and
6 October, failed most of gemma-3-27b's calls (62% and 67% at `harness-a12-v4`) and some of llama-3.3-70b-instruct's
(Part A, A0; `results/screens_20261006_v4/summary.json`). Both models moved at `harness-a12-v5`, to Parasail and
AkashML. In their screens there (`results/screens_20261006_v5/summary.json`) Parasail failed {{PARASAIL}} calls;
AkashML failed {{AKASH_T1}} at temperature 1, in short bursts, and {{AKASH_T0}} at temperature 0, and was
reported under the 5% rule (B2, item 1).

{{TIME_TABLE}}

**Runs in parallel: Jim's setting of 7 October.** 4 for gpt-4o-mini, gemini-2.5-flash-lite, gemma-3-27b and
jev-1.13, and 2 for llama-3.3-70b. A model's count is raised only if the first cell of its pilot shows under 2%
infrastructure failures, and any change is recorded with its reason. The count is the `workers` argument of each
production entry point, which records it with the phase when its runs start (`parallel_runs` in the model's state);
it is not part of the execution identity the screens recorded, so setting it voids no screen. The screens ran one
call at a time, so AkashML's failures did not come from parallel load: fewer runs in parallel limit what a burst can
cost, and may not prevent one. At about 1 second per call, a pilot ({{PILOT_CALLS}} calls) takes about {{PILOT_H4}}
hours at 4 runs in parallel and {{PILOT_H2}} at 2; the pilot measures the real figure. Different models can run at
the same time.

## D2. Calendar

{{CALENDAR_TABLE}}

Machine time is D1's. The other durations belong to the people named, who set them.
