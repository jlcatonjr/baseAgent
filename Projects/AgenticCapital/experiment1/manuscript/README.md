# Bidirectional HTML–LaTeX–PDF Manuscript Pipeline (`agentic-markets-manuscript`)

Prototype of a paper-agnostic, bidirectional academic publishing pipeline (`HTML <-> LaTeX`, plus `HTML -> LaTeX -> PDF` and optional headless-Chrome `HTML -> PDF`) built around the `workingpapers/commodityMoney` interactive HTML standard, applied to:

> **Stateless AI Traders in a Continuous Double Auction: A Study of Agentic Markets and Agentic Institutions**
> James Caton, John Schuler, and Kevin Vallier (*Main-text draft, 1 December 2026*, with tracked revisions integrated)

---

## Core Architectural Invariants

1. **Zero Hardcoded Assets:** Neither `dist/StatelessAITraders.html` nor `dist/StatelessAITraders.tex` contains hardcoded tables, figure drawings, or bibliography entries.
   - Structured external sources live under `assets/tables/table1..9.json`, `assets/bibliography/references.{json,bib}`, and `assets/figures/*.json`.
   - `AssetCompiler` renders them into `dist/tables/tableN.{html,tex}`, `dist/bibliography/references.{html,tex}`, standalone vector `dist/figures/figN.pdf` (via TikZ/`xelatex`), and `dist/assets/assets_bundle.js` (so HTML dynamic imports work over both HTTP `fetch()` and offline `file://`).
   - `validate_html_no_hardcoded_assets` and `validate_latex_no_hardcoded_assets` fail closed if `<table>`, `<img>`, `<svg>`, `\begin{tabular}`, `\begin{thebibliography}`, or raw `\includegraphics` appear in the manuscript body.
2. **True Bidirectional Round-Tripping (`HTML <-> Document IR <-> LaTeX`):**
   - `src/manuscript_pipeline/ir.py` defines a typed AST (`Document`, `SectionNode`, `ParagraphBlock`, `SubheadingBlock`, `BlockquoteBlock`, `ListBlock`, `ImportedAssetBlock`, `FootnoteDef`, and inline spans).
   - `html_codec.py` and `latex_codec.py` translate in both directions with byte-identical round-trip fidelity (`ir_to_html(latex_to_ir(ir_to_latex(html_to_ir(html)))) == html`).
3. **Interactive `commodityMoney`-Standard HTML Draft:**
   - Fixed collapsible left table-of-contents sidebar (`js/sidebar.js`) and dynamic `<section>.<para>` numbering (`js/numberParagraphs.js`).
   - Cross-table agent highlighter (click any of the five agent chips in the toolbar or click an agent row in any table to highlight that agent across Tables 2, 3, 5, 6, 7, and 9) and interactive verdict filter on Table 9 (`js/assetLoader.js`).
   - Imported Plotly **Interactive Experiment Explorer** (`js/interactiveExplorer.js` + `figures/exp1_explorer_data.json`) covering (1) Institutional Compression across settings, (2) Supply & Demand WTP/WTA schedules across the three markets, (3) Volume vs. Extramarginal Trade Share, and (4) Lopsided Market Price Discovery.

---

## Directory Layout

```text
Projects/agentic-markets-manuscript/
├── assets/
│   ├── bibliography/references.{json,bib}   # 42 Chicago Author-Date entries
│   ├── figures/{exp1_explorer_data,fig1..3}.json
│   └── tables/table1..9.json                # All 9 structured table specs
├── notes/
│   └── editorial-and-glossary-notes.md      # Companion A.1 glossary notes & edit log
├── src/manuscript_pipeline/
│   ├── ir.py                                # Typed Document IR & zero-hardcoding guards
│   ├── assets.py                            # HTML/LaTeX/PDF/JS asset compiler
│   ├── html_codec.py                        # Document IR <-> commodityMoney HTML
│   ├── latex_codec.py                       # Document IR <-> Academic LaTeX
│   ├── pdf_builder.py                       # xelatex & headless-Chrome PDF builders
│   └── cli.py                               # Command-line interface
├── web/
│   ├── css/style.css                        # commodityMoney + responsive + print styles
│   └── js/{sidebar,numberParagraphs,assetLoader,interactiveExplorer}.js
├── tests/
│   └── test_pipeline.py                     # Automated round-trip & DOM/PDF test suite
├── build_manuscript.py                      # End-to-end manuscript build driver
└── dist/                                    # Generated HTML, LaTeX, PDF, and imported assets
```

---

## Co-Author Edit Workflow (Flexible HTML or LaTeX Editing)

Co-authors can edit prose directly in **either** `dist/StatelessAITraders.html` or `dist/StatelessAITraders.tex` (and edit tables, figures, or bibliography in `assets/`), then run a single command to recompile external assets, synchronize the sibling format, rebuild the PDF, and verify lossless round-trip isomorphism:

```bash
# After editing dist/StatelessAITraders.tex (or assets/*):
make sync-from-latex

# After editing dist/StatelessAITraders.html (or assets/*):
make sync-from-html

# Run the automated test suite (pure Python stdlib, zero pip dependencies):
make test
```

## CLI Usage

```bash
export PYTHONPATH="src"

# 1. Sync after editing HTML or LaTeX (recompiles assets, syncs sibling format, builds PDF, verifies)
python3 -m manuscript_pipeline sync --project-root . --source latex
python3 -m manuscript_pipeline sync --project-root . --source html

# 2. Individual bidirectional & PDF commands
python3 -m manuscript_pipeline compile-assets --project-root .
python3 -m manuscript_pipeline html2latex dist/StatelessAITraders.html dist/StatelessAITraders.tex
python3 -m manuscript_pipeline latex2html dist/StatelessAITraders.tex dist/StatelessAITraders.roundtrip.html
python3 -m manuscript_pipeline html2pdf dist/StatelessAITraders.html dist/StatelessAITraders.pdf --via latex
python3 -m manuscript_pipeline html2pdf dist/StatelessAITraders.html dist/StatelessAITraders.chrome.pdf --via chrome
python3 -m manuscript_pipeline verify dist/StatelessAITraders.html dist/StatelessAITraders.tex
```
