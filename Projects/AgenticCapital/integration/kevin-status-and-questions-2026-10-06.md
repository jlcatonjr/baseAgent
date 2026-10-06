# Experiment 1: where things stand, and questions for Jim (6 October 2026)

**From:** Kevin, written with Claude, at Jim's request of 6 October (9:27 AM EDT): one current report, with every
question and recommendation for Jim in one place, so that review and feedback rest on current material. For that
purpose it replaces the emails of 5 and 6 October. **State as of** 6 October, 11:11 AM EDT, on the branch
`agentic-capital-experiment1-repin-v14`.

**This is the one current source.** When gemma's temperature-0 screen finishes, its result is added here, on this
branch, without a separate email.

**Correction (6 October, 12:50 PM EDT):** §1's "waiting for your merge" was out of date when this report was written:
v14 had been merged into main by PR #22 at 9:58 AM (and this report and the v4 screens followed by PR #27). Gemma's
temperature-0 screen has since passed (§2). Kevin's answers to Jim's reply are in §6.

## In brief

- **v14 is done:** the re-pin to `harness-a12-v4`, on this branch, waiting for your merge (§1).
- **The screens at v4, the record:**
  - gpt-4o-mini, gemini-2.5-flash-lite, llama-3.3-70b, gemma-3-27b and Jev passed. gemma's temperature-0 screen
    passed at 11:26 AM.
  - qwen3-30b-a3b failed at temperature 1, and the registered rule excludes it.
- **Three questions for you now,** each with our recommendation (§4), and one for later.
- **Nothing runs until** the roster is settled, John approves the spec and Kevin gives the go (§5).

## 1. v14: the re-pin to harness-a12-v4

Commit `d66db3c` on this branch, pushed on 5 October at 11:29 PM, not yet merged. It follows your re-pin document
(`harness-a12-v4-repin.md`):

- **Configuration v14,** read by the simulation (the `CONFIG_PATH` line keeps its form), the analysis, the planner,
  `make_golden` and `run_controls`. Its version text names the six roster models and says "gpt-4.1-mini in reserve".
- **Controls:** 44,000 runs, 0 violations, and all 1,692 cell means equal to v13's (`results/regression_v13_v14.json`).
- **Analysis:** the v13 freeze archived with its reason (`plan/archive/`) and the analysis frozen again (code
  `3444932f`). The final comparator block was regenerated (`results/final/*_v14`, 0 violations).
- **Tests:** 169 pass (57, 79 and 33, with your new R28 test). The free check before the screens passes for all six
  models, gemini included.
- **Your preflight test:** its three `experiment1_v13.json` literals in `tests/test_manifest_preflight.py` moved to
  v14 (the follow-up in your re-pin document). Its pricing tests pass at v14.
- **Spec:** Part A v3.3 opens with a list of what changed from v3.2, for John. Parts B to D v0.12 add a step for
  the security review's condition c2 (B3, item 4): before any result is reported, every receipt flagged
  `cost_unreported_r28` is reconciled against OpenRouter's generation records.
- **The v3 check screens of 5 October** are recorded, counts only (`results/screens_20261005_v3/`); they are void.

## 2. The screens at harness-a12-v4 (cohort 1, the record)

| Model | Temperature 1 | Temperature 0 | Calls the provider failed |
|---|---|---|---|
| gpt-4o-mini | passed, 1 unusable | passed, 2 | none |
| gemini-2.5-flash-lite | passed, 3 | passed, 0 | none |
| llama-3.3-70b-instruct | passed, 2 | passed, 1 | 26 of 266 at temperature 0 (10%) |
| qwen3-30b-a3b-instruct-2507 | **failed, 9** | passed, 4 | none |
| gemma-3-27b-it | passed, 1 | passed, 1 (at 11:26 AM) | 392 of 632 at temperature 1 (62%), 477 of 717 at temperature 0 (67%) |
| jev-1.13 | passed, 0 | screened once | none |

The records, counts and failure labels only, are in `results/screens_20261006_v4/`. The screens have cost about $0.20
so far, at the providers' reported prices.

- **qwen:** 5 of its 9 unusable replies gave a price where the prompt asks for an option number (failure label
  `out_of_range_grid_price`). Its temperature-1 history is 5 unusable (2 October, exploratory), 4 (5 October, the v3
  check) and 9 (this screen, the record). It sits near the cutoff, but this screen is the record.
- **gemini:** no reply carried reasoning. The R28 extension works in production.
- **gemma:** it is in the study whatever its temperature-0 result, because a model that fails only the
  temperature-0 screen still runs its core cells (Part B, B2, item 1). Its screens took most of a day:
  - DeepInfra answered every call as unavailable from midnight to about 4:30 AM, then intermittently;
  - OpenRouter's endpoint list showed DeepInfra's fp8 gemma at 99.8% uptime while most of our calls failed;
  - our harness records these failures as `backend-unavailable` and keeps no status code.

