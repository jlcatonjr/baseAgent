# What to expect of "the battery"

**For:** Kevin. **From:** Jim, prepared with Claude, 20 November 2026. A companion to the round-3 letter.

"The battery" has meant two different runs. This brief says what each one is, what it waits on and what you'll be
asked to do. It sets no dates: every step after the reasoning pilot waits on a decision of yours or on code we haven't
finished.

## 1. The comprehension battery: a pilot

- **What it is.** 1,056 items asking Luna what the card says, run on the card wording we plan to register. Under
  your X6 it is a diagnostic, not a gate. We report Luna's score per item type beside the score of a uniform guess, and
  no pass rule is set until models are added.
- **What it's for.** Your X10: run it, revise the wording once in response, run it again, then freeze the wording.
  Expect it to run **twice**.
- **What it waits on:**
  1. your decision on the reasoning setting (X18). The battery should run at the setting you register;
  2. the runner that asks the model. The items exist and are checked offline; the runner is being built;
  3. an approval like plan B's: a plan hash from a dry run, your approval of the spend (D26), my go and a `@security`
     row naming the hash.
- **How it runs.** From `dev/main`, by you, in a terminal, after the pinned drift check, exactly like plan B. It needs
  no release. A transport stop now prints its cause and is logged (the fix for your report on plan B is in review).
- **What it isn't.** Its results are never pooled with the confirmatory runs.

## 2. The planning pilot: a pilot

- **What it is.** Market runs through the production driver, on fresh seeds (never Experiment 1's), to measure
  run-to-run variance. Under your X15, that variance sets the counts: enough runs per cell to detect 3 percentage
  points of mean efficiency at 80% power, and never fewer than 100.
- **What it waits on.** The frozen wording, and a pilot-only gate. The driver refuses paid runs while Experiment 2's
  configuration is a draft, and the gate lets this pilot through without opening the confirmatory path. Like the
  others, it needs its own spend approval.
- **What it isn't.** It is excluded from the confirmatory analysis.

## 3. The complete battery for publication: the confirmatory runs

- **What it is.** The eight LLM cells (X3, X7, X8), the rule arms and the controls (X20), run in complete blocks
  (X17) in random order within each block (X19), with the counts the planning pilot sets.
- **What it waits on.** All of these, in this order:
  1. X18 (your decision);
  2. the frozen wording (X10), from the comprehension battery;
  3. the counts (X15), from the planning pilot;
  4. the configuration taken out of draft, and an approval that binds the card pins, the versions, and the spend
     cap per run;
  5. **baseAgent v1.3.0**, a signed tag and wheel that the runs pin. v1.2.0 comes first, but our rules let a 1.2.x
     carry only fixes, and all of the above are additions.
- **What it costs.** Not priced yet; it depends on the counts. The registration draft's upper bound, from a probe
  and with reasoning off, is about $0.45 per run on a no-rules card and $0.76 on a rules-stated card: about $420 for
  8 cells at 100 runs each. Reasoning on would raise it several-fold (plan B: 7 to 10 times the cost per call).
- **How it runs.** The driver retries a failed call twice. If all three attempts fail, it resumes that run once
  from its journal on the same seed; a run that still fails leaves its block incomplete. The analysis uses complete
  blocks only (X17).

## 4. What you'll be asked for, in order

1. X18, after the two calls-file checks in the letter (§3). Please send the calls file.
2. D26 for the comprehension battery's first run.
3. The one wording revision (X10), then D26 for the second run.
4. D26 for the planning pilot.
5. Your sign-off on the registration, then D26 for the confirmatory runs on v1.3.0.

Until then, pilots run from `dev/main` as plan B did.
