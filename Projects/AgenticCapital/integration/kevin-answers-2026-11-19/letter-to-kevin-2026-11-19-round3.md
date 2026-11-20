# Plan B's results, the two stops, your X18 question, and the release

**To:** Kevin (John for the record). **From:** Jim, prepared with Claude. Drafted 19 November 2026 to answer your
round-3 email; rewritten 20 November, before sending, to answer your report on plan B.
**Answers:** your email of 19 November (round 3; `email-2026-11-19-round3.md` in this folder) and your email of
20 November on plan B (`email-2026-11-20-plan-b-results.md`). Both are recorded in `decisions.csv` (X21, X22).

---

Hi Kevin,

Thanks for running plan B, and for the careful notes. Your round-3 answers are recorded: the code card is a pilot
comparison, not registered cells, and your D26 approval covered plan B.

## 1. Plan B: what your report shows

Your figures are consistent with each other and with the run's design:
- **The ledger.** 1,653 reservations are the 1,650 recorded calls plus three failed attempts: the first attempt with
  the doubled key, and the two transport stops. The runner reserves before every attempt and keeps a failed
  attempt's reservation, so that is the expected count. $0.2181 committed is under a tenth of the $2.4653 worst case.
- **The resumes.** Each rerun skipped the calls already recorded, as designed, and a failed call is never recorded,
  so no call ran twice.
- **The counts.** On the choose cards, the usable replies you list add up to your totals: 48 + 49 + 50 = 147 on low
  and 49 + 47 + 50 = 146 on medium.
- **Reasoning off is really off.** No reply at `effort: none` carried reasoning. That is the check the setting
  needed.

I am working from your reading of the summary. Please send `calls-afdd668b2d14.jsonl` as well as the summary (both
are in `tmp/exp2-reasoning-pilot/`); we'll add them to the repository so the figures in this letter can be checked
against them. The calls file holds no key. For each call it records the first 256 characters of the reply, whether
it was legal and, if not, why. It doesn't record the reasoning text itself, only whether reasoning was present and
how many tokens it used.

## 2. The two stops

You're right that the script doesn't print the cause. The cause exists: the transport reports the curl exit code or
the HTTP status, with the key already removed. The runner prints only the kind of error and drops that message.
That is a defect, and I'll fix it so the stop line shows the cause and the run keeps a record of every failed
attempt.

Your guess is plausible. Each call in the pilot has a 60-second limit, and a medium-effort call takes several seconds
on average, so a long one could reach the limit. I can't confirm it without the cause, and the calls file doesn't
record failed attempts.

For the larger runs:
- **The production driver doesn't stop on one failure.** It retries a failed call twice. If all three attempts fail,
  it stops that run and resumes it once from its journal, on the same seed; if the resume fails too, the block is
  marked incomplete and its other runs go on. It records every failed attempt in the journal. A transient error like
  your two would be retried, not stop the run.
- **The driver's journal has the same gap.** It records the kind of error, not its cause. I'll fix both together.
- **With reasoning off, a call takes about a second**, far from the limit. Both of your stops came in the medium
  stage.

## 3. Our read on X18

**What the pilot shows.** Reasoning changes Luna's answers on the choose cards, by more than chance. Two-sided
Fisher exact tests on your counts:
- the seller with cost 73 asking 110: 20 of 50 off against 31 of 48 on low (p ≈ 0.02) and 36 of 49 on medium
  (p ≈ 0.001);
- the buyer with value 33 bidding 10: at most 1 of 50 off (49 bid 30) against 18 of 49 on low (p < 0.001) and 9 of
  47 on medium (p < 0.01), counting that one reply as a 10;
- the unconstrained buyer picking a losing price: 5 of 50 off against none of 100 on (p ≈ 0.004).

**What it doesn't show.** Each fixture is one market state asked 50 times. The pilot measures how Luna's answer at
that state is distributed under each setting. It says nothing directly about prices, efficiency or no-quote rates in
a market run.

**Our read: register reasoning off** (`effort: none`, the 64-token cap) for the confirmatory cells. The decision is
yours. Our reasons:
1. **It's the setting the rest of the record uses.** Experiment 1's core profile for Luna sets `effort: none` and leaves
   the temperature at the provider's default, and X18 already fixes the 64-token cap for reasoning off.
2. **Usability.** With reasoning on, legal replies on the core and code cards fall to 63–72%. An unusable reply is
   no decision, and nothing is substituted, so in a market run it lowers efficiency mechanically. Any efficiency
   contrast on those cards would then mix the rule's effect with lost replies. The choose cards stay usable either
   way, so this reason bears on them less.
3. **What a card tests.** The card hands the agent its rule's code. With reasoning on, a second channel of
   deliberation sits between the card and the answer, and we don't record its text. With reasoning off, the reply
   is a response to the card alone.
4. **Cost and time.** Reasoning on costs 7 to 10 times as much per call and takes 6 to 9 seconds. Both of your stops
   came with it on.
5. **The design assumes it.** The production layer has a reasoning contract: in the cohorts it covers, a reply that
   carries reasoning is a breach. The Experiment 2 driver doesn't run that check yet, but
   the registration draft plans for reasoning off. If reasoning goes on, that rule (a P03 change) and the 64-token cap
   both have to change.

**The case the other way.** Reasoning-on behaviour may be closer to what readers mean by an LLM agent: the seller
asks higher and the buyer shades lower, as a profit-seeker would. The shift is itself a finding. If you want it in
Experiment 2, I'd add it as a labelled exploratory arm on the choose cards, outside the primary family (X16 already
treats such contrasts as exploratory and unadjusted), with its own spend approval and the driver change in point 5.