## 3. Decisions Kevin has already given

1. **The R28 extension and the re-pin:** approved on 5 October (the security review's condition c1).
2. **The scoring questions** (Kevin's email of 5 October, 11:48 PM):
   - Q3, (a): keep agreement with TAKE, labelled "market rationality", reported with its decision count, and stated
     as a floor, since waiting for a better price can be defensible;
   - Q4, (a): leave decisions with no profitable standing quote unscored, report how many were scored, and state that
     chance equals ZI-C's rate;
   - Q1 and Q2 (Schelling): left to John.
3. **format_ok and accuracy:** Experiment 1 already records both, under its own names, so nothing needs backfilling
   (email of 6 October, 9:08 AM).
4. **qwen:** Kevin proposes that its exclusion stand even if a later re-pin re-screens the other models, so that no
   model is screened until it passes (email of 6 October, 1:27 AM).
5. **The Lean version:** whichever is easiest for you, with a preference for later versions (email of 6 October,
   9:40 AM).

## 4. Questions for Jim, with our recommendations

**Q1. Merge v14.**
- **Recommendation:** merge `d66db3c`, and the commit that adds this document, as they are.
- If you would rather move the three test literals yourself, drop that one file's change.

**Q2. Can DeepInfra carry the full runs?** The screens are done there, but the pilot and the confirmatory runs
send gemma and llama thousands of calls, and DeepInfra failed 62% and 66% of gemma's calls. What do OpenRouter's
activity records show behind these failures: a rate limit on our account (429) or the provider's errors (502 or 503)?
- **If it is our rate limit:** keep DeepInfra, and pace gemma and llama with fewer runs in parallel.
- **If it is DeepInfra's capacity:** move gemma, and perhaps llama, to an fp8 endpoint that has served us cleanly,
  in a new tag. Nebius served qwen's v4 screens with no failed call.
- **Recommendation:** decide before the pilot. A move after it would void the pilots as well as the screens. A
  re-pin voids every screen, but re-screening costs about $0.20, and qwen's exclusion would stand (Q3).

**Q3. qwen's place.**
- **(a) Run with five models:** two open-weights models, gemma and llama.
- **(b) Promote the reserve, gpt-4.1-mini:** it is closed (OpenAI). Its allocation is $650, against qwen's $150, from
  the reserve. Its snapshot, manifest entry and pricing recipe are already in v4.
- **Recommendation:** (a). Please also confirm that qwen's exclusion stands.

**For later, no hurry: reconciling flagged receipts** (the security review's condition c2). This matters only when
results are reported. Our suggestion: you check them as part of watching the account. At the end of each model's
runs we list its flagged receipts with their generation ids, and you confirm each charge. Today this concerns gemini,
the only roster model with a price R28 leaves out.

## 5. What happens next, in order

1. **Jim:** answers Q1 to Q3 and merges v14. When your remaining work before the runs is done, please tell us.
2. **The roster is settled (Q3).** The spec then records the v4 screens and the roster (Part A v3.4, Parts B to
   D v0.13).
3. **John approves the spec.** v3.3 lists what changed from v3.2.
4. **Kevin's go** for the pilots.

## 6. Kevin's answers to Jim's reply (6 October, 12:50 PM EDT)

Jim's reply: `Projects/AgenticCapital/integration/reply-to-kevin-2026-10-06-status.md`.

1. **DeepInfra (its §2): approved as proposed.**
   - Both open-weights models move in one re-pin, `harness-a12-v5` with configuration v15: gemma-3-27b to Parasail's
     fp8 endpoint and llama-3.3-70b to AkashML's fp8 endpoint.
   - min_p is recorded under the absent-sampler rule once both providers' documentation is checked, and llama's
     allocation is recomputed by C4's rule.
   - The written rule is agreed: an endpoint with more than 5% infrastructure failures in its v15 screen, or in the
     pilot, is reported to Kevin and Jim before anything more runs on it.
2. **qwen (its §3): agreed on all three points.**
   - Spec v3.4 and v0.13 record qwen's removal as a roster change (screened 5, 4 and 9 unusable; the screen of
     6 October is the record) and say "every roster model is screened again" in Part A and Parts B to D. Both are
     committed before any v15 screen.
   - **The contingency, registered here before any re-screen:** if gemma or llama fails its v15 temperature-1 screen,
     then with one open-weights model left we go ahead with it; with none left we stop, and Kevin and Jim choose a
     named alternate from the exploratory screens (not qwen) before anything runs. A model that fails only the
     temperature-0 screen still runs its core cells (Part B, B2, item 1).
3. **Flagged receipts (its §4): reported, not a stop.** As B3 item 4 says now, a reconciled charge above its
   reservation blocks reporting until it is resolved with a reason, as Jim's tool does. The live halt on a reported
   cost above its reservation already covers a cost known during the runs.
