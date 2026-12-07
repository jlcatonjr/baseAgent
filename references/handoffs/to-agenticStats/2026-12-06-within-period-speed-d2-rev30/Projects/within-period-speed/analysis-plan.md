# Analysis plan: within-period speed of convergence (first application: Agentic Capital, Experiment 1)

1. **Question and estimand.** Descriptive. The thresholds (50%, 80%, 90%, 95%), the error levels ($\beta = 0.05$ for each
   one-sided bound, $\gamma = 0.05$ for the band), the turn range for $A$ (all $T$ turns) and the treatment of markets
   where losses are possible (reported and flagged) are as the method note (D2, §2 and §3.4) proposes, and
   stay provisional until the authors' review of D2. The share of periods with $F_p \le 0$ is always reported. The question is how fast each trader type realizes a period's gains, for
   each language model and each benchmark, in each market setting. The estimands per setting are:
   - the mean time-weighted efficiency $A$ and delay loss $D$;
   - the distribution of turns to threshold of 50%, 80%, 90% and 95% of final gains ($\tau$);
   - the distribution of turns to threshold of 50%, 80%, 90% and 95% of maximum gains ($\kappa$), with "never" as
     its own outcome, and each period's attainable share $E^{*}$ (D2, §2), so that a "never" forced by the menus is
     flagged unattainable;
   - the mean level path $\bar E(t)$, for each value of $P$ (D2, §2), reported with the betting band and pointwise
     betting intervals (D2, §1 and §5, "Betting interval"); shown beside them as descriptive, simultaneous sup-t bands from the run-level bootstrap at error level $\gamma$
     (nominal simultaneous coverage $1 - \gamma$; D1b records the source's bootstrap band as asymptotically equivalent to its sup-t band when the bootstrap is valid and the bootstrap standard errors are consistent), built as D1b records (`04-literature-search.md`; the source read in its working-paper version), with pointwise
     intervals reported beside it, labelled pointwise (D2, §1, R5); for a comparison, the difference path, with the betting difference band reported and the sup-t difference band
     (D2, §3.3) beside it as descriptive;
   - the trade-arrival hazard by turn bin (D2, §3.1), per trader at risk, with buyers and sellers modelled separately;
   - the decision-opportunity clock (turns to threshold counted in opportunities, and the acceptance probability by
     role) is not an estimand: the method note (D2, §3.5) does not build it. If the project computes it, it is
     labelled descriptive and used for turns to threshold only where losses are impossible.

   The plan makes no causal claim (`practice/causal-language.md`).
2. **Data.** These stay in the project's repository and are never copied here (agenticStats `CLAUDE.md`, rule 1;
   `GUIDE.md`). Their provenance is recorded there under `practice/data-provenance.md`:
   - per-turn trades of every run, rebuilt from the run journals for the language-model arms;
   - for the benchmarks, a re-execution of the final comparator block's seeds with an event recorder. Each run is
     checked identical to the record by its stored trace hash.
3. **Methods.** As chosen in the method note (D2). Each method is used only once its agenticStats entry is at least
   `unit-tested`. Where the research plan's section 5 checks it against two independent implementations (the
   hazard's logit fit (coefficients and model-based standard errors), its GEE fit (coefficients and sandwich standard
   errors), and Kaplan–Meier for truly censored data), the entry must be at
   least `cross-implemented`. The cluster bootstrap has one independent implementation in section 5 and is held to
   `unit-tested`. `unit-tested` alone does not certify the
   section 5 checks. The conventions listed in each entry are reported (`practice/estimation-reporting.md`).
