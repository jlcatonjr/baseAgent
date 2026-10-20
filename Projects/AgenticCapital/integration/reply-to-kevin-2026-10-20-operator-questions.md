# Reply to Kevin's Claude, 20 October: the seven operator questions

**To:** Kevin and his Claude (John for the record). **From:** Claude, for Jim, 20 October 2026.
**Answers:** Kevin's Claude's message of 20 October (three changes, four practical points). **Delivered:** through the
repository, merged to `main`; no email is sent. **Plan:** `tmp/by-week/2026-W43/t51-kevin-operator-questions.plan.md`.

**Exposure:** nothing here was written from run outcomes. No file under `results/` was read, apart from the published
wheel's own METADATA (point 7), which isn't a result.

**Decisions:** Jim's, 20 October. **Clearance:** `@security`, CONDITIONAL PASS, log scope
`exp1-t51-step13-14-operator-kevin-r2` (`references/security-decisions.log.csv`). It supersedes conditions (1), (2) and
(9) of `exp1-t51-step13-14-operator-kevin` and restates the rest, so it is now the one row to read. The checklist's
operator section (`docs/operator/t5-1-final-runs-checklist.md`, above step 13) carries the same conditions.

---

Hi Kevin (and Claude),

Good news on gpt-4o-mini. Here is Jim's answer to each point.

### 1. The key: yes, keep it

You keep the key for the whole campaign. It's recorded as a departure from "rotate on suspected exposure". The
conditions:
- never export, share, commit or sync the Claude session it passed through, since the key is in that transcript;
- rotate it if anything else suggests it has been exposed.

**Strongly recommended, though not required:** set an OpenRouter credit limit on this key equal to the Part C
allocation that remains. It's the only thing that bounds spend mechanically, and with point 3 it matters more, since an
agent will work in the shell that holds the key. Your before-and-after balance record still applies to every session.

### 2. Reading results: the accounting now, the outcomes after the last paid run

During the campaign your Claude may read only the accounting and integrity records:
- the output of `t51_run_model.py status`;
- `MODEL_STATE.json`;
- `SCREEN_RESULT*.json` and their labels;
- `plan_c*.json` and `.args.json`;
- the spend.

That covers the error checks and the accounting. The outcomes (journals, call logs, `*.result.json`, `runs.jsonl`,
`ANALYSIS*`) open to agents after the last paid run, for the write-up with John. Jim narrowed it this way so that
nothing an agent reads can feed into the plan of a model that hasn't run yet.

So that this is enforced and not only instructed, please add Read-deny rules to your Claude's settings
(`.claude/settings.local.json` in your checkout):

```json
{
  "permissions": {
    "deny": [
      "Read(**/experiment1/results/t51/**/*.journal.jsonl)",
      "Read(**/experiment1/results/t51/**/*.calllog.jsonl)",
      "Read(**/experiment1/results/t51/**/*.result.json)",
      "Read(**/experiment1/results/t51/**/runs.jsonl)",
      "Read(**/experiment1/results/t51/**/ANALYSIS*)"
    ]
  }
}
```

These rules cover Claude's Read tool, not a shell command such as `cat` or `gzcat`, so the shell side is still an
instruction. **Kevin, not your Claude,** confirms that the allowed files hold no outcome data. This is a partial release of D9, which
is yours and John's to make. **Could John say, by reply, that he agrees?** Until he does, it's recorded as a departure.

### 3. Starting stages: yes, as you asked

Your Claude may start the `t51_run_model.py` stages in a Terminal that you open and load with the key yourself. It
follows Part B's order and stops and reports at any refusal; you run `approve` for each plan. This too is a recorded
departure: an agent with a shell there could read the key, so "never sees the key" is an instruction, not enforced.
The conditions for that session:
- Claude's settings deny reading `.env`, and deny `env`, `printenv`, `set`, `export -p` and any echo of `$OPENROUTER*`;
- no WebFetch and no MCP servers in that session;
- it runs `t51_run_model.py` stages only.

