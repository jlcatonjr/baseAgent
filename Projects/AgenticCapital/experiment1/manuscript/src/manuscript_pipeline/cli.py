"""CLI entry points for the bidirectional HTML <-> LaTeX -> PDF manuscript pipeline."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .assets import AssetCompiler
from .html_codec import html_to_ir, ir_to_html
from .ir import validate_html_no_hardcoded_assets, validate_latex_no_hardcoded_assets
from .latex_codec import ir_to_latex, latex_to_ir
from .pdf_builder import build_pdf_from_html, build_pdf_from_latex


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="manuscript_pipeline",
        description="Bidirectional HTML <-> LaTeX -> PDF academic manuscript pipeline with strictly imported assets.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_assets = sub.add_parser("compile-assets", help="Compile external tables, figures, bibliography, and web assets.")
    p_assets.add_argument("--project-root", type=Path, required=True)

    p_h2l = sub.add_parser("html2latex", help="Convert an HTML manuscript to LaTeX.")
    p_h2l.add_argument("html_in", type=Path)
    p_h2l.add_argument("tex_out", type=Path)

    p_l2h = sub.add_parser("latex2html", help="Convert a LaTeX manuscript to interactive commodityMoney-standard HTML.")
    p_l2h.add_argument("tex_in", type=Path)
    p_l2h.add_argument("html_out", type=Path)

    p_h2p = sub.add_parser("html2pdf", help="Generate PDF from HTML (canonical: via LaTeX; optional: via headless Chrome).")
    p_h2p.add_argument("html_in", type=Path)
    p_h2p.add_argument("pdf_out", type=Path)
    p_h2p.add_argument("--via", choices=("latex", "chrome"), default="latex")
    p_h2p.add_argument("--tex-out", type=Path, default=None)
    p_h2p.add_argument("--engine", default="xelatex")

    p_l2p = sub.add_parser("latex2pdf", help="Compile a LaTeX manuscript to PDF.")
    p_l2p.add_argument("tex_in", type=Path)
    p_l2p.add_argument("pdf_out", type=Path)
    p_l2p.add_argument("--engine", default="xelatex")

    p_ver = sub.add_parser("verify", help="Verify zero-hardcoding and bidirectional AST round-trip isomorphism.")
    p_ver.add_argument("html_path", type=Path)
    p_ver.add_argument("tex_path", type=Path)

    p_sync = sub.add_parser(
        "sync",
        help="Recompile external assets, sync HTML <-> LaTeX from the edited source, rebuild PDF, and verify isomorphism.",
    )
    p_sync.add_argument("--project-root", type=Path, default=Path("."))
    p_sync.add_argument("--source", choices=("html", "latex"), required=True)
    p_sync.add_argument("--stem", default="StatelessAITraders")
    p_sync.add_argument("--pdf-via", choices=("latex", "chrome"), default="latex")
    p_sync.add_argument("--engine", default="xelatex")
    p_sync.add_argument("--no-pdf", action="store_true", help="Skip PDF compilation (sync and verify only).")

    args = parser.parse_args(argv)

    if args.cmd == "compile-assets":
        bundle = AssetCompiler(args.project_root.resolve()).compile_all()
        print(f"Compiled {len(bundle)} external asset targets into {args.project_root / 'dist'}")
        return 0

    if args.cmd == "html2latex":
        doc = html_to_ir(args.html_in.read_text(encoding="utf-8"))
        tex = ir_to_latex(doc)
        validate_latex_no_hardcoded_assets(tex)
        args.tex_out.parent.mkdir(parents=True, exist_ok=True)
        args.tex_out.write_text(tex, encoding="utf-8")
        print(f"Wrote LaTeX manuscript: {args.tex_out}")
        return 0

    if args.cmd == "latex2html":
        doc = latex_to_ir(args.tex_in.read_text(encoding="utf-8"))
        out_html = ir_to_html(doc)
        validate_html_no_hardcoded_assets(out_html)
        args.html_out.parent.mkdir(parents=True, exist_ok=True)
        args.html_out.write_text(out_html, encoding="utf-8")
        print(f"Wrote HTML manuscript: {args.html_out}")
        return 0

    if args.cmd == "html2pdf":
        out = build_pdf_from_html(
            args.html_in,
            args.pdf_out,
            via=args.via,
            tex_out=args.tex_out,
            latex_engine=args.engine,
        )
        print(f"Wrote PDF ({args.via}): {out}")
        return 0

    if args.cmd == "latex2pdf":
        out = build_pdf_from_latex(args.tex_in, args.pdf_out, engine=args.engine)
        print(f"Wrote PDF: {out}")
        return 0

    if args.cmd == "verify":
        html_text = args.html_path.read_text(encoding="utf-8")
        tex_text = args.tex_path.read_text(encoding="utf-8")
        validate_html_no_hardcoded_assets(html_text)
        validate_latex_no_hardcoded_assets(tex_text)
        ir_from_html = html_to_ir(html_text)
        ir_from_tex = latex_to_ir(tex_text)
        if ir_from_html != ir_from_tex:
            print("FAIL: Document IR mismatch between HTML and LaTeX!", file=sys.stderr)
            return 1
        rt_html_ir = html_to_ir(ir_to_html(ir_from_tex))
        rt_tex_ir = latex_to_ir(ir_to_latex(ir_from_html))
        if rt_html_ir != ir_from_html or rt_tex_ir != ir_from_tex:
            print("FAIL: Round-trip drift detected!", file=sys.stderr)
            return 1
        print("PASS: Zero hardcoded assets and lossless bidirectional HTML <-> LaTeX isomorphism verified.")
        return 0

    if args.cmd == "sync":
        root = args.project_root.resolve()
        dist = root / "dist"
        html_path = dist / f"{args.stem}.html"
        tex_path = dist / f"{args.stem}.tex"
        pdf_path = dist / f"{args.stem}.pdf"

        bundle = AssetCompiler(root).compile_all()
        print(f"Compiled {len(bundle)} external asset targets into {dist}")

        if args.source == "html":
            doc = html_to_ir(html_path.read_text(encoding="utf-8"))
            tex = ir_to_latex(doc)
            validate_latex_no_hardcoded_assets(tex)
            tex_path.write_text(tex, encoding="utf-8")
            print(f"Synced HTML -> LaTeX: {tex_path}")
        else:
            doc = latex_to_ir(tex_path.read_text(encoding="utf-8"))
            out_html = ir_to_html(doc)
            validate_html_no_hardcoded_assets(out_html)
            html_path.write_text(out_html, encoding="utf-8")
            print(f"Synced LaTeX -> HTML: {html_path}")

        if not args.no_pdf:
            out = build_pdf_from_html(
                html_path,
                pdf_path,
                via=args.pdf_via,
                tex_out=tex_path if args.pdf_via == "latex" else None,
                latex_engine=args.engine,
            )
            print(f"Wrote PDF ({args.pdf_via}): {out}")

        # Verify zero-hardcoding and lossless bidirectional isomorphism
        html_text = html_path.read_text(encoding="utf-8")
        tex_text = tex_path.read_text(encoding="utf-8")
        validate_html_no_hardcoded_assets(html_text)
        validate_latex_no_hardcoded_assets(tex_text)
        ir_from_html = html_to_ir(html_text)
        ir_from_tex = latex_to_ir(tex_text)
        if ir_from_html != ir_from_tex:
            print("FAIL: Document IR mismatch between HTML and LaTeX after sync!", file=sys.stderr)
            return 1
        rt_html_ir = html_to_ir(ir_to_html(ir_from_tex))
        rt_tex_ir = latex_to_ir(ir_to_latex(ir_from_html))
        if rt_html_ir != ir_from_html or rt_tex_ir != ir_from_tex:
            print("FAIL: Round-trip drift detected after sync!", file=sys.stderr)
            return 1
        print("PASS: Sync complete; zero hardcoded assets and lossless HTML <-> LaTeX isomorphism verified.")
        return 0

    return 1
