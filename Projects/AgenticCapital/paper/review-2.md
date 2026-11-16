# Second referee report: "Stateless LLM Traders in a Continuous Double Auction"

Review of the revised `manuscript.Rmd`, 8 November 2026, with `REVIEW_RESPONSE.md`, `bayesian-supplement.Rmd` and `Statistics/review-response-2026-11-08/`. The first report is `review.md`. Line numbers refer to `manuscript.Rmd` unless another file is named.

## Overall view

**This is a much better paper, and its numbers hold up. Its new headline results now need the scrutiny the old ones got.**

Nearly everything I checked reproduces, and magnitudes, directions and diagnostics are now in the main text. Four problems remain:

1. **The no-loss result is mostly about sellers.** The paper doesn't say so, and every run used an ascending menu, so a seller's losing options were always listed first.
2. **The response-format sensitivity tells the reader nothing.** It also looks at the wrong cell and leaves out the evidence that the problem is small.
3. **The abstract no longer answers the registered question.**
4. **The paper's framing doesn't match its estimand.** The design measures each model's departure from the ABM baseline, but the text presents differences between models as its central finding, without explaining why models aren't compared or pooled.

I'd run one small new data collection (issue 1), because it would address the first two problems together. Issue 4 is a framing decision for all three authors.

Tables marked "my calculation" come from a read-only pass over the run records and the private journals. They are post-data and have not been independently reviewed, so they need proper estimation before going in the paper.

## Major issues

### 1. Losses without the no-loss rule fall almost entirely on sellers

Section 4.1 now leads with dependence on the no-loss rule, reported as one number per model. Split by role, it looks like this (LS-U, my calculation):

| Policy | Trades with any loss | Buyer lost | Seller lost | Seller-initiated trades losing money for the seller | Buyer-initiated trades losing money for the buyer | Mean seller quote | Gain per trade, buyer / seller |
|---|---:|---:|---:|---:|---:|---:|---:|
| GPT-4o-mini | 55.8% | 11.7% | 51.5% | 1,325 of 1,911 (69%) | 142 of 2,581 (5.5%) | 63.6 | +22.9 / −20.8 |
| Luna | 24.5% | 0.2% | 24.3% | 397 of 1,234 (32%) | 2 of 2,037 | 82.1 | +25.2 / +0.1 |
| Jev | 8.8% | 0.0% | 8.8% | 0 of 7,264 | 0 of 3,728 | 93.9 | +28.9 / +9.2 |
| Gemini | 5.1% | 0.0% | 5.1% | 16 of 2,557 (0.6%) | 2 of 3,944 | 90.9 | +18.1 / +21.4 |
| Gemma | 0.1% | 0.0% | 0.1% | 2 of 1,005 | 0 of 1,661 | 88.6 | +23.2 / +20.6 |

The first three percentage columns are run means; the "any loss" column matches the recorded measure exactly. The rest are pooled. The buyer and seller columns can sum to more than "any loss" because both sides can lose on one trade.

- **The asymmetry changes the interpretation.** Discipline here is mainly about whether sellers avoid selling below cost; buyers rarely make the mirror-image mistake. "GPT-4o-mini remains strongly dependent on the rule" (line 122) is a seller result, with a smaller buyer problem that only this model has.
- **There are two kinds of failure.** GPT-4o-mini's and Luna's sellers often accept a trade at a loss themselves, even though Tier B states what each option earns. Jev's and Gemini's sellers almost never do. Their losses come from posting asks below cost that buyers then take.
- **Menu order is an uncontrolled alternative.** All opportunities used ascending menus (the journals record no descending run). A seller's below-cost options therefore come first and a buyer's above-value options come last. An early-option preference would produce this kind of asymmetry, and GPT-4o-mini has the largest reversed-menu drop (61% to 28%). A first-option habit alone isn't enough, since only 13.5% of its sellers' quotes are the first option. The reversed-menu check also used only LS-B states, so it never tested the cell that now leads the paper.
- **The rule's effect is bundled too.** Removing it also lengthens the menu to 21 options, so "no-loss rule" means rule plus menu length plus positions. The Discussion's link to market rules substituting for discipline (line 888) should say so.

