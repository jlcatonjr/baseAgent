# T5-1 departure: jev-1.13's argmax check accepts one reporting unit (0.01)

**Decided** by Kevin Vallier, as PI, on 24 October 2026 at about 22:10 EDT ("I agree. Let's do the steps."), on James
Caton's reading of the same day (email of 9:54 PM EDT, thread "Exp 1 T5-1: gemini-2.5-flash-lite stopped by Google AI
Studio's rate limit"). Recorded by Kevin's Claude.

**Timing.** The decision was made after the reply-level argmax check and before any market measure of jev-1.13 was
seen. The last paid run of T5-1 ended at 17:57 EDT on 24 October. jev-1.13's analysis (`t51_run_model.py analyze`)
stopped at A10's argmax check at 20:07 EDT and wrote no output. The count of every case below was made at about
20:30 EDT and repeated at 22:13 EDT, reading only the recorded choices and probabilities. Neither Kevin nor his Claude
has seen a market measure of jev-1.13: its directory has no ANALYSIS.json and no verdict sheet.

## What changes and what remains

The only change: A10's argmax check for the decisions-only model accepts a returned option whose recorded probability
is at most one reporting unit (0.01) below the highest recorded probability, rather than none. Anything larger still
stops the analysis, and everything else in A10 is unchanged. To complete it:

1. this record, with the counting script (`experiments/harness/t51_jev_argmax_census.py`) and its output
   (`T5-1-DEPARTURE-jev-argmax-census.txt`, beside this file), committed;
2. a new analysis version with tests, frozen, which applies the tolerance and accepts jev-1.13's plan c1 under this
   departure only;
3. jev-1.13's analysis run on it and reported with the counts beside the strict check's verdict (which stops), its
   results labelled as carrying this departure.

jev-1.13 is reported on its own and never pooled with the chat models, so the departure does not reach their results;
gpt-4o-mini, Gemma 4 and gemini-3.1-flash-lite were analysed under the registered version.

## Why

The counts (output beside this file; 940 runs: pilot, confirmatory and finer grid):

| Phase | Cell | Usable replies checked | Below the argmax | Runs holding one |
|---|---|---|---|---|
| confirmatory | LS-A | 470,498 | 784 | 159 of 160 |
| confirmatory | LS-U | 387,323 | 312 | 172 of 240 |
| confirmatory | LS-B | 239,514 | 83 | 64 of 160 |
| confirmatory | LT-B | 518,599 | 65 | 61 of 240 |
| confirmatory | LL-B | 43,968 | 17 | 14 of 60 |
| diagnostic (finer grid) | LL-B-g1 | 23,100 | 4 | 4 of 30 |
| pilot | five cells | 89,240 | 74 | 28 of 50 |
| **all** | | **1,772,242** | **1,339 (0.076%)** | **502 of 940** |

None was unverifiable. In every case the returned option's recorded probability is exactly 0.01 below the highest (the
API reports probabilities to two decimals); the returned option is the second-ranked in 1,338 cases and the third in
one.

Rounding cannot reverse an order, and a choice sampled from the reported distribution would often fall more than one
unit below the top, not always exactly 0.01 under it. So at near-ties the counts are consistent with jev's choice and its
reported probabilities coming from slightly different numbers. The adapter copies the choice and the probabilities exactly as the API returns them,
so this is a property of the API, not a defect of the harness or the recording. The check, which fails closed (Jim's
note of 2 October), worked as written: it was meant to catch defects on our side, such as a renamed field, and what it
found is that jev's argmax holds to within one reporting unit rather than exactly.

## Considered and not used

- Reporting jev only descriptively under the rule as registered: defensible, but it gives up a model the study paid for.
- Dropping the 502 affected runs as a safeguard: it would remove more than half of jev's runs.

## For later runs

Running the argmax check at the plan stage would have caught this in the pilot, which holds 74 of the cases (Jim,
24 October).
