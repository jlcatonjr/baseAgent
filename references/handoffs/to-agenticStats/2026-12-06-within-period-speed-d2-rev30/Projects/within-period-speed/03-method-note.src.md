# Measuring the speed of within-period convergence: the method note (D2)

Draft of 29 November 2026 (revision 29 of 6 December 2026), prepared in baseAgent for agenticStats. It is milestone D2 of the research
plan (`01-research-plan.md`, revision 50): it chooses the statistics, settles the questions the plan deferred to it,
and states the conventions every application reports. It states no Experiment 1 outcome. "Plan §" refers to
the research plan; a bare "§" refers to this note.

**Status of the choices.** Every choice here is *proposed*, and nothing here asserts approval by anyone who has not
given it.
- The answers to plan §7, questions 1 to 3 (given in §2 and §3.4), and the decision in §3.5 are James Caton's proposal of 29 November
  2026, recorded in baseAgent's plan `tmp/by-week/2026-W48/within-period-speed-d2.plan.md`. That file lies in baseAgent's
  `tmp/`, which git ignores, so it is not committed and will not be; the committed record of the proposal is baseAgent's
  daily summary `workSummaries/daily/2026-11-29.md` (on baseAgent's `dev/main`, merge commit `4c3fcb4f` of PR #558). The proposal, in summary: thresholds of 50%, 80%,
  90% and 95%; $\beta = \gamma = 0.05$; $A$ and $D$ over all $T$ turns; markets where losses are possible reported and
  flagged; the decision-opportunity clock not built. Caton is one of the plan's three authors.
- The other choices (the hazard's binning and treatment of stopping turns in §3.1, the alternatives not adopted in
  §3.2, the bootstrap defaults, the minimum run count for a bootstrap interval and the rule for $P'$ in §2) are this draft's, made on the grounds given, for the authors to accept or
  change. The rules labelled "adopted from D3" were agenticStats' practice in building D3; making them rules for
  every application was baseAgent's choice in writing them in here; the rule for truncated runs (§2) was baseAgent's
  proposal, first stated in its D5 plan (`896adbfe`, committed 2026-11-29T23:00:22 local, 2026-11-30T04:00:22Z), and
  made under James Caton's direction to proceed with D5, by baseAgent's record only (his in-session decisions of 29
  November, in baseAgent's `workSummaries/daily/2026-11-29.md`, committed in `4c3fcb4f`). That summary does not mention the truncation rule, so
  that Caton did not choose the rule itself is an inference from that silence, not a record. Both are proposed in the same sense.
- The rules of revision 14 for constant values, exact sets and the betting interval (§1, "Reported intervals"; §5)
  were written by agenticStats (its D2 texts at `22be66b0`, `13a63b9f` and `0a251523`) after its operator's decisions of
  30 November 2026; baseAgent placed them here and owns the wording. They are proposed in the same sense.
- John Schuler and Kevin Vallier, the other two authors, have reviewed none of them, the truncation rule, the rules
  adopted from D3 and the rules of revision 14 included. Any change, including one made after their review or after an application has read data, is a *dated deviation*,
  except a change to the items locked below after an application's first language-model turn-path read, which is not
  allowed: it is recorded with its date, its reason and the outcome knowledge
  held when it was made. This note is where the term is defined; §2 and the analysis plan use it. A *stop event* is
  not a change: it is a pre-specified stop rule firing, and is recorded with its date, the rule, the evidence and the
  outcome knowledge held (proposed). A stop on a language-model setting's configuration evidence, its membership source or the SHA-256 of an evidence
  file that concerns one model ends that model's analysis, and the other models go on; a stop that a range hold becomes (§5, the $L$ row) ends
  that setting and the comparisons it enters, or that model's analysis where its cause lies in a locked item that
  applies to the whole model; a stop raised by a correction that drops a run or changes a run's recorded data, other than re-reading a run's own record from its pinned evidence, ends that model's analysis and reports its pre-change rows, labelled (for a benchmark, it ends that benchmark's settings in every configuration and every comparison they enter, and reports every pre-registered row of those settings and comparisons computed on the pre-change data, labelled with the stop event, in no further comparison; §5,
  the $L$ row); a cohort-mismatch stop (the status note's record of reads) ends that model's analysis; every other stop ends the application's analysis (proposed). After an application's first language-model turn-path read (§5.3), none of the following changes:
  a model's mapping, its subset, the placement rule and its field list, the list of evidence files and their SHA-256,
  the launch-time field, and the confirmation check (proposed). After that read, a stop on a model's configuration evidence,
  membership source or evidence-file SHA-256, and a lowered status, rest only on the evidence files the pushed plan
  names, as locked; anything else found about a model's configuration or membership is reported and not acted on
  (proposed). After that read a model becomes "not analysed" only
  through a stop event. Any other setting-aside of a model, by dated deviation, still reports the model's full
  pre-registered rows, labelled "set aside by dated deviation (<date>)", and is counted in R7 (proposed). A stopped
  model is not resumed. Any later application that uses the same runs cites the stop event and reports it, and may analyse that model's turn paths only under a new plan pushed before any counted read (§5.3) of that model's
  turn-path files or run journals; a read by an earlier application counts, so a plan written after those paths were
  read gets no fresh deadline (proposed).
- **Revision 14 is itself such a change.** It was made on 1 December 2026, after baseAgent's first application (D5)
  had read outcome data. By then baseAgent had read Experiment 1's released run-level records
  (`results/t51/<model>/runs.jsonl`), its review-response package, its period audit, and its manuscript (the manuscript
  read on 30 November 2026, for a report on menu order); and the results of D5's four synthetic coverage runs, which hold no project data.
  It had read no turn-path file. Each new rule states the synthetic coverage run it answers (§5); none gives an
  Experiment 1 outcome as its reason, but the rules were not made blind to those outcomes.
- **agenticStats' outcome knowledge.** agenticStats' own account of the outcome knowledge it held, and when, is in
  agenticStats' audit at `54b37ad` (its audit of the text placed as revision 15 at `977a390`, D2 revision 14), as redacted at `5bed9c5`, in the ledger, under "agenticStats' own outcome knowledge" in that section. In brief:
  it saw the outcomes listed there on 30 November, after text 1 and before texts 2 and 3. Its position in
  "agenticStats' position for R2", in its audit of revision 17 (`d1229a9`, D2 revision 16), adds that agenticStats'
  session (self-reported) read no Experiment 1 run-record file and saw those outcomes through baseAgent's messages and baseAgent's menu-order report.
- **Revision 15** (1 December 2026) is also a dated deviation. baseAgent made it with the outcome knowledge listed
  above for revision 14; its new figures (§5.3, "Betting for all") come from D5's synthetic coverage notes, not
  from Experiment 1 outcomes.
- **The betting key format** (§5.3), as fixed on 1 December 2026 (D2 revisions 15 to 17; §7, item 8), was fixed after Experiment 1's
  run-level records had been read. By baseAgent's record only, baseAgent computed no betting interval and no seed on
  any Experiment 1 record before the format was fixed: D5's coverage runs
  are synthetic, rule traders only. agenticStats' own position is recorded in
  "agenticStats' position for R2", in agenticStats' audit of revision 17 (D2 revision 16; the ledger's section of that
  name, at agenticStats `d1229a9`): agenticStats' session (self-reported) read no Experiment 1 run-record file, saw the outcomes listed above through baseAgent's messages and
  baseAgent's menu-order report, and computed betting intervals and seeds only on synthetic data, none on any
  Experiment 1 record. Averaging the capital over a
  fixed set of permutations, which would remove the key choice, stays a future option for the authors.
- **Revision 16** (1 December 2026) is also a dated deviation, made with the same outcome knowledge as revision 15.
  Its reason: agenticStats' notes R1 to R10 on D2 revision 15 (ledger, raised in "agenticStats audit of revision 16",
  answered in "baseAgent's revision 17 (2026-12-01)").
- **Revision 17** (1 December 2026) is also a dated deviation, made with the same outcome knowledge. Its reason:
  agenticStats' notes S1 to S8 on D2 revision 16 (ledger, raised in "agenticStats audit of revision 17", answered in
  "baseAgent's revision 18 (2026-12-01)").
- **Revision 18** (1 December 2026) is also a dated deviation, made with the same outcome knowledge. Its reason:
  agenticStats' notes J1 to J6 on D2 revision 17 (ledger, raised in "agenticStats audit of revision 18", answered in
  "baseAgent's revision 19 (2026-12-01)"). Its rules on
  benchmark settings across configurations (§1, §5.3) came from baseAgent's own audit of that handoff (its pass 2),
  made after Experiment 1's outcomes had been read.
- **Revision 19** (1 December 2026) is also a dated deviation, made with the same outcome knowledge. Its reason:
  agenticStats' notes L1 to L12 on D2 revision 18 (ledger, raised in "agenticStats audit of revision 19", answered in
  "baseAgent's revision 20 (2026-12-01)"). Its rule on a language-model setting's configuration (§5.3) was written
  with knowledge of how Experiment 1's records are built (no per-run configuration field), which is knowledge of the
  data's form, not of its outcomes. Its stop on runs of any cell and on more than one configuration for a model
  (§5.3), and the report of the false-flag rates in R7 (§1), came from baseAgent's own audit of that handoff (its
  pass 2), made after Experiment 1's outcomes had been read.
- **Revision 20** (2 December 2026) is also a dated deviation, made, by baseAgent's record, with the same outcome
  knowledge. Its reason:
  agenticStats' notes E1 to E10 on D2 revision 19 (ledger, raised in "agenticStats audit of revision 20", answered in
  "baseAgent's revision 21 (2026-12-02)"). Its rule for configuration evidence that is absent or incomplete (§5.3)
  rests on James Caton's choice of 2 December 2026 between the two options that audit offered, to label rather than
  stop; its wording, and its rules on what confirms a cell, on a subset mapping and on unrecognised configurations,
  are baseAgent's, from its own audit of that handoff (its pass 2), as is its rule that the drift-check function's
  agenticStats commit is recorded with the keys (§1). James Caton's outcome knowledge when he made that choice is not
  recorded, and is not excluded: he is one of the study's authors, and by baseAgent's record reports stating
  Experiment 1 outcomes were prepared in his sessions before then (baseAgent's review-response package of 8 November
  2026 and its menu-order report of 30 November 2026). The mapping of each model to its configuration, with its
  restriction of a model to one cohort, was first fixed in baseAgent's D5 plan at `896adbfe` (2026-11-30T04:00:22Z),
  not at `7b4e4ab6`. By baseAgent's record, by then it had read the run-level records and `MODEL_STATE.json` files
  listed in the input manifest of its review-response package (`results/t51/<model>/runs.jsonl`, as released by 8
  November 2026; `41b4ef69`), had made that package, and had read no language-model turn-path file; it read the manuscript on 30
  November, after `896adbfe`; and, by its record (its daily summary of 28 November), it had made the period audit on 28
  November, before `896adbfe`; the audit was first committed in `ee422a0f` (2026-11-30T04:08Z), after `896adbfe`. The
  audit read the code, the configuration, the specification, the controls' per-period records and the released
  run-level records' summary measures. It measured within-period convergence, the class of quantity D5 estimates:
  per-cell within-period price convergence, from the dispersion of prices at the start and at the end of each period,
  and period-1 against later-period splits with their intraclass correlations. Those measures carry some
  within-period order, so the deadline on turn-path reads protects less than its wording might suggest: the
  direction of within-period price convergence had been seen in summary form. Revision 22's "not recorded" for the
  period audit was wrong, and revision 22 corrects it. That the mapping was
  pushed before any language-model turn-path file was read shows only that; it is not evidence that the mapping was made without
  knowledge of the run-level outcomes.
- **Revision 21** (2 December 2026) is also a dated deviation, made, by baseAgent's record, with the same outcome
  knowledge. Its reason: agenticStats' notes G1 to G14 on D2 revision 20 (ledger, raised in "agenticStats audit of
  revision 21", answered in "baseAgent's revision 22 (2026-12-02)"). Its changes are baseAgent's wording of the fixes
  that audit asked for, except four rules from baseAgent's own audit of that handoff (its pass 2), made after
  Experiment 1's outcomes had been read: the placement rule reads no field the configuration evidence reads, and runs
  left out are still examined and reported; the deadline is the first of any of the application's language-model
  turn-path files, not each model's own; a stop condition met after the keys commit stops the analysis; and the
  evidence files' SHA-256 and the launch-time field are fixed in the pushed plan before that read. Its rule that the
  stop governs where evidence both weakens a cell's confirmation and meets a stop condition also came from that
  pass 2, from its re-check.
- **Revision 22** (3 December 2026) is also a dated deviation, made, by baseAgent's record, with the same outcome
  knowledge. Its reason: agenticStats' notes H1 to H19 on D2 revision 21 (ledger, raised in "agenticStats audit of
  revision 22", answered in "baseAgent's revision 23 (2026-12-03)"). That audit records James Caton's decisions of 2
  December 2026 in agenticStats' session: the later-commit route for a subset rule is accepted with safeguards (§5.3: a stated field list, which in that session held the run identifier and the launch time; the all-runs rows;
  the rejected rules listed), the deadline over all of an application's
  language-model turn-path files is accepted, and revision 20's sentence on his outcome knowledge stands. In baseAgent's
  session on 2 December, by its interactive record (the ledger's section "baseAgent's revision 23", baseAgent
  `381aed65`), he chose that a membership field the runner writes at a run's start may be on the field list,
  and that partial recording of membership leaves none of the model's runs analysed; and, on findings of baseAgent's
  own audit of this revision (its pass 2), that after the first read a model leaves the analysis only through a stop
  event, and that the membership field stays allowed with its code cited and a default counted as not recorded. In
  agenticStats' session on 3 December 2026 he confirmed these decisions as recorded, A3's two conditions included
  (ledger, "agenticStats audit of revision 23"). His
  outcome knowledge when he
  made these choices is not recorded, and is not excluded, as for revision 20. Its other wording is baseAgent's.