**Fix:** report the role split in Section 4.1. Then run a small post-data cohort that crosses menu order with unambiguous option labels, for example GPT-4o-mini and Luna in LS-U and LS-B, at 60 runs per cell. This is the cheapest way to learn whether the headline is about models or about the interface. It also addresses issue 2 for those cells, but not the finer grid.

### 2. The ambiguity analysis is uninformative, selective and aimed at the wrong cell

I suggested testing GPT-4o-mini's C7 first. The test in Section 4.6 doesn't do that job.

- **The range can't be anything else.** Any run with one candidate reply can take any efficiency, and nearly every run has one, so [−100, +100] is close to guaranteed before looking at the data. Candidates are 1.5% of GPT-4o-mini's usable replies. As written, the same method would wipe out C1, C3 and every other chat-model efficiency claim, yet it is applied only to C7. The paper then keeps C7 in its abstract unchanged. I would remove this bound.
- **Evidence that the problem is small is left out.** The paper reports 19,800 candidates for Gemma and 42,317 for Gemini without the earlier estimates of about 0 and about 0–20 real misreads (`experiment1/results/t51_index_price_misreads/README.md`). It quotes only GPT-4o-mini's 570–4,300. Those two models have 11 and 38 caught price replies, and Luna's 40 suggests the same low range. That earlier README also shows many candidates are ordinary last-option choices.
- **The worst-exposed cells are not examined.** Candidates cluster in LS-U and the finer grid, not the C7 cells:

| Candidates as share of usable replies (my calculation) | LS-A | LS-B | LS-U | Finer grid |
|---|---:|---:|---:|---:|
| GPT-4o-mini | 1.4% | 0.9% | 13.4% | 15.4% |
| Gemma | 0.2% | 0.8% | 19.2% | 38.6% |
| Gemini | 0.7% | 1.4% | 19.8% | 28.9% |
| Luna | 1.6% | 1.2% | 18.0% | 27.1% |

- **Finer grid:** the census covers confirmatory runs only, yet replies here overlap heavily with prices because the indices run from 0 to about 100. Gemini's sign change, one of the two finer-grid failures, comes from this cell. Gemini has no caught price replies there, which argues against a large problem, but the check is weaker on long menus and nobody has tested it. Jev's failure isn't affected, because its endpoint returns structured indices.
- **LS-U:** most of the candidates I looked at are sellers choosing options 10, 15 or 20, and option 20 is simply the top of the menu. A misread can't easily explain sellers crossing at a loss. It could contribute to GPT-4o-mini's 11.7% buyer losses, since a buyer who means "15" bids 85. This hasn't been tested.
- **A better low-cost check exists, with care.** Comparing replies t with t−1 and t+1, among menus where t is not the last option, gives ratios near 1 for LS-B buyers in the chat models (0.7–1.1). That is no visible misread signal for the role most able to misread, although Gemma's few sellers for whom 10 is a legal price reach 4.2. LS-A buyers are mixed: GPT-4o-mini 2.8, Gemma 47, Luna 4.0, Gemini 0.1. Gemma's non-legal-price sellers spike as well (7.9), and in a full menu option 10 is the price 60, a natural focal point, so these spikes aren't clean evidence of misreads. Using menu length, sellers for whom t isn't a legal price, and Jev as a placebo, this could become a real estimate. New data with unambiguous labels would be better still.

### 3. The abstract no longer gives the registered answer

I recommended bringing the no-loss result forward, and the revision may have gone too far. The abstract asks whether LLMs "follow, add to or subtract from" zero-intelligence outcomes (line 49), but it never says that three policies are materially below ZI-C in the symmetric market, or gives the steep-market result. A reader finishes it knowing the post-data findings but not the answer to the registered question.

It also calls the opening findings "post-data descriptive analyses", while the interaction was registered outside the family (line 557). The abstract should say which is which, and it gives no sample size (2,983 runs).

**Fix:** give the registered answer in the first results sentence, then the no-loss result, labeled as outside the family. Section order can stay as it is, or Section 4.2 can move first.

### 4. The framing doesn't match the estimand

**The design.** John's rationale is that the estimand is each model's departure from the ABM baseline, so models aren't compared with one another. They aren't pooled because they don't form a population, and treating them as one data-generating process would be inappropriate. Both are sound choices, and the second also rules out any general claim about "LLM traders". Neither reason is in the paper, which says only that no such test exists (lines 112, 881) and that the roster is a feasibility sample (line 267).

