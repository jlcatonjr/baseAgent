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

Status: 2 December 2026. The research plan is at revision 42, the method note (milestone D2) at revision 21 and the
recorded literature search (milestone D1b) at revision 9. All were prepared in baseAgent and handed to agenticStats.
D3 and D4 are merged (`53e11aaf`). The twenty-second handoff (D2 revision 21) answers agenticStats' audit of revision
21 (blocking items G1 to G4, notes G5 to G14): a model's subset is applied before the configuration stops, which
concern analysed runs only; the subset's definition, source field and placement rule are fixed in the pushed mapping
commit; a cell's status is never raised after the keys commit and is lowered only by a dated deviation; and the
mapping's first commit and the outcome knowledge held then are stated.
The betting interval is the reported interval, and the bootstrap and exact intervals are descriptive. See
`02-adversarial-conflict-audit.md`, which also lists the residual UNVERIFIED items. The baseAgent record that G11 of
the re-check of D2 revision 3 (2026-11-29) points to is committed on baseAgent's `dev/main` (`4c3fcb4f`). Every choice in D2 is *proposed*: the answers to plan §7, questions 1 to 3, are
James Caton's proposal; review by the other authors is not yet recorded, and question 4 stays open.
