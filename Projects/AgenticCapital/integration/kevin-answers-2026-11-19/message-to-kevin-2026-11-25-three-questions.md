# Experiment 2: three quick answers before the battery and probe plans go to you

**For:** Kevin. **From:** Jim, prepared with Claude, 25 November 2026. **Goes with:** the cover note for registration
draft 3 (`note-to-kevin-2026-11-25-registration-draft3.md`, in this folder).

**Subject:** Experiment 2: three quick answers before the battery and probe plans go to you

Kevin,

The cover note covers registration draft 3 and its 15 numbered items. This message is separate. It has three
questions, lettered A to C so they don't clash with the note's numbers. Your answers let us fix the battery plans
before we send them for your D26 approval, which follows as soon as the code merges. We'll tell you when.

**A. The battery extensions you asked for (E2-11): one repeat per item, or three?**

- **What runs:**
  - the original legal question and the reworded one ("Is 60 one of the prices in the menu?", in each card's own
    words) together, on the choose cards at medium, so both are compared at the same setting;
  - one pass of the full battery with no reasoning setting sent, so Luna uses its own default.
- **Worst-case cost at one repeat:** $0.72 for the choose cards at medium and $2.35 for the default pass. Both are
  charged to the same $5 ledger as your earlier battery runs. Those two runs spent about $0.07 by your figures, so
  about $4.93 is left.
- **Why three might matter:** our methodology review found that only 8 items can tell your two explanations apart
  (a losing price on the menu that Luna rejects). Those are the ZI-U items where 60 loses money. With one call each,
  that is thin.
- **What three would cost:** three repeats on the choose cards come to $2.17. With the default pass and item B, the
  worst case is $4.58, which fits under the $5 ceiling with about $0.35 to spare. A worst case assumes every reply
  reaches its token cap, so the real cost should be well below it.

  Your choice:
  - (a) one repeat;
  - (b) three repeats on the choose cards only (the default pass stays at one).

**B. The reworded question at none on all 288 items: include it or skip it?**

- This is our proposal, not your request. It is the note's item 4.
- It costs about $0.06, and it keeps the X6 comprehension scores from mixing two questions.
- (a) include; (b) skip.

**C. "The choose cards."** We have taken them to be the `choose` cards with and without the stated rules, not the
neutral or reversed variants. (a) yes; (b) include the neutral cards as well, which would test whether the lean comes
from the market framing. That goes beyond what you asked, and it would add cost.

**For your information, not a question: the throughput probe (X27).**

- **What it's for:** it finds the highest number of runs at a time that the provider handles cleanly. "Clean" is your
  and my X27 definition: no run stopped by a provider error, and fewer than 1% of attempts retried. The planning pilot
  and the confirmatory runs then use that level. It can go down later, never up.
- **The design, which is mine under X28:**
  - short one-period market runs in five stages, at 8, 16, 24, 32 and then 48 runs at a time;
  - on the four medium cells, which rate-limit first, and LC-0, which times the reasoning-off setting;
  - it stops at the first stage that isn't clean.
- **Cost:** in the current dry run, the worst case is $146 if every call reached its token cap. The driver change now being built may move this slightly. The ceiling is a hard stop at $160. The real
  cost should be lower, because replies rarely reach the cap and the probe may stop early.
- **What you'll need to do:** give its D26 approval against the plan's hash, with the battery's. If you see a problem
  with the cells or the stages, tell me before then.

**From the note, before the planning pilot:** items 1–3 (the X9 card screen, which runs before the pilot), item 7 (the
retry limit) and item 9 (a fault's block). The rest can come any time before the freeze.

Nothing in this message is a spending approval. Each D26 still names a plan's hash.

Best,
Jim
