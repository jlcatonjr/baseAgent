# Where to find the new user docs and analytics applications (2026-10-28)

For Kevin and John. Everything below is on `main`: run `git pull` to get it. The repository is private, so the links
open only when you're signed in to GitHub.

**Review status:** I haven't yet reviewed these pages and applications in depth. They passed the automated checks
(site build and tests, Playwright with axe, mutation checks) and several agent reviews. Please treat them as drafts and
tell me anything that reads wrong. None of them shows an Experiment 1 result.

## User docs: the new pages

What baseAgent is, who it's for, and how to use it. The background is in my message
[`message-to-kevin-and-john-2026-10-28-user-docs.md`](message-to-kevin-and-john-2026-10-28-user-docs.md).

| Page | In the repository | Link |
|---|---|---|
| Home page | `docs_src/index.md` | https://github.com/jlcatonjr/baseAgent/blob/main/docs_src/index.md |
| Who is baseAgent for | `docs_src/who-is-it-for.md` | https://github.com/jlcatonjr/baseAgent/blob/main/docs_src/who-is-it-for.md |
| FAQ | `docs_src/faq.md` | https://github.com/jlcatonjr/baseAgent/blob/main/docs_src/faq.md |

Please check two things:
- **The Experiment 1 sentences:** the "Economists running LLM-trader experiments" section of the who-is-it-for page,
  the FAQ's Experiment 1 answer, and the version note at the top of `docs/tutorials/zi-vs-llm-on-baseagent.md`.
- **The new glossary entry** for Experiment 1's answers and cell labels, in
  `Projects/GLOSSARY-market-and-llm-experiments.md`.

The pages read fine on GitHub as Markdown. To see the whole site as it will look once the repository is public, run
`mkdocs build --strict` from the repository root; the dependencies are in `.github/docs-requirements.txt`.

## The results guide: structure and renderer, with no results

A reader's guide to Experiment 1's registered results, meant as a companion to Kevin's paper. It renders each model's
`ANALYSIS.json` in the spec's own wording and computes nothing across models. It contains no results, and it renders
from real files only after you release them.

| Item | Link |
|---|---|
| Folder | https://github.com/jlcatonjr/baseAgent/tree/main/Projects/AgenticCapital/experiment1/results-guide |
| README (start here) | https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/experiment1/results-guide/README.md |
| Structure, with three wording points open for Kevin | https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/experiment1/results-guide/STRUCTURE.md |
| Label map: every label the analysis code can emit, mapped to the spec's rule text (for Kevin's review) | https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/experiment1/results-guide/label_map.json |
| Example on the v16 zero-cost control runs | https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/experiment1/results-guide/examples/CONTROLS_EXAMPLE.md |

To run its tests you need numpy, scipy and pytest:
`python -m pytest -q Projects/AgenticCapital/experiment1/results-guide/tests`.

## Analytics research and three prototypes: please score these

A small research project on which interactive presentations best fit our research aims. It has 25 reader needs drawn
from our plans and messages, 19 verified sources, three prototypes, and a provisional recommendation that waits for
your scores.

| Item | Link |
|---|---|
| Folder | https://github.com/jlcatonjr/baseAgent/tree/main/Projects/AgenticCapital/integration/analytics-presentation-2026-10-28 |
| Scoring sheet (start here) | https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/analytics-presentation-2026-10-28/03-prototypes-and-scoring.md |
| Reader needs and inventory | https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/analytics-presentation-2026-10-28/02-needs-and-inventory.md |
| Provisional recommendation | https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/analytics-presentation-2026-10-28/04-recommendation.md |

| Prototype | Data | Link |
|---|---|---|
| 1. Contrast panel: each contrast per model, with both interval levels drawn against the margin | invented (synthetic) | https://github.com/jlcatonjr/baseAgent/tree/main/Projects/AgenticCapital/integration/analytics-presentation-2026-10-28/prototypes/contrast-panel |
| 2. Tiered view: confirmatory results kept apart from robustness, diagnostics, side runs and descriptive results | invented (synthetic) | https://github.com/jlcatonjr/baseAgent/tree/main/Projects/AgenticCapital/integration/analytics-presentation-2026-10-28/prototypes/tiers |
| 3. Unusable replies per cell, one facet per model | my LLM reliability battery, not Experiment 1 | https://github.com/jlcatonjr/baseAgent/tree/main/Projects/AgenticCapital/integration/analytics-presentation-2026-10-28/prototypes/unusable-replies |

**GitHub shows the prototypes' code but won't run them.** To open one:

```
git pull
cd Projects/AgenticCapital/integration/analytics-presentation-2026-10-28/prototypes/contrast-panel
python3 -m http.server
```

Then open http://127.0.0.1:8000/. Do the same in `tiers/` and `unusable-replies/`, stopping the previous server first
or giving the next one another port (for example `python3 -m http.server 8001`). They need HTTP, not `file://`, and
an internet connection to load D3 from cdnjs.

Please score each prototype on the sheet in `03-prototypes-and-scoring.md` and send me your scores.

## My two messages of 28 October

- On the user docs: https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/message-to-kevin-and-john-2026-10-28-user-docs.md
- Asking you to release the results:
  https://github.com/jlcatonjr/baseAgent/blob/main/Projects/AgenticCapital/integration/letter-to-john-and-kevin-2026-10-28-results-release-request.md

Jim
