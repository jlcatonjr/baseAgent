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

Status: 3 December 2026. The research plan is at revision 47, the method note (milestone D2) at revision 26 and the
recorded literature search (milestone D1b) at revision 9. All were prepared in baseAgent and handed to agenticStats.
D3 and D4 are merged (`53e11aaf`). The twenty-seventh handoff (D2 revision 26) answers agenticStats' audit of revision
26 (blocking items M1 to M5, notes M6 to M17). By Kevin Vallier's report, relayed by James Caton and not yet verified, he has run the writer
with every check passed; its files are stored unopened, and its status is undetermined until its console logs and the files' SHA-256
are committed: by 10 December, and before the first read, it is the writing of the files; otherwise it is a failed
run, a counted read dated 3 December, and the two models' folder-cohort adoption is void. A model's subset is applied before the configuration stops, which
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
shown, a debugging look, a re-run after a failure, an import, a release validation or a display is.
The betting interval is the reported interval, and the bootstrap and exact intervals are descriptive. See
`02-adversarial-conflict-audit.md`, which also lists the residual UNVERIFIED items. The baseAgent record that G11 of
the re-check of D2 revision 3 (2026-11-29) points to is committed on baseAgent's `dev/main` (`4c3fcb4f`). Every choice in D2 is *proposed*: the answers to plan §7, questions 1 to 3, are
James Caton's proposal; review by the other authors is not yet recorded, and question 4 stays open.
