"""External Asset Compiler for tables, bibliography, figures, and web modules.

Compiles structured JSON/BibTeX source assets under `assets/` into:
  * `dist/tables/<id>.html` and `dist/tables/<id>.tex`
  * `dist/bibliography/references.html`, `references.tex`, and `references.bib`
  * `dist/figures/*.json` and standalone vector `.pdf` figures (via xelatex/TikZ)
  * `dist/assets/assets_bundle.js` (external fallback bundle for offline file:// viewing)
  * `dist/css/style.css` and `dist/js/*.js`
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def escape_latex_text(text: str) -> str:
    """Escape LaTeX special characters while preserving lossless round-trip mapping for U+2212 minus."""
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "−": r"\uMinus{}",
    }
    out = "".join(replacements.get(ch, ch) for ch in text)
    return out


def format_chicago_html(text: str, url: str | None) -> str:
    """Convert `*italic*` markers and optional trailing URL to HTML."""
    escaped = html.escape(text)
    formatted = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    if url:
        esc_url = html.escape(url)
        formatted = f'{formatted} <a href="{esc_url}">{esc_url}</a>.'
    return formatted


def format_chicago_latex(text: str, url: str | None) -> str:
    """Convert `*italic*` markers and optional trailing URL to LaTeX."""
    parts = re.split(r"(\*[^*]+\*)", text)
    rendered: list[str] = []
    for part in parts:
        if part.startswith("*") and part.endswith("*") and len(part) > 2:
            rendered.append(r"\emph{" + escape_latex_text(part[1:-1]) + "}")
        else:
            rendered.append(escape_latex_text(part))
    joined = "".join(rendered)
    if url:
        joined = f"{joined} \\url{{{url}}}."
    return joined


class AssetCompiler:
    """Compiles external table, bibliography, and figure specs into HTML and LaTeX fragments."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self.assets_dir = project_root / "assets"
        self.web_dir = project_root / "web"
        self.dist_dir = project_root / "dist"

    def compile_all(self) -> dict[str, str]:
        """Compile all external assets and return the relative-path -> payload map for assets_bundle.js."""
        (self.dist_dir / "tables").mkdir(parents=True, exist_ok=True)
        (self.dist_dir / "bibliography").mkdir(parents=True, exist_ok=True)
        (self.dist_dir / "figures").mkdir(parents=True, exist_ok=True)
        (self.dist_dir / "assets").mkdir(parents=True, exist_ok=True)
        (self.dist_dir / "css").mkdir(parents=True, exist_ok=True)
        (self.dist_dir / "js").mkdir(parents=True, exist_ok=True)

        bundle: dict[str, object] = {}

        # 1. Tables
        for table_json in sorted((self.assets_dir / "tables").glob("*.json")):
            spec = json.loads(table_json.read_text(encoding="utf-8"))
            tid = spec["id"]
            html_frag = self._render_table_html(spec)
            tex_frag = self._render_table_latex(spec)
            html_rel = f"tables/{tid}.html"
            (self.dist_dir / html_rel).write_text(html_frag, encoding="utf-8")
            (self.dist_dir / f"tables/{tid}.tex").write_text(tex_frag, encoding="utf-8")
            bundle[html_rel] = html_frag

        # 2. Bibliography
        bib_json_path = self.assets_dir / "bibliography" / "references.json"
        bib_raw = self.assets_dir / "bibliography" / "references.bib"
        bib_spec = None
        if bib_json_path.exists():
            bib_spec = json.loads(bib_json_path.read_text(encoding="utf-8"))
            bib_html = self._render_bibliography_html(bib_spec)
            bib_tex = self._render_bibliography_latex(bib_spec)
            bib_rel = "bibliography/references.html"
            (self.dist_dir / bib_rel).write_text(bib_html, encoding="utf-8")
            (self.dist_dir / "bibliography/references.tex").write_text(bib_tex, encoding="utf-8")
            bundle[bib_rel] = bib_html
        if bib_raw.exists():
            if bib_spec is not None:
                self._validate_bibliography_parity(bib_spec, bib_raw.read_text(encoding="utf-8"))
            shutil.copyfile(bib_raw, self.dist_dir / "bibliography" / "references.bib")

        # 3. Figures & Interactive Explorer data
        explorer_path = self.assets_dir / "figures" / "exp1_explorer_data.json"
        explorer_data = (
            json.loads(explorer_path.read_text(encoding="utf-8")) if explorer_path.exists() else {}
        )
        if explorer_path.exists():
            rel = "figures/exp1_explorer_data.json"
            shutil.copyfile(explorer_path, self.dist_dir / rel)
            bundle[rel] = explorer_data

        for fig_json in sorted((self.assets_dir / "figures").glob("fig*.json")):
            fspec = json.loads(fig_json.read_text(encoding="utf-8"))
            fspec_with_data = dict(fspec, explorer_data=explorer_data)
            rel_json = f"figures/{fig_json.name}"
            (self.dist_dir / rel_json).write_text(
                json.dumps(fspec_with_data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            bundle[rel_json] = fspec_with_data
            self._compile_vector_figure_pdf(
                fspec, explorer_data, self.dist_dir / "figures" / f"{fig_json.stem}.pdf"
            )

        # 4. Copy CSS and JS web modules
        if (self.web_dir / "css" / "style.css").exists():
            shutil.copyfile(self.web_dir / "css" / "style.css", self.dist_dir / "css" / "style.css")
        for js_file in sorted((self.web_dir / "js").glob("*.js")):
            shutil.copyfile(js_file, self.dist_dir / "js" / js_file.name)

        # 5. External JS bundle for file:// protocol compatibility (still 100% externalized)
        bundle_js = (
            "// Auto-generated external asset bundle for offline file:// viewing.\n"
            "window.__MANUSCRIPT_ASSETS__ = "
            + json.dumps(bundle, ensure_ascii=False, indent=2)
            + ";\n"
        )
        (self.dist_dir / "assets" / "assets_bundle.js").write_text(bundle_js, encoding="utf-8")
        return {k: (v if isinstance(v, str) else json.dumps(v)) for k, v in bundle.items()}

    # -----------------------------------------------------------------------
    # HTML & LaTeX Table Renderers
    # -----------------------------------------------------------------------
    def _render_cell_html(self, raw: object, default_align: str, tag: str = "td") -> str:
        if isinstance(raw, dict):
            text = str(raw.get("text", ""))
            align = str(raw.get("align", default_align))
            colspan = int(raw.get("colspan", 1))
        else:
            text = str(raw)
            align = default_align
            colspan = 1
        escaped = "<br>".join(html.escape(line) for line in text.split("\n"))
        span_attr = f' colspan="{colspan}"' if colspan > 1 else ""
        return f'<{tag} class="{align}"{span_attr}>{escaped}</{tag}>'

    def _render_table_html(self, spec: dict) -> str:
        alignments: list[str] = spec["alignments"]
        lines = ['<div class="imported-table-block">']
        lines.append(f'  <p class="table-caption no-number">{html.escape(spec["caption"])}</p>')
        lines.append('  <table class="results-table">')

        if "panels" in spec:
            ncols = len(alignments)
            lines.append("    <tbody>")
            for panel in spec["panels"]:
                lines.append(
                    f'      <tr class="panel-header"><td colspan="{ncols}" class="left">{html.escape(panel["title"])}</td></tr>'
                )
                hdr_cells = [
                    self._render_cell_html(h, alignments[min(idx, ncols - 1)], tag="th")
                    for idx, h in enumerate(panel["headers"])
                ]
                lines.append("      <tr>" + "".join(hdr_cells) + "</tr>")
                for row in panel["rows"]:
                    row_cells = [
                        self._render_cell_html(c, alignments[min(idx, ncols - 1)], tag="td")
                        for idx, c in enumerate(row)
                    ]
                    lines.append("      <tr>" + "".join(row_cells) + "</tr>")
            lines.append("    </tbody>")
        else:
            lines.append("    <thead>")
            for hrow in spec["headers"]:
                col_cursor = 0
                cells_html: list[str] = []
                for h in hrow:
                    default_align = alignments[min(col_cursor, len(alignments) - 1)]
                    cells_html.append(self._render_cell_html(h, default_align, tag="th"))
                    col_cursor += int(h.get("colspan", 1)) if isinstance(h, dict) else 1
                lines.append("      <tr>" + "".join(cells_html) + "</tr>")
            lines.append("    </thead>")
            lines.append("    <tbody>")
            for row in spec["rows"]:
                row_cells = [
                    self._render_cell_html(c, alignments[idx], tag="td") for idx, c in enumerate(row)
                ]
                lines.append("      <tr>" + "".join(row_cells) + "</tr>")
            for frow in spec.get("footer_rows", []):
                row_cells = [
                    self._render_cell_html(c, alignments[idx], tag="td") for idx, c in enumerate(frow)
                ]
                lines.append('      <tr class="footer-row">' + "".join(row_cells) + "</tr>")
            lines.append("    </tbody>")

        lines.append("  </table>")
        if spec.get("note"):
            lines.append(
                f'  <p class="table-note no-number"><em>Note:</em> {html.escape(spec["note"])}</p>'
            )
        lines.append("</div>")
        return "\n".join(lines) + "\n"

    def _render_cell_latex(self, raw: object, default_align: str, bold: bool = False) -> str:
        align_map = {"left": "l", "center": "c", "right": "r"}
        if isinstance(raw, dict):
            text = str(raw.get("text", ""))
            align = str(raw.get("align", default_align))
            colspan = int(raw.get("colspan", 1))
        else:
            text = str(raw)
            align = default_align
            colspan = 1

        if "\n" in text:
            parts = [escape_latex_text(line) for line in text.split("\n")]
            if bold:
                parts = [f"\\textbf{{{p}}}" for p in parts]
            malign = align_map.get(align, "c")
            joined_lines = r" \\ \relax ".join(parts)
            content = f"\\makecell[{malign}]{{{joined_lines}}}"
        else:
            esc = escape_latex_text(text)
            content = f"\\textbf{{{esc}}}" if (bold and esc) else esc

        if colspan > 1:
            lalign = align_map.get(align, "c")
            return f"\\multicolumn{{{colspan}}}{{{lalign}}}{{{content}}}"
        return content

    def _render_table_latex(self, spec: dict) -> str:
        alignments: list[str] = spec["alignments"]
        colspec: str = spec.get(
            "latex_colspec",
            "".join({"left": "l", "center": "c", "right": "r"}[a] for a in alignments),
        )
        out = [
            r"\begin{table}[htbp]",
            r"\centering",
            r"\small",
            f"\\caption*{{{escape_latex_text(spec['caption'])}}}",
            r"\resizebox{\ifdim\width>\textwidth\textwidth\else\width\fi}{!}{%",
            f"\\begin{{tabular}}{{{colspec}}}",
            r"\toprule",
        ]

        if "panels" in spec:
            ncols = len(alignments)
            for p_idx, panel in enumerate(spec["panels"]):
                if p_idx > 0:
                    out.append(r"\midrule")
                out.append(
                    f"\\multicolumn{{{ncols}}}{{l}}{{\\textit{{{escape_latex_text(panel['title'])}}}}} \\\\"
                )
                hdr = " & ".join(
                    self._render_cell_latex(h, alignments[min(i, ncols - 1)], bold=True)
                    for i, h in enumerate(panel["headers"])
                )
                out.append(hdr + r" \\")
                out.append(r"\midrule")
                for row in panel["rows"]:
                    r_str = " & ".join(
                        self._render_cell_latex(c, alignments[min(i, ncols - 1)], bold=False)
                        for i, c in enumerate(row)
                    )
                    out.append(r_str + r" \\")
        else:
            for h_idx, hrow in enumerate(spec["headers"]):
                col_cursor = 0
                hcells: list[str] = []
                cmidrules: list[str] = []
                for h in hrow:
                    default_align = alignments[min(col_cursor, len(alignments) - 1)]
                    hcells.append(self._render_cell_latex(h, default_align, bold=True))
                    if isinstance(h, dict) and "cmidrule" in h:
                        lo, hi = h["cmidrule"]
                        cmidrules.append(f"\\cmidrule(lr){{{lo}-{hi}}}")
                    col_cursor += int(h.get("colspan", 1)) if isinstance(h, dict) else 1
                out.append(" & ".join(hcells) + r" \\")
                if cmidrules:
                    out.append(" ".join(cmidrules))
                elif h_idx == len(spec["headers"]) - 1:
                    out.append(r"\midrule")

            for r_idx, row in enumerate(spec["rows"]):
                if r_idx > 0 and any("\n" in str(c) for c in row):
                    out.append(r"\addlinespace[4pt]")
                r_str = " & ".join(
                    self._render_cell_latex(c, alignments[i], bold=False) for i, c in enumerate(row)
                )
                out.append(r_str + r" \\")

            if spec.get("footer_rows"):
                out.append(r"\midrule")
                for frow in spec["footer_rows"]:
                    r_str = " & ".join(
                        self._render_cell_latex(c, alignments[i], bold=False)
                        for i, c in enumerate(frow)
                    )
                    out.append(r_str + r" \\")

        out.append(r"\bottomrule")
        out.append(r"\end{tabular}%")
        out.append(r"}")
        if spec.get("note"):
            out.append(
                r"\vspace{4pt}\begin{minipage}{0.96\textwidth}\footnotesize\textit{Note:} "
                + escape_latex_text(spec["note"])
                + r"\end{minipage}"
            )
        out.append(r"\end{table}")
        return "\n".join(out) + "\n"

    # -----------------------------------------------------------------------
    # Bibliography Renderers
    # -----------------------------------------------------------------------
    @staticmethod
    def _validate_bibliography_parity(bib_spec: dict, bib_raw_text: str) -> None:
        json_keys = [e["key"] for e in bib_spec.get("entries", [])]
        bib_keys = re.findall(r"@\w+\{([^,]+),", bib_raw_text)
        if json_keys != bib_keys:
            missing_in_bib = sorted(set(json_keys) - set(bib_keys))
            extra_in_bib = sorted(set(bib_keys) - set(json_keys))
            raise ValueError(
                "Bibliography parity failure between references.json and references.bib: "
                f"missing_in_bib={missing_in_bib}, extra_in_bib={extra_in_bib}, "
                f"json_count={len(json_keys)}, bib_count={len(bib_keys)}"
            )

    def _render_bibliography_html(self, bib_spec: dict) -> str:
        lines = ['<div class="imported-bibliography-block">']
        for entry in bib_spec["entries"]:
            body = format_chicago_html(entry["chicago"], entry.get("url"))
            lines.append(
                f'  <p class="bib-entry no-number" data-cite-key="{html.escape(entry["key"])}">{body}</p>'
            )
        lines.append("</div>")
        return "\n".join(lines) + "\n"

    def _render_bibliography_latex(self, bib_spec: dict) -> str:
        lines = [r"\begingroup", r"\sloppy", r"\setlength{\parskip}{6pt}", r"\setlength{\parindent}{0pt}"]
        for entry in bib_spec["entries"]:
            body = format_chicago_latex(entry["chicago"], entry.get("url"))
            lines.append(r"\noindent\hangindent=2em\hangafter=1 " + body + "\n")
        lines.append(r"\endgroup")
        return "\n".join(lines) + "\n"

    # -----------------------------------------------------------------------
    # Standalone Vector PDF Figure Compiler (via xelatex + TikZ)
    # -----------------------------------------------------------------------
    def _compile_vector_figure_pdf(self, fspec: dict, explorer_data: dict, out_pdf: Path) -> None:
        """Generate a clean standalone vector PDF figure via TikZ so \\importfigure compiles natively."""
        if not shutil.which("xelatex"):
            return
        kind = fspec.get("kind")
        tikz_body = self._build_tikz_for_figure(kind, explorer_data)
        tex_doc = "\n".join(
            [
                r"\documentclass[tikz,border=8pt]{standalone}",
                r"\usepackage{fontspec}",
                r"\begin{document}",
                tikz_body,
                r"\end{document}",
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            tex_file = tmp_path / "fig.tex"
            tex_file.write_text(tex_doc, encoding="utf-8")
            subprocess.run(
                ["xelatex", "-interaction=nonstopmode", "-halt-on-error", "fig.tex"],
                cwd=tmp_path,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            shutil.copyfile(tmp_path / "fig.pdf", out_pdf)

    def _build_tikz_for_figure(self, kind: str | None, data: dict) -> str:
        if kind == "lopsided_price_error" and "lopsided_price_error" in data:
            rows = data["lopsided_price_error"]
            bars: list[str] = [
                r"\begin{tikzpicture}[x=0.65cm,y=0.65cm]",
                r"\draw[->,thick] (0,0) -- (14.5,0) node[right]{\small Price error (units)};",
                r"\draw[dashed,green!55!black,thick] (6.8,0) -- (6.8,7.6) node[above]{\scriptsize 5-unit margin};",
            ]
            for idx, r in enumerate(reversed(rows)):
                y = idx + 0.6
                val = float(r["error"])
                color = "gray!65" if r["kind"] == "benchmark" else "blue!60!black"
                name = escape_latex_text(r["name"])
                bars.append(f"\\fill[{color}] (0,{y:.2f}) rectangle ({val:.2f},{y + 0.55:.2f});")
                bars.append(f"\\node[left] at (-0.15,{y + 0.27:.2f}) {{\\scriptsize {name}}};")
                bars.append(f"\\node[right] at ({val + 0.1:.2f},{y + 0.27:.2f}) {{\\scriptsize {val:.1f}}};")
            bars.append(r"\end{tikzpicture}")
            return "\n".join(bars)

        if kind == "schedules" and "markets" in data:
            sym = data["markets"]["symmetric"]
            pts_b = " -- ".join(f"({i+1},{v/10:.2f})" for i, v in enumerate(sym["buyers_wtp"]))
            pts_s = " -- ".join(f"({i+1},{c/10:.2f})" for i, c in enumerate(sym["sellers_wta"]))
            return "\n".join(
                [
                    r"\begin{tikzpicture}[x=0.62cm,y=0.45cm]",
                    r"\draw[->,thick] (0.5,0) -- (16,0) node[right]{\small Unit};",
                    r"\draw[->,thick] (0.5,0) -- (0.5,12) node[above]{\small Price / 10};",
                    r"\fill[green!20,opacity=0.6] (0.5,5.9) rectangle (15.5,6.1);",
                    f"\\draw[blue!70!black,very thick] {pts_b} node[right]{{\\scriptsize Demand}};",
                    f"\\draw[red!75!black,very thick] {pts_s} node[right]{{\\scriptsize Supply}};",
                    r"\end{tikzpicture}",
                ]
            )

        # Default: institutional_compression bar summary (LS-U vs LS-B)
        traders = data.get("efficiency_by_setting", {}).get("traders", [])
        lines = [
            r"\begin{tikzpicture}[x=0.10cm,y=0.75cm]",
            r"\draw[->,thick] (0,0) -- (104,0) node[right]{\small Efficiency (\%)};",
        ]
        for idx, t in enumerate(reversed(traders)):
            y = idx + 0.5
            lsu = float(t["values"][0])
            lsb = float(t["values"][2])
            name = escape_latex_text(t["name"])
            lines.append(f"\\fill[orange!75!black] (0,{y:.2f}) rectangle ({lsu:.2f},{y + 0.28:.2f});")
            lines.append(f"\\fill[blue!65!black] (0,{y + 0.30:.2f}) rectangle ({lsb:.2f},{y + 0.58:.2f});")
            lines.append(f"\\node[left] at (-1,{y + 0.29:.2f}) {{\\scriptsize {name}}};")
        lines.append(r"\end{tikzpicture}")
        return "\n".join(lines)
