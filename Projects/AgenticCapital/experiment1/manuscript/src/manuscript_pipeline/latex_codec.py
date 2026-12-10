"""Bidirectional LaTeX Codec (`Document IR <-> Academic LaTeX`).

Emits publication-ready LaTeX compatible with `xelatex` (and `pdflatex`) where
all tables, figures, widgets, and bibliography entries are imported strictly via
semantic macros (`\\importtable`, `\\importfigure`, `\\importbibliography`,
`\\webwidget`), and parses such LaTeX manuscripts losslessly back into `Document`.
"""
from __future__ import annotations

import re

from .assets import escape_latex_text
from .ir import (
    BlockNode,
    BlockquoteBlock,
    CodeSpan,
    Document,
    DocumentMetadata,
    EmphSpan,
    FootnoteDef,
    FootnoteRefSpan,
    ImportedAssetBlock,
    InlineNode,
    LinkSpan,
    ListBlock,
    MathSpan,
    ParagraphBlock,
    SectionNode,
    StrongSpan,
    SubheadingBlock,
    TextSpan,
    merge_adjacent_text,
    validate_latex_no_hardcoded_assets,
)


# ---------------------------------------------------------------------------
# IR -> LaTeX
# ---------------------------------------------------------------------------
def _render_inlines_latex(
    nodes: tuple[InlineNode, ...], fn_map: dict[str, FootnoteDef]
) -> str:
    parts: list[str] = []
    for node in nodes:
        if isinstance(node, TextSpan):
            parts.append(escape_latex_text(node.text))
        elif isinstance(node, EmphSpan):
            parts.append(r"\emph{" + _render_inlines_latex(node.children, fn_map) + "}")
        elif isinstance(node, StrongSpan):
            parts.append(r"\textbf{" + _render_inlines_latex(node.children, fn_map) + "}")
        elif isinstance(node, CodeSpan):
            parts.append(r"\texttt{" + escape_latex_text(node.code) + "}")
        elif isinstance(node, MathSpan):
            parts.append(f"${node.latex}$")
        elif isinstance(node, LinkSpan):
            if (
                len(node.children) == 1
                and isinstance(node.children[0], TextSpan)
                and node.children[0].text == node.href
            ):
                parts.append(f"\\url{{{node.href}}}")
            else:
                parts.append(
                    f"\\href{{{node.href}}}{{{_render_inlines_latex(node.children, fn_map)}}}"
                )
        elif isinstance(node, FootnoteRefSpan):
            fn = fn_map.get(node.number)
            body = _render_inlines_latex(fn.inlines, fn_map) if fn else ""
            parts.append(r"\footnote{" + body + "}")
    return "".join(parts)


def _render_block_latex(block: BlockNode, fn_map: dict[str, FootnoteDef]) -> str:
    if isinstance(block, ParagraphBlock):
        prefix = "% NO_NUMBER\n" if not block.numbered else ""
        return prefix + _render_inlines_latex(block.inlines, fn_map)
    if isinstance(block, SubheadingBlock):
        cmd = "subsection*" if block.level == 3 else "subsubsection*"
        return f"\\{cmd}{{{escape_latex_text(block.title)}}}"
    if isinstance(block, BlockquoteBlock):
        return (
            "\\begin{quote}\n"
            + _render_inlines_latex(block.inlines, fn_map)
            + "\n\\end{quote}"
        )
    if isinstance(block, ListBlock):
        env = "enumerate" if block.ordered else "itemize"
        items = "\n".join(
            "  \\item " + _render_inlines_latex(item, fn_map) for item in block.items
        )
        return f"\\begin{{{env}}}\n{items}\n\\end{{{env}}}"
    if isinstance(block, ImportedAssetBlock):
        if block.asset_type == "table":
            return (
                f"\\importtable{{{block.asset_id}}}{{{block.latex_src}}}{{{block.html_src}}}"
            )
        if block.asset_type == "figure":
            return (
                f"\\importfigure{{{block.asset_id}}}{{{block.latex_src}}}{{{block.html_src}}}"
                f"{{{escape_latex_text(block.caption)}}}{{{escape_latex_text(block.note)}}}"
            )
        if block.asset_type == "bibliography":
            return f"\\importbibliography{{{block.latex_src}}}{{{block.html_src}}}"
        if block.asset_type == "widget":
            return f"\\webwidget{{{block.asset_id}}}{{{block.html_src}}}"
    raise TypeError(f"Unsupported block node: {type(block)!r}")


