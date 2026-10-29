# Experiment 1 results guide (Plan B1)

A reader's guide to Experiment 1's registered results, as a companion to Kevin's paper v1.0, not a substitute. It
renders each model's `ANALYSIS.json` in the registered vocabulary: every classification and label string is printed with
the spec's own rule text and line, and nothing is computed across models. Plan: `tmp/by-week/2026-W44/exp1-results-guide.plan.md`.

**Review status (2026-10-28):** Jim has not yet reviewed this folder in depth; it passed its tests and the agent
reviews in the plan, and awaits Kevin's review of `label_map.json`.

**Status (2026-10-28): no values.** This folder holds the structure, the closed vocabulary, the renderer and its tests,
all built from the analysis code and the spec. Only the top-level keys of one real `ANALYSIS.json` were listed (they
are unconditional); no sub-key or value has been read. The guide is rendered from real files only after John and
Kevin release the results (D9 / T5-2), in a session their release covers.

| File | What it is |
|---|---|
| `STRUCTURE.md` | The guide's sections, each with its spec v3.7 lines and the `ANALYSIS.json` key paths that fill it, and three wording points open for Kevin |
| `label_map.json` | Every classification and label string the analysis code can emit, mapped to the spec's rule text; bound to spec v3.7's SHA-256 (`6250e4a9…`) and valid for both analysis codes (`881628d9…`, `c19e0494…`) |
| `render_guide.py` | The renderer: checks each input's path, SHA-256 and analysis code against the hash table, refuses unmapped strings (labels and classifications through `map_label`; methods, notes, the direction and the strict check through `map_other`). Per model it renders every `ANALYSIS.json` key path STRUCTURE.md §0 and §3–§9 lists: the banner (incl. `exploratory`, `expected_service`), each contrast with its scope line, both intervals, margin, n and method, C5's interval and safeguards, C6's rates, C8's per-control rows, collapse sensitivity beside the labels it qualifies, denominators, lower tails, robustness (labels, T=0 classifications, cells, screen), side runs, the interaction and the decisions-only block. Spec sentences it prints beside values are quoted in `label_map.json` (`renderer_sentences`) |
| `build_synthetic.py` | Writes four synthetic `ANALYSIS.json` fixtures from the code's schema (`fixtures/synthetic/`, each marked `"synthetic": true`); together they carry every key path above, `interaction` null in one, the finer grid agreeing in one and not in another; all values invented |
| `tests/test_render_guide.py` | 26 tests (below) |
| `examples/controls_example.py`, `examples/CONTROLS_EXAMPLE.md` | An example on Jim's zero-cost control runs (configuration v16, `results/controls_v16.json` and `_runs.jsonl.gz` only, path-allowlisted and SHA-256-pinned): per arm, world, Q and grid step, n, efficiency mean and minimum, runs below ZI-C's 1st percentile, price-error means and trading share; no contrast, classification or label; tested by `tests/test_controls_example.py` (15 tests) |

The example shows the guide's descriptive blocks on real numbers without touching Experiment 1's LLM results: controls have no registered verdicts, so it prints descriptions only, each cell on its own.

## Tests

Root CI does not collect `Projects/` (`pytest.ini`), so run them here, in an environment with `numpy`, `scipy` and
`pytest` (for example one built from `.github/ci-requirements.txt`):

```
python -m pytest -q Projects/AgenticCapital/experiment1/results-guide/tests
```

They check that:
- every output of the registered `cell_label`, every label-like string constant in `analysis.py` and `analyze.py`, and
  every f-string label maps to an entry; a new label in the code fails the suite;
- an unmapped string is refused;
- every spec quote appears in the spec word for word, and the spec's hash is the one the map was derived from;
- every fixture renders with its SYNTHETIC banner, the departure label and the open-for-Kevin marks;
- rendering several models together equals rendering each alone (no cross-model aggregate);
- a file whose hash doesn't match, and any results file other than `ANALYSIS.json` (run results, journals, call logs,
  other results files), are refused;
- only lines 36–41 of `results/t51/README.md` are read, and rows that say "the same" take the code from the row above;
- the registered `analyze.py` (`05f7fd48…`, commit `5b9fb873`) emits no label string the current one lacks.
- every key path STRUCTURE.md §0 and §3–§9 lists (parsed from its backticks) is read by the renderer for at least one
  fixture, and every number read is printed as the fixture holds it, in that model's own section;
- each contrast has its scope line; the spec sentences the renderer prints are word for word in the spec; an unmapped
  method or `inference` string is refused;
- the fixtures obey their own rules: nested intervals, C5, C6 and C8 classifications, and cell labels equal to the
  registered `cell_label`.

## After the release

```
python render_guide.py --hash-table ../results/t51/README.md --readme-lines \
    ../results/t51/{gpt-4o-mini,gemma-4-31b-it-deepinfra,gemini-3.1-flash-lite,jev-1.13}/ANALYSIS.json --out GUIDE.md
```

Kevin and John then check every value against `ANALYSIS.json`, and the methodology check confirms that no sentence
claims more than its rule.
