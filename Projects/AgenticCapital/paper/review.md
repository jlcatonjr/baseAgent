# Referee report: "Trader Policies and Market Outcomes"

Review of `manuscript.Rmd`, 8 November 2026. Line numbers refer to that file unless another file is named. Paths beginning `spec/` and `results/` are under `Projects/AgenticCapital/experiment1/`.

## Overall view

**The results I checked are reported accurately, but the paper undersells them.** "Heterogeneity" works as a description, not a finding. The saved results contain a sharper story that the main text leaves out, and two registered diagnostics are missing. I'd restructure the paper around the mechanisms below rather than polish the current draft.

The tables below are my own descriptive means from the saved run records. They are post-data and have no intervals, so they need proper estimation before going in the paper.

## Major issues

### 1. The central claim is untested and confounded

- **No test:** no contrast compares models directly. Heterogeneity is inferred from different labels, but a "materially lower" and an "unresolved" can be close: Gemini's −2.48 sits beside Jev's −5.11.
- **Confounding:** "model" is bundled with provider, sampling profile and software version. Jev's replies follow a highest-probability check, while the chat models sample at temperature 1, or a provider default for Luna.
- **Framing:** the registered question was whether LLM traders follow, add to or subtract from zero-intelligence (ZI) outcomes. The paper doesn't say that heterogeneity is a post-data frame.
- **One point in the design's favor:** ZI-C, TAKE and GD symmetric efficiency and ZI-C lopsided price bias match to the printed precision across control versions v15–v22. That is evidence against simulator drift, and worth stating.

### 2. The price results look like one model-specific shift, not environment effects

Sections 4.1 and 5 present symmetric and lopsided markets as different results. Signed price shifts tell a simpler story:

| Mean price minus ZI-C mean | Symmetric | Steep | Lopsided | Buyers' share of gains, symmetric |
|---|---:|---:|---:|---:|
| Jev | −13.0 | −9.1 | −17.6 | 79% |
| GPT-4o-mini | −6.6 | −4.1 | −10.9 | 66% |
| Luna | −6.0 | −3.8 | −7.7 | 64% |
| Gemma | −0.1 | +1.2 | −3.8 | 50% |
| Gemini | +2.4 | +2.9 | +0.4 | 45% |

The ZI-C row is the reference, with a 50% buyer share. ZI-C's own mean price sits about 11.8 above the midpoint in the lopsided market and near zero elsewhere.

- **The ranking is the same in all three worlds.** For Jev, GPT-4o-mini and Luna, a downward shift counts as "worse" in the symmetric world, where ZI-C is unbiased. It counts as "better" in the lopsided world, where ZI-C is biased upward.
- **Jev improves by overshooting:** it ends up 5.8 below the midpoint, and 8.2 below on the finer grid.
- **Absolute error hides bias:** it mixes bias with noise. Gemini is "equivalent on price" in the symmetric world despite a bias of +2.4, which exceeds the 2-unit margin.
- **Fix:** report signed bias and dispersion separately, and treat buyer and seller shares as an outcome. Those shares are recorded as M8 but never reported. Decision-level gaps don't map neatly onto these shifts, so the cause remains open.

### 3. The efficiency shortfall can be broken down, but the paper stops short

Sections 4.2 and 5 say profitable taking and market efficiency are "different outcomes". The recorded measures and the TAKE control go further:

| Policy | Tier B efficiency | Trades per period | Extramarginal share of trades | Tier A efficiency | Tier A trades | Tier A unrealized gains (of 408) | Efficiency without no-loss rule |
|---|---:|---:|---:|---:|---:|---:|---:|
| GPT-4o-mini | 89.2% | 9.26 | 31.8% | 89.1% | 7.29 | 28 | 7.8% |
| Luna | 89.2% | 9.20 | 31.4% | 84.7% | 8.38 | 25 | 67.5% |
| Jev | 90.1% | 8.97 | 28.4% | 6.9% | 0.55 | 373 | 85.6% |
| Gemini | 92.8% | 8.78 | 23.0% | 66.0% | 5.33 | 133 | 89.3% |
| Gemma | 95.8% | 8.27 | 15.9% | 77.4% | 4.39 | 92 | 92.2% |
| ZI-C | 95.2% | 8.41 | 16.8% | | | | 7.4% (ZI-U) |
| TAKE | 88.3% | 9.26 | 32.2% | | | | |

