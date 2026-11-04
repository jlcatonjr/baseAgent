# Note to Kevin, 3 November 2026: GPT-6 Luna on v21. Handed over to you

> **Added the same day:** `note-to-kevin-2026-11-03-v21-on-your-own.md` hands you every decision this note sends to me
> (stops, spending, reports, close-out) and gives the drift check's exact command. Where the two differ, that note wins.

Hi Kevin,

Thanks for agreeing. John agreed too, and I've accepted all of your proposals, so Luna is going into Experiment 1. My
own decisions:
- a **$150 cap** for Luna's whole package (screens, comparator block, main runs, diagnostics), against an estimate of
  about $63;
- Luna runs **before version 1.0 of the paper**, and is reported as an added model;
- OpenAI's **standard endpoint** (`openai`), the one your probe used.

The record is `Projects/AgenticCapital/integration/decisions-2026-11-03-gpt-6-luna-admission.md`. The rest is yours,
and I approve your work on it in advance, as before.

## What is built

- **baseAgent 0.2.8** (`release/0.2`, commit `e0d089c`, PR #286; signed tag `v0.2.8`): Luna's entry in the uniformity
  manifest, with these features:
  - **core only**: no temperature-zero entry, because Luna's endpoint takes no temperature;
  - **settings sent**: reasoning `{"effort": "none"}`, the call-identity seed, `max_tokens` 8;
  - **settings recorded, not sent**: temperature, `top_p` and the penalties at OpenAI's documented defaults, which equal
    the standard. That is your temperature caveat;
  - **pricing**: OpenRouter lists a second, higher price tier for Luna's prompts over 272,000 tokens. 0.2.8 prices every
    call at the base rate and refuses any call that could reach that tier. Our prompts are about 690 tokens;
  - **model version**: `openai/gpt-6-luna` is an alias, now for `openai/gpt-6-luna-20260922`. A change of that dated
    name is blocking drift: a stage won't start until we decide.

  Your three checks (26 October, 2 and 3 November) are in it as evidence, byte for byte from your branch.
- **Configuration v21:** v20 with the pin moved to 0.2.8, its own approval file, and a version line. Nothing else
  changes: the cells, the seeds, the screens, the budgets, the analysis, and the run-level reasoning rule.
- **The amendment draft:** `spec/AMENDMENT-T5-1-gpt-6-luna-draft.md`. It covers:
  - the disclosure (chosen after the first results, and why);
  - item 17, as an operational definition;
  - the temperature caveat. The paper says Luna's effective sampling temperature is unverified. Luna does sample: your
    two default-temperature passes agree on 125 of 240 prompts;
  - no temperature-zero cells;
  - no reproducibility claim for its seed;
  - the endpoint tiers and the alias.

  Please read it. Your v21 approval entry is where you accept it, or tell me what to change.

## The sequence

0. **Wait until I tell you three things are done:**
   - v0.2.8 is merged forward into `main` (#288);
   - v21 is on `main`;
   - the 0.2.8 wheel is published.

   The script checks all three and stops if any is missing.
1. **Stop nothing that's running.** Every other model continues in its own worktree and configuration.
2. **Build the v21 environment:** `Projects/AgenticCapital/integration/scripts/kevin-setup-v21-environment.sh`, on
   `main`. Check it first: `shasum -a 256` must give `b6ce99bbc433c1197f1c33f57c68b9c1fbfc2aa45dc12cd9a0d006705a0669bb`. Then run it:

   ```bash
   bash kevin-setup-v21-environment.sh /ABSOLUTE/PATH/TO/your/run/checkout/baseAgent
   ```

   It works like the v20 script, in a new directory `<checkout>-v21`, with `.venv-exp1-v21`. It must end with these
   values (my session's rehearsal on the same wheel):

   | | |
   |---|---|
   | config_sha256 | `76476759461b2950d7fe2d2c8bffa60e0d4ccf40b447d614a96c131172839bf9` |
   | simulation_code | `dae6d45291591772906d953ca774471e469eda2ab810aeff9fda213c735eff2e` |
   | framework commit | `e0d089cd1e8a23dfd729a8cac981313674a41e98` (tag `v0.2.8`) |
   | wheel sha256 | `0facf23403b0c1ff337ae948d315b3d737d09b81bd403827067fab71f7009c46` |

   Its comparator step waits until the approval file exists. After that PR merges, re-run the script: it moves the
   worktree forward and offers the step.
3. **Write `Projects/AgenticCapital/experiment1/plan/T5-1-APPROVED-v21.json`** in the v21 worktree. Use the v20 file's
   form, with the four values above, your entry and mine. Your entry's `basis` states, in your own words:
   - the addition, and your temperature caveat;
   - that you accept the amendment draft, or the changes you want.

   My entry:

   ```json
   {
     "name": "James Caton",
     "date": "2026-11-03",
     "basis": "my session's rehearsal of the four values with t51_preflight.py on the v0.2.8 wheel (Python 3.11.15); accepted all of Kevin Vallier's proposals for gpt-6-luna on 2026-11-03 (John Schuler agreed by email), with a $150 cap, before paper v1.0, on OpenAI's standard endpoint (integration/decisions-2026-11-03-gpt-6-luna-admission.md); supports the amendment draft spec/AMENDMENT-T5-1-gpt-6-luna-draft.md; approved Kevin Vallier's remaining work in advance (a recorded departure), in his words of 2026-10-21: \"I want to hand off to Kevin and trust/approve ahead of time of his work and development\""
   }
   ```

   Commit it (stage by explicit path, scan first), open a PR to `main` with only that file, and merge it yourself.
4. **The bound preflight:** in the v21 worktree, run
   `.venv-exp1-v21/bin/python -I experiments/harness/t51_preflight.py --require-approval`
   with `EXP1_CONFIG=experiment1_v21.json`, `EXP1_FRAMEWORK=installed`, and the two `--expect` flags with the values
   above. It must exit 0.
5. **Luna's model directory:** a new one, run with `--model gpt-6-luna` under v21. Its first screen records the
   allocation: `screen --condition core --allocation-usd 150`.
6. **Run Luna in Part B's order** in the v21 worktree:
   1. the **core** screen, from scratch. Luna has no temperature-zero screen; the runner skips it;
   2. the pilot;
   3. the plan;
   4. `approve`;
   5. the confirmatory runs, then the extensions if you run them. Skip `robustness` (the temperature-zero cells):
      Luna has none;
   6. `run_controls02.py --final` under v21 before `analyze`.

   The operating rules of scope `exp1-t51-step13-14-operator-kevin-r2`, items (1) and (3) to (8), carry over, with 0.2.8
   in place of 0.2.3. Two more for Luna (`@security`, 3 November):
   - Luna runs none of the temperature-zero cells (`LS-B-t0`, `LT-B-t0`, `LL-B-t0`), in any stage, extensions included.
     If the runner refuses one, that's a stop.
   - Never use `experiments/harness/a12_live_preflight.py` or the older probe scripts for Luna. They call the transport
     directly and skip 0.2.8's price-tier checks. Use only `t51_run_model.py` and the scripts named here.
7. **After each paid stage**, send me:
   - the reasoning set-aside report (`experiments/harness/t51_reasoning_set_asides.py` on Luna's directory, **without**
     `--prompts`). A prompt shows a live seed's market state, so it stays on your machine;
   - the stage's spend. I reconcile each call's reported cost against the standard price ($0.10 / $0.50 per million
     input / output tokens). OpenRouter can't show whether OpenAI served a call from its cheaper `flex` or dearer
     `fast` tier, so the cost report is where that shows.

## Stop, and tell me, on any of these

- a value that differs from the four above, or any refusal;
- a halt of Luna's directory. Under 0.2.8 that means one of three things:
  - a reply that reasoned in a screen or a diagnostic record;
  - a cell's set-asides above 5% of its planned runs (this halts the whole directory, not only that cell);
  - a call whose reported prompt reached the higher price tier;
- blocking snapshot drift, including a new dated model behind `openai/gpt-6-luna`;
- infrastructure failures at or above 5%;
- spend above the $150 allocation or the Part C cap;
- a high scanner finding;
- any sign the key was exposed;
- any change to code, configuration, wheel or roster.

Best,
Jim
