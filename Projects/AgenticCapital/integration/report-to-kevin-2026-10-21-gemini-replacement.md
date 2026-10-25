# Replacing gemini-2.5-flash-lite with gemini-3.1-flash-lite (Experiment 1, T5-1)

**For:** Kevin. **From:** Jim. **Date:** 21 October 2026. **Status:** decided by Jim. The framework and
configuration changes below aren't made yet. This branch changes nothing on `main`, so the approval and the hashes
your runs are tied to are unchanged.

## In short

- **Stop gemini-2.5-flash-lite's tries.** OpenRouter's shared Google quota for that model is the problem, not your
  account, your machine or your concurrency. More tries won't finish it.
- **Keep gpt-4o-mini and jev-1.13 running exactly as they are,** in your current checkout and `.venv-exp1`. Don't pull
  `main` into that checkout until they finish. Nothing in this plan touches them.
- **gemini-3.1-flash-lite at Google Vertex replaces it,** run in a second, separate environment with its own pin and
  approval. It's still Google, still through OpenRouter, with reasoning off, the same prompts and the same request.

## 1. What went wrong

Your record in `results/t51/README.md` shows the pattern:
- the screens halted twice before passing;
- more than 30 pilot tries, at 4, 2 and then 1 run in parallel, each stopped after 1 to 15 minutes;
- 12 of 50 pilot runs were complete after a day and a half.

Every refusal was HTTP 429 or backend-unavailable, while gpt-4o-mini and jev-1.13, on the same harness and the same
account, ran at under 0.1% failures.

OpenRouter's own error text names the cause:

> google/gemini-2.5-flash-lite is temporarily rate-limited upstream. Please retry shortly, or add your own key to
> accumulate your rate limits

This is OpenRouter's pooled Google quota for that one model running out, on and off. It can't be fixed by moving
provider within OpenRouter, because only Google AI Studio serves gemini-2.5-flash-lite there.

## 2. The evidence

I ran a capped probe on my own OpenRouter account, separate from yours, so none of it appears in your spend record:
1,864 calls costing $0.29 on 21 October.

The probe sends exactly what the runner sends. The installed v0.2.3 harness built the request body offline from
gemini's manifest profile:
- one user message;
- at most 8 output tokens, reasoning off;
- no fallbacks, required parameters enforced;
- the per-call seed.

The prompts are your 14 hash-pinned golden prompts (`sim/golden/`), and each reply is judged by the harness's own
`classify_reply`. Only the model and the endpoint change between rows.

