# Garden research: task list (draft v2, for Jim to edit)

**Purpose.** This is the task set for every method in report 07 §5.3, and it is the RQ0 deliverable, which Jim owns.
v1 was audited against the code and against report 07. v2 answers both audits (see "Audit record" at the end).

**Fixtures.** All tasks use synthetic fixtures, served by a results server whose registry holds the six folders
below. The labels are the ones the review server used on 31 October; the harness's own registry (`e2e.mjs`) uses
`examples` and `sweep`. To build the same registry:

```bash
export BASEAGENT_RESULTS_REGISTRY=/path/to/review-roots.json
for x in "results-root examples" "results-versions versions-chain" "results-exp1 exp1-synthetic-import" \
         "schelling-sweep schelling-sweep" "cda-market market" "augmented-synthetic llm-accounting"; do
  set -- $x; python -m baseagent.analytics.results roots add analytics/fixtures/$1 --label $2
done
python -m baseagent.analytics.results serve
```


| Folder | What it holds |
|---|---|
| `schelling-sweep` | 4 settings × 4 seeds |
| `versions-chain` | `baseline`, `baseline-rerun`, `baseline-revision` |
| `llm-accounting` | 2 arms, pilot and main phases, LLM calls |
| `examples`, `market`, `exp1-synthetic-import` | other examples |

The `schelling-sweep` settings are threshold 0.3, 0.5 and 0.7 at density 0.8, and threshold 0.5 at density 1.5. Runs
r09–r12 (threshold 0.7) are censored. Runs r13–r16 (density 1.5) failed and have no trace. No Experiment 1 data is
used.

## Rules each task follows

1. **No label words.** A task never uses the words of a page, tab, button or control, so the tests measure whether
   labels lead people to targets, not word-matching. Concrete parameter values ("threshold 0.5") replace "setting" and
   "family": "setting" also names the settings controls (07 S5), and "family" is the label under test.
2. **One correct destination** for every task used in the tree test or the first-click test.
3. **Navigation and settings are separate.** Changing a chart's settings, or reading a chart, is a session task, not
   a tree-test task (07 G8, RQ5).
4. **Every choice counts.** That includes the folder and a lens, as 07 §2.1 defines depth. The "choices" columns count
   from the hub, with several folders registered. Proposed routes have no folder step, because the proposed shelf
   lists experiments grouped by folder in one list (07 S1).
5. **Routes are checked against the code.** Today's route names the real labels.

## A. Navigation tasks

TT = tree test, FC = first-click test, S = task session.

