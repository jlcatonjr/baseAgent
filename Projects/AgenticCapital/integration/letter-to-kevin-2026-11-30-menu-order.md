**Subject:** Menu order: what our records show, and yes to a version of (b)

Kevin,

Thanks for this. I think you and the referees are right, and I'd like to run the test. I had Claude go back through
the released records with your concern in mind, working with the agenticStats session on the statistics. The full
report is at `Projects/AgenticCapital/integration/menu-order-confound-2026-11-30/REPORT.md` on the repository's
`dev/main` branch. It uses only released records: the run files, the review-response package, the prompt code and
our manuscript. No new run was made. Here is the short version.

**What the records show.**

- **The odd efficiency results without the rule go with sellers' losses.**
  - GPT-4o-mini falls from 0.89 to 0.08. In 54 of its 60 rule-off runs, every one of the 15 buyer–seller pairs
    trades in every period. In those runs its efficiency sits exactly at the all-pairs value, 0.0735, about random
    trading's level. On average, its prices also drift away from equilibrium as a period goes on.
  - Luna falls 0.22. Jev, Gemma and Gemini fall by 0.035 to 0.045.
  - The falls are largest where sellers lose most. That rests on five models, and part of the link is mechanical:
    a trade between a buyer whose value is below the seller's cost must lose money for at least one of them. Gemini and
    Gemma fall by about the same and lose little.
  - Where losses occur they fall mostly on sellers, while random traders lose equally on both sides.
- **Menu order moves the price three of the five agents choose, at least with the rule on, though mostly not
  whether they trade.**
  - In John's reversed-menu diagnostic (rule on), that is GPT-4o-mini, Gemma and Gemini.
  - With the rule on, GPT-4o-mini, Gemini and Luna pick the first line on their menu most of the time, on both
    sides. For a seller, that is the price nearest its cost.
  - Without the rule, that first line becomes a price of 10, shown with a loss.
- **Sellers taking the first line is at most part of the story, and your concern doesn't depend on it.**
  - Without the rule, sellers in four models almost never pick the very first line. GPT-4o-mini's do, 13.5% of the
    time.
  - But when the standing bid is low, several of the top lines all sell at once at that bid. So a pull toward the
    top of the menu could still produce the losses.
- **The records can't separate the explanations.** Both sides' menus run low to high, so "prefers the top of the
  menu" and "prefers low prices" predict the same thing in every cell we ran.
  - A rule-only story fits as well. GPT-4o-mini, Jev and Luna already price below equilibrium with the rule on, and
    lifting the rule could simply let that lean carry sellers below cost.
  - The bundle also has one more piece. The longer menu leaves more room for a price in a reply to be read as a menu
    position: 13–20% of usable chat replies without the rule, against 0.2–1.6% in LS-A and LS-B. These are
    candidates, not confirmed misreads.

So I agree the comparison as it stands is the joint effect of the rule, the menu's content, length and order, the
wording, and possible misreads. No released record can tell them apart. Reversing the order separates the rule from
the order; the wording and the menu's length would need other cells.

**What I'd do.** Option (b), with four changes:

1. **Run all four cells fresh for each model, interleaved in time.** I'd not reuse the October rule-off cell,
   because any drift on the provider's side would then load onto whatever factor that cell stands for. It's one
   more cell per model, about $4–6 for GPT-4o-mini and $10–16 for Gemma.
2. **Settle what "rule on" means on the full menu, and count refusals by side.** If a losing choice is refused and
   the trader posts nothing, it loses its turn, which changes trading chances and when a period stops. So part of a
   "rule" effect could be lost turns. Re-prompting once after a refusal avoids that, as does showing the losing
   lines marked as unavailable. Either way, the new rule-on cell is a new treatment, not a copy of LS-B.
3. **Keep the rule-off wording, clause included, in all four cells.** That keeps the new cells tied to what the
   paper reports, and the fresh ascending rule-off cell becomes an exact repeat of LS-U, which also checks for drift.
   The wording effect itself stays untested, and we should say so.
4. **Consider adding Luna** (about $20 more). It is the other model whose sellers start losing trades, and its rule
   effect sits between GPT-4o-mini's and Gemma's, so the claim wouldn't rest on one pair.

At 60 runs a cell, the test is precise for GPT-4o-mini. For Gemma it is borderline: its whole rule effect is about
0.036, and 60 runs a cell would detect only an interaction of about half that or more, and even then would miss
it one time in five. The recorded costs put the two-model version at about $60–90, close to your $55–100, and all
five models at about $135–220. I don't think (c) is needed for the claim.

One limit to keep in view: (b) holds the menu fixed at the full band, so it tests the rule against the order. It
doesn't test LS-B's shorter menu, so Table 5's comparison itself stays a joint effect. The paper should say which
contrast each claim rests on.

**Registration.** Yes, publicly, before any run. Beyond the cells, seeds and run counts, I'd fix these in numbers:
- the primary measure, with the mechanism measures beside it: the sellers' share of losses, the signed price error,
  the share of quotes outside the no-loss range, and refusals;
- the test for "inside one agent, outside another": the difference between the two models' rule effects, within
  each order;
- for the model whose rule effect the claim says is absent, an equivalence margin, with a two one-sided test and its
  power. Gemma's released effect is already 0.036 (standard error about 0.004), so the margin will decide the
  result and has to be set knowing that;
- how the tests combine across orders and models;
- what each outcome means for the strong claim.

If the rule effects differ in both orders, and the small one stays inside its margin, the claim stands for these
models. If they depend on order, we restate it in terms of the rule and the presentation together.

**In the meantime.**
- I'd caption Table 5 as the joint effect now, and fix the "one menu order" sentence as you say.
- The within-period speed analysis (D5) now labels its rule-off comparison as "the model under LS-U's menu and
  wording, against ZI-U", not as the rule's effect. That change was made before any of its turn-path data were read.

Thanks for taking on the rest of the list; I'll read those changes when you send them.

Jim
