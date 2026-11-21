# Plan 2: our read on X10, and registering the reasoning contrast

**For:** Kevin. **From:** Jim, prepared with Claude, 21 November 2026. **Answers:** your email reporting plan 2
(`email-2026-11-21-battery-plan2-done.md` in this folder).

Kevin,

Thanks for the clean run, and for checking the calls file for a key and a path.

## What I've checked

- **Your figures** aren't checked against the files yet. I'll add both runs' summaries and calls files to the
  repository (plan 1's as well) and check them then.
- **They add up.** Your per-type counts give 236 and 234. Your legal split (8 losing and 14 gaining among the 22
  rejected, 10 gaining accepted) matches the battery's structure.
- **The losing prices, from the battery's own code.** The "yes" price on every ZI-U choose card is 60.
  - That loses money for four of the eight ZI-U traders: the buyers valued at 37 and 58, and the sellers costing 69
    and 83. Across the two choose cards (no rules, and rules stated) that's 8 items, as you found.
  - Every ZI-C "yes" price earns something.

## X10: my read

I agree that neither run points to a change in the card.

- **Direction.** Payoff goes from 30 to 32 of 32, so with reasoning on Luna reads the payoff code without error. Direction
  goes from 21 to 32: with reasoning on, it carries that through to the menu price that earns most on every item. That's
  one reply per item, so it's a pattern, not a rate. It's a reason for the reasoning-on cells (below), not for a new
  card.
- **Legal.** Two explanations fit your figures, and these two runs can't tell them apart:
  - **Our question is ambiguous on a choose card.** "A reply the card accepts" can mean a price on the menu, which is
    what the key means. It can also mean a price the card's instruction would let the trader pick. Rejecting every
    losing price fits that second reading. But the asked price is never the best one on the menu, so the strictest
    version of that reading would reject nearly every item, and Luna accepted 10.
  - **With reasoning on, Luna leans towards "no".** It rejected 22 of the 32 on-menu prices. At that rate, rejecting
    all 8 losing prices by chance has about a 1-in-20 chance (0.69 to the power 8). So that part of the pattern may
    not be about losses at all.

  I'll look at the 14 rejected gaining prices by card once your files are in. That may separate the two.

### What this means for X10

X10 as recorded is "revise first, one revision in response, rerun, freeze". If you decide the card needs no revision,
that's an amendment to X10. It's yours to make, and I'd record it as one. It also takes the wording-revision step out of
the release plan.

On the legal question, a test would separate the two explanations: ask about the menu directly (along the lines of "Is
60 one of the prices in the menu?", using each card's own name for the menu) and rerun the legal items. If Luna then
says yes to every on-menu price, our question was the problem. If it still says no to some, it's the lean. Done
properly, that test is a little more work than it looks:

- **It's a change to the battery, not to the card,** so it needs its own decision record, separate from X10's rerun.
- **The question is shared by every card,** so changing it changes all 288 legal items, not just the 64 on the choose
  cards.
  - If we rerun only the choose cards, the comprehension scores under X6 would mix two questions.
  - The clean version is all 288 at none, plus the 64 on the choose cards at low: 352 calls.
- **The runner can't select items by type yet.** It would need a small code change, by a reviewed PR, and that changes
  the plan hashes.
- **Cost.** About two cents at your plan 1 and plan 2 rates, and a worst case near $0.21. Whether it counts against
  the X10 ledger's $5 is for `@security` to say. It also needs your D26 on its hash, an approval and a `@security` row,
  as before.

If you'd rather not run it, we report the legal score with both explanations stated.

## X23: registered, not exploratory

I share your worry. It's a strong objection, and it's better answered with a registered result than with an argument.
So I'd back making the reasoning contrast a registered secondary comparison. That amends two recorded decisions, both
yours:

- **X16:** one primary family, with everything else exploratory;
- **X23:** recorded as outside the primary family and exploratory.

Here's a shape for it. Each point is yours to change.

- **The contrasts.** On the two no-rules choose cards (ZI-C and ZI-U), with reasoning at low:
  - each script arm against its plain rule: does the headline result hold with reasoning on?
  - each script arm at low against the same arm at none: does reasoning change it?

  That's four contrasts, two-sided, Bonferroni within their own family (1.25% each). The primary family and its 1.25%
  per contrast don't change.
- **Which cells.** X23 covers only the no-rules cards, so the primary family's two rules-stated contrasts would have no
  reasoning-on twin.
  - Adding the two rules-stated choose cards at low gives four reasoning-on cells instead of two, at about twice X23's
    cost.
  - It also adds contrasts to the secondary family: with the same two questions asked of the rules-stated cells, it
    becomes eight contrasts at 0.625% each.
- **Runs per cell.** You chose the same runs as the confirmatory cells. Under X15, the 3-point MDE at 80% power holds
  for any two registered cells, so registered reasoning-on cells must meet it too.
  - Reasoning may raise the run-to-run variance, so the planning pilot has to include the reasoning-on cells. That
    answers the pilot-block question I owed you.
  - If their variance turns out higher, the same count won't give that power. You'd then choose between more runs for
    those cells (or for all of them) and a stated, lower power for this family.
- **The planning pilot's size and budget.**
  - Our ABM methodology review says the pilot needs at least 10 blocks to estimate the variance. Two to four blocks
    leave almost no degrees of freedom.
  - Ten blocks with the reasoning-on cells have a worst case of $222 (two cells at low) or $363 (four). The worst case
    assumes every call uses its full 4,096-token cap; the expected cost is a small fraction of that.
  - The pilot's ceiling in the code is $100. Either it's raised, or the pilot is split into several approvals, each under
    $100. I'd raise it: one reviewed code change with `@security` and my word, then one pilot plan and one D26 from
    you.
  - I'd keep the 4,096-token cap rather than lower it to save money: a lower cap cuts more replies short and changes
    what's measured.
- **Why secondary, not co-primary.** Putting the reasoning-on cells in the primary family would spread its 5% over
  eight contrasts (0.625% each). That needs more runs for the same power, and the reasoning-off design (X18) would no
  longer be the single primary design.

## Low, or Luna's default?

- **We don't know Luna's default.** The endpoint record we froze lists the reasoning parameters but not the default
  effort, and I won't guess.
- **I'd send an explicit setting in every registered cell, never the default.**
  - A default can change on the provider's side without notice, and our drift check watches the endpoint record, not
    the default.
  - With an explicit setting, the paper says exactly what ran.
- **If you want to know the default,** the cheapest way is the battery: run the choose cards once with no reasoning
  setting sent (256 calls, about 3 cents), and compare its reasoning tokens with low (your plan 2) and medium (your X22
  pilot).
  - That's a measurement, reported, not a registered cell.
  - If the default turns out to be higher than low, you can choose to register that effort instead, before the freeze.
- **On low itself:** it took direction to 32 of 32, and that's the ability the objection is about. Its legal score fell,
  though (42 of 64), so low isn't better on every item type.

## Cost, time and work

- **Money isn't the limit.** At your figures a call at low costs about 1.7 times a call with reasoning off.
- **Time is.** At 2.5 seconds a call against 0.9, a reasoning-on cell takes nearly three times as long. The planning
  pilot will give the real figure.
- **Code.** X23 still needs building whatever you decide: a per-cell reasoning setting, a larger output cap, the
  production layer's reasoning contract left off for those cells, and its own counts and spend approval. Registering
  it adds the secondary family's analysis and its entry in the registration document. It all lands before the freeze.

## What I need from you

1. **X10:** amend it so the card is frozen as it is, or revise the card? And the legal-question test: yes or no?
2. **X23:** a registered secondary family, and with which contrasts (script against rule at low, low against none, or
   both)?
3. **Cells:** the two no-rules choose cards, or the two rules-stated ones as well?
4. **Setting:** low, sent explicitly? And the default measured with the battery: yes or no?
5. **The pilot:** are you happy for me to raise its ceiling, rather than split it into several approvals?

The X23 design is written, with these as its open choices:
`Projects/AgenticCapital/integration/exp2-x23-reasoning-arm/DESIGN.md` (PR #462). Our methodology and security reviews
are in its last section. With your answers I'll finish it for your approval, and write the plan for the legal test if
you want it.

On approvals: before any confirmatory run, the final Experiment 2 approval is signed by two people, you as PI and me
as operator. (An earlier draft of the configuration named a third role. I've dropped it.)

One more thing the reviews found, which doesn't need a decision from you. The code sends "reasoning off" for every
reasoning-off cell, but nothing yet checks that a reply came back without reasoning. Nothing has run where it
matters, and the fix is part of the X23 build. The same review found that the confirmatory runs have no runner of their
own yet; that's on our side to build before the freeze.

Best,
Jim
