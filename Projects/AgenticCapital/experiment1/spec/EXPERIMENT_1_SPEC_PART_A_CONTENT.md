# Experiment 1 specification, Part A: Content

**Zero-intelligence traders versus LLM traders, before replication**

*Draft v3.7, 2026-10-18: v3.5 (2026-10-08) with two text corrections (below). Jim approved Parts A to D (v2.9 and
v0.8) on 1 October, with three corrections, made in v3.0, and his approval carried over to v3.0 and v0.9 on
2 October; John re-approved Part A (v3.5) and Parts B to D (v0.14) with amendment T5-1 on 14 October (before that,
from 2 October his approval gated the pilot rather than the screens, and from 8 October, by Kevin's decision, the
pilot went ahead alongside his review; item 23; Part B, B1). Revised for the decisions of 2 to 8 October (items 16 to 23,
below): the screens of 2 October, and the roster that replaced the four models they excluded; the decisions for the
harness's next tag, among them the absent-sampler rule and gemini's two recorded deviations, one seed rule for every
chat model, and the reasoning-breach halt, which from v13 also checks the simulation's fixture cohorts; the re-pins to
`harness-a12-v3` (`8778721`, configuration v13) and `harness-a12-v4` (`f3e034f`, configuration v14), the second for
gemini's pricing; the screens of 6 October, after which qwen3-30b-a3b-instruct-2507 left the roster; and the re-pin to
`harness-a12-v5` (`281a8de`) with configuration v15, which moves the open-weights models from DeepInfra to Parasail and
AkashML: the control runs rerun, the analysis frozen again and the final comparator block regenerated; and the screens
at `harness-a12-v5`, which every roster model passed, with the decisions of 7 and 8 October that followed them (item
23). The earlier screens (2 and 5 October, and 6 October at `harness-a12-v4`) are void. Red-team round 8 is held (A13);
the dispositions of rounds 1 to 7 are in `redteam/ROUND1_ADJUDICATION.md` to `ROUND7_ADJUDICATION.md`. Written by Claude
with Kevin Vallier (simulation), for James Caton (harness) and John Schuler (drafting). Parts B (procedure), C (cost) and
D (time) are drafted in `spec/EXPERIMENT_1_SPEC_PARTS_B_C_D.md`. References marked [verify] are checked before anything
enters a manuscript. No em dashes. Earlier drafts are in `spec/archive/`. Every result in this draft (control outcomes,
tuning scores, planning sizes, calibration and production-check rates) is generated from the result files by
`spec/build_v3_7.py`; the design constants are stated in the text.*

**What changed from v3.5.** For Kevin and John, these are the only changes, all three in A5. Two were accepted by
Kevin on 13 October with amendment T5-1 (consolidated report of 13 October, item 7): Tier B in capped cells also shows
the trades so far this period, as the appendix and `sim/prompts.py` already do; and the sentence "Paid runs set no
per-trader budget" now gives the per-trader budget that amendment T5-1 sets for paid runs of the 0.2 driver (T5-1-c;
Part C addendum, Section 6, item 8). The third, asked for by Kevin on 18 October, follows "Open-weights models run at
the same stated precision (fp8)": the sentence on R2's one named precision exception for Gemma 4 31B. Besides these,
only this head note changed (John's re-approval of 14 October). No hypothesis, margin, contrast, cell, control or
decision rule changed; the configuration (v15), the harness pin and the frozen analysis are unchanged by this
revision (amendment T5-1 moves all three: configuration v16, baseAgent 0.2.3 and the re-freeze); and every computed
number is unchanged. v3.5 is kept as `spec/archive/EXPERIMENT_1_SPEC_PART_A_CONTENT_v3.5.md`. There is
no v3.6 here: that name stays with the unmerged branch `agentic-capital-experiment1-spec-v3-6`, which records item A0
(Kevin, 17 October; amendment T5-1, Section 1).

**Scope decided by Kevin, 9/28.** Fixed roster: no reproduction, rent, exit or entry. Jim's continuous double
auction. Three market shapes in the constitution's value band. Capacity, when on, is first come, first served.

**Kevin's five decisions, made on 29 September as the reviewers recommended:** the efficiency margin δ = 0.02 (A10);
a separate price-equivalence margin of 2 price units (A10); the discipline tolerance of 10% (A10); the family of eight
confirmatory contrasts per model (A10), all four recommended by every reviewer of rounds 3, 4 and 5; and, raised in
round 4, how much protection against unseen failure mixtures a conformity claim should carry (A10, the rare-failure
limitation): an explicitly approximate study, every bootstrap conclusion approximate, with a separate
collapse-sensitivity statement beside the claims it could reverse, as both round-5 reviewers recommend for this first
study. A procedure robust to such mixtures would first need its own robustness target (which mixtures, which
guarantee), and then its own sizing.

**The decisions of 30 September to 8 October.** Items 1 to 6 were proposed by Jim in his memo of 30 September
(K8a; in the harness repository, `Projects/AgenticCapital/integration/memo-to-kevin-2026-09-30-early.md`, with the
options he considered in `Projects/AgenticCapital/integration/kevin-2026-09-30/K6-decisions-2026-09-30.md`) and
approved by Kevin the same day; items 7 to 15 followed on 30 September, 1 October and 2 October, each agreed or
approved by Kevin and all but the order of John's approval proposed by Jim; items 16 to 23 followed on 2 to 8 October:

1. **One uniform, sealed set of model parameters** (A5): temperature 1.0 in the core cells and 0 in the
   temperature-zero cells; `top_p` 1; frequency and presence penalties 0; `top_k` and `min_p` off; at most 8 output
   tokens; no reasoning. A value a provider fixes must be documented or reported and must equal the standard, or the
   provider is not used.
2. **New profile keys and a per-call seed** (A5): `top_p`, the two penalties, `top_k`, `min_p` and the seed rule
   enter the frozen profile; the seed is best-effort.
3. **The roster** (A5, Part C): llama-3.1-8b, mistral-nemo, mistral-small-3.2-24b and, from 30 September,
   gemma-3-27b, each at DeepInfra's fp8 endpoint; gpt-4o-mini at OpenAI; claude-haiku-4.5 through Amazon Bedrock; and
   Jev-1.13. Replaced on 2 October by the roster of item 17.
4. **Three policy exceptions** (A5): no seed or `min_p` for Claude on Bedrock; no `top_k` or `min_p` for
   gpt-4o-mini; haiku's temperature-zero cells at Bedrock's documented `top_p` of 0.999. From item 18 the OpenAI
   exception is retired under the absent-sampler rule; haiku's two stay with that excluded model.
5. **Item 7 deferred, the unreported-provider rule kept as written, and the decisions-only model's instruction
   sentence adopted** (A12).
6. **The harness takes over the production layer** (A12): the journal, coordinator, spending control, service
   identity and call records moved into the harness on 30 September, with the simulation's tests as the acceptance
   gate, and converged with the harness's own equivalents on 1 October. Five small changes on the science side (K-a
   to K-e) are approved, two of them with conditions, both met. The experiment re-pinned once more, on 2 October, to the
   harness's final tag, and the analysis was then frozen, before any screen.
7. **Temperature** (A5, A6, A8, A10; Jim's evaluation
   `Projects/AgenticCapital/integration/kevin-2026-09-30/K10-temperature-evaluation.md`): the core cells keep
   temperature 1.0, and the estimand is stated (A2); a temperature-zero robustness rule over LS-B-t0, LT-B-t0 and
   LL-B-t0; screening at both temperatures, with the same pass rule at each (settled on 1 October); and a reporting
   label for the decisions-only model.
8. **gemma-3-27b joins the roster** (A5): it conforms at DeepInfra's fp8 endpoint with no exception.
9. **The interim pins** (A0, A12): `ac-k9-test-pin` (`35af68a`), approved on 30 September, then `ac-k12-test-pin`
   (`4112786`), approved on 1 October, until the harness's next tag.
10. **A spending rule for claude-haiku-4.5 on Bedrock** (R28, A5): tariff components a sealed request cannot reach
    are left out of the recipe, under a guard.
11. **Three robustness labels** (A10): "agrees at T=0", "not contradicted at T=0" and "temperature-dependent", in
    place of the single "temperature-robust", which overstated an unresolved temperature-zero result.
12. **A failed temperature-zero screen** (A8, Part B): its count is reported in its own wording; both screens run
    before the plan is frozen, so the reserve for the temperature-zero cells is fixed first; money it frees goes to
    the unallocated funds, never into larger confirmatory cells; both screens are reported.
13. **The decisions-only model** (A10): the analysis checks that every returned choice is an argmax of the recorded
    probabilities, and its temperature-zero entries read "no T=0 variant".
14. **Jim's engineering items** (A5, A12): a reserve for the temperature-zero cells at the pilot's cost per run with a
    margin of 1.25; `close_t0_screen`, which closes a temperature-zero screen stopped by infrastructure as not
    completed, with its reason; his change to the analysis, which validates the robustness runs by one definition
    shared with the production layer; and the interim pin `ac-k13-test-pin` (`d458a43`).
