# Opening Experiment 1's results in baseAgent's analytics app

**For:** Kevin and John. **Date:** 11 November 2026. **Version:** baseAgent `main`, the code that ships as v1.1.0.

baseAgent's analytics app can open Experiment 1's results: the control runs and each T51 model. The **Compare
families** page then sets families (cells) side by side, from one experiment or several. It shows medians and bands,
means with Student-t intervals, and differences from a reference you choose. The app reads your own copy of the
results on your own machine. Nothing is uploaded, and the server listens only on your computer (127.0.0.1).

The app opens Experiment 1 data only while a **release** covers it: a record, signed by Jim, that names the two of
you as the people who released the data. Without one, the importer refuses to read the files, and the server
withholds anything already imported. This guard is in the code. The first step is therefore yours.

## 1. You two: release the data to Jim

Reply to Jim, by e-mail or in a meeting, and say:
- **which results** to release. The candidates, all on `main` under `Projects/AgenticCapital/experiment1/results/`:
  - the control runs: `final/controls_final_vN.json` (v12–v16, v19, v20, v22) or the earlier `controls_vN.json`
    (v8, v11–v16). For an earlier record, say whether to include each run's event file, which the run-by-run event
    views need. For a final record the importer can't yet find the event files (see §3), so its runs import without
    them;
  - the T51 models with an analysis: `t51/gemini-3.1-flash-lite`, `t51/gemma-4-31b-it-deepinfra`, `t51/gpt-4o-mini`,
    `t51/gpt-6-luna` and `t51/jev-1.13`;
- **who may see it** (the recipients). The default is the two of you, plus anyone else you name;
- **the terms.** The default is "Collaborators only; not for publication", and every page showing the data displays
  them in a banner;
- **when the release ends**, or that it doesn't.

Each of you needs to send this. Jim records both answers, with the date and channel of each.

## 2. Jim: write and sign the release

Jim's steps, in his own terminal (agents can't write or sign a release):
1. Make the file list, which prints only paths and hashes, for each source you released. First check out the
   committed `main` head that Kevin and John will pull. The helper hashes the files on disk, so any local change under
   the results folder would give hashes theirs don't match:

   ```bash
   git switch main && git pull
   R=Projects/AgenticCapital/experiment1/results
   git status --porcelain -- $R          # must print nothing; stop if it does

   python3 -I tmp/operator/exp1-release-files.py controls $R/final/controls_final_v22.json
   python3 -I tmp/operator/exp1-release-files.py t51 $R/t51/gemini-3.1-flash-lite $R/t51/gemma-4-31b-it-deepinfra \
       $R/t51/gpt-4o-mini $R/t51/gpt-6-luna $R/t51/jev-1.13
   ```

   The helper is a local, gitignored script on Jim's Mac. It isn't in the repository, so `git pull` doesn't bring it.
   Without it, follow `references/releases/README.md` and hash each file with `shasum -a 256`; the import's list of
   files is given in `docs_src/guides/analytics.md` §7. The helper uses the importers' own file selection, so the list matches what the import reads. Every T51 folder
   Kevin and John import must be listed here, or that import stops. The T51 output runs to several hundred files
   per model. For an earlier `controls_vN.json` with event files released, add `--events`.
2. Copy `references/releases/TEMPLATE.json` to `references/releases/<id>.json`. Fill in `released_by` (both of you,
   with date and channel), `recipients`, `publication`, `expires` and `files`, and delete `_about` and `_fields`.
3. Sign it: `CHECK_ONLY=1 /bin/bash -p scripts/operator/sign-release.sh references/releases/<id>.json`, then the
   same command with `ASSUME_YES=1`.
4. Check it with `python -m baseagent.analytics.releases check <id>`, then commit it to `main` and tell you its id.

The record holds paths, hashes, names and terms only. It contains no results.

## 3. You: install, import and open

Once Jim has told you the release id:

1. **Update baseAgent and install it** (Python 3.11 or later). `cryptography` checks the release's signature. It is
   installed from the hash-locked lines in the CI requirements, so pip refuses any file whose hash isn't listed:

   ```bash
   cd baseAgent && git switch main && git pull
   python3.11 -m venv .venv && . .venv/bin/activate
   pip install -e .
   awk '/^[A-Za-z]/{p=($0 ~ /^(cffi|cryptography|pycparser)==/)} p' .github/ci-requirements.txt > /tmp/crypto-req.txt
   pip install --require-hashes --only-binary :all: -r /tmp/crypto-req.txt   # cryptography 50.0.1, cffi 2.1.1, pycparser 3.0
   python -m baseagent.analytics.releases check <id>      # must say the release verifies
   ```

   These versions had no OSV or GitHub advisory on 11 November 2026, when this guide was written.

2. **Make a results folder outside the repository and register it once.** The importer refuses a folder inside
   the repository unless it is gitignored:

   ```bash
   mkdir -p ~/baseagent-results
   python -m baseagent.analytics.results roots add ~/baseagent-results --label exp1
   ```

3. **Import what was released.** Each command writes new experiments into the folder; nothing in the repository
   changes:

   ```bash
   R=Projects/AgenticCapital/experiment1/results
   python -m baseagent.analytics.adapters.exp1 controls --source $R/final/controls_final_v22.json --root exp1 --release <id>
   for m in gemini-3.1-flash-lite gemma-4-31b-it-deepinfra gpt-4o-mini gpt-6-luna jev-1.13; do
     python -m baseagent.analytics.adapters.exp1 t51 --source $R/t51/$m --root exp1 --release <id>
   done
   ```

   An import stops, writing nothing, if any file it reads isn't in the release with exactly the hash listed there.

   **Event files.** `--events` also copies each run's event file. It works for the earlier `controls_vN.json`
   records, when the release includes their `events_vN/` files. For a final record (`controls_final_vN.json`) it
   currently finds nothing and says nothing: the importer looks for `final/events_vN/`, but the folder is
   `final/events_final_vN/`. Until that is fixed, final records import without event files. Compare families reads
   the runs table, not the event files.
4. **Open the app:**

   ```bash
   python -m baseagent.analytics.results serve       # then open http://127.0.0.1:8765/
   ```

   On **Results**, choose the `exp1` folder and open an experiment. Tick **compare** beside two or more families,
   from the same experiment or from several (controls and a T51 model, say), then open **Compare families**.

## What the pages do with the data

- **They never pool across settings.** Runs from different cells, phases or models are shown side by side, not merged.
- **Phases stay separate.** For T51, each phase (pilot, confirmatory), tier and cohort is its own experiment.
- **What counts as completed.** A control run takes its status from its own line in the runs file. A T51 run is
  "completed" when its result file exists. The study's own exclusions in `ANALYSIS.json` aren't applied; a T51 run
  counts as excluded only when its result file flags itself.
- **Means and intervals.** They use completed runs only. Every interval names its method, every rate shows its n, and
  every chart has a table and a CSV download.
- **The banner.** Each page with released data names the release and its terms.
- **Re-checked on every request.** If Jim revokes the release or it expires, the pages stop showing the data.

The guide to every page is `docs_src/guides/analytics.md` (§5 and §7). If something doesn't open, tell Jim the
command you ran and the message it printed.
