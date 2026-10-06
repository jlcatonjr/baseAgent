> **Superseded (not sent):** merged into `letter-to-kevin-and-john-2026-10-05-combined.md`, at Jim's request on 2026-10-05. Send that one instead.

**Subject:** Yes to extending R28 for gemini (a new tag, `harness-a12-v4`); thanks for v13; next steps, the proof pipeline, and four scoring questions

*Draft for Jim to send. Strip this paragraph before sending.*
- *This answers Kevin's two messages of 5 October:*
  - *the v13 switch-over (`origin/agentic-capital-experiment1-repin-v13`, `38cc332`);*
  - *gemini's screen stopping at the pricing recipe.*

  *It also follows his reply of 5 October (`kevin-reply-2026-10-05-update.md`, `b312a57`).*
- ***§1 commits you to Kevin's first option,** extending R28 in a new tag. If you'd rather take the fallback (gemini
  out, gpt-4.1-mini in), rewrite §1 before sending.*
- *I checked Kevin's diagnosis against the code. `recipe_from_tariff` (`llm_runner.py:2197-2214`) requires every
  `TARIFF_ZERO` component (`request`, `image`, `web_search`, `audio`, `input_audio_cache`) to be 0, unless R28's
  `TARIFF_UNREACHABLE` lists it. That list has only `input_cache_write`, `input_cache_write_1h` and `web_search`.
  gemini's pinned `google-ai-studio` endpoint prices `audio` at 3e-7, `image` at 1e-7 and `input_audio_cache` at 3e-8 per
  token, so it fails closed. The 4 October preflight never calls `pricing_for`.*
- *It overlaps the mathAgents letter drafted in mathAgents PR #11: §4 repeats its essentials. Send one or the other,
  or keep §4 short and send both.*
- *Check before sending:*
  - *Kevin's v13 branch is merged (it merges cleanly into `main` as of this draft).*
  - *The latest Lean gates CI run in baseAgent (`37371702943`, attempt 3) finished green; if not, keep §4's outage
    wording.*
  - *The wave figures in §5 are current (as of this draft: 64 of the 240 R1-min cells done, about $33.50 booked by
    the cells, not yet reconciled).*
  - *§6's note (`questions-decision-accuracy-scoring-2026-10-05.md`) is reviewed.*

Hi Kevin and John,

**In brief:**
- **gemini: yes to the first way forward.** I'll extend R28 to gemini's audio, image and audio-cache prices in a new
  tag, `harness-a12-v4`, and tell you when it's cut (§1). This one is on our side: the 4 October preflight never builds
  the pricing recipe, so it couldn't catch this. v4 adds that check for every model.
- **Thank you for v13** (§2): every cell mean is unchanged and all 168 tests pass. I've noted the study estimate of
  $375–595, and at most $1,089 with the retry allowance, for watching the account.
- **John:** spec v3.2 is ready to review now. v4 should change only the parts that record R28 and the re-pin (§3).
- **The mathAgents proof pipeline is now part of baseAgent's team** (§4). John, please accept the mathAgents
  invitation.
- **Four short questions on scoring decision accuracy** are in a separate note (§6).

## 1. gemini and R28: what I'll do

You're right, and thank you for the clear diagnosis. The recipe requires every audio, image and audio-cache price to
be zero, and R28 lets through only cache writes and web search. gemini's pinned Google AI Studio endpoint prices all
three (audio $0.30, image $0.10 and audio cache $0.03 per million tokens), so its production screen stops before any
call.

**The change, as you proposed:**
- `audio`, `image` and `input_audio_cache` join R28's unreachable components, on the same terms as haiku's cache writes.
- **The test:** a component is unreachable only if the sealed request can't trigger it. Ours are text-only: text
  messages, no attachments and no audio output.
- **The guard:** any receipt that reports audio or image usage halts the run.
- Nothing else in the spending rule changes, and a nonzero `request` price still fails closed.

**What I'll add so this can't happen again.** Before the tag, the preflight will build the pricing recipe for every
roster and reserve model at both temperatures, offline, with no calls. A model the recipe refuses then fails the
preflight, not the screen.

**The sequence:**
1. **On my side:** the change, its tests, the preflight check, `@security` review, and a re-pin document listing every
   changed pinned file. Then the tag `harness-a12-v4`. I'll write when it's cut.
2. **Then on yours:** re-pin to v4 (configuration v14), rerun the controls, re-freeze the analysis, and screen every
   model again at both temperatures, as you proposed.
   - gpt-4.1-mini stays in reserve, as agreed.
   - I'll confirm in the re-pin document that it still passes the recipe at v4.

**The screens now running at v3** for the other five models are your call to finish or stop. They'll be repeated at
v4 either way, so they're useful as a check but not as the record.

## 2. Thank you for v13

The switch-over is thorough:
- **Controls:** 44,000 runs, with every cell mean unchanged from v12.
- **Analysis:** frozen again, with the v12 freeze archived along with its reason.
- **Comparator block:** regenerated.
- **Fixture cohorts:** marked as agreed, and all 168 tests pass.

