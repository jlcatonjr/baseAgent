# Your stop rule, as reviewed, and what comes next

**For:** Kevin. **From:** Jim, prepared with Claude, 24 November 2026. **Answers:** your email of this afternoon (A, B and
the clean level).

Kevin,

Thanks. Everything is recorded: B as you read it, the on-off difference out of the family, and your clean-level rule,
which I've taken.

## A: your change, reviewed

Both reviews accept it. Our methodology reviewer found no reason against it, and says it removes a dependence on timing
the old rule had. With the old rule, which blocks a breach cost depended only on when it happened. With yours, the open
blocks run to the end. They asked for two additions, and our security reviewer asked for the same.

1. **A second breach is a full stop.** A breach most likely comes from the provider. If OpenAI changed Luna's reasoning
   default, every reasoning-off run in flight would breach one by one while the open blocks finished. That's up to
   about 36 hours of runs we'd discard. So a breach in a second run, before the halt, stops everything. The data
   justify the trigger: with none in 1,606 calls so far, two independent breaches within one drain would be unlikely.
2. **In the planning pilot, any breach is a full stop.** The pilot is where we want to catch a systemic fault cheaply.
   Your rule applies to the confirmatory runs.

Two smaller points:
- A drain has a time limit, fixed at the freeze, and reaching it is a full stop.
- Breaches are counted for each cell over every run, including runs in blocks a later full stop abandoned, so the X26
  threshold sees them all.

The X19 wording, with your change and these additions:

> Blocks open in plan order, and each block's schedule is written before its first run. Up to B blocks are in flight
> and up to W runs at a time, the values fixed at the freeze. Within a run, calls go one after another. A run's
> `position` is its place in the queue. Drift is modelled on each run's start time, and that analysis is exploratory.
> A block is in flight from the writing of its schedule until all its runs finish. A breach (X26) stops only the
> breached run: no new block opens, the blocks in flight finish with every call still checked, and the experiment then
> halts until you rule. A breach in a second run before that halt is a full stop, as are a provider change, a cost
> above its reservation, and the cap. A full stop stops every run in flight. A block in flight at a full stop counts for
> no family, is reported apart, by cause, and is not rerun.

If that reads right to you, I'll take it as final. If not, edit it.

## Where things stand

- **baseAgent v1.3.0 is being cut now.** It carries the confirmatory runner, the per-cell settings, your four cells at
  medium, the $350 ceiling, and the records of your decisions.
- **The 1.3.x releases that follow carry:**
  - running side by side, built to this wording and the security review's conditions;
  - the throughput probe;
  - the battery extensions;
  - the registration draft.
- **For you, in order:**
  - the probe's plan and the battery extensions' plan, each for your D26;
  - then the registration draft to read;
  - then the battery freeze and the planning pilot.

Best,
Jim
