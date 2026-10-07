> **Superseded, not sent (Jim, 2026-10-07).** Events overtook this draft: Kevin re-pinned to v14 (PR #22), the instance moved to Lean v4.34.1 (PR #35), and the Experiment 1 correspondence (harness-a12-v5 / v15) continued in the separate Kevin-status thread. Kept as a record only.

**Subject:** `harness-a12-v4` (gemini's R28 fix) and your v14 re-pin are both in `main`: thank you. Next, the v4 screens; spec v3.3 for John; four scoring questions; a note on the proof tools (nothing for you to do)

*Draft for Jim to send. Strip this block before sending.*
- *This letter merges and replaces two drafts:*
  - *`message-to-kevin-and-john-2026-10-05.md` (R28, v13, the spec, the battery, the scoring questions);*
  - *`letter-to-john-and-kevin-2026-10-05.md` (mathAgents ready to use).*

  *It is updated to the state at 02:30 UTC on 6 October:*
  - *`harness-a12-v4` is cut on `f3e034f`;*
  - *mathagents v0.2.3 is released;*
  - *mathAgents' CI fix is merged (PR #11, `e2211a6`);*
  - *the Lean-version rules are merged in baseAgent PRs #16 and #17.*
- *Check before sending:*
  - ***§5, the battery figures:** neither draft's numbers are current. Fill in the R1-min progress and spend, or cut
    to "under way; I'll reconcile when it ends".*
  - ***§4 is deliberately for information only:** mathAgents is optional for Kevin and John, and maintained by Jim
    (Jim, 6 October). Keep any edits in that spirit.*
  - ***§4, CI:** baseAgent PR #18 (adopting v0.2.3) has its CI re-running. Two runs of the Lean gate (20:45 UTC on 5
    October and 02:03 UTC on 6 October) were killed partway, with no error from our code. If the re-run passes,
    say v0.2.3 is adopted. If not, keep the wording as it is.*

Hi Kevin and John,

**In brief:**
- **Kevin: `harness-a12-v4` is cut, and your v14 re-pin is merged** (§1). v4 extends R28 to gemini's audio, image and
  audio-cache prices, as you proposed, and adds a preflight check that would have caught this. The one step left
  is to screen every model at v4.
- **Thank you for v13 and v14** (§2). Both are merged, and every cell mean is unchanged.
- **John:** spec Part A v3.3 and Parts B–D v0.12 are ready to review now (§3).
- **The proof tools (mathAgents) are optional, and they're mine to maintain** (§4). Neither of you needs to adopt,
  install or manage anything. Today's red CI marks were GitHub's doing, not our code.
- **Four short questions on scoring decision accuracy** are in a separate note (§6).

## 1. gemini and R28: done, in `harness-a12-v4`

You were right, and thank you for the clear diagnosis. The recipe required every audio, image and audio-cache price
to be zero, and R28 let through only cache writes and web search. gemini's pinned Google AI Studio endpoint prices
all three, so its screen stopped before any call.

**What changed in v4, as you proposed:**
- `audio`, `image` and `input_audio_cache` join R28's unreachable components, on the same terms as haiku's cache
  writes.
- **The test:** a component counts as unreachable only if the sealed request can't trigger it. Our requests are
  text-only: no attachments and no audio output.
- **The guard:** the working backstop is the existing halt on a reported cost above its reservation. A modal
  surcharge would show up in the provider's reported cost, and that halt stops the run. A halt on audio or image
  usage keys was added too, but our receipts carry only token counts and cost, so it can't fire on the production
  path. A receipt settled without the provider's cost is flagged `cost_unreported_r28`. Each flagged receipt is
  reconciled against OpenRouter's generation stats before results are reported. (Details: "What the extension
  does not do" in `harness-a12-v4-repin.md`.)
- A nonzero `request` price still fails closed, and nothing else in the spending rule changed.

**So this can't happen again,** the preflight now builds the pricing recipe for every roster and reserve model, at
both temperatures, offline and with no calls. A model the recipe refuses now fails the preflight, not the screen.
The point is mine to own: the 4 October preflight never built the recipe, so it couldn't catch this.

**Your v14 re-pin is merged** (PR #22, 6 October). I checked it against the tag before merging. With the tag
nested and no API key set, all 169 tests pass (57, 79 and 33), the repository's preflight test passes at v14,
and the configuration pins `f3e034f` in full.

**Left on your side:**
- Screen every model at v4, at both temperatures. Your 5 October check screens at v3 are recorded but void at
  this re-pin, as you noted.
- gpt-4.1-mini stays in reserve. The preflight builds its recipe at v4.
- Before any result is reported, reconcile each receipt flagged `cost_unreported_r28` against OpenRouter's
  generation stats. That's one of R28's conditions still pending (`harness-a12-v4-repin.md` lists them).

## 2. Thank you for v13 and v14

**v14 is just as careful:** 44,000 control runs, with 0 violations, 0 replay mismatches, and all 1,692 cell means
equal to v13. The analysis is frozen again, with the v13 freeze archived together with its reason.

The v13 switch-over was thorough too:
- **Controls:** 44,000 runs, and every cell mean is unchanged from v12.
- **Analysis:** frozen again, with the v12 freeze archived together with its reason.
- **Comparator block:** regenerated.
- **Fixture cohorts:** marked as agreed, and all 168 tests pass.

The branch is merged.

**Your other 5 October answers are all in place:**
- the `harness-a12-v3` tag;
- Lean stays at v4.32.1, with the lakefile change (`59147bb`) kept;
- the 11 merged `agentic-capital-*` branches are deleted, each checked to be fully in `main` first.

**Spending.** I'll watch the OpenRouter account from the first screen call at v4. That's against your estimate of
$375–595 for the study, and at most $1,089 with the retry allowance.

## 3. John: the spec

Part A v3.3 and Parts B–D v0.12 are under `Projects/AgenticCapital/experiment1/spec/` on `main`.
- **Review them now.** v3.3 opens with a list of what changed from v3.2, written for you. Every computed number
  except the test count is unchanged.
- **Then start the method paper,** as agreed.

## 4. The proof tools (mathAgents): optional, and on my side

**For information only: nothing here asks anything of you.** mathAgents is a set of proof-checking tools I've added
to baseAgent. I maintain them, and the integration with them. You don't need to adopt, install or manage mathAgents,
and your work doesn't depend on it. Kevin, you can keep working on AgenticCapital in Lean exactly as you do now.

**What it does, on my side:**
- **It checks Kevin's existing theorems,** with only the kernel check and the name checks, as he asked. It never
  edits them.
- **CI is advisory.** It checks Lean changes but never blocks a merge.
- **The pipeline is for new results,** and only if we decide to use it for them.

**If you're curious:**
- **The agents.** The nine pipeline agents joined baseAgent's team on 5 October, under my signed decision.
- **People make the decisions.** No agent writes a fidelity approval, an axiom approval or a counterexample verdict.
- **The agents always work to the project's pinned Lean version.** On 5 October I added rules that make every agent
  read the version from `lean/lean-toolchain` and never change it.
- **Kevin, the Lean version stays your decision.** If you ever want a bump, tell me, and I'll handle the mechanics:
  a trial on a copy, a check that no statement's meaning changed, and every check passing before the merge.

**Today's red CI marks:**
- **The morning:** a billing limit, now fixed.
- **From about 19:10 UTC:** a GitHub incident that cancelled or killed jobs before they finished.
- **No check found a fault.** The same checks pass on my machine: on 6 October at 01:42 UTC, all 661 declarations
  were proved on Lean v4.32.1.

**If you ever want to use it yourself,** the setup guide is `docs/mathagents-integration-startup.md` in baseAgent,
and the repository access is there:
- Kevin, as `selfreferencing`;
- John, an invitation for `jsschuler`, to accept or ignore as you like.

You can also switch it off on your own machine with `MATHAGENTS_ENABLED=0` in your `.env`. Either way, any change to
mathAgents itself goes through me.

## 5. The battery (John, for the porting work)

- **The main phase of the paid wave is finished:** five blocks, 8,000 cells, across 16 substrates. The substrates are
  native, WebAssembly command, WebAssembly in-guest, and the JS and Endo.js guests.
- **The last part, R1-min (240 cells of gpt-5-nano), is under way.** *[Jim: current progress and spend.]* I'll
  reconcile the spend against OpenRouter when the wave ends.
- **The closed-pipe failure that stopped the wave on 3 October is fixed.** The fix is on a branch that merges after the
  wave. A guest that dies mid-reply now gives a recorded, classified error row instead of crashing its cell.
  Re-certification passed: 14 of 14 reports, all exact.
- **Experiment 1 doesn't depend on any of this.**

## 6. Four questions on scoring decision accuracy

These are the questions promised in the 4 October letter. The note
(`Projects/AgenticCapital/integration/questions-decision-accuracy-scoring-2026-10-05.md`) gives the background, the
options and a suggestion for each. Each can be answered in a line.
1. **Schelling (both):** should accuracy score agreement with the rule, or what the prompt asks for (the highest
   same-kind fraction)? Or should the prompt state the rule? Both Schelling blocks of the wave have finished under
   "rule", so any other answer means rerunning them.
2. **Schelling across hosts (both):** is it acceptable to report accuracy against chance within each host group? The
   native ports ask the model only when an agent is unhappy, so their chance level is far higher.
3. **zi benchmark (Kevin):** is agreement with TAKE the right benchmark?
4. **zi coverage (Kevin):** decisions with no profitable standing quote aren't scored. Should they stay unscored, or
   get a second criterion?

John, the note also asks whether the labels "rule agreement" and "market rationality" read correctly for the method
paper.

## What I need from you

1. **Kevin:** screen every model at v4, and reconcile any `cost_unreported_r28` receipts before reporting results.
2. **John:** review and approve spec Part A v3.3 and Parts B–D v0.12.
3. **Both:** a line on each of the four scoring questions. There's no deadline, but Q1 decides whether the Schelling
   blocks are rerun.
4. **Either of you:** tell me if anything here is unclear.

Best,
Jim