Extramarginal trades involve a trader who would not trade in the efficient allocation.

- **Tier B has a crowding-out problem.** Efficiency falls in step with the extramarginal share, while almost no gains go unrealized. GPT-4o-mini and Luna look close to TAKE at the market level, and Gemma looks like ZI-C.
- **Tier A mostly has an under-trading problem.** This makes the comparison look more like a change in how markets fail than "more information helps".
- **The labels hide this.** GPT-4o-mini's "equivalent" across tiers conceals two different compositions. "Four improve" combines +4.4 points (Luna) with +83.2 (Jev), and Jev's Tier A market nearly shuts down without the paper saying so.
- **A useful scale is missing:** the Tier B take gaps of 20–46 points need the controls beside them, at about 0 for ZI-C, 35 for GD and 70 for TAKE. GD's gap is within the LLM range but its efficiency is 98%, so the question is which offers get taken.
- **Tier A's gap is hard to interpret:** those traders cannot see the book, so they can only cross by accident. The baseline also depends on the model's own earlier quotes.

### 4. The result closest to Gode and Sunder isn't reported

Removing the no-loss rule costs ZI traders about 88 points of efficiency. It costs Gemma, Gemini and Jev about 3.5–4.5 points, Luna about 22 and GPT-4o-mini about 81. The realized-loss shares are:

| Policy | Realized-loss share |
|---|---:|
| Gemma | 0.1% |
| Gemini | 5.1% |
| Jev | 8.8% |
| Luna | 24.5% |
| GPT-4o-mini | 55.8% |
| ZI-U | 81.2% |

This is the paper's most striking contrast, and it bears directly on whether market rules substitute for individual rationality. The `interaction` field in `ANALYSIS.json` already holds the difference, but it isn't in the main text and C6 isn't in the abstract. It should probably lead the paper, labeled as outside the registered family.

### 5. Registered diagnostics and known measurement problems are missing