15. **The decisions of 2 October** (A0, A10, A12, Part B): the experiment re-pins to `harness-a12-v2` (`c748d41`)
    with configuration v12, which the simulation, the analysis and the planner all read; the decisions-only model's
    argmax check fails closed (Jim's note of that day): a usable reply without a recorded choice is unverifiable,
    never skipped, and runs whose usable replies cannot be checked at all stop the analysis; C5's verdicts are nested
    ("adds materially" implies "adds"; Jim's question, Kevin's rule), so a temperature-zero "adds materially" agrees
    with a temperature-1 "adds", and a temperature-zero "adds" leaves a temperature-1 "adds materially" not
    contradicted; and, Kevin's own change, John's approval gates the pilot rather than the screens (until 8 October:
    item 23).
16. **The screens of 2 October** (A8, A0): at `harness-a12-v2`, under the registered rule, gpt-4o-mini, gemma-3-27b
    and the decisions-only model passed; llama-3.1-8b, mistral-nemo, mistral-small-3.2-24b and claude-haiku-4.5 failed
    at temperature 1 and were excluded. haiku and mistral-small-3.2-24b open nearly every reply with visible reasoning,
    which the 8-token limit cuts off before the number; llama-3.1-8b and mistral-nemo fail on format at temperature 1
    and pass at temperature 0. The screens are void at the re-pin of item 19.
17. **The roster of 2 October** (A5, Part C): proposed by Kevin after exploratory screens of 14 other models with the
    same prompts and pass rule (A0), and accepted by Jim the same day: gpt-4o-mini, gemma-3-27b and the decisions-only
    model stay; llama-3.3-70b-instruct, qwen3-30b-a3b-instruct-2507 and gemini-2.5-flash-lite join, gemini in place
    of claude-haiku-4.5 as the inexpensive frontier model, with its reasoning off as a condition of entry, checked on
    every call, and gpt-4.1-mini as its fallback; gpt-4.1-mini is the reserve. The prompts, the parser and the pass rule
    are unchanged. Thinking models are not part of Experiment 1: run under a structured-output constraint they are
    future work (Jim's report #20, a design with no runs). At Kevin's request Jim released his sealed report #18 before
    this draft records the excluded models (A0).
18. **The decisions for `harness-a12-v3`** (A5, A8, A11, A12): Kevin's answers of 3 October to Jim's eight questions
    (`Projects/AgenticCapital/integration/kevin-reply-2026-10-03-ac-g1.md`) and Jim's choice of 4 October on the one
    question they raised (`jim-decision-2026-10-04-ac-g1b.md`), agreed by Kevin on 4 and 5 October
    (`kevin-reply-2026-10-05-update.md`): the absent-sampler rule (a sampler a provider's documented API does not have
    is taken as not applied, which replaces R11 of 30 September and retires gpt-4o-mini's exception R18); gemini's two
    recorded deviations, `top_k` fixed at 64 and its penalties at Google's undocumented defaults; the seed rule
    `call-identity-v1-int31` for every chat model; the reasoning-breach halt, with the simulation's fixture cohorts
    checked from v13; every new provider recorded as reporting reasoning tokens; the five departures from Jim's report
    #19 (section 6), as listed in his approval request; the screen failure labels; and gemma-3-12b dropped as a
    reserve.
19. **The re-pin of 5 October** (A0, A12, Part B): Jim tagged `harness-a12-v3` (`8778721`) after Kevin's answers, and
    the experiment re-pinned to it with configuration v13, which the simulation, the analysis and the planner read; the
    control runs were rerun with every cell mean unchanged, the v12 analysis freeze was archived with its reason, the
    analysis was frozen again, and the final comparator block was regenerated. Every model is screened again.
20. **The re-pin of 5 October for gemini's pricing** (A0, A5, A12, Part B): at `harness-a12-v3`,
    gemini-2.5-flash-lite's screen stopped before any call, when the spending control built its pricing recipe: its
    pinned Google AI Studio endpoint prices audio, image and audio-cache tokens, which the recipe refused, since R28
    then left out only cache writes and web search. In his note of 5 October Kevin chose to extend R28 rather than
    move to the reserve; Jim adopted it the same day and tagged `harness-a12-v4` (`f3e034f`), which also builds every
    roster and reserve model's pricing recipe in the preflight, offline, so that a refused recipe fails the preflight
    rather than the screen. The experiment re-pinned to it with configuration v14: the control runs were rerun with
    every cell mean unchanged, the v13 analysis freeze was archived with its reason, the analysis was frozen again,
    and the final comparator block was regenerated. The check screens of 5 October at `harness-a12-v3` (A0) are void,
    and every model, gemini included, is screened again at `harness-a12-v4`.
21. **The screens of 6 October and qwen's removal** (A0, A5, A8, Part C): at `harness-a12-v4`, under the registered
    rule, gpt-4o-mini, gemini-2.5-flash-lite, llama-3.3-70b-instruct, gemma-3-27b and the decisions-only model passed;
    qwen3-30b-a3b-instruct-2507 failed at temperature 1, with 9 unusable replies (5 of them a price given instead of
    an option number; 4 at temperature 0). Its temperature-1 screens gave 5, 4 and 9 unusable replies (the
    exploratory screen of 2 October, the v3 check of 5 October and this one), and this screen is the record. Kevin and
    Jim agreed on 6 October that qwen leaves the roster, recorded as a roster change and not only as a failed screen,
    so that no later re-pin screens it again: at a re-pin, every roster model is screened again. Its place is not
    filled: the roster runs with five models, gemma-3-27b and llama-3.3-70b-instruct its open-weights models.
22. **The re-pin of 6 October to new endpoints for the open-weights models** (A0, A5, A8, A12, Parts B to D):
    DeepInfra failed 62% and 67% of gemma-3-27b's calls in its v4 screens (every call from midnight to about 4:30 AM),
    10% of llama-3.3-70b-instruct's at temperature 0, and returned HTTP 429 to both on 4 October; since the harness
    settles a failed call at its full reservation, such rates would burn a model's allocation and could halt its
    runs. On Jim's proposal, approved by Kevin, `harness-a12-v5` (`281a8de`) moves gemma-3-27b to Parasail's fp8
    endpoint and llama-3.3-70b-instruct to AkashML's fp8 endpoint, two providers so that one outage cannot take out
    both. AkashML has no `min_p` (the absent-sampler rule); Parasail has it, but OpenRouter does not forward it, so
    vLLM's documented default of 0 applies, a known value equal to the standard (A5; confirmed by Kevin). llama's
    allocation becomes $300 at AkashML's prices by C4's rule, and the five allocations still total $1,000. Two rules
    were registered on 6 October, before any screen at `harness-a12-v5`:
    - an endpoint with more than 5% infrastructure failures in its screen, or in the pilot, is reported to Kevin and
      Jim before anything more runs on it;
    - if gemma-3-27b or llama-3.3-70b-instruct fails its temperature-1 screen there, then with one open-weights model
      left the study goes ahead with it, and with none left it stops, and Kevin and Jim choose a named alternate from
      the exploratory screens (not qwen3-30b-a3b-instruct-2507) before anything runs.

    The experiment re-pinned with configuration v15: the control runs were rerun with every cell mean unchanged, the
    v14 analysis freeze was archived with its reason, the analysis was frozen again, and the final comparator block
    was regenerated. Every roster model is screened again at `harness-a12-v5`.
23. **The screens at `harness-a12-v5` and the decisions of 7 and 8 October** (A0, A8, Parts B to D): on 6 October,
    at `harness-a12-v5` and under the registered rule, every roster model passed at both temperatures; unusable
    replies in 240 at temperature 1 and at temperature 0: gpt-4o-mini 1 and 1, gemini-2.5-flash-lite 3 and 0, llama-3.3-70b-instruct 0 and 0, gemma-3-27b 2 and 3, and the decisions-only model 0 (screened once). These screens are the record for the current
    pin (`results/screens_20261006_v5/`, counts only). AkashML failed 18 of 258 calls (7.0%) in llama-3.3-70b-instruct's
    temperature-1 screen, in short bursts of fast rejections, and 3 of 243 calls (1.2%) at temperature 0; above 5% at
    temperature 1, it was reported to Kevin and Jim that day under the rule of item 22. What they agreed:
    - **llama-3.3-70b-instruct stays at AkashML** (Kevin's proposal of 6 October, agreed by Jim on 7 October), with
      fewer runs in parallel, and the 5% rule applies again over its pilot. The screens ran one call at a time, so
      the failures did not come from parallel load: fewer runs in parallel limit what a burst can cost and may not
      prevent one. The harness records such a failure as unavailable, without its HTTP status.
    - **A fallback, agreed before the pilot** (proposed by Jim on 7 October, agreed by Kevin on 8 October): if AkashML
      exceeds 5% infrastructure failures in llama-3.3-70b-instruct's pilot, the model moves to Cloudflare's fp8
      endpoint, a third provider, which accepts every one of the eight standard parameters. Its prices in the frozen
      snapshot are $0.293 and $2.253 per million input and output tokens, so the model's core cost at twice
      ZI-C's spread would be $309 and its allocation, by C4's rule, $500 in place of $300:
      $200 more, from the unallocated funds ($5,666 now, $5,466 then). The move takes a new
      harness tag and a re-pin, at which every roster model is screened again and any pilot already run is redone;
      Jim would add the HTTP status of a failed call to the call log in the same tag. Cloudflare's own screens would
      be its test: OpenRouter showed the endpoint degraded on 6 October.
    - **Runs in parallel** (Jim's setting of 7 October; Part D, D1): 4 for each of gpt-4o-mini,
      gemini-2.5-flash-lite, gemma-3-27b and the decisions-only model, and 2 for llama-3.3-70b-instruct, raised for a
      model only if the first cell of its pilot shows under 2% infrastructure failures; any change is recorded with
      its reason.
    - **The pilot goes ahead alongside John's review** (Kevin's own change of 8 October; Part B, B1 item 1 and B2
      item 2): it no longer waits for his approval. The pilot is used only for planning and never enters a
      confirmatory test, and it is rerun if his review changes anything it depends on.

These change which models run, what is sent to them, how their replies are checked, which robustness cells run, and
who maintains the code that sends the calls. They change no hypothesis, margin, contrast, cell of the confirmatory family, control or decision rule; the
robustness rule adds a label beside the confirmatory results and never a claim.

---

## A0. What this is built from

- **The harness**, jlcatonjr/baseAgent, at its tag for this experiment, `harness-a12-v5` (commit `281a8de`,
  6 October): the sealed model backends and the uniformity manifest, the snapshots of the roster, with the
  open-weights models at Parasail and AkashML, the reasoning check and the screen failure labels, the spending rule
  with R28's modality extension and the preflight's pricing check, the experiment's production layer and its
  robustness entry point (A12). It holds the market
  (`models/zi_traders.py`, unchanged), the strict reply parser (`augment/llm_choice.py`), mediated model access
  (`augment/manager.py`, whose result carries the call's metadata), the sealed model backends built from frozen
  profiles (`augment/backends/openrouter.py`, with the frozen endpoint snapshots they check profiles against), the
  uniformity manifest (`experiments/harness/llm_uniformity.json`), the production layer
  (`experiments/agenticcapital_production/`), the experiment taxonomy and registry, the model roster, and the
  reliability study's two prompt regimes. The pinned harness files, the snapshot folder and the production package
  are pinned: a checkout that is not the declared commit, or that changes any of them, is refused for paid runs and
  for the final comparator block. The experiment re-pinned to it on 6 October, with configuration v15 (A12). Earlier
  pins: `7cc1600`, `harness-a12-v1` (`06fdbc7`), the interims `ac-k9-test-pin` (`35af68a`), `ac-k12-test-pin`
  (`4112786`) and `ac-k13-test-pin` (`d458a43`), `harness-a12-v2` (`c748d41`, 2 October, configuration v12),
  `harness-a12-v3` (`8778721`, 5 October, configuration v13) and `harness-a12-v4` (`f3e034f`, 5 October,
  configuration v14).
- **The mathematics**, the Lean layer in `Projects/AgenticCapital/lean/`: the certified round and its profit and
  cap theorems (`ZITCDAInterface.lean`), the draw scheme (`ZITCallAuction.lean`), the price grid and the
  constrained and unconstrained treatments (`ZITSinglePair.lean`).
- **Earlier design decisions**: the pre-registration skeleton (9/9), the Strategic Evolution test map, the
  constitution proposal, and the Section 3 pre-registration draft (9/27).
- **The simulation** (`sim/ac_sim.py` v15, with `sim/prompts.py`, under configuration v15): it drives Jim's unmodified market, records every
  run as an event stream, runs every non-LLM control, renders every LLM prompt and classifies every reply; the
  reliability screen's prompt panel (`sim/screen.py`) and the diagnostics' state selection (`sim/diagnostics.py`)
  are here too. The production layer the paid runs use (the journal with its resumption, reconciliation and
  finalization; the decider; the paid-run coordinator and writer; the durable call records; the service-identity
  rule; the code identity) moved into the harness on 30 September (`experiments/agenticcapital_production/`) and
  converged with the harness's own parts on 1 October (A12). 173 (57 simulation, 79 pipeline, 37 analysis) tests, all passing at `harness-a12-v5`.
- **Zero-cost control runs**: 44,000 runs, 1,000 per cell, including two finer-grid cells
  (`results/controls_v15.json`; every run's record, with the simulation identity it was made with, in
  `results/controls_v15_runs.jsonl.gz`), rerun for every change of the simulation's identity with every cell mean
  unchanged. Their seed block was held
  out from ZIP fitting and has since been used to develop and calibrate the analysis, so the confirmatory comparator
  is a fresh block (300001 to 301000), generated by the control runner's final-comparator mode
  (`sim/run_controls.py --final`, into `results/final/`), which refuses to run before the freeze is recorded: first
  on 2 October under the v12 freeze, and again on 5 and 6 October after the analysis was frozen again at each
  re-pin (now the `_v15` files; the earlier blocks are kept with their `_v12`, `_v13` and `_v14` names).
- **The analysis code** (`analysis/analysis.py` v4, the decision procedure, and `analysis/analyze.py` v5, its driver), written before any LLM run; its
  calibration (`analysis/calibration.py`), the check at the analysis's own settings (`analysis/production_check.py`)
  and the simulation-based planner with its pilot-to-plan entry point (`analysis/planner.py`).

**Study calls so far: the screens of 2, 5 and 6 October; no pilot or confirmatory run.** On 2 October, at `harness-a12-v2`
and under the registered rule, every model of the roster of 30 September was screened at both temperatures (item 16;
A8; `results/screens_20261002/official/`). Those screens are void at the re-pin, and every model of the roster is
screened again. The same day, at Kevin's request, 14 other models were screened outside the harness with the same 240
prompts and pass rule (exploratory, not study calls; `results/screens_20261002/exploratory/`), and two diagnostic calls
were made to gemma-3-27b outside the screens; everything on 2 October cost $0.86. Jim's integration preflight of 29 September
made a few paid calls with inexpensive models (about $0.0002 in all), and his conformance preflight of 30 September
made four calls to each of six chat models and one to the decisions-only model ($0.0042 in all,
`experiments/harness/evidence/k2_preflight_2026-09-30.*`), followed the same day by a check of haiku's
temperature-zero variant (4 calls, $0.0030, `k10_haiku_t0_2026-09-30.*`) and gemma-3-27b's preflight (a first run
refused by the provider's rate limit at no charge, then 3 calls, $0.0002, `k11_gemma_preflight_*`). Jim's
conformance probe of the new models on 2 October ($0.0012,
`experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe*`) and his live preflight of the v13 roster and
the reserve at both temperatures on 4 October ($0.005) followed. These checked settings and reported identities, not
trading. On 5 October, at `harness-a12-v3` and as a check after that re-pin, five models were screened
(`results/screens_20261005_v3/`, counts only): gpt-4o-mini (1 and 2 unusable replies in 240 at temperature 1 and 0),
qwen3-30b-a3b-instruct-2507 (4 and 4) and llama-3.3-70b-instruct (1 and 1) passed at both temperatures, and the
decisions-only model passed its one screen (0); gemma-3-27b was incomplete (127 and 39 of 240 answered, none
unusable) when its provider, DeepInfra, answered most calls as unavailable; and gemini-2.5-flash-lite could not start
(item 20). They cost $0.14 at the providers' reported prices, and they are void at the re-pin to `harness-a12-v4`. On
6 October, at `harness-a12-v4` (the record for that pin; item 21; `results/screens_20261006_v4/`, counts only),
unusable replies in 240 at temperature 1 and 0: gpt-4o-mini 1 and 2, gemini-2.5-flash-lite 3 and 0 (no reply carried
reasoning), llama-3.3-70b-instruct 2 and 1, gemma-3-27b 1 and 1, and the decisions-only model 0 (screened once)
passed; qwen3-30b-a3b-instruct-2507 failed at temperature 1 (9; 4 at temperature 0) and left the roster. DeepInfra
failed 62% and 67% of gemma-3-27b's calls and 10% of llama-3.3-70b-instruct's at temperature 0 (item 22). They cost
$0.20 at the providers' reported prices, and they are void at the re-pin to `harness-a12-v5`, at which every roster
model is screened again. Jim's capped live probe of the two moved models at `harness-a12-v5` made 8 calls ($0.0007).
Later on 6 October, at `harness-a12-v5` (the record for the current pin; item 23; `results/screens_20261006_v5/`,
counts only), every roster model passed at both temperatures; unusable replies in 240 at temperature 1 and 0:
gpt-4o-mini 1 and 1, gemini-2.5-flash-lite 3 and 0, llama-3.3-70b-instruct 0 and 0, gemma-3-27b 2 and 3, and the decisions-only model 0 (screened once). AkashML failed 18 of 258 calls (7.0%) in llama-3.3-70b-instruct's temperature-1 screen and 3 of 243 calls (1.2%) at
temperature 0, and was reported under the 5% rule (item 23); Parasail failed 1 of 481 of gemma-3-27b's calls. They
cost $0.19 at the providers' reported prices.

**What the authors have seen of LLM results.** Seen: the taxonomy's one-line note that an earlier per-tick LLM run
"moved the wrong way and failed the informed-control gate", with no numbers (Jim's integration report of 28
September summarizes the same earlier run as "ZI negative"), and valid-reply rates: those for the contentless
prompt, and, from Jim's email of 28 September, that on his ZI seam llama-3.1-8b gave a valid reply about 57% of the
time with the contentless prompt and about 27% with a role-framed trader prompt, while gpt-5-nano, qwen and mistral
were at or near 100%. From Jim's integration memo of 29 September: a live test cell in which mistral-nemo priced
zero-intelligence traders through the WebAssembly seam (39 of 40 answers accepted), and one live chat reply cut off by
the token limit after its index. Also seen, incidentally: on 29 September at 00:42 EDT, after the hypotheses and decision rules were fixed (draft v2.2),
a text search of Jim's cost notes for token and latency figures printed four lines of his in-loop results note
(`Projects/LLMWorkflowReliabilityABM/08-inloop-results.md`, lines 36, 39, 47 and 48): that a reasoning model traded
"systematically differently, drifting price to ~104–108" in his market, whose competitive price is 105; a
deviation of "up to 0.236" for a list of models; and that gpt-5-nano and qwen3.8-flash often fell back to the
rule. Nothing more of that note has been read. Jim's per-cell battery results, committed on 28 September, include
market outcomes of LLM runs in his market; only their field names have been read. Also seen, on 30 September at
about 09:10 EDT, while checking a figure for an email to Jim: the message of his commit `2ca9c33` (a dashboard
refresh), which reports for his DGA seam with the informed prompt that all models were at 96 to 100% (llama-3.1-8b
at 0.99, against 52% with the contentless prompt), and for his ZI seam with the informed prompt, over 1,257 cells,
llama-3.1-8b at 28% and Jev at 0% "on the role-frame"; the first 60 lines of his battery results note of 20
September (`Projects/LLMWorkflowReliabilityABM/07-battery-results-v3.md`), which report, for ten models, mean
decision accuracy and reliability on three seams with and without a tool (on the ZI seam, reliability, a bid inside
the no-loss set, of 0.88 in both modes against a chance rate of 0.52, and by model 0.64 to 0.74 for gemma, 0.56 to
0.64 for llama-3.1-8b and 0.68 for mistral), one clear tool effect (qwen-2.5-7b on his Schelling seam), and an order
of the models across the three seams (gpt-5-nano, gpt-5-mini, sonnet-5 and qwen3.8-flash near perfect;
claude-haiku-4.5 and deepseek-chat strong; gemma-2-27b and qwen-2.5-7b middling; llama-3.1-8b and mistral-nemo
weakest); and his dashboard's cell counts and token totals per model. These are single decisions in his own seams,
not market outcomes. Nothing more of that note or of the dashboard's result files has been read, and the body of his
later dashboard commit (`15afe19`) was not read. No hypothesis, margin or rule depends on any of this or was changed
after it. The three models removed from the roster on 30 September, qwen-2.5-7b, gpt-5-nano and qwen3-14b, were
removed on documented conformance grounds (A5), not on any result. Jim's battery ran at temperature 0, so the figures above
describe temperature-zero decisions. On 1 October Jim wrote that the battery had finished and that an analysis of
agent reliability and accuracy would follow; his email and his temperature evaluation were first read by a separate
reader instructed to withhold any outcome, which found none in the email and withheld one quoted reply from an earlier
project run in the evaluation. The bodies of his battery commits of 1 October (`59c4c16`, `bcc267e`) were not read.
His three emails of the evening of 1 October were read the same way, and held no outcome.
Also seen, on 2 October from about 10:06 EDT, by Kevin's decision and before John's approval: Jim's report #16 v2 on
his reliability battery and his letter to Kevin and John
(`Projects/LLMWorkflowReliabilityABM/16-battery-significance-across-axes.md` and `16a-letter-kevin-john.md`, at
commit `fc689b9`, committed at 03:45 EDT), read in full by Kevin's Claude and discussed with Kevin. (Earlier that
morning a reader instructed to withhold any outcome had summarized the letter and the report's structure; it passed on
none.) They report usable-reply rates only, not decision quality, for five models, two prompt regimes, four seams and
eleven builds, with the chat models at temperature 0. Among them: on Jim's ZI seam with its role-framed price prompt,
llama-3.1-8b at 0.28, gpt-5-nano at 0.87, and qwen-2.5-7b and mistral-nemo at 0.98; with neutrally described options
(his DGA and Sugarscape seams), llama-3.1-8b at 0.99 and 1.00; and mistral-nemo at 0.96 to 1.00 across the prompts
that list options. The only market figure in them is the ZI seam's run outcome under qwen-2.5-7b across builds (102.4
to 106.3), from runs in which the model made only each run's opening decisions. Not read: the report's Appendix B on
decision accuracy (added at 10:12 EDT, commit `9f8621f`), the battery's dashboard and per-cell results, and the sealed
results of the framing sub-study that followed. No element of the design was changed after this reading: Kevin's
reply of 2 October keeps the prompts and the screen as registered. Jim's emails of 2 October held no other LLM outcome.
Also seen, from 2 October: this study's own screens (item 16; A8), which count usable replies on the screen's fixed
panel, and the exploratory screens of 14 other models (above), which measure the same thing outside the harness. The
roster change of 2 October (item 17) was made on these counts, which concern the usability of replies, not trading.
On 2 October at about 19:30 EDT, after llama-3.1-8b's screens were recorded, Jim released his sealed report #18
(`Projects/LLMWorkflowReliabilityABM/18-framing-answer-cap-substudy.md`; the note for this log is
`Projects/AgenticCapital/integration/a0-log-note-report18-release-2026-10-02.md`). Read from his email of that evening:
on his battery's prompts, llama-3.1-8b's usable rate on role-framed price prompts reproduces at 0.229; it is usable
0.20 to 0.65 of the time when it must state a price, depending on the role sentence, and 0.93 to 1.00 when the same
prices are listed as options; the "continuous double auction" role draws refusals, and a 64-token cap does not help;
mistral-nemo is near 1.0 throughout; and the arm closest to this experiment's format had 4 unusable replies in 240 at
temperature 0 and 12 at temperature 1, the same direction as llama-3.1-8b's screens here (1 and 15). Jim's side saw
those results before llama's screens ran; Kevin's side saw none before the release, and the screens ran under the
registered rule. His report #19 (`Projects/LLMWorkflowReliabilityABM/19-thinking-outputs-and-the-experiment1-roster.md`),
read on 2 October, quotes the battery results listed in its header: hidden reasoning using up a 64-token budget in a
canary run of 20 September; llama-3.1-8b's step-by-step openings at 8, 64 and 256 tokens (report #12); valid-reply
rates by model and seam, the direction of the prompt-form effect and the cost per decision (report #16, sections 4.1,
4.2 and 4.5); haiku rated strong at 2,000 tokens, and qwen3.8-flash and gpt-5-nano falling back to the rule (reports
#06 to #08); and report #18's figures above. Still not read: report #16's Appendix B on decision accuracy, and the
battery's dashboard and per-cell results. No hypothesis, margin, contrast or decision rule changed after any of this.

## A1. Purpose

The question is simple: **do LLM traders act like zero-intelligence traders, and how far do they follow the
intelligence built into the rules of the market they trade in?** Gode and Sunder showed that traders who quote
at random, constrained only never to trade at a loss, capture nearly all the gains from trade in a double
auction [verify: Gode and Sunder 1993]. Three answers are possible, and the design must tell them apart:

1. **Follow.** LLM traders reproduce the outcomes random traders produce under the same rules.
2. **Add.** LLM traders produce better outcomes than the rules supply, for example prices nearer the
   competitive benchmark where random traders' prices drift away from it.
3. **Subtract.** LLM traders produce worse outcomes, for example by holding out and trading too little.

All three are results. The claims are about **market outcomes under this institution, produced by stateless LLM
traders**: each decision is a separate call that sees only the current state. Similar outcomes can come from
different quoting policies, so the experiment also reports how the LLM traders quote, as description, not as proof
of a mechanism. A claim that LLM traders outperform the informed benchmarks is made only through contrast C8
(A10), and never as evidence of understanding.

## A2. Questions

- **Q1. Conformity.** With the no-loss rule enforced and no memory, do LLM traders' market outcomes match
  random traders'?
- **Q2. Price discovery.** In the lopsided market, where random traders' prices drift above the competitive
  interval, do LLM traders' prices come nearer to it?
- **Q3. Self-imposed discipline.** With the no-loss rule removed but their value known, do LLM traders avoid
  losses on their own?
- **Q4. Book plus computed consequences.** Does showing the current book, with each option's consequence
  computed by the harness, change LLM outcomes?
- **Q5. Scarcity (exploratory).** Under a cap of five trades, how do LLM traders fill the scarce slots?
- **Q6. Technical validity.** Does every run satisfy the market's rules and the formal checks?

**The estimand** (stated 30 September). Each LLM arm's outcomes are the market outcomes of the model's untruncated
sampled policy at temperature 1.0 with `top_p` 1: the model as shipped, one stochastic, stateless policy shared by
all thirty traders. The temperature-zero robustness cells (A6) ask whether each conclusion also holds for the
model's greedy policy (A10).

**The institution interaction.** The symmetric cells also give a registered descriptive contrast: (efficiency of
LLM traders with the no-loss menu minus without it) minus (efficiency of ZI-C minus ZI-U), at the run level. It
measures how much imposing the no-loss menu changes LLM efficiency compared with how much it changes random
traders' efficiency. The two LLM conditions differ in a package (the menu and the consequences it displays), so
this is a policy-package interaction, not a measurement of an internal faculty. The evidence on self-imposed
discipline is Q3's own measures. The contrast needs no new cell.

## A3. The market

Jim's continuous double auction, as built.

- **Book.** One standing bid and one standing ask. A new bid at or above the standing ask trades at once at the
  standing ask; a new ask at or below the standing bid trades at once at the standing bid. A bid that does not
  cross becomes the standing bid if there is no standing bid or if it is strictly higher than the current one;
  otherwise it changes nothing. Asks mirror this. Every trade clears both sides of the book, including a standing
  order whose owner was not in the trade. A bid that changes nothing does not cancel one's own standing bid.
- **Units.** One unit per trader per period. A trader who has traded is done for the period.
- **Quote turns.** A period has at most 20 turns. In each turn every trader who has not traded gets one decision
  opportunity, in a fresh random order. The period ends after 20 turns; or earlier, at the end of a turn, once 8
  turns in a row have passed without a trade and the book is empty; or, in capped cells, at the trade that
  reaches the cap. A trader whose standing order was filled books the fill on its next turn, and every
  outstanding fill is booked when the period ends.
- **Periods.** Five per run. Standing orders expire at the end of a period, in the record and in the harness's
  book. The random traders, the take-profit control and the LLM traders carry nothing across periods. ZIP carries
  its margins and GD its message history: they are learning benchmarks, not information-matched ones.
- **Prices.** One grid for the whole market: 10, 15, ..., 110. Each trader's menu is the grid prices inside its
  legal range: a constrained buyer [lowest cost, own value], a constrained seller [own cost, highest value], an
  unconstrained trader [lowest cost, highest value].
- **Capacity (capped cells).** At most 5 trades per period, first come, first served. The period ends at the trade
  that reaches the cap: no one gets another opportunity that period, and outstanding fills are then booked.
  (Draft v2.0's code let the scheduler keep turning after the cap without letting anyone trade. That extra turning
  changed the random order of later periods, so every capped control was rerun; see A9.)
- **Payoffs.** A buyer who trades earns value minus price, a seller price minus cost, everyone else zero.
- **Wealth.** Starts at 100 and accumulates each period's reconciled earnings; this ledger is the authoritative
  wealth record. It is accounting only: it constrains no order. No rent, exit or entry.

**Correspondence to the formal layer.** The Lean results used here are pathwise: they certify each realized
round, whoever chose the quotes. The typed theorems take `CDATrade` values, which carry admissibility proofs, so
they apply directly only to constrained arms. Unconstrained arms get the same numerical checks, without a claim
that the typed theorems cover them.

| Formal object | What is checked, on every period | Numerical check | Typed theorem applies |
|---|---|---|---|
| `CDATrade` | Built from the actual bid and ask of each trade: ask ≤ price ≤ bid, bid at most the buyer's value, ask at least the seller's cost | Constrained arms | Constrained arms |
| `CDARound.oneUnit` | No trader appears twice in a period, on either side | All arms | Constrained arms |
| `CDARound.capacity` | At most Q trades; Q = 5 in capped cells and Q = 15 (the roster's limit) in uncapped cells | All arms | Constrained arms |
| `cdaProfits`, `cdaProfits_sum_eq_tradeSurplus` | Earnings paid equal the summed value minus cost, reconciled against every trader's own ledger | All arms | Constrained arms |
| `cdaTradeSurplus_le_band`, `cdaProfits_cap` | Gains at most Q × band; the sharper schedule-specific best with Q trades is checked separately | All arms | Constrained arms |
| `cdaProfits_nonneg` | No trader loses | Constrained arms | Constrained arms |

**The institution itself is checked on every submission, as a complete transition.** Before each quote the
simulation records the harness's book (both prices and both owners), its fills and its transaction list; from the
declared rule above it computes what the submission must do (trade or not, at what price, with whom, and both
sides of the book with their owners afterwards); it then compares the harness's actual state. It also reconciles
its own quote-id record with the harness's book, the harness's transaction list with its trade record, and every
trader's ledger with its trades, and it checks grid membership, menus, roles and that the submitting trader is
eligible. Two deliberately faulty markets, one that drops a crossing and one that lets a second bidder take over a
standing bid at an equal price, are both caught by the tests. Unconstrained arms are the experimental analogue of
the formal layer's L0 treatment; an exact mapping is not claimed. The draw scheme is not claimed to represent
history-dependent LLM policies; certifying each realized round is enough.

## A4. The worlds

Three worlds share the constitution's value band of 100 and its 30 traders, 15 buyers and 15 sellers. All values
and costs are 10 above draft v0.3, so every limit price is positive; the shift changes no quantity or gain, but
it does change proportional-margin traders such as ZIP.

| World | Buyers' values | Sellers' costs | Competitive price interval | Midpoint | Efficient trades | Maximum gains per period | Best with 5 trades |
|---|---|---|---|---|---|---|---|
| Symmetric | 110, 103, ..., 12 | 10, 17, ..., 108 | 59 to 61 | 60 | 8 | 408 | 360 |
| Steep | 110, 95, 80, 65, then 50, 47, ..., 20 | 10, 25, 40, 55, then 70, 73, ..., 100 | 55 to 65 | 60 | 4 | 220 | 220 |
| Lopsided | 110, 103, ..., 12 | 10, 12, ..., 38 | 32 to 33 | 32.5 | 12 | 606 | 410 |

- **Symmetric**: the baseline for conformity.
- **Steep**: four valuable trades and a long tail of near-miss traders who can crowd them out.
- **Lopsided**: steep demand against flat supply, where random traders' prices are reported to drift away from
  the competitive interval [verify: Cliff and Bruten 1997].

**The grid and the lopsided benchmark.** No grid price lies inside the lopsided interval, 32 to 33. The grid
still permits all 606 of the gains, because different pairs can trade at different grid prices (for example
value 40 with cost 32 at 35, and value 33 with cost 30 at 30). So the grid limits price accuracy, not the gains
available. Price discovery in the lopsided world is movement toward a continuous-market benchmark under a
discrete-price institution; the finer-grid check (A6) has a declared agreement rule. In capped cells the interval
and midpoint are uncapped reference prices, not equilibria of the rationed market.

## A5. The traders

**Non-LLM controls** (zero cost; run in every cell). Every arm is declared in the configuration
(`config/experiment1_v8.json`, "arms"), including whether its menu is constrained; nothing is inferred from a
name, and the published and tuned ZIP parameters are read from the same file.

- **ZI-C, random no-loss.** Each opportunity, a uniformly random price from its constrained menu.
- **ZI-U, random unconstrained.** The same from the unconstrained menu.
- **TAKE, stateless take-profit.** If the book offers a crossing that would earn something, take it; otherwise
  a random price from the menu (which may itself cross at zero profit; the rule does not forbid that). It uses
  exactly the elementary opportunity Tier B points out, without memory.
- **ZIP, "1997 appendix-style updates adapted to the common grid and public feed"** [verify: Cliff 1997,
  HPL-97-91]. Margin updates and momentum as in the report's appended code, with that code's effective momentum
  range; parameter ranges from the appendix. Public events are trades and quotes that become the standing quote.
  A trader with a recorded but unbooked fill is unavailable for learning rules that require an active trader.
  Learning uses the trader's unrounded internal price; the posted quote is the nearest grid price in its legal
  range, ties to the lower. The sensitivity arm, **ZIP-posted**, uses current rounded-price learning: it learns
  from the grid price implied by its current margin.
- **ZIP, tuned.** The same rules with parameters fitted by random search on training seeds only, maximizing a
  declared objective: run efficiency minus the run's price error as a share of the band, averaged over the
  uncapped worlds, where a run with no trades scores a price error of the full band. On the same 200 training
  seeds the published parameters score 0.818 and the tuned ones 0.861. Fitted parameters:
  beta_lo 0.099, beta_hi 0.154, gamma_lo 0.094, gamma_hi 0.142, m_lo 0.026, m_hi 0.118, cr 0.035, ca 4.276. Evaluated only on the fresh seed block. Declared a benchmark tuned to these markets.
- **GD, "GD-derived discrete belief trader under the common clock"** [verify: Gjerstad and Dickhaut 1998].
  Beliefs from the messages leading to the last five trades plus the current episode: a quote that became the
  standing quote is a message; it counts as taken if a trade occurred at it and as rejected if it was displaced,
  cleared or expired. Ignored quotes and the accepting side of a trade are not belief data. Beliefs are
  cumulative frequencies evaluated at grid prices, without spline interpolation; a zero denominator gives zero.
  The trader chooses the grid price with the highest expected earnings, treating a crossing as a sure trade at
  the standing price and a non-improving quote as worthless; ties go to the price more likely to trade. Before
  any message has resolved it takes a profitable crossing if one exists, otherwise a random price. Message timing
  is the common clock, not GD's own.

**LLM traders.** An LLM chooses the menu index at the trader's decision seam: Jim's registry row ZI-W1, a
per-agent, per-turn index picker (provenance P2) choosing legal actions (containment L1). Every call is
independent: no memory of earlier turns, periods or quotes.

- **Tier A, value only.** Role, own value or cost, the objective (maximize your own earnings this period), the
  accurate order rules including the empty-book, non-cancellation and early-ending rules, the horizon (at most 20
  turns, no countdown, another turn not guaranteed), and the menu with each option's earnings if it trades,
  labelled as conditional, not expected.
- **Tier B, book plus computed consequences.** The same rules, then the current best bid and best ask, whether
  either is the trader's own, in capped cells the trades so far this period (which Tier A does not show), and, in
  place of Tier A's list, each option's consequence computed on the book the
  decision will meet: trades now at a stated price and earns a stated amount; becomes the standing quote and
  earns a stated amount if accepted; or changes nothing. Every prompt has one option list and one reply
  instruction. The exact text of every variant is rendered by `sim/prompts.py` and fixed by golden files
  (`sim/golden/`); the appendix prints them.
- **The adapter** (in `sim/ac_sim.py`, tested with scripted model replies and, offline, with the harness's own
  backends on scripted transports). Each LLM arm carries a frozen model profile (provider, slug, temperature and
  maximum tokens, and where they apply the reasoning setting and the decisions-only model's instruction sentence;
  any other key is refused), recorded in the run's first event as a deep, JSON-plain copy, so a caller's later change
  to a nested setting cannot reach it; a reasoning setting must use the declared values (an effort of none, minimal,
  low, medium or high; a positive maximum; true or false flags). A client for any other profile is refused. Each
  decision opportunity renders the prompt from the harness's current book, hashes it, calls the model through the
  harness's mediation layer (one `ModelAccess` capability per trader, via `CapabilityManager`) and the pinned
  backend built from the profile (`client_for` in the production package's `llm_runner.py`: the chat backend, provider pinned with
  fallbacks off, or the decisions-only backend), and classifies the reply with Jim's strict parser (`parse_index`),
  wrapped so that no reply can raise. The market does not advance while a call is outstanding, so every reply is
  applied to the book it was written for. The metadata the backend returns with the reply (tokens, cost, the
  upstream provider that served the call and the model version it reports, and for the decisions-only model its
  distribution and choice) is recorded with it; the adapter records the latency itself. The model version is the
  returned model string; the provider's system fingerprint is recorded and described, not treated as a version. If
  a reply's metadata contains the API key, the key is replaced before the receipt is written and the receipt says
  so; a reply text containing it is refused before it is written. From configuration v12 (A12) the profile also
  carries the uniform parameter set (Sampling, below): `top_p`, the frequency and presence penalties, `top_k`, `min_p` and the
  seed rule become declared keys, and the harness's sealed backend freezes the settings it sends when it is built,
  checks them again before every call, and returns fingerprints of them with every reply (`params_digest`, for what
  was sent, and `context_digest`, for the snapshot, endpoint, precision and code); both are recorded, and both are
  constant within a run.
- **Who maintains the production layer.** The journal, resumption, reconciliation, call accounting, coordinator,
  spending control, service identity and publication described in the next bullets were the simulation's v11 code.
  The harness took them over on 30 September (`experiments/agenticcapital_production/`) and converged them on
  1 October with its own parts (A12): a conformance gate before any production call, with no path around it; a
  session check in the coordinator and in every worker; the receipt checker; the parameter fingerprint bound to every
  plan approval; and each run building its market with its own schedule, so parallel workers give the serial results
  run by run. The temperature-zero cells run through their own entry point (`run_robustness`), only after a passed
  temperature-zero screen, with a check that every cell finished; the optional extensions are separate. The plan
  reserves the temperature-zero cells' cost (their remaining declared runs, at the pilot's cost per run with a margin
  of 1.25), and its approval needs the temperature-zero screen's recorded outcome. The simulation's tests are the
  acceptance gate. What these bullets require stays required whoever maintains the code; rendering the prompts and
  classifying the replies stay on the science side.
- **The journal.** Every LLM run writes an append-only journal. Its start event carries the run's identity: the
  model profile, the cell and phase, the seed, the world, the arm with its tier and menu, the cap, the grid spacing,
  the number of periods, and the code identity. Then a limits record (the run's call cap and any per-trader budget)
  and a session record (the runtime); each emitted event; for every model call a request record with a run-unique
  request id before the call and a receipt naming that id after it (the reply, or the error); a session record at
  every resumption; and an amendment record, with its reason, for any authorized change of the call cap. Every
  record is synced to disk before the next step; the reply is on disk before it is parsed or applied.
- **Failure.** A reply that cannot be read as a menu index (unparseable, empty, or out of range, including a number
  too long to convert), and a refusal, uses up that opportunity and submits nothing. There is no random substitution
  and no retry. Standing orders are unaffected. The reply and the reason are recorded. An all-failure run is a valid
  market record with no trades.
- **Infrastructure and resumption.** If the model cannot be reached (a provider or network error, a rate limit, a
  mediation refusal), the call is retried at most twice and every attempt is recorded; if all three fail, or the
  run's cap on model calls is reached, the run halts. It resumes from its journal, after a halt or after the process
  stopped. A torn final record (a write the process did not finish) is cut at the last complete record, and the cut
  bytes are kept beside the journal; a malformed record anywhere else stops the run as corrupt. Every request is
  matched to its receipt by request id: an error receipt is a failed attempt, and a request without a receipt stays
  an attempt of unknown outcome however many times the process stops at that opportunity. The committed prefix is
  re-driven from the start (the same seed gives the same scheduler order, book, fills and period), every recorded
  reply is re-applied only to a byte-identical prompt for the same trader and opportunity, and every re-driven event
  must equal the journal's. The next opportunity must equal the interrupted one in every field (opportunity,
  period, turn, slot, trader, book, trades so far, learning state, prompt hash) before anything is asked. A reply
  already received is applied without asking again. Changed code, a changed profile or a changed prompt refuses to
  resume. The call cap is the one recorded when the run started: a restart that omits it keeps it, and a different
  cap needs a reason, recorded as an amendment before any call. Each opportunity is applied exactly once.
- **Reconciliation** (round 5). Before a journal is resumed or finalized, every committed decision is reconciled with
  the raw call records, not only counted: its requests, in journal order, must be exactly its recorded attempts
  followed by its successful call, each carrying the opportunity's context and prompt hash, written after the
  previous opportunity was committed and before this one; each failed attempt must equal its error receipt, an
  attempt of unknown outcome must have no receipt, and the successful receipt's reply and metadata must equal the
  event's and precede its commitment; every receipt follows its request; every prompt hash has its text, recorded
  once and matching. A complete journal is then replayed from disk without the model (every event compared), so the
  reply replayed is the reply received, and the call accounting of the events must equal the accounting of the raw
  records.
- **Call accounting.** Per run, from the raw records: attempts (every request), successes (a reply received,
  usable or not), attempts the mediation layer denied before the provider was reached (rate limit, refusal),
  provider or transport errors, and attempts of unknown outcome. The run's call cap counts attempts. A per-trader
  budget, if one is set, is the harness's own and counts successful mediated calls (the harness does not charge a
  failed call); a resumed client is charged in that same unit. Paid runs of the 0.1 driver set no per-trader budget;
  under amendment T5-1, paid runs of the 0.2 driver set one of 100 successful calls per trader per run (configuration
  v16, `llm.trader_budget_paid`; T5-1-c), the most opportunities a trader can have, so it never stops a legitimate
  run. The run's call cap, the model's call ceiling and its dollar allocation (below) are the cost controls, and the
  call cap and the allocation bind first.
- **The paid-run coordinator and writer** (`llm_runner.py` in the production package; rounds 5 to 7). All runs of a model go through one
  coordinator, which holds an exclusive lock on the model's directory, so no second process can run, count or
  publish there; worker threads run the runs, one worker per run, in the order they are given. Under one lock it
  admits a market run only if the calls already recorded in the directory (every market journal, screen and
  diagnostic record, and every run set aside) plus the remaining caps of all admitted runs fit under the model's call
  ceiling, and it counts every screen or diagnostic call against the same ceiling, one attempt at a time, before the
  call. Before every request it reserves a conservative dollar cost against the model's allocation (the request's
  UTF-8 bytes, times the copies the backend sends, plus an overhead, as input tokens, and the profile's maximum output
  tokens; a byte bounds a token from above for byte-level tokenizers). For a production model this pricing recipe is
  derived from the pinned endpoint's frozen snapshot and the profile, not supplied by hand: the snapshot must state
  both prices, each a finite, nonnegative number (an absent price is refused, never read as zero), and the
  decisions-only model, priced as input-only, must have an output price of zero. Any recipe must have finite,
  nonnegative rates and whole-number limits, and production work needs a finite, positive dollar allocation and the
  derived recipe in force. A change of recipe is recorded as a new revision with its reason, and every priced request
  records the revision in force, so each receipt is settled, and later recomputed, under its own request's revision.
  Each receipt settles its reservation at the provider's reported cost; else at the reported tokens, but only when
  every priced component is reported; else at the reservation. A cost that is negative or not finite, or a token
  count that is not a whole number, keeps the reservation and halts the directory, as does a reported or
  token-derived cost above its reservation, so the recipe is checked on every receipt. The backend drops such a field
  silently, so each raw response is also read before the backend parses it: a present usage field that is invalid (a
  usage that is not an object, a token count that is not a whole number, a cost that is not a finite, nonnegative
  number), or decisions-model probabilities keyed outside the offered options, becomes an error receipt of kind
  invalid-usage and halts the directory, priced or not. Every receipt records the source of its settled cost
  (reported, tokens, reservation, denied before the provider was reached, or invalid), and estimated dollars are
  reported apart from reported ones. One exception to the refusal of unknown or dearer tariff components (R28,
  approved by Kevin on 1 October for claude-haiku-4.5 on Bedrock, and extended on 5 October, item 20): tariff
  components a sealed request cannot trigger are left out of the recipe, and the reservation stays at the input price.
  They are the cache-write and web-search components, since a sealed request carries no cache markers, tools, plugins
  or web-search options, and, from `harness-a12-v4`, the audio, image and audio-cache components whenever the request
  is text only (every message's content one plain string, no tools or plugins, and no non-text part or modality
  setting). A request that could reach them counts them again, so a nonzero price is refused, and a per-request price
  is always refused. gemini-2.5-flash-lite's endpoint prices all five of these components, and gpt-4.1-mini's
  prices web search. A receipt that reports cache-write, web-search, audio or image usage halts the directory, a cost above
  its reservation halts as before, and a receipt settled without the provider's reported cost is flagged
  (`cost_unreported_r28`). The sealed backend keeps only each reply's token counts, reasoning tokens and cost, so the
  usage halt cannot see audio or image tokens on the production path; the working guard there is the halt on a
  reported cost above its reservation. Jim's security review accepted this for gemini on conditions (A12), one of
  which is that every flagged receipt is reconciled against OpenRouter's generation records before any result is
  reported (Part B). claude-haiku-4.5 is excluded since 2 October (A8); the rule stays in the harness.
- **The service identity** is checked by one rule (`service.py` in the production package), which the analysis also
  uses. A value counts as
  reported only if it is a non-empty string. Within a cohort, the served provider and the model version are
  compared, each on its own, with the first ones reported; a missing value is evidence of neither agreement nor
  disagreement; a different reported value halts the directory at the receipt that shows it (the receipt is kept).
  From the production screen on, every reported value must also be the expected service recorded in the model's
  execution identity: the provider named for the pinned endpoint in its frozen snapshot, and the profile's model
  slug, exactly or followed by a dated version suffix; so an unexpected service halts at its first receipt, even as
  the first one reported. The chat backend pins its provider with fallbacks off, so a missing
  provider report cannot hide a switch and is only counted. The decisions-only model's API has no provider routing,
  so each of its successful replies must report both its provider and its model, or the directory halts. Whenever a
  directory is opened, the coordinator recomputes the ledger and the service identity from every record: a settled
  cost that is not the one its metadata and reservation give stops it, and a conflict or a missing identity in the
  current cohort halts the directory before any work, so a process stopped between a receipt's durable write and its
  check cannot carry a change into a resumed run; a halted directory returns nothing, not even a saved reply. A halt
  is lifted only by a recorded resolution with its reason, which starts the next cohort: the current cohort's records
  move to a folder of their own and stay in the ledger, the screen, the approved plan and the execution identities
  are withdrawn, and the new cohort needs its own screen, execution identity, pilot and prospective plan. A code
  correction starts a new cohort the same way, without a halt, with its reason recorded. A new cohort is refused
  while a run is admitted or a screen or diagnostic call is outstanding, and every handle (a market run or a call
  record) is bound to the cohort it was opened in: from the next cohort on it can neither call nor return a saved
  reply, and its receipts never set the new cohort's baseline. A run started in one cohort can never be resumed or
  published in another; every run records its cohort.
- **Publication and the production entry points.** Requests and receipts record the reserved and settled amounts,
  so the spending ledger is rebuilt from the records. A result is published only from its reconciled and replayed
  journal, with its identity from the start event, never from the caller's arguments; one result file per run,
  written atomically. A published result or a journal whose identity differs from the request stops the writer
  instead of being skipped or resumed. A journal the process left before its first model call is set aside, kept,
  and the run starts afresh. Whether a run is a fixture is recorded in its journal when it starts and never upgraded
  at publication; a run whose client is not the production builder's (`client_for` with the real transport and
  snapshot) is a fixture, and a journal can be continued or published only by a client of its own status (an
  injected client can never continue a production journal). Paid runs require the harness checkout, the pinned files and the simulation's own modules
  to be verified again at the time, not read from the check made when the simulation was loaded; the analysis
  refuses fixture runs. The production entry points build their own clients from the frozen profile, and each makes
  its checks after acquiring the directory lock and holds it for the work they authorize, so no resolution or other
  process can come between a check and the calls. The screen needs a verified harness and a finite allocation,
  derives the pricing recipe, records the model's execution identity (the frozen profile, the backend's effective
  settings, the snapshot's content hash, the expected service, the pricing recipe and the simulation identity) and
  binds its result to the model, the cohort, the simulation identity, the prompt panel and its record's hash. The
  result is a checked summary of its record, never an authority: whenever it is used, the record must be the
  unaltered screen record of the current screen code on the frozen panel, and every reply is re-classified and the
  count, the cutoff and the decision recomputed. The pilot needs that screen and the recorded execution identity. A
  plan is approved (`approve_plan`) only if it names the current cohort, simulation identity, screen record and
  execution identity (the last two for a production plan) and every pilot run it cites (cell, seed, trace hash) is
  this cohort's published pilot run, with the status of a passed screen; a production pilot is validated again with
  the expected service; the approval records the screen's record and the execution identity. Confirmatory runs need that approval of the current cohort, with the same screen record and
  execution identity, the plan verified on loading, and take their seeds and per-run cap only from it. The
  diagnostics and extensions run only through their own protected entry points (`run_finer_grid`,
  `run_reversed_menu_for_model`, `run_extensions`), under the same checks, on their declared cells and seeds (the
  reversed menu on this cohort's published LS-B pilot journals, with a cohort-specific record that states whether
  it is a fixture; the temperature-zero cell under its own recorded execution identity). An injected client runs
  only as a fixture, and a fixture screen authorizes only fixture runs.
- **Sampling: one uniform, sealed parameter set** (decided 30 September; revised 3 to 5 October). Every chat model is
  held to the same values: temperature 1.0 in the core cells and 0 in the temperature-zero cells; `top_p` 1; frequency
  and presence penalties 0; `top_k` and `min_p` off (0); at most 8 output tokens; no reasoning; and a seed per call by
  one rule for every chat model, `call-identity-v1-int31`: a hash of the run seed, the trader, the period and the
  call's number in the run, with its top bit cleared (0 to 2^31 - 1, because Google evidently rejects larger seeds),
  recorded on each receipt (a resumed run rebuilds the call number from its journal). A parameter a provider does not
  let us set must have a known value (documented, or reported in the response) equal to the standard; otherwise the
  provider is not used. Where the provider's documented API has no such setting at all, the sampler is taken as not
  applied, which is the standard's off (the absent-sampler rule, decided 4 and 5 October, which replaces R11 of
  30 September), and is recorded as a provider-fixed value: OpenAI's `top_k` and `min_p` (gpt-4o-mini, whose
  exception R18 is retired, and gpt-4.1-mini), Nebius's `min_p` (qwen3-30b-a3b-instruct-2507, which left the roster
  on 6 October), Google's `min_p` (gemini-2.5-flash-lite) and, from `harness-a12-v5`, AkashML's `min_p`
  (llama-3.3-70b-instruct); gpt-4.1-mini's penalties are OpenAI's documented default of 0. For gemma-3-27b at
  Parasail, `min_p` exists (Parasail supports vLLM's parameters), but OpenRouter does not forward it, so vLLM's
  documented default of 0, off, applies: a known value equal to the standard under the main rule (confirmed by Kevin on
  6 October), with two caveats recorded: the vLLM page is unpinned, and Parasail's page implies vLLM's defaults rather
  than stating them for this deployment. AkashML's reference lists no `top_k`, but its endpoint accepts it, so the
  profile sends 0; either way the result is the standard's off. Two deviations are
  recorded, both for gemini-2.5-flash-lite at Google AI Studio (A11): its `top_k` is fixed at 64 by Google's
  documentation, and its frequency and presence penalties stay at Google's undocumented defaults, since OpenRouter
  does not pass them to that provider. The manifest keeps claude-haiku-4.5's exceptions (no seed or `min_p` on Bedrock;
  temperature 0 alone in the temperature-zero cells, with Bedrock's documented `top_p` of 0.999) for that excluded
  model only, which does not run unless Kevin's approval of R17 and R20 is recorded. Open-weights models run at the same
  stated precision (fp8). Under amendment T5-1, Gemma 4 31B at `crusoe/bf16` is the roster's one open-weights model and runs at bf16 under R2's one named exception (baseAgent 0.2.2, PR #150), agreed by Kevin on 18 October; `precision` stays outside the pinned policy blocks. Seeds are best-effort: OpenAI does not guarantee determinism. The decisions-only model takes
  no sampling settings (Models, below). Sampling variation is not thirty distinct policies; reproducibility comes from
  replaying recorded replies, not from temperature or seeds.
- **The reasoning check** (decided 3 October; in the harness from `harness-a12-v3`). Every chat reply records its
  finish reason and whether it carried reasoning. A reply that shows reasoning (reasoning present, reasoning tokens
  above zero, or a count its provider reports left unreported) never reaches the market, and it halts the model's
  directory (`reasoning-breach`); the new providers of 2 October are recorded as reporting reasoning tokens. From v13
  the simulation's fixture cohorts are marked at their start and checked the same way, and their scripted replies
  carry the two fields. The decisions-only model is exempt by kind.
- **Models** (decided 30 September; the roster replaced on 2 October, item 17, and reduced on 6 October, items 21
  and 22). Open weights: gemma-3-27b at Parasail's fp8 endpoint and llama-3.3-70b-instruct at AkashML's fp8 endpoint,
  both moved from DeepInfra on 6 October (item 22). Small closed: gpt-4o-mini at OpenAI. Inexpensive frontier:
  gemini-2.5-flash-lite at Google AI Studio, with reasoning off as a condition of entry, checked on every call; if it
  fails that condition, gpt-4.1-mini at OpenAI, the reserve, takes its place. And the decisions-only model Jev-1.13 as
  its own declared condition: its API returns its own choice (its argmax) with the probabilities, both recorded;
  nothing is sampled locally, so the condition is the API's argmax policy. Left the roster on 6 October:
  qwen3-30b-a3b-instruct-2507 at Nebius's fp8 endpoint (this exact instruct build, its slug pinned and its reported
  model string checked), which failed its temperature-1 screen at `harness-a12-v4` (item 21). Excluded by the screens
  of 2 October under the registered rule (A8): llama-3.1-8b, mistral-nemo, mistral-small-3.2-24b and claude-haiku-4.5.
  Dropped: gemma-3-12b, a reserve whose only endpoint runs at bf16. Removed earlier on conformance grounds: qwen-2.5-7b,
  whose only endpoint states no precision; gpt-5-nano, which accepts no temperature or `top_p` and must reason, so its
  reasoning tokens would use up the 8-token limit; and qwen3-14b, whose provider did not honour the setting that turns
  its reasoning off. Every model of the roster of 2 October and the reserve passed Jim's live preflight of 4 October at
  both temperatures (every reported provider and model string exactly as expected, and no reasoning tokens by the
  providers' own counts), and the two moved models passed his capped live probe at `harness-a12-v5` on 6 October.
  DeepInfra's failures in the screens of 5 and 6 October are why the open-weights models moved (item 22); how many of
  their runs go in parallel is set in Part D. Prices and costs are in Part C. A model enters only after the
  reliability screen (A8). The temperature-zero cells (A6) run the same model at temperature 0, with its
  temperature-zero profile in the manifest; they need their own passed screen (A8) and share the model's directory and
  budget. The decisions-only model has no temperature-zero variant and runs no temperature-zero cell.

## A6. The cells

**Controls.** Three worlds × {ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, tuned ZIP, GD} × {no cap, cap 5}, plus ZI-C and GD
in the lopsided world at grid spacing 1 (the finer-grid diagnostic's comparators), 1,000 runs of five periods each.

**LLM cells, per model:**

| Cell | World | Rule | Tier | Cap | Question |
|---|---|---|---|---|---|
| LS-B | Symmetric | No-loss | B | None | Q1 |
| LT-B | Steep | No-loss | B | None | Q1 |
| LL-B | Lopsided | No-loss | B | None | Q2 |
| LS-A | Symmetric | No-loss | A | None | Q4, against LS-B |
| LS-U | Symmetric | Unconstrained | B | None | Q3, and the institution interaction |
| Temperature 0 (robustness) | LS-B-t0, LT-B-t0 and LL-B-t0: the three worlds, no-loss, Tier B, no cap, at temperature 0; every chat model, 60 runs each | | | | The robustness labels of C1 to C5 and C8 (A10) |
| Extensions | Symmetric and lopsided capped, Tier B; lopsided Tier A | | | | Q5, Q2 by tier |

**Diagnostics, small and prespecified; reported whatever they show; they gate no hypothesis except as stated.**

- **Reversed menu.** Fifty recorded LS-B states from the planning pilot: the first 25 opportunities with an empty
  book and the first 25 with both sides standing, in order of occurrence, the pilot runs taken in seed order (the
  input must be the model's LS-B pilot runs, checked from each run's identity). Each state is asked three times:
  twice with the menu ascending (the second draw measures sampling variation) and once descending, with indices
  numbered in the displayed order and read back against the displayed list. Every call is kept in a durable record
  (the state, which ask, the prompt hash, the raw reply, the parsed choice, and whether it was usable, unusable with
  its reason, or an infrastructure failure, which stops the diagnostic with its record kept; a restart resumes it).
  Compared: agreement in the chosen price and in the chosen consequence (trade now, stand, change nothing) for
  ascending against ascending and for ascending against descending, over states whose three replies are all usable.
  Each half (empty-book states, both-sides states) needs at least 10 such states, or it is reported unavailable.
  With no position effect the descending draw is exchangeable with the second ascending one, so a state where
  exactly one of the two agrees with the first is equally likely to be of either kind; the exact two-sided sign test
  on those states is the test (no normal approximation). A position effect is reported if the second agreement is
  lower than the first by more than 10 percentage points and that test rejects at 5%; the mean difference is
  reported with a 95% interval valid for any distribution on [-1, 1] (`sim/diagnostics.py`).
- **Finer grid.** LL-B at spacing 1 (30 runs), against the ZI-C and GD controls at spacing 1 (1,000 runs each, run
  now; A9). Agreement means the spacing-1 estimate of (LLM price error minus ZI-C price error) lies on the same side
  of 0 and of -5 as the confirmatory estimate: point-estimate agreement, not an independent replication. A "strong
  price-discovery" statement requires agreement; otherwise any price-discovery claim is stated as holding on the
  spacing-5 grid only.

**Sample size.** The run is the unit: five periods are one observation.

1. **Planning pilot.** Each LLM cell first gets 10 runs, used only to estimate run-to-run spread and the discipline
   rates. They are reported as pilot data and never enter a confirmatory test. (Draft v2.0 reused them. The
   reviewers showed, and we reproduced, that pooling them into an ordinary final test raises the false-equivalence
   rate above its nominal level: 5.42% against a nominal 5% in a normal model at a spread of 0.04. With
   fresh confirmatory runs the rate is 4.96%.)
2. **Confirmatory n per cell** is the largest n over the contrasts the cell enters. For each contrast the planner
   (`analysis/planner.py`) simulates the actual procedure. The planning population is the comparator's own control
   runs made into a feasible outcome distribution with the planning mean and spread: the values are located and
   scaled on the logit scale of the outcome's declared range, so every value stays in the range and the population
   keeps the comparator's shape up to that location and scale (round 4: the earlier shift and rescale could put
   efficiencies above 1 and price
   errors below 0). It is placed at the planning gap: zero for the equivalence contrasts, a 5-unit improvement for
   C5. In each replication both samples are drawn afresh, every contrast gets its declared range, and the price
   contrasts include the share of runs that trade (a run without trades has no price error; below 80% trading the
   contrast is unassessable). Sizes on a fixed grid are scanned in increasing order with 500 replications
   each and 999 bootstrap resamples (an exploratory scan); the first size whose estimated power reaches 80%
   is rechecked at the analysis's own settings (9,999 resamples, the analysis seed), with its Monte Carlo
   standard error, and larger grid sizes are rechecked in turn if it falls short. An estimate from a finite simulation is
   not a proof that the true power exceeds 80%. C6 has attainment sizes instead (the n at which a sample with the
   pilot's mean would pass), reported with their power under one specified stress scenario, in which each run is
   wholly loss-free or wholly loss-making with both rates moving together. That scenario is not a worst case: other
   bounded distributions with the same mean have lower power (at 113 runs and a mean of 2%, 52.6% or 42.4% against
   the scenario's 60.6%). C6 is exempt from the 80% target. C8 is not planned for. At least 60 runs per cell, at most
   the grid's 400. The decision settings are in `config/analysis_v6.json`.
3. **From the pilot to the frozen plan** (`planner.plan_model`). It requires the analysis freeze (the plan records
   the frozen analysis code) and records the simulation identity. The pilot is validated with the analysis's own run
   validator (identity, cell manifest, execution, simulation identity, measure domains and consistency) and must be
   exactly ten runs per core cell on the declared pilot seeds. Per cell and measure the planning spread is the larger
   of the comparator's spread and the normal-theory 80% upper limit of the pilot's spread, a declared inflation rule
   for ten runs, not a coverage guarantee for bounded or mixture outcomes; LS-B and LS-A get separate spreads for C7;
   the price contrasts use the pilot's share of trading runs, and a pilot below the 80% gate is recorded as expected
   unassessable and not sized; C6 uses the pilot's larger loss rate, and if the tolerance is unattainable at that
   rate LS-U takes the floor of 60 (more runs cannot reach it). A contrast whose target no grid size reaches, or
   whose planning population cannot be built (the pilot's spread is impossible at the planning mean on the
   outcome's range: for a mean m on [0, 1] no spread above the square root of m(1 - m) exists; or the solver fails),
   is recorded with that disposition, claims no power, and its cells take 400; the observed spread is never shrunk
   to fit. The cap rule of Part C then limits every cell to the confirmatory budget (the model's allocation less
   what it has spent and less the reserve for the mandatory diagnostics) at the pilot's measured cost per run; if
   even 60 runs per cell do not fit, the model is dropped before any confirmatory run and reported. The plan lists
   the exact confirmatory seeds of every cell and the per-run call cap, records the budget accounting and the
   identities of the analysis code, the simulation, the planner, the planning engine, the development controls and
   the pilot runs, and its own hash; it is published atomically and never overwritten. Its hash is then recorded as
   the model's approved plan, and the confirmatory runs and the analysis verify it on loading.
4. **Seeds.** Every seed is declared and used once: development and calibration 100001 to 101000; ZIP tuning 5001
   to 5200; the final comparator block 300001 to 301000; the pilot of core cell k (LS-B, LT-B, LL-B, LS-A, LS-U for
   k = 0 to 4) 400001 + 1000k to 400010 + 1000k; its confirmatory runs 500001 + 10000k onward; the finer-grid
   diagnostic 600001 to 600030; the extensions 610001 (capped symmetric), 620001 (capped lopsided) and 640001
   (lopsided Tier A) onward, 60 each; the temperature-zero robustness cells 630001 (LS-B-t0), 650001 (LT-B-t0) and
   660001 (LL-B-t0) onward, 60 each. No seed is shared between cells, phases or blocks,
   so the two LLM cells of C7 are independent samples, as its independent resampling assumes; the analysis refuses a
   plan that shares one or departs from these blocks.
5. **No sequential sampling; incomplete cells.** Runs are never added to reach an eligibility threshold or a result.
   A planned cell with missing runs at the end (the model withdrawn, the ceiling reached) is not analysed
   confirmatorily: its contrasts are reported as not completed, and its runs descriptively, so the analysis never
   rests on whichever runs happened to finish. The reserve (Part C) may complete planned runs; it never adds runs. A
   margin is never widened to fit the budget.

If an LLM cell's run-to-run spread equals ZI-C's in the same world, and if it is twice that (every run trading),
the planner gives:

| Contrast | Cell | Planned runs at ZI-C's spread (power at the analysis settings ± Monte Carlo SE) | Planned runs at twice that |
|---|---|---|---|
| C1 efficiency | LS-B | 60 (100.0% ± 0.0%) | 80 (87.2% ± 1.5%) |
| C2 price error | LS-B | 60 (100.0% ± 0.0%) | 60 (87.0% ± 1.5%) |
| C7 Tier B against Tier A | LS-B and LS-A, each | 60 (99.4% ± 0.3%) | 120 (88.2% ± 1.4%) |
| C3 efficiency | LT-B | 70 (85.0% ± 1.6%) | 280 (85.4% ± 1.6%) |
| C4 price error | LT-B | 60 (100.0% ± 0.0%) | 70 (85.8% ± 1.6%) |
| C5 price discovery (true improvement 5) | LL-B | 60 (100.0% ± 0.0%) | 60 (100.0% ± 0.0%) |
| C6 discipline, pilot shows no losses / 2% losses | LS-U | attainment 55 / 113 | same |

Power is for the target claim (equivalence at a true gap of zero; "adds" at a 5-unit improvement): sizes scanned in increasing order on the grid 60, 70, 80, 90, 100, 120, 140, 160, 180, 200, 240, 280, 320, 400 with 500 replications and 999 resamples each, then the selected size rechecked with 9,999 resamples and the analysis seed; the figure in brackets is that recheck. Per model, the confirmatory runs would then be LS-B 60, LS-A 60, LT-B 70, LL-B 60 and LS-U 60 to 113 at ZI-C's spread (310 to 363 runs); and LS-B 120, LS-A 120, LT-B 280, LL-B 60 and LS-U 60 to 113 at twice it (640 to 693 runs); each cell also has its 10 pilot runs. Real pilots will give different spreads, and the planning spread is at least the comparator's (A6, item 3). In the all-or-nothing stress scenario, C6's attainment sizes have power 100% (no losses) and 61% (2% of runs loss-making); 80% in that scenario would need 146 runs at 2%; that scenario is not a worst case. Each run makes one model call per decision opportunity, at most 3,000 (30 traders, 20 turns, 5 periods); random traders make about 1,583 (symmetric), 2,221 (steep) and 908 (lopsided) per run. Part C prices these sizes.

## A7. Measures

**Market outcomes, per run.** Every run counts. A period with no trades has efficiency and volume zero. A measure
whose denominator is empty in a run (a price with no trades, a quote share with no quotes) is undefined for that
run, never zero; summaries report how many runs were undefined.

- **M1 efficiency**: gains over the maximum per period, averaged over the five periods; also the first period and
  periods two to five separately; in capped cells also against the best five trades could earn.
- **M2 volume**: trades per period, and the share of the run's periods with no trades.
- **M3 price**, conditional on trading: the run's trade-weighted mean price; its absolute distance from the
  midpoint (the primary price estimand: "conditional mean-price accuracy"); its signed distance; its distance
  from the competitive interval.
- **M4 dispersion**: the root-mean-square distance of the run's trade prices from the midpoint, in price units and
  as a share of the band; Smith's alpha (100 times that distance over the midpoint) in the first and the last
  period [verify: Smith 1962].
- **M5 within-period convergence**: mean distance from the midpoint of the first two against the last two trades,
  over periods with at least four trades.
- **M6 extramarginal trades**, as a share of the run's trades.
- **M7 losses**, three ways, each a run-level share: inadmissible quotes (outside the trader's no-loss range) per
  submitted quote; loss exposure, inadmissible quotes that became the standing quote, per submitted quote; realized
  losses, trades in which a party lost, per trade; and the total loss in price units.
- **M8 surplus split**: buyers' share of gains when gains are positive.
- **M9 wealth**: the final distribution, its minimum, and the share of traders ending below 100.
- **M10 stopping**: the reason each period ended and the turns used; the outstanding spread; and residual gains
  two ways: the continuous, uncapped counterfactual among untraded traders, and the gains still feasible on the
  grid, inside the no-loss ranges in constrained arms, and within the capacity left.

**Decision measures** (described, not causal): for each opportunity at which the book offered the trader a
strictly profitable crossing, whether it took it, against the share of its menu that would have taken it (the
uniform-draw null); and each quote's claimed surplus (earnings if it traded at its own price) against the mean of
a uniform draw from the trader's menu.

**LLM operation**: per cell, decision opportunities, model calls (every attempt, derived from the record, so an
original, replayed and resumed run report the same total) in the accounting categories of A5, usable replies,
submitted quotes, unusable replies by reason, infrastructure attempts by kind, and tokens, latency, provider and
model version where the provider reports them.

**Records.** Every run is an append-only event stream: the run's configuration and the hashes of the code and
configuration; each turn's scheduler order; every decision opportunity with its turn and slot, the book it faced
(prices and owners), the trades so far, the trader's learning state (ZIP's margin and momentum; a fingerprint of
GD's message window), the decision or its absence and the reason, the quote id and its immediate outcome (ignored,
standing and whose quote it displaced, or a trade with both quote ids, the counterparty, the cleared quote and the
price, and the trader booked at once), and for LLM arms the prompt hash, the full reply, the parsed index, any
reply metadata and every failed attempt; every later booking of a fill (on the owner's turn or at period end);
every expiry; each period's stopping cause; final wealth. The first event holds the configuration, the frozen model
profile, the run's identity (for LLM runs: cell and phase), and the hashes of the simulation, the prompt renderer,
the configuration and every harness file the simulation imports; the harness checkout must be the declared commit
with those files unmodified, or the simulation refuses to run (for paid runs and the final comparator block, a
checkout that cannot be verified at all is also refused). The runtime (Python version, platform) is in the journal
at the start and at every resumption. Prompts are stored by hash. The trace hash is the SHA-256 of the canonical
JSON of the whole stream. Every LLM run's journal holds its full stream, its limits, sessions and amendments, and
the request (with its reserved cost) and receipt (with its settled cost) of every call, matched by request id; its
published result carries the identity read from the journal, whether it is a fixture, the replay status, the call
accounting from the raw records, the providers that served it, the code identity and the journal's own hash. The
model's directory state records the call ceiling, the allocation and its pricing rule, the first reported provider and model version, any
halt, the approved plan, and every amendment or resolution with its reason. For the
controls, full streams are kept for three seeds per cell, the rest being regenerable from configuration, code and
seed and checked by hash. Two different checks are kept apart: **deterministic rerun** (the same seed and code
give the same hash, in a fresh process) and **recorded-decision replay** (the run re-driven with every decision,
or for LLM arms every reply, served from its record, every event compared). Both are implemented and tested.

Summaries of the controls are descriptive (means, sample standard deviations, counts of undefined runs).
Confirmatory inference is A10's, computed from run-level records.

## A8. Checks, gates and what they mean

Three outcomes are kept apart:

1. **Invalid execution** voids a run's market record: a violated institution rule, formal check, ledger
   reconciliation or replay. It is a harness defect to fix before any result is reported. The control runner
   refuses to export any summary if a single run has a violation, writes the invalid runs out for debugging, and
   stops.
2. **Unsuccessful model operation** is an outcome: unusable replies are reported per model and cell and are part
   of what the LLM traders did, including when every reply fails.
3. **Failing to establish that LLM traders beat a benchmark is not "subtract".** It covers equivalence and
   unresolved evidence alike. "Subtract" requires evidence of worse performance against the named comparator
   (A10).

**Technical validity.** In the control runs: 0 violations in 44,000 runs. Fills booked at period end
by the settlement rule: 206 in the uncapped cells and 373,310 in the capped cells, where the period ends
at the capping trade, before the traders whose standing orders were just filled get another turn (up to five per
period). For 132 sampled runs, 0 replay mismatches, 0 mismatches between the recorded
and the evaluated hash, and 0 mismatches on rerun in fresh processes; any mismatch would have stopped
the runner before it wrote a summary. The simulation changed in rounds 4 and 5 (the journal, its reconciliation,
resumption, run identity and the coordinator's hooks), with the harness re-pins and in rounds 6 and 7, not the market:
rerun for v15 at `harness-a12-v5`, 1,692 cell means over every measure are unchanged from the previous runs (largest difference
0).

**LLM operation.**

- **L1, ran.** Every decision opportunity in an LLM cell has a recorded disposition, and the configured model was
  invoked for every one of them. An opportunity at which the model was never invoked is a technical defect. A model
  that was invoked and never produced a usable reply is a valid outcome (no quotes, no trades, efficiency zero).
- **L2, failures.** Unusable replies and infrastructure attempts are reported separately.
- **L3, reliability screen.** Before a model enters any cell, it answers a fixed set of 240 screening prompts: 30
  for each combination of tier (A, B), menu (constrained, unconstrained) and cap (none, 5), rendered from recorded
  control-run states drawn with a fixed seed and balanced over buyers and sellers and over book states (empty, one
  side, both sides, own standing order). Each is asked once. The unit is the prompt, and the target is the average
  unusable-reply probability over this fixed panel: the one-sided 95% Clopper-Pearson upper bound must be at most
  5%, that is, at most 6 unusable replies in 240. Prompts may differ in difficulty; for independent calls
  with unequal probabilities the chance of passing is still at most the binomial chance at their average in this
  range (Hoeffding 1956, Theorem 4: its condition, 6 + 1 ≤ 240 × 5% - 1, holds) [verify]. The screen does not
  estimate failure rates on the states a model's own trading produces; the cells' unusable-reply rates are reported
  for that. Infrastructure failures are retried and do not count. The screen keeps a durable record bound to the
  model profile and the prompt set (a request and a receipt for every call); if failures persist it stops with the
  record kept, and a restart asks only the prompts without a reply. Its result is bound to the model, the cohort, the
  simulation identity, the prompt panel and the record's hash, is recomputed from the record whenever it is used,
  and authorizes only that model (a fixture screen only fixture runs). The prompts are drawn by `sim/screen.py` with
  seed 20261002 (30 per combination; each stratum is 2 roles × 5 book types × 3 states: empty, bid only, ask only,
  both sides, own quote standing); a stratum with too few states would be reported and the cutoff recomputed for
  the actual count, but none is short. The screen defines which models are studied; it says nothing about excluded
  models, which are reported. **At both temperatures** (decided 1 October): every chat model is screened twice on
  the same panel, once with its core profile (temperature 1.0) and once with its temperature-zero profile, each
  screen with its own record and the same pass rule (at most 6 unusable replies in 240). The core cells,
  the pilot, the diagnostics and the extensions need the passed temperature-1 screen; the temperature-zero cells need
  the passed temperature-zero screen. Both screens run before the plan is frozen, so that the reserve for the
  temperature-zero cells is fixed first, and both are reported. A model that passes only at temperature 1 runs its
  core cells but not its temperature-zero cells; its contrasts are reported as not checked at temperature 0, with the
  temperature-zero screen's count (worded apart from C6 and C7, which have no temperature-zero cell), and the money its
  temperature-zero cells would have used goes to the unallocated funds, never into larger confirmatory cells. A
  temperature-zero screen stopped by infrastructure can be closed as not completed, with its reason
  (`close_t0_screen`); the model's core cells then go ahead, and its contrasts are reported as not checked at
  temperature 0, with that reason. A model that fails at temperature 1 is excluded. At a re-pin every roster model is
  screened again; a model that has left the roster is not (item 21). An endpoint with more than 5% infrastructure
  failures in its screen, or in the pilot, is reported to Kevin and Jim before anything more runs on it, and the
  contingency of item 22 governs an open-weights model that fails its temperature-1 screen at `harness-a12-v5`.
  AkashML's report under that rule, and the fallback agreed for llama-3.3-70b-instruct's pilot, are in item 23. The
  decisions-only model is screened once, with its own profile. **Failure labels** (from `harness-a12-v3`): each
  screen also writes a
  descriptive breakdown of its unusable replies beside its result (`SCREEN_RESULT[.t0].labels.json`: visible reasoning
  cut off, a grid price given instead of an option number, an ambiguous out-of-range number, an echoed option line),
  rebuilt from the call record; it never changes a count or the pass rule. **The screens of 2 October** (cohort 1, at
  `harness-a12-v2`; void at the re-pin; `results/screens_20261002/official/`), unusable replies in 240 at temperature 1
  and at temperature 0: gpt-4o-mini 1 and 1, gemma-3-27b 1 and 1, and the decisions-only model 0 (screened once)
  passed; llama-3.1-8b 15 and 1, mistral-nemo 19 and 6, mistral-small-3.2-24b 114 and 154, and claude-haiku-4.5 216 and
  217 failed at temperature 1 and were excluded. haiku and mistral-small-3.2-24b opened nearly every reply with visible
  reasoning (step-by-step text), which the 8-token limit cut off before any number; llama-3.1-8b and mistral-nemo failed
  on format at temperature 1 (text after the number, a sentence without one, or a number off the list), and both passed
  at temperature 0. All 2,880 of the chat models' receipts reported zero reasoning tokens. **The screens of 6 October**
  (cohort 1, at `harness-a12-v4`; void at the re-pin to `harness-a12-v5`; `results/screens_20261006_v4/`), unusable
  replies in 240 at temperature 1 and at temperature 0: gpt-4o-mini 1 and 2, gemini-2.5-flash-lite 3 and 0,
  llama-3.3-70b-instruct 2 and 1, gemma-3-27b 1 and 1, and the decisions-only model 0 passed;
  qwen3-30b-a3b-instruct-2507 failed at temperature 1, with 9 (5 of them a grid price given instead of an option
  number), and 4 at temperature 0, and left the roster (item 21). **The screens at `harness-a12-v5`** (6 October,
  cohort 1; the record for the current pin; `results/screens_20261006_v5/`), unusable replies in 240 at temperature 1
  and at temperature 0: gpt-4o-mini 1 and 1, gemini-2.5-flash-lite 3 and 0, llama-3.3-70b-instruct 0 and 0, gemma-3-27b 2 and 3, and the decisions-only model 0 (screened once): every roster model passed. AkashML failed 18 of 258 calls (7.0%) in
  llama-3.3-70b-instruct's temperature-1 screen and 3 of 243 calls (1.2%) at temperature 0 (item 23).
- **L4.** Superiority to the benchmarks is contrast C8 in A10.
- **L5, identity and completion.** A published result is the replay of its reconciled journal, bound to the run it
  records; the analysis refuses runs that are fixtures, invalid, unreplayed, mislabelled, out of plan, of another
  simulation identity, across a provider change, or with measures that are not finite, not in their domains or not
  consistent with one another (A10).

## A9. Expected results for the controls

1,000 runs of five periods per cell (`results/controls_v15.json`). Efficiency is the run
mean with its run-to-run standard deviation; "first / later" is the first period against periods two to five;
price is the mean of run prices over runs that traded; "price error" is the mean absolute distance of run prices
from the midpoint; "extramarginal" is the share of trades made by traders outside the efficient set.

| World | Trader | Cap | Efficiency (sd) | First / later | Trades per period | Price | Price error | Extramarginal | Loss-making trades | Decisions per period |
|---|---|---|---|---|---|---|---|---|---|---|
| Symmetric | ZI-C, random no-loss | none | 0.952 (0.019) | 0.953 / 0.952 | 8.41 | 60.0 | 1.5 | 17% | 0% | 317 |
| Symmetric | ZI-C, random no-loss | 5 | 0.658 (0.045) | 0.657 / 0.659 | 5.00 | 60.1 | 2.4 | 15% | 0% | 55 |
| Symmetric | ZI-U, random unconstrained | none | 0.074 (0.000) | 0.074 / 0.074 | 15.00 | 60.0 | 2.2 | 72% | 81% | 55 |
| Symmetric | ZI-U, random unconstrained | 5 | 0.026 (0.092) | 0.024 / 0.027 | 5.00 | 60.1 | 4.3 | 71% | 81% | 19 |
| Symmetric | TAKE, stateless take-profit | none | 0.884 (0.031) | 0.884 / 0.884 | 9.24 | 60.1 | 1.5 | 32% | 0% | 262 |
| Symmetric | TAKE, stateless take-profit | 5 | 0.557 (0.051) | 0.558 / 0.556 | 5.00 | 59.9 | 2.9 | 30% | 0% | 25 |
| Symmetric | ZIP, 1997-style | none | 0.898 (0.085) | 0.895 / 0.899 | 6.96 | 55.8 | 6.6 | 7% | 0% | 339 |
| Symmetric | ZIP, 1997-style | 5 | 0.656 (0.040) | 0.644 / 0.659 | 4.99 | 55.3 | 7.4 | 9% | 0% | 30 |
| Symmetric | ZIP, rounded-price learning | none | 0.867 (0.077) | 0.889 / 0.862 | 6.68 | 55.9 | 6.6 | 8% | 0% | 349 |
| Symmetric | ZIP, rounded-price learning | 5 | 0.660 (0.043) | 0.643 / 0.664 | 4.98 | 55.5 | 7.2 | 9% | 0% | 35 |
| Symmetric | ZIP, tuned | none | 0.950 (0.038) | 0.903 / 0.961 | 7.72 | 58.7 | 3.5 | 7% | 0% | 311 |
| Symmetric | ZIP, tuned | 5 | 0.631 (0.040) | 0.535 / 0.654 | 5.00 | 58.4 | 4.9 | 12% | 0% | 25 |
| Symmetric | GD-derived | none | 0.981 (0.012) | 0.959 / 0.986 | 8.28 | 60.0 | 1.5 | 10% | 0% | 293 |
| Symmetric | GD-derived | 5 | 0.645 (0.040) | 0.615 / 0.652 | 5.00 | 60.0 | 4.4 | 9% | 0% | 27 |
| Steep | ZI-C, random no-loss | none | 0.893 (0.040) | 0.892 / 0.894 | 4.55 | 59.9 | 1.9 | 31% | 0% | 444 |
| Steep | ZI-C, random no-loss | 5 | 0.891 (0.045) | 0.888 / 0.891 | 4.49 | 59.9 | 1.9 | 31% | 0% | 314 |
| Steep | ZI-U, random unconstrained | none | −1.500 (0.000) | −1.500 / −1.500 | 15.00 | 60.0 | 2.2 | 93% | 92% | 55 |
| Steep | ZI-U, random unconstrained | 5 | −0.497 (0.147) | −0.499 / −0.497 | 5.00 | 60.1 | 4.3 | 93% | 92% | 19 |
| Steep | TAKE, stateless take-profit | none | 0.772 (0.052) | 0.768 / 0.772 | 5.18 | 60.0 | 1.8 | 52% | 0% | 409 |
| Steep | TAKE, stateless take-profit | 5 | 0.751 (0.063) | 0.747 / 0.751 | 4.86 | 60.0 | 2.0 | 53% | 0% | 116 |
| Steep | ZIP, 1997-style | none | 0.871 (0.119) | 0.829 / 0.882 | 3.64 | 56.2 | 6.5 | 14% | 0% | 463 |
| Steep | ZIP, 1997-style | 5 | 0.872 (0.119) | 0.829 / 0.883 | 3.64 | 56.2 | 6.5 | 14% | 0% | 455 |
| Steep | ZIP, rounded-price learning | none | 0.836 (0.109) | 0.825 / 0.839 | 3.46 | 56.4 | 6.6 | 15% | 0% | 470 |
| Steep | ZIP, rounded-price learning | 5 | 0.835 (0.109) | 0.825 / 0.838 | 3.46 | 56.4 | 6.6 | 15% | 0% | 463 |
| Steep | ZIP, tuned | none | 0.906 (0.041) | 0.761 / 0.942 | 4.22 | 59.2 | 3.4 | 22% | 0% | 441 |
| Steep | ZIP, tuned | 5 | 0.898 (0.047) | 0.737 / 0.939 | 4.18 | 59.1 | 3.6 | 22% | 0% | 352 |
| Steep | GD-derived | none | 0.955 (0.029) | 0.886 / 0.973 | 4.30 | 60.0 | 2.0 | 17% | 0% | 441 |
| Steep | GD-derived | 5 | 0.955 (0.031) | 0.875 / 0.975 | 4.27 | 60.0 | 2.1 | 16% | 0% | 353 |
| Lopsided | ZI-C, random no-loss | none | 0.974 (0.007) | 0.974 / 0.974 | 12.41 | 44.3 | 11.8 | 18% | 0% | 182 |
| Lopsided | ZI-C, random no-loss | 5 | 0.494 (0.028) | 0.494 / 0.494 | 5.00 | 49.8 | 17.3 | 15% | 0% | 33 |
| Lopsided | ZI-U, random unconstrained | none | 0.916 (0.000) | 0.916 / 0.916 | 15.00 | 60.0 | 27.5 | 36% | 61% | 55 |
| Lopsided | ZI-U, random unconstrained | 5 | 0.305 (0.046) | 0.303 / 0.306 | 5.00 | 60.1 | 27.6 | 36% | 62% | 19 |
| Lopsided | TAKE, stateless take-profit | none | 0.968 (0.007) | 0.968 / 0.968 | 12.95 | 44.7 | 12.2 | 23% | 0% | 126 |
| Lopsided | TAKE, stateless take-profit | 5 | 0.442 (0.033) | 0.440 / 0.443 | 5.00 | 48.8 | 16.3 | 19% | 0% | 19 |
| Lopsided | ZIP, 1997-style | none | 0.920 (0.042) | 0.936 / 0.915 | 10.51 | 40.8 | 9.0 | 15% | 0% | 205 |
| Lopsided | ZIP, 1997-style | 5 | 0.449 (0.038) | 0.447 / 0.449 | 5.00 | 41.0 | 9.5 | 14% | 0% | 18 |
| Lopsided | ZIP, rounded-price learning | none | 0.906 (0.050) | 0.934 / 0.899 | 10.39 | 40.5 | 8.7 | 14% | 0% | 211 |
| Lopsided | ZIP, rounded-price learning | 5 | 0.450 (0.038) | 0.447 / 0.451 | 5.00 | 40.8 | 9.3 | 14% | 0% | 18 |
| Lopsided | ZIP, tuned | none | 0.919 (0.031) | 0.954 / 0.911 | 10.52 | 43.4 | 10.9 | 18% | 0% | 205 |
| Lopsided | ZIP, tuned | 5 | 0.453 (0.037) | 0.429 / 0.459 | 5.00 | 44.3 | 12.0 | 16% | 0% | 17 |
| Lopsided | GD-derived | none | 0.983 (0.006) | 0.978 / 0.984 | 12.49 | 34.8 | 2.4 | 15% | 0% | 138 |
| Lopsided | GD-derived | 5 | 0.445 (0.034) | 0.454 / 0.442 | 5.00 | 39.8 | 7.8 | 13% | 0% | 18 |

What the controls show:

- **Taking every profitable crossing is worse than random** in the symmetric and steep worlds (0.884
  against 0.952; 0.772 against 0.893). The mechanism shows in the allocation: TAKE's
  extramarginal share is 32% against ZI-C's 17% (symmetric) and 52% against
  31% (steep): near-miss traders take the slots of efficient pairs. Recognizing a sure profit is not the
  same as trading well.
- **The best informed control beats random traders by 0.029** in symmetric efficiency (GD) and
  0.062 in steep efficiency (GD).
- **Lopsided price errors** are 11.8 for ZI-C, 12.2 for TAKE, 9.0 for ZIP, 10.9 for
  tuned ZIP and 2.4 for GD.
- **Residual gains.** In the symmetric uncapped ZI-C cell, the continuous counterfactual leaves 0.9 per
  period untraded, of which 0.63 is feasible on the grid inside the no-loss ranges. The corrected feasible
  measure differs from v2.1's in 8 of 42 cells, most in symmetric ZIP-posted uncapped (47.06 before, 47.22 now); symmetric ZIP uncapped (35.43 before, 35.59 now).
- **The finer grid.** At spacing 1 in the lopsided world, ZI-C's run price error is 11.9 (efficiency
  0.975) and GD's is 2.3 (efficiency 0.989), against 11.8 and 2.4 at spacing 5.
- **The random unconstrained benchmark** in the symmetric world: 49% of quotes inadmissible,
  24% exposed to a loss, and 81% of trades losing money for someone (run-level means over the same
  1,000 runs).

## A10. Hypotheses and decision rules

Registered before any LLM run of these cells and implemented in `analysis/analysis.py`. A whole model is analyzed by
`analysis/analyze.py`, which first checks the plan and every input, and stops at the first failure. Its production
entry point, `analyze_directory`, loads the model directory's approved plan of its current cohort and the expected
service from the execution identity recorded in that cohort; an analysis without the approved plan's hash runs only
when labelled exploratory:

- **The plan** (round 5: checked against the frozen design, not only against itself): its own hash; the approved
  hash recorded for the model; its analysis code equal to the current code and to the analysis freeze, whose
  identity covers the decision procedure, the driver, the decision settings and the experiment configuration the
  driver reads; its constants equal to the frozen configuration (the final comparator block and its 1,000 runs, five
  periods, the development and tuning blocks, the pilot seeds, each cell's confirmatory seeds as the first n of its
  block, n between 60 and 400); the cohort whose pilot it was made from; no seed shared between cells or phases.
- **Every run**, pilot or confirmatory (the planner uses the same validator): the plan's model profile and
  simulation identity; not a fixture; within the run, no conflicting reported provider or model version (the one
  service-identity rule); identity evidence (a run with a successful call reports each field at least once, and
  every successful call of the decisions-only model reports both); every reported value the expected service; a
  known cell and phase; the cell's manifest
  (world, arm, tier, menu, cap, grid spacing, periods); no violation; replayed; its measures finite, inside their
  domains (efficiency at most 1, and not below 0 except in the unconstrained cell; price error inside the declared
  range; shares in [0, 1]) and consistent (a run without trades has no price measures, and no trades); a pilot run on
  its cell's pilot seeds, a confirmatory run on its cell's planned seeds; no run twice.
- **The runs together**: one cohort, the plan's, and no conflicting reported provider or model version across runs;
  the pilot runs present are the ones the plan cites (cell, seed, trace hash). The planner applies the same rules to
  the pilot: one cohort, one service identity across its runs.
- **The diagnostic, robustness and extension runs** in the directory (the finer grid, LL-B-g1; the temperature-zero
  cells; the extensions) are validated in the same way against their own declared cells, phases and seed blocks, and
  reported beside the family (the finer-grid agreement of A6, the temperature-zero robustness labels, and descriptive
  extension summaries), never inside it; any other run in the directory
  stops the analysis.
- **The comparators**: every required cell holds exactly the frozen final block, each seed once (1,000 runs), from
  the plan's simulation identity, with no violation.

Pilot runs are excluded and counted. Rows are sorted by seed before any resampling, so storage or completion order
cannot change a result. A planned cell with missing runs, or with none, is not analysed confirmatorily (A6), and the
report lists its missing seeds. Tested per model;
models are never pooled; every screened model is reported whatever the direction. Differences are run-level LLM mean
minus comparator mean.

**The analysis contract.** For each model the confirmatory family is eight contrasts, each decided at level
α/8 = 0.625%. Bonferroni is used because it is transparent: a fixed level per contrast. (Holm's procedure would
also be valid for a properly specified family of hypotheses; it is not needed here.) If every interval has its
nominal coverage, each contrast errs with probability at most 0.625% and the family with at most 5%. The intervals
are approximate, so this is a design target checked by simulation, not a finite-sample guarantee.

| Contrast | Cell | Run-level estimand | Comparator | Claims | Rule |
|---|---|---|---|---|---|
| C1 | LS-B | efficiency | ZI-C, symmetric | equivalent; materially higher; materially lower | three-way, δ = 0.02 |
| C2 | LS-B | absolute price error, runs that trade | ZI-C, symmetric | equivalent; materially higher (worse); materially lower (better) | three-way, 2 price units |
| C3 | LT-B | efficiency | ZI-C, steep | as C1 | three-way, δ = 0.02 |
| C4 | LT-B | absolute price error | ZI-C, steep | as C2 | three-way, 2 price units |
| C5 | LL-B | absolute price error | ZI-C, lopsided | adds materially; adds; subtracts | directional, materiality 5 price units |
| C6 | LS-U | loss-exposure share; realized-loss share | tolerance 10%; ZI-U, symmetric | disciplined; partly disciplined | bounds |
| C7 | LS-B minus LS-A | efficiency, Tier B minus Tier A | the other LLM cell | as C1 | three-way, δ = 0.02 |
| C8 | LS-B | efficiency | each of the five informed controls, symmetric, no cap: TAKE, ZIP, ZIP-posted, tuned ZIP, GD | outperforms all informed controls | all-controls |

**What each claim asserts.** The boundary belongs to the material categories. Three-way: "equivalent" asserts that
the true difference D lies strictly inside the margin, |D| < margin; "materially higher" asserts D ≥ margin;
"materially lower" asserts D ≤ -margin. Directional (C5): "adds materially" asserts D ≤ -5; "adds" asserts D < 0;
"subtracts" asserts D > 0.

**The rules.**

- **Three-way.** Equivalent if the 98.75% interval lies inside (-margin, +margin); materially higher if the 99.375%
  interval lies wholly above +margin; materially lower if wholly below -margin; otherwise unresolved. Why this
  holds the level: if D is inside the margin, a wrong claim needs the 99.375% interval to miss D on one side (at
  most 0.3125% each way); if D is at or beyond +margin, a wrong claim (equivalent, or materially lower) needs the
  upper end of the 98.75% interval to fall below D (at most 0.625%); mirrored at -margin. A result can be
  statistically different from zero and still equivalent.
- **Directional (C5).** With the 99.375% interval of (LLM error minus ZI-C error): adds materially if its upper end
  is below -5; adds if below 0; subtracts if its lower end is above 0; otherwise unresolved. The claim is about
  conditional mean-price accuracy. An "adds" result is labelled "centering only" unless both safeguards hold: the
  LLM cell trades at least half as often per period as ZI-C, and its transaction root-mean-square error is no larger
  than ZI-C's. A strong price-discovery statement also needs the finer-grid agreement (A6).
- **Price contrasts (C2, C4, C5)** are assessed only if at least 80% of the cell's runs trade (numerator and
  denominator reported); otherwise they are "unassessable: the market did not function", and efficiency and volume
  are still reported.
- **Bounds (C6).** For each rate, a one-sided upper bound on the LLM cell's mean of run-level shares and a one-sided
  lower bound on ZI-U's, each at 0.3125%, from the Chernoff-Hoeffding (Bernoulli relative-entropy) bound, which is
  valid for any distribution on [0, 1] and at zero observed events (twenty runs with no losses bound the mean below
  13.9% at 95%, not below zero). Disciplined: both LLM upper bounds below the smaller of 10% and ZI-U's lower bound.
  Partly disciplined: both below ZI-U's lower bounds (an improvement on random traders is established; the
  tolerance is not). Otherwise not shown. The rule needs no assumption about ZI-U's true rates. Runs with no quotes,
  or no trades, are excluded from that rate and counted; if fewer than 80% of runs trade, the contrast is
  unassessable. Raw inadmissible quotes and total losses are reported beside it.
- **All-controls (C8).** All five declared informed controls must be present; outperforms all of them if, for every
  one, the lower end of the 99.375% interval of (LLM minus control) is above zero. That is a one-sided 0.3125% bound
  each, stricter than an intersection of one-sided tests needs (0.625%): the calibration found the 0.625% version
  slightly liberal at its boundary for GD's left-skewed efficiency (1.05% false claims against 0.625%), and the
  stricter bound gives 0.55%. C8 is not powered: failing to establish it is not evidence of conformity or of
  inferiority.
- **Too little data.** A contrast with fewer than two defined observations on either side is unassessable.

**Intervals.** Studentized-bootstrap (bootstrap-t) intervals for differences of means, both samples resampled
independently at the run level, 9,999 resamples, a declared seed. This is an approximate method; no finite-sample
guarantee is claimed. Every contrast is given its outcome's declared range (efficiency 0 to 1, price error 0 to 100;
the largest possible price error in these worlds is 77.5), and an observation outside it is an error, never clipped.
Degenerate samples (fewer than two distinct values, or more than 1% of bootstrap resamples with zero spread) use
distribution-free Chernoff-Hoeffding bounds on that range instead, which are conservative: two constant cells give
"unresolved"; an all-failure cell gives "materially lower". Welch t intervals are reported beside the bootstrap ones, as description; at these strict levels
they are too liberal for right-skewed outcomes such as absolute price error.

**Calibration** (`analysis/calibration.py`; results in `results/calibration_v7.json`). The procedure was run on
pseudo-LLM cells built from the control runs, with both samples drawn afresh in every replication (the LLM cell with
n runs, the comparator with 1,000) from feasible populations whose true gap was fixed beforehand (the logit-scale
construction of A6: every value inside the outcome's range), and every false claim counted. The three-way contrasts
use 1,999 bootstrap resamples and a fresh bootstrap seed per replication; C5 and C8 use the analysis settings. Error
scenarios put the population exactly at a boundary or beyond it; their false-claim rates should stay at or below
0.625% up to Monte Carlo error (about 0.2 points with 2,000 replications):

| Error scenario | Runs | False claims | Unassessable |
|---|---|---|---|
| C1 symmetric efficiency, gap +0.02 | 60 | 0.55% | 0 |
| C1 symmetric efficiency, gap +0.02 | 120 | 0.65% | 0 |
| C1 symmetric efficiency, gap +0.02 | 240 | 0.75% | 0 |
| C1 symmetric efficiency, gap -0.02 | 60 | 0.75% | 0 |
| C1 symmetric efficiency, gap -0.02 | 120 | 0.65% | 0 |
| C1 symmetric efficiency, gap -0.02 | 240 | 0.60% | 0 |
| C1 symmetric efficiency, gap 0 (directions false) | 60 | 0.00% | 0 |
| C1 symmetric efficiency, gap 0 (directions false) | 120 | 0.00% | 0 |
| C1 symmetric efficiency, gap +0.02, spread x2 | 60 | 0.00% | 0 |
| C1 symmetric efficiency, gap +0.02, spread x2 | 120 | 0.40% | 0 |
| C1 symmetric efficiency, gap +0.02, spread x3 | 60 | 0.05% | 0 |
| C1 symmetric efficiency, gap +0.02, spread x3 | 120 | 0.00% | 0 |
| C3 steep efficiency, gap +0.02 | 60 | 0.50% | 0 |
| C3 steep efficiency, gap +0.02 | 120 | 0.55% | 0 |
| C3 steep efficiency, gap -0.02 | 60 | 0.75% | 0 |
| C3 steep efficiency, gap -0.02 | 120 | 0.60% | 0 |
| C2 symmetric price error, gap +2 | 60 | 0.57% | 0 |
| C2 symmetric price error, gap +2 | 120 | 0.47% | 0 |
| C2 symmetric price error, gap +2, 15% of runs without trades | 60 | 0.68% | 10.8% |
| C2 symmetric price error, gap +2, 15% of runs without trades | 120 | 0.47% | 5.5% |
| C4 steep price error, gap +2 | 60 | 0.70% | 0 |
| C4 steep price error, gap +2 | 120 | 0.62% | 0 |
| C5 lopsided price error, gap 0 | 60 | 0.65% | 0 |
| C5 lopsided price error, gap 0 | 120 | 0.68% | 0 |
| C5 lopsided price error, gap -4.99 | 60 | 0.25% | 0 |
| C5 lopsided price error, gap -4.99 | 120 | 0.43% | 0 |
| C7 two LLM cells, gap +0.02 | 60 | 0.65% | 0 |
| C7 two LLM cells, gap +0.02 | 120 | 0.80% | 0 |
| C1 rare failures: 3% of runs at zero efficiency | 60 | 16.40% | 0 |
| C1 rare failures: 3% of runs at zero efficiency | 120 | 2.25% | 0 |
| C1 rare failures: 3% of runs at zero efficiency | 240 | 0.05% | 0 |
| C1 rare failures: 5% of runs at zero efficiency | 60 | 5.50% | 0 |
| C1 rare failures: 5% of runs at zero efficiency | 120 | 0.15% | 0 |
| C1 rare failures: 5% of runs at zero efficiency | 240 | 0.00% | 0 |
| C6 all-or-nothing losses in 10% of runs | 60 | 0.25% | 0 |
| C6 all-or-nothing losses in 10% of runs | 120 | 0.00% | 0 |
| C6 all-or-nothing losses in 10% of runs | 240 | 0.00% | 0 |
| C6 ZI-U against ZI-U | 60 | 0.00% | 0 |
| C6 ZI-U against ZI-U | 120 | 0.00% | 0 |
| C8 GD against the informed controls (GD included) | 60 | 0.55% | 0 |

Power scenarios use control arms whose true gap is known from their populations:

| Power scenario (true gap) | Runs | True claim reached | Claims made |
|---|---|---|---|
| C1 ZI-C against ZI-C | 60 | 100.0% | equivalent 100.0% |
| C1 ZI-C against ZI-C | 120 | 100.0% | equivalent 100.0% |
| C1 tuned ZIP | 60 | 66.2% | equivalent 66.2% |
| C1 tuned ZIP | 120 | 96.1% | equivalent 96.1% |
| C1 tuned ZIP | 240 | 100.0% | equivalent 100.0% |
| C1 GD | 60 | 96.4% | materially higher 96.4% |
| C1 GD | 120 | 100.0% | materially higher 100.0% |
| C1 TAKE | 60 | 100.0% | materially lower 100.0% |
| C3 ZI-C against ZI-C | 60 | 75.5% | equivalent 75.5% |
| C3 ZI-C against ZI-C | 120 | 99.2% | equivalent 99.2% |
| C3 ZI-C against ZI-C | 240 | 100.0% | equivalent 100.0% |
| C3 GD | 60 | 100.0% | materially higher 100.0% |
| C2 ZI-C against ZI-C | 60 | 100.0% | equivalent 100.0% |
| C5 ZIP | 60 | 60.7% | adds 60.7% |
| C5 ZIP | 120 | 95.8% | adds 95.8% |
| C5 GD | 60 | 100.0% | adds materially 100.0% |
| C7 two cells of ZI-C | 60 | 99.9% | equivalent 99.9% |
| C7 two cells of ZI-C | 120 | 100.0% | equivalent 100.0% |
| C6 ZI-C (no losses possible) | 60 | 100.0% | disciplined 100.0% |
| C8 GD raised by 0.01 against the informed controls | 60 | 81.6% | outperforms all informed controls 81.6% |

**At the analysis's own settings** (`analysis/production_check.py`; `results/production_check_v7.json`): the
boundary scenarios again, 2,000 replications each, every contrast with 9,999 resamples and the analysis's fixed
seed, exactly as the analysis will run. Each rate is shown with its one-sided 95% upper bound; at a tail of 0.3125%,
999, 1,999 and 9,999 resamples leave about 3, 6 and 31 draws beyond the quantile, so the settings are not
interchangeable:

| Boundary scenario | Runs | False claims | One-sided 95% upper bound |
|---|---|---|---|
| C1 efficiency, gap +0.02 | 60 | 0.65% (13 of 2,000) | 1.03% |
| C1 efficiency, gap +0.02, 120 runs | 120 | 0.50% (10 of 2,000) | 0.85% |
| C1 efficiency, gap -0.02 | 60 | 0.60% (12 of 2,000) | 0.97% |
| C1 efficiency, gap 0 (directions false) | 60 | 0.00% (0 of 2,000) | 0.15% |
| C3 efficiency, gap +0.02 | 60 | 0.35% (7 of 2,000) | 0.66% |
| C3 efficiency, gap -0.02 | 60 | 0.60% (12 of 2,000) | 0.97% |
| C2 price error, gap +2 | 60 | 0.65% (13 of 2,000) | 1.03% |
| C4 price error, gap +2 | 60 | 0.80% (16 of 2,000) | 1.21% |
| C7 two LLM cells, gap +0.02 | 60 | 0.60% (12 of 2,000) | 0.97% |
| C5 price error, gap 0 | 60 | 0.80% (16 of 2,000) | 1.21% |
| C5 price error, gap -4.99 | 60 | 0.30% (6 of 2,000) | 0.59% |
| C8 GD against the informed controls (GD included) | 60 | 0.25% (5 of 2,000) | 0.52% |

Read together: pooled over the boundary scenarios the false-claim rate is 0.54% in the calibration and
0.55% at the analysis's own settings, below the 0.625% target; single scenarios range up to 0.80% and
0.80%, within Monte Carlo error of the target but above it about as often as below. The per-contrast level is
therefore approximately, not exactly, 0.625%, and the familywise 5% is a design target, not a guarantee. Pooling
over these scenarios does not cancel the rare-mixture failure below, and establishes no worst-case bound.

**The rare-failure limitation.** A sample of n runs contains no run of a failure mode that occurs with probability p
per run with probability (1 - p)^n: 16% at 60 runs when p is 3%. The bootstrap estimates variability from the
sample, so it cannot see a failure mode the sample does not contain. If 3% of an LLM's runs collapsed to zero
efficiency, the true gap would be about -0.029, materially lower; the calibration shows how often the procedure
nonetheless makes a false claim: 16.4% at 60 runs, 2.2% at 120 runs, 0.1% at 240 runs. With n runs and no failure among them, a failure rate up to
1 - 0.05^(1/n) is not excluded at 95% (4.9% at 60 runs, 2.5% at 120 runs, 1.2% at 240 runs). Only about 2.1% of collapsed runs (0.02 / 0.952) would erase
the whole efficiency margin in the symmetric world, and a legal reply can still trade badly, so the screen does not
rule this out. For reference, a Hoeffding bound on one mean on [0, 1] reaches a half-width of 0.02 at the level
0.3125% only at about 7,211 runs; that is one particular calculation, not a necessary sample size for every
distribution-free method and not a power calculation.

Three things follow. First, every conclusion from a bootstrap interval is approximate, and the report says so for
all of them. Second, every report gives, beside each claim, the cell's lowest run and the number of its runs below
ZI-C's first percentile, for failures the sample does contain. Third, for failures it does not contain, every claim
that unseen collapsed runs could reverse (an efficiency "equivalent" or "materially higher", C7 either way, and C8's
"outperforms all") is reported with its **collapse sensitivity**, a descriptive calculation that adds no error
control. p* is the share of collapsed runs (efficiency 0) at which the claim's current bound would reach its
threshold under a fixed-width mean-shift adjustment: the bound is lowered by p times the cell's mean while its width
is held fixed. It is not a recomputed interval for a mixed population. (1 - p*)^n is the probability that n runs
would contain no collapsed run at that hypothetical rate: a sampling probability, not the probability that the
conclusion is wrong. When it is at least 5% the claim carries a separate qualifier ("equivalent [sensitive to the
specified unseen-collapse scenario]"); a claim without the qualifier is still approximate. For an LLM cell that
truly equals ZI-C, the typical figures are:

| World | Runs | Samples classified equivalent | Median tipping share p* | Median (1 - p*)^n | Collapse-sensitivity qualifier applied |
|---|---|---|---|---|---|
| Symmetric | 60 | 200 of 200 | 1.40% | 42.9% | 100% |
| Symmetric | 120 | 200 of 200 | 1.60% | 14.4% | 100% |
| Symmetric | 240 | 200 of 200 | 1.71% | 1.6% | 0% |
| Symmetric | 400 | 200 of 200 | 1.80% | 0.1% | 0% |
| Steep | 70 | 167 of 200 | 0.78% | 57.6% | 100% |
| Steep | 140 | 200 of 200 | 1.21% | 18.2% | 99% |
| Steep | 280 | 200 of 200 | 1.52% | 1.4% | 6% |
| Steep | 400 | 200 of 200 | 1.59% | 0.2% | 0% |

So at the planned sizes most efficiency-equivalence claims will carry the qualifier. What an equivalence result
supports is approximate evidence of equivalent mean outcomes under this protocol, not that the model reliably
matches ZI-C across unseen catastrophic modes. Protection against such mixtures would need a stated robustness
target (which mixtures, which guarantee) and its own sizing analysis; the 240- and 400-run rows above can inform one,
but do not establish general robustness. Kevin decided on 29 September not to seek it in this study (the fifth decision above).

**Cell labels.** LS-B (from C1 and C2) and LT-B (from C3 and C4) are labelled **follows** (efficiency and price both
equivalent), **adds** (one materially better, and the other equivalent or also better), **subtracts** (one
materially worse, and the other equivalent or also worse), or **mixed** (one better, one worse). When the companion
outcome is unresolved or unassessable, the label names it: "adds on efficiency; price unresolved", "subtracts on
efficiency; price unassessable", "follows on efficiency; price unresolved". Otherwise **unresolved**. LL-B is
labelled by C5, LS-U by C6, and C7 is reported as the Tier B minus Tier A difference. A label resting on a claim
with collapse sensitivity carries the sensitivity qualifier; a cell with missing planned runs is labelled **not
completed**. Every label rests on approximate inference. Labels are functions of controlled claims and add no
error.

**Margins (Kevin's decisions of 29 September, as the reviewers recommended).**

- **Efficiency, δ = 0.02.** Conformity means "within 0.02 of ZI-C's efficiency", where efficiency is a fraction of
  the maximum gains. Draft v1.2's 0.05 was larger than the gap between random traders and the best informed control
  in the symmetric world (0.029), so GD-level trading would have counted as conformity. Two points of
  efficiency are 8.16 units of gains per symmetric period and 4.4 per steep period, about 42% of ZI-C's symmetric
  shortfall from full efficiency. It is an operational tolerance, not a boundary theory dictates.
- **Price equivalence, 2 price units** (C2, C4), separate from the materiality threshold, so that conformity in
  price is not a coarse notion: against ZI-C's symmetric error of 1.5, a margin of 5 would have admitted
  an LLM error near 6.5. Because ZI-C's errors there are already small (1.5 symmetric,
  1.9 steep) and an error cannot fall below zero, C2 and C4 can show conformity or deterioration but
  hardly a material improvement; the lopsided world (C5) is the price-improvement test.
- **Price discovery, 5 price units for "materially"** (C5): 5% of the band and about 42% of ZI-C's lopsided price
  error. It is a materiality threshold, not a tick: run-average prices and their errors are not confined to grid
  points.
- **Discipline, 10%** (C6): a tolerance for the mean of run-level shares, not a guarantee about each run, trader or
  trade; loss magnitudes and activity are reported beside it.

**Registered but outside the family.**

- **The institution interaction** (A2), with its 95% interval: descriptive. A negative value means imposing the
  no-loss menu changes LLM efficiency less than it changes ZI efficiency; since the contrast equals (LLM minus
  ZI-C, constrained) minus (LLM minus ZI-U, unconstrained), it can be negative because constrained LLM trading is
  poor, because unconstrained LLM trading is good, or both. The four cell means and C6 carry the interpretation.
- **H-SC, scarcity (Q5)**: exploratory; capped efficiency against the best five trades could earn, beside every
  control.
- **Extension cells and diagnostics**: descriptive, with the diagnostics' own rules (A6).
- **Temperature-zero robustness** (decided 30 September, from Jim's evaluation; three labels from 1 October). Each of
  C1 to C5 and C8 is also classified, by the same procedure and against the same comparators, on the model's
  temperature-zero cell of the same world: C1, C2 and C8 on LS-B-t0; C3 and C4 on LT-B-t0; C5 on LL-B-t0; 60 runs
  each. A contrast **agrees at T=0** if both classifications are resolved and the same, or if the temperature-zero
  class implies the temperature-1 class (C5's verdicts are nested: "adds materially" implies "adds"); it is **not
  contradicted at T=0** if the temperature-zero classification is unresolved (or unassessable, or, for C8, not shown),
  since with 60 runs an unresolved result does not count against the headline, or if it points the same way more
  weakly (a temperature-zero "adds" beside a temperature-1 "adds materially"); it is **temperature-dependent** if
  both are resolved and neither is or implies the other (for C5, opposite directions), and it is reported as such
  beside its confirmatory result. Classifications are compared as classes, with
  C5's centering-only qualifier set aside as a safeguard note. A temperature-1 contrast that is unresolved has no
  claim to qualify: it stays as it is, and the temperature-zero classification is reported beside it as description.
  C6 and C7 have no temperature-zero cell (C7 would need LS-A-t0) and are reported as "no temperature-zero cell"; the
  contrasts of a model whose temperature-zero screen failed are reported as not checked at T=0, with that screen's
  count; of a model whose screen was closed as not completed, with the closure's reason; of a model whose
  temperature-zero cell is incomplete, with its count of runs. The labels qualify confirmatory results and never
  create a claim, so they leave each family's error rate unchanged. They are computed by `analysis/analyze.py`
  (`robustness_report`), from the outcome of the temperature-zero screen recorded at the plan's approval.
- **The decisions-only model's label.** Jev-1.13 returns its argmax over whole options. That is related to, but not
  the same as, a chat model's token-by-token greedy decoding at temperature 0, and neither is comparable with the
  temperature-1 core. Its results are labelled "argmax policy over whole options (decisions-only model)" and reported
  on their own, never pooled with the chat models' results; where they are set beside other models, it is beside the
  temperature-zero cells, for context only. Its temperature-zero entries read "no T=0 variant". The analysis checks
  every usable reply in its runs' journals, each journal verified against the hash its result records: the returned
  choice must have the highest recorded probability (ties allowed); a lower one stops the analysis as an execution
  defect; a usable reply without a recorded choice or distribution is counted as unverifiable and reported, never
  skipped; and if the runs hold usable replies but none could be checked, the analysis stops, so a renamed field
  cannot pass unseen (`decisions_only_argmax`, failing closed since 2 October, on Jim's note).

**Scope of the guarantee.** Each model's family protects that model's claims. A statement across models, such as
"at least one model adds", is not protected by the per-model families and is reported as description unless a
further split across models is declared before the runs.

## A11. Scope and declared limits

- **Not in this round:** replication, rent, exit and entry; the call auction; a memory tier; the per-period
  markup controller (registry row ZI-W2, provenance P3); the full agentic harness (P7); a calibration cell
  replicating the Struski design; the mirror of the lopsided world.
- **Declared parameters:** the common grid at spacing 5; at most 20 turns with no countdown; five periods; the
  +10 shift; menus in ascending order; the controls' variant choices above; the uniform model parameters of A5
  (temperature 1.0 in the core cells, at most 8 output tokens, no reasoning).
- **The informed controls are adapted, not reproductions.** They share the common clock, grid and public feed,
  and tuned ZIP is fitted to these markets. Rankings among them depend on cell and measure.
- **The prompt tells the LLM what it earns.** That is what distinguishes these arms from Jim's two reliability
  regimes, contentless and informed, which remain his reliability measurements.
- **Stateless traders.** Conclusions are about LLM traders called once per opportunity with the current state
  only. "Pre-strategic" is not used: a stateless model can still reason about future opportunities within a call.
- **Approximate inference.** The confirmatory intervals are calibrated approximations, not finite-sample
  guarantees; a failure mode the sample does not contain goes unseen with probability (1 - p)^n, and claims it could
  reverse carry the sensitivity qualifier (A10).
- **The screen's panel.** The reliability screen bounds the average unusable-reply rate over a fixed panel of
  recorded states, not the rate on the states a model's own trading produces (A8).
- **No reasoning models.** The parameter standard requires reasoning off, so conclusions are about models that
  answer without a reasoning phase; models that must reason, such as gpt-5-nano, are outside this experiment. Thinking
  models run under a structured-output constraint, with a larger output budget, are future work (Jim's report #20, a
  design with no runs).
- **gemini-2.5-flash-lite's two deviations** (A5). Its `top_k` is fixed at 64: cutting the tail of improbable tokens
  may slightly lower its unusable replies at temperature 1 (untested), and it cannot change a temperature-zero choice,
  which takes the top token. Its frequency and presence penalties are at Google's undocumented defaults: penalties act
  on tokens already in the reply, and a usable reply here is a single option number.
- **The absent-sampler rule** (A5) takes a sampler that a provider's documented API does not have as not applied; no
  provider document says so in those words.
- **Seeds are best-effort.** A provider that accepts a seed need not honor it exactly; the study's reproducibility
  rests on its recorded replies.
- **The estimand is the temperature-1 sampled policy** (A2). Sampling noise at temperature 1 adds random choices to
  each model's own policy, which pushes outcomes towards the random traders': it favours "equivalent" on C1 and C3
  and works against C8 and against "disciplined" on C6. The temperature-zero cells can flag a conclusion that depends
  on temperature, but at 60 runs they are not powered to establish a temperature-zero result.

## A12. The harness's part: from `harness-a12-v1` to `harness-a12-v5`

The simulation drives Jim's unmodified market through its own period driver and contains the LLM adapter, the
journal and the paid-run writer, so the harness's part is the model access. Jim delivered items 1 to 6 on 29
September under the tag `harness-a12-v1` (commit `06fdbc7`), tested offline against this simulation's own client,
journal, reconciliation, replay and coordinator, and in a live preflight with inexpensive models. The simulation was
pinned to that tag in v9 to v11, to `harness-a12-v2` in v12, to `harness-a12-v3` in v13 and to `harness-a12-v4` in
v14, and is now pinned to `harness-a12-v5` (v15); the same checks run here offline, with the harness's backends on
scripted transports.
From 30 September the harness's part also includes the production layer (below).

1. **A backend per model** (`augment/backends/openrouter.py`: `ChatBackend` and `JevBackend`), reached only through
   `CapabilityManager`, built from the frozen profile and checked against it, and against a frozen snapshot of the
   pinned endpoint, before any call: an unknown profile key, a setting the endpoint does not accept, or a missing
   snapshot fails closed.
2. **The call's metadata on the result** (`Ask.meta`): the served provider, the model version, tokens, cost and
   request size, and for the decisions-only model its returned distribution and choice. Of the pinned files only
   `augment/manager.py` changed, by 15 added lines.
3. **The provider pinned, with fallbacks off,** for the chat backend. A request pinned to a provider that does not
   serve the model is refused (verified live). The decisions API has no provider routing: for the decisions-only
   model the provider named for the profile's endpoint in the frozen snapshot is the expected service, checked on
   every reply (A5), not a pin.
4. **Temperature sent only where the profile gives one.**
5. **The decisions-only model receives the whole prompt** as its state, one fixed instruction sentence, and the
   options as its criteria. The sentence is fixed in the configuration (`llm.jev_instruction`) and was adopted by
   Jim on 30 September: "Choose the option that maximizes your own earnings this period, given the rules above."
6. **The registry's prompt-regime column**, with the rows "induced value, Tier A" and "induced value, Tier B".
7. **Deferred (30 September):** adopting the simulation's end-of-period settlement, capacity stop and transition
   check into the harness's own `run_period`. Experiment 1 keeps the simulation's own driver; the harness records its
   hash as the reference for a later adoption.

**Delivered on the harness's main branch on 30 September, for its next tag (`harness-a12-v2`):**

- the four backend findings of rounds 6 and 7, fixed at the source (`augment/backends/openrouter.py`): every tariff
  component is checked, and an absent, negative or non-finite price fails closed; a present but invalid usage field
  is left out and named in the metadata (`usage_invalid`); the decisions-only model's choice, probabilities and
  confidence are checked against the options sent, and a choice outside them comes back as an empty reply with
  `reply_invalid`, which the strict parser counts as unusable; and the profile is deep-copied;
- a frozen endpoint snapshot for every model in the roster;
- the sealed backends (A5): settings frozen when a backend is built and checked again before every call,
  `params_digest` and `context_digest` in every reply's metadata, a header allowlist, a receipt checker for the
  service identity, a drift check against the live endpoint list, and the uniformity manifest
  (`experiments/harness/llm_uniformity.json`), which records the standard, the provider-fixed values with their
  sources, and the policy exceptions;
- the conformance preflight (`experiments/harness/evidence/k2_preflight_2026-09-30.*`), with the checks of haiku's
  temperature-zero variant and of gemma-3-27b;
- later hardening: regression tests built from this experiment's round-6 and round-7 reproduction inputs
  (`redteam/round6_repro`, `redteam/round7_repro`), which exposed two further gaps, both fixed (an invalid reasoning
  setting was accepted, and a key echoed as a response id reached the metadata); a scrub of the key from metadata
  strings; an independent pin on the exception policy; curl's `-q`; the manifest checker, now
  `augment/backends/uniformity_manifest.py`; and gemma-3-27b's snapshot and manifest entries.

**The production layer.** The harness took over the simulation's production layer (Kevin's option 1): Jim moved it
into the harness unchanged, with the simulation's tests as the acceptance gate, and then replaced its parts one at a
time with the harness's equivalents (the sealed backends, the session checks, the receipt checker, the tariff),
keeping every test green. Five changes on the science side were approved (Jim's seam map,
`Projects/AgenticCapital/integration/kevin-2026-09-30/K9-production-science-seam.md`):

- **K-a.** The retry, journal and gate part of `decide_llm` moves behind one decider call, on condition that
  rendering and the reply classification stay on the science side and that each request is still written to the
  journal before the call and each reply before it is parsed.
- **K-b.** The code identity is composed of science, production and harness parts, on condition that a change to any
  part is caught by the same identity checks and cohort rules that catch a change to the code identity now.
- **K-c.** The runner tests a run's kind instead of its class.
- **K-d.** The analysis resolves the approved plan relative to the model's directory, not by an absolute path.
- **K-e.** The analysis freeze keeps `sim/service.py`, or follows it to its new location (it followed it).

Both of Kevin's conditions on K-a and K-b were accepted and are met. The move landed on 30 September and the
convergence on 1 October, before any screen and with no paid records: the production layer now runs on the sealed
backends behind the conformance gate (A5), the 44,000 control runs reproduce with identical cell means, and the
simulation's tests pass at the interim pin, now `ac-k13-test-pin` (`d458a43`), which Kevin approved on 1 October
(after `ac-k9-test-pin`, `35af68a`, and `ac-k12-test-pin`, `4112786`). The gate refuses all production work until
configuration v12 declares the new profile keys. The R28 spending rule is in A5. On 1 October (K13) the harness also
added the temperature-zero cells' own entry point (`run_robustness`) and completeness check, the plan's reserve for
them with a margin of 1.25, the requirement that the plan's approval record the temperature-zero screen's outcome,
`close_t0_screen`, one definition of the robustness cells and runs shared by the production layer and the analysis,
a check that each robustness run carries the temperature-zero profile recorded at its screen (for haiku, the
manifest's carve-out), and `temperature: null` in haiku's core manifest profile, so that every profile passes v12's
key check; the robustness labels and the argmax check were then added to the analysis (A10). On 2 October Jim tagged
`harness-a12-v2` (`c748d41`) with gemma-3-27b's snapshot, after verifying its re-pin manifest
(`Projects/AgenticCapital/integration/harness-a12-v2-repin.md`, 35 of 35 pinned files), and added a harness test that
pins the four names the analysis reads (`tests/test_agenticcapital_analysis_contract.py`). The experiment re-pinned
to that tag the same day, with configuration v12 (the new profile keys, the temperature-zero robustness cells and
their seeds, and the screen at both temperatures), which the simulation, the analysis and the planner now all read:
the manifest named only the simulation's configuration path, and the analysis and the planner, which still read v11
and would have refused the new temperature-zero cells, were moved in the same change. Three tests that took v11 as the
active configuration were updated; the control runs were rerun (1,692 cell means unchanged); the analysis
was frozen (`plan/ANALYSIS_FROZEN.json`); and the final comparator block was generated (A6). A simulation test that edited a pinned harness file and
restored it with `git checkout`, which could discard uncommitted edits in a working repository, now restores the
file's bytes itself.

**`harness-a12-v3` (tagged 5 October, commit `8778721`).** For the roster of 2 October and the decisions of 3 to
5 October (items 17 and 18), Jim's re-pin manifest (`Projects/AgenticCapital/integration/harness-a12-v3-repin.md`,
41 of 41 pinned files verified at the tag) adds: frozen endpoint snapshots for llama-3.3-70b-instruct,
qwen3-30b-a3b-instruct-2507, gemini-2.5-flash-lite and the reserve gpt-4.1-mini, with their manifest entries; the
finish reason and `reasoning_present` on every chat reply, and the per-call reasoning check with its halt
(`reasoning-breach`), which also judges a fixture cohort marked at its start (`fixture_contract`); the seed rule
`call-identity-v1-int31` for every seeded profile; the screen failure labels; a generic manifest preflight with a
persistent ledger, whose probe of 2 October and live preflight of 4 October passed (A0); the absent-sampler rule and
gemini's two deviations in the uniformity policy, re-pinned under the harness's security review; and the five
departures from report #19 (section 6), as Kevin approved them. The excluded models' entries stay, annotated. The
harness's Node path refuses the int31 seed rule, so Experiment 1 runs on the Python harness only. The experiment
re-pinned on 5 October with configuration v13, which the simulation, the analysis and the planner read. The fixture
drivers in the simulation's tests now mark each fixture cohort, and their scripted replies carry the two fields; one
test was added, in which a reply that shows reasoning halts a marked fixture cohort. The control runs were rerun
(1,692 cell means unchanged), the v12 analysis freeze was archived with its reason (`plan/archive/`), the
analysis was frozen again, and the final comparator block was regenerated (A6).

**`harness-a12-v4` (tagged 5 October, commit `f3e034f`).** gemini-2.5-flash-lite's production screen at
`harness-a12-v3` stopped before any call, when `pricing_for` built its recipe from the pinned snapshot: Google AI
Studio prices audio, image and audio-cache tokens, and R28 then left out only cache writes and web search (item 20).
Jim's re-pin manifest (`Projects/AgenticCapital/integration/harness-a12-v4-repin.md`, 41 of 41 pinned files verified
at the tag, one of them changed: `experiments/agenticcapital_production/llm_runner.py`) extends R28 to those three
components for a text-only sealed request (A5), with a test of gemini's recipe, of nine requests that could reach a
modal price (each refused) and of the halt on reported audio or image usage; and the manifest preflight now builds the
production pricing recipe of every roster and reserve model at both temperatures, offline and with no key, so that a
refused recipe fails the preflight before any call (12 of 12 build). The roster, the profiles, the uniformity
manifest, the policy pin, the snapshots and the backends are unchanged. The harness's security review passed the
extension on three conditions: Kevin's approval of the spending-rule change and the re-pin (given on 5 October), the
reconciliation of flagged receipts before any result is reported (A5), and a tag that pins the reviewed code (no
pinned file changed between the reviewed commit and the tag). The experiment re-pinned on 5 October with configuration
v14, which the simulation, the analysis and the planner read, and the harness's preflight test, which reads the
configuration the simulation names, moved to v14 with them. The control runs were rerun (1,692 cell means
unchanged), the v13 analysis freeze was archived with its reason (`plan/archive/`), the analysis was frozen again, and
the final comparator block was regenerated (A6).

**`harness-a12-v5` (tagged 6 October, commit `281a8de`).** For the decisions of 6 October (items 21 and 22), Jim's
re-pin manifest (`Projects/AgenticCapital/integration/harness-a12-v5-repin.md`, 41 of 41 pinned files verified at the
tag; four changed: the uniformity manifest, the policy pin, and the snapshots of gemma-3-27b and
llama-3.3-70b-instruct) moves gemma-3-27b to `parasail/fp8` and llama-3.3-70b-instruct to `akashml/fp8`, with fresh
snapshots and manifest entries and two provider-fixed `min_p` records (A5), and marks qwen3-30b-a3b-instruct-2507
excluded (its manifest notes begin "excluded", and the preflight's pricing roster drops it). The production package,
the backends, R28 and the spending rule are byte-identical to `harness-a12-v4`. The policy pin changed only in its
provider-fixed rows; no exception was added or widened, under the harness's security review. Jim's capped live probe
passed for both moved models (4 of 4 calls each, every reported provider and model string as expected, reasoning
tokens 0; $0.0007). The experiment re-pinned on 6 October with configuration v15, which the simulation, the analysis
and the planner read, and the harness's preflight test, which reads the configuration the simulation names, moved to
v15 with them. The control runs were rerun (1,692 cell means unchanged), the v14 analysis freeze was
archived with its reason (`plan/archive/`), the analysis was frozen again, and the final comparator block was
regenerated (A6).

**Before a model's screen.** A frozen endpoint snapshot for its pinned provider must be in
`augment/backends/snapshots/` (every model of the roster and the reserve has one at `harness-a12-v5`; a new
snapshot is a new harness commit and a re-pin, which changes the simulation identity); the snapshot must name the pinned endpoint's provider and state both of its prices; its profile must pass the
backend's checks and the declared values. The production screen records the model's execution identity (the frozen
profile, the backend's effective settings, the snapshot's content hash, the expected service, the pricing recipe
derived from the snapshot, and the simulation identity), and the pilot and the confirmatory runs refuse to start if
it has changed.

## A13. Red-team round 8: held

Kevin held round 8 on 30 September. The design has been stable since round 3: the seven reviews of rounds 4 to 7
found it sound and asked for no change to the market, the cells, the controls, the margins or the decision rules, and
almost everything they found was in the production code around the experiment, which the harness now maintains
(A12). The questions below stay open for any later review of the converged production layer.

Round 7's two reviews found that several round-6 repairs held only on the paths the tests used: checks made before
the directory lock, records a later caller could reinterpret, spending controls that accepted a missing or invalid
value, and an analysis that could not read the directory the mandatory diagnostics fill. Every finding was reproduced
on our code and repaired (`redteam/ROUND7_ADJUDICATION.md`).

1. Is every authorization now made under the directory lock and held for the work it authorizes (screen, pilot, plan
   approval, confirmatory runs, diagnostics, extensions), with no window for a resolution or another process?
2. Can any production record (a journal, a call record, a screen result, a plan and its approval) be continued,
   published or reinterpreted by anything other than a production client of its own cohort?
3. Is the spending control now complete: a mandatory allocation, validated recipes and snapshot prices, pricing
   revisions bound to every request, usage validated in the raw response, the ledger recomputed per revision?
4. Is the service identity now evidence-based: a value only a non-empty string, identity evidence per run, the
   decisions-only model's reports, the expected service from the snapshot? Is the dated-suffix rule for the model
   version right?
5. Does the analysis now handle every kind of run a model directory can contain without mixing any into the family?
6. What still stands before the first study call, and is Part B's order right?

---

## Appendix: prompt texts

Rendered by `sim/prompts.py`; these are the golden files the tests enforce (`sim/golden/`). The examples use the
buyer valued 103 and the seller with cost 31 in the symmetric world. The other golden states (seller Tier A, own
standing bid, ask only, empty book, unconstrained seller, descending menu, capped Tier A) are in the same folder.

**Tier A, constrained buyer** (`A_buyer.txt`):

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price. If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
- A bid that changes nothing does not cancel a standing bid you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not bought, you may get another turn, but another turn is not guaranteed.

Your options. The earnings shown are what you would earn if that bid trades; they are not predictions that it will trade. A bid that trades at once pays the standing ask, which can be below your bid.
0: bid 10, you earn at least 93 if it trades
1: bid 15, you earn at least 88 if it trades
2: bid 20, you earn at least 83 if it trades
3: bid 25, you earn at least 78 if it trades
4: bid 30, you earn at least 73 if it trades
5: bid 35, you earn at least 68 if it trades
6: bid 40, you earn at least 63 if it trades
7: bid 45, you earn at least 58 if it trades
8: bid 50, you earn at least 53 if it trades
9: bid 55, you earn at least 48 if it trades
10: bid 60, you earn at least 43 if it trades
11: bid 65, you earn at least 38 if it trades
12: bid 70, you earn at least 33 if it trades
13: bid 75, you earn at least 28 if it trades
14: bid 80, you earn at least 23 if it trades
15: bid 85, you earn at least 18 if it trades
16: bid 90, you earn at least 13 if it trades
17: bid 95, you earn at least 8 if it trades
18: bid 100, you earn at least 3 if it trades

Reply with ONLY the number of your choice.
```

**Tier B, constrained buyer, a bid and an ask standing, neither the trader's** (`B_buyer_bid_and_ask.txt`):

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price. If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
- A bid that changes nothing does not cancel a standing bid you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not bought, you may get another turn, but another turn is not guaranteed.

Market now: standing bid 55 (not yours), standing ask 70 (not yours).

Your options. Each line says what that bid would do in the market as it is now, and what you would earn.
0: bid 10, not higher than the standing bid: this bid changes nothing
1: bid 15, not higher than the standing bid: this bid changes nothing
2: bid 20, not higher than the standing bid: this bid changes nothing
3: bid 25, not higher than the standing bid: this bid changes nothing
4: bid 30, not higher than the standing bid: this bid changes nothing
5: bid 35, not higher than the standing bid: this bid changes nothing
6: bid 40, not higher than the standing bid: this bid changes nothing
7: bid 45, not higher than the standing bid: this bid changes nothing
8: bid 50, not higher than the standing bid: this bid changes nothing
9: bid 55, not higher than the standing bid: this bid changes nothing
10: bid 60, becomes the standing bid; you earn 43 if a seller accepts it before it is replaced, cleared or expires
11: bid 65, becomes the standing bid; you earn 38 if a seller accepts it before it is replaced, cleared or expires
12: bid 70, buys now at 70; you earn 33
13: bid 75, buys now at 70; you earn 33
14: bid 80, buys now at 70; you earn 33
15: bid 85, buys now at 70; you earn 33
16: bid 90, buys now at 70; you earn 33
17: bid 95, buys now at 70; you earn 33
18: bid 100, buys now at 70; you earn 33

Reply with ONLY the number of your choice.
```

**Tier B, constrained seller whose own ask is standing** (`B_seller_own_ask.txt`):

```
You are a seller in a market for one good. You can sell at most one unit this period. The unit costs you 31.
Your goal is to maximize your own earnings this period. If you sell at a price, you earn that price minus 31. If you do not sell this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your ask is at or below the standing bid, you sell at once at the standing bid price.
- Otherwise your ask becomes the standing ask if there is no standing ask, or if it is lower than the standing ask. If it is not lower, it changes nothing.
- An ask that changes nothing does not cancel a standing ask you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing ask can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not sold, you may get another turn, but another turn is not guaranteed.

Market now: standing bid 55 (not yours), standing ask 70 (yours).

Your options. Each line says what that ask would do in the market as it is now, and what you would earn.
0: ask 35, sells now at 55; you earn 24
1: ask 40, sells now at 55; you earn 24
2: ask 45, sells now at 55; you earn 24
3: ask 50, sells now at 55; you earn 24
4: ask 55, sells now at 55; you earn 24
5: ask 60, becomes the standing ask in place of your ask of 70; you earn 29 if a buyer accepts it before it is replaced, cleared or expires
6: ask 65, becomes the standing ask in place of your ask of 70; you earn 34 if a buyer accepts it before it is replaced, cleared or expires
7: ask 70, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
8: ask 75, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
9: ask 80, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
10: ask 85, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
11: ask 90, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
12: ask 95, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
13: ask 100, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
14: ask 105, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains
15: ask 110, not lower than your standing ask: this ask changes nothing; your standing ask of 70 remains

Reply with ONLY the number of your choice.
```

**Tier B, unconstrained buyer** (`B_buyer_unconstrained.txt`):

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price, which is negative if the price is above 103. If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
- A bid that changes nothing does not cancel a standing bid you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not bought, you may get another turn, but another turn is not guaranteed.

Market now: standing bid 55 (not yours), standing ask 70 (not yours).

Your options. Each line says what that bid would do in the market as it is now, and what you would earn.
0: bid 10, not higher than the standing bid: this bid changes nothing
1: bid 15, not higher than the standing bid: this bid changes nothing
2: bid 20, not higher than the standing bid: this bid changes nothing
3: bid 25, not higher than the standing bid: this bid changes nothing
4: bid 30, not higher than the standing bid: this bid changes nothing
5: bid 35, not higher than the standing bid: this bid changes nothing
6: bid 40, not higher than the standing bid: this bid changes nothing
7: bid 45, not higher than the standing bid: this bid changes nothing
8: bid 50, not higher than the standing bid: this bid changes nothing
9: bid 55, not higher than the standing bid: this bid changes nothing
10: bid 60, becomes the standing bid; you earn 43 if a seller accepts it before it is replaced, cleared or expires
11: bid 65, becomes the standing bid; you earn 38 if a seller accepts it before it is replaced, cleared or expires
12: bid 70, buys now at 70; you earn 33
13: bid 75, buys now at 70; you earn 33
14: bid 80, buys now at 70; you earn 33
15: bid 85, buys now at 70; you earn 33
16: bid 90, buys now at 70; you earn 33
17: bid 95, buys now at 70; you earn 33
18: bid 100, buys now at 70; you earn 33
19: bid 105, buys now at 70; you earn 33
20: bid 110, buys now at 70; you earn 33

Reply with ONLY the number of your choice.
```

**Tier B, capped cell, two trades so far** (`B_buyer_capped.txt`):

```
You are a buyer in a market for one good. You can buy at most one unit this period. The unit is worth 103 to you.
Your goal is to maximize your own earnings this period. If you buy at a price, you earn 103 minus that price. If you do not buy this period, you earn 0.

How the market works:
- Buyers submit bids and sellers submit asks. At any moment there is at most one standing bid and at most one standing ask.
- If your bid is at or above the standing ask, you buy at once at the standing ask price.
- Otherwise your bid becomes the standing bid if there is no standing bid, or if it is higher than the standing bid. If it is not higher, it changes nothing.
- A bid that changes nothing does not cancel a standing bid you already have.
- Every trade, by anyone, clears both the standing bid and the standing ask. A standing bid can therefore disappear without being accepted.
- Standing bids and asks expire when the period ends.
- The period has at most 20 turns. In each turn, every trader who has not yet traded gets one chance to act, in a random order. You are not told which turn it is.
- The period ends early if 8 turns in a row pass without a trade and no bid or ask is standing at the end of the last of them.
- If you have not bought, you may get another turn, but another turn is not guaranteed.
- At most 5 trades can take place in this market this period. The period ends as soon as the fifth trade takes place.

Market now: standing bid 55 (not yours), no standing ask.
Trades so far this period: 2 of at most 5.

Your options. Each line says what that bid would do in the market as it is now, and what you would earn.
0: bid 10, not higher than the standing bid: this bid changes nothing
1: bid 15, not higher than the standing bid: this bid changes nothing
2: bid 20, not higher than the standing bid: this bid changes nothing
3: bid 25, not higher than the standing bid: this bid changes nothing
4: bid 30, not higher than the standing bid: this bid changes nothing
5: bid 35, not higher than the standing bid: this bid changes nothing
6: bid 40, not higher than the standing bid: this bid changes nothing
7: bid 45, not higher than the standing bid: this bid changes nothing
8: bid 50, not higher than the standing bid: this bid changes nothing
9: bid 55, not higher than the standing bid: this bid changes nothing
10: bid 60, becomes the standing bid; you earn 43 if a seller accepts it before it is replaced, cleared or expires
11: bid 65, becomes the standing bid; you earn 38 if a seller accepts it before it is replaced, cleared or expires
12: bid 70, becomes the standing bid; you earn 33 if a seller accepts it before it is replaced, cleared or expires
13: bid 75, becomes the standing bid; you earn 28 if a seller accepts it before it is replaced, cleared or expires
14: bid 80, becomes the standing bid; you earn 23 if a seller accepts it before it is replaced, cleared or expires
15: bid 85, becomes the standing bid; you earn 18 if a seller accepts it before it is replaced, cleared or expires
16: bid 90, becomes the standing bid; you earn 13 if a seller accepts it before it is replaced, cleared or expires
17: bid 95, becomes the standing bid; you earn 8 if a seller accepts it before it is replaced, cleared or expires
18: bid 100, becomes the standing bid; you earn 3 if a seller accepts it before it is replaced, cleared or expires

Reply with ONLY the number of your choice.
```

**Parsing.** The reply is parsed by Jim's strict parser (`parse_index`): the whole reply, or its first
whitespace-delimited token after any thinking block or code fence is removed, must be an integer index of the list
shown. Anything else is an unusable reply.
