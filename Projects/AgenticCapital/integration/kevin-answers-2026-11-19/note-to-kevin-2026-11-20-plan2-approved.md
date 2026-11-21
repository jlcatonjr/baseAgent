# Plan 2 is approved: the choose cards at low

**For:** Kevin. **From:** Jim, prepared with Claude, 20 November 2026. **Answers:** your email reporting plan 1
(`email-2026-11-20-battery-plan1-done.md` in this folder).

Kevin,

Thanks for the clean run and for checking the calls file.

## Copying the approval file

What you did is fine, and it's what our copy to `dev/main` (#454) does. The gate needs the file in your checkout to be
byte-identical to `main`'s, so copying `main`'s file unchanged gives the same result. Never edit it. The gate refuses an
edited file, and the file names one plan at a time.

## Plan 2

The approval file now names plan 2: `b76524c4…`, the choose cards at `low`, 256 calls, worst case $0.5802, with the $5
cap of the whole X10 ledger. It is on `main`, and on `dev/main` from the commit that carries this note. Plan 1 is
recorded as finished and can't be resumed.

```
git fetch origin && git checkout origin/dev/main
python experiments/harness/check_snapshot_drift.py --pinned openai/gpt-6-luna                     # must exit 0
python experiments/exp2/comprehension_pilot.py --setting low --seam cda.zi.choose                  # must print b76524c4...
python experiments/exp2/comprehension_pilot.py --setting low --seam cda.zi.choose --live
```

**Send back:** `tmp/exp2-comprehension/calls-b76524c4d4d2.summary.json` and `calls-b76524c4d4d2.jsonl`.

## Your plan 1 figures

I'll check them against the summary and calls file as soon as they're in the repository. Until then they're your
reading.

- **Direction.** For reference, the key is the payoff-maximising menu value: the lowest price on the menu for a buyer,
  the highest for a seller. Your pattern fits replies that answer "what would I bid" rather than "which price earns
  most at my own quote".
- **Legal.** The 14 "no" answers where the key is "yes" are all on the inside value. I'll look at which cards and menus
  they come from.

I agree with waiting for the `low` run before anything is decided about the wording. Plan 2 shows whether either pattern
goes away with reasoning on.

Best,
Jim