- **Reversed menu:** the spec says diagnostics are "reported whatever they show" (`spec/v3_7_template.md:755`), and the paper only says the check ran. Three models have a flagged price position effect, while trade-or-quote choices are much steadier (Gemma's drop is also flagged). This suggests prices are more fragile than efficiency, though it rests on only 50 pilot states.

| Model | Same-order price agreement | Reversed-order price agreement | Flagged |
|---|---:|---:|---|
| GPT-4o-mini | 61% | 28% | Yes |
| Gemma | 80% | 54% | Yes |
| Gemini | 80% | 53% | Yes |
| Luna | 60% | 42% | No |
| Jev | 94% | 86% | No |

- **Price replies read as option numbers:** `results/t51_index_price_misreads/README.md` estimates about 570–4,300 silent misreads for GPT-4o-mini and says the effect on classifications is untested. The paper's unusable-reply count can't capture these, and Luna isn't in that table. GPT-4o-mini's equivalent C7 is the first place to test.
- **Grid scope:** Jev fails the registered finer-grid agreement, so its claim should be stated as holding on the 5-unit grid only (`spec/v3_7_template.md:775`). The abstract, Discussion and Conclusion all say "four" without that limit.

### 6. "Richer information" is a bundled treatment in one world

Tier B adds the book and also computes each option's consequence. That consequence is derivable from the book, so this is partly computation or choice architecture rather than information. The tier comparison exists only in the symmetric market, but the abstract states it without that limit.

## Moderate issues

- **Magnitudes:** the main text has labels but no efficiency or price levels, and only Appendix B gives contrast effects. C6 and C8 numbers appear nowhere, and sample sizes (60–240 per cell) aren't in the effect tables.
- **"Unresolved" is doing too much:**
  - Gemini's C1 is −2.48 [−3.30, −1.78], Gemma's C3 is +1.84 [0.90, 2.70], and GPT-4o-mini's and Luna's C4 are similar. These intervals straddle the margin rather than signal a lack of information.
  - Gemini's C5 interval, [−0.10, 0.77], rules out a material improvement.
- **C8 "not shown" hides real differences:** Gemma's lower bounds are positive against four of five controls, and every model is below GD. Report the per-control results.
- **Margins:** the paper gives no rationale for the 2-point, 2-unit and 5-unit margins. The 2-unit price margin is large against ZI-C's baseline error of 1.5.
- **C6 is over-hedged:** line 1539 says failing to establish the event doesn't show GPT-4o-mini violated the tolerance. With a mean of 55.8%, I estimate a matching lower bound near 35%, though that needs computing properly. Luna is borderline. The post-data DP analysis, which supports the event for Gemini and Jev despite their "partly disciplined" labels, can read as a rescue; the means may do the job better.
- **Literature and contribution:** the review cites no work on LLMs as economic agents, so the contribution is undefined. Simon and Imas et al. are repeatedly disclaimed as evidence, so either give them real work or drop Simon from the title. Candidates to verify, listed from memory:
  - Gode and Sunder 1997, on extramarginal losses
  - Horton 2023
  - Chen et al. 2023
  - Aher et al. 2023
  - Fish et al. on LLM collusion
  - Lopez-Lira on LLM traders
  - Rust, Miller and Palmer on double-auction tournaments
- **Model selection:**
  - The paper never says why these five models were chosen. The repo shows other models screened or abandoned, including Gemini 2.5 after provider rate limits.
  - Line 1040 says every screened model is reported, and the paper doesn't deliver that.
  - Jev also needs explaining, because readers won't know what a "decision-only profile" is.
- **Design limits to state:** markets are single-model only. ZI-C is a local implementation with a grid, one unit and a 20-turn cap, and its differences from the original should be stated as they are for ZIP and GD. It reaches 95.2% here and 89.4% in the steep world.
- **Appendices:** the Bayesian material is long, largely disclaimed, and mostly leaves out Luna. Move it to a supplement. Also give the Jev departure's scale (0.076% of checked replies) so it stops looking larger than it is.

## Cleanup

- **LLM voice:** "the user approved" and similar at lines 1400, 1403, 1421, 1704 and 1728.
- **Stale section references:** lines 834, 899 and 1081, left over from the condensation. The stale model example `gemini-2.5-flash-lite` is at line 822.
- **Contradictions:**
  - The estimand at line 849 ("fixed sampling configuration") conflicts with lines 897–905.
  - Tier A at line 836 omits the conditional earnings given at line 987.
  - "Share of gains" doesn't fit negative efficiency, such as ZI-U's −1.5 in the steep world.
- **Unanswered question:** Q5 is posed at line 892, but all five models' saved analyses record no extension runs.
- **Software citation:** Caton 2026 cites v0.1.0, while the LLM runs used 0.2.3–0.2.9.
- **Reproducibility:** relative links won't work for outside readers, the repo is private, and there's no data-availability statement. The date field also changes on every knit.
- **Prose:** "saved", "retain" and "qualification" recur constantly. Say what each result is, then state each caveat once where it applies.

## What I checked

- **Matched the saved files:**
  - the 5.1–6.1 range and the take-gap ranges
  - the role-specific claim gaps
  - run and decision counts
  - the primary labels described in Section 4.1
  - the world tables, recomputed from the configuration
- **Not checked:**
  - the numbers in Appendices C–F and the collapse-sensitivity figures
  - a re-knit of the document
  - the citation audit
  - the citation details online; the classic references match my memory, and Imas et al. postdates my knowledge, so I relied on the repo's verification note
