# Decisions, 3 November 2026: Kevin runs the rest of Experiment 1 on his own

**Decided by:** James Caton, in session on 3 November 2026, chosen from options. **Applies to:** everything left in
Experiment 1 after Kevin's v21 setup and preflight of 3 November: gpt-6-luna's stages under v21, its close-out, and
the final comparator block and `analyze`. **Clearance:** `@security`, scope `exp1-kevin-autonomy-2026-11-03`
(`references/security-decisions.log.csv`).

**Exposure:** written from the hand-off note, the scope rows and the index's accounting only. No outcome was read.

## Why

Jim wants Kevin to run the remaining experiments without his intervention. The v21 hand-off
(`note-to-kevin-2026-11-03-v21-luna-handoff.md`) still sent four things to Jim: decisions after a stop, the per-stage
reports and cost reconciliation, raising the allocation, and the close-out. These decisions move all four to Kevin.
This returns to the 20 October rule for the first four models (`note-to-kevin-2026-10-20-unattended-runs.md`: Kevin
oversees, decides any stop himself, and records it), and goes further on spending.

## The decisions

1. **Stops: Kevin decides.** After any stop in the hand-off note's list, Kevin decides alone, as PI, and records the
   stop, his decision and its reason in `MODEL_STATE.json` (through the runner, where it records one) and in Luna's
   row of `results/t51/README.md`. That includes:
   - a halt of Luna's directory (a reasoning reply in a screen or diagnostic record; set-asides above 5% of a cell's
     planned runs; a reported prompt at the higher price tier);
   - blocking snapshot drift, including a new dated model behind `openai/gpt-6-luna`. This replaces the amendment
     draft's "a stage doesn't start until Jim and Kevin decide": the stage still doesn't start, and Kevin decides.
     He can't edit the manifest or the snapshot, so his choices are: wait (the drift may revert), end Luna as
     incomplete, or go ahead and record the new dated model name, with the date it first appeared, as a departure;
   - infrastructure failures at or above 5%;
   - a high scanner finding.

   Jim reviews the record after the experiment. **Kevin decides himself.** His Claude may carry out a decision Kevin
   has made (scope r2, item (3)), but never makes a stop decision, a spending raise or the merge decision. Two things are not a decision for anyone in the campaign:
   - **an exposed key:** Kevin revokes and replaces it, and stops until he has;
   - **a change to code, configuration, wheel or roster:** that would need a new signed release and a new approval,
     which is outside the campaign. If one is needed, Luna ends there and is reported as incomplete, with the reason.
2. **Spending: Kevin has the final say.** Jim's words: "Kevin has final say on spending. I am not in opposition to his
   raising the cap to any level he desires." Kevin may raise Luna's allocation, and the Part C total, to any level,
   recording each raise with its reason in `MODEL_STATE.json` as before. For the rest of Experiment 1 this replaces
   "Part C is the hard cap" in condition (7) of scope `exp1-t51-step13-14-operator-kevin-r2`, and the note of
   20 October that a raise beyond Part C was not Kevin's alone (scope `docs-t51-unattended-runs-note-r2-merge`). The
   rest of condition (7) stands, including recording the balance and usage before and after each session. The OpenRouter credit limit on Kevin's key stays the guard that doesn't depend on the code; he sets it
   to what he is willing to spend.
3. **Reports: Kevin keeps them, and sends them once at the end.** After each paid stage Kevin saves, in Luna's folder
   or beside his Part C record:
   - the reasoning set-aside report (`t51_reasoning_set_asides.py` without `--prompts`);
   - the stage's spend, from the runner's ledger and his account's before-and-after balance;
   - his reconciliation of each call's reported cost against the standard rate ($0.10 / $0.50 per million input /
     output tokens). A call billed at about half is OpenAI's `flex` tier, about double is `fast`; he records the
     counts and continues.

   Nothing waits on Jim. Kevin sends the whole set after the last stage.
4. **Close-out: Kevin does it all.** After Luna's last paid stage Kevin runs `sim/run_controls02.py --final` under v21
   and `analyze`, pushes the full records to `exp1/t51-results`, opens the one results pull request to `main`, and
   merges it himself. Then he tells Jim the experiment is done. The rules of scope r2, item (5) apply to every commit
   and push in it:
   - stage by explicit path, and run `python -m agentteams.scan` on the staged files before each commit (0 high);
   - never commit `LOCK` or `.tmp-*`;
   - journals and call logs only after their sizes are measured and their redaction is checked;
   - push without force, and never delete `exp1/t51-results`;
   - merge the results PR with a merge commit, `--match-head-commit`, on green CI on that exact head. A skipped check
     counts as a fail, except `pinned-guard`.

## What does not change

- The rules that protect the experiment's record: the approval file and the bound preflight; Part B's order; no
  temperature-zero cell for Luna; `--prompts` output stays on Kevin's machine; the A12 and older probe scripts are never
  used for Luna; the key only in the environment; the agent read list of scope r2, item (4).
- `approve` stays Kevin's own command for each plan.
- Scope r2's other conditions, including item (5) on commits (restated under decision 4).
- The cells, seeds, screens, analysis and the run-level reasoning rule.
- `main`: no change that touches the runs is merged until Kevin is done (as on 20 October). #283 and
  `dev/agenticcapital-alignment` stay held.
