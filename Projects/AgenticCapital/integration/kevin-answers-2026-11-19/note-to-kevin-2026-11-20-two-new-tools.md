# X18 settled, the reasoning-on arm, and two new tools

**For:** Kevin. **From:** Jim, prepared with Claude, 20 November 2026. **Answers:** your email of 20 November with the
calls file (`email-2026-11-20-calls-file-and-x18.md` in this folder; recorded in `decisions.csv` as X18 and X23).

Kevin,

Thanks for the calls file and for running both checks. I agree with your reading of them.

## 1. X18 is settled

Reasoning off (`effort: none`, the 64-token cap) for the confirmatory cells. That is recorded as your decision.

Your checks support it, and they also support the choose card:
- **The declines.** The core and code cards ask for "the price `quote(trader)` returns", and `quote` draws at random,
  so "cannot determine without the RNG state" is a correct answer to the question as written. With reasoning off
  Luna gives it now and then (14 of 400). With reasoning on it gives it far more often (262 of 800). The choose card
  hands the draw to Luna and stays usable (7 declines in 450 calls at any setting). The cards we register are choose
  cards (X21), so nothing in the confirmatory design changes. It is a good argument for X21 to keep on record.
- **The cap hit** is the same answer in another form, so the 64-token cap stays.
- **The timeout.** With nothing recorded near the 60-second limit, the two stops remain unexplained. The runners now
  print a stop's cause and log every failed attempt, so the next stop will tell us what it was.

## 2. The reasoning-on arm (X23)

Recorded as X23. It sits outside the primary family: under X16 it is exploratory and unadjusted. It isn't built yet,
because today every cell shares one model profile. It needs:
- a reasoning setting per cell, in the configuration and in the driver;
- a larger output cap for those cells (the pilot used 4,096 tokens);
- the production layer's reasoning contract left off for those cells only;
- its own run counts and its own spend approval. Reasoning on cost 7 to 10 times as much per call in the pilot, so
  its runs cost more.

Three choices are yours:
1. **Effort:** `low` or `medium`. The pilot showed the shift at both (the seller's larger at `medium`, the buyer's
   at `low`). `low` is cheaper and was faster.
2. **Cells:** the no-rules choose cards (ZI-C and ZI-U), or the rules-stated ones as well.
3. **Runs per cell:** the same as the confirmatory cells, or fewer, since it carries no confirmatory test.

Once you choose, I'll bring the design for your approval. It doesn't hold up the comprehension battery.

## 3. The comprehension runner (X10, with X6)

Built and on `dev/main`. It sends the battery's 1,056 items (a card, then one question about it) to Luna, and scores
each reply against the answer the card's own code gives. The summary reports accuracy by card and question type,
beside what a uniform guess would score (X6).

- **At your X18 setting,** `--setting none`, the full battery is 1,056 calls with a worst case of $0.22. `--seam`
  keeps one card family (the choose cards alone are 256 calls, $0.06); `--n` sets replies per item (default 1).
- **For the reasoning-on arm,** the battery can also run at `--setting low` ($2.35 for all items, $0.58 for the
  choose cards alone). Every X10 run shares one ledger with a $5 cap, including the rerun after the wording revision
  (your X10). So plan the runs to fit: for example, the full battery at `none` twice, plus the choose cards at `low`
  twice, comes to about $1.60.
- **Running it,** from your checkout of `dev/main`, in a terminal:
  ```
  python experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna    # must exit 0
  python experiments/exp2/comprehension_pilot.py --setting none                     # dry run: prints the plan_sha256
  ```
  Send me the plan_sha256 with your approval of the spend. We file the approval
  (`approvals/X10-comprehension.json`, on `main`), and `@security` adds its row naming that hash. Then run the same
  command with `--live`.
- **What to send back:** `tmp/exp2-comprehension/calls-<first 12 of the hash>.summary.json` and the calls file
  beside it.

## 4. The planning pilot's gate (X15)

Built and on `dev/main`. The planning pilot measures run-to-run variance through the production driver, on its own
seeds, to set the counts (your X15: 3 points of efficiency at 80% power, at least 100 runs per cell).
- It runs from a checkout of `dev/main`, with a light gate like plan B's.
- It can only use the pilot seeds, and its runs are excluded from the confirmatory analysis.
- The configuration may still be a draft. The gate allows X10 to be open, but the counts should come from the wording
  you register, so I'd run it after the battery's rerun and the freeze.
- Until X23 is built it runs every cell at one setting, so for now `--setting none`. The reasoning-on cells would get
  their own pilot plan once they exist.

- **Size and cost** at `none`: 5 blocks is 40 LLM runs (8 cells × 5) of up to 3,000 calls each. Your approved cap
  must cover the worst case, $40.39; counting every retry and resume it would be $242.35. Every attempt is reserved in
  the pilot's own ledger before it is sent, so the cap you approve is a hard stop. No approval may name more than $100.
  Actual spend should be well below the worst case: plan B cost about a tenth of its own.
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

## 5. The order

1. The comprehension battery at `none` (and, if you want it for X23, the choose cards at `low`).
2. The one wording revision, the rerun, and the freeze (X10).
3. Your choices for X23, then its design.
4. The planning pilot.
5. The confirmatory runs, on v1.3.0.

Best,
Jim