def _render_authors_and_affiliations_latex(authors: str, affiliations: str) -> list[str]:
    author_list = [a.strip() for a in authors.split(",") if a.strip()]
    affil_list = [a.strip() for a in affiliations.split(";") if a.strip()]
    if not affil_list:
        return [r"  {\normalsize \ManuscriptAuthors\par}"]
    author_parts = []
    for idx, name in enumerate(author_list):
        esc = escape_latex_text(name)
        if idx < len(affil_list):
            lbl = chr(ord("a") + idx)
            author_parts.append(
                f"\\hypertarget{{author-{lbl}}}{{{esc}}}\\hyperlink{{affil-{lbl}}}{{\\textsuperscript{{{lbl}}}}}"
            )
        else:
            author_parts.append(esc)
    affil_parts = []
    for idx, affil in enumerate(affil_list):
        lbl = chr(ord("a") + idx)
        esc = escape_latex_text(affil)
        affil_parts.append(
            f"\\hypertarget{{affil-{lbl}}}{{\\hyperlink{{author-{lbl}}}{{\\textsuperscript{{{lbl}}}}}{esc}}}"
        )
    return [
        f"  {{\\normalsize {', '.join(author_parts)}\\par}}",
        r"  \vspace{3pt}",
        f"  {{\\small {'; '.join(affil_parts)}\\par}}",
    ]


def ir_to_latex(doc: Document) -> str:
    """Render a Document IR into an academic LaTeX manuscript with imported external assets."""
    m = doc.metadata
    fn_map = {fn.number: fn for fn in doc.footnotes}

    lines: list[str] = [
        "% Auto-generated by manuscript_pipeline (bidirectional HTML <-> LaTeX)",
        r"\documentclass[12pt]{article}",
        r"\usepackage[margin=1in]{geometry}",
        r"\usepackage{iftex}",
        r"\ifPDFTeX",
        r"  \usepackage[T1]{fontenc}",
        r"  \usepackage[utf8]{inputenc}",
        r"  \usepackage{lmodern}",
        r"  \DeclareUnicodeCharacter{2212}{\ensuremath{-}}",
        r"\else",
        r"  \usepackage{fontspec}",
        r"  \defaultfontfeatures{Ligatures=TeX}",
        r"\fi",
        r"\usepackage{amsmath,amssymb}",
        r"\usepackage{booktabs,array,makecell,multirow}",
        r"\usepackage{caption}",
        r"\usepackage{graphicx}",
        r"\usepackage{setspace}",
        r"\usepackage{xurl}",
        r"\usepackage[hidelinks]{hyperref}",
        r"\setlength{\parskip}{6pt plus 2pt minus 1pt}",
        r"\setlength{\parindent}{0pt}",
        r"\onehalfspacing",
        "",
        "% Semantic external-asset import macros (zero hardcoded tables, figures, or references)",
        r"\DeclareRobustCommand{\uMinus}{\ensuremath{-}}",
        r"\newcommand{\importtable}[3]{\input{#2}}",
        r"\newcommand{\importfigure}[5]{%",
        r"  \begin{figure}[htbp]\centering",
        r"  \includegraphics[width=0.88\textwidth]{#2}",
        r"  \caption*{#4}",
        r"  \ifx&#5&\else\vspace{2pt}{\footnotesize\textit{#5}\par}\fi",
        r"  \end{figure}%",
        r"}",
        r"\newcommand{\importbibliography}[2]{\input{#1}}",
        r"\newcommand{\webwidget}[2]{}",
        "",
        f"\\newcommand{{\\ManuscriptTitle}}{{{escape_latex_text(m.title)}}}",
        f"\\newcommand{{\\ManuscriptSubtitle}}{{{escape_latex_text(m.subtitle)}}}",
        f"\\newcommand{{\\ManuscriptAuthors}}{{{escape_latex_text(m.authors)}}}",
        *(
            [f"\\newcommand{{\\ManuscriptAffiliations}}{{{escape_latex_text(m.affiliations)}}}"]
            if m.affiliations else []
        ),
        f"\\newcommand{{\\ManuscriptDateNote}}{{{escape_latex_text(m.date_note)}}}",
        f"\\newcommand{{\\ManuscriptPdfFile}}{{{escape_latex_text(m.pdf_filename)}}}",
        f"\\newcommand{{\\ManuscriptWPNotice}}{{{escape_latex_text(m.working_paper_notice)}}}",
        "",
        r"\begin{document}",
        "",
        r"\begin{center}",
        r"  {\LARGE\bfseries \ManuscriptTitle\par}",
        r"  \vspace{4pt}",
        r"  {\Large\bfseries \ManuscriptSubtitle\par}",
        r"  \vspace{10pt}",
        *_render_authors_and_affiliations_latex(m.authors, m.affiliations),
        r"  \vspace{3pt}",
        r"  {\small\itshape \ManuscriptDateNote\par}",
        r"\end{center}",
        r"\vspace{8pt}",
        "",
        "% SECTION:Abstract",
        r"\section*{Abstract}",
        "",
    ]

    for blk in doc.abstract_blocks:
        # Abstract paragraphs are intrinsically unnumbered in IR
        if isinstance(blk, ParagraphBlock):
            lines.append(_render_inlines_latex(blk.inlines, fn_map))
        else:
            lines.append(_render_block_latex(blk, fn_map))
        lines.append("")

    if m.working_paper_notice:
        lines.append(r"{\small\itshape \ManuscriptWPNotice\par}")
        lines.append("")

    for sec in doc.sections:
        if sec.section_id == "AppendixTables":
            lines.append(r"\clearpage")
        lines.append(f"% SECTION:{sec.section_id}")
        lines.append(f"\\section*{{{escape_latex_text(sec.heading)}}}")
        lines.append(f"\\label{{{sec.section_id}}}")
        lines.append("")
        for blk in sec.blocks:
            lines.append(_render_block_latex(blk, fn_map))
            lines.append("")

    lines.append(r"\end{document}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# LaTeX -> IR (Recursive brace-aware parser)
# ---------------------------------------------------------------------------
_UNESCAPE_PAIRS = (
    (r"\uMinus{}", "−"),
    (r"\textbackslash{}", "\\"),
    (r"\textasciitilde{}", "~"),
    (r"\textasciicircum{}", "^"),
    (r"\&", "&"),
    (r"\%", "%"),
    (r"\$", "$"),
    (r"\#", "#"),
    (r"\_", "_"),
    (r"\{", "{"),
    (r"\}", "}"),
)


def _unescape_latex_text(raw: str) -> str:
    out = raw
    for src, dst in _UNESCAPE_PAIRS:
        out = out.replace(src, dst)
    return re.sub(r"\s+", " ", out)


def _read_braced(text: str, pos: int) -> tuple[str, int]:
    """Read `{...}` starting at `pos` (where `text[pos] == '{'`), returning `(inner, next_pos)`."""
    if pos >= len(text) or text[pos] != "{":
        raise ValueError(f"Expected '{{' at position {pos} in LaTeX input.")
    depth = 0
    i = pos
    start = pos + 1
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i], i + 1
        i += 1
    raise ValueError("Unbalanced '{' in LaTeX input.")


