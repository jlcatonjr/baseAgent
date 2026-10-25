# Experiment 1, T5-1: the operator checklist for the final runs on baseAgent v0.2.3 (v16 re-pinned 19 October; before that v0.2.2 and v0.2.1)

*Prepared 2026-10-13 for Jim's machine. It follows amendment T5-1, Section 6, steps 4 to 7
(`Projects/AgenticCapital/experiment1/spec/AMENDMENT-T5-1-0.2.0-draft.md`) and `docs/operator/install-0.2.md`. Nothing
here has been run on the operator machine. The amendment is a draft: where this file and the amendment differ, the
amendment governs.*

Each step names who does it. **BLOCKED** marks a step that can't start until the item named is settled. Steps up to 9
spend nothing and call no model. Paid steps start at step 13.

## Rules that hold throughout

- No agent reads `.env` or any key. Keys stay in the operator's own shell process.
- Stage files by explicit path. Never `git add -A` or `git add .`, never `git reset --hard`, never a bare `git stash`.
- Run the experiment's Python with `-I`, so that neither the current directory nor a user site can supply a second
  `baseagent`.
- Every command below runs from the repository root of a clean checkout of `main`.
- The exposure rule (D9) still binds agents. The operator may read the results; an agent may read only the control
  files the rule allows.

## Blockers to clear first