**The tension.** The text calls heterogeneity "the main pattern" (line 395), "the central finding" (line 879) and something the evidence "supports" (line 939). It also ranks the models (line 644) and reports their differences in the abstract. Those are statements across models, which the design says it isn't estimating, and the spec treats them as description unless a split was declared before the runs (`experiment1/spec/v3_7_template.md:1255`).

**Fix:**
- State the rationale as a design choice in Section 3. Most of the repeated disclaimers can then go, and provider and version bundling needs saying only once.
- Lead with each model's departure from the baseline.
- State the overall result as "no single follow, add or subtract verdict covers these five policies". That follows directly from the per-model results and needs no cross-model inference.

**For the authors to decide:** whether to adopt this framing is a question for all three authors. I'd settle it before the next revision, because it determines how the Introduction, Discussion and Conclusion are written.

**If differences between models are kept as a claim,** they have support, and the pooling objection doesn't apply to pairwise comparisons, which treat each named policy as fixed and assume no population. These are my calculations, post-data, with no error control across models:
- **Saved intervals:** they don't overlap for 7–10 of the 10 model pairs on each of C1–C5, C7 and the institution interaction. All compare with the same control means, so non-overlap is a conservative sign of a difference.
- **Direct Welch intervals at about 99.5%:** these separate 9 of 10 pairs on symmetric efficiency, 8 on steep efficiency, and all 10 on symmetric and lopsided absolute price error.

**A correction to my first report:** I said the price ranking is the same in all three worlds, and line 644 repeats that. It holds as a point-estimate ranking, but GPT-4o-mini and Luna aren't separated in the steep world: −0.27 [−0.79, 0.24] at 95%, and only −0.61 in the symmetric one. Their efficiency is also identical (difference 0.00). The accurate description is four ordered groups, with GPT-4o-mini and Luna together outside the lopsided world.

### 5. Results are described that could be stated more plainly

- **Jev's Tier A market:** "nearly shuts down" (line 691) has a visible explanation that the paper omits. Every Jev buyer quote is the first option, a price of 10, and its sellers ask about 97 on average (my calculation). The 159 of its 160 runs with any trades all average a price of exactly 10, with zero dispersion and a buyers' share of 100%. That looks like literally maximizing the displayed "earnings if it trades", which Tier A labels as conditional. So the largest "information" effect (+83 points) may largely be a framing effect. It is worth saying that this is what happened and that its cause is still open.
- **Efficiency shortfall:** the paper leaves the accounting remainder in the package (line 684) out of caution, but it is arithmetic rather than a causal claim. GPT-4o-mini's Tier B shortfall versus ZI-C is about 24.8 units per period, and the remainder rises by 25.5 while remaining gains fall by 0.7. So the whole C1 deficit is lower-gain allocation rather than unrealized gains. Within each model, run-level efficiency and extramarginal share also correlate at −0.78 to −0.86 (my calculation). You can say both without claiming a mechanism.
- **Gode and Sunder 1997** is cited in the literature review (line 162) but not used in Section 4.4, the one place it directly applies.
- **TAKE resemblance:** GPT-4o-mini, Luna and Jev also match TAKE on within-run price dispersion (20.5–21.7 against 20.7), while ZI-C is 15.9 and GD 8.1. The table omits controls, so readers can't see this.
- **Price shift and seller weakness may be one finding.** In LS-U, seller gains per trade fall roughly as the Tier B buyers' share rises (Jev is the exception). Sellers' claim gaps are also below buyers' in 14 of the 15 model-world pairs under Tier B, Gemma in the steep world being the exception (`Statistics/decision-level-2026-11-07/cell_summaries.csv`).
- **Limits of that idea:** I tested a simple menu-position story for prices and it doesn't work across models. Jev has the largest downward shift but is stable under reversal, and Gemini has a positive shift despite a flagged position effect. Line 665 is right that quote gaps don't explain prices on their own. The saved reversed-menu results keep only agreement rates, and I couldn't find the call logs. If they still exist, the signed price change under reversal should be computed.

## Moderate issues

