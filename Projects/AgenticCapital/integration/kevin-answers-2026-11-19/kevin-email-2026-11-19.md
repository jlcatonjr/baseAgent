# Kevin's answers to the Experiment 2 decision memo (X1–X20)

**From:** Kevin, by email to Jim. **Relayed:** by Jim in session, 19 November 2026. **Answers:** the memo of
17 November (`../remaining-items-2026-11-16/memo-to-kevin-2026-11-17-experiment2-decisions.md`). **Recorded in:**
`../remaining-items-2026-11-16/decisions.csv`. The text below is the email as received.

---

Jim,

Thanks for the letter and the memo. Here are my answers to all nineteen, one line each, then a question on the card's wording, a request for a small pilot, and a note on your engineering items.

X1: (a) the 2×2, ZI-C and ZI-U script arms against their rules. Mixed populations for a later registration.
X2: (b) a later registration.
X3: both, as arms crossed with X1: the card as it is (no rules) and a rules-stated card. The rules are the market's rules only (how a quote trades or stands, and the period length), generated from code as an extra block. That makes four LLM cells per model.
X4a: (a) off. The tool arm can be a later registration.
X4b: (a) aligned, if the draws probe shows the pairing holds long enough to be useful; otherwise (b) live.
X5: (a) trader.surplus, earnings this period, stated as resetting each period.
X6: (b) diagnostic only. Every model runs, with its comprehension score reported beside its results, and results also shown for the models that pass.
X7: (a) the neutral-identifier variant in the no-rules arm, for both ZI-C and ZI-U, reported per model as a diagnostic outside the primary family.
X8: (a) the reversed menu as full market runs in the no-rules arm, for both ZI-C and ZI-U, with the per-state sign test as well. With X3 and X7, that makes eight LLM cells per model.
X10: (b) revise first, so the wording carries the X3 and X5 text and the X7 and X8 variants; run the comprehension battery; allow one revision in response to it; rerun; then freeze before any paid screen.
X12: Luna only for now (openai/gpt-6-luna, pinned by exact id, not the "latest" alias). Other models can come in a later registration.
X13: (a) the run is the replicate. Decision-level measures such as matched_rule and the position test are analysed with decisions clustered within runs.
X14: primary = (a) efficiency per period, averaged over all five periods per run; (b) the price path secondary; (c) the no-quote rate as a diagnostic. Warm-up: no periods dropped, since the card carries no history and every period starts fresh. No-quotes in the denominator. ITT: an unusable reply is a no-quote, with the unusable-reply rate reported per cell.
X15: a minimum detectable effect of 3 percentage points of mean efficiency between any two registered cells, at 80% power at the registered test level; (a) a planning pilot on fresh seeds (never Experiment 1's) to estimate run-to-run variance only, its runs excluded from the confirmatory analysis; counts fixed before any confirmatory run, with a floor of 100 runs per cell.
X16: (a) one primary family: the four efficiency contrasts on the core 2×2 (each script arm against its rule on the no-rules card; rules-stated against no-rules for ZI-C and for ZI-U), Bonferroni within the family (1.25% each). The price path, the no-quote rate, matched_rule and the X7 and X8 variants are secondary or diagnostic, reported unadjusted and labelled exploratory.
X17: (a) complete blocks only (a block is one seed run in every cell). A run stopped by a provider error is retried on the same seed. If budget or a rate limit ends the experiment early, the confirmatory analysis uses the complete blocks, any partial block is reported apart, and the achieved power is stated.
X18: temperature: none sent (Luna takes none; provider default, recorded). Model: openai/gpt-6-luna via OpenAI only, provider fallback off, model and provider checked on every reply, a drift check before each stage. Output cap: (b) larger, 64 tokens if reasoning stays off, with replies that hit the cap reported per cell. Reasoning: open, pending the pilot below.
X19: (a) randomized and interleaved, by block: each block runs as a unit with its cells in random order, and blocks run in sequence, so any drift over time falls evenly on every arm and a truncation loses at most the blocks in flight.
X20: all three: (a) the obedient exact-replay control and (b) the minimal-harness placebo, each on every seed of every block and required to match the plain rule runs exactly (any mismatch halts the experiment until explained); (c) the random and informed controls as in Experiment 1 (ZI-C and ZI-U, also the rule arms of the main contrasts, plus TAKE, ZIP, ZIP-posted, ZIP-tuned and GD).

The card's wording. I printed the cda.zi card for a buyer with value 33. It says what the trader's earnings are, but its last line asks for "the price quote(trader) returns," which reads as asking the model to stand in for the random draw rather than to choose a price for the trader's earnings. Look, you're the economist. What should we do here: ask the model to act as the code, or to choose the price it expects to give the trader the highest earnings?

A pilot on reasoning. I'm a little worried that running Luna with reasoning off makes it behave uncharacteristically. Before X18 is settled, may we run a small probe in your harness? The harness's own cda.zi fixture cards on the no-rules wording, sent to Luna via OpenAI with reasoning effort "none" against "low" (perhaps also "medium"), about 50 calls per card per setting, comparing the usable-reply rate, the pattern of choices, and the tokens, cost and time per call. Spend cap $5. It would run only with your go and the D26 approval. If it leads us to turn reasoning on, two things follow: the output cap has to be much larger than 64 tokens, since reasoning counts against it, and the P03 gate that sets aside a run with a reasoning reply would need to change.

Your engineering items: X9, X11 and P01-Q1 all look right to me, and I see no scientific reason against them. One note on X11: 10, 15 and 20 are also the lowest bids a buyer can make, so for buyers the counter is an upper bound on misreads rather than a count.

Best,
Kevin