| # | Item | Who | Status |
|---|---|---|---|
| B1 | **The roster** (open item 7, D36): Kevin's of 13 October, llama-3.3-70b-instruct left out for now and gemma's place to google/gemma-4-31b-it at crusoe/bf16. v16 has no separate model list: the roster lives in the uniformity manifest of the baseAgent wheel that v16 pins (v0.2.3; Gemma 4 31B since v0.2.2, re-pin of 18 October, which changed v16's SHA-256). | Kevin | **done 2026-10-18** (in v16 through its pin) |
| B2 | **The analysis edit** (open item 2, amendment step 3): the draft branch `feat/t5-1-analysis-edit-draft`, for Kevin to review. See the note below the table. | Kevin | **done 2026-10-18** (#123 merged, with Kevin's five changes) |
| B3 | The default configuration switch, `ac_sim02.CONFIG_NAME = 'experiment1_v16.json'` (amendment step 3), drafted in #123 with the analysis edit. Until it merges, every command below sets `EXP1_CONFIG=experiment1_v16.json`. | Kevin | **done 2026-10-18** (#123 merged) |
| B4 | Approval of Parts A to D with this amendment (amendment step 5), and the Part C addendum's dollar allocation (open item 9). | Kevin, John, Jim | **done 2026-10-19** (Kevin, Jim; John by acceptance of their approval, verbally at the Zoom meeting of 19 October, confirmed in writing by email of 20 October: `integration/john-email-2026-10-20-t51-step10-written-confirmation.md`; the unrun preflight is logged as a departure) |
| B5 | numpy and scipy in `.venv-exp1`. See the note below the table. | Jim, `@security` | **resolved 2026-10-13**: locked, cleared, checked |
| B6 | John's Bayesian plan joins the re-freeze if it's ready in time (open item 8, D34); otherwise it is frozen later. | John | optional |

**Note on B2.** On that branch, `planner.simulation_code()` imports the 0.2 driver (`ac_sim02`) and refuses if the
driver's configuration differs from the planner's, so a 0.2 pilot is checked against the 0.2 identity, and
`test_analysis.py` passes 33 of 33 without the nested 0.1 clone. Kevin answered B on 13 October: merge with his five
changes (`integration/consolidated-report-2026-10-13/replies/kevin-2026-10-13.md`, item 3).

**Note on B5.** `install-0.2.md` installs the wheel with `--no-index --no-deps`, so `.venv-exp1` has only baseAgent.
Several steps need more than that:

- `analysis/analyze.py` (step 9) and the planner import numpy and scipy;
- `sim/screen02.py` and `sim/diagnostics02.py` (step 13) import `scipy.stats`.

Resolved on 2026-10-13. `Projects/AgenticCapital/experiment1/requirements-exp1-analysis.txt` locks numpy 2.4.6 and
scipy 1.17.1 by hash: under Rule S-10 these are the newest releases with CPython 3.11 macOS arm64 wheels uploaded at
least 14 days earlier, and OSV lists no known vulnerability for either (`@security` cleared the download; Jim chose
the newest set past the cooldown). On the control data, the analysis gives identical classifications and identical
numbers with this set and with numpy 1.26.4 and scipy 1.13.1
(`experiments/harness/evidence/t51_analysis_versions_2026-10-13.json`). The preflight checks the installed versions
against the lock; `analyze.py` records them in its output's runtime.

## Steps

### Prepare (no spend)

1. **Jim: get a clean checkout of `main`** that holds the roster (B1), the analysis edit (B2) and the configuration
   switch (B3).

   ```bash
   git fetch origin && git checkout main && git pull --ff-only
   git status --short            # must print nothing
   git log -1 --format=%H        # record it
   ```

2. **Jim: the interpreter.** It must be exactly Python 3.11.15 (`harness.python`, T5-1-a).

   ```bash
   PY=$(command -v python3.11); "$PY" -c 'import platform; print(platform.python_version())'   # 3.11.15
   ```

3. **Jim: build the v0.2.3 wheel, or reuse the recorded build** (`install-0.2.md`, steps 1 and 2, with
   `SHA=3b4306df15293c85344c0e0b022741018a280a50`). For v0.2.3, step 1's archive also takes the two preflight evidence
   files that the wheel now ships (the uniformity manifest's `reasoning_reporting` evidence):

   ```bash
   git -C "$REPO" archive --format=tar -o build/src.tar "$SHA" -- pyproject.toml setup.py .gitattributes \
       README.md LICENSE NOTICE baseagent augment \
       experiments/harness/llm_uniformity.json experiments/harness/uniformity_policy_pin.py \
       experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe.json.gz \
       experiments/harness/evidence/manifest_preflight_2026-10-02_core_probe_gemini-int31.json.gz
   ```

   Then check its hash:

   ```bash
   shasum -a 256 build/wheels/baseagent-0.2.3-py3-none-any.whl
   # must be 366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337
   ```

4. **Jim: install it into `.venv-exp1`, hash-checked** (`install-0.2.md`, steps 3 and 4). Use an absolute path:

   ```bash
   printf 'baseagent @ file://%s/build/wheels/baseagent-0.2.3-py3-none-any.whl --hash=sha256:366a59c573bc76bbc7231d7ff7a0af903e57cdf49fe1888c5ad7d5514f57c337\n' "$PWD" > requirements-baseagent.txt
   "$PY" -m venv .venv-exp1
   .venv-exp1/bin/python -m pip install --no-index --no-deps --require-hashes -r requirements-baseagent.txt
   ```

   Then numpy and scipy, by hash (B5). The download is the only network step; the install itself is offline:

   ```bash
   .venv-exp1/bin/python -m pip download --only-binary=:all: --no-deps --require-hashes \
     -r Projects/AgenticCapital/experiment1/requirements-exp1-analysis.txt -d build/deps
   .venv-exp1/bin/python -m pip install --no-index --find-links build/deps --no-deps --require-hashes \
     -r Projects/AgenticCapital/experiment1/requirements-exp1-analysis.txt
   ```

5. **Jim: the preflight.** It is read-only: no network, no model, no key. It exits 1 on any mismatch.

   ```bash
   EXP1_CONFIG=experiment1_v16.json EXP1_FRAMEWORK=installed \
     .venv-exp1/bin/python -I experiments/harness/t51_preflight.py
   ```

   Every line must be `PASS` or `INFO`:
   - the interpreter is 3.11.15;
   - the framework source is `installed`;
   - `harness_head` is `3b4306df…`;
   - the wheel hash from `direct_url.json` is `366a59c5…`;
   - the framework version is `0.2.3`.

   The approval artifact is reported as absent; that is expected at this point. Record the printed `simulation_code`
   and `config_sha256`.

6. **Jim: the identity check, as the amendment gives it** (step 4). It must print the same values as step 5:

   ```bash
   EXP1_FRAMEWORK=installed EXP1_CONFIG=experiment1_v16.json .venv-exp1/bin/python -I -c "
   import sys, hashlib; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/sim')
   import ac_sim02 as S
   print(S.FRAMEWORK_SOURCE, S.CODE_ID['harness_head'])
   print('simulation_code', hashlib.sha256(S.canon(S.CODE_ID).encode()).hexdigest())
   print('config_sha256', hashlib.sha256(open(S.CONFIG_PATH, 'rb').read()).hexdigest())"
   ```

7. **Jim: the replay oracle on the release commit** (PLAN T5-1, "done when"):

   ```bash
   python3 experiments/harness/t31_driver_acceptance.py oracle --all
   ```

8. **Jim: the development control block, into `results/`.** It never overwrites, and it refuses if any
   `controls_v16*` output already exists.

   ```bash
   EXP1_CONFIG=experiment1_v16.json EXP1_FRAMEWORK=installed \
     .venv-exp1/bin/python -I Projects/AgenticCapital/experiment1/sim/run_controls02.py
   ```

   Its regression step compares every cell mean with `controls_v15.json`. Under 3.11.15 the largest difference is
   expected to be 0. A development check on a 10-seed subset, run on the checkout and not on the wheel, gave 44 of 44
   cell summaries equal under 3.11.15. Under 3.12.7 it gave 8 of 44, from last-bit float differences (at most 4.0e-16
   relative). Evidence: `experiments/harness/evidence/t51_controls02_dev_v021_2026-10-13.json`.

9. **Re-freeze the analysis. Done 2026-10-19** (`10f0e4b`, #170). Kevin, John and Jim approve Parts A to D with the amendment
   first. Then Jim runs:

   ```bash
   git mv Projects/AgenticCapital/experiment1/plan/ANALYSIS_FROZEN.json \
          Projects/AgenticCapital/experiment1/plan/archive/ANALYSIS_FROZEN_v15.json
   EXP1_CONFIG=experiment1_v16.json EXP1_FRAMEWORK=installed \
     .venv-exp1/bin/python -I Projects/AgenticCapital/experiment1/analysis/freeze_analysis.py
   git add Projects/AgenticCapital/experiment1/plan/ANALYSIS_FROZEN.json \
           Projects/AgenticCapital/experiment1/plan/archive/ANALYSIS_FROZEN_v15.json
   git commit -m "exp1(T5-1): re-freeze the analysis on v16"
   ```

   No agent runs `freeze_analysis.py`.

### Approve (no spend)

10. **The approval artifact. Done 2026-10-20** (PR #176, merged at `a35acee`; John by acceptance, see B4; his written confirmation of 20 October replaced "no written record" in his entry).
    - **Kevin, John and Jim** each confirm the values printed in step 5: `config_sha256` (after the roster is in v16),
      `simulation_code`, the commit and the wheel hash.
    - **Jim** then writes `Projects/AgenticCapital/experiment1/plan/T5-1-APPROVED.json` in the form given in amendment
      step 6, and commits it.
    - No agent creates this file.

11. **Its provenance. Jim. Done 2026-10-20:** merged to `origin/main` (`a35acee`); the bound preflight passed and
    `identity.approval_provenance` gives `origin/main`. Either:
    - merge it to `origin/main` through the reviewed path; or
    - sign it in his own shell with the `jim-operator-2026-10` key, using the snippet in amendment step 6. The private
      key never enters the repository or an agent's environment.

    Then re-run the preflight, binding the confirmed values:

    ```bash
    EXP1_CONFIG=experiment1_v16.json EXP1_FRAMEWORK=installed .venv-exp1/bin/python -I \
      experiments/harness/t51_preflight.py --require-approval \
      --expect-simulation-code <confirmed> --expect-config-sha256 <confirmed>
    ```

    The preflight does not check provenance; `identity.require_paid_v02` does, on every paid entry point.

12. **`@security`: the verdict for execution**, logged in `references/security-decisions.log.csv` before any paid call.
    **Done 2026-10-20:** CONDITIONAL PASS, under six conditions (the row scoped `exp1-t51-step12-execution`).

### Execute (paid), in the order of Part B

**Operator for steps 13 and 14: Kevin** (Jim, 2026-10-20), on his own machine, under `@security`'s re-scoped verdict
(log scope `exp1-t51-step13-14-operator-kevin-r2`, which supersedes `exp1-t51-step13-14-operator-kevin`). Before the
first paid call, Kevin installs the published v0.2.3 wheel (the release asset, sha256 `366a59c5…`) hash-checked in
`.venv-exp1`, replacing any rebuilt wheel, and runs the bound preflight.

- **The key is Kevin's own**, on his own OpenRouter account. It passed once through his Claude session, and he keeps it
  for the campaign (a recorded departure). Never export, share, commit or sync that session's transcript. Rotate on
  any further sign of exposure. Strongly recommended: an OpenRouter credit limit on the key equal to the remaining
  Part C allocation, the only mechanical bound on spend. Kevin records the balance and usage before and after each
  session, and stops before Part C's allocation.
- **Who starts paid stages.** Kevin's Claude may start `t51_run_model.py` stages in a Terminal Kevin opens and loads
  with the key himself, in Part B's order, stopping and reporting at any refusal. Kevin runs `approve` for each plan.
  In that session Claude's settings deny reading `.env` and running `env`, `printenv`, `set`, `export -p` or an echo of
  `$OPENROUTER*`, and it has no WebFetch or MCP. This confinement is an instruction, not enforced (a recorded
  departure).
- **Model folders:** one per model at `Projects/AgenticCapital/experiment1/results/t51/<model>`, named by the `--model`
  name, with the index `results/t51/README.md` kept current after each stage.
- **What agents read during the campaign:** only `t51_run_model.py status` output, `MODEL_STATE.json`,
  `SCREEN_RESULT*.json` and their labels, `plan_c*.json` and `.args.json`, and the spend. Kevin's Claude settings deny
  Read on `**/results/t51/**/*.journal.jsonl`, `*.calllog.jsonl`, `*.result.json`, `runs.jsonl` and `ANALYSIS*`. Kevin,
  not an agent, confirms that the allowed files hold no outcome data. Outcomes open to agents after the last paid run.
- **Commits.** Stage by explicit path, and run `python -m agentteams.scan` on the staged files before each commit.
  Never commit `LOCK` or `.tmp-*`. Each completed stage's full records go to the branch `exp1/t51-results` (pushed, no
  PR until after the last paid run; never force-pushed or deleted, and no agent fetches or reads it before that PR);
  `main` takes only the accounting records above, through a PR. Journals and call
  logs wait until their sizes are measured (`du -sh` and file counts only) and their redaction is checked.
- **Gemma 4 31B (`crusoe/bf16`):** the first step of its turn is a capped reasoning-off preflight on Kevin's key,
  counted in Part C. If Crusoe doesn't report a reasoning-token count, stop: a manifest change means a new wheel, which
  voids this clearance, and the roster is Kevin's decision.

13. **Kevin, per model on the settled roster, under decision T5-1-b:**
    1. a new cohort;
    2. screens at both temperatures;
    3. a new pilot (Kevin and John pay for the pilots);
    4. a new plan;
    5. `approve_plan`.

    Then the confirmatory runs. Every entry point passes `llm_runner.require_verified` → `identity.require_paid_v02`,
    and refuses on any mismatch.

14. **Kevin: the final comparator block.** It writes to `results/final/` and never overwrites:

    ```bash
    EXP1_CONFIG=experiment1_v16.json EXP1_FRAMEWORK=installed \
      .venv-exp1/bin/python -I Projects/AgenticCapital/experiment1/sim/run_controls02.py --final
    ```

15. **Close-out.** Record the runs in the amendment, and retire `sim/check_controls02_equivalence.py` and
    `experiments/harness/t51_preflight.py` (both are marked Lifecycle T5-1).