- **Revision 23** (3 December 2026) is also a dated deviation, made, by baseAgent's record, with the same outcome
  knowledge, and with the knowledge of the journal reads of 7 and 8 November recorded below. Its reason: agenticStats' notes I1
  to I15 on D2 revision 22 (ledger, raised in "agenticStats audit of revision 23", answered in "baseAgent's revision 24
  (2026-12-03)"). James Caton chose, in baseAgent's session on 3 December 2026 (by its interactive record: the ledger's section "baseAgent's revision 24", baseAgent `c879d4f0`, and
  baseAgent's daily summary of 3 December, `16703803`), how the record of reads below treats the journal read of 7 November (baseAgent found the 8 November read
  afterwards and treated it alike; he confirmed that in agenticStats' session on 3 December 2026) and the other authors' reads, and that a run of the writer that reports only its checks
  is not a counted read (§5.3). His outcome knowledge when he chose is not recorded, and
  is not excluded, as for revision 20. Its other wording is baseAgent's.
- **Revision 24** (3 December 2026) is also a dated deviation, made, by baseAgent's record, with the same outcome
  knowledge. Its reason: agenticStats' notes K1 to K13 on D2 revision 23 (ledger, raised in "agenticStats audit of
  revision 24", answered in "baseAgent's revision 25 (2026-12-03)"). James Caton chose, in baseAgent's session on 3 December 2026 (by its interactive record: the
  ledger's section "baseAgent's revision 25", baseAgent `425f2c62`, and the daily summary, `1a5a2589`), that a setting with a range hold has R1 and R2 reported over its in-range runs, fixed when the
  hold is raised and labelled "range hold", whatever the hold's end state; that reports written from the November
  journal reads are outcome knowledge, not counted reads; and that the only data correction allowed is re-reading a run's own record from
  its pinned evidence, a stop from any other change to a run's data ending that model's analysis. His outcome
  knowledge when he chose is not recorded, and is not excluded, as for revision 20. Its other wording is baseAgent's.
- **Revision 25** (3 December 2026) is also a dated deviation, made, by baseAgent's record, with the same outcome
  knowledge. Its reason: agenticStats' notes L1 to L14 on D2 revision 24 (ledger, raised in "agenticStats audit of
  revision 25", answered in "baseAgent's revision 26 (2026-12-03)"). James Caton chose, in agenticStats' session on 3
  December 2026, that a data-change stop reports the model's pre-registered rows from before the change, labelled
  (L2); and in baseAgent's session that day, that a new analysis written on or after 3 December from data a journal
  read extracted counts as a read, that a writer run with no committed console log counts as a failed run, and that a data-change stop on a benchmark ends that
  benchmark's settings in every configuration and the comparisons they enter; and, on baseAgent's pass 2 (B3), that
  the folder-based cohort of Kevin Vallier's run is adopted by dated deviation, which weakens one safeguard: for the
  two models concerned the all-runs rows are not producible, so the choice of cohort is guarded instead by the
  reference list of run identifiers and the start-record cohort check (the status note's record of reads),
  which guard membership, not the choice of cohort. His
  outcome knowledge when he chose is not recorded, and is not excluded, as for revision 20. Its other wording is
  baseAgent's.
- **Revision 26** (3 December 2026) is also a dated deviation, made, by baseAgent's record, with the same outcome
  knowledge. Its reason: agenticStats' notes M1 to M17 on D2 revision 25 (ledger, raised in "agenticStats audit of
  revision 26", answered in "baseAgent's revision 27 (2026-12-03)"). James Caton chose, in agenticStats' session on 3
  December 2026, the safeguards on the folder-based cohort (M3) and that a benchmark data-change stop reports its
  comparisons' pre-change rows (M5); and in baseAgent's session that day, that an error traced to a turn-path file is
  corrected only by a new dated run of the pinned writer (M10), and, on baseAgent's pass 2 of revision 27 (its
  B2-27 and B3-27), that the deterministic writer's re-run may only replace a damaged copy and must reproduce the
  committed SHA-256, and that a re-run for a folder-cohort model must pass its checks again; §5.3 names that re-run
  as an exception; run counts are stated per folder (M12) and "AI-assistant session" is used (M16). His outcome
  knowledge when he chose is not recorded, and is not excluded, as for revision 20. Its other wording is baseAgent's.
- **Revision 27** (4 December 2026) is also a dated deviation, made, by baseAgent's record, with the same outcome
  knowledge. Its reason: agenticStats' notes O1 to O16 on D2 revision 26 (ledger, raised in "agenticStats audit of
  revision 27", answered in "baseAgent's revision 28 (2026-12-04)"), and the committed record of Kevin Vallier's run
  (the status note's record of reads). James Caton confirmed in agenticStats' session on 4 December that the
  reference list is pushed before any folder is opened (O5). His outcome knowledge is not recorded, and is not
  excluded, as for revision 20. Its other wording is baseAgent's.
- **The record of counted reads, as of 3 December 2026** (proposed; agenticStats' I4). No counted read (§5.3) is recorded in the sources examined, and
  until Kevin Vallier's run of 3 December (below) no language-model turn-path file was recorded as written in them: the writer's code; on James Caton's
  machine, the writer's outputs, the shell history and the logs of the operator's scripts; the committed analyses
  that name the journals; and the commit history. Commands run inside agent sessions are not in the shell history;
  those sessions' committed records were examined instead. This does not show that no read happened elsewhere: Kevin
  Vallier holds the journals and the writer's package, and is asked about any other run and its date (below). The evidence, read
  from code, commit metadata and file names only:
  - before 3 December no language-model turn-path file is recorded as written. baseAgent's writer (`experiments/harness/exp1_turn_paths.py`)
    writes a language-model setting's paths only from its run journals, which are in no repository. On James Caton's
    machine its only outputs are the four benchmark control-path files of 29 November, which are not language-model
    turn-path files; neither that machine's shell history nor the operator's logs show a run of its language-model
    mode. The package asking Kevin Vallier, who holds the journals, to run it was sent, and he ran it on 3
    December (below);
  - so no report derived from such a file is recorded. The analytics application's synthetic fixture shaped like a
    language-model setting's paths (`analytics/fixtures/exp1-shapes/t51/`) is written from synthetic data by
    `analytics/fixtures_gen/exp1_shapes.py`, not by the writer, and is not a language-model turn-path file;
  - two earlier reads of the material such files are written from are recorded, both by the operator's scripts in
    James Caton's sessions, from archives he supplied. On 7 November 2026
    `Statistics/decision-level-2026-11-07/analyze_journal_decisions.py` (baseAgent `b36d36e5`) streamed 4,048 run
    journals of Experiment 1's language-model arm; its committed outputs are run-level and role-level aggregates of
    the decisions (claim gaps, take rates, unusable-reply rates). On 8 November 2026 the review-response package's
    `role_diagnostics.py` and `index_sensitivity.py` (`Statistics/review-response-2026-11-08/`, baseAgent `41b4ef69`)
    streamed the same arm's journals; their committed outputs are role-level counts (trades, losses, quotes, the first
    and last menu choices) and possibly ambiguous replies, by run (the first and last choices are of the first and the last option of a
    menu, not of a time). Neither has a turn index or a timing quantity among its committed outputs; what was seen
    while the scripts ran is not recorded. No definition of a counted read was in force in November: this note was first
    drafted on 29 November, its deadline on turn-path reads dates from revision 20 (2 December), and the
    term "counted read" from revision 22 (3 December). Under revision 23's
    definition both reads would count. They fall outside it only because its start, 3 December 2026, was chosen by
    James Caton with both reads known. Both are recorded here as outcome knowledge, as the period audit is, and they
    are the only journal reads before that start that are recorded;
  - the released run records carry, from the runner's own computation over each run's event stream at run time,
    per-run within-period summaries: the mean number of turns used per period, the share of periods that ended by each
    stop cause, and within-period price convergence (`run_measures` in `experiment1/sim/ac_sim02.py`). baseAgent has
    read those records since 8 November. These summaries, and the journal reads above, carry some within-period
    order, so, as for the period audit, the deadline protects less than its wording might suggest;
  - reads by John Schuler or Kevin Vallier outside baseAgent's record are not excluded by this evidence. Each is asked,
    at their review, whether and when they read a language-model run journal, a turn-path file or any report derived from one, or a report written from a journal read made on or after 3 December; and whether they read the November reports. Kevin Vallier is also asked for a dated written statement covering every run of the writer and every attempt, any
    before 3 December included, and every opening of the files by any means, with the files' timestamps; the record is
    self-reported; and each whether they read a journal on 3 December before revision 23 was pushed. Until both have answered, every item this note or the plan fixes before the first read
    is labelled "fixed after the operator's journal reads of 7 and 8 November, before the first recorded counted read" (the other outcome knowledge
    held before that start is in this note). If both answer "none", each in an
    unqualified, dated, written reply, the label becomes "fixed after the operator's journal reads of 7 and 8 November, before the first counted read". Any other
    answer (for example "don't know", "not that I recall" or "only the summaries"), or no answer, leaves that label, and the other authors' reads
    not excluded, for good. If either reports a read that counts (§5.3), every item fixed after it is relabelled as
    fixed after that read; a journal read reported from before 3 December is outcome knowledge, recorded like those
    above, and relabels nothing (James Caton, 3 December 2026, in baseAgent's session).
    - Kevin Vallier's run of the writer (James Caton's record of Kevin Vallier's report, 3 December 2026, evening):
    by his report (self-reported; run record committed, below), the package whose SHA-256 matches the letter was run
    once for each of five language-model folders, in each model's run checkout and configuration; every check passed
    and five files were written; the run count of each model folder matches the published count for that folder. The
    AI-assistant session opened no written files and saw only the console log, according to that statement; this does
    not establish that no other session or person opened the files.
    For two models it read only the top folder of the model's results, so their files hold one cohort's runs. James
    Caton chose (3 December 2026, baseAgent's session) to adopt that folder-based placement by dated deviation in
    D5-PLAN, which lists it as the rule used and the rules rejected; D5-PLAN pushes, before any model's journals or written turn-path files are opened (the released run records,
    already read, excepted), a reference list of
    each of the two models' run identifiers in its cohort, with its commit and SHA-256, built by baseAgent with a
    script that prints only each run's identifier and its start-record `cohort` field, from the released run records
    already read since 8 November; D5 checks, before the first read and against the released run records
    (metadata only), that the top folder's runs equal that list, checks at analysis time that each file's run
    identifiers equal it, and checks
    that each run's start record carries that cohort, and a model failing either check stops (a cohort-mismatch stop,
    ending that model's analysis). `896adbfe` fixed only that each model is limited to one cohort, not which one. The
    "not producible" exception applies only to these two models and to Kevin Vallier's run of 3 December, or to a re-run replacing a damaged copy that passes both checks (§5, the $L$ row); if the assessment
    is overturned, the run is a counted read dated 3 December, this adoption is void and the two analyses stop (folder-cohort voiding rule: James Caton, agenticStats'
    session, 3 December 2026); the two models' rows over all their runs are recorded as "not producible" and counted in
    R7. Its console log, its wrapper (which calls the pinned script
      unmodified), Kevin Vallier's dated written statement (self-reported) and the five files' SHA-256 were committed
      on 4 December, before the first read (baseAgent `ef40a188`, PR #613,
      `kevin-t51-turn-paths-2026-12-01/run-record-2026-12-03/`). The log holds only the wrapper's step headers; per model, the driver identity, "checks passed" with the output path, "CHECK_ONLY: stopping before reading the journals", the writer's `{"written", "runs", "kind"}` line, the file's SHA-256 and the package's reminder to keep the file out of every repository; and a closing list repeating the five hashes: no statistic and no
      value of any run. On that record, the run is the writing of the files, not a counted read: baseAgent's
      assessment of 4 December, adopted by James Caton that day in baseAgent's session, pending review. agenticStats'
      concurrence on the committed record is explicitly based on self-report. Kevin Vallier's 4 December acceptance was
      relayed by James Caton in `agenticStats`' session (not independently authenticated). On 6 December 2026 Kevin Vallier
      sent a dated written reply (self-reported; sent via his Claude with his stated review and approval) stating in his
      own words that he accepts the 3 December run assessment (writing the files, not a counted read), that he has not
      read any language-model run journal, turn-path file, or report derived from one, and attaching a redacted copy
      (`.md` and `.jsonl`) of the 3 December 00:27 to 4 December 09:09 CET session transcript (other email addresses, file
      paths, and one unrelated line masked; later unrelated part and raw copy of the 3 December email draft holding
      encoded files left out, with Kevin stating the model never saw or opened it; not yet committed to baseAgent). If the
      assessment is overturned, the run is a counted read dated 3 December, the folder-cohort adoption is void and the two
      analyses stop. Any author or agenticStats may challenge the assessment before the first counted read; under
      James Caton's 6 December 2026 ruling, the assessment stands only if all three authors (James Caton, Kevin Vallier,
      John Schuler) and agenticStats concur in writing before the first counted read, otherwise it is overturned. Kevin
      Vallier's 6 December 2026 counter-proposal (that the three authors decide together in writing and the assessment
      stands if they cannot agree) is noted for the record; James Caton's fail-closed 6 December ruling governs. John
      Schuler's review remains open. Request the unredacted session record or commit the received redacted copy if needed;
      no unredacted copy is held in baseAgent yet.
      Three facts weigh against the assessment and are recorded:
      - the run was typed in the shell of an AI-assistant desktop app, whose session saw the log, and the package's
        guard against agent sessions did not detect that shell; a fix for the package's next version is open;
      - the wrapper's last step asked for the hash lines to be pasted into that session;
      - the wrapper's inputs (checkouts, model folders, configurations) were chosen by Kevin Vallier's assistant from
        the released `results/t51/README.md`, a released file already read, which is outcome knowledge, not a counted read (James Caton, 4 December 2026).
      The 4 December start was chosen with the 3 December run known, and it exempts that run; that is a choice, not a finding.
  agenticStats' own position is its own (analysis plan, item 4).

## 1. What is reported

Every application reports the following set, for each setting on its own. A setting is one trader type, or in the
motivating study one language model or one benchmark, in one market design; a benchmark's setting is also tied to one configuration
(§5.3). Settings are never pooled (plan §4).

| # | Statistic | Unit of the reported value | Interval |
|---|---|---|---|
| R1 | Time-weighted efficiency $A$ | the mean over runs of each run's mean $A_p$ | reported: the betting interval (§5, "Betting interval"); beside it, descriptive: the run-clustered bootstrap interval, or the exact interval at an exact set (§5); and the bounded-mean bound (ast:0009) on the rescaled range |
| R2 | Delay loss $D$ | as R1 | as R1 |
| R3 | Turns to threshold of final gains, $\tau_q$ | its distribution over periods: median, quartiles, empirical distribution function | none: the empirical distribution is reported without intervals |
| R4 | Turns to threshold of maximum gains, $\kappa_q$ | its distribution over periods, with "never" as its own outcome, and the attainable share $E^{*}$ (§2) | none, as R3 |
| R5 | The mean level path $\bar E(t)$ | the mean over runs, at each turn, for each value of $P$ (§2) | reported: the betting band and pointwise betting intervals (§5, "Betting interval"); beside them, descriptive: the sup-t band (plan §3.5) [@montielolea2019] (read in its working-paper version; D1b §3.2), with exact turns given the exact interval, and its pointwise intervals, labelled pointwise; each band and its pointwise intervals are reported together or not at all (§5) |
| R6 | The trade-arrival hazard by turn bin, buyers and sellers separately | events divided by traders at risk in each bin (§3.1) | run-clustered bootstrap; GEE sandwich standard errors as a check |
| R7 | Counts that qualify the others | periods with $F_p \le 0$; non-monotone paths; structural zeros by turn; stopping turns left out of R6; resamples in which a bin had no trader at risk; resamples left out of the GEE check because a bin's hazard was 0 or 1; bins whose GEE check was skipped for too few such resamples, and bins whose GEE check was skipped because their full-sample hazard is 0 or 1 (§3.1); intervals and bands not reported because too few resamples were usable (§5); settings, and comparisons, whose every turn is constant, and whether every turn is exact (§5); constant turns, by turn and in a comparison by setting; nearly constant turns (at most two runs differing), by turn, with the number of deviant runs; exact sets (fewer than 10 runs off the median), by turn and in a comparison by setting; the bounds and the level split used (§5); empty betting intervals, by statistic and turn; uninformative betting intervals (one run); the betting order's seed and keys, both D2's key and the library's `.key` (§5); $P'$ beside each prefix comparison (§2); bootstrap intervals not shown because a setting has fewer than 10 runs at the $P$ concerned (§2, "Few runs"); runs left out of a comparison because their $P$ is not shared, and comparisons with no shared $P$ (§2); settings whose R5 is reported for more than one value of $P$, with the runs at each (§2); runs analysed at a realised $P$ below the designed one; executed runs that were not published, or "not established", with the records examined (§2); runs alone at their $P$, which give $n = 1$ and so an uninformative betting interval and, as the descriptive interval, the exact interval (§2); comparisons not made because a benchmark has no records under the language-model setting's configuration (§5.3); language-model settings, by cell, labelled "configuration unconfirmed", and the comparisons they enter, runs left out because the named source does not place them in the subset a model is mapped for, by run identifier in the keys commit, with the configuration the evidence shows for each (or "not shown"); models none of whose runs is analysed because that source does not record membership, or records it for some runs and not others (§5.3); each model limited to a subset, with its R1 and R2 rows over all its runs, labelled "configuration mixed or unconfirmed", and whether the subset and the configuration evidence coincide run by run (§5.3); models set aside by dated deviation after the first language-model turn-path read, with their full rows; stop events, by model or setting (§5.3, §5 and the status note); every correction, benchmark corrections included, with its trigger and its date relative to the first read; range holds, by setting, with the values that raised each, the dates it was raised and ended, and how it ended (§5, the $L$ row); drift flags, with the measured false-flag rates beside them, and, where the application's $B$ is not 399, that the rates were measured at $B = 399$ (§1) | none |

R1 to R4 summarize the path; R5 shows it; R6 models how trades arrive. They answer different questions and are read
together, as the plan expected (plan §3). R7 is reported whenever any of R1 to R6 is.

**Reported intervals** (proposed, revision 14). R1, R2, their differences, R5's pointwise intervals and the bands
are reported with the betting confidence interval (§5, "Betting interval"). It is valid for every distribution on
the variable's range whenever each run's conditional mean, given the earlier runs in the betting order, is the
setting's mean, as it is for i.i.d. runs. An application checks its runs for drift across launch order and reports
the check (proposed): the ordinary least-squares slope of the setting's run values on launch index ($1, \ldots, n$),
with a run-level percentile bootstrap interval at level $\beta$ and the same $B$. The launch index is each run's rank
by the launch-time field of the released run records, which the application's pushed plan names before its first language-model turn-path read and which is recorded with the keys (§5.3), ties
ranked by run seed, ascending (proposed); if the plan names no launch-time field, or the named field is missing or
cannot be parsed for any analysed run, the drift check is reported as not run (proposed). A launch time *cannot be
parsed* when the drift-check function's own rule for launch times rejects it: the times must be all finite numbers,
all datetimes, or all ISO 8601 strings read by `datetime.fromisoformat` (a trailing `Z` read as UTC), and either every
time carries a time zone or none does (agenticStats `drift_check.py`, `_times`). The application screens the named field, setting by setting, over each setting's analysed runs before its first
language-model turn-path read: by that rule, and for a repeated (launch time, run seed) pair, compared on the parsed
values: it calls the function's `launch_index` on each setting's analysed runs, catches the `ValueError` it raises on
the first repeated pair or a parse failure, and lists the repeated pairs itself from the parsed values. It runs the screen on the Python
version the function will run on, and pushes that version with the
screen's result (the pairs found, or "none") in its plan.
A setting whose field fails the screen gets "not run" here, and its span route is closed (§5.3); an error the
function raises on a field that passed the screen stops the analysis (proposed). The check's key is the checked statistic's key (the setting's R1 or R2 key) with `|drift` appended, and its bootstrap's seed is derived from that key by the betting rule (§5.3)
(proposed). R5 takes the R1 verdict through $A$ and has no drift key of its own: for a path the check is R1's
check, with R1's drift key and seed, run on each run's $A$, not a third check. The bootstrap resamples whole runs as
(launch index, value) pairs, not residuals, and an interval end equal to zero counts as containing zero (proposed;
adopted from agenticStats' drift-check function). The check is computed by
`agenticstats.inference.drift_check.drift_check`, which is listed among the implementations of agenticStats' entry
ast:0017, whose tests are part of that entry's `unit-tested` evidence (agenticStats `main`, `42e3d9e`; analysis plan,
item 3); the application records the function's agenticStats commit with the keys (proposed). The cases below in
which the check is not run are decided by the application before it calls the function, whatever the function would
accept, and each such decision is recorded in the commit that records the keys (proposed). An error raised by the
function (for example, on a field that passed the screen, a repeated launch time and seed pair, mixed time zones or a
launch time it cannot parse; a $B$ below its minimum; or a value that is not finite) stops the analysis; it is not treated as "not run" (proposed). The
one exception is too few usable resamples, which practically cannot happen at 10 or more runs (a resample whose
launch indices are all equal is unusable): if it happens, the application catches the function's `RuntimeError`, for
that case only, and the check is reported as not run and counted in R7 with the other intervals not reported for that reason (§5) (proposed). If the interval excludes zero, the
betting interval is labelled heuristic for that setting; an interval that contains zero is not evidence of no drift.
Where the check ran and its interval contains zero, the betting rows it covers are labelled "checked for linear
launch-order drift only" (proposed), because the check looks only for linear drift across launch order.
It is run for R1 and R2 only, on the run-level values,
and for paths on each run's level-path mean over turns ($A$); its verdict applies to the setting's betting rows of
that statistic, and to R5 through $A$. Below 10 runs it is not run, and is reported as not run. It is not run for a
benchmark, whose records are re-executions with no launch order. Wherever the check is not run (no
named launch-time field, the field missing or unparsable for an analysed run, fewer than 10 runs, or a benchmark), each betting row it would cover is labelled
"conditional-mean condition unchecked" (proposed). Across many
settings, some drift flags at level $\beta$ will be false by chance; the flags are reported as counts, not
corrected. At few runs the check may flag too often: with no drift and $\beta = 0.05$, the measured false-flag
rates are 0.0875 at 10 runs, 0.09 at 15 and 0.07 at 20 (agenticStats `validation/test_drift_check.py`; 400 seeded
synthetic data sets of $n$ i.i.d. normal values for each run count $n$, one check each, so each rate has a binomial standard error of about 0.013 to 0.014; the excess at 20 runs is within
two standard errors). They are measured for normal data only, not for bounded or nearly constant values, and at
$B = 399$ and $\beta = 0.05$ only, not at other $B$ or $\beta$. An application reports these rates, as measured and at those three run counts
only (none is measured at other counts), beside its flag counts (R7), and where its own $B$ is not 399 (D3's default
is $B = 2000$) it says beside them that they were measured at $B = 399$ (proposed). The run-clustered bootstrap
interval, or the exact interval at exact sets (§5, "Constant values" and "Exact sets"), is shown beside it as
descriptive, at its own stated level. It is never reported in the betting interval's place. Where another bound is
also shown, such as D5's bounded-mean bound, the betting interval leads. R6's hazard intervals are not changed by
this: they stay the run-clustered bootstrap of §3.1, because no betting interval exists for a hazard's logit, and
R6's coverage limitation stays (§2, "Few runs").

**Weights.** R1, R2 and R5 weight a setting's runs equally. R3 and R4 pool a setting's periods, so they weight runs
by their number of periods. R6 pools trader-turns, so it weights runs by their traders at risk. Where every run in a
setting has the same number of periods $P$, as in the motivating design, R3 and R4 also weight runs equally.

**Comparisons.** A comparison of two settings (a model against one benchmark) is reported as the difference of
their run-level means for R1 and R2, and as the two distributions side by side for R3 and R4. The difference's
reported interval is the betting difference interval (§5, "Betting interval"). Its descriptive bootstrap interval resamples runs independently within each setting [@davison1997; @field2007]; by this project's
convention both settings use the same number of resamples $B$, and the $b$-th resample of one is paired with the
$b$-th of the other. The interval treats the two
settings' runs as independent. Where the settings' runs share seeds (the same values, costs or turn orders), the
application says so and states that the interval ignores that pairing; a paired design is left open (§7, item 7). For R5 the comparison is the
difference path $\bar E_a(t) - \bar E_b(t)$, with the betting difference band reported and the sup-t difference band
(§3.3) beside it as descriptive.
No comparison is a test (§4).

## 2. Definitions proposed

- **Turn range.** $A_p$ and $D_p$ average over all $T$ turns, not $T_p$ (question 2). A period that stops early keeps
  its final gains for its remaining turns. Of two periods with
  the same final gains, the one whose path is everywhere at least as high has the larger (or equal) $A_p$ and the
  smaller (or equal) $D_p$, whatever its stopping turn. Reaching the final gains sooner does not by itself imply this:
  a path that rises early and finishes late can have the larger $A_p$. The ordering concerns the whole path, not its
  last trade. Every period shares the range of plan §3.1, and every run-level mean uses one back-transform.
- **Thresholds.** $q \in \{0.5, 0.8, 0.9, 0.95\}$ for both $\tau$ and $\kappa$ (question 1). 90% stays the headline
  threshold; 50% and 80% describe the early part of the path.
- **The attainable share.** $M$ ignores the menus (plan §2), so a share $q$ of $M$ may be out of reach. Let $M^{*}$ be
  the largest total gains of a feasible set (plan §4), a maximum-weight matching on the bipartite graph of feasible
  pairs, and $E^{*} = M^{*}/M \le 1$. Menus are fixed within a period (plan §2) but may change between periods, so $E^{*}$
  is computed for each period. Where a period's $E^{*} < q$, its $\kappa_q$ is "never" by construction: it is flagged
  *unattainable* and is not read as speed or completeness, and R4 reports how many periods are so flagged. (This
  flag is distinct from a structural zero of the risk set, plan §3.4.)
- **Reading "never" at 95%.** Where $E^{*} \ge 0.95$, "never" means only that the level path stayed below 95% of $M$ at every turn
  (with no losses, the same as ending below it). That
  can come from trading left unfinished within $T$, from a pair including an extramarginal trader trading in place of
  an intramarginal pair (plan §2), or from losses. A large share of "never" at 95% therefore says that final
  efficiency rarely reaches 95%, and is read as completeness as much as speed.
- **Error levels.** $\beta = 0.05$ for each one-sided bound and $\gamma = 0.05$ for the band (question 1). A two-sided
  interval at level $\beta$ uses $\beta/2$ on each side, so bootstrap intervals are 95% intervals.
- **Bootstrap intervals.** Two-sided percentile intervals [@davison1997] from resampling runs [@field2007], with the
  number of resamples $B$ and the seed reported. D3's default is $B = 2000$; it is a default, not a sourced threshold,
  and an application may raise it. Each setting's resamples use their own random stream. From revision 14 these
  intervals are descriptive (§1, "Reported intervals").
- **Run-level means.** Each run's value of $A$ and $D$ is the mean of its periods' values; a setting's value is the
  mean over its runs. The bounded-mean bound (ast:0009) needs the run-level means to be i.i.d.; runs with different
  $P$ can have different variances, so the bound is applied only within a set of runs with the same $P$, and the
  application states $P$. A setting whose runs differ in $P$ reports R1 and R2, and the bound, for each value of $P$
  separately; a run alone at its $P$ gives $n = 1$; its values are then constant, so its descriptive interval for R1
  and R2 is the exact interval of §5 ("Constant values"), which at $n = 1$ covers nearly the whole range, its reported
  betting interval is the whole range, marked uninformative (§5, "Betting interval"), and the run is counted (R7). R5
  likewise needs runs of one $P$, so a setting whose analysed runs differ in $P$ reports its own R5 for each value of
  $P$ separately, each labelled with its $P$ and with its own betting key (§5.3), and is counted (R7) (proposed). This replaces revision 13's provisional
  check, which withheld the setting's whole R5 and referred it to the authors once the truncation pattern was seen.
  Every comparison is made at a value of $P$
  that both settings have, one comparison for each such value, whether or not either setting's runs differ in $P$:
  every difference (R1, R2, and R5's difference path and band) and the side-by-side R3 and R4. Where gains change
  from period to period, a run's mean $A$ and $D$ depend on $P$, so a difference between settings at different $P$
  would mix $P$ with the setting. Each of these comparisons is read on its own (§4, item 2 says the same of the bounds); if
  several are read together, the split and $m$ follow §4, item 2, and the resample minimum is then met at the split
  level (§5, "Bootstrap"). Runs at a value of $P$ the other setting lacks
  are left out of the comparison and counted, and a comparison with no shared $P$ is not reported and is counted
  (R7). A shared-$P$ comparison's paths and distributions are those of the runs at that $P$, not the settings' own R3 and R4
  over all their runs, and they are labelled with their $P$.
- **Few runs** (proposed, revision 14). No bootstrap interval is shown for a setting with fewer than
  $D_{\min} = 10$ analysed runs at the $P$ concerned, nor for a comparison in which either setting has fewer; the
  omission is counted (R7). In such a comparison the betting difference interval is reported, no bootstrap interval
  is shown, and the other setting's run values enter only through the betting difference. Below that count every set is exact (§5, "Exact sets"), so the descriptive interval for
  R1 and R2 is the exact interval, and the reported interval is the betting interval, which with 3 and 5 runs is
  0.92 and 0.75 wide (agenticStats' coverage run 9). The bounded-mean bound, valid at any $n$ for i.i.d. values, is
  kept. This narrows the "Exact sets" row, which otherwise states the percentile interval beside the exact one:
  below 10 runs it is not stated. The minimum, 10, matches $D_{\min}$; it has no coverage basis (12 runs still undercover,
  below). It was proposed after baseAgent's D5 run counts (60 to 1,000) were known; none is below 10. It does not make
  the bootstrap valid above it. Run 8 measures 1.000 for the exact interval at 3 and 5 runs, against
  the bootstrap's 0.754 to 0.840 in runs 4 to 7, at the widths stated under "Exact sets". At 12 runs the shortfall
  that agenticStats' K2 found remains: the exact-set rule seldom fires on varying values, and R1
  covers 0.914 to 0.916, R2 0.905 to 0.926 and the band 0.887 (base design). That is one reason the bootstrap is
  descriptive at every run count.
  Below 10 runs the application leaves out `MeanResult.bootstrap_interval` and the paths' `bootstrap_lo` and
  `bootstrap_hi`; in a comparison in which either setting has fewer than 10 runs, it leaves out the whole
  descriptive `.interval`, which mixes bootstrap and exact parts. The minimum stays proposed, for the authors (§7,
  item 8).
  The 10-run minimum does not apply to R6 (proposed). R6 keeps its bootstrap, its GEE check and their R7 counts at
  any $n$: no betting interval exists for a hazard's logit, so R6 has no interval valid for every distribution to
  report in the bootstrap's place, and R6's coverage limitation (§3.2; plan §5, item 3) stays.
- **Truncated runs (recorded 29 November 2026, 23:00:22 local, UTC−5; 04:00:22Z on 30 November).** A run that ended with fewer periods than its design is analysed at
  its realised $P$ and counted (R7). Within a setting it enters R1, R2, the bound and R5 at its own $P$, separately from the runs at the designed $P$
  (above), and R3 and R4 with the periods it has. So in D5 a truncated run, a benchmark's included, gives its setting an
  R5 at its realised $P$ beside the R5 at the designed $P$; it does not withhold the setting's R5, as revision 13's
  check would have. In a full-$P$ comparison it enters only where the other setting has runs at that $P$; it always enters the
  prefix comparison (below). No primary $P$ is named. Where the other setting has only the designed $P$, a truncated run
  is left out of the full-$P$ comparison, which is complete-case at the designed $P$, as R1, R2 and the bound at the
  designed $P$ are within a setting, and enters only the prefix comparison.
  If truncation is linked to how a setting trades, that is a selection risk in both, and a count of truncated runs
  (R7, beside each comparison) shows how much truncation there is, not which way it biases. Two remedies were
  considered: a comparison over the first $P'$ periods of every run, and worst-case bounds
  that set a truncated run's missing periods to the ends of the ranges of $A$ and $D$ (§5, the $L$ row). The bounds
  are as wide as those ranges allow, so they are not reported. Both are fixed here (proposed), so that nothing about
  the remedy is left to be decided after truncation is seen: whenever any run of the settings compared is truncated,
  the prefix comparison at $P'$ is reported, with the full-$P$ comparison among the untruncated runs beside it.
  Neither leads: both are reported, side by side, as descriptions. The
  worst-case bounds are not reported, and reporting them would be a dated deviation (status note). $P'$ is the
  smallest realised $P$ among the runs of the two settings compared, so that every run of both enters the prefix
  comparison. The prefix and full-$P$ comparisons take different betting keys (§5.3). The rule fixes $P'$ but not
  its usefulness: one run truncated at $P = 1$ gives $P' = 1$. Before it
  computes any statistic of any setting, an application establishes, for every setting, which runs are truncated and
  whether any executed run was not published (below). In either comparison, the bounded-mean bound at the designed $P$ holds for the mean among runs
  neither truncated nor unpublished, not for the designed population, and the same holds for the betting interval.
  That target assumes each run was truncated or left unpublished on its own, independently of the other runs. A
  selection that depends on other runs' values, such as replacing the worst run, breaks the i.i.d. condition, and the
  bound then has no stated target. The application establishes from its execution records, named by commit or hash,
  whether any executed run was not published. It counts such runs, or reports "not established" (R7), naming the
  records it examined and why they cannot settle the question, and it lists any run that was replaced, with the
  reason.
  By baseAgent's record (`D5-PLAN.md`:54 at baseAgent `896adbfe`, committed 2026-11-29T23:00:22 local, 2026-11-30T04:00:22Z: "A T51 run that
  ended with fewer periods is analyzed at its realised $P$ and counted (R7)"), the first application stated this rule
  before any of its turn-path files had been read. It was not chosen blind to outcomes: baseAgent's period-structure
  audit of 28 November 2026 had read Experiment 1's released run records, including each run's efficiency (overall,
  first period and later periods), which is outcome knowledge, and those records could already show each run's
  number of periods. A deliberate count, made on 30 November 2026 after the rule was recorded, found that every
  published confirmatory run of D5's five models has $P = 5$ and every cell its planned number of runs, so in D5 the
  rule removes no published run. Whether any executed run was not published is not yet established; D5 establishes
  it before it selects runs. Any later change, including one made after the authors' review or after an application
  has read data, or naming a primary $P$, is a dated deviation (status note) that also says what was known about
  truncation when it was made.

## 3. The questions the plan deferred to D2

### 3.1 The hazard's specification (plan §3.4)

- **Risk set.** The start-of-turn risk set of plan §3.4 is the definition. It keeps every trade inside the risk set,
  which the alternatives do not.
- **Baseline.** A separate intercept for each turn bin [@allison1982; @singer1993], so the hazard's shape over turns
  is not constrained. With intercepts only, the maximum-likelihood hazard of a bin is its events divided by its
  traders at risk, which is defined, on the probability scale, even where it is 0 or 1.
- **Bins.** A bin is a single turn unless that turn, on the full sample of the setting and side, has no event or has
  every trader at risk trade (hazard 0 or 1, where the logit intercept is infinite). Such a turn is merged with the
  next later turn whose hazard lies strictly between 0 and 1; turns after the last such turn are merged with it, and if
  no turn qualifies, all turns form one bin. The
  bins are fixed on the full sample and used unchanged in every bootstrap resample. A resample in which a bin has no
  trader at risk gives no value for that bin; the interval for the bin uses the resamples that do, and their number
  is reported (R7). If fewer than $2/\beta - 1$ resamples remain ($2m/\beta - 1$ at a level split $m$ ways, §5), the bin has no interval (§5, the "Bootstrap"
  row), and that is counted (R7). The bins are a convention to report (§5).
- **Fit.** The logit discrete-time hazard [@allison1982; @cox1972], fitted for each setting and side on its own. A
  single fit with a full setting-by-bin interaction would give the same hazards; separate fits are the simpler way to
  ensure that no setting shares a baseline with another, which a main-effects fit with setting indicators would do.
  The reported quantity is the fitted hazard of each bin.
- **Dependence.** Intervals come from the run-clustered bootstrap. The GEE fit, clustered by run, with an
  independence working correlation [@liang1986] has the same estimating equations as the logit fit, and so the same
  point estimates; only the standard errors differ. That the two fits share their estimating equations follows from
  the GEE's definition with an independence working correlation; the page in liang1986 that states it is UNVERIFIED.
  For each bin, the GEE sandwich standard error of the logit coefficient is reported beside the bootstrap standard
  error of the same coefficient, computed over the resamples in which that bin's hazard lies strictly between 0 and
  1, and only where at least $2/\beta - 1$ such resamples remain ($2m/\beta - 1$ at a split level) (proposed). That minimum is a convention, with no
  reason of its own beyond keeping one threshold across R6's reports (the intervals' minimum, §5); otherwise the
  comparison is skipped for that bin and counted (R7). That bootstrap standard error is conditional on those resamples; a resample in which the hazard is 0 or 1 has an
  infinite coefficient, is left out of this comparison only (the bin's interval on the probability scale keeps it),
  and is counted (R7). With few runs, cluster-robust standard errors can be too small [@cameron2015], and the
  conditional bootstrap standard error can lean the same way, so agreement between the two validates neither: the
  comparison only flags a disagreement for inspection. Plan §5, item 3, measures the coverage of the logit
  coefficients' intervals on the logit scale, built from the GEE standard errors and from the cluster bootstrap. The
  bootstrap interval there is the one R6 reports, the percentile interval over every resample in which the bin has a
  trader at risk, transformed to the logit scale. It includes the resamples at 0 or 1 that the comparison above
  leaves out, because leaving them out would cut off a tail; it is conditional only on the bin having a trader at
  risk. The
  comparison is skipped, and the skip reported, for any bin whose full-sample hazard is 0 or 1 (possible only when no
  turn qualifies and all turns form one bin).
- **The stopping turn.** Where a stopping rule can end a period partway through a turn, that period's stopping turn
  is left out of the fit, and the number of turns left out is reported (R7). Fitting it would use a risk set known to
  be wrong (plan §3.4). Leaving it out changes the estimand: at each turn where such a stop can fall, the fitted
  hazard is conditional on the period not stopping during that turn, and differs from the start-of-turn hazard that
  would count every period at risk. The direction depends on the rule, and holds in expectation, for periods with the same history up to that turn.
  Under a cap on trades, a turn with many trades is more likely to be the one left out, so the fitted hazard there is
  expected to be lower than the start-of-turn hazard; under a rule that ends a period partway through a turn for
  inactivity, low-trade turns are left out and it is expected to be higher. The
  application states the rule, names the first turn at which such a stop can fall, and reports the hazard at it and
  later turns with that caveat.
  Where every stopping rule is checked at the end of a turn, no turn is left out and the hazard at a turn is not
  conditioned on that turn's own trades: the discrete-time hazard already conditions on being at risk at the turn's
  start, and so on the period still running. A stopping rule driven by trading, such as a stop after a turn with no
  trade, still selects which periods are running at later turns, and settings that trade differently are selected
  differently even under the same rule. So a comparison of two settings' hazards at or after the first turn at which
  either can stop is flagged whenever either setting has a trading-driven stopping rule or the two rules differ.
  The stopping turn's trades stay in $A$, $D$, $\tau$ and $\kappa$.

### 3.2 Alternatives not adopted

- **The route-specific hazard** (plan §3.4) tests the counterpart condition at the actor's own decision opportunity on
  its active route. That condition is a quantity on the decision-opportunity clock, which stays descriptive (§3.5),
  so the route-specific hazard is not built. Its passive route, a trade by the trader's standing quote, is not tied to
  that clock; it is not built alone because, without the active route, it does not split the start-of-turn hazard
  into routes (§7, item 5, leaves that open).
- **The turn-level count** (plan §3.4), the number of trades in a turn given the untraded buyers and sellers, is not
  modelled. Its counts by turn follow from the data R6 uses and may be shown as a description. Modelling its
  distribution would need a count model bounded by the smaller of the two counts; the plan's sources give none, and
  R6 already describes the arrival of trades.
- **The wild cluster bootstrap** [@cameron2008] is not part of D3. If the coverage check of plan §5 shows that the
  run-clustered bootstrap undercovers at the number of runs an application has, the application reports the
  shortfall as a limitation (plan §5, item 3). Adding the wild cluster bootstrap would be a later milestone with its
  own validation.

### 3.3 The difference band (plan §3.5)

From revision 14 the reported band for a difference is the betting difference band (§5, "Betting interval"); the
sup-t difference band set out here is shown beside it as descriptive.

The band for $\bar E_a(t) - \bar E_b(t)$ uses the sup-t construction of plan §3.5, applied to the difference:

- resample runs independently within each setting, with the same number of resamples $B$ for both, pairing the
  $b$-th resample of one with the $b$-th of the other;
- at each turn, standardize the bootstrap difference's deviation from the full-sample difference by its bootstrap
  standard error;
- take the $1 - \gamma$ quantile of the maximum over turns of the absolute standardized deviation, as the order
  statistic §5 fixes (the "Band critical value" row);
- set the band at the full-sample difference plus or minus that quantile times the standard error at each turn.

The band is closed: a path is covered when it lies within the band at every turn, endpoints included (adopted from
D3 at `53e11aaf`, after D3's results; the same holds for the single-setting band).

At a turn where one setting is exact (§5, "Exact sets"; every constant set is exact), the paired differences carry
the other setting's deviation, and the turn stays in the maximum. The band there is widened by the exact setting's
exact interval (§5, "Constant values"). A turn where both settings are exact is left out of the maximum and takes the
two exact intervals alone. Applying the source's Algorithm 3 to the difference of two independent bootstraps is this
project's extension, like the constant-turn rule: the source treats one estimator and one bootstrap (D1b, §4, item 2). At a turn where only one or a few
runs differ, the standardized deviation is skewed and takes few values (with one run in $n$ differing, the number of
times it is drawn is about Poisson(1)), so its tail can dominate the maximum and inflate the critical value; plan §5,
item 3, checks such sparse-turn designs. A turn at
which the band excludes zero is described as such; it is not a test. The single-setting construction it extends has a source,
[@montielolea2019] (read in its working-paper version; D1b §3.2); the source covers that construction only. The
difference band is built in D3 with the single-setting band, as this project's extension, and its coverage rests on
the check in §3.6, item 6. Pointwise intervals are
reported beside it, labelled pointwise, and no reading across turns is made from them.

### 3.4 Markets where losses are possible (question 3)

Speed statistics for such settings are reported, and flagged:

- R1 and R2 on the rescaled range of plan §4, with $L$ and $T$ stated;
- the share of non-monotone paths, in every table that shows such a setting;
- $\tau$ and $\kappa$ as first crossings (plan §3), and $\tau$ only for periods with $F_p > 0$, with the share of
  periods with $F_p \le 0$;
- a flag on the setting in every table and figure, naming why its paths can fall.

### 3.5 The decision-opportunity clock (plan §3, "The clock")

Not built. Turns to threshold counted in opportunities and the acceptance probability stay descriptive. They have no
agenticStats function, no test and no catalogue entry, and §3.6 adds no check for them. An application that computes
them labels them descriptive, uses them only where losses are impossible for $\tau$ and $\kappa$, and does not present
them as a robustness check on the turn clock (plan §3).

### 3.6 Checks D2 adds to plan §5

1. **The 95% threshold.** The synthetic markets of plan §5, item 1, include designs where 95% of $M$ is reached in a
   small share of periods, so that a large share of "never" for $\kappa_{0.95}$ is recovered, and designs with
   $E^{*} < 0.95$, where every $\kappa_{0.95}$ must be "never" and flagged unattainable.
2. **Bins.** Synthetic designs with turns that have no event, and with turns where every trader at risk trades, check
   that the bins are formed as §3.1 says, that the bin hazards recover the merged turns' hazard (the design's true
   hazard over the turns a bin merges, weighted by the expected traders at risk at each, as plan §5, item 3 defines
   it; in a design whose stopping rule can end a period partway through a turn, the hazard conditional on not
   stopping during the turn, which plan §5, item 3 also defines), that the bins stay
   fixed across resamples, and that resamples with an empty bin, and resamples in which an interior bin's hazard is 0 or 1, are counted. D2 adds to plan §5, item 3's coverage
   designs ones with bins that are empty in some resamples, because intervals from the remaining resamples are
   conditional; plan §5, item 3 (revision 35) lists them.
3. **GEE against the logit.** A unit test checks that the independence GEE fit and the logit fit give the same
   coefficients to numerical tolerance.
4. **Separate settings.** A unit test checks that one setting's hazard, and its bootstrap interval for a fixed seed,
   do not change when another setting's data are added to the input.
5. **The menu computations.** Unit tests check feasible pairs, structural zeros, $L$ and $M^{*}$ against small
   designs worked by hand, including one with losses possible and one where menus bind.
6. **The difference band:** its simultaneous coverage under plan §5, item 3's designs, with the two
   settings' run counts unequal, including the sparse-turn designs. Both bands' coverage $1 - \gamma$ is nominal. For
   the single-setting band, D1b (§3.2) records that the source defines its sup-t band as the member of its class
   with the smallest critical value that guarantees simultaneous coverage (Definition 1), a guarantee that D1b reads
   as stated for the limiting normal distribution with its covariance given, not in finite samples, and that its bootstrap band is asymptotically equivalent to it when the bootstrap is valid and the
   bootstrap standard errors are consistent (Proposition 3); designs with constant, nearly constant or sparse turns may not
   meet that condition (an exact turn takes an exact interval instead, §5, and the sup-t part over a random set of
   turns that are not exact is a heuristic extension of the source, whose result assumes a fixed set of turns), which
   is why the checks include them. For the difference band, the project's extension (§3.3), the
   source gives no result. The checks measure both at the designs' run counts.

## 4. Inference

1. **The unit is the run** (plan §4). Every interval resamples runs, and nothing resamples periods.
2. **Bounds as a family.** The bounded-mean bound (ast:0009) is reported for R1 and R2 in each setting. Each is read
   on its own. Intervals, bounds or bands are *read together* when a claim rests on more than one of them at once: for
   example, a statement about all the comparisons of one table, or about a hazard's bins across turns. If an
   application reads several together, it divides $\beta$ equally by their number $m$ (Bonferroni), unless it records
   unequal weights with $m$, whose levels sum to at most $\beta$ (at most $\gamma$ for bands). The record (proposed):
   - is made in the application's plan, in a commit pushed before any statistic of any setting the family involves
     is computed. A commit's time is set by its author, so the evidence is the remote's PR timeline (push and
     merge times), copied into the ledger when the record is made. R5's mean path, averaged over
     turns, is R1's estimate, so computing either counts as a statistic;
   - states which are read together, $m$, any weights, and the outcome knowledge then held, naming the files or
     commits read. That list is the application's own statement; no one else checks it;
   - counts in $m$ every interval, bound or band in the family, whether or not it is reported;
   - places each interval in at most one recorded family, or discloses the overlap beside every claim that uses it.

   Every recorded joint claim is reported, whatever its outcome. A joint claim not so recorded is labelled post hoc.
   It either takes $m$ = every interval, bound and band that the application's plan fixed before any statistic, across
   all its tables, figures and settings (counting the claim's own members if the plan did not fix them), or carries
   no level. So $m$ does not depend on how results are laid out. The application checks its $B$ against the minimum
   for its recorded $m$ (§5, "Bootstrap" and "Band critical value") before it reads any data, because raising $B$
   after results would be a fork. The same division serves for bootstrap intervals
   read together, and the resample minimum is then met at the divided level (§5, "Bootstrap"). Where several bands
   are read together, $\gamma$ is divided by their number in the same way (proposed); a band already holds jointly
   over its own turns, so its turns are not counted. The pointwise intervals beside those bands keep $\beta$ unless
   they too are read together. A claim resting on bands and intervals together counts all of them in one $m$, and
   divides both $\beta$ and $\gamma$ by it (proposed); its family level is then at most the larger of $\beta$ and
   $\gamma$, so at most $0.05$ at the defaults.

   **Betting intervals read together** (proposed, revision 14). A claim resting on several betting intervals and bands
   counts each interval and each band once in $m$ (agenticStats' text calls it $k$). An interval takes $\beta/m$, and
   a band takes $\gamma/m$ before its per-turn split, so each of its turns takes $\gamma/(mT)$. By the union bound the
   claim's error is then at most $\max(\beta, \gamma)$. The $\gamma_s$/$\gamma_c$ split of §5 belongs to the
   descriptive sup-t band and does not apply to the betting band.
3. **Distributions are reported without intervals.** R3 and R4 are empirical distributions, which are estimates;
   the choice is to report them without intervals. They take few values and move in whole turns
   (plan §4); the empirical distribution function is reported, not a mean.
4. **Descriptive only.** Nothing in this note is a test or a confirmatory verdict. Question 4, whether a future study
   registers a comparison of speed as confirmatory, stays with the authors. A project that does so registers the test
   and its multiplicity control in advance (`practice/estimation-reporting.md`, requirement 4).

## 5. Conventions to report

Every application states each of these. Each D4 catalogue entry repeats the rows that apply to its method under
"Conventions to report".

| Convention | This note's proposal | Why it is stated |
|---|---|---|
| The clock | turns | an application could use decision opportunities |
| $T$, and how periods stop | the project's $T$ and its stopping rules, with when each is checked (end of turn or partway) | they fix $T_p$ and whether R6 leaves stopping turns out |
| Turn range of $A$ and $D$ | all $T$ turns | $T_p$ is the alternative (question 2) |
| Thresholds | 0.5, 0.8, 0.9, 0.95 | others are possible |
| $M$ | from values and costs alone, one unit per trader; ignores menus and which pairs trade | $E_p(T) < 1$ is possible without slow trading (plan §2) |
| $M^{*}$ and $E^{*}$ | maximum-weight matching over feasible pairs, per period | a share of $M$ may be out of reach (§2) |
| $L$, and the rescaling | $L$ from the menus, the minimum over the setting's periods where menus differ between periods; $A \mapsto (A - L)/(1 - L)$, $D \mapsto (\tfrac{T}{T - 1}D - L)/(1 - L)$; $D_p$ always lies in $[(T - 1)L/T,\ (T - 1)/T]$ (plan §3.1), because $D_p = T^{-1}\sum_t (E_p(T) - E_p(t))$, the term at $t = T$ is 0, and each other term is the gains of a feasible set of trades over $M$, in $[L, 1]$; so both maps take values into $[0, 1]$ ($A_p$ lies in $[L, 1]$), and a value outside these ranges is a data or menu error, or a breach of D2's scope (for example, several units per trader, or menus that change within a period); the application checks every $A_p$ and $D_p$ against them before any statistic; the check includes the ends and uses the tolerance of the "Constant values" row (8 ulp): a value outside by more than that is a range hold, not a stop event: no statistic of that setting, or of a comparison involving it, is reported, other than the range-hold rows below, until the cause is found, and the correction, a dated deviation, may not change an item the status note locks after the first language-model turn-path read (if the cause lies in one, the hold becomes a stop event); every range hold is counted in R7 with the values that raised it; a hold still open when the application reports becomes a stop event that ends that setting and the comparisons it enters, not the application's analysis, unless its cause lies in a locked item that applies to the whole model (such as the mapping), when it ends that model's analysis; a run is in range when every one of its $A_p$ and $D_p$ lies within the tolerance; the set of the setting's in-range runs is fixed when the hold is raised and its run identifiers recorded in R7; R1 and R2 over that set are reported, labelled "range hold", in no comparison, whatever the hold's end state; where the stop is model-wide, no rows of the model are reported, except that a data-change stop ends the model's analysis and reports every pre-registered row of the model computed on the pre-change data, labelled with the stop event and counted in R7, as a set-aside's are (for a benchmark, it ends that benchmark's settings in every configuration and every comparison they enter, and reports every pre-registered row of those settings and comparisons computed on the pre-change data, labelled with the stop event, in no further comparison); for a setting under a range hold, the pre-change rows are all its rows from before the change, not the in-range set, and a model both set aside and stopped is labelled with the stop event (baseAgent's pass 2, N2; proposed); the pre-change rows are the operator's rule (James Caton, agenticStats' session, 3 December 2026); a hold whose cause is found in a model-wide item thus loses its rows, which a hold left open keeps, and the record of each hold's dates in R7 shows how long it stayed open (James Caton, 3 December 2026); any correction that ends a hold, to code, menus or $L$, or a data correction, applies to every setting, its dated deviation cites the diff, and each affected setting's rows from before the correction are reported beside the corrected ones; the only data correction allowed is re-reading a run's own record from its pinned evidence (for example after a parse error), and no run is dropped or edited by hand; a correction that drops a run or changes a run's recorded data otherwise is a stop event that ends that model's analysis, reporting its pre-change rows as above; the pinned evidence for a re-read is the released run records named by repository, commit and SHA-256 in the plan, and a re-parse with changed code is a code correction; an error traced to a turn-path file, which is written from journals in no repository, is corrected only by replacing a damaged copy, and only where the stored copy's SHA-256 differs from the committed hash (hashing is not a read): the journals' holder re-runs the same pinned writer, whose determinism is asserted from its code and not tested, as a new dated run with its own console log, and its output must reproduce the SHA-256 recorded for that file on 3 December (committed in baseAgent's daily summary of 3 December, `2ec2de02`, by hash only; where a file has no such committed hash, any change to it is a data-change stop); if it does, the stored copy is replaced and the error's cause is sought elsewhere, as a code correction or a data-change stop; if it does not, the journals or the writer changed, and that is a data-change stop and a counted read; for either of the two folder-cohort models the new run must pass the reference-list and start-record cohort checks again, inheriting the "not producible" exception if it does and stopping as a cohort mismatch if not; any other change to a turn-path file is a data-change stop (James Caton, 3 December 2026, in baseAgent's session); a value outside by less is clamped to the range before any statistic, as the bootstrap functions do; `rescale_D` does not check; the bootstrap functions check their bounds, raising an error beyond 8 ulp and clamping within it (Constant values); `bounded_mean_bound` refuses values outside $[0, 1]$, with no tolerance; rescaling a value at an end of its range is exact in exact arithmetic but not in floating point (agenticStats found end cases of $D$ outside $[0, 1]$, audit M4, corrected in its audit of revision 16), so the application clamps the rescaled values to $[0, 1]$ within $8 \cdot 2^{-52}$ (about $1.8 \times 10^{-15}$, the tolerance `cluster_bootstrap._tolerance(0, 1)` uses) before `bounded_mean_bound` is called, and a rescaled value beyond that is an error (proposed); the clamp is the application's rule, since `bounded_mean_bound` has no tolerance; $L$ is never positive in the code, and over $L \in [-3, 0]$ and $T = 2, \ldots, 40$, 21,951 of 234,078 end cases fall outside $[0, 1]$, by at most $2.7 \times 10^{-16}$, which that tolerance absorbs (agenticStats' audit of revision 16) | the bounded-mean bound needs $[0, 1]$ |
| Error levels | $\beta = 0.05$ one-sided; $\gamma = 0.05$; two-sided intervals at $\beta/2$ per side | conventions differ |
| Bootstrap | two-sided percentile intervals whose endpoints are order statistics of the $B'$ usable resample values (no interpolation): for error level $\beta$, the $k$-th smallest and the $k$-th largest, with $k = \lfloor (B' + 1)\beta/2 \rfloor$ (proposed), so that they map exactly under a monotone transform such as the logit; this needs $k \ge 1$, that is $B' \ge 2/\beta - 1$ (39 at $\beta = 0.05$), and with fewer usable resamples no interval is reported and the omission is counted (R7); where $\beta$ is split across $m$ intervals read together, $k$ and the minimum use $\beta/m$, so $B' \ge 2m/\beta - 1$ (799 for $m = 20$ at $\beta = 0.05$); runs resampled, $B$ and seed stated, one random stream per setting; a difference interval needs $B \ge 4/\beta - 1$ (79 at $\beta = 0.05$) in every case (Constant values), and at a split level $\beta/m$, $B \ge 4m/\beta - 1$: 3,999 at $m = 50$ and 9,999 at $m = 125$, both above the default $B = 2000$; an application checks its $B$ against this before reading any data, because a result below the minimum is not reported (counted in R7), and raising $B$ after results would be a fork. Descriptive from the betting-interval change on: the reported interval is the betting interval (§5, "Betting interval") | resampling unit and interval type differ across software; with $B' < 2/\beta - 1$ the most extreme values would give an interval whose nominal level is below the one it is labelled with |
| Band critical value | the $1 - \gamma_s$ quantile of the $B$ resample maxima (§3.3; plan §3.5), with $\gamma_s = 9\gamma/10$ (Constant values), taken as the $\lceil (B + 1)(1 - \gamma_s) \rceil$-th smallest, with no interpolation (proposed); the index needs $B \ge 1/\gamma_s - 1$ (22 at $\gamma = 0.05$), but the band is reported only beside its pointwise intervals (R5), and for the mean path every resample gives a value at every turn (a stopped period keeps its final gains), so there $B' = B$ and the band takes the larger minimum, $B \ge \max(1/\gamma_s - 1,\ 2/\beta - 1)$ (still 39 at the defaults, and 111 at $\gamma = 0.01$; where several are read together, with $\beta/m$ and $\gamma_s/m$ in their places, $B \ge \max(m/\gamma_s - 1,\ 2m/\beta - 1)$, where one $m$ covers bands and intervals, and each family's own $m$ otherwise); for a difference band the minimum is $\max(1/\gamma_s - 1,\ 4/\beta - 1)$, 79 at the defaults, and $\max(m/\gamma_s - 1,\ 4m/\beta - 1)$ at a split level; R5's band and pointwise intervals are reported together or not at all, so with fewer resamples neither is reported and the omission is counted (R7); $\beta$ here is the level of §2 (two-sided, $\beta/2$ per side), or the divided level where several are read together (§4, item 2), and $\gamma$ likewise where several bands are read together; the same rule for the difference band, whose two settings use the same $B$, and the difference band and the difference path's pointwise intervals are likewise reported together or not at all (adopted from D3 at `53e11aaf`, after D3's results); where every turn is exact there is no maximum, and the band is the exact intervals alone, which is counted (R7); wide bands at scale: with $m = 125$ and $T = 8$, a constant turn's band takes $\alpha$ of about $2.5 \times 10^{-6}$ per side, so $u \approx 0.19$ at $n = 60$, late constant turns then have wide bands, and a reader of a speed summary is told so. Descriptive from the betting-interval change on: the reported band is the betting band (§5, "Betting interval") | software defines an empirical quantile in several ways; fixing the index makes applications agree |
| Constant values | the exact interval at a constant set, its bounds and its levels (§5.1, below; proposed). Descriptive from the betting-interval change on: the reported interval is the betting interval (§5, "Betting interval") | A zero-width interval misses every mean not exactly equal to the sample value. The bootstrap is silent where the sample has no spread. |
| Exact sets | a set with fewer than $D_{\min} = 10$ runs off its median is treated as a constant one (§5.2, below; proposed). Descriptive from the betting-interval change on: the reported interval is the betting interval (§5, "Betting interval") | In a sample that holds none of the rare runs, no interval built from the observed spread reaches the mean. |
| Betting interval | the reported interval for R1, R2, their differences, R5's pointwise intervals and the bands: the hedged capital interval for a fixed $n$, with its order, levels and edge cases (§5.3, below; proposed) | The bootstrap cannot cover where a sample holds none of a rare, far-off share of runs. Only an interval valid for every distribution on the range does, under the conditional-mean condition of §5.3. |
| Weights | R1, R2, R5: runs equally; R3, R4: periods; R6: trader-turns | pooling weights runs differently |
| Pairing in comparisons | independent resampling of each setting's runs, with the same $B$ for both and the $b$-th resamples paired (this project's convention); where settings share seeds, the application says so and that the interval ignores the pairing | settings can share seeds |
| $P$ for the bound and comparisons | the bound only within runs of equal $P$; comparisons only at values of $P$ both settings have, with the runs left out counted (§2); a truncated run analysed at its realised $P$ and counted (§2); a setting whose runs differ in $P$ reports its own R1, R2, the bound and R5 for each value of $P$ separately (§2); $P$ stated | i.i.d. run-level means; a difference at different $P$ mixes $P$ with the setting |
| Hazard risk set | start of turn | later checks give a different rate (plan §3.4) |
| Hazard bins | one bin per turn; a turn with hazard 0 or 1 on the full sample merged with the next later turn, the tail with the last interior turn; bins fixed across resamples; bins named | other baselines constrain the shape |
| Hazard dependence | bootstrap intervals; the GEE sandwich SE (clustered by run, independence working correlation) of each bin's logit coefficient reported beside the conditional bootstrap SE of the same coefficient, as a flag only, and only where at least $2/\beta - 1$ ($2m/\beta - 1$ at a split level) resamples with the bin's hazard strictly between 0 and 1 remain, a convention (§3.1; otherwise skipped and counted in R7) | agreement validates neither SE |
| Stopping turns in R6 | left out where a stop can fall partway through a turn; count reported; the hazard at and after the first turn at which such a stop can fall is conditional on not stopping during the turn, expected (for periods with the same history) to be lower than the start-of-turn hazard under a cap and higher under a partway inactivity stop; the rule stated; comparisons flagged from the first turn at which either setting can stop, whenever either has a trading-driven rule or the rules differ | fitting them uses a wrong risk set; leaving them out changes the estimand |
| Periods with $F_p \le 0$ | $\tau$ undefined; counted | they are not dropped from $A$, $D$ or $\kappa$ |
| Losses possible | reported, flagged, share of non-monotone paths | question 3 |
| Mean path intervals | the sup-t band, closed (containment includes its endpoints), with exact turns (constant, or fewer than 10 runs off the median) left out of the maximum and given the exact interval (Exact sets; a convention, D1b §4); pointwise intervals reported beside it, labelled pointwise. Descriptive from the betting-interval change on: the reported band and pointwise intervals are the betting ones (§5, "Betting interval") | pointwise intervals have no simultaneous coverage |
| Trading rule | one unit per trader per period; menus fixed within a period | the statistics assume both (plan §2) |
| Software | the agenticStats commit, each function's catalogue id and status | `practice/estimation-reporting.md`, requirement 7 |

### 5.1 Constant values

(Proposed; agenticStats `feat/wps-zero-se-exact`, after baseAgent's D5 coverage run found a zero-width band covering
in 0 of 1,000 replicates.) Descriptive from the betting-interval change on: the reported interval is the betting
interval (§5.3). The levels below are the descriptive interval's levels.

A set of values (a turn's run values, or a setting's run-level values) is *constant* when its range is at most the
larger of 8 ulp of $\max(1, |\text{lower}|, |\text{upper}|)$ and $10^{-9}(\text{upper} - \text{lower})$.
Floating-point noise in values equal in exact arithmetic stays below that tolerance. The paths are passed unrounded:
rounding before the call is not allowed.

At a constant set the bootstrap has no spread, so the interval is
$[\,x_{(1)} - (x_{(1)} - \text{lower})u,\ x_{(n)} + (\text{upper} - x_{(n)})u\,]$, with $x_{(1)}$ and $x_{(n)}$ the
sample minimum and maximum and $u = 1 - \alpha^{1/n}$. (agenticStats' text writes them $m$ and $M$; this note uses
$m$ for the number read together and $M$ for the maximum gains.) Each side misses the mean with probability at most
$\alpha$ for every distribution on $[\text{lower}, \text{upper}]$ (Markov's inequality; at 0 or $n$ successes of a
binary variable it is the Clopper–Pearson interval [@clopper1934]). In this min/max form the interval is valid for
any sample, constant or not (`exact_interval`).

**Bounds.** `lower` and `upper` are the variable's range by its definition (the $L$ row): $[L, 1]$ for the level path
and $A$, and $[(T - 1)L/T, (T - 1)/T]$ for $D$.
- A comparison uses the hull of the two settings' ranges.
- Each setting's $L$ is computed from the menus by D3's library functions,
  `agenticstats.markets.double_auction.menu_summary(...).L` for a period and `setting_lower_bound` for a setting,
  pinned at agenticStats `53e11aaf` (the file is unchanged since then on both branches, by agenticStats' check), not
  by application code (proposed); the record is
  pushed before any statistic is computed
  (the remote's PR timeline, push and merge times, copied into the ledger when the record is made, is the evidence). Where outcomes had been read before then, the record says so (status note).
- The bounds used are returned and stated (R7).
- $T$ is the design's $T$, fixed before any application's statistic is computed.
- A value outside the bounds by more than 8 ulp is an error (a data or menu error). Within that, it is clamped.

**Levels.**
- Pointwise, and for R1 and R2, $\alpha = \beta/2$ per side.
- In the band, $\gamma$ is split, before any application's statistic is computed (fixed here, in D2), into $\gamma_s = 9\gamma/10$ for the sup-t part and $\gamma_c = \gamma/10$
  for constant turns, which take $\alpha = \gamma_c/(2T)$ per side. The share $1/10$ is fixed here, and the levels
  applied are returned and stated.
- By the union bound, the band's level is that of the sup-t part (asymptotic, and heuristic over a random set of
  turns) plus $\gamma_c$.
- In a difference, where one setting is constant the bootstrap part runs at $\beta/2$ (pointwise) and the constant
  setting's exact part at $\beta/4$ per tail ($\gamma_c/(4T)$ in the band). Where both are constant, each takes
  those levels.

**Nearly constant turns** (at most two runs differing) are exact (§5.2). They are still counted for R7, with the
number of deviant runs by turn. Their coverage is not scored on its own. It is part of the exact sets' figures.

### 5.2 Exact sets

(Proposed; agenticStats `feat/wps-zero-se-exact`; operator decision 2026-11-30, "Rule + rerun", after baseAgent's D5
coverage run 2 found R1 covering 0.37 at $q = 0.005$ and 60 runs. Run 8 did not reproduce that design: its own
varying-majority design at those settings already covers 0.942 under the bootstrap. The rule's effect on D5's
ZI-U/ZI-C cells is untested. It depends on whether ZI-U's run-level values are tied, and D5's coverage run 3 measures
it with the share of exact sets.) Descriptive from the betting-interval change on: the reported interval is the
betting interval (§5.3).

A set of values (a turn's run values, or a setting's run-level values) is *exact* when fewer than $D_{\min} = 10$ runs
differ from its median by more than the constancy tolerance. Every constant set is exact, and so is every set of fewer
than 10 runs. An exact set is treated as a constant one (§5.1):
- its descriptive interval is the exact interval in its min/max form, at the same levels;
- its replicates are fixed at the estimate;
- in the band it is left out of the sup-t maximum. In a difference that holds only where both settings are exact.
  A turn where one setting is exact stays in the maximum and is widened by that setting's exact interval, as §3.3
  does.

The percentile interval from unfixed replicates is also stated beside it (except below 10 runs, §2, "Few runs").
Neither is reported in place of the betting interval.

**Validity.** The exact interval is valid for any sample, constant or not. A data-dependent selection therefore
bounds the exact branch alone: it misses with probability at most its level, whichever sets are selected. In the
band, by the union bound, the exact turns together cost at most $\gamma_c$. The procedure's error adds the
bootstrap's on the sets that are not exact. That part is not known, and is asymptotic and heuristic as before.

**What it fixes, and what it does not.** The count measures runs off the median, not distance from the bulk.
agenticStats' coverage run 8 used synthetic mixtures: a share $q$ of runs from a far-off component, at 12 to 1,000
runs.
- **Majority at one value, rare runs far above.** This design is built so that the rule fires. R1 covers 0.940 to
  1.000 and the band 0.933 to 1.000, while the bootstrap beside covers 0.066 to 0.951.
- **Majority that varies, rare runs far above.** The rule rarely fires. The band covers 0.713 to 0.961.
- **Rare low outliers below a majority near 1.** R1 is exact in about 15% of samples at most, covers 0.49 to 0.96,
  and is flagged in 11 of 18 cells (0.49 at $q = 0.02$ and 30 runs). At 12 to 60 runs up to 80% of the band's turns
  are exact, yet the band covers 0.548 to 0.933 there, because its other turns undercover; over all run counts it
  covers 0.548 to 0.960.

**Cost.** The exact interval always contains the sample's [min, max]:
- At a fixed rare share it widens as runs grow, because the sample maximum reaches the rare value. With the
  majority at 0 and $q = 0.005$, R1's mean width is 0.65, 0.85 and 0.91 at 240, 500 and 1,000 runs, against about
  0.01 for the bootstrap. There it carries almost no information.
- The width jumps where the count crosses 10. At $q = 0.02$ it is 0.45 at 500 runs (45% of samples exact) and 0.02
  at 1,000.
- With 3 and 5 runs, R1's mean width is 0.743 and 0.602 (run 8), against the bootstrap's 0.121 and 0.105 (run 7).

$D_{\min} = 10$ is fixed before any application uses it, never chosen from an application's data (proposed).

**Coverage of exact sets.** In the 270 regime cells with at least 20 exact replicates, exact replicates cover 0.996
to 1.000, and constant replicates 1.000 in 130 cells. That is near-automatic for an interval valid for every
distribution, and it says nothing about width. Cells with fewer replicates miss as the bound allows.

**For an application.** Whether the rule helps depends on whether the application's run values are tied at one
value. It helps where most runs share one value, and it does not where their values vary. An application reports its
share of exact sets beside every interval.

### 5.3 Betting interval

(Proposed; agenticStats `feat/wps-zero-se-exact`, ast:0017; operator decision 2026-11-30, "Betting interval", after
baseAgent's D5 coverage run 3 found the exact-set rule does not fire in D5's mixtures.) This is the reported interval
(§1, "Reported intervals").

For a setting's run values on $[\text{lower}, \text{upper}]$ (§5.1, "Bounds"), rescaled to $[0, 1]$, this is the
hedged capital interval for a fixed $n$ of Waudby-Smith and Ramdas [@waudbysmith2024], Theorem 3 and Remark 3, with eq.
24–27 (all three numbered as in arXiv v7):
- the running intersection over $t \le n$ of
  $\{\mu : \max\{\tfrac12\mathcal{K}_t^{+}(\mu),\ \tfrac12\mathcal{K}_t^{-}(\mu)\} < 1/\alpha\}$;
- with bets $\lambda_t^{+}(\mu) = \min(\tilde\lambda_t,\ c/\mu)$ and $\lambda_t^{-}(\mu) = \min(\tilde\lambda_t,\ c/(1 - \mu))$;
- where $\tilde\lambda_t = \sqrt{2\log(2/\alpha)/(n\,\hat\sigma^2_{t-1})}$, $\hat\sigma^2_0 = 1/4$, and $c = 1/2$ is
  fixed before any application uses it (proposed).

(agenticStats' text writes the candidate mean $m$; this note writes $\mu$, as $m$ is the number read together.)

**Validity.** It is a two-sided $(1 - \alpha)$ interval whenever each run's conditional mean, given the earlier runs in
the betting order, is the setting's mean. I.i.d. runs satisfy this.

**Order.** The runs enter the bets in an order derived from a seed and the setting's key, whatever order they come in.
The rule is fixed (proposed):
- A setting's seed is the first 8 bytes of SHA-256(UTF-8 `wps-betting|` + the setting's key), read as a big-endian
  unsigned integer.
- The key is fixed (proposed). Its fields, in this order, are:
  - model: for a language-model setting, the record's `model.slug`; for a benchmark, its comparator name exactly as
    the analysis plan lists it (ZI-C, TAKE, ZIP, ZIP-posted, ZIP-tuned, GD, ZI-U, in D5-PLAN at baseAgent `7b4e4ab6` §2's order);
  - cell: for a language-model setting, the record's top-level `cell`; for a benchmark, the world's name as the
    configuration records it under `worlds` (`symmetric`, `steep` or `lopsided`);
  - statistic: `R1`, `R2` or `R5`;
  - for a benchmark only: the configuration, written `config=<basename>`, the basename of the configuration file the
    benchmark's own records were made under (a language-model setting's key has no such field: its configuration is
    fixed by its model's mapping, below, and confirmed, or labelled "configuration unconfirmed");
  - $P$, written `P=<n>`, or in a prefix comparison $P'$, written `Pprime=<n>`, where `<n>` is a decimal integer with
    no sign and no leading zeros.

  A path, or a difference path, has one key (R5's key has no band or pointwise field): one `betting_path` or
  `betting_difference_path` call supplies its pointwise intervals, its band and its descriptive band together. R1
  and R2 keep their own keys.

  A benchmark's own R1, R2 and R5 rows use its own key: comparator name, world as cell, statistic, `config=`, $P$.
  One benchmark and world in one configuration has one key, whichever comparison it enters. A *language-model turn-path file* is a turn-path file written from the runs of a
  language-model setting; the benchmarks' control paths are not such files (proposed). The reads that count, here and
  below, are reads by baseAgent, by agenticStats, by the authors, or by the operator's scripts, of any such file, of
  any report derived from one, or, from 3 December 2026 (revision 23), of a language-model setting's run journal, from
  which such files are written; the two earlier journal reads recorded (the status note) would count under this definition but fall
  before its start, which was chosen with them known; they are outcome knowledge, not counted reads. From the same
  start a report written from a journal read made on or after 3 December counts as a report derived from a
  turn-path file does; reports written from the November journal reads (the menu-order report of 30 November, the decision-level analysis of 7 November and the review-response package of 8 November) are outcome knowledge, and
  opening them is not a counted read; each such opening before the first read is noted in the ledger; a new analysis
  written on or after 3 December from data a journal read extracted (for example their committed per-run
  counts, in `Statistics/decision-level-2026-11-07/` and `Statistics/review-response-2026-11-08/`)
  counts as a read (James Caton, 3 December 2026; proposed). One run is not a read that counts: a run of the writer at a pinned commit and
  SHA-256 (in the motivating study, baseAgent's `experiments/harness/exp1_turn_paths.py` at `ee422a0f`, SHA-256
  `a78bbd85935461e0a04e731ee63fdd2aa3ff0fc29baa8a4f32b38fbca25baa02`, with `baseagent/analytics/speed.py`, SHA-256
  `765cbcb2ac1e7ca6896e34fd86d0f0c72c0d7954447c9e5c3918876c1cfaf579`, as the output's `made_by` records; `ee422a0f` also carries the period audit;
  the package sent to Kevin Vallier, `kevin-t51-turn-paths.zip`, SHA-256
  `9848d08701cc50450046849eeeb27d15846638b7f6420810bedad766d7338a43`, committed in baseAgent's
  `Projects/AgenticCapital/integration/kevin-t51-turn-paths-2026-12-01/`, holds these bytes), unmodified,
  that exits successfully and prints only the pinned package's own lines (per model, the driver identity, "checks passed" with the output path, "CHECK_ONLY: stopping before reading the journals", the writer's `{"written", "runs", "kind"}` line, the file's SHA-256 and the package's reminder to keep the file out of every repository) and, from any wrapper that calls it, only step headers and a repeat of hashes the package already printed (no statistic and no value of any run). From 4
  December a run qualifies only outside any AI-assistant session, or with that session's whole transcript committed
  with the run record (James Caton, 4 December 2026, in baseAgent's session). For every future writer run, commit
  either a terminal recording or the whole session transcript with the run record; otherwise treat the run as failed.
  If the run occurred in an AI-assistant session, the whole transcript must be committed to satisfy the session rule;
  a terminal recording alone does not satisfy it. Where only a terminal recording (and no session transcript) is
  submitted, the claim that the run occurred outside any AI-assistant session still rests on self-report because the
  package guard did not detect an AI desktop shell. At `ee422a0f` a successful run prints one
  line, `{"written": <path>, "runs": <n>, "kind": <kind>}`, and a failure reported by its checks prints `exp1_turn_paths: <message>;
  nothing was written`, whose message can name a run and a period; bad arguments print its
  usage text, and an unhandled error prints a traceback, which counts as a failed run. Whoever runs it sends the run's console log and the SHA-256 of each file written to the operator, who
  commits them in baseAgent on receipt, and within a week of the run, any delay and its cause being recorded in R7; a run whose console log is not committed by then, or only after
  the first read, counts as a failed run, so as a counted read at its date, or at the earliest date it could have
  happened where its date is not known (James Caton, 3 December 2026); Kevin Vallier is asked the date of every run, any before 3 December included
  (proposed; his dated statement for the 3 December run has been received, self-reported, `ef40a188`, and on
  6 December 2026 he confirmed in writing, self-reported, that he accepts the assessment and has not read any
  language-model run journal, turn-path file, or report derived from one). A run of any other version is a counted read from its first moment. A re-run by the journals' holder to replace a damaged copy (§5, the $L$
  row), only where the stored copy's SHA-256 differs from the committed hash, is the one exception to the rules that a re-run after a failure counts and that a run whose console
  log is committed only after the first read counts: it comes after the first read, so it
  moves no deadline, and it is dated and logged and its output's SHA-256 checked against the 3 December record. A failed run, any output that shows a value of
  a run, a look at a journal to debug a failure, and a re-run after a failure are each a counted read at that moment,
  reported by the person who ran it. Importing a written file (whose checks compare it with the run records),
  validating it for a release, and showing it in an application are reads; copying or hashing its bytes is not.
  Otherwise the first read is the first opening of a written file or of anything computed from it, or the first read
  of a journal, by a person or an analysis (James Caton, 3 December 2026, in baseAgent's session). "The first language-model turn-path read" means the first
  read that counts (proposed). The
  application records its first such read in the ledger; immediately before the read the application pushes a dated marker commit carrying the SHA-256 of the pushed plan (and of the keys,
  if already recorded); only the first marker commit counts; and its
  evidence is the push time the remote records for that commit (the remote's PR timeline or push event, not the
  commit's own timestamp, which its author sets), kept with the ledger entry because the remote keeps push events for
  a limited time; the record is self-reported, and the marker
  shows only that the push happened, not that the read came after it (proposed). An
  application with no language-model setting has no mapping, and these deadlines do not arise. A language-model
  setting's configuration is the one the application's plan maps its model to, the mapping being in a commit pushed
  before the application's first language-model turn-path read, which the plan cites (proposed). Where the plan maps a
  model only for a named subset of its runs (for example one cohort), the subset's definition, the source and field
  that record a run's membership, and the rule that places a run in the subset are fixed in that commit, or in a later
  commit pushed before that read and marked as a dated deviation; such a deviation lists the placement rules considered
  and rejected (proposed). The placement rule reads only the fields named in a list the plan states. That list holds
  no outcome, no field of the run-level records other than the run identifier, the launch time and a membership field
  the run's runner writes at the run's start, and nothing derived from turn paths; membership recorded in the approval
  record is allowed (proposed). A membership field written at a run's start is allowed only where the plan cites the
  code and commit that write it and states what sets it, and only where it is not computed from the configuration; a value the record shows only by a default counts as not recorded, so a model whose runs show it only by default has
  membership not recorded, and none of its runs is analysed (proposed). Where membership and configuration
  change together by design, the run-by-run coincidence in R7 is expected, and the plan says so (proposed). The plan then also states what
  this leaves exposed: which membership value forms the subset is chosen with knowledge of the configuration, and,
  where they had been read, of the run-level outcomes, and it is guarded only by the rejected rules listed and the all-runs rows (proposed). For the two models whose files hold only the subset (status note), the all-runs rows are not producible, so the choice there is guarded only by the reference list of run identifiers, the start-record cohort check and the rejected rules listed (the list and the check guard membership, not the choice of cohort: the list copies what the top folder holds, from records read since 8 November) (proposed). The subset is not defined by configuration alone, nor by any field set from the
  configuration, and the placement rule reads no field that the configuration evidence below reads (proposed). The
  membership source is an evidence file like the others below. Runs the named source does not place in the subset are
  left out before the keys are recorded, listed by run identifier in the commit that records the keys, and counted in
  R7, and only the subset is analysed. If that source does not record membership, or records it for some of the
  model's runs and not others, none of the model's runs is analysed, and this is counted in R7 (proposed). Every
  analysed model limited to a subset also has its R1 and R2 reported over all its runs, labelled "configuration mixed or unconfirmed", except for the two models whose written turn-path files hold only the subset from Kevin Vallier's run of 3
  December, or from a re-run replacing a damaged copy that passes both checks (status note; §5, the $L$ row), where these rows are "not producible" and counted in R7; runs left out are still examined, and their configurations and the run-by-run coincidence are reported from the released run records and the configuration evidence, which need no turn-path file; those rows enter no comparison (proposed). R7 reports, run by run, whether the subset and the
  configuration evidence coincide (proposed). The subset is applied first: the stops below concern the model's
  analysed runs only. Runs left out are still examined: the configuration the evidence shows for each, or "not shown"
  where it shows none, is reported by run identifier in the keys commit and in R7, and does not stop the analysis
  (proposed). The
  application confirms the configuration from run-time evidence that its plan names, and stops if that evidence shows
  any of the model's analysed runs, in any cell, made under another configuration, or more than one configuration
  among the model's analysed runs, or names, for an analysed run, a configuration that matches no configuration file
  the plan maps (proposed). The plan records the SHA-256 of each evidence file it names, the membership source
  included, with the repository and commit it is read from, as of its pushed commit; an evidence file with no pushed
  commit cannot be named until it is committed. At analysis time the application takes each evidence file's
  bytes from the pinned commit (`git cat-file blob <commit>:<path>`), hashes them, stops on a mismatch, and analyses
  exactly those bytes, not a working-tree copy, so a different checkout or a line-ending conversion cannot raise a
  stop; a Git LFS pointer in place of the file is an error that stops the analysis (proposed). The per-cell confirmation, these stops, the evidence
  files' SHA-256 and the launch-time field are in the application's pushed plan before its first language-model
  turn-path read, and the confirmation check is run before that read (proposed). A
  cell is confirmed only if the evidence records each analysed run's configuration, or the cell's configuration over
  a dated span that covers every analysed run's launch time, read from that launch-time field; if the plan names no such field, or it is
  missing or cannot be parsed (by the drift-check function's rule, screened before the first read; §1) for any
  analysed run, the span route is closed (proposed). Where the evidence is absent, or does not
  confirm a cell, the analysis goes on under the mapping, and the model's settings in the cells not confirmed, and
  every comparison they enter, are labelled "configuration unconfirmed" and counted in R7, by cell (proposed). Each
  cell's status, confirmed or not, is recorded in a pushed commit before the first language-model turn-path read, and
  again in the commit that records the keys, before any statistic is computed; the keys commit may only lower a
  status (proposed). A stop condition met at any time, before or after that commit, stops the analysis, with no choice, and
  is recorded as a stop event; where evidence both weakens a cell's confirmation and meets a stop condition, the stop
  governs (proposed). After that commit a cell's status is never raised; evidence that only weakens a cell's
  confirmation, such as a span found to be incomplete, lowers it to "configuration unconfirmed" by a dated deviation
  (proposed). The analysis treats the model's analysed runs as made under the mapped
  configuration, so its key needs no `config=` field; the label marks where the evidence does not bear that out.
  Where the run records carry no configuration field, a check of the configuration a released file was written with
  attests only the writer's choice, not the configuration the runs were made under, and is not that evidence. The
  analysis plan names the mapping, the evidence and the checks for the motivating study. A language-model setting is compared only with the benchmark records
  made under its own configuration (proposed). Where one benchmark and world has records under several
  configurations, each configuration's records form a separate setting with its own key, and every one of them is
  reported; none is chosen (proposed). Where a language-model setting's configuration has no records of a benchmark,
  that comparison is not made and is counted (R7) (proposed). Two benchmark settings are compared only within one
  configuration (proposed), and rows of one benchmark under different configurations are not compared with each
  other, even informally (proposed).

  Model and cell are copied verbatim, case and punctuation unchanged, and each must be constant across the setting's
  runs, or the analysis stops. A language-model record also carries `manifest.model.slug` and `manifest.cell`, which
  must equal `model.slug` and `cell`, or the analysis stops. The fields are joined by `|` with no spaces, in the case stated here, for example
  `<model>|<cell>|R1|P=<n>`, or for a benchmark `<benchmark>|<world>|R1|config=<basename>|P=<n>`. No field may contain `|`, or the analysis stops. So a split-by-$P$ setting (one key for each $P$), a prefix comparison and a
  full-$P$ comparison get different keys.
- A comparison passes one seed to the library's difference functions: the same derivation applied to the
  comparison's key `<key of a>|minus|<key of b>`, where a is the language-model setting and b the benchmark, so the
  key is `<key of the LLM setting>|minus|<key of the benchmark>`. Where both settings are benchmarks, a is the one first
  in the plan's order of benchmarks; where both are language-model settings, a is the model first in the model order below.
  A model is identified by the results folder it was released in (`results/t51/<name>`), which is the name
  D5-PLAN at baseAgent `7b4e4ab6` §1 lists; its key uses its records' `model.slug`, which carries a provider prefix
  and so need not equal the listed name. The model order is the order in which that section lists the models, top
  to bottom. A setting whose folder name is not listed there stops the analysis.
  Ties are broken as follows (proposed): between two benchmarks with the same name, a is the one first in the
  world order `symmetric`, `steep`, `lopsided` (two benchmarks are compared only within one configuration, so no
  `config=` tie-break is needed); between two language-model
  settings of the same model, a is the one whose cell comes first in the order D5-PLAN at baseAgent `7b4e4ab6` §2
  lists the cells. R7 reports both D2's key and the library's `.key`, which labels a difference `"a - b"`. Each setting still passes its own key.
- The library derives each setting's order from the seed and `betting-order:` + that setting's key
  (`betting_ci.py`), so the order depends on both the seed and the key.
- No other seed, key or order is computed or reported, with two exceptions, the only ones: a setting's order in each
  comparison it enters (from the comparison's seed and the setting's own key), which differs from its order in its
  own interval; and the drift check's bootstrap, whose seed is derived from the checked statistic's key (R1 or R2) with `|drift` appended (§1).
- The descriptive bootstrap beside R1, R2 and their differences has no seed of its own: `betting_mean` and
  `betting_mean_difference` compute the `cluster_bootstrap` result beside the interval, from the same seed and key.

The keys are recorded in the project's repository (baseAgent), in a commit pushed before any statistic is
computed, and the application's plan cites that commit; model names do not appear in agenticStats' repository (the remote's PR timeline, push and merge times, copied into the ledger when the record is made, is the evidence). Where outcomes had been read before then, the record says so (status note). The interval is computed once, in that
order; apart from the two exceptions above, no other order is computed or reported. A path uses one key and one permutation for all its turns, its band and its pointwise intervals.
- Launch or completion order is not used. In agenticStats' smoke runs, runs entered in launch order under drift, or in
  order of their outcome, covered as little as 0.00.
- Under drift the permuted runs are exchangeable but not i.i.d. The interval for their average mean is then a
  heuristic. agenticStats' synthetic run 9 measures 0.999 to 1.000 at 60 and 240 runs in one linear-drift design.

**Levels.**
- Pointwise and for R1 and R2: $\alpha = \beta$.
- A difference: $\beta/2$ per setting, as $[\text{lo}_a - \text{hi}_b,\ \text{hi}_a - \text{lo}_b]$ (union bound).
- The band: $\gamma/T$ per turn (Bonferroni). A difference band: $\gamma/(2T)$ per setting and turn.
- A split level $\beta/m$ divides these the same way (§4, item 2).

**Computation and edge cases.** Each end is found by bisection on the monotone capital maxima and rounded outward.
- An empty intersection (probability at most $\alpha$) is reported as empty and counted (R7). A difference with an
  empty side is empty. A band with an empty turn does not cover there.
- With one run the interval is the whole range, which is reported and marked uninformative.

**Cost** (agenticStats coverage run 9, synthetic; $T = 8$). Every one of the 976 betting cells covers 0.963 or more,
including the mixtures, where the bootstrap's R1 covers as little as 0.49 in run 8's designs and baseAgent's D5 run 3
found 0.37. Coverage often lies well above 0.95, so the interval is conservative, and that margin is width paid.

Betting width as a multiple of the existing interval's, base design:

| Statistic | 12 runs | 60 runs | 240 runs |
|---|---|---|---|
| R1 | 5.0 | 3.3 | 1.9 |
| Difference in A | 7.5 | 5.7 (0.275 against 0.049) | 3.3 |
| Difference in D | 8.5 | 8.2 (0.241 against 0.029) | 4.7 |

At 1,000 runs (mixture designs), R1's ratio is 0.94 to 1.5 where the exact-set rule does not fire, and 0.014 where it
does (0.012 against 0.908).

The band is about 4 times the sup-t band's width at 30 runs, 3 times at 60 and 2 times at 240. Where the exact-set
rule fires (most runs at one value, a few far off), the betting interval is far narrower than the exact interval:
0.036 against 0.652 at 240 runs. With rare low outliers below a majority near 1 it is wider than the bootstrap (0.038
against 0.016 at 240 runs), which there undercovers.

**At D5's $T = 20$** (agenticStats `validation/coverage/betting-widths-t20.md`, from `betting_widths_t20.py`; widths
seed 7, 40 draws per cell; the seed agenticStats' widths file labels "power: seed 11", 200 draws per shift; runs uniform on [0.4, 0.6], or Beta(2, 5) with SD
0.16), widths at 60 runs per setting are:
- pointwise 0.12 to 0.14;
- a difference 0.27 to 0.32, against 0.04 to 0.11 for a normal-approximation interval;
- the band, at $\gamma/20$ per turn, 0.19 to 0.22;
- the difference band, at $\gamma/40$ per setting and turn, 0.42 to 0.47.

At 240 runs these fall to about 0.03 to 0.05, 0.08 to 0.12, 0.06 to 0.08 and 0.12 to 0.17. The file notes that
setting b was clipped, so for the Beta shape the true shift is slightly below the grid value.

**Width and detectable differences** (measured in the same file, 200 draws per shift, a shifted copy of the same shape). At about 60 runs per
setting the difference interval's half-width is 0.14 to 0.16 per turn and 0.21 to 0.24 across the band. The smallest true
difference whose interval excludes zero in 80% of draws is 0.17 to 0.20 per turn, and 0.28 to 0.31 at a band turn's
level. At 240 runs these are 0.05 to 0.08 and 0.08 to 0.11. A difference interval that contains zero is not read as
evidence of no difference. Beside it, the application reports the interval's width and the smallest difference whose
interval excludes zero in 80% of draws at its run counts.

**Betting for all** (decided by James Caton as operator, 1 December 2026, relayed by agenticStats; pending the co-authors' review, like every rule here). The betting interval is the reported interval for $A$ and $D$
alike, under one rule. Its cost is largest for $D$. In D5's synthetic coverage designs (baseAgent's run-4 notes,
`Projects/AgenticCapital/experiment1/exploratory/within-period-speed/coverage/d5-coverage.run4-notes.md` at
baseAgent's `7ca667b3`, the merge of PR #574 on `dev/main`; synthetic designs, not Experiment 1 outcomes), the betting width as a multiple of the
existing interval's width is, as a median with its range over cells: R1 6.8× (1.7–39); R2 21× (4.6–72); a
difference in $A$ 11× (4.6–48); a difference in $D$ 21× (13–45); R5's band 5.7× (1.6–34); the difference band
6.1× (1.9–21). $D$ is hit hardest because the betting interval works on $D$'s defined range,
$[(T - 1)L/T,\ (T - 1)/T]$, which is about 0.95 wide when $L = 0$ (at $T = 20$), while $D$'s run values vary
little, so the existing interval is narrow. These ratios differ from agenticStats' synthetic table above: its 8.2× for a
difference in $D$ is at 60 runs, while D5's 21× is a median over 60 to 1,000 runs. baseAgent's inference is that the
difference arises mainly because D5's run values vary less, so the bootstrap interval beside it is narrower; $T$
differs too, but the range changes little (0.875 at $T = 8$, 0.95 at $T = 20$). A $D$ difference interval that contains zero is uninformative, not evidence of no
difference.

## 6. What D3 and D4 build

**Built in D3, with tests:**
- path construction from per-turn trades;
- the menu computations: feasible pairs, structural zeros by turn, $L$ (a minimum over feasible sets) and $M^{*}$ (a
  maximum), which R1 and R2 need where losses are possible, and R4, R6 and R7 need everywhere;
- $A$ and $D$; $\tau$ and $\kappa$ (with "never");
- the run-clustered bootstrap for run-level means and their differences;
- pointwise intervals for $\bar E(t)$ and for a difference path;
- the sup-t band and the difference band (§3.3), from the run-clustered bootstrap;
- the logit discrete-time hazard with bin intercepts and the bin rule of §3.1, its independence GEE fit, and its
  run-clustered bootstrap, on the probability scale for the intervals and on the logit scale for the GEE check;
- Kaplan–Meier for truly censored data [@kaplan1958].

**Added after D3**, on agenticStats' branch `feat/wps-zero-se-exact` (proposed, revision 14): the exact interval at
constant and exact sets (§5.1, §5.2), and the betting interval (`agenticstats.inference.betting_ci`, ast:0017; §5.3).

**Not built:** the decision-opportunity clock and the acceptance probability (§3.5); the route-specific hazard and
the turn-level count model (§3.2); the wild cluster bootstrap (§3.2).

**D4** adds one catalogue entry per method built, with the status rules of plan §6 unchanged.

## 7. Open for the authors

1. Review of every *proposed* choice by John Schuler and Kevin Vallier, and by James Caton of those this draft made
   (the status note above).
2. Question 4 (a confirmatory registration), which this note does not decide.
3. The bin rule (§3.1): merging forward, with the tail merged backward, is a choice; pooling all late turns into one
   bin is an alternative.
4. The stopping turn (§3.1): leaving it out is a choice; plan §3.4 also allows fitting it separately.
5. The passive route alone (§3.2): whether to report trades by a standing quote as their own hazard.
6. A period's stop ends every untraded trader's risk. Where every stop is checked at the end of a turn, the stop
   ends follow-up between turns, and R6's cause-specific hazard is the same whether the stop is read as the end of
   follow-up or as a competing event; what remains open is whether to add a cumulative-incidence summary of trading,
   with the stop as a competing event. Where a stop can fall partway through a turn, how the stopping turn is treated
   changes R6 (§3.1; item 4).
7. A paired design for comparisons whose settings share seeds (§1, Comparisons): a shared random stream, a paired
   version of the difference band (§3.3), equal run counts, and its own coverage check.
8. The rules of revision 14: the betting interval as the reported interval (§1, §5.3), with $c = 1/2$; the exact
   interval at constant and exact sets (§5.1, §5.2), with the share $1/10$ of $\gamma$ and $D_{\min} = 10$; the
   minimum of 10 runs for a bootstrap interval (§2, "Few runs"); R5 reported for each value of $P$ (§2); and the rule
   for $P'$ (§2, "Truncated runs"). From revision 15: the key format and the drift check's seed (§5.3, §1), and
   pinning $L$ to D3's function (§5.1). From revision 16: one key per path, the benchmark key's configuration
   field, the language-model order, and the label "conditional-mean condition unchecked". From revision 17: the
   benchmark key's own `config=`, the tie-breaks for which setting is a, and the drift check's label, worded "checked
   for linear launch-order drift only" in revision 18. From revision 18: one benchmark setting per configuration, each
   reported; comparisons with a benchmark that has no records under the setting's configuration not made; benchmarks
   compared only within one configuration. From revision 19: a language-model setting's configuration fixed by its
   model's mapping and confirmed from run-time evidence, with a stop on runs of any cell under another configuration
   and on more than one configuration for the model; rows of one benchmark under different configurations not
   compared, even informally; the `config=` tie-break between two benchmarks struck, as unneeded; the drift check's
   resampling, its zero-end rule and R1's check for paths; the small-sample false-flag rates, reported in R7. From
   revision 20: the mapping in a commit pushed before any path is read, and a mapping limited to a subset of a
   model's runs, runs not placed in it left out and counted; the label "configuration unconfirmed", counted in R7 by cell, where the configuration evidence is
   absent or does not confirm a cell, with what confirms a cell and each cell's status fixed in the keys commit; a stop
   on a configuration that matches no mapped file; the not-run cases of the drift check decided before the function
   is called; the drift-check function's agenticStats commit recorded with the keys; the false-flag rates limited to
   $B = 399$ and $\beta = 0.05$. From revision 21: the subset applied before the stops, which concern analysed runs
   only, with left-out runs still examined and their configurations reported; the subset's definition, source field
   and placement rule fixed in the mapping commit or a later one marked as a dated deviation, not by configuration
   alone and reading no field the configuration evidence reads, with left-out runs listed by identifier in the keys
   commit, and no run analysed where membership is not recorded; the mapping, the confirmation, the stops, the
   evidence files' SHA-256 and the launch-time field in the pushed plan before any of the application's language-model
   turn-path files is read; a stop condition met at any time stopping the analysis; a cell's status never raised after
   the keys commit, and lowered only by a dated deviation; the one R7 wording for runs left out of a subset; the drift
   check not run with more than one candidate launch-time field (replaced in revision 22), each not-run decision recorded in the keys commit, an
   error from the function stopping the analysis, the function-commit rule marked proposed, and the false-flag rates'
   $B$ stated where the application's differs; the stop governing where evidence both weakens a cell's confirmation
   and meets a stop condition; the span route closed with no launch-time field or more than one (replaced in revision
   22). From revision 22:
   the term "language-model turn-path file", whose reads count and how the first read is recorded; the placement
   rule's stated field list, the membership field written at a run's start allowed; no subset set from the
   configuration, and R7's run-by-run coincidence; the rejected placement rules listed in the dated deviation; R1 and
   R2 over all runs of a subset model, labelled "configuration mixed or unconfirmed", in no comparison; none of a
   model's runs analysed where membership is recorded for some runs only; the evidence files' SHA-256, the membership
   source's included, recomputed at analysis time with a stop on a mismatch; the confirmation check run before the
   first language-model turn-path read; a stop recorded as a stop event; a stopped model not resumed; the drift function's errors
   listed by example, too few usable resamples reported as not run; the deadline over any report derived from a
   language-model turn-path file; the launch-time field named in the plan, the candidate-rule option dropped, and
   the check not run where the named field is missing or unparsable; "(or 'not shown')" in R7; after the first read,
   no change to the mapping, subset, placement rule and field list, evidence files and their SHA-256, launch-time
   field or confirmation check, a model "not analysed" only through a stop event, and any other set-aside reported in
   full and labelled; a stop ending its model's analysis only, and binding later applications on the same runs; each
   cell's status pushed before the first read, the keys commit only lowering it; the SHA-256 of the bytes read (replaced in revision 23), and no
   evidence file named before it is committed; the membership field's code cited, a default counted as not recorded. From revision 23: a read of a language-model run journal counted, a run of the writer that reports only its checks not
   counted, the first read's evidence taken from the remote's push time and marked self-reported, and the
   record of reads to date (status note); after the read, a configuration stop or a lowered status resting only
   on the locked evidence files; a later plan on a stopped model given no fresh deadline; evidence files hashed as stored at the
   pinned commit; what the membership field leaves exposed stated; "cannot be parsed" defined by the drift-check
   function's rule and screened before the first read; too few usable resamples "practically" impossible, the
   function's `RuntimeError` caught for that case only; range holds counted in R7, a hold still open at reporting a
   stop event, and a correction ending a hold applied to every setting with its diff cited; revision 21's "correction
   and any re-run" clause after a stop deleted; the writer's run exempt only when pinned, unmodified and successful,
   a failed run, any value shown, a debugging look and a re-run counted, and import, release validation and display
   counted as reads; the label "fixed before the first recorded counted read", its end states, and "don't know" left
   not excluded; a stop born from a range hold ending its setting only, every correction applied to every setting with
   the rows before it reported, and a correction that drops a run or changes its data a stop event; the launch-time screen run per setting, with the repeated-pair check, on the function's Python version. From revision
   24: the November journal reads stated as falling before a start chosen with them known, and named in the label;
   only an unqualified, dated, written "none" ending the label; a report written from a journal read made on or after 3 December counted; the writer's console output quoted, its console log and output hashes committed, and every run dated; a
   dated marker commit pushed before the first read; the analysed bytes exactly those hashed, an LFS pointer an error;
   the repeated-pair screen on parsed values, its Python version pushed with it; R1 and R2 over in-range runs for a range hold; data corrections limited to re-reading a run's record, and other data changes a model-scoped
   stop; reports written from the November journal reads outcome knowledge, not counted reads; the range-hold set fixed
   when the hold is raised and its rows reported whatever the end state; no definition of a counted read in force in
   November stated; the question to the authors reworded. From revision 25: the question covering any report derived
   from a turn-path file and the November reports; a data-change stop reporting the pre-change rows, labelled, and on
   a benchmark ending that benchmark's settings and the comparisons they enter; the range-hold rows excepted from "no statistic"; a new analysis of the
   November extracts counted; a run with no committed console log counted as failed; only the first marker counted,
   carrying the keys' SHA-256 if recorded; the screen catching `launch_index`'s error; the pinned evidence for a
   re-read named; Kevin Vallier's run of the writer recorded as reported, its status undetermined until 10 December; the folder-based
   cohort adopted by dated deviation, checked by run identifier, its all-runs rows not producible; a held setting's
   data-change stop reporting all its rows and a set-aside-and-stopped model labelled with the stop; each opening of
   a November report noted; the cohort-mismatch stop; revision 23's and 24's rulings cited by commit; the deadline
   dated to revision 20. From revision 26: the folder-based cohort checked against a pushed reference list of run
   identifiers and the start-record cohort, limited to the two models and that run, and void if the run is ruled
   failed; the weakened safeguard stated; a benchmark data-change stop reporting its comparisons' rows on the
   pre-change data; a turn-path error corrected only by a new dated run of the pinned writer; a dated written statement asked of the writer's runner; the re-run replacing a damaged copy (revision 27's pass 2,
   B2-27 and B3-27) and its §5.3 exception; run counts per folder; "AI-assistant session". From revision 27: the
   reference list pushed before any model's journals or written files are opened, checked before the first read
   against the released run records (metadata only) and at analysis time against each file's run identifiers; the
   exception extended to a re-run passing both checks; the list and check said to guard membership, not the choice
   of cohort; a re-run allowed only where the stored copy's hash differs, by the journals' holder only, and a re-run
   failing the hash a counted read; the writer's determinism asserted, not tested; console logs committed on
   receipt, delays in R7; every correction listed in R7 with its trigger and date; the D2 status note records Kevin
   Vallier's run record as committed (`ef40a188`), so revision 27 recorded baseAgent's assessment that his run was the
   writing of the files. From revision 28: the status remains baseAgent's assessment, adopted by James Caton and pending
   review; agenticStats' concurrence on the committed record rests on self-report. Kevin Vallier's 4 December acceptance
   was relayed by James Caton in `agenticStats`' session (not independently authenticated) and did not establish
   acceptance of revision 28/29. On 6 December 2026 Kevin Vallier sent a dated written reply (self-reported; sent via his
   Claude with his stated review and approval) stating he accepts the 3 December run assessment, has not read any
   language-model run journal, turn-path file, or report derived from one, and attaching a redacted copy (`.md` and
   `.jsonl`) of the 3 December 00:27 to 4 December 09:09 CET session transcript (not yet committed to baseAgent). The dated
   statement is received and self-reported. The AI-assistant session opened no written files and saw only the console
   log, according to that statement. The 4 December start was chosen with the 3 December run known, and it exempts that
   run; that is a choice, not a finding. If the assessment is overturned, the run is a counted read dated 3 December, the
   folder-cohort adoption is void and the two analyses stop. Any author or agenticStats may challenge before the
   first counted read; under James Caton's 6 December 2026 ruling, the assessment stands only if all three authors
   (James Caton, Kevin Vallier, John Schuler) and agenticStats concur in writing before the first counted read,
   otherwise it is overturned. Kevin Vallier's 6 December 2026 counter-proposal (three authors decide together in writing;
   assessment stands if they cannot agree) is noted for the record; James Caton's fail-closed 6 December ruling governs.
   John Schuler's review remains open. The session transcript and commit are requested if they exist, nonblocking. The
   three facts weighing against the assessment are: the run was typed in an AI-assistant desktop app shell that the guard
   did not detect; the wrapper asked for the hash lines to be pasted into that session; and the assistant chose the
   wrapper inputs from the released `results/t51/README.md`, which is outcome knowledge. The exact allowed package output
   is, per model, the driver-identity line; `checks passed` with the output path; `CHECK_ONLY: stopping before reading the
   journals`; `{"written": <path>, "runs": <n>, "kind": <kind>}`; the written file's SHA-256 line; and the reminder to
   keep the file out of every repository. A wrapper may add only step headers and repeat hashes already printed by the
   package. From 4 December a writer run qualifies only outside an AI-assistant session or with its whole transcript
   committed; future runs must include a terminal recording or the whole session transcript with the run record,
   otherwise they are failed. In an AI-assistant session, a terminal recording alone does not satisfy the transcript
   condition; where only a terminal recording is submitted, "outside any AI-assistant session" still rests on
   self-report because the package guard did not detect an AI desktop shell. From revision 29 (6 December 2026): AA1–AA9
   from `agenticStats` PR #86 (`f8994c4c`) and Kevin Vallier's 6 December written reply are incorporated.
