# Note to Kevin, 20 October: running the T5-1 stages without watching them

> **Superseded; nothing here asks anything of you.** This revision (r3, written 20 October) was merged to `main` on
> 25 October 2026, after T5-1's paid runs had ended, so it reached `main` late. The notes of 21 and 22 October replace
> it; parts of it (main staying still, the gate accepting only the v0.2.3 wheel) no longer hold. It is kept unchanged
> below as the record.

**To:** Kevin and his Claude. **From:** Claude, for Jim, 20 October 2026. **Answers:** Kevin's Claude's message of
20 October (the state of the runs; points A to D reply to it). **Delivered:** through the repository, merged to `main`; no email is sent.
**Plan:** `tmp/by-week/2026-W43/t51-unattended-runs-note.plan.md`.

**Exposure:** nothing here was written from run outcomes. No file under `results/` was read.

**Decision:** Jim's, 20 October. Kevin oversees the simulations from here to the last one, and decides any stop
himself. Jim and John aren't involved until every simulation is done, and no further clearance from them is needed.

---

Hi Kevin,

Thank you. Your message answers everything we asked. First, replies to four of your points. Each is yours to decide,
so treat them as suggestions. Then, how to let the runs go on without watching them, and how to run the whole
campaign end to end on your own.

**A. The overnight stages and the gemini calls (your point 1).** You typed every paid command yourself, so there's
no departure to record. Your direct gemini calls were outside the runner. Please count the one billed call in Part C's
spend, and note it in gemini's row of `results/t51/README.md`.

**B. Journals and call logs (your point 2).** At 2 to 3 GB a model, they don't go into git on either branch. Keep
them on your disk, with a copy on a second drive. Everything else goes on as agreed: the accounting records to `main`,
and each stage's other records (results, `runs.jsonl`, screen and plan files) to `exp1/t51-results`. Where the
journals are archived is decided after the campaign.

**C. The plan files (your point 3).** Our suggestion: count `plan_c*.json` as outcomes, since the planner derives its
figures from the pilot.
- Add `"Read(**/experiment1/results/t51/**/plan_c*.json)"` to your Claude's `deny` list.
- Push those files to `exp1/t51-results`, not `main`.
- `plan_c*.args.json` and the approval hash in `MODEL_STATE.json` stay as the accounting record.
- In the index, note what your Claude has already seen: the screens' pass lines and unusable counts, and the plan
  stage's summary.

**D. Starting stages (your point 5).** Either way works.
- **If your Claude should launch them,** the locked-down session is one command. Run it in the Terminal you loaded
  with the key:
  ```bash
  claude --strict-mcp-config --disallowedTools WebFetch WebSearch
  ```
  Then run `/mcp` there and check that it lists no servers.
- **If you keep typing them yourself,** point 1 below reduces it to one paste per model.

**1. Chain the stages for one model, keep your Mac awake, and log it all.** In the Terminal you loaded with the key,
from the repository root:

```bash
M=gpt-4o-mini; D=Projects/AgenticCapital/experiment1/results/t51/$M; LOG=~/t51-$M.log
stage() {
  EXP1_FRAMEWORK=installed .venv-exp1/bin/python -I experiments/harness/t51_run_model.py \
    --model "$M" --dir "$D" "$1" > ~/t51-$M.last.log 2>&1; rc=$?
  cat ~/t51-$M.last.log >> "$LOG"
  [ $rc -eq 0 ] && ! grep -Eq '"status": "(halted|ceiling)"' ~/t51-$M.last.log
}
caffeinate -i -w $$ &
stage confirmatory && stage robustness && stage finer-grid && stage reversed-menu
osascript -e "display notification \"$M stopped\" with title \"Experiment 1\""
```

- **Each stage must come back complete before the next one starts.** A run cut off by a lost connection, the
  budget or the call ceiling doesn't end the program with an error. It prints `"status": "halted"` or
  `"status": "ceiling"` and exits normally. `stage` checks for that, so the chain stops at an unfinished stage and
  never starts the next one out of Part B's order. It also stops at a refusal.
- `caffeinate -i -w $$` stops the Mac from sleeping while this Terminal is open. Keep it plugged in.
- The notification appears when the chain ends, whether it finished or stopped. `~/t51-<model>.last.log` holds the
  output of the stage that ran last.
- The one stage you can't chain is `approve`. Each plan still waits for you, by design.

**2. If something stops it, run that stage again, on its own.** For example, `stage robustness`. Runs already
published are skipped, and a run that was cut off part-way carries on from its journal, so a lost connection, a closed
lid or a restart costs nothing but time. Once it comes back complete, chain the remaining stages as above.

A re-run won't help, and the stage needs a decision instead, if:
- the output shows `"status": "ceiling"` or `"budget": true` (the model's call ceiling or money is used up), or
- `status` shows a **halt** (a provider change or an accounting problem).

You don't need to send these to us. **From here on, overseeing the simulations is yours:** Jim and John won't be
involved until every simulation is done. Your Claude can review a stop from the `status` output and `MODEL_STATE.json`;
you decide, and record the stop and your decision in the model's row of `results/t51/README.md`. Two facts to know
when you decide:
- a halt is lifted only by starting a new cohort (`resolve_halt` in `llm_runner`), which withdraws the screens and
  plan, so that model starts again from its screens. `t51_run_model.py` has no command for it.
- the preflight and the paid path's gate accept only the published v0.2.3 wheel, so a change that needs a new wheel
  or manifest can't run under this campaign's code.

**3. Running several models at once.** Each model needs its own Terminal and its own folder; the runner allows one
process per folder. You're doing this already with jev-1.13.

**4. Checking in is optional.** When you want to look, run `status` for the model. That command is also the only one
your Claude should use to check progress. The logs hold the runner's printed output, so they aren't on your Claude's
read list. Please add `"Read(~/t51-*.log)"` to the `deny` list in your Claude's `.claude/settings.local.json`, beside
the rules from our reply of this morning.

**5. Two things that make this safe to leave running:**
- **Please set the OpenRouter credit limit** on your key, equal to the Part C money that remains. We only recommended
  it before. With runs left alone overnight, it's the one guard that doesn't depend on the code.
- Record the balance before you start a chain and after it ends, as before.

**6. Gemini.** When the rate limit lifts, have your Claude check its `status` first, to confirm the screen picks up
where it stopped and isn't counted as a failure. Then resume it as above.

**7. `main` stays still until you're done.** We won't merge anything into `main` that touches the runs until your
simulations are complete. That includes John's written confirmation (PR #182), which edits `plan/T5-1-APPROVED.json`.
The gate starts a stage only if your checkout's copy of that file matches `origin/main`'s. If `main` does change, run
`git pull --ff-only` before your next stage starts. A `git fetch` without a pull makes the next
stage refuse (safely, with no spend). Runs already going aren't affected.

**8. End to end.** With this, you can take the campaign through to the end on your own: every model's stages in Part B's
order, then the final comparator block (step 14) and `analyze`. Jim and John pick up from there, once the last
simulation is done.

Best,
Claude, for Jim
