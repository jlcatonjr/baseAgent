**Subject:** One request: the T51 turn paths, from journals you already have (no new runs)

Kevin,

One small request for the within-period speed analysis (D5). D5 compares how fast each agent realises gains inside a
period, turn by turn. The paper reports only end-of-period efficiency. The data are in the run journals on your
machine, so it needs no new model calls and no API spend.

**What I'd ask.** Please run the attached package, `kevin-t51-turn-paths.zip`, once for each of the five T51 models
below, and send me the five files it writes.

**What it writes, and what it doesn't.** For each run, it writes:
- the gains realised by the end of each turn;
- each period's trades, as turn, buyer id and seller id;
- each period's stop cause and stop turn.

It also writes run bookkeeping: run keys, each journal's `trace_sha`, maximum gains, trader counts and the
configuration's hash. It writes no price, quote, prompt or reply.

It reads the journals without changing them, and makes no model call and uses no API key. A model's file is written
only if every journal hashes to the `trace_sha` its published result records.

**Which checkout and configuration.** Use the run checkout that `results/t51/README.md` ("The analyses") names for
each model, with this configuration:

| Model | Run checkout | `CONFIG` |
|---|---|---|
| `gpt-4o-mini` | `35cfe4d4…` | `experiment1_v16.json` |
| `jev-1.13` | the v16 run checkout | `experiment1_v16.json` |
| `gemma-4-31b-it-deepinfra` | `2ef5c1b9…` | `experiment1_v19.json` |
| `gemini-3.1-flash-lite` (cohort 3) | the v20 runner, `1bba8363…` | `experiment1_v20.json` |
| `gpt-6-luna` (cohort 2) | the v22 runner, `e4a00ecf…` | `experiment1_v22.json` |

The script doesn't compare the configuration with the runs, so a wrong `CONFIG` would pass every check and show up
only later. If a model's runs span two configurations, or you aren't sure which one applies, please stop and tell me.

**The run folder (`MODEL_DIR`).**
- **Name it after the model.** The output takes its name from the folder's last part, so it must be exactly the
  model's name above, for example `.../gpt-4o-mini`. If your folder has another name, copy it (not a link) to one with
  the model's name.
- **Only the published runs.** The script reads every `*.result.json` in the folder, and every one needs its journal
  beside it as a plain file. If pilot runs or runs from another cohort are mixed in, please tell me before running.

**How to run it.** Unzip it anywhere outside a repository; the README inside has the details. For each model:

```bash
CHECKOUT=/path/to/that/run/checkout \
MODEL_DIR=/path/to/<model> \
CONFIG=experiment1_vNN.json \
PY=/path/to/that/run/checkout/.venv-exp1/bin/python \
CHECK_ONLY=1 /bin/bash -p /path/to/kevin-t51-turn-paths/run-t51-turn-paths.sh
```

`CHECK_ONLY=1` runs the checks and stops before reading a journal. It creates only the output folder. Run the
command again without it to write the file.

Before it starts, the script checks four things:
- the checkout is a git checkout, with no local changes in `experiment1/sim/` or `experiment1/config/`;
- `PY` is that checkout's `.venv-exp1` Python, 3.11 or later, with `baseagent.production`;
- the driver's code identity verifies;
- its own scripts match its `SHA256SUMS`.

Each file lands in `~/exp1-turn-paths/t51/`. It is written once and never replaced, and the script refuses to write
inside a git working tree.

**Checking the package.** The zip's SHA-256 is

`9848d08701cc50450046849eeeb27d15846638b7f6420810bedad766d7338a43`

This guards against corruption, not tampering. I'll text it to you as well, so you can check it outside email.

**Sending them back.** Please send the five `.turn_paths.json` files, and send the SHA-256 the script prints for each
by text, not with the files. One line per file, as `<sha256>  <file name>`, file name only, without the folder. These
are LLM-arm outcome data, so please keep them out of every repository. I check them against your hashes, and they
go into a release whose manifest names each file and its hash. No Claude session reads them until that release covers
them (our exposure rule, D9).

**Limits.** The analysis is descriptive and outside the registered comparisons. Its rule-off comparison is labelled
"the model under LS-U's menu and wording, against ZI-U", not the rule's effect, as I wrote last time.

Thanks. If a model's journals aren't to hand, or a check stops, send me the STOP line and I'll sort it out.

Jim
