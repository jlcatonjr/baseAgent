# Your answers are recorded; the $327; registration draft 4, and seven items for you

**For:** Kevin. **From:** Jim, prepared with Claude, 25 November 2026. **Answers:** your email of today (A–C, items
1–15, and your four further points). **The draft:** `Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md`,
draft 4.

Kevin,

Thank you. Every answer is in `decisions.csv` (rows E3-A to E3-C and D3-01 to D3-15), with your email beside it word
for word. Draft 4 registers all of them.

## A correction from me

On item 9 you're right, and my note of 24 November was wrong. I wrote that a fault abandons "the block it happened in".
In fact a fault calls a full stop, so every block in flight counts for no family. Draft 4 registers it that way,
beside the X19 quote, which stays as it is. The same holds for a control that doesn't match its twin: that is a full
stop too, and draft 4 says so.

## The pilot's worst case: $327, not $363

Both figures are honest; they price different things.

- **$363** is in DESIGN.md §6. It prices every cell at the dearest card in its setting: $0.000337 a call for each
  reasoning-off cell, and $0.002353 for each medium one. That gives $36.32 a block.
- **$327.27** is what the plan and the ledger use. They price each cell at its own card: the no-rules cards are shorter
  and cost less. That gives $32.73 a block. The ledger reserves each call's own worst case before it is made, and
  settles at the reported cost.

So ten blocks fit under the $350 ceiling, with $22.73 to spare. That is less than one block's worst case, so if a stop
cost us a block, rerunning it could need a small rise in the ceiling. I've added a note to §6 so the two documents
agree.

## What's built since your email

- **Resumes (your 7).** A run stopped by the provider is resumed from its journal, never rerun, up to three times. It
  pauses 2 minutes before the first resume, then 10, then 30. A pause ends at once if the runner is stopped. The
  pauses are counted in the drain's worst case, so they fit within its limit.
- **Speed.** The bound on blocks in flight goes from 4 to 12, so the confirmatory runs can keep 48 runs busy, as you
  worked out. The exact value is still fixed at the freeze, from the probe.
- **The planning pilot.** Your point stands that a full stop loses every block in flight, so I'd rather not have all
  ten open at once in the pilot. Instead it would run as two sets side by side, five blocks each, from the same plan,
  with one ledger and one cap. A stop would then lose at most half the pilot, and about 40 of 48 runs would stay busy.
  That needs your word, because X19 says "in the planning pilot any breach is a full stop". Until you decide, the
  code makes any stop in either set stop both. That is draft 4's item 5 below.
- **The probe.** It is being rebuilt to your three requests:
  - each stage is held for 20 minutes, starting new runs as others end;
  - it runs the pilot's mix as whole blocks, eight reasoning-off runs to four at medium, with blocks in flight at the
    level divided by four;
  - a stage that fails is retested once before it caps the level.

  If the first stage, at 8, fails twice, no level is clean. The probe then stops and reports, and I'd choose a wait or
  a lower level. A run that needs a resume doesn't count as clean. The longer stages cost more than the $146 I quoted,
  so the probe's ceiling comes with its plan, from its dry run.

The battery plans follow your A to C:
- three repeats on the choose cards, with and without the stated rules;
- the default pass, once;
- the reworded question at none on all 288 items.

The worst case is about $4.58, inside the $5 battery ledger. I'll confirm it from the dry run.

## Seven items for you (draft 4, §13)

1. **X30, a medium reply that reports no reasoning.** (a) count it by run, as X26 does; (b) count it by reply, or count
   a run only past a share of its replies; (c) other. *We recommend (b).* A missing reasoning reply doesn't cost a run
   the way a breach does, and a medium run makes hundreds of calls, so a run-level count would flag almost every run.
   A missing token count, as opposed to a zero, is tallied apart, since it may be the provider's reporting.
2. **The counts: the upper bound's confidence level.** (a) a one-sided 90% bound; (b) 80%. *We recommend (a).*
3. **The counts: the allowance for losses.** (a) the count is the largest, over the families, of
   ⌈max(n, 100)/(1 − L)⌉, with L, the expected share of lost runs, at least 5%, and no top-up later; (b) L from the
   pilot alone; (c) L as a 90% upper bound. *We recommend (a).*
4. **The counts: which family sets the count.** (a) the largest n over both families; (b) the primary family's, with
   the secondary family's power reported at it; (c) other. *We recommend (a):* X15 asks for 80% power on every
   registered contrast. Each block added costs at most $32.73.
5. **X29, the pilot as two sets side by side** (above). (a) adopt; (b) one set. No recommendation: it trades your rule
   for speed.
6. **The permutation test's details (§8).**
   - Exact enumeration up to 20 non-zero differences, otherwise 100,000 resamples, from a seed fixed at the freeze.
   - The t-test decides; a disagreement is reported, not acted on.
   - At zero variance the interval is labelled degenerate.
   - Its null is symmetry about zero, which is a little stronger than "the same mean".

   Accept, or change.
7. **The four-week fallback's order (§2).**
   - First the count with all twelve cells.
   - Then the calendar from it.
   - If that runs past four weeks, drop the pair and recompute at 2.5%.

   That means the pilot's variance, not only its times, enters the cut, through the count. It uses no effect estimate,
   but you asked that the pilot's results can't steer the cut. (a) confirm this order; (b) use the floor of 100 for the
   calendar, so only the times enter. *We recommend (a).*

After the pilot come the counts, the breach threshold and the medium threshold, if (1) adopts one.

## What comes next

1. The probe's plan and the battery plans, for your D26, once their code has merged.
2. Then the battery freeze, the card screen and the planning pilot.

A one-line reply will do:

```
1 __   2 __   3 __   4 __   5 __   6 __   7 __
```

Best,
Jim