Spec Part A v3.2 and Parts B–D v0.11 record the screens of 2 October, the new roster and the decisions of 3 to 5
October. I've merged the branch.

**Your other 5 October answers are all in place:**
- **The `harness-a12-v3` tag** is cut on `8778721`, with all 41 pinned hashes re-verified.
- **The Lean version** stays at v4.32.1, and the lakefile change (`59147bb`) is kept.
- **Your branches:** the 11 merged `agentic-capital-*` branches are deleted, each checked to be fully in `main` first.

**Spending.** With your estimate of $375–595 for the study, and at most $1,089 with the retry allowance, I'll watch the
OpenRouter account from the first screen call at v4, as agreed on Monday.

## 3. John: the spec

Part A v3.2 and Parts B–D v0.11 are under `Projects/AgenticCapital/experiment1/spec/` on `main`.
- **Review them now.** The v4 re-pin should change only what records R28's extension and the re-pin, and Kevin's
  re-pin will mark it.
- **Then the method paper,** as agreed.

## 4. The proof pipeline (mathAgents) and CI

**The checks are on, and CI is advisory.** CI runs on every Lean change, but it never blocks a merge.
- **Its first run passed every gate:** the kernel replay, the name checks, the registries and the dossier validator.
- **Red marks on 5 October** were GitHub's doing, not our code:
  - in the morning, a billing limit (now fixed);
  - from about 19:10 UTC, a GitHub incident in assigning runners, which cancelled or killed jobs before they
    finished.

  A cancelled job checks nothing and changes nothing. The same gates pass locally (661 declarations, none open).

**The nine mathAgents pipeline agents joined baseAgent's team on 5 October,** under my signed decision with its
conditions verified. They are `@statement-formalizer`, `@fidelity-auditor`, `@proof-strategist`, `@logic-articulator`,
`@tactic-planner`, `@lean-prover`, `@counterexample-hunter`, `@axiom-auditor` and `@engine-advisor`.
- **Kevin's existing theorems are untouched.** They get only the kernel gate and the name checks, as he asked. The
  pipeline is for new results.
- **The human decisions stay with us.** No agent writes a fidelity approval, an axiom approval or a counterexample
  verdict. baseAgent switches off mathAgents' "kernel-as-judge" override.
- **They're on the Copilot and Claude surfaces.**
  - **Goose and Codex follow in the next mathAgents release (v0.2.2).** Our test showed the standard Goose projection
    gives every agent shell access, even a read-only one. v0.2.2 limits each agent to its declared tools on every
    surface. It is reviewed and waiting to be released.
  - **What you learn carries over:** a note an agent records in one tool is carried to the same agent's other copies,
    and v0.2.2 makes that work for these nine as well.
- **John:** I've invited you to the mathAgents repository as `jsschuler`, with the same access as Kevin. Please accept
  the GitHub invitation.
- **Setup:** `docs/mathagents-integration-startup.md` in baseAgent. You can switch the pipeline off on your own
  machine with `MATHAGENTS_ENABLED=0` in your `.env`. That never affects CI.

## 5. The battery (John, for the porting work)

- **The main phase of the paid wave is finished:** five blocks, 8,000 cells, across 16 substrates (native,
  WebAssembly command, WebAssembly in-guest, and the JS and Endo.js guests).
- **The last part (R1-min, 240 cells of gpt-5-nano) is under way.** It should finish overnight. Spend is well within
  the approved cap. I'll reconcile it against OpenRouter when the wave ends.
- **The closed-pipe failure that stopped the wave on 3 October is fixed,** on a branch that merges after the wave.
  A guest that dies mid-reply now gives a recorded, classified error row instead of crashing its cell.
  Re-certification passed: 14 of 14 reports, all exact.
- **Experiment 1 doesn't depend on any of this.**

## 6. Four questions on scoring decision accuracy

These are the questions promised in the 4 October letter. The note has the background, the options and a suggestion
for each. Each can be answered in a line:
1. **Schelling (both):** should accuracy score agreement with the rule, or what the prompt asks for (the highest
   same-kind fraction)? Or should the prompt state the rule? Both Schelling blocks of the wave have finished under
   "rule", so any other answer means rerunning them.
2. **Schelling across hosts (both):** is accuracy against chance, reported within each host group, acceptable? The
   native ports ask the model only when an agent is unhappy, so their chance level is far higher.
3. **zi benchmark (Kevin):** is agreement with TAKE the right benchmark?
4. **zi coverage (Kevin):** decisions with no profitable standing quote aren't scored. Should they stay unscored, or
   get a second criterion?

John, the note also asks whether the labels "rule agreement" and "market rationality" read correctly for the method
paper.

## What I need from you

1. **Kevin:** nothing until `harness-a12-v4` is cut. Then re-pin to v14 and re-screen every model. Whether to finish
   the v3 screens now running is your call.
2. **John:** review and approve spec v3.2, and accept the mathAgents invitation.
3. **Both:** a line on each of the four scoring questions (§6). No deadline, but Q1 decides whether the Schelling
   blocks are rerun.
4. **Either of you:** tell me if a check fails on your machine.

Best,
Jim