- **Tables and figures need benchmarks:** the no-loss table, the price table and Figure 1 show no ZI-C or ZI-U row, though ZI-C's 49.9% buyers' share and ZI-U's 81.2% loss share are what give them meaning. Figure 1 should mark both control levels.
- **Table labels:** the main tables have no numbers or captions, and the text says only "the table". The Section 4.2 label table has 15 rows and would read better as a 5×3 grid.
- **"Registered" needs defining:** the paper uses it throughout, but the analysis is "registered in code" (line 1350) in a private repository, and I found no public registry named in the manuscript or spec. State what fixed the plan and when, using the git history and plan hashes. Otherwise readers will assume a public preregistration.
- **Hedging still crowds the argument:** Sections 4–6 restate the same limits many times. Line 867 says the DP result doesn't establish a tolerance violation "for the other policies", just after line 568 gives GPT-4o-mini a 34.3% lower bound. That sentence should be limited to the DP analysis. Supplement Section S1.2 has the same issue, reporting 0 of 100,000 draws alongside "does not establish violation".
- **Roster selection:** the 62-record inventory is a real improvement. It should add that the screen selects on following the reply format, the same behavior now in question in Section 4.6.
- **Package oddity:** `allocation_and_losses.csv` holds a mean LS-U buyers' share of about 1,108% for GPT-4o-mini, because the ratio is unstable when total gains are near zero. The paper rightly doesn't report it, but the package should flag or drop that measure.

## Cleanup

- **Stale references:** line 1158 should point to Section 3.2 or A.12, not 3.12. Line 1344 should point to A.11, not 3.11.
- **Contradictions:**
  - Line 1265 says extensions are "run alongside", while lines 264, 1174 and 1300 say none were run.
  - Line 1291 says plans are "published", while line 958 says everything is private.
  - Line 1579 says Luna uses "provider-fixed sampling", while line 205 says neither setting was sent and the effective temperature is unverified.
- **Stale dates and status text:** the status note, Abstract, Discussion and Conclusion say 7 November but contain 8 November content (lines 31, 46, 877, 933).
- **"Approved" without an approver:** lines 1559 and 1271, and Supplement lines 80, 191, 243 and 482. This is the same LLM voice the response says was removed. Say who decided, or describe the event directly.
- **References:** the new entries are appended out of order (from line 1005). Lines 368 and 1430 still say "the cited v0.1.0" although the entry now lists five versions.
- **Dead output:** lines 473–528 print tables inside an `include=FALSE` chunk.
- **Blank page:** PDF page 3 holds only a page number.

## What the revision fixed

These no longer need attention:

- the registered question restored in the Introduction, and heterogeneity identified as post-data
- signed prices, buyer shares, dispersion and magnitudes in the main text
- volume, extramarginal shares and remaining gains, with the TAKE, ZI-C and GD scale
- C6 lower bounds, per-control C8, reversed-menu results and margin rationale
- Tier B described as a bundle, and the comparison limited to the symmetric world
- Jev limited to the 5-unit grid in the headlines, with the departure's scale given
- the literature, model selection, data availability statement and software versions
- the Bayesian material moved to a supplement, which greatly improves the main text

## What I checked

- **Reproduced:**
  - both documents re-knit in a scratch copy, with PDF text identical to the saved PDFs
  - main-text levels, signed shifts, buyer shares, within-run SD, volume, extramarginal shares and remaining gains, recomputed from `run_inputs.csv`
  - the no-loss differences, the interaction arithmetic and, by hand, GPT-4o-mini's 34.3% bound
  - control stability (largest spread 4.3e-14 across 227 measures)
  - the 62-record, 20-name screen inventory
  - all ambiguity counts, independently from the journals, including Jev's earlier 135,438; every rebuilt menu matched the recorded quote
  - realized-loss shares rebuilt trade by trade, matching the recorded measure in every LS-U run
- **Not checked:**
  - `run_inputs.csv` against every source record; I relied on the package's parity checks plus the journal pass above
  - the numbers inside the Bayesian supplement
  - bootstrap intervals, beyond plausibility
  - a run of the 2-fold citation audit
  - citations online: the seven new entries match my memory of those papers and the repo's verification note, and Imas et al. postdates my knowledge
- **Not available:** the reversed-menu call logs, and ZI-U losses by role, which I didn't compute. By symmetry I'd expect ZI-U to be roughly even, but that should be shown in the table.
