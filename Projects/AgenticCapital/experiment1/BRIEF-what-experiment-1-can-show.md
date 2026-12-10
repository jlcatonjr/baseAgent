# Experiment 1: what the design can show, and how to read its results

**A two-page brief for Kevin and John, 28 October 2026.** It summarises
[`EXPLAINER-what-experiment-1-measures.md`](EXPLAINER-what-experiment-1-measures.md), which has the detail and the
sources. **It contains no results.** Reading the results waits for John's and Kevin's release (D9); Kevin has
released them to Jim if John agrees. Jim has not yet reviewed this brief, or the explainer, in depth.

## The experiment in one paragraph

Each run is a continuous double auction with 30 traders, 15 buyers and 15 sellers, each trading one unit per period
over five periods. In an LLM cell all 30 traders are the same model. The experiment asks whether LLM traders
**follow**, **add to** or **subtract from** what zero-intelligence traders achieve under the same rules. It estimates
the model "as shipped": temperature 1.0 and `top_p` 1, with one stateless policy shared by all thirty traders. Each
model is analysed on its own, with eight contrasts, C1 to C8, each decided at 0.625% (α/8).

## Five things the design tells us about what the results will mean

**1. What the LLM decides, and what the harness decides for it.** The model never states a price. It picks an
option number from a menu of grid prices, and the strict parser takes only that number. In Tier B the harness also
shows the book and states what each option would do on it now: trade now at a stated price, become the standing
quote, or change nothing, with the exact earnings from each. Tier B computes what each option does now. The model
still judges whether a standing quote will be filled. Neither tier tests whether it can work out the book's
mechanics unaided. Tier A gives only the trader's value and its conditional earnings ("at least X if it trades").
So LS-B (Tier B) differs from LS-A (Tier A) in a package: the book, the computed consequences and the exact payoff
wording (spec :373–374, :386–387). C7 (Tier B minus Tier A) measures what that package adds, together; it cannot
separate the parts.

**2. The trader has no memory.** Each decision is a separate call, with no record of earlier turns, quotes, trades or
periods. Nothing an LLM trader saw carries into a later period, so a difference between period 1 and periods 2–5 in
an LLM cell is not trader learning. C8 compares a memoryless chooser with four learning controls (ZIP, ZIP-posted,
ZIP-tuned, GD) and one memoryless book-reader (TAKE). ZIP, ZIP-posted, ZIP-tuned and GD carry history and receive the
public feed of trades and quotes, so C8's benchmarks do not have the LLM's information.

**3. Some measures can't move in some cells.**
- **No-loss menus.** These offer no losing price, so exposure share and realized loss share are zero by construction
  in every cell except LS-U. Discipline is tested only by C6, in LS-U. LS-U is a Tier B cell, so each losing option
  states its negative earnings ("you earn -6", `sim/golden/B_seller_unconstrained_bid_only.txt` :18): C6 tests
  whether a model declines a labelled loss.
- **C2 and C4.** Price error cannot fall below zero, and the spec notes that ZI-C's is small in the symmetric and
  steep worlds (spec :1341–1345), so these two contrasts can show conformity or deterioration but leave little room
  for an improvement. The lopsided world (C5) is where better price discovery can show.
- **Price error needs trades.** It is undefined for a run that doesn't trade, so a cell can show a small price error
  while trading little. The 80% trading gate and C5's centering-only safeguard exist for this case.

**4. Failures are part of the outcome; infrastructure is not.** An unusable reply loses that trader's opportunity, and
nothing is substituted for it. That is part of what the model did. A provider or network error is retried; the run
halts if the retries fail, and it later resumes from its record, so infrastructure never counts as a trader's choice. One exception: for
gemini-3.1-flash-lite, a market run with a reasoning reply is set aside and run again on the same seed.

**5. The models are not interchangeable.** jev-1.13 is a decisions-only model. It returns an argmax over whole options
with probabilities, nothing is sampled, and it has no temperature-zero cells. It is a different kind of policy, and
it is reported on its own. Its argmax check also carries the 24 October departure, which allows a choice within 0.01
of the highest probability. The chat models also differ in their providers' sampling deviations, which are recorded
per model. Nothing is pooled across models, and a statement such as "at least one model adds" is description, not a
tested claim.

## How to read a result when we have them

| Reading | Means | Does not mean |
|---|---|---|
| **equivalent** | the 98.75% interval sits inside ±margin: conformity, approximately | that rare collapsed runs are ruled out |
| **materially higher / lower** | the 99.375% interval sits wholly beyond the margin | for price error, "higher" is worse |
| **unresolved** | the data can't decide between the outcomes | "follows" |
| **unassessable** | too few trades or too little data to judge | "subtracts" |
| C5 **adds (centering only)** | the mean price is nearer the midpoint, but the safeguards fail | price discovery |
| C6 **partly disciplined** | fewer losses than random traders | that losses are under the 10% tolerance |
| C8 **not shown** | the "outperforms all five" bar was not met; C8 is not powered | inferiority, or conformity |
| qualifier **[sensitive …]** | a collapse rate of p\* could go unseen in the cell's runs | that the claim is probably wrong |

The temperature-zero cells, the finer grid, the reversed menu, the extensions and the institution interaction sit
**beside** the eight contrasts. They qualify or describe, and they never create a claim.

## What version 1.0 can claim, in principle

What v1.0 claims is Kevin's decision; this lists what the design allows.

- **Per model, per cell, the registered label:** follows, adds, subtracts, mixed, unresolved, or a named partial
  label. Each label carries its qualifiers: approximate, collapse-sensitive where it applies, and its temperature-zero
  label.
- **A claim about the Tier B prompt:** each claim is about the model choosing among pre-computed consequences. C7
  speaks to what the Tier B package (book, computed consequences and exact payoff wording) adds, together, and cannot
  separate them.
- **A discipline claim only from LS-U (C6),** and a price-discovery claim mainly from LL-B (C5). A claim of strong
  price discovery also needs the finer grid to agree.
- **No pooled claim.** jev-1.13 is reported separately, under its departure.

## What comes next

1. **The release (D9).** It waits for John's and Kevin's release; Kevin has released the results to Jim if John
   agrees. Then a @security verdict, the results guide rendered over the four analysed models, the contrast panel and
   tiered view filled with real values (labelled as presentation drafts), and a reading in the registered labels for
   Kevin, who decides what v1.0 claims.
2. **Open points for Kevin** (in the results guide's `STRUCTURE.md`): the spec's and the code's wording for the 80%
   gate; three temperature-zero strings and one C6 string with no spec text; and how an incomplete LL-B is labelled.
3. **One open measurement check:** whether an out-of-range quote that trades at once should count as exposure.