def _parse_inlines_latex(text: str, footnotes: list[FootnoteDef]) -> tuple[InlineNode, ...]:
    nodes: list[InlineNode] = []
    buf: list[str] = []
    i = 0
    n = len(text)

    def flush_buf() -> None:
        if buf:
            raw = "".join(buf)
            buf.clear()
            unesc = _unescape_latex_text(raw)
            if unesc:
                nodes.append(TextSpan(unesc))

    while i < n:
        ch = text[i]
        # Inline math $...$ (but not escaped \$)
        if ch == "$":
            end = text.find("$", i + 1)
            if end != -1:
                flush_buf()
                nodes.append(MathSpan(text[i + 1 : end]))
                i = end + 1
                continue

        if ch == "\\":
            # Check known inline macros before escaped specials
            matched_macro = False
            for cmd in ("emph", "textit", "textbf", "texttt", "href", "url", "footnote"):
                prefix = "\\" + cmd + "{"
                if text.startswith(prefix, i):
                    flush_buf()
                    arg1, next_i = _read_braced(text, i + len(cmd) + 1)
                    if cmd in ("emph", "textit"):
                        nodes.append(EmphSpan(_parse_inlines_latex(arg1, footnotes)))
                    elif cmd == "textbf":
                        nodes.append(StrongSpan(_parse_inlines_latex(arg1, footnotes)))
                    elif cmd == "texttt":
                        nodes.append(CodeSpan(_unescape_latex_text(arg1)))
                    elif cmd == "href":
                        arg2, next_i = _read_braced(text, next_i)
                        nodes.append(LinkSpan(arg1, _parse_inlines_latex(arg2, footnotes)))
                    elif cmd == "url":
                        nodes.append(LinkSpan(arg1, (TextSpan(arg1),)))
                    elif cmd == "footnote":
                        fn_inlines = _parse_inlines_latex(arg1, footnotes)
                        fn_num = str(len(footnotes) + 1)
                        footnotes.append(FootnoteDef(number=fn_num, inlines=fn_inlines))
                        nodes.append(FootnoteRefSpan(number=fn_num))
                    i = next_i
                    matched_macro = True
                    break
            if matched_macro:
                continue

            # Escaped character or macro token kept in text buffer for _unescape_latex_text
            for esc_tok, _ in _UNESCAPE_PAIRS:
                if text.startswith(esc_tok, i):
                    buf.append(esc_tok)
                    i += len(esc_tok)
                    matched_macro = True
                    break
            if matched_macro:
                continue

        buf.append(ch)
        i += 1

    flush_buf()
    cleaned = merge_adjacent_text(nodes)
    if cleaned and isinstance(cleaned[0], TextSpan):
        t0 = cleaned[0].text.lstrip()
        cleaned = ((TextSpan(t0),) if t0 else ()) + cleaned[1:]
    if cleaned and isinstance(cleaned[-1], TextSpan):
        tn = cleaned[-1].text.rstrip()
        cleaned = cleaned[:-1] + ((TextSpan(tn),) if tn else ())
    return cleaned