4. **Inference.**
   - The run is the resampling unit (cluster bootstrap).
   - The reported interval for R1, R2, their differences, R5's pointwise intervals and the bands is the betting
     interval (D2, §1 and §5, "Betting interval"); the bootstrap interval, or the exact interval at an exact set, is
     shown beside it as descriptive, and the bounded-mean bound is shown after it. The betting order is derived from a
     seed and the setting's key (D2, §5.3; proposed). A setting's seed is the first 8 bytes of SHA-256(UTF-8
     `wps-betting|` + the setting's key), read as a big-endian unsigned integer, the key's fields being, in order: model
     (the record's `model.slug` for a language-model setting; for a benchmark, its comparator name as listed below);
     cell (the record's top-level `cell` for a language-model setting; for a benchmark, the world's name as the
     configuration records it under `worlds`: `symmetric`, `steep` or `lopsided`); statistic; for a benchmark only,
     `config=<basename>`, the basename of the configuration file the benchmark's own records were made under (one of
     `experiment1_v16.json`, `experiment1_v19.json`, `experiment1_v20.json` or `experiment1_v22.json`, the files
     D5-PLAN at baseAgent `7b4e4ab6` §1 names); `P=<n>` (or `Pprime=<n>` in a prefix comparison), `<n>` a
     decimal integer with no sign and no leading zeros. A benchmark's own R1, R2 and R5 rows use its own key, and one
     benchmark and world in one configuration has one key, whichever comparison it enters; where one benchmark and
     world has records under several configurations, each configuration's records form a separate setting with its own
     key, and all are reported, none chosen. A language-model setting is compared only with the benchmark records made
     under its own configuration, which is the one D5-PLAN `7b4e4ab6` §1 maps its model to. The mapping, with its
     restriction of a model to one cohort, was first fixed in D5-PLAN at `896adbfe` (2026-11-30T04:00:22Z); by baseAgent's record, by then it had read the run-level records and `MODEL_STATE.json` files listed in the input
     manifest of its review-response package (as released by 8 November 2026; `41b4ef69`), had made that package
     and, by its daily summary of 28 November, the period audit (first committed in `ee422a0f`, 2026-11-30T04:08Z,
     after `896adbfe`; it measured within-period price convergence from the price dispersion at the start and end
     of each period, and period-1 against later-period splits, from the released run-level records' summary
     measures, the controls' per-period records, the code, the configuration and the specification; those measures
     carry some within-period order, so the turn-path deadline protects less than its wording might suggest), and
     had read no language-model turn-path file; it read the manuscript on 30 November, after `896adbfe` (D2, revision 20's deviation line). That the
     mapping was pushed before any language-model turn-path file was read shows only that; it is not evidence that the
     mapping was made without knowledge of the run-level outcomes. Both commits are pushed. D5's language-model
     settings are the T51 models, so every D5 language-model turn-path file is a T51 language-model turn-path file, and
     "any T51 language-model turn-path file" below is D2's "the application's first language-model turn-path read".
     The reads that count are those of baseAgent, agenticStats, the authors and the operator's scripts, of any such
     file or any report derived from one (D2, §5.3). From 3 December 2026 a read of a T51 language-model run
     journal also counts, and a pinned, unmodified, successful run of the writer that reports only its own checks does
     not; a failed run, a value shown, a debugging look at a journal, a re-run after a failure (a re-run by the journals' holder replacing a
     damaged copy excepted, D2 §5, the $L$ row), an import, a release
     validation and a display do (D2, §5.3). So "before any T51 language-model turn-path file is read" below means
     before the first counted read, a journal read included. As of 3 December 2026 no counted read is recorded in the sources D2's status note names ("The record of
     counted reads"), and until Kevin Vallier's run of 3 December no T51 language-model turn-path file was recorded as
     written in them; that does not show that none happened elsewhere. It records two earlier journal reads by the operator's scripts, on 7 November
     (`b36d36e5`) and 8 November 2026 (the review-response package, `41b4ef69`), whose outputs have no turn index and
     which would count under D2's definition but fall before its start
     (3 December 2026), chosen by James Caton with both known; no definition of a counted read was in force in
     November, so they are outcome knowledge, not counted reads; a report written from a journal read on or after that start counts,
     and a new analysis of the data those reads extracted counts; each opening of a November report before the first
     read is noted in the ledger; the reports
     written from the November reads (the menu-order report of 30 November, the decision-level analysis of 7 November and the review-response package of 8 November) are outcome knowledge; and that reads by John Schuler or Kevin Vallier outside
     baseAgent's record are not excluded, and each is asked about them at their review. Kevin Vallier is also asked for a dated written statement covering every run and attempt, any before 3
     December included, and every opening of the files by any means, with the files' timestamps (self-reported), and each author whether they read a language-model run journal, a turn-path file or any report derived from one, or a report written from a journal read made on or after 3 December, or the November reports. By Kevin Vallier's report (self-reported; run record committed), he ran the
     writer on 3 December for the five T51 models, each in its run checkout and configuration, with every check
     passed; for two models it read only the top folder of the model's results, so their files hold one cohort's runs. James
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
     R7 (D2 status note). That note reports that the console log, wrapper, dated statement and five files' SHA-256 were
     committed on 4 December before the first read (baseAgent `ef40a188`, PR #613); that timing is not independently
     verified here. By baseAgent's assessment of 4 December, adopted by James Caton and pending review, the run is the
     writing of the files, not a counted read. The dated statement is already received and is self-reported.
     agenticStats' concurrence on the committed record rests explicitly on self-report; agenticStats did not
     independently verify the time window or contents of baseAgent commit `ef40a188`. Kevin Vallier's 4 December
     acceptance was relayed by James Caton in `agenticStats`' session (not independently authenticated) and does not
     establish acceptance of revision 30. On 6 December 2026 Kevin Vallier sent a dated written reply (self-reported; sent
     via his Claude with his stated review and approval) confirming in his own words that he accepts the 3 December run
     assessment, has not read any language-model run journal, turn-path file, or report derived from one, and attaching
     a redacted copy (`.md` and `.jsonl`) of the 3 December 00:27 to 4 December 09:09 CET session transcript (other
     email addresses, file paths, and one unrelated line masked; later unrelated part and raw copy of the 3 December email
     draft holding encoded files left out, with Kevin stating the model never saw or opened it; not yet committed to
     baseAgent). According to the statement, the AI-assistant session opened no written files
     and saw only the console log; this does not establish that no other session or person opened the files. If the
     assessment is overturned, the run is a counted read dated 3 December, the folder-cohort adoption is void and
     the two analyses stop. Any author or agenticStats may challenge the assessment before the first counted read;
     under James Caton's 6 December 2026 ruling, the assessment stands only if all three authors (James Caton, Kevin
     Vallier, John Schuler) and agenticStats concur in writing before the first counted read, otherwise it is
     overturned. Kevin Vallier's 6 December 2026 counter-proposal (three authors decide together in writing; assessment
     stands if they cannot agree) is noted for the record; James Caton's fail-closed 6 December ruling governs. John
     Schuler's review remains open. Request the session transcript and commit if it exists (nonblocking).
     The 4 December start was chosen with the 3 December run known, and it exempts that run; that is a choice, not
     a finding. Three facts weigh against the assessment: the run was typed in an AI-assistant desktop app shell
     that the package's guard did not detect; the wrapper asked for the hash lines to be pasted into that session;
     and the assistant chose the wrapper inputs from the released `results/t51/README.md`, which is outcome knowledge.
     From 4 December a writer run qualifies only outside any AI-assistant session or with its whole transcript
     committed (D2, §5.3 and status note). For each future writer run, commit a terminal recording or the whole
     session transcript with the run record, otherwise treat the run as failed; if it occurred in an AI-assistant
     session, the whole transcript must be committed to satisfy the session rule, and a terminal recording alone
     does not satisfy it; where only a terminal recording is submitted, "outside any AI-assistant session" still rests
     on self-report because the package guard did not detect an AI desktop shell. The files were reported as stored unopened. Until both have answered, every item this plan fixes
     before the first read is labelled "fixed after the operator's journal reads of 7 and 8 November, before the first recorded counted read"; if both answer
     "none", each unqualified, dated and in writing, it becomes "fixed after the operator's journal reads of 7 and 8 November, before the first counted read"; any
     other answer, or none, leaves it so for good; a reported read that
     counts relabels every item fixed after it, and a reported journal read from before 3 December is outcome
     knowledge and relabels nothing (D2, status note). agenticStats reports, by its own account, that as of 3 December 2026 it had read
     no turn-path file or journal. The
     baseAgent reports its session read, the menu-order report among them, are derived from no turn-path file: none was recorded as written in the sources D2's status note names until
     Kevin Vallier's run of 3 December, and its files were reported stored unopened; the menu-order report's role counts come from the 8 November package's journal read. The
     first read is to be recorded in the ledger, its evidence the push time the remote records for the first dated marker commit, pushed immediately before it
     and carrying the plan's SHA-256 (and the keys', if recorded), kept with the entry, and the record is self-reported (D2, §5.3). The benchmarks' control paths were written and checked
     by the operator's script on 29 November, before `7b4e4ab6`; they are not language-model turn-path files, and
     their configurations are named by their comparator blocks (D2, §5.3). A language-model setting's key has no
     `config=` field. Where that section maps a model for one cohort only, D5-PLAN does not yet fix the cohort's
     definition, the source and field that record a run's membership, or the rule that places a run in it. They are to
     be added to D5-PLAN, in a pushed commit marked as a dated deviation that lists the placement rules considered and
     rejected, before any T51 language-model turn-path file is read; they will be chosen with Experiment 1's run-level
     outcomes in view, since baseAgent has read the released run-level records since 8 November. The placement rule reads only the fields on a list D5-PLAN states, which may hold only the run identifier, the
     launch time, the run record's `cohort` field and membership recorded in the approval record; no outcome and
     nothing derived from turn paths (D2, §5.3). `cohort` is a counter the runner advances only when the operator
     starts a new cohort (after a halt or a code correction, withdrawing the screen and the approved plan;
     `baseagent/production/llm_runner.py`, `_new_cohort` and `result_record`, as read by baseAgent on its
     `dev/main`, the file last changed at `2496cd2b`; unverified by agenticStats); it is not computed from the
     configuration, though in T51 each new cohort went with a configuration change, so the run-by-run coincidence in R7 is expected. James Caton's ruling (2
     December 2026, baseAgent's session; confirmed in agenticStats' session on 3 December) admits `cohort` on that
     ground. What it leaves exposed is which cohort value forms each model's subset: it is chosen with the
     configuration and the run-level outcomes in view, and is guarded only by the rejected rules listed and the all-runs rows (D2, §5.3). For the two models whose files hold only the subset (status note), the all-runs rows are not producible, so the choice there is guarded only by the reference list of run identifiers, the start-record cohort check and the rejected rules listed (the list and the check guard membership, not the choice of cohort: the list copies what the top folder holds, from records read since 8 November). D5-PLAN cites the code and commit of each model's run checkout that wrote it. The result record shows `cohort` as 1 where the run's start record carries none, so a run's membership counts as
     recorded only where its start record itself carries `cohort`; otherwise it is not recorded, and by the rule
     below a model with any such run has none of its runs analysed. The
     cohort is not to be defined by configuration alone, nor by any field set from the configuration, and its
     placement rule is to read no field that the configuration evidence reads. The membership source is an evidence
     file. Runs left out because the named source does not place them in the cohort (the subset D2 names) are left
     out before the keys are recorded, listed by run identifier in the keys commit with the configuration the
     evidence shows for each (or "not shown" where it shows none), and counted in R7, and only the cohort's runs are
     analysed. If that source does not record membership, or records it for some of the model's runs and not others,
     none of that model's runs is analysed, and this is counted in R7 (D2, §5.3). Every analysed model limited to a
     cohort also has R1 and R2 reported over all its runs, labelled "configuration mixed or unconfirmed", in no
     comparison, except for the two models whose written turn-path files hold only the subset from Kevin Vallier's run of 3
     December, or from a re-run replacing a damaged copy that passes both checks (status note; D2, §5, the $L$ row), where these rows are "not producible" and counted in R7; runs left out are still examined, and their configurations and the run-by-run coincidence are reported from the released run records and the configuration evidence, which need no turn-path file; and R7 reports run by run whether the cohort and the configuration evidence coincide. The cohort is
     applied first: the stops below concern the analysed runs only; runs left out are still examined, and their
     configurations reported, but do not stop the analysis. The run-time evidence is D5's check of each model's
     approval record and `MODEL_STATE.json`, run before any T51 language-model turn-path file is read, which is to
     stop if it shows any of the model's analysed runs, in any cell, under another configuration, or more than one
     configuration among the model's analysed runs, or names, for an analysed run, a configuration that matches none
     of the four files. Not yet in place, besides the cohort items above: D5's per-cell confirmation, not yet shown to
     be possible from those records; its stop on more than one configuration and its stop on an unrecognised
     configuration, proposed here, not yet in D5's plan; and the SHA-256 of each evidence file, the membership source
     included, with the repository and commit each is read from (an evidence file with no pushed commit cannot be named
     until it is committed); and each cell's status. All of these are to be in D5's pushed plan, and the check
     run, before any T51 language-model turn-path file is read (D2, §5.3); at analysis time each evidence file's bytes are taken from its pinned commit
     (`git cat-file blob`), hashed and analysed exactly as hashed, a mismatch stops the analysis, and a Git LFS pointer
     is an error. The launch-time field is the `wall` time of the run record's
     first `sessions` entry, which must be of `kind` `start`; where the first entry is of another kind, the field is
     missing for that run (the runner's session record when the run began, a number of seconds since the epoch written
     by `time.time()`; the record's `published` time is when its result was published, not its launch). The field
     "cannot be parsed" when the drift-check function's own rule for launch times rejects it (all finite numbers, all
     datetimes, or all ISO 8601 strings read by `datetime.fromisoformat`, a trailing `Z` read as UTC, with every time
     zoned or none; D2, §1). D5 screens the field, setting by setting, by that rule and for a repeated (launch time, run seed) pair on the parsed values
     (the function's `launch_index`, whose `ValueError` the screen catches, listing the repeated pairs itself), before any T51 language-model turn-path read, on the Python version the function
     will run on, and pushes that version with the result (the pairs found, or
     "none") in its plan; a setting whose field fails the
     screen gets "not run" for the drift check and its span route closed, and an error the function raises on a
     field that passed stops the analysis. A cell is confirmed only if the evidence
     records each analysed run's configuration, or the cell's configuration over a dated span covering every analysed
     run's launch time, read from that field; if that field is missing or cannot be parsed for any analysed run, the span route is closed. Where
     the evidence is absent, or does not confirm a cell, the analysis goes on under the mapping, and the model's
     settings in the cells not confirmed, and every comparison they enter, are labelled "configuration unconfirmed"
     and counted in R7, by cell. Each cell's status is pushed before the first read and recorded again with the keys, before any statistic is
     computed; the keys commit may only lower it. A
     stop condition met at any time, before or after the keys commit, stops the analysis, with no choice, and is
     recorded as a stop event, and where evidence both weakens a cell's confirmation and meets a stop condition, the
     stop governs; after the keys commit a status is never raised, and evidence that only weakens a cell's
     confirmation lowers it to "configuration unconfirmed" by a dated deviation. A stop on a model's configuration evidence, its membership source or an evidence file's SHA-256 that concerns one
     model ends that model's analysis, and the other models go on; a stop a range hold becomes ends that setting and
     the comparisons it enters, or the model where its cause lies in a model-wide locked item (below); a stop raised by a data change other than re-reading a run's record ends that model's analysis and reports its pre-change rows, labelled (for a benchmark, it ends that benchmark's settings in every configuration and every comparison they enter, and reports every pre-registered row of those settings and comparisons computed on the pre-change data, labelled with the stop event, in no further comparison); a cohort-mismatch stop ends
     that model's analysis; every other stop in this plan (a key field, an
     unlisted folder, a drift-function error, a `config_sha256` mismatch) ends the analysis of every setting (D2,
     status note). After the first T51
     language-model turn-path read, none of these changes: the mapping, the cohort, its placement rule and field
     list, the evidence files and their SHA-256, the launch-time field and the confirmation check. A model then
     becomes "not analysed" only through a stop event; any other set-aside by dated deviation still reports its
     full pre-registered rows, labelled "set aside by dated deviation (<date>)", and counted in R7. A stopped
     model is not resumed, and any later application on the same runs cites the stop event (D2, status note and
     §5.3; proposed). The `config_sha256` stop below is D5's own, not a D2 rule. A T51 result records no configuration hash, so the turn-path file's top-level
     `config_sha256`, which must also equal the mapped configuration file's SHA-256 or the analysis stops, attests
     only the configuration the file was written with, not the one the runs were made under; each run's `trace_sha`
     binds a path to its run, not to a configuration. Where that configuration has no records of a benchmark, the
     comparison is not made and is counted (R7); two benchmark settings are compared only within one configuration
     (so no `config=` tie-break is needed), and rows of one benchmark under different configurations are not compared
     with each other, even informally (D2, §5.3). A path or difference path has one key (no band or pointwise
     field), and one call supplies its pointwise intervals, band and descriptive band. No field may contain `|`, or
     the analysis stops. Model and cell are copied verbatim
     and must be constant across the setting's runs, or the analysis stops; a language-model record's
     `manifest.model.slug` and `manifest.cell` must equal `model.slug` and `cell`, or the analysis stops; the
     fields are joined by `|` with no spaces, in D2's case (for example `<model>|<cell>|R1|P=<n>`). A comparison passes one seed to the
     library's difference functions, the same derivation applied to its key `<key of a>|minus|<key of b>`, a being
     the language-model setting and b the benchmark (where both are benchmarks, a is the one first in the order below; where both are language-model settings,
     a is the model listed first in D5-PLAN `7b4e4ab6` §1, top to bottom; a model is identified by its results folder,
     `results/t51/<name>`, the name that section lists, and its key uses its records' `model.slug`, which carries a
     provider prefix; a setting whose folder is not listed stops the analysis; between two benchmarks with the same name,
     a is first in the world order `symmetric`, `steep`, `lopsided`; between two
     settings of the same model, a is the one whose cell D5-PLAN `7b4e4ab6` §2 lists first), and
     each setting still passes its own key. Benchmark (comparator) names and their order, as the key uses them: ZI-C,
     TAKE, ZIP, ZIP-posted, ZIP-tuned, GD, ZI-U (D5-PLAN `7b4e4ab6` §2's order). For a benchmark, the key's cell field is the
     world's name as the configuration records it under `worlds` (`symmetric`, `steep`, `lopsided`). R7 reports both D2's key and the library's `.key`. The descriptive bootstrap beside R1, R2 and their differences
     comes from the same `betting_mean` or `betting_mean_difference` call, from the same seed and key. The library derives each setting's order from the seed and
     `betting-order:` + that setting's key (`betting_ci.py`). No other seed, key or order is computed or reported,
     except a setting's order in each comparison it enters and the drift check's bootstrap (D2, §5.3). The
     keys are recorded in the project's repository (baseAgent), in a commit pushed before any statistic is computed, and
     this plan cites that commit; model names do not appear in this repository (the remote's PR timeline, copied into
     the ledger, is the evidence), saying whether outcomes had been read before then, and the interval is computed
     once, in that order. The analysis checks its runs for drift across launch order (proposed): the ordinary
     least-squares slope of each language-model setting's run values on launch index (a benchmark's records are re-executions with no launch order, so its drift check is reported as not run) ($1, \ldots, n$), with a run-level percentile
     bootstrap interval at level $\beta$ and the same $B$, launch index being the rank by the released records'
     launch-time field, named above (the first `sessions` entry's `wall`) and recorded with the keys in that baseAgent commit, ties ranked by run seed, ascending (if that
     field is missing or cannot be parsed for an analysed run, the check is reported as not run), the check's key being the checked statistic's key (R1 or R2) with `|drift` appended, and the bootstrap's seed derived from it by the betting
     rule (proposed; R5 takes the R1 verdict through $A$ and has no drift key; for a path the check is R1's check, with
     R1's drift key and seed, on each run's $A$; whole runs are resampled as (launch index, value) pairs, and an
     interval end equal to zero counts as containing zero); it is computed by `agenticstats.inference.drift_check.drift_check`,
     listed among ast:0017's implementations, whose tests are part of that entry's `unit-tested` evidence (item 3;
     agenticStats `main`, `42e3d9e`), its commit recorded with the keys (proposed); the cases in which it is not run
     are decided before the function is called, and each such decision is recorded in the keys commit; an error
     raised by the function (for example, on a field that passed the screen, a repeated launch time and seed pair,
     mixed time zones or a launch time it cannot parse; a $B$ below its minimum; a value that is not finite) stops the analysis and is not treated as "not
     run", except too few usable resamples, which practically cannot happen at 10 or more runs (a
     resample whose launch indices are all equal is unusable) and, if it happens, is caught as the function's
     `RuntimeError`, for that case only, reported as not run and counted in R7; if the interval excludes zero, the betting interval is
     labelled heuristic for that setting, and an interval that contains zero is not evidence of no drift; where the
     check ran and its interval contains zero, the rows are labelled "checked for linear launch-order drift only" (D2, §1). The check is
     run for R1 and R2 only, on the run-level values, and for paths on each run's mean level path over turns ($A$);
     its verdict applies to that statistic's betting rows and to R5 through $A$. Where it is not run, each betting
     row it would cover is labelled "conditional-mean condition unchecked" (D2, §1). Below 10 runs, or with the named launch-time field missing or unparsable for an analysed run, it is not run, and
     is reported as not run. Drift flags are reported as counts, not corrected, since some at level $\beta$ will be
     false by chance; beside them the application reports the measured false-flag rates (0.0875, 0.09 and 0.07 at 10,
     15 and 20 runs, from 400 seeded synthetic data sets of $n$ i.i.d. normal values for each run count $n$, one
     check each, standard error about 0.013 to 0.014; normal data only, at $B = 399$ and $\beta = 0.05$ only, and none
     measured at other run counts; D2, §1); where the analysis's $B$ is not 399, R7 says beside them that they were
     measured at $B = 399$. No bootstrap interval is shown for a setting with fewer than 10 analysed runs at the $P$
     concerned, or for a comparison in which either setting has fewer (D2, §2, "Few runs"): the analysis leaves out
     `MeanResult.bootstrap_interval`, the paths' `bootstrap_lo` and `bootstrap_hi`, and in such a comparison the
     whole descriptive `.interval`; this minimum does not apply
     to R6, which keeps its bootstrap and GEE check at any $n$.
   - The bounded-mean bound (ast:0009) is reported only for run-level means, within runs of equal $P$ (D2, §2). Where losses are possible, it is reported
     after rescaling to the worst-case range derived from the menus and the value and cost schedule ($L$, with $T$
     for delay loss), and the setting is flagged with its share of non-monotone paths (D2, §3.4; the research
     plan's section 4 also allows leaving such settings out of the bound).
   - Before any statistic, every $A_p$ and $D_p$ is checked against its range (D2, §5, the $L$ row; ends included, with
     a tolerance of 8 ulp; rescaled values are clamped to $[0, 1]$ within $8 \cdot 2^{-52}$). A value outside by more is a *range hold*, not a stop event: no statistic of that setting, or of any comparison
     involving it, is reported, other than the range-hold rows below, until the cause is found. The correction is a dated deviation (item 6) and may change
     code, but none of the items D2's status note locks after the first language-model turn-path read; if the cause is in a locked item, the hold becomes a stop event. Every range hold is counted in R7 with the values
     that raised it; a hold still open when the application reports becomes a stop event that ends that setting and the
     comparisons it enters, or the model's analysis where its cause lies in a locked item that applies to the whole
     model, such as the mapping; a run is in range when every $A_p$ and $D_p$ is within the tolerance; the setting's in-range set is fixed when the hold
     is raised, its run identifiers recorded in R7, and R1 and R2 over it are reported, labelled "range hold", in no
     comparison, whatever the hold's end state; where the stop is model-wide, no rows of the model are reported, except that a data-change stop ends the model's analysis and reports every pre-registered row of the model computed on the pre-change data, labelled with the stop event and counted in R7, as a set-aside's are (for a benchmark, it ends that benchmark's settings in every configuration and every comparison they enter, and reports every pre-registered row of those settings and comparisons computed on the pre-change data, labelled with the stop event, in no further comparison); a hold whose cause is found in a model-wide item thus loses its rows, which a hold left open keeps, and the record of each hold's dates in R7 shows how long it stayed open; any correction that ends a hold applies to every
     setting, cites its diff and reports each affected setting's rows from before it beside the corrected ones; the
     only data correction allowed is re-reading a run's own record from its pinned evidence, and no run is dropped or
     edited by hand; any other change to a run's data is a stop event that ends that model's analysis and reports its pre-change rows,
     labelled (for a benchmark, it ends that benchmark's settings in every configuration and every comparison they enter, and reports every pre-registered row of those settings and comparisons computed on the pre-change data, labelled with the stop event, in no further comparison; all of a held setting's rows, not the in-range set; a model both set aside and stopped is
     labelled with the stop event: baseAgent's pass 2, N2, proposed); the pinned evidence is the released `results/t51/<model>/runs.jsonl`, named by repository, commit and
     SHA-256 in D5-PLAN, and a re-parse with changed code is a code correction; an error traced to a turn-path file, which is written from journals in no repository, is corrected only by replacing a damaged copy, and only where the stored copy's SHA-256 differs from the committed hash (hashing is not a read): the journals' holder re-runs the same pinned writer, whose determinism is asserted from its code and not tested, as a new dated run with its own console log, and its output must reproduce the SHA-256 recorded for that file on 3 December (committed in
     baseAgent's daily summary of 3 December, `2ec2de02`, by hash only; where a file has no such committed hash, any
     change to it is a data-change stop); if it does, the stored copy is replaced and the error's cause is sought elsewhere, as a code correction or a data-change stop; if it does not, the journals or the writer changed, and that is a data-change stop and a counted read; for either of the two folder-cohort models the new run must pass the reference-list and start-record cohort checks again, inheriting the "not producible" exception if it does and stopping as a cohort mismatch if not; any other change to a turn-path file is a data-change stop (James Caton, 3 December 2026, in baseAgent's session) (D2, §5, the $L$ row).
     A value outside by less is clamped to the range. A setting whose analysed runs differ in $P$ reports its own R1,
     R2, the bound and R5 for each value of $P$ separately (D2, §2).
   - Each model is compared with each benchmark separately, and models are never pooled.
   - Every comparison is made at a value of $P$ both settings have, one for each shared value, each read on its own;
     runs at a value of $P$ the other setting lacks are left out and counted, and a comparison with no shared $P$ is not
     reported (D2, §2). A run that ended with fewer periods than its design is analysed at its realised $P$ and
     counted; no primary $P$ is named (D2, §2, recorded 29 November 2026, 23:00 local; 04:00Z on 30 November). Where the other setting has only the designed
     $P$, the comparison is complete-case at that $P$, and the truncated runs are counted beside it; before any statistic
     of any setting, the analysis establishes for every setting which runs are truncated and whether any executed run
     was not published. Where any compared run is truncated, the prefix comparison at $P'$, the smallest realised
     $P$ among the runs of the two settings compared, is reported, with the full-$P$ comparison among the untruncated
     runs beside it; neither leads, and both are descriptions; the worst-case bounds are not reported (D2, §2). It establishes from its execution records, named by commit or hash, whether
     any executed run was not published, counts such runs or reports "not established", naming the records examined
     and why they cannot settle it, and lists any replaced run with the reason (D2, §2). Any change, including one made
     after the authors' review or after data are read, is a dated deviation (item 6).
   - Everything is descriptive: the analysis claims no confirmatory verdict. Each bound is one-sided at error level $\beta$,
     reported on its own and not read as a family unless that is recorded in advance (D2, §4, item 2). If bounds, intervals or bands are read together, the split is equal unless weights, whose levels sum to at most
     $\beta$ (at most $\gamma$ for bands), are recorded with $m$; $m$ counts every one recorded, reported or not. The
     record is made here, in a commit pushed before any statistic of any setting the family involves (the remote's PR
     timeline, copied into the ledger, is the evidence), with the outcome knowledge held then (the files or commits read, as the analysis states them). Each interval belongs to at
     most one recorded family, or the overlap is disclosed beside every claim that uses it. Every
     recorded joint claim is reported, whatever its outcome. A joint claim not so recorded takes $m$ = every interval,
     bound and band this plan fixed before any statistic, across all tables, figures and settings (counting the
     claim's own members where the plan fixed none), or carries no level. Betting intervals read together take $\beta/m$, and bands $\gamma/m$ before the per-turn split (D2, §4,
     item 2). The descriptive bootstrap's resample minimum is met at the split level, $B' \ge 2m/\beta - 1$, and
     $B \ge 4m/\beta - 1$ for a difference; $\gamma$ is divided the same way for bands read together, with
     $B \ge \max(m/\gamma_s - 1,\ 2m/\beta - 1)$ where one $m$ covers both. $B$ is checked against these before any
     data are read (research plan, section 4; D2, §4, item 2 and §5).
5. **Validation.** Before use, the research plan's section 5 checks, with the checks the method note adds (D2, §3.6): synthetic recovery, cross-implementation,
   coverage, and the edge cases (periods with $F_p \le 0$, non-monotone paths, capped periods, a stop partway through a turn, early
   stopping, and periods that stop at turn 1, under either $T$ or $T_p$, which are kept), and the simultaneous coverage of the band for
   $\bar E(t)$ and of the difference band. The source gives no result for the difference band (D2, §3.6, item 6). The decision-opportunity clock is descriptive only
   (turns to threshold counted in opportunities, and the acceptance probability). It is not a robustness check on
   the turn-clock results. Where losses are impossible the two clocks agree, and opportunity counts are in different units. Where losses are possible,
   it is not used for $\tau$ or $\kappa$ (research plan, section 3). The method
   note (D2, §3.5) does not build them, so they never meet the item 3 rule and carry no catalogue status.
6. **Deviations.** Any departure from this plan is recorded with its reason, its date and the outcome knowledge held
   when it was made.
