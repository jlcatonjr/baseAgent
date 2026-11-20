# Two new tools: the comprehension runner and the planning pilot's gate

**For:** Kevin. **From:** Jim, prepared with Claude, 20 November 2026. A companion to the round-3 letter and the
battery brief, both of which said these tools were still to come. Both are now built, reviewed and on `dev/main`.
Neither has made a call: you run them, and each live run needs its own approval, as plan B did.

## 1. The comprehension runner (X10, with X6)

It sends the battery's 1,056 items (a card, then one question about it) to Luna, and scores each reply against the
answer the card's own code gives. The summary reports accuracy for each card and question type, beside what a
uniform guess would score (your X6).

- **It waits for your X18 decision.** `--setting none|low|medium` is required, so the battery runs at the setting
  you register.
- **Size and cost.** The full battery is 1,056 calls. The worst case is $0.22 at `none` and $2.35 at `medium`.
  `--n` sets replies per item (default 1); `--seam` keeps only one card family's items.
- **One ledger for all of X10.** Its $5 cap covers every comprehension run together, including the rerun after the
  wording revision (your X10). Two full runs at `none` fit easily. Two at `medium` would come close to the cap.
- **Running it,** from your checkout of `dev/main`, in a terminal:
  ```
  python experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna    # must exit 0
  python experiments/exp2/comprehension_pilot.py --setting none                     # dry run: prints the plan_sha256
  ```
  Send me the plan_sha256 with your approval of the spend. We file the approval
  (`approvals/X10-comprehension.json`, on `main`), and `@security` adds its row naming the hash. Then run the same
  command with `--live`.
- **What to send back:** `tmp/exp2-comprehension/calls-<first 12 of the hash>.summary.json`, and the calls file
  beside it.

## 2. The planning pilot's gate (X15)

The planning pilot measures run-to-run variance through the production driver, on its own seeds, to set the counts
(your X15: 3 points of efficiency at 80% power, at least 100 runs per cell). My choices for it:
- it runs from a checkout of `dev/main` with a light gate like plan B's;
- the configuration may still be a draft, and X10 and X18 may still be open. The plan records which setting it runs.
  If the wording or the setting changes afterwards, the counts may need a second look;
- it can only use the pilot seeds, and its runs are excluded from the confirmatory analysis.

- **Size and cost** at reasoning off: 5 blocks is 40 LLM runs (8 cells × 5) of up to 3,000 calls each. Your
  approved cap must cover the worst case, $40.39; counting every retry and resume it would be $242.35. Every attempt
  is reserved in the pilot's own ledger before it is sent, so the cap you approve is a hard stop. No approval may
  name more than $100. Actual spend should be well below the worst case: plan B cost about a tenth of its own.
- **Running it,** from your checkout of `dev/main`, in a terminal:
  ```
  python Projects/AgenticCapital/experiment2/sim/exp2_pilot.py --blocks 1-5 --setting none    # dry run
  ```
  As with the battery: send the plan_sha256 and your approval, we file `approvals/X15-planning-pilot.json` with
  `@security`'s row, then run the same command with `--live`. The hash covers the configuration and the code, so take
  it from a dry run made just before you approve.
- **What it reports:** each cell's efficiency per block, with its mean and variance. It saves this to `summary.json`
  in its journal folder, `tmp/exp2-planning-pilot/journals/<first 12 of the hash>/`.
- **If it stops.** Within a block it retries a failed call twice and resumes a stopped run once. A process that is
  interrupted can't be rerun on the same blocks, because each block's folder is written once. Send us the folder
  rather than rerunning it.

## 3. The order, unchanged

1. Your X18 decision, after the calls-file checks in the letter.
2. The comprehension battery, then the one wording revision and the rerun.
3. The planning pilot.
4. The confirmatory runs, on v1.3.0.