def _extract_preamble_cmd(preamble: str, cmd_name: str, default: str = "") -> str:
    needle = f"\\newcommand{{\\{cmd_name}}}"
    idx = preamble.find(needle)
    if idx == -1:
        return default
    brace_pos = preamble.find("{", idx + len(needle))
    if brace_pos == -1:
        return default
    val, _ = _read_braced(preamble, brace_pos)
    return _unescape_latex_text(val).strip()


def _parse_n_args(text: str, start_brace: int, count: int) -> tuple[list[str], int]:
    args: list[str] = []
    pos = start_brace
    for _ in range(count):
        while pos < len(text) and text[pos].isspace():
            pos += 1
        arg, pos = _read_braced(text, pos)
        args.append(arg)
    return args, pos


def _parse_section_blocks(
    raw_chunk: str, footnotes: list[FootnoteDef], *, is_abstract: bool = False
) -> tuple[BlockNode, ...]:
    blocks: list[BlockNode] = []
    # Strip trailing working-paper notice macro line in abstract
    chunk = re.sub(r"\{\\small\\itshape\s*\\ManuscriptWPNotice\\par\}", "", raw_chunk)
    # Strip \label{...} and page-break hints (\clearpage)
    chunk = re.sub(r"\\label\{[^}]*\}", "", chunk)
    chunk = re.sub(r"\\clearpage\b", "", chunk)

    # Split into blank-line-separated paragraphs/environments
    raw_paras = re.split(r"\n\s*\n", chunk.strip())
    for para in raw_paras:
        p = para.strip()
        if not p:
            continue

        numbered = not is_abstract
        if p.startswith("% NO_NUMBER"):
            numbered = False
            p = "\n".join(p.splitlines()[1:]).strip()
        if not p or p.startswith("%"):
            continue

        if p.startswith(r"\subsection*{"):
            arg, _ = _read_braced(p, len(r"\subsection*"))
            blocks.append(SubheadingBlock(title=_unescape_latex_text(arg).strip(), level=3))
        elif p.startswith(r"\subsubsection*{"):
            arg, _ = _read_braced(p, len(r"\subsubsection*"))
            blocks.append(SubheadingBlock(title=_unescape_latex_text(arg).strip(), level=4))
        elif p.startswith(r"\begin{quote}"):
            inner = re.sub(r"^\\begin\{quote\}\s*|\s*\\end\{quote\}$", "", p, flags=re.DOTALL)
            blocks.append(BlockquoteBlock(inlines=_parse_inlines_latex(inner.strip(), footnotes)))
        elif p.startswith(r"\begin{itemize}") or p.startswith(r"\begin{enumerate}"):
            ordered = p.startswith(r"\begin{enumerate}")
            inner = re.sub(
                r"^\\begin\{(?:itemize|enumerate)\}\s*|\s*\\end\{(?:itemize|enumerate)\}$",
                "",
                p,
                flags=re.DOTALL,
            )
            raw_items = [it.strip() for it in re.split(r"\\item\s+", inner) if it.strip()]
            items = tuple(_parse_inlines_latex(it, footnotes) for it in raw_items)
            blocks.append(ListBlock(items=items, ordered=ordered))
        elif p.startswith(r"\importtable{"):
            args, _ = _parse_n_args(p, len(r"\importtable"), 3)
            blocks.append(
                ImportedAssetBlock(
                    asset_type="table",
                    asset_id=args[0],
                    latex_src=args[1],
                    html_src=args[2],
                )
            )
        elif p.startswith(r"\importfigure{"):
            args, _ = _parse_n_args(p, len(r"\importfigure"), 5)
            blocks.append(
                ImportedAssetBlock(
                    asset_type="figure",
                    asset_id=args[0],
                    latex_src=args[1],
                    html_src=args[2],
                    caption=_unescape_latex_text(args[3]).strip(),
                    note=_unescape_latex_text(args[4]).strip(),
                )
            )
        elif p.startswith(r"\importbibliography{"):
            args, _ = _parse_n_args(p, len(r"\importbibliography"), 2)
            blocks.append(
                ImportedAssetBlock(
                    asset_type="bibliography",
                    asset_id="bibliography",
                    latex_src=args[0],
                    html_src=args[1],
                )
            )
        elif p.startswith(r"\webwidget{"):
            args, _ = _parse_n_args(p, len(r"\webwidget"), 2)
            blocks.append(
                ImportedAssetBlock(
                    asset_type="widget",
                    asset_id=args[0],
                    latex_src=args[1],
                    html_src=args[1],
                )
            )
        else:
            inlines = _parse_inlines_latex(p, footnotes)
            if inlines:
                blocks.append(ParagraphBlock(inlines=inlines, numbered=numbered))

    return tuple(blocks)