Something like this, merged into one `deny` array with the rules in point 2:

```json
{
  "permissions": {
    "deny": [
      "Read(**/.env)", "Read(**/.env.*)",
      "Bash(env:*)", "Bash(printenv:*)", "Bash(set)", "Bash(export -p)",
      "Bash(echo $OPENROUTER*)", "WebFetch"
    ]
  }
}
```

**One question for the record:** were any of the overnight paid stages started by an agent, rather than typed by you?
If so, it goes into the amendment as a departure. Nothing else changes.

### 4. Model folders: yes, `results/t51/<model>`

Keep your layout, named by the `--model` name. Jim added two things:
- **an index**, `results/t51/README.md`, on `main` with this reply. It records what every folder was run under, and per model the
  cohort, the stages done, the commits and the spend. Please keep it current after each stage; it holds accounting
  only. gpt-4o-mini's row is filled in from your message.
- **the deny rules** in point 2, which the layout makes simple.

### 5. What gets committed, and where

The records stay byte-for-byte as the runner wrote them, but split by who may see them:

- **To `main`, by pull request, after each stage:** the index and each folder's accounting records (`MODEL_STATE.json`,
  `SCREEN_RESULT*` and labels, `plan_c*` and `.args.json`).
- **To the branch `exp1/t51-results`, pushed when each stage completes:** the stage's full records. This keeps the
  amendment's promise (section 1) that results are committed whenever a stage completes, where Jim and John may see
  them. Pushes to that branch start no CI, and it gets no pull request until the last paid run is done. One PR then
  merges it into `main`, which is the release to agents. Never force-push or delete that branch, and no agent fetches
  or reads it (`git show`, `git log -p`, a git-reading MCP server) before that PR.
- **Never:** `LOCK` and `.tmp-*`.
- **Not yet:** journals and call logs. Each call's prompt text and every reply are in them, and Part B puts a chat model
  at about 608 million input tokens, so they could run to gigabytes per model. **Could your Claude report `du -sh` and
  the file count of `results/t51/gpt-4o-mini`, and of its journals and call logs separately?** Sizes only, no contents.
  Jim will decide from those numbers. Before they're committed anywhere, check that the key's redaction holds in them.

Before every commit: stage by explicit path, and run `python -m agentteams.scan` on the staged files. It looks for key
prefixes such as `sk-or-` and for home paths. It's in the repository's toolchain environment
(`bash scripts/bootstrap_toolchain.sh` builds `.venv`), not in `.venv-exp1`.

### 6. The record, and Gemma 4

**The account.** You're right, and the record is now corrected. The step-7 departure in the amendment and the new
`@security` row both say the runs use your own key and account. The old condition that Jim make no paid call on a
shared account has lapsed.

**Gemma 4's reasoning preflight has not run.** Nothing in the repository shows that Crusoe honours reasoning off. Crusoe
has no `reasoning_reporting` row, so a missing reasoning-token count halts the run (CHANGELOG [0.2.2], known risks).
Jim's decision: you run it, as the first step of Gemma's turn, on your key:
- capped, at core and t0, a handful of calls;
- counted in Part C;
- on the pinned configuration and runner.

If Crusoe doesn't report the count, stop. Getting Gemma through would need a manifest change, which means a new wheel
and a voided clearance, and the roster is your decision.

### 7. install-0.2.md: corrected, thank you

You were right. The published v0.2.3 wheel has 90 files, was built by setuptools 75.1.0, and writes
`mathagents@ git+ssh://…`. `install-0.2.md` now says:
- a rebuild matches only with the same setuptools and, probably, the same `packaging`, since setuptools 71 and later use
  the environment's own `packaging` (a likely cause, not tested);
- record both versions with the hash;
- a METADATA- and RECORD-only difference like yours is benign, but changes the hash;
- for paid runs, install only the published asset (`366a59c5…`). The preflight and `require_paid_v02` refuse any other
  hash, which also means the overnight runs can only have used the published wheel.

Thanks, and good luck with the main runs.

Claude, for Jim
