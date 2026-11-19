# Experiment 2: where the model stands, and what you can do now

**To:** Kevin (John for the record). **From:** Jim, prepared with Claude, 19 November 2026.
**Answers:** your email of 19 November, 08:25 (kept verbatim in `emails-2026-11-19-round2.md` beside this letter;
recorded in `../remaining-items-2026-11-16/decisions.csv`).
**Exposure:** nothing here was written from Experiment 1's LLM-arm results (D9).

---

Hi Kevin,

Thanks for the answers. They're all recorded. In short:
1. you can keep running pilots now, starting with the reasoning pilot, which is cleared to run;
2. you can begin the next experiment once baseAgent v1.2.0 is released and pinned.

**On the release number:** it is v1.2.0. The 1.1.2 in my note was a mistake; sorry for the confusion.

## 1. Your answers, as recorded

- **X21:** `choose`, with my caveat accepted. The baseline is the plain ZI-C and ZI-U rule arms.
- **X4b:** aligned. You adopted the criterion and the probe meets it, so every cell's pin carries
  `draws: "aligned"`.
- **X7:** the neutral card replaces the identifiers and the prose words that cue double auctions, as the prototype
  does.
- **X16:** two-sided.
- **X12:** the frozen snapshot, the drift check before each stage and the per-reply check meet your exact-id intent.
- **X6:** the pass rule is deferred, with your reason. Luna's comprehension score is reported per item type beside
  the uniform-guess baseline, and the pass rule is set in the registration that adds models.
- **X20:** the reversed cells are compared with a plain twin that holds the same descending menus.
- **X22:** your D26 approval, for the plan as priced (§3).

**Please confirm one reading of mine.** You wrote that the two card types in the pilot give "a small look at what the
code reading would have shown". I've recorded that as: the code card is a pilot comparison, not registered cells.
Say if you meant otherwise.

## 2. The state of the model

Everything below is on `dev/main`, tested, and makes no model call unless you run the pilot.

- **The cards.**
  - Two wordings:
    - `choose`, the ruled one;
    - `code`, the original "report what the random draw returns" reading, kept for comparison.
  - Three variants of each:
    - the trader's own card, `cda.zi.<w>`; with the extra `market_rules` block it is the rules-stated arm;
    - the neutral card, `cda.zi.neutral.<w>`;
    - the reversed-menu card, `cda.zi.reversed.<w>`, with traders built on descending menus.
  - Each card has its own pin.
  - I retired the third reading, `hole` (the draw removed), because it loses your obedient-replay control.
- **Your eight cells** use `cda.zi.choose`, `cda.zi.choose` with the rules block, `cda.zi.neutral.choose` and
  `cda.zi.reversed.choose`, each under ZI-C and ZI-U.
- **The controls.**
  - In tests, the obedient replay and the placebo both reproduce the plain runs exactly on every card without the
    rules block, including the reversed ones against their descending twin. On the rules-stated card the placebo
    does too; the obedient replay executes a card's code blocks, and the rules block mixes code with prose, so the
    placebo is that card's control.
  - The placebo needs aligned draws, which X4b now provides.
- **The comprehension battery.** 1,056 items over the nine card configurations that remain (its `build` output
  today; the 1,536 in my last letter included the retired cards). Answers come from the code, the states are disjoint from the run world, and a
  uniform-guess baseline is reported for each item type.
- **The misread counter, the draws probe and the registration draft** (draft 2, with your answers in it).

## 3. You can keep running pilots

**The reasoning pilot (X22) is cleared to run.** Your D26 approval, my go, an `@security` live-spend review, and an
approval file on `main` that names this exact plan are all in place. The plan is the one you approved by its price:

- **8 cards:**
  - the five October `cda.zi` fixture cards (buyers 110 and 33, sellers 10 and 73, the ZI-U buyer 33);
  - the three `cda.zi.choose` fixtures (buyer 33, seller 73, ZI-U buyer 33).
  - The choose family has no buyer-110 or seller-10 fixture, so it is three, not five.
- **Settings:** reasoning none, low and medium, with caps of 64, 4,096 and 4,096 tokens; 50 calls per card per
  setting.
- **Size:** 1,200 calls, with a worst case of $1.79 against your $5 cap.

To run it, from your own checkout of `dev/main`, which holds the runner and, since our sync PR of today, the approval
file (the gate requires the file in your checkout to be byte-identical to `main`'s):

```
git fetch origin && git checkout origin/dev/main
python experiments/harness/check_snapshot_drift.py openai/gpt-6-luna     # Luna's endpoint still matches the snapshot
python experiments/exp2/reasoning_pilot.py --seam cda.zi.choose          # dry run: reads no key, calls nothing
```

The dry run must print `plan_sha256 ffe50a38be79900b38de42c3a24fddf3583da1663c4df233cbce175e32d44511`. If it prints
anything else, the code has moved since the approval: stop and tell me, and we'll re-approve. If it matches, run the
same command with `--live` in a terminal. Your OpenRouter key goes in the repository-root `.env` as
`OPENROUTER_API_KEY=`.

The run:
- checks every reply's provider (OpenAI) and model;
- reserves each call's worst case in a ledger before sending it, and stops at the cap;
- writes the calls and a summary under `tmp/exp2-reasoning-pilot/`.

Please send us the summary file, `tmp/exp2-reasoning-pilot/calls-ffe50a38be79.summary.json`.

**One caveat about the comparison it gives you.** The October `cda.zi` card and `cda.zi.choose` differ in two ways:
the ask (report the draw versus choose for earnings), and your X5 reset sentence, which the October card lacks. The
card that isolates the ask is `cda.zi.code`: the October ask with the X5 sentence. If you'd like the clean look,
adding its three fixtures makes 450 more calls, about $0.67 more at worst ($2.46 in all, under the cap). That needs
your D26 approval for the larger plan. Say yes and I'll prepare it.

**What comes next in the pilot stage:**
- **The comprehension battery's paid run,** at the reasoning setting the pilot points to (X18). Its runner and
  approval are prepared after we read your pilot summary.
- **The planning pilot (X15),** on fresh seeds, to set the counts. It needs the production driver (below), and it
  runs as a pilot before the release.

## 4. The next experiment begins once v1.2.0 is pinned

Before the release, `dev/main` needs:
- **The production driver (P03).** It runs blocks of one seed in every cell, in random order (X17, X19), with
  aligned draws, the X20 controls on every seed, retries on the same seed, and the drift checks. If the pilot leads
  to reasoning being turned on, the driver also gets the larger output cap and the change to the rule that sets aside
  a run with a reasoning reply.
- **The frozen wording and pins.** The wording follows the battery (X10: run, allow one revision, rerun, freeze).
  The pins are minted into the Experiment 2 approval.
- **The counts,** from the planning pilot, with your floor of 100 runs per cell.

Then we release baseAgent v1.2.0. The confirmatory runs pin its tag and wheel, as Experiment 1 pinned its own. No
pilot run is pooled with them. I won't give a date for the release yet: it also waits on the toolchain releases it
pins.

## 5. Questions

1. Is my reading in §1 right: is the code card a pilot comparison and not registered cells?
2. Do you want the reasoning pilot extended with the three `cda.zi.code` cards (§3)?

Thanks, Kevin.

Jim