| # | Task (as given to the participant) | Fixture | Today's route (choices from the hub) | Proposed route, 07 S1 (choices) | Destination | Methods | Tests |
|---|---|---|---|---|---|---|---|
| N1 | Your latest experiment has finished. Are any results missing, and why? | `schelling-sweep` | Results → folder → experiment → "Run accounting" tab (4) | Results → experiment → lens: Run accounting (3) | Run accounting (reasons by phase) | TT, S | RQ1 |
| N2 | For the runs with threshold 0.5 and density 0.8, how much does the outcome differ between repeats? | `schelling-sweep` | Results → folder → experiment → family name in the families table (4) | Results → experiment → that family's tile (3) | One family (trajectories and band) | TT, FC, S | RQ1, RQ2 |
| N3 | Some runs of this experiment were cut off before their end. Open one of them. | `schelling-sweep` | Results → folder → experiment → a censored row in the runs table (4) | Results → experiment → marked tile → a run (4) | Any of r09–r12 | TT, FC, S | RQ2, G5 |
| N4 | Watch run r03 unfold, one moment at a time. | `schelling-sweep` | Results → folder → experiment → r03 → "replay its trace" (5) | Results → experiment → tile → r03 → lens: Replay (5) | Trace replay of r03 | TT, S | RQ1 |
| N5 | Watch how all the repeats with threshold 0.3 behave as time passes, all at once. | `schelling-sweep` | Results → folder → experiment → "Replay seeds" beside the family, or the bar's tab (4) | Results → experiment → tile → lens: Replay its seeds (4) | Replay seeds, threshold 0.3 | TT, FC, S | RQ1 |
| N6 | How far is each group of runs from the threshold 0.3 runs, and how sure can you be? | `schelling-sweep` | Results → folder → experiment → "Compare its families" tab → "Reference family" (5) | Results → experiment → lens: Compare → reference (4) | Compare families, reference threshold 0.3 | TT, S | RQ1 |
| N7 | Has the baseline experiment been done more than once, and did its code differ between the times? | `versions-chain` | Versions → folder (2) | Results → Versions (2) | Versions, baseline chain | TT, S | RQ1 |
| N8 | A colleague emailed you a results summary they wrote on their own computer. What does it conclude? | `example.analysis.json` | "Analysis file" → choose the file (1 + file) | "Open a file" → Analysis file (2 + file) | Analysis file | TT, S | RQ1 (proposal deeper) |
| N9 | A colleague mentions run r11. Open it. | `schelling-sweep` | Results → folder → experiment → r11 in the runs table (4) | Results → experiment → which tile? → r11 (4, if r11's group is known) | Run r11 | TT, FC, S | RQ1 (proposal may be worse) |
| N10 | How many requests did the arm llm-b runs send to the language model, and how many failed? | `llm-accounting` | Results → folder → experiment → "Run accounting" tab → LLM calls (per setting) (4) | Results → experiment → lens: Run accounting (3) | Run accounting, LLM calls for llm-b | TT, S | RQ1 |
| N11 | You are looking at run r03. Now find which group of runs had the most runs cut off. | `schelling-sweep` (start on r03) | Breadcrumb → experiment, or the bar's "Run accounting" tab (1–2) | Miniature map: the marked tile (1) | Threshold 0.7 | S | RQ3, G1 |
| N12 | Watch a model run saved as a file on your computer. | `trace.json` from disk | "Trace replay" → choose the file (1 + file) | "Open a file" → Trace replay (2 + file) | Trace replay | S | RQ1 (proposal deeper) |
| N13 | Show the same baseline runs from both times the experiment was done, next to each other. | `versions-chain` `baseline`, `baseline-rerun` | Results → folder → experiment A → tick "compare" → back → experiment B → tick → "Compare these 2 families" (7) | Results → Compare across experiments → choose both families (3 + choices; decided 31 October) | Compare families, two experiments | S | RQ1 |
| N14 | Which group of runs is still changing at the end of its runs? | **Fixture needed** (a family with a late trend) | — | Experiment map (tile with sparkline) | — | FC | RQ2 (sparkline) |

## B. Settings and reading tasks (sessions only)

| # | Task | Fixture | Today's route | Tests |
|---|---|---|---|---|
| S1 | For the threshold 0.5, density 0.8 runs, leave out the first 20 ticks of every run before summarising them. | `schelling-sweep` | One family → "Warm-up ends at" | RQ5, G8 |
| S2 | Use only the runs from the main part of the study, not the pilot. | `llm-accounting` | One family, Compare families or Run accounting → "Phase" (shown only when runs span phases) | RQ5 |
| S3 | On this chart, what exactly is shown: which statistic, which band, from which moment? | One family, `schelling-sweep` | (reading the page) | RQ5 |
| S4 | Get a spreadsheet of every run with its status. | `schelling-sweep` | Run accounting → All runs → "Table: runs (for download)" → "Download CSV" | RQ1 |

## C. First use and retention (sessions)

| # | Task | When | Tests |
|---|---|---|---|
| F1 | "This is your first visit. What does this experiment compare?" Then: "How many runs share exactly these settings?" | Fresh browser, from the hub (Garden 1-1 once built) | RQ4, G6, G7 |
| F2 | Which runs of this experiment can you watch one moment at a time? | `schelling-sweep`; answer: r01–r12, not r13–r16 | G5 |
| W1 | Get back to the experiment you were examining last week. | A week later | RQ6, S1 |
| W2 | N1–N10 again, aimed at different targets (other runs, groups and folders) | A week later | RQ6 |

## Which tasks go to which method

- **Tree test (10):** N1–N10.
- **First-click test, on the experiment screen:** N2, N3, N5, N9, and N14 once its fixture exists.
- **Sessions:** everything. N13 waits until it is placed.
- **Round 2 (Kevin and John):** they reword the tasks first. Jim wrote both the tasks and the labels, so label words
  may still leak in round 1 (07 §5.2).

## Decisions (Jim, 31 October 2026)
1. **N13 lives on the shelf.** A comparison across experiments is a shelf-level item, "Compare across experiments",
   beside Versions (07 S1). N13's proposed route is Results → Compare across experiments → choose families.
2. **The tree test uses N1–N10** as they stand. The other tasks stay in the sessions.
3. **N14 gets a fixture:** a small synthetic sweep in `make_fixtures.py` whose families differ by trend rather than
   final value. It is hashed into `fixtures/index.json`.

## Audit record (v1 → v2, 31 October 2026)

**Code accuracy (9 findings), all accepted:**
- Fixtures are named. T1 and T4 use `schelling-sweep`, which is served by the review registry.
- Shorter routes added: the experiment bar's "Compare its families" and "Replay seeds" tabs. The real button label
  "Compare these N families" replaces "Compare families".
- The trace condition is stated: only r01–r12 have a trace.
- T8 (now N13) names the `versions-chain` pair.
- The download path is given in full.
- The "Phase" control appears only when runs span phases, so S2 uses `llm-accounting`.
- LLM calls are summed per setting, not per run, so N10 asks per arm.
- Label words were removed from T8, T9 and T10.

**Research (10 findings), all accepted:**
- Label words were removed from every task (rule 1), and "setting" was replaced by parameter values.
- Each tree-test task now has one destination. T3 was dropped as a navigation task, because it had two answers and
  zero choices in the proposal; the reading of tiles moves to N14 and FC.
- T15 was split, and the per-run half was dropped, because the app has no per-run LLM view.
- Settings tasks moved to part B.
- Depth now counts the lens (rule 4). N4 is five choices both today and in the proposal, so 07 §8's budget is stated
  for places, plus one for a lens.
- T4's double-counted route was fixed.
- T8 is unplaced (open question 1).
- New coverage:
  - return to the whole (N11, RQ3);
  - first use (F1, RQ4);
  - depth visible (F2, G5);
  - a trend task (N14, RQ2);
  - retention (W1, W2, RQ6).
- New tasks where the proposal may be worse: N8, N9 and N12.
- T12 merged into S4.
- The method split was added.
- Round 2 rewording was added.

**Consistency check (v2, 6 findings), all accepted:** the registry used is now given, with commands to rebuild it;
the proposed routes' missing folder step is explained (rule 4). The other four findings were in report 07 and the
analytics README: the depth wording and §8's route, "and a lens" in §2.1, and the test counts.
