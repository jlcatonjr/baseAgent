# Note to Kevin, 3 November 2026: the rest of Experiment 1 is yours

**To:** Kevin and his Claude. **From:** Jim. **Adds to:** `note-to-kevin-2026-11-03-v21-luna-handoff.md`; where the
two differ, this note wins. **Decisions:** `decisions-2026-11-03-kevin-autonomy-exp1.md`.

Hi Kevin,

Your four values match, and your worktree is on the current `main`. You're cleared for the approval file. I want you
to be able to finish Experiment 1 without me, so this is the last thing from me until it's done.

## What changes from the hand-off note

1. **Every stop is your decision.** Where the note says "Stop, and tell me", stop, decide, and record the stop, your
   decision and its reason in Luna's row of `results/t51/README.md` (and `MODEL_STATE.json` where the runner records
   one). That covers a halt, blocking drift (including a new dated model behind `openai/gpt-6-luna`), infrastructure
   failures at or above 5%, and a scanner finding. I'll review the record afterwards. These decisions, spending
   raises and the results merge are yours, not your Claude's: it may carry out what you decide, but doesn't decide.
   On blocking drift, you can't edit the manifest; your choices are to wait, to end Luna as incomplete, or to go ahead
   and record the new dated model name, and when it appeared, as a departure. Two exceptions:
   - an exposed key: revoke and replace it, and stop until you have;
   - anything that needs a change to code, configuration, wheel or roster: it can't run under v21, so Luna ends there
     and is reported as incomplete, with the reason.
2. **Spending is your call.** Raise Luna's allocation, or the Part C total, to whatever you judge right, recording each
   raise and its reason as before. Set your OpenRouter credit limit to what you're willing to spend.
3. **Keep the reports; send them once, at the end.** After each paid stage, save the set-aside report (without
   `--prompts`), the stage's spend, and your check of each call's cost against $0.10 / $0.50 per million tokens
   (about half is OpenAI's `flex` tier, about double is `fast`; count them and carry on). Don't wait for me.
4. **The close-out is yours.** After the last stage, run `sim/run_controls02.py --final` under v21 and `analyze`, push
   the records to `exp1/t51-results`, open the one results PR to `main`, merge it, and tell me it's done. The usual
   commit rules hold throughout: stage by explicit path; scan the staged files before each commit (0 high); never
   `LOCK` or `.tmp-*`; journals and call logs only after their sizes and redaction are checked; push without force.
   Merge with a merge commit and `--match-head-commit`, on green CI on that exact head (a skipped check counts as a
   fail, except `pinned-guard`).

## Two practical points

- **The drift check: name Luna.** Before each stage, from the v21 worktree:

  ```bash
  .venv-exp1-v21/bin/python -I experiments/harness/check_snapshot_drift.py openai/gpt-6-luna
  ```

  It must exit 0. Without the slug it checks every model in the manifest, and several old models have blocking drift
  that has nothing to do with Luna (endpoints OpenRouter has dropped). My run at 3 November gave exit 0, with one
  advisory (the `flex` tier's status).
- **`main` stays still.** Nothing that touches the runs will be merged until you're done. If a stage refuses after
  `main` moves, run `git pull --ff-only` in the v21 worktree and try again. If the four values then differ, that's a
  stop under point 1.

## Your approval file

**One change to the amendment draft before you accept it:** in section 6, the "Model version" bullet now says that you
decide on a new dated model (wait, end Luna as incomplete, or go ahead and record it as a departure), not Jim and you.
Nothing else in `spec/AMENDMENT-T5-1-gpt-6-luna-draft.md` changed, and the four values are unaffected.

`Projects/AgenticCapital/experiment1/plan/T5-1-APPROVED-v21.json`, in the v21 worktree. Write your own entry's `basis`,
and use this as mine (it replaces the entry in the hand-off note):

```json
{
  "item": "T5-1",
  "config_sha256": "76476759461b2950d7fe2d2c8bffa60e0d4ccf40b447d614a96c131172839bf9",
  "framework_commit": "e0d089cd1e8a23dfd729a8cac981313674a41e98",
  "wheel_sha256": "0facf23403b0c1ff337ae948d315b3d737d09b81bd403827067fab71f7009c46",
  "simulation_code": "dae6d45291591772906d953ca774471e469eda2ab810aeff9fda213c735eff2e",
  "date": "2026-11-03",
  "approvers": [
    {
      "name": "Kevin Vallier",
      "date": "YYYY-MM-DD",
      "basis": "IN YOUR OWN WORDS: the four values you confirmed from kevin-setup-v21-environment.sh; the gpt-6-luna addition and your temperature caveat; that you accept spec/AMENDMENT-T5-1-gpt-6-luna-draft.md, or the changes you want"
    },
    {
      "name": "James Caton",
      "date": "2026-11-03",
      "basis": "my session's rehearsal of the four values with t51_preflight.py on the v0.2.8 wheel (Python 3.11.15), matched by Kevin Vallier's setup and preflight of 2026-11-03; accepted all of Kevin Vallier's proposals for gpt-6-luna on 2026-11-03 (John Schuler agreed by email), before paper v1.0, on OpenAI's standard endpoint (integration/decisions-2026-11-03-gpt-6-luna-admission.md); supports the amendment draft spec/AMENDMENT-T5-1-gpt-6-luna-draft.md; hands the rest of Experiment 1 to Kevin Vallier, who decides every stop and all spending and does the close-out (integration/decisions-2026-11-03-kevin-autonomy-exp1.md); approved Kevin Vallier's remaining work in advance (a recorded departure), in his words of 2026-10-21: \"I want to hand off to Kevin and trust/approve ahead of time of his work and development\""
    }
  ]
}
```

Commit only that file (scan it first), open a PR to `main` with only that file, and merge it. Then re-run the setup
script, run the bound preflight, and start Luna:
`screen --condition core --allocation-usd 150` (or the allocation you choose), then Part B's order, skipping
`robustness`.

Thank you for taking it from here.

Best,
Jim