**Two checks before you settle it**, both from the calls file:
- why the core and code replies were unusable with reasoning on. The `reason` field and the 256-character replies
  will show whether Luna wrote prose, chose a price off the menu, or answered in another form;
- the one reasoning-off reply that hit the 64-token cap.

Send the calls file and we'll tabulate both.

## 4. The drift check you asked about

You asked whether to re-freeze Luna's snapshot. We didn't re-freeze it. That snapshot is pinned by Experiment 1's
uniformity manifest, its tests and its recorded final controls, so rewriting it would change Experiment 1's recorded
design inputs. Instead, the drift check has a pinned-endpoint mode, `--pinned`, for Experiment 2:
- every blocking check stays on the endpoint we call, including the dated model name that pins the version (your
  X12);
- the model-level reasoning object still blocks;
- if the pinned endpoint stops being served, it still blocks;
- changes on endpoints we never call are reported as advisory, marked "not pinned".

The default, without `--pinned`, is unchanged, so Experiment 1's semantics stand. `@security` reviewed it: PASS.
Please read any advisory lines before each run; a new endpoint under the `openai` name, for instance, would show
there.

## 5. The release: two milestones

You were right to ask about this: my note and the letter disagreed, because they ran two things together. One is the
**software release**, baseAgent v1.2.0. The other is the point at which **Experiment 2 is ready for its confirmatory
runs**. They are gated by different work, so they can't share a date.

| | Milestone 1: baseAgent v1.2.0 | Milestone 2: Experiment 2's confirmatory runs |
|---|---|---|
| What it is | The framework release: toolchain pins, release files and a signed tag | The point at which the complete battery for publication can run |
| Where it stands (20 November) | The toolchain pins, mathAgents v1.2.0 among them, merged into `main`; the release branch is cut; the first release candidate (rc.1) is under review | The production driver is built and on `main`, so it ships in v1.2.0; the reasoning pilot is done |
| What it still waits on | rc.1 passing its checks, then my signed tag | The reasoning setting (X18, your decision); the wording, frozen after the comprehension battery and its one revision (X10); the pins minted into the approval; the counts from the planning pilot |
| When | Once rc.1 passes and I sign the tag. My note's "today" was too quick | When those four are in |
| What waits for it | None of Experiment 2's pilots | The confirmatory runs only |

"The battery" also meant two things:
- **The comprehension battery** is a pilot (X6, X10). It needs no release. Its 1,056 items are built and checked
  offline. The runner that asks the model is not built yet. When it is, it goes through the same gates as plan B:
  a plan hash, your approval of the spend, and a `@security` row. It runs at the reasoning setting you choose for
  X18.
- **The complete battery for publication** is the confirmatory run. It runs on the release that carries Milestone 2.
  v1.2.0 is close, and the wording, pins and counts still wait on the pilots, so that release will be v1.3.0 (§6
  says why it isn't a 1.2.x). The confirmatory runs pin its tag and wheel, and no pilot run is pooled with them.

So plan on this order:
1. the reasoning pilot: done;
2. your decision on X18;
3. the comprehension battery, once its runner and approval are in;
4. the planning pilot, through the production driver;
5. the confirmatory runs, on the release that carries all of it.

The planning pilot also needs one more gate before it can run. Experiment 2's configuration stays marked as a
draft until registration, and the driver refuses paid runs on a draft. A pilot-only gate will let the planning
pilot through without opening the confirmatory path. I'll send it with the comprehension runner and the fix for the
stop causes.

## 6. What each release carries

Our release rules settle where the remaining work goes. A 1.2.x patch release only fixes defects in 1.2.0, and the
`release/1.2` branch takes only fixes already made on `main`. Everything Experiment 2 still needs is new, so it goes
on `main`, and `main` becomes the next minor release, v1.3.0. You can use each piece from `dev/main` for pilots as
soon as it is merged; you don't wait for v1.3.0 to pilot, only to run the confirmatory battery.

| | v1.2.0 | v1.2.x (patches) | v1.3.0 |
|---|---|---|---|
| Status | rc.1 under review; then my signed tag | As needed after v1.2.0 | Not yet scheduled; the column lists what we plan to put in it |
| The cards | The card family: `cda.zi.choose` and `cda.zi.code`, the neutral wording and the descending menu, with the `market_rules` block; each card pinned by its template hash | Fixes only | The wording frozen after the comprehension battery (X10) |
| Running Experiment 2 | The production driver: custody per trader, a journal entry before each call, budget, replay and resume, the eight cells, the X20 controls (obedient replay and placebo) and the blocks | Fixes only; the stop causes could come here too, as a fix | The configuration out of draft: the reasoning setting fixed (X18), the counts from the planning pilot, and the pins minted into the approval |
| The paid gate | The Experiment 2 gate: it refuses a draft configuration, open decisions, a card whose pin differs, and a missing spend cap | Fixes only | The pilot-only gate for the planning pilot (on `dev/main` before then) |
| Pilots and tools | The reasoning-pilot runner (plan B); the drift check's pinned mode; the comprehension battery's 1,056 items, offline; the draws probe; the misread counter; the check that Experiment 1's identity is unchanged | Fixes only | The comprehension battery's paid runner (on `dev/main` before then); the follow-up checks from our review: a state-matched probe of the draws (X8), the driver's rule on replies that carry reasoning, if X18 turns reasoning on; and cost accounting for the Experiment 2 coordinator |
| Toolchain | The 1.2 line: agentteams v1.2.1, researchteam v1.2.0, mathAgents v1.2.0 | agentteams v1.2.2, with the next fleet update | Whatever the toolchain is then |
| What you can do with it | Pilots, as now | Pilots, as now | The confirmatory runs, pinned to its tag and wheel |

Thanks, Kevin.

Jim
