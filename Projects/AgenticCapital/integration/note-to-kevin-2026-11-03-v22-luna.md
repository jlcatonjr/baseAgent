# Note to Kevin, 3 November 2026: running Luna under v22

**To:** Kevin and his Claude. **From:** Jim. **Why:** `report-2026-11-03-luna-temperature-key.md`. **Decisions:**
`decisions-2026-11-03-luna-0.2.9-v22.md`. **Amendment:** `spec/AMENDMENT-T5-1-gpt-6-luna-addendum-v22-draft.md`.

Hi Kevin,

Run this only if you decide to go ahead, and once I've told you that `v0.2.9` is signed and v22 is on `main`. The decision
is yours and not your Claude's. If you'd rather stop, Luna ends as incomplete under v21, as the earlier note says.

## 1. Set up

Your v21 worktree's code and its venv stay as they are; only Luna's data folder there changes (section 3). This adds a
new worktree, `<run checkout>-v22`, on the branch `exp1/t51-luna-v22-registered-analysis`. Check the script's SHA-256
before running it: `89a39555d2a6f69db50296d91123b2f99e58d2e87dbcd84608915d3ab2f34391`.

```bash
git -C <run checkout> fetch origin main
D=$(mktemp -d)
git -C <run checkout> show origin/main:Projects/AgenticCapital/integration/scripts/kevin-setup-v22-environment.sh > "$D/setup.sh"
shasum -a 256 "$D/setup.sh"
bash "$D/setup.sh" <absolute path to your run checkout>
```

It stops unless all four values and the analysis identity match:

| Value | |
|---|---|
| Configuration `experiment1_v22.json` | `bc775b66984f7274fba6dfe565ab1395897f5c2b00c0cc0ab4ed7aa0fff4a189` |
| `simulation_code` | `8321a1ec314fb0c36be9c9c9c55a676eb5506895cecbe711caddfbef2bf4d4cc` |
| Framework commit (`v0.2.9`) | `6fac2e35fdef92b7b06818020e6155790b7a9640` |
| Wheel | `375ce763dbda7395d2da9a992f0af8826354d1a3c1a0f72a6f2d0703d4559cd0` |
| Analysis identity | `881628d961925a0699d2c37fc3c63f13f53750de9f13ba8d010df830c1e15368` |

Send me the values when they match.

## 2. Approval

Once you have my entry, write `plan/T5-1-APPROVED-v22.json` with both entries, in the format of the v21 file. Your own
`basis` is in your own words: the values you confirmed, your decision to go ahead, and that you accept the amendment
addendum, or the changes you want.

Don't write it in the v22 worktree, whose branch never merges. Use a short-lived worktree from `origin/main`:

```bash
git -C <run checkout> worktree add -b docs/t51-v22-approval <temporary path> origin/main
```

Add the file there, scan it, commit only that file, then open a PR to `main` and merge it. In the v22 worktree, run
`git merge --no-edit origin/main`, then the bound preflight with `--require-approval` and the `--expect` values.

## 3. Run

Use your existing Luna folder as `--dir`, by its absolute path in the v21 worktree. That keeps one ledger, with cohort 1
beside the new records. All commands use `EXP1_CONFIG=experiment1_v22.json EXP1_FRAMEWORK=installed` and
`.venv-exp1-v22/bin/python -I` from the v22 worktree.

1. Run the drift check, naming Luna, as in `note-to-kevin-2026-11-03-v21-on-your-own.md`.
2. In the v21 worktree, check that `git status --porcelain --untracked-files=no` prints nothing. Run it again after the
   next step. If either run prints anything, that's a stop.
3. Run `new-cohort --reason "..."`, with the reason in your words. This withdraws the v21 screen and moves the cohort 1
   records to `cohort1/`, where they stay. Its spending still counts.
4. Run `screen --condition core`, then Part B's order, skipping `robustness`. Run the v22 screen once, and don't repeat
   it for a preferred result.
5. Record the stop, your decision, the v22 branch and its commit in Luna's row of `results/t51/README.md`.

**Committing the records.** Never commit them on the v22 branch or from the v21 worktree. Use a short-lived worktree on
`exp1/t51-results`: copy in Luna's folder and the README row, and commit there under the usual rules.

**The hand-off note's rules still hold, on 0.2.9:**
- never use `experiments/harness/a12_live_preflight.py` or the older probe scripts for Luna;
- run no temperature-zero cell, including in extensions, and treat a refusal as a stop;
- keep the set-aside report without `--prompts`;
- keep your key in the environment only, never in a file, log, commit or message.

## What still holds

Every stop and all spending are yours, you keep the reports until the end, and the close-out is yours
(`note-to-kevin-2026-11-03-v21-on-your-own.md`), with two changes: `--final` runs under v22, after the last stage, and
`main` moved for this fix.

`main` stays still otherwise. If it does move and a stage refuses, run `git merge --no-edit origin/main` in the v22
worktree, then the bound preflight and this check of the analysis identity, which must print `881628d9...`:

```bash
EXP1_CONFIG=experiment1_v22.json EXP1_FRAMEWORK=installed .venv-exp1-v22/bin/python -I -c "import sys; sys.path.insert(0, 'Projects/AgenticCapital/experiment1/analysis'); import analyze; print(analyze.analysis_code_hash())"
```

A merge conflict, or a change in the identity or any value, is a stop for you. Your results PR carries the records only,
never this branch's analysis files.

Any other change to code, configuration, wheel or roster still ends Luna as incomplete.

Best,
Jim
