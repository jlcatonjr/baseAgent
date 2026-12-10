# Review of the DAGs, 2026-10-12

Three reviews of the first build (20 graphs), and what changed. The revised build has 24 graphs; all pass the validator
and `--check`.

## @technical-validator (semantic check of the curated graphs against the code)

Every curated graph except A4 had at least one wrong or missing edge; the 9 spot-checked extracted edges were correct.

| Graph | Finding | Revision |
|---|---|---|
| A3 | The market does not mint its handle (the model does); caveats are carried by the handle and evaluated by the manager; Schelling wraps the LocaleView; a second backend reference exists in the production client; the model creates the manager | model → handle "creates", market → handle "is wrapped by"; caveat "is carried by" the handle and "is evaluated by" the manager; LocaleView labelled as wrapped; note on the client's reference; model → manager added |
| A4 | Port evidence too weak; Python does not mirror WIT signatures | Cites each port's trace emitter; edge relabelled "same capabilities; signatures diverge" with a note on the differences |
| M-ZI-period | Stop rule misworded; the inactive gate and the non-crossing branch missing | Reworded; both branches added |
| M-EXP1-period | Read happened before decide, not after; the expected transition is computed before the post; it is Run.run_period, not end_period, that stands in for the harness method; per-opportunity emits; quiet and turn-cap stops, the filled branch, the no-quote branch and the crossing settlement missing | Order corrected; nodes split and relabelled; the missing branches and stops added |
| M-EXP1-information | TAKE missing; ZIP learns from submission outcomes, not the book; my_fill gates every policy; the trade count feeds the prompt | TAKE added; ZIP's inputs corrected; a gate edge to every policy; trade count added; the valuation reaches policies through a precomputed menu (new node) |
| M-EXP1-provenance | Summaries come from run measures, not the stream; the final block is written by run_controls --final; the freeze gates the final runs; analysis reads the final block | Rebuilt. The acyclic check then exposed two conflated nodes, now split: development runs vs final runs, and the analysis code (hashed into the freeze) vs the confirmatory analysis |
| M-CDA-information | ScheduleView and the treatment conditions missing; public market state also feeds the prompt | Added |
| M-SCH-period | Recording happens once per tick, not after each move; the no-empties branch missing | Corrected |
| M-SUG-period | decide_markup, the Basic reservation check and the operator controller missing; conditional steps shown as unconditional | Added, each labelled with the switch it needs; each edge now cites its own line |
| M-AX-period | conditions() and the extensions step missing | Added |

## @adversarial (method)

Cleared conditionally on findings 1, 4, 5, 6 and 8; all addressed.

1. Excluding upward imports made the layering check vacuous → upward imports are now drawn (red, `violates`), cycles are
   computed before any exclusion, and the gallery says "acyclic after the disclosed exceptions".
2. Deferred-import classification and the `__init__` hub → classified by enclosing function; re-exports resolved.
3. Call-trace omissions not shown on the graphs → every call graph's legend lists what was dropped, folded and condensed;
   condensed nodes spanning layers get their own cluster.
4. M-EXP1-calls traced the pin but cited today's paths without anchors → anchors on every node; provenance records the
   pin, a hash of the pinned tree, the Python version and the runs; a note states the pinned files are byte-identical.
5. Gameable evidence → curated evidence now needs lines (≤ 20), an anchor (≥ 6 characters) and a file; a citation reused
   across several edges is warned; M-SUG-period cites each step's own line.
6. A3's "held only by" asserted, not shown → reworded ("held by the manager"; the handle holds the manager, not the
   backend, cited to its slots) with a note that Python does not enforce it and that one client keeps a reference.
7. Tiny runs → two runs per model, longer horizons, per-edge "(k/2 runs)" labels, and a note that unseen branches are absent.
8. `--check` covered only extracted inputs → it now re-validates every spec's evidence, hashes the generators, and
   compares regenerated DOT with the committed files; `specs/` is rebuilt from scratch.
9. Renderer determinism → the Graphviz version is recorded and checked; DOT and SVG hashes are in the audit.
10. Missing graphs → added A6 (plain vs augmented: the mediated boundary) and M-CDA-period; the gallery lists what is
    not yet drawn.

## @visual-designer (readability)

Distinct status styles (parallel: white with a dashed blue border; hosted: purple) and distinct relation colours and
arrowheads; a legend with colour swatches and line samples, anchored at the bottom with the graph's notes; condensed
cycles double-outlined; larger text; wrapped titles; A5 laid out right to left (aspect 9.7:1 → 0.55); I1 edges coloured
by depth with wrapped, untruncated labels; A1's asterisk label removed. Not adopted: running `unflatten` (the A5 layout
change was enough) and moving A1's edge counts into line widths (the counts are evidence and stay readable as labels).
