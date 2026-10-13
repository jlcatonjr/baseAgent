# baseAgent directed acyclic graphs

Auditable DAGs of baseAgent's architecture, of its models at several levels of analysis, of Experiment 1's integration,
and of the integration plan. Open `out/index.html` for the gallery: subject tabs (baseAgent framework, ZI market &
Experiment 1, Other models, Integration & plan), then a tab per graph, as listed in `gallery.json` (chosen with Jim on
2026-10-12; the CDA package sits under Other models until it is integrated into Experiment 1). A link such as
`out/index.html#zi/M-EXP1-period` opens one graph. Adding a graph means adding it to `gallery.json` too: the build fails
otherwise.

```bash
python3 figures/dags/build_all.py            # extract, write curated specs, validate, render, gallery
python3 figures/dags/build_all.py --no-trace # the same without re-running the models
python3 figures/dags/build_all.py --check    # build nothing; exit 1 on STALE, EVIDENCE drift, DOT-DIFFERS, NOT BUILT
python3 figures/dags/tests/test_dagtool.py   # validator tests (also runs under pytest)
node figures/dags/tests/gallery_e2e.mjs      # gallery over HTTP: tabs, keyboard, deep links, images, axe-core, reflow
```

Requires Python ≥ 3.11 (standard library only) and Graphviz `dot` (recorded: 2.50.0; a different version renders
different SVGs, and the build warns).

## Where each graph comes from

| Source | Graphs | How it stays honest |
|---|---|---|
| `extract/imports.py` (AST) | A1 packages, A2 core modules | Every edge cites an import line; load-time vs deferred is classified by the nearest enclosing function; package re-exports are resolved; cycles are computed on the full graph first; imports that point up a declared layer are drawn red and listed |
| `extract/classes.py` (AST) | A5 extension points | Every class cites its `class` line; ambiguous base names are reported, not dropped silently |
| `extract/calltrace.py` (profiling) | M-*-calls (ZI, CDA, Schelling, Sugarscape, Axtell, Experiment 1 at the pin) | Two runs per model; every node cites its `def` line with an anchor; each graph's legend states what was dropped (same-object calls), folded (leaf helpers) and condensed (mutual calls) |
| `extract/integration.py` | I1 integration now | Derived from the integration review's matrix; each edge cites where Experiment 1 uses the component |
| `specs_source.py` (curated) | A3, A4, A6, M-*-period, M-EXP1-information, M-EXP1-provenance, M-CDA-information | Every node and edge cites a file, at most 20 lines, and an anchor string of at least 6 characters that must appear there |
| `plan_source.py` | P1 plan, I2 target | Derived from the plan's `items.json` and I1 |

## Rules the validator enforces (`dagtool.py`, fail-closed)

1. Schema, unique ids, edges between existing nodes, kinds and relations from a fixed vocabulary.
2. Evidence resolves: files exist, line ranges are in range, anchors occur in the cited lines (curated specs: lines and
   an anchor are mandatory, directories are not evidence).
3. Acyclic. Relations point along dependency, authority or time; replies and returns are never edges. The only
   relation exempt from the acyclic and layering checks is `violates` (an upward import), which is drawn and disclosed.
4. Layering, where a spec declares `layer_order`: no edge may point up a layer.
5. Warnings (shown in the gallery): isolated nodes, an edge implied by a longer path of the same relation, one citation
   supporting several edges, graphs over 45 nodes.

## Adding a graph

Prefer an extractor; curate only what code cannot show (order, authority, provenance). In `specs_source.py`, add a
`G(...)` block whose every `n(...)` and `e(...)` cites `ev(path, anchor, lines)`; add `g.note(...)` for anything the
graph leaves out. Run `build_all.py` and fix every FAIL before committing; commit specs, `out/` and the gallery
together, and run `--check` in CI.

## Lessons taken from collector-management

Derive structure from code or data, not by hand (its hand-traced figures are all stale); collapse module edges to
package edges; treat deferred imports separately when judging cycles; keep output deterministic and inputs hashed;
record a footer and legend in every figure; test the graph code; keep source data out of `.gitignore`. Not copied:
its warn-only staleness alarm with no owner (here `--check` fails, and belongs in CI) and its unbounded figure size.

## Review history

`REVIEW.md` lists what the technical, adversarial and visual reviews of 2026-10-12 found and how each was resolved.
The older hand-written graphs in `Projects/CapabilityArchitecture/graphs/` (G1–G4) are directed but not acyclic (they
draw request and reply as two edges); they remain as design illustrations.
