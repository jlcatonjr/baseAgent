**Subject:** `harness-a12-v4` is cut (gemini's R28 fix): please re-pin. Thanks for v13; the proof pipeline is ready to use; four scoring questions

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
  - ***§4, CI:** baseAgent PR #18 (adopting v0.2.3) has its CI re-running. Two runs of the Lean gate (20:45 UTC on 5
    October and 02:03 UTC on 6 October) were killed partway, with no error from our code. If the re-run passes,
    say v0.2.3 is adopted. If not, keep the wording as it is.*

Hi Kevin and John,

**In brief:**
- **Kevin: `harness-a12-v4` is cut** (§1). It extends R28 to gemini's audio, image and audio-cache prices, as you
  proposed, and adds a preflight check that would have caught this. Please re-pin to v4 (configuration v14) and
  screen every model again.
- **Thank you for v13** (§2). It's merged, and every cell mean is unchanged.
- **John:** spec v3.2 is ready to review now (§3), and please accept the mathAgents invitation (§4).
- **The mathAgents proof pipeline is ready to use locally** (§4). Today's red CI marks were GitHub's doing, not our
  code.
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
- **The guard:** any receipt that reports audio or image usage halts the run.
- A nonzero `request` price still fails closed, and nothing else in the spending rule changed.

**So this can't happen again,** the preflight now builds the pricing recipe for every roster and reserve model, at
both temperatures, offline and with no calls. A model the recipe refuses now fails the preflight, not the screen.
The point is mine to own: the 4 October preflight never built the recipe, so it couldn't catch this.

**Your side, now:**
- Re-pin to v4 (configuration v14), following `Projects/AgenticCapital/integration/harness-a12-v4-repin.md`. It lists
  the steps. The only pinned file v4 changes is `llm_runner.py`.
- Rerun the controls, re-freeze the analysis, and screen every model again at both temperatures.
- gpt-4.1-mini stays in reserve, and the re-pin document confirms it passes the recipe at v4.
- The v3 screens are useful as a check but not as the record. Finish or stop them as you like.

## 2. Thank you for v13

The switch-over is thorough:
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

Part A v3.2 and Parts B–D v0.11 are under `Projects/AgenticCapital/experiment1/spec/` on `main`.
- **Review them now.** Kevin's v14 re-pin should change only what records R28's extension and the re-pin, and it will
  mark those changes.
- **Then start the method paper,** as agreed.

## 4. The proof pipeline (mathAgents): ready to use

**Go ahead and use it locally.** You don't need to wait for GitHub.

**The nine pipeline agents joined baseAgent's team on 5 October,** under my signed decision with its conditions
verified. They are `@statement-formalizer`, `@fidelity-auditor`, `@proof-strategist`, `@logic-articulator`,
`@tactic-planner`, `@lean-prover`, `@counterexample-hunter`, `@axiom-auditor` and `@engine-advisor`.
- **Kevin's existing theorems are untouched.** They get only the kernel check and the name checks, as he asked. The
  pipeline is for new results.
- **People make the decisions.** No agent writes a fidelity approval, an axiom approval or a counterexample verdict.
  baseAgent keeps mathAgents' "kernel-as-judge" override switched off.
- **The orchestrator runs every stage.** The agents don't hand work to each other directly.
- **They run on Copilot and Claude.** The latest mathAgents release (v0.2.3) can also produce Goose and Codex copies
  scoped to each agent's tools, but we're staying on Copilot and Claude for now.

**The agents always work to the project's pinned Lean version.** On 5 October I added rules for any agent that
touches Lean:
- read the version from `lean/lean-toolchain`, never from a document or from memory;
- look up Mathlib only in the pinned copy;
- trust a kernel-check result only if it ran on the pinned version;
- never change the version.

Kevin, a version bump stays your decision. When you want one, `docs/lean-version-update-integration.plan.md` lays out
the steps: a trial on a copy, a check that no statement's meaning changed, and every check passing before the merge.
I've also asked mathAgents to build these checks into its own tools.

**CI, and today's red marks.** CI is advisory: it checks every Lean change but never blocks a merge.
- **5 October, morning:** a billing limit stopped all jobs. It's fixed.
- **From about 19:10 UTC:** a GitHub incident in assigning runners cancelled or killed jobs before they finished.
- A cancelled or killed job checks nothing and changes nothing. The same checks pass locally: on 6 October at 01:42
  UTC the kernel check proved all 661 declarations on Lean v4.32.1, with none open.
- mathAgents' own CI fix for that outage is merged.

**Getting set up:**
- **Guide:** `docs/mathagents-integration-startup.md` in baseAgent.
- **Run the checks** with `mathagents run …` (§6 of the guide).
- **To switch the pipeline off** on your own machine, put `MATHAGENTS_ENABLED=0` in your `.env`. That never affects
  CI.
- **John:** I've invited you to the mathAgents repository as `jsschuler`, with the same access as Kevin. Please accept
  the GitHub invitation.
- **Kevin:** you already have access as `selfreferencing`.

**Changes to mathAgents** go on a branch with a pull request, and merge only once CI is green. If CI is down, wait, or
ask me: I can run it on a fallback runner on my machine.

**If you use Codex in mathAgents:** it runs a short self-check at the start of each session. If the check produces a
note, either under `references/agentteams-feedback/` or on screen, commit it or send it to me.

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

1. **Kevin:** re-pin to `harness-a12-v4` (v14) and screen every model again. Whether to finish the v3 screens is up
   to you.
2. **John:** review and approve spec v3.2, and accept the mathAgents invitation.
3. **Both:** a line on each of the four scoring questions. There's no deadline, but Q1 decides whether the Schelling
   blocks are rerun.
4. **Either of you:** tell me if a check fails on your machine, or if anything here is unclear.

Best,
Jim
