"""Automated test suite for `manuscript_pipeline` bidirectional HTML <-> LaTeX -> PDF."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from manuscript_pipeline.assets import AssetCompiler  # noqa: E402
from manuscript_pipeline import (  # noqa: E402
    BlockquoteBlock,
    CodeSpan,
    Document,
    DocumentMetadata,
    EmphSpan,
    FootnoteDef,
    FootnoteRefSpan,
    HardcodedAssetError,
    ImportedAssetBlock,
    LinkSpan,
    ListBlock,
    MathSpan,
    ParagraphBlock,
    SectionNode,
    StrongSpan,
    SubheadingBlock,
    TextSpan,
    build_pdf_from_html,
    html_to_ir,
    ir_to_html,
    ir_to_latex,
    latex_to_ir,
    validate_html_no_hardcoded_assets,
    validate_latex_no_hardcoded_assets,
)
from manuscript_pipeline.cli import main as cli_main  # noqa: E402


class TestZeroHardcodingGuards(unittest.TestCase):
    def test_rejects_hardcoded_html_table_img_svg_and_bib(self) -> None:
        with self.assertRaises(HardcodedAssetError):
            validate_html_no_hardcoded_assets("<html><body><table><tr><td>1</td></tr></table></body></html>")
        with self.assertRaises(HardcodedAssetError):
            validate_html_no_hardcoded_assets('<html><body><img src="fig1.png"/></body></html>')
        with self.assertRaises(HardcodedAssetError):
            validate_html_no_hardcoded_assets("<html><body><svg></svg></body></html>")
        with self.assertRaises(HardcodedAssetError):
            validate_html_no_hardcoded_assets(
                '<html><body><div id="Bibliography"><h2>References</h2><p>Smith 1962.</p></div></body></html>'
            )

    def test_rejects_hardcoded_latex_tabular_and_graphics(self) -> None:
        with self.assertRaises(HardcodedAssetError):
            validate_latex_no_hardcoded_assets(
                r"\begin{document}\begin{tabular}{lc}a & b\end{tabular}\end{document}"
            )
        with self.assertRaises(HardcodedAssetError):
            validate_latex_no_hardcoded_assets(
                r"\begin{document}\includegraphics{figures/fig1.pdf}\end{document}"
            )
        with self.assertRaises(HardcodedAssetError):
            validate_latex_no_hardcoded_assets(
                r"\begin{document}\begin{thebibliography}{9}\bibitem{a} A.\end{thebibliography}\end{document}"
            )


class TestBidirectionalRoundTrip(unittest.TestCase):
    def test_full_manuscript_isomorphism_and_no_hardcoding(self) -> None:
        dist = PROJECT_ROOT / "dist"
        html_path = dist / "StatelessAITraders.html"
        tex_path = dist / "StatelessAITraders.tex"
        pdf_path = dist / "StatelessAITraders.pdf"

        self.assertTrue(html_path.exists())
        self.assertTrue(tex_path.exists())
        self.assertTrue(pdf_path.exists())
        self.assertGreater(pdf_path.stat().st_size, 50_000)

        html_text = html_path.read_text(encoding="utf-8")
        tex_text = tex_path.read_text(encoding="utf-8")

        validate_html_no_hardcoded_assets(html_text)
        validate_latex_no_hardcoded_assets(tex_text)

        ir_html = html_to_ir(html_text)
        ir_tex = latex_to_ir(tex_text)
        self.assertEqual(ir_html, ir_tex)

        # Verify all 9 tables + 1 bibliography + 1 interactive widget are imported
        imported = [
            b
            for sec in ir_html.sections
            for b in sec.blocks
            if isinstance(b, ImportedAssetBlock)
        ]
        table_ids = [b.asset_id for b in imported if b.asset_type == "table"]
        self.assertEqual(table_ids, [f"table{i}" for i in range(1, 10)])
        self.assertEqual([b.asset_id for b in imported if b.asset_type == "bibliography"], ["bibliography"])
        self.assertEqual([b.asset_id for b in imported if b.asset_type == "widget"], ["exp1-explorer"])

        # CLI verify command returns 0
        self.assertEqual(cli_main(["verify", str(html_path), str(tex_path)]), 0)

    def test_all_ast_constructs_and_imported_figure_pdf_compile(self) -> None:
        doc = Document(
            metadata=DocumentMetadata(
                title="Synthetic Paper & Test: 100% Fidelity",
                subtitle="Round-Trip Verification",
                authors="A. Author, B. Coauthor",
                date_note="Draft, December 2026",
                pdf_filename="synthetic.pdf",
            ),
            abstract_blocks=(
                ParagraphBlock(
                    numbered=False,
                    inlines=(
                        TextSpan("Abstract with special chars & % # _ and minus −5.1 and "),
                        EmphSpan((TextSpan("emphasis"),)),
                        TextSpan(" plus "),
                        StrongSpan((TextSpan("bold"),)),
                        TextSpan("."),
                    ),
                ),
            ),
            sections=(
                SectionNode(
                    section_id="SecOne",
                    heading="1. Model and Figures",
                    blocks=(
                        SubheadingBlock("1.1 Core equations", level=3),
                        ParagraphBlock(
                            inlines=(
                                TextSpan("Inline code "),
                                CodeSpan("agent.model_step"),
                                TextSpan(", math "),
                                MathSpan(r"\alpha_1 \approx \alpha_5"),
                                TextSpan(", link "),
                                LinkSpan("https://example.org/paper", (TextSpan("source"),)),
                                TextSpan(", and note."),
                                FootnoteRefSpan("1"),
                            ),
                            numbered=True,
                        ),
                        BlockquoteBlock(inlines=(TextSpan("“Markets economize on information” (Gödel 1931)."),)),
                        ListBlock(
                            items=(
                                (TextSpan("First bullet item"),),
                                (TextSpan("Second bullet with "), CodeSpan("Model"),),
                            ),
                            ordered=False,
                        ),
                        ImportedAssetBlock(
                            asset_type="figure",
                            asset_id="fig1",
                            html_src="figures/fig1_schedules.json",
                            latex_src="figures/fig1_schedules.pdf",
                            caption="Figure 1: Symmetric market schedules.",
                            note="Imported vector PDF in LaTeX and Plotly JSON in HTML.",
                        ),
                        ImportedAssetBlock(
                            asset_type="table",
                            asset_id="table1",
                            html_src="tables/table1.html",
                            latex_src="tables/table1.tex",
                        ),
                    ),
                ),
                SectionNode(
                    section_id="Bibliography",
                    heading="References",
                    blocks=(
                        ImportedAssetBlock(
                            asset_type="bibliography",
                            asset_id="bibliography",
                            html_src="bibliography/references.html",
                            latex_src="bibliography/references.tex",
                        ),
                    ),
                ),
            ),
            footnotes=(
                FootnoteDef(
                    number="1",
                    inlines=(TextSpan("Footnote with "), CodeSpan("model.agents"), TextSpan(" and −6.1.")),
                ),
            ),
        )

        html1 = ir_to_html(doc)
        tex1 = ir_to_latex(html_to_ir(html1))
        html2 = ir_to_html(latex_to_ir(tex1))
        tex2 = ir_to_latex(html_to_ir(html2))

        self.assertEqual(html1, html2)
        self.assertEqual(tex1, tex2)
        self.assertEqual(html_to_ir(html2), doc)
        self.assertEqual(latex_to_ir(tex2), doc)

        # Also compile this figure+table+bib document to PDF via HTML -> LaTeX -> PDF
        if shutil.which("xelatex"):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_dir = Path(tmp)
                # Symlink compiled dist assets so relative \input and \includegraphics resolve
                for sub in ("tables", "figures", "bibliography"):
                    (tmp_dir / sub).symlink_to(PROJECT_ROOT / "dist" / sub)
                h_file = tmp_dir / "synthetic.html"
                p_file = tmp_dir / "synthetic.pdf"
                h_file.write_text(html1, encoding="utf-8")
                build_pdf_from_html(h_file, p_file, via="latex")
                self.assertTrue(p_file.exists())
                self.assertGreater(p_file.stat().st_size, 15_000)

    def test_revised_content_and_six_new_citations_present(self) -> None:
        dist = PROJECT_ROOT / "dist"
        html_text = (dist / "StatelessAITraders.html").read_text(encoding="utf-8")
        bib_html = (dist / "bibliography" / "references.html").read_text(encoding="utf-8")
        bib_tex = (dist / "bibliography" / "references.tex").read_text(encoding="utf-8")

        # Key tracked revisions from the 21-page PDF
        for phrase in (
            "We propose a harness that lets us compare",
            "On average across periods in a symmetric market",
            "and a prompt showing the order book",
            "with these rules in place in a symmetric market, the population’s efficiency",
            "<code>Model</code> object to step its agents using <code>model.agents</code>",
            "Three of the five market simulations operate materially less efficiently",
            "roundabout process of optimization",
            "steering the evolution of agent strategies and cognitive structures",
            "Alchian 1950; Becker 1962",
            "Action determined by the rule generates approximately the efficient price by the end of each period.",
            "Gödel 1931; Turing 1936; Church 1936; von Neumann 1966, 43, 47, 53–57",
            "acting in submission to their values",
        ):
            self.assertIn(phrase, html_text)

        # Glossary notes excluded from circulated manuscript
        self.assertNotIn("Glossary notes for Jim and John", html_text)

        # All 6 new bibliography entries present in both HTML and LaTeX bibliography assets
        for author_snip in (
            "Alchian, Armen A. 1950",
            "Becker, Gary S. 1962",
            "Chamberlin, Edward H. 1948",
            "Church, Alonzo. 1936",
            "Gödel, Kurt. 1931",
            "Turing, Alan M. 1936",
            "von Neumann, John. 1966",
        ):
            self.assertIn(author_snip, bib_html)
            self.assertIn(author_snip, bib_tex)

    def test_sync_workflow_from_html_and_latex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp) / "manuscript"
            for sub in ("assets", "web", "dist"):
                shutil.copytree(PROJECT_ROOT / sub, tmp_root / sub)

            html_path = tmp_root / "dist" / "StatelessAITraders.html"
            tex_path = tmp_root / "dist" / "StatelessAITraders.tex"

            # 1. Co-author edits LaTeX -> sync --source latex propagates to HTML and verifies
            tex_edited = tex_path.read_text(encoding="utf-8").replace(
                "We propose a harness that lets us compare",
                "We propose a flexible harness that lets us compare",
                1,
            )
            tex_path.write_text(tex_edited, encoding="utf-8")
            rc = cli_main(["sync", "--project-root", str(tmp_root), "--source", "latex", "--no-pdf"])
            self.assertEqual(rc, 0)
            self.assertIn(
                "We propose a flexible harness that lets us compare",
                html_path.read_text(encoding="utf-8"),
            )

            # 2. Co-author edits HTML -> sync --source html propagates to LaTeX and verifies
            html_edited = html_path.read_text(encoding="utf-8").replace(
                "We propose a flexible harness that lets us compare",
                "We propose a portable harness that lets us compare",
                1,
            )
            html_path.write_text(html_edited, encoding="utf-8")
            rc = cli_main(["sync", "--project-root", str(tmp_root), "--source", "html", "--no-pdf"])
            self.assertEqual(rc, 0)
            self.assertIn(
                "We propose a portable harness that lets us compare",
                tex_path.read_text(encoding="utf-8"),
            )

    def test_bibliography_json_and_bib_parity(self) -> None:
        bib_dir = PROJECT_ROOT / "assets" / "bibliography"
        json_keys = [
            e["key"] for e in json.loads((bib_dir / "references.json").read_text(encoding="utf-8"))["entries"]
        ]
        bib_keys = re.findall(r"@\w+\{([^,]+),", (bib_dir / "references.bib").read_text(encoding="utf-8"))
        self.assertEqual(json_keys, bib_keys)

    def test_bibliography_parity_guard_rejects_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp) / "manuscript"
            for sub in ("assets", "web"):
                shutil.copytree(PROJECT_ROOT / sub, tmp_root / sub)
            bib_path = tmp_root / "assets" / "bibliography" / "references.bib"
            bib_text = bib_path.read_text(encoding="utf-8")
            # Drop the first entry to simulate references.json / references.bib drift
            drifted = re.sub(r"@\w+\{agrawal2025,.*?\n\}\n", "", bib_text, count=1, flags=re.S)
            bib_path.write_text(drifted, encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                AssetCompiler(tmp_root).compile_all()
            self.assertIn("agrawal2025", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
