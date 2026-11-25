# Your conformance review: all seven confirmed and fixed, and two things for you

**For:** Kevin. **From:** Jim, prepared with Claude, 24 November 2026. **Answers:** your email of tonight (the runner
read against X19).

Kevin,

Thank you. Your Claude was right on all seven points, and on the three missing tests. Each one is fixed in a reviewed
change, with a test that fails without the fix. Our security and methodology reviews read the fixes and caught four
more things, which are fixed too.

## What changed

1. **The drain's worst case** is now the open blocks' runs divided among the workers, *plus* the longest run. The run
   that ends last can't start until the others leave a worker free. Your example now gives 3.67 run lengths against
   the true 3.
2. **The drain's limit** is now also checked as each run ends, and by the scheduler, which wakes at the limit even when
   no run is asking for a call. A drain whose last calls are out when the limit passes is a full stop. One refinement
   from the methodology review: the limit is a full stop only while some run of an open block is still running or
   waiting, so a drain that finished in time is never logged as a deadline stop.
3. **The pilot:**
   - a cost above its reservation is now a full stop, as in the confirmatory runs;
   - the mean and variance take closed blocks only, from every invocation of the plan. Runs in abandoned blocks are
     reported apart, and the variance is also shown with them included;
   - a restart after a stop needs your ruling recorded in the approval, as in the confirmatory runner. The pilot's
     summary is now written even when it stops on a fault, so a fault can't slip past that check.
4. **Breaches** are counted by cell from the run journals themselves, over every invocation and including abandoned
   blocks. The runs started in each cell are counted beside them, so X26's threshold can be read as a rate. Every
   summary is kept, not overwritten. A breach found at a resume now counts as a breach, under the same rule as any
   other.
5. **Whether a block was in flight at a full stop** is now decided as each run ends, in that run's own thread. A
   block whose runs all ended before the stop is closed, however late its last result is processed.
6. **The blocks complete in both families** are now computed for each pair of families. A contrast across two
   families uses the blocks complete in those two, not in all four. The methodology review caught my first version,
   which took all four.
7. **The test** is fixed.

The three tests you found missing are there: a block complete for one family when a full stop catches the other; the
cost and provider-change stops with runs side by side; and a real run passing the drain's limit while its calls are
out.

## Two things for you

**A. A fault's own block.** A fault is an error that isn't one of X19's stops, such as a code error or a control that
doesn't match its twin. It stops everything, and I abandon the block it happened in, even when the faulty run was that
block's last. X19's wording doesn't list a fault among the full stops, so that goes beyond its letter. I'd keep it,
because it fails closed: a block that held a fault isn't counted.

- **(a) Recommended:** keep it. A fault's block counts for no family.
- **(b)** Follow the letter. That block closes and counts for every family the faulty run doesn't touch.

**B. For the counts, not now.** The registered contrasts are within-block, so the methodology review suggests the
pilot's power should come from the variance of the paired differences, not each cell's own variance. Both can be
computed from the pilot's summary. I'll put the choice in the counts plan for you.

## Where things stand

The fixes are merged into the development branch, with CI green. Each check you asked for was also tested by breaking it on purpose: all 32 such breaks were caught. Then come, as before: the probe's
plan and the battery extensions' plan for your D26, then the registration draft.

A one-line reply will do: "A a" (or b).

Best,
Jim