def latex_to_ir(latex_text: str) -> Document:
    """Parse an academic LaTeX manuscript with imported external assets into a Document IR."""
    validate_latex_no_hardcoded_assets(latex_text)

    doc_match = re.search(r"(.*?)\\begin\{document\}(.*?)\\end\{document\}", latex_text, flags=re.DOTALL)
    if not doc_match:
        raise ValueError("LaTeX manuscript is missing \\begin{document} ... \\end{document}.")
    preamble, body = doc_match.group(1), doc_match.group(2)

    metadata = DocumentMetadata(
        title=_extract_preamble_cmd(preamble, "ManuscriptTitle"),
        subtitle=_extract_preamble_cmd(preamble, "ManuscriptSubtitle"),
        authors=_extract_preamble_cmd(preamble, "ManuscriptAuthors"),
        date_note=_extract_preamble_cmd(preamble, "ManuscriptDateNote"),
        pdf_filename=_extract_preamble_cmd(preamble, "ManuscriptPdfFile", "manuscript.pdf"),
        working_paper_notice=_extract_preamble_cmd(preamble, "ManuscriptWPNotice"),
        affiliations=_extract_preamble_cmd(preamble, "ManuscriptAffiliations"),
    )

    # Remove title center block at top of body
    body = re.sub(r"\\begin\{center\}.*?\\end\{center\}\s*(?:\\vspace\{[^}]*\})?", "", body, count=1, flags=re.DOTALL)

    # Split body into sections on `% SECTION:<id>\n\section*{<heading>}` or `\section*{<heading>}`
    sec_pattern = re.compile(
        r"(?:%\s*SECTION:(?P<sid>[A-Za-z0-9_-]+)\s*\n)?\\section\*\{(?P<head>[^}]*)\}",
        flags=re.MULTILINE,
    )
    matches = list(sec_pattern.finditer(body))
    footnotes: list[FootnoteDef] = []
    abstract_blocks: tuple[BlockNode, ...] = ()
    sections: list[SectionNode] = []

    for idx, m in enumerate(matches):
        sid = m.group("sid") or ""
        heading = _unescape_latex_text(m.group("head")).strip()
        if not sid:
            sid = re.sub(r"[^A-Za-z0-9]+", "", heading) or f"Section{idx}"
        chunk_start = m.end()
        chunk_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        raw_chunk = body[chunk_start:chunk_end]

        if sid == "Abstract" or heading.lower() == "abstract":
            abstract_blocks = _parse_section_blocks(raw_chunk, footnotes, is_abstract=True)
        else:
            blocks = _parse_section_blocks(raw_chunk, footnotes, is_abstract=False)
            sections.append(SectionNode(section_id=sid, heading=heading, blocks=blocks))

    return Document(
        metadata=metadata,
        abstract_blocks=abstract_blocks,
        sections=tuple(sections),
        footnotes=tuple(footnotes),
    )
