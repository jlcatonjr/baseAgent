# Your answers are recorded; running side by side, and what I need you to approve

**For:** Kevin. **From:** Jim, prepared with Claude, 24 November 2026. **Answers:** your emails of 21 November (4:50 pm)
and 24 November. Saturday's did reach me in the end, and both are now in the repository word for word.

Kevin,

Thank you, and sorry that Saturday's email went unanswered. It never reached the session doing the work, which is why
this morning's note asked you the same five questions again.

## What I've recorded

All of this is in `decisions.csv`, with both emails beside it:

- **X10:** the card is frozen as it is. The legal-question test goes ahead with the reworded question, at medium, on the
  choose cards.
- **X16 and X23:** the reasoning-on cells are a registered secondary family. It repeats the primary family's four
  contrasts with reasoning on, at 1.25% each. There are four cells: the no-rules and rules-stated choose cards, for ZI-C
  and ZI-U, at medium, sent explicitly. On the question you left to me, I'd keep the on-off difference out of the family
  and show it with its interval, as you proposed.
- **Luna's default:** it gets measured once with the battery, and the choose cards also get a battery run at medium.
- **X25:** the pilot's ceiling rises to $350. That covers ten blocks with four cells at medium at the worst case
  (about $327). The 4,096-token cap stays.
- **X17:** completeness is counted by family.
- **X26:** your breach rule, as you wrote it. The threshold is set at the final registration.

Your two counts (none of 1,606 reasoning-off calls with reasoning; the legal misses by card) are recorded as yours.
I'll check them against the files when they arrive.

## The release

baseAgent v1.3.0 is being cut now. It carries the confirmatory runner, the per-cell settings, your four cells at medium
and the $350 ceiling. Running side by side, the battery extensions, the registration, the pilot and the confirmatory runs
come in the 1.3.x releases that follow. Nothing in v1.3.0 needs your approval. What follows below does, before the
battery freeze.

## Running side by side: yes, and how

You're right on every point. Within a market the calls stay in order. Runs are independent, and Experiment 1's runner
already runs them side by side. The design is written, `DESIGN-E2-13.md` beside the X23 design, and our methodology and
security reviews have read it.

- **Runs, not calls, go side by side.** A pool of W workers takes runs from a queue, and up to B blocks are open at once.
  Each block's schedule is still drawn at random and written before its first run.
- **A refused call waits before its retry.** The wait grows each time, never exceeds a set maximum, and a "Retry-After"
  from the provider is honoured up to that maximum. Every attempt still reserves its worst-case cost first.
- **If one run must stop** (a breach, a provider change, a cost above its reservation, the cap), every run in flight
  stops. The blocks in flight are reported apart, by cause, and not rerun. That's the truncation you described.
- **The money bounds don't change.** Running side by side changes when we spend, not how much.

The reviews turned up four things for you to decide. My recommendation is first in each.

### A. The X19 amendment's wording

Proposed:

> Blocks open in plan order, and each block's schedule is written before its first run. Up to B blocks are in flight
> and up to W runs at a time, the values fixed at the freeze. Within a run, calls go one after another. A run's
> `position` is its place in the queue. Drift is modelled on each run's start time, and that analysis is exploratory.
> A stop abandons every block in flight. Those blocks are reported apart, by cause, and are not rerun.

Approve it, or edit it.

### B. How the pilot finds the right number of workers

- **(a) Recommended:** a separate short throughput probe first. A few runs at rising numbers of workers find the level
  the provider takes cleanly. Then the whole planning pilot runs at that one level, the level the confirmatory runs will
  use.
- **(b)** Stage the planning pilot itself across worker levels, as I first proposed.

The methodology review prefers (a). Each worker level would run over a different stretch of time, and ten blocks give
only two or three per level. So any difference between levels would be pooled into the variance that X15 sets the counts
from. The probe costs little, and it can run on the confirmatory cards with few periods. It would need its own plan and
your D26.

### C. Which blocks the reasoning contrasts use

Reasoning-on runs use more tokens and may run into rate limits more often. If they do, the secondary family can end up
complete on fewer blocks than the primary.

- **(a) Recommended:** each contrast uses the blocks complete in every family it touches.
- **(b)** Each family uses its own complete blocks.

This matters only for your two-family comparisons and for the on-off intervals.

### D. "Clean" for the confirmatory level

- **Recommended:** the confirmatory runs use a level at which no run was stopped by a provider error and fewer than 1% of
  attempts needed a retry. The level is fixed at the freeze, and the counts are set knowing it.

## What happens next

1. **I build running side by side** in a reviewed change (1.3.x). The security review's conditions are build
   requirements; none needs a decision from you.
2. **The battery extensions:** the reworded legal question at medium, the default measured, and the choose cards at
   medium. Each needs its plan, your D26 and an approval. I'll send the plan.
3. **The registration draft**, with your answers in it, for you to read.
4. **The probe**, if you choose B(a). **Then the battery freeze and the pilot.**

## The files

Plan 1's and plan 2's calls files and summaries still haven't reached the repository. The simplest route is to push them
to a branch: anything under `Projects/AgenticCapital/experiment2/results/x10/` on a branch named, say,
`kevin/x10-files`. Or send them to me again and I'll add them.

A one-line reply will do: "A approve (or your edit); B a; C a; D yes".

Best,
Jim