| Endpoint | Sequential, 24 calls | Burst, 4 in parallel, 40 calls | Sustained, 30 min, 1 call / 3 s | Usable replies | Reasoning tokens |
|---|---|---|---|---|---|
| gemini-2.5-flash-lite @ AI Studio (current) | 9 refused | 0 refused | **164 of 529 refused (31%)**, up to 12 in a row | all | 0 |
| gemini-2.5-flash-lite @ AI Studio, priority tier | 19 refused | 0 refused | — | all | 0 |
| **gemini-3.1-flash-lite @ Google Vertex (global)** | 0 | 0 | **0 of 508** | 508 / 508 | 0 |
| gemini-3.1-flash-lite @ AI Studio | 0 | 0 | 0 of 543 | 543 / 543 | 0 |
| gemini-3.5-flash-lite @ Google Vertex | no endpoint accepts the frozen parameters (reasoning can't be switched off) | — | — | — | — |

The refusals come in waves of 25–37 per 5 minutes, then a lull. A run of 12 refusals in a row outlasts the
runner's retries, which is why each pilot try stopped. Paying for Google's priority tier made it worse.

gemini-3.1-flash-lite honoured reasoning off on every call: 0 reasoning tokens on 1,159 replies, each finishing
normally. Its replies are bare option numbers, as 2.5's are.

**Its cost per call is about 2.5 times 2.5's:** $0.000207 against $0.000083. The plan stage sets its run count and
cost. If that exceeds the $200 allocation, Part C's 2e headroom rule applies, as it did for jev-1.13.

**What the probe doesn't show.** It ran at about 20 calls a minute per endpoint for 30 minutes, from one account. Your
confirmatory stages make tens of thousands of calls at up to 8 in parallel. The screens and the pilot on the new
endpoint are the real load test, and the 5% line of Part A item 22 applies to them as always.

## 3. Why gemini-3.1-flash-lite at Vertex

- **Google and OpenRouter:** the same family, tier and request.
- **The only candidate with direct evidence** of completing under these conditions.
- **Vertex over AI Studio:** both did equally well, but AI Studio is the channel whose pooled quota failed for 2.5.
  Vertex is Google's separate enterprise channel.
- **A newer generation:** gemini-3.1-flash-lite dates from May 2026, gemini-2.5-flash-lite from July 2025. The
  amendment says so, because it changes which "inexpensive frontier" model the roster holds.

The other routes considered:
- the spec's named reserve, gpt-4.1-mini at OpenAI: not Google, and its trigger is reasoning, not rate limits;
- attaching your own Google key to OpenRouter, which keeps the same model: untested, and it probably changes what the
  cost field reports, which the runner budgets from;
- waiting it out: too slow.

## 4. How the other models' runs stay valid

The T5-1 approval binds one configuration (v16), one wheel (v0.2.3) and one `simulation_code` (`a16da698…`) for every
model. Replacing gemini changes the uniformity manifest inside the wheel, so the replacement needs its own pin. The
spec's precedent for a re-pin, llama's planned endpoint move, would screen every model again and redo every pilot.
This plan gives the replacement its own identity instead, and leaves everything else alone:

1. **Your current environment is frozen until its models finish.** Keep using your checkout, `.venv-exp1` (v0.2.3),
   v16 and `plan/T5-1-APPROVED.json` for gpt-4o-mini, jev-1.13 and any other v16 model. Each folder's
   `MODEL_STATE.json` binds its execution identity, and the runner refuses any change within a cohort. **Don't pull
   `main` into this checkout while they run.** A pull would bring the new manifest, and the v16 gate would then refuse:
   safe, but it would stop your runs.
2. **gemini-3.1-flash-lite runs in a second environment:**
   - its own git worktree at the new commit;
   - its own virtual environment with the new wheel, v0.2.4;
   - its own configuration, v17;
   - its own approval file;
   - its own results folder, `results/t51/gemini-3.1-flash-lite/`.

   Its `code_sha` differs from the v16 models'. That's intended and recorded.
3. **The v0.2.3→v0.2.4 change is kept narrow:** the new endpoint snapshot, the manifest's core and temperature-zero
   entries for the new model, their recorded exceptions and pricing recipe (as for 2.5: the R28 price components a
   text request can't trigger), the policy pin, and the runner reading its configuration from `EXP1_CONFIG`. The diff is
   published so you can check that no market, agent, prompt or analysis code changed.
4. **Its own comparator block.** `analyze` requires the control block to carry the model's own `code_sha`, so you
   run `run_controls02.py --final` once in the second environment. Controls are deterministic. A regression against
   `controls_v16.json` that shows exactly 0 difference, as v15→v16 did, shows the comparator is unchanged.
5. **gemini-2.5-flash-lite is withdrawn, not deleted.** Its folder stays as the record: screens passed, 12 pilot runs,
   $1.03 recorded, no approved plan and so no confirmatory data. It's reported as replaced under item 22, with this
   evidence, and described only. Its $200 allocation moves to gemini-3.1-flash-lite.
6. **Decided blind.** The swap was decided on infrastructure evidence only. No outcome of any model's confirmatory
   runs was looked at.

## 5. What happens next

| # | Who | What |
|---|---|---|
| 1 | Kevin | Stop gemini-2.5-flash-lite's tries. Keep the other models running in the current environment; don't pull `main` into it. |
| 2 | Jim (with Claude) | Framework v0.2.4 on a branch: snapshot, manifest entries, pin, tests. Reviewed, signed tag, wheel built and hash recorded. |
| 3 | Jim (with Claude) | Configuration v17 and the runner's `EXP1_CONFIG`, with v16 staying the default. A short checklist for the second environment. |
| 4 | Kevin | Build the second environment (worktree and venv), run the preflight and identity check on v17, and run the comparator block. Send the four values. |
| 5 | Kevin and Jim | The v17 approval file, with provenance, and the security review for the replacement. |
| 6 | Kevin | Run gemini-3.1-flash-lite from cohort to analyze in the second environment. |

Both screens, core and temperature zero, run from scratch for the new model. Gemini treats seeds as best-effort,
so 2.5's temperature-zero result doesn't carry over.

I'll send you the scripts for steps 4 and 6 with full paths, as before.

Jim
