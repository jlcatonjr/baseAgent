# within-period-speed

A methods research project: how to measure the **speed** at which a market realizes its gains *within* a trading
period, as distinct from the period's end efficiency, in repeated double-auction markets.

- `01-research-plan.src.md`: the problem, the candidate statistics, inference, validation and milestones.
- `03-method-note.src.md`: milestone D2, the method note: the chosen statistics, the questions the plan deferred to D2,
  and the conventions every application reports.
- `04-literature-search.src.md`: milestone D1b, the recorded literature search (terms, databases, dates, screening,
  results, limits); its raw API results and web queries are under `search/`.
- `analysis-plan.md`: the plan in agenticStats' template form, for the first application.
- `terminology/terms.json`: the project's term register (its index under `terminology/` is generated).
- `interpretation/interpretive-map.md`: the historical-setting register of the sources (added in agenticStats).
- `02-adversarial-conflict-audit.md`: the doubled citation and claim audit of D1, D2 and D1b, with the open findings.
- `references.bib`: generated from `references/bibliography.bib` by `tools/project_bib.py`.
- `01-research-plan.md`, `03-method-note.md` and `04-literature-search.md`: generated from the `.src.md` files by `tools/render_citations.py`.

It holds no project data. The motivating application, the Agentic Capital study, keeps its data in its own
repository and will cite this project's methods by agenticStats commit.

Status: 6 December 2026. The research plan is at revision 50, the method note (milestone D2) at revision 29 and the
recorded literature search (milestone D1b) at revision 9. Handoff 29 was merged on baseAgent `dev/main` (`5ab31eb5`,
PR #624); handoff 30 responds to `agenticStats`' merged PR #86 audit (`f8994c4c5dcebe1cd8372afe31d4a62fa7e396b2`), with
authors' review and acceptance of revision 30 pending. D3 and D4 are merged (`53e11aaf`). According to Kevin Vallier's dated statement (self-reported), he ran the
writer on 3 December with every check reported as passed; the files were reported as stored unopened. The package record says the console log, wrapper, dated statement and
five files' SHA-256 were committed on 4 December before the first read; that timing has not been independently verified. The dated statement is received and
self-reported. The run's status remains baseAgent's assessment, adopted by James Caton and pending review; agenticStats'
concurrence on the committed record rests on self-report. Kevin Vallier's 4 December acceptance was relayed by James
Caton in `agenticStats`' session (not independently authenticated) and does not establish acceptance of revision 30. On
6 December 2026 Kevin Vallier sent a dated written reply (self-reported; sent via his Claude with his stated review and
approval) stating he accepts the 3 December run assessment, has not read any language-model run journal, turn-path
file, or report derived from one, and attaching a redacted copy (`.md` and `.jsonl`) of the 3 December 00:27 to
4 December 09:09 CET session transcript (not yet committed to baseAgent). According to the statement, the AI-assistant session
opened no written files and saw only the console log; this does not establish that no other session or person opened
the files. If the assessment is overturned, the run is a counted read dated 3 December, the folder-cohort adoption
is void and the two analyses stop. Any author or agenticStats may challenge before the first counted read; under
James Caton's 6 December 2026 ruling, the assessment stands only if all three authors (James Caton, Kevin Vallier,
John Schuler) and agenticStats concur in writing before the first counted read, otherwise it is overturned. Kevin
Vallier's 6 December 2026 counter-proposal (three authors decide together in writing; assessment stands if they cannot
agree) is noted for the record; James Caton's fail-closed 6 December ruling governs. John
Schuler's review remains open. The session transcript and commit are requested if they exist (nonblocking). The
4 December start was chosen with the 3 December run known, and it exempts that run; that is a choice, not a finding.
Three facts weigh against the assessment: the run was typed in an AI-assistant desktop app shell that the package's
guard did not detect; the wrapper asked for the hash lines to be pasted into that session; and the assistant chose
the wrapper inputs from the released `results/t51/README.md`, which is outcome knowledge. A model's subset is applied before the configuration stops, which
concern analysed runs only. The subset's definition, source field and placement rule are fixed in the pushed mapping
commit, or in a later commit pushed before the first language-model turn-path read and marked as a dated deviation
(accepted by James Caton with safeguards): the rule reads only a stated list of fields with no outcome, the deviation
lists the rules rejected, and the model's R1 and R2 are also reported over all its runs ("not producible" for the two
models whose written files hold only one cohort). After that read nothing in
the mapping, subset or placement rule changes, and a model leaves the analysis only through a stop event; a stopped
model is not resumed, and the evidence files' SHA-256 are rechecked at analysis time. From revision 23 a read of a
language-model run journal also counts as a read. D2's status note records the reads to date: no counted read is recorded in the sources it names; no definition of a counted read was in force in November; two earlier journal reads by the
operator's scripts (7 and 8 November) would count under
the definition but fall before its start, 3 December, which was chosen with them known, so they are outcome knowledge; and reads by the other two authors
are not excluded and are to be asked about at their review. Until both answer, items fixed before the first read are
labelled "fixed after the operator's journal reads of 7 and 8 November, before the first recorded counted read". A pinned, unmodified, successful
run of the program that writes the turn-path files, reporting only its checks, is not a read; a failed run, a value
shown, a debugging look, a re-run after a failure (a re-run replacing a damaged copy excepted), an import, a release validation or a display is.
The betting interval is the reported interval, and the bootstrap and exact intervals are descriptive. See
`02-adversarial-conflict-audit.md`, which also lists the residual UNVERIFIED items. The baseAgent record that G11 of
the re-check of D2 revision 3 (2026-11-29) points to is committed on baseAgent's `dev/main` (`4c3fcb4f`). Every choice in D2 is *proposed*: the answers to plan §7, questions 1 to 3, are
James Caton's proposal; review by the other authors is not yet recorded, and question 4 stays open.
