"""Bidirectional HTML Codec (`Document IR <-> commodityMoney-standard HTML`).

Emits and parses interactive HTML manuscripts conforming to the commodityMoney
working-paper layout (`sidebar`, `main-content`, `.section_div`, `.no-number`,
dynamic external asset containers, MathJax 3, and Plotly 2.27) while enforcing
the zero-hardcoding rule for tables, figures, and bibliography entries.
"""
from __future__ import annotations

import html
import re
from ._html_dom import HtmlElement, parse_html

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
    validate_html_no_hardcoded_assets,
)


# ---------------------------------------------------------------------------
# IR -> HTML
# ---------------------------------------------------------------------------
def _render_inlines_html(nodes: tuple[InlineNode, ...]) -> str:
    parts: list[str] = []
    for node in nodes:
        if isinstance(node, TextSpan):
            parts.append(html.escape(node.text))
        elif isinstance(node, EmphSpan):
            parts.append(f"<em>{_render_inlines_html(node.children)}</em>")
        elif isinstance(node, StrongSpan):
            parts.append(f"<strong>{_render_inlines_html(node.children)}</strong>")
        elif isinstance(node, CodeSpan):
            parts.append(f"<code>{html.escape(node.code)}</code>")
        elif isinstance(node, MathSpan):
            parts.append(f"${html.escape(node.latex)}$")
        elif isinstance(node, LinkSpan):
            parts.append(
                f'<a href="{html.escape(node.href)}">{_render_inlines_html(node.children)}</a>'
            )
        elif isinstance(node, FootnoteRefSpan):
            n = html.escape(node.number)
            parts.append(f'<sup><a href="#fn{n}" id="ref{n}">{n}</a></sup>')
    return "".join(parts)


def _render_block_html(block: BlockNode, *, force_no_number: bool = False) -> str:
    if isinstance(block, ParagraphBlock):
        no_num = force_no_number or (not block.numbered)
        cls_attr = ' class="no-number"' if no_num else ""
        return f"<p{cls_attr}>{_render_inlines_html(block.inlines)}</p>"
    if isinstance(block, SubheadingBlock):
        lvl = max(3, min(4, block.level))
        return f"<h{lvl}>{html.escape(block.title)}</h{lvl}>"
    if isinstance(block, BlockquoteBlock):
        return f"<blockquote>{_render_inlines_html(block.inlines)}</blockquote>"
    if isinstance(block, ListBlock):
        tag = "ol" if block.ordered else "ul"
        items = "\n".join(f"  <li>{_render_inlines_html(item)}</li>" for item in block.items)
        return f"<{tag}>\n{items}\n</{tag}>"
    if isinstance(block, ImportedAssetBlock):
        attrs = [
            f'id="{html.escape(block.asset_id)}-container"',
            'class="imported-asset"',
            f'data-asset-type="{html.escape(block.asset_type)}"',
            f'data-asset-id="{html.escape(block.asset_id)}"',
            f'data-src="{html.escape(block.html_src)}"',
            f'data-latex-src="{html.escape(block.latex_src)}"',
        ]
        if block.caption:
            attrs.append(f'data-caption="{html.escape(block.caption)}"')
        if block.note:
            attrs.append(f'data-note="{html.escape(block.note)}"')
        return f"<div {' '.join(attrs)}></div>"
    raise TypeError(f"Unsupported block node: {type(block)!r}")


def _render_authors_and_affiliations_html(authors: str, affiliations: str) -> list[str]:
    author_list = [a.strip() for a in authors.split(",") if a.strip()]
    affil_list = [a.strip() for a in affiliations.split(";") if a.strip()]
    if not affil_list:
        return [
            f'        <p class="no-number doc-authors" style="text-align: right; font-weight: bold; line-height: 1.2; padding-right: 50px;">{html.escape(authors)}</p>'
        ]
    # Pair each author with a, b, c... hyperlinked superscript footnote markers
    author_parts = []
    for idx, name in enumerate(author_list):
        if idx < len(affil_list):
            lbl = chr(ord("a") + idx)
            author_parts.append(
                f'{html.escape(name)}<sup><a href="#affil-{lbl}" id="author-{lbl}">{lbl}</a></sup>'
            )
        else:
            author_parts.append(html.escape(name))
    affil_parts = []
    for idx, affil in enumerate(affil_list):
        lbl = chr(ord("a") + idx)
        affil_parts.append(
            f'<span id="affil-{lbl}"><sup><a href="#author-{lbl}">{lbl}</a></sup>{html.escape(affil)}</span>'
        )
    return [
        f'        <p class="no-number doc-authors" style="text-align: right; font-weight: bold; line-height: 1.2; padding-right: 50px;">{", ".join(author_parts)}</p>',
        f'        <p class="no-number doc-affiliations" style="text-align: right; line-height: 1.2; padding-right: 50px; font-size: 0.95em; color: #333;">{"; ".join(affil_parts)}</p>',
    ]


def ir_to_html(doc: Document) -> str:
    """Render a Document IR to a commodityMoney-standard interactive HTML document."""
    m = doc.metadata
    lines: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '    <meta charset="utf-8"/>',
        '    <meta content="width=device-width, initial-scale=1.0, user-scalable=yes" name="viewport"/>',
        f"    <title>{html.escape(m.title)}: {html.escape(m.subtitle)}</title>",
        '    <link href="./css/style.css" rel="stylesheet"/>',
        "    <!-- Plotly.js for interactive figures -->",
        '    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>',
        "    <script>",
        "        window.MathJax = {",
        "            tex: { inlineMath: [['$', '$'], ['\\\\(', '\\\\)']] },",
        "            svg: { fontCache: 'local' }",
        "        };",
        "    </script>",
        '    <script src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-svg.js"></script>',
        "</head>",
        "<body>",
        '<aside class="sidebar">',
        '    <h3 style="text-align: center;">Content</h3>',
        '    <ul id="sidebarList"></ul>',
        "</aside>",
        '<div class="main-content">',
        '    <div class="interactive-toolbar no-print" data-pin-scope="impacted-assets" aria-label="Interactive controls" aria-hidden="true">',
        '        <span class="toolbar-label">Highlight agent across tables:</span>',
        '        <button type="button" class="agent-chip" data-agent="GPT-4o-mini">GPT-4o-mini</button>',
        '        <button type="button" class="agent-chip" data-agent="Gemma">Gemma</button>',
        '        <button type="button" class="agent-chip" data-agent="Gemini">Gemini</button>',
        '        <button type="button" class="agent-chip" data-agent="Jev">Jev</button>',
        '        <button type="button" class="agent-chip" data-agent="Luna">Luna</button>',
        '        <a id="jump-interactive-link" href="#table2-container" style="margin-left:auto;color:#1f5aa6;text-decoration:none;font-weight:600;">Jump to Table 2: The traders &uarr;</a>',
        "    </div>",
        '    <div class="section_div" id="Abstract" style="margin:5%;">',
        f'        <p class="no-number doc-title" style="text-align: center; font-size: 30px; font-weight: bold; line-height: 1.15; padding-right: 50px;">{html.escape(m.title)}</p>',
        f'        <p class="no-number doc-subtitle" style="text-align: center; font-size: 24px; font-weight: bold; line-height: 1.15; padding-right: 50px; margin-top: 6px !important;">{html.escape(m.subtitle)}</p>',
        *_render_authors_and_affiliations_html(m.authors, m.affiliations),
        f'        <p class="no-number doc-date" style="text-align: right; font-style: italic; line-height: 1.2; padding-right: 50px;">{html.escape(m.date_note)}</p>',
        f'        <p class="no-number doc-pdf-link" style="text-align: right; padding-right: 50px;"><a href="./{html.escape(m.pdf_filename)}">View PDF</a></p>',
        "        <h2>Abstract</h2>",
    ]

    for blk in doc.abstract_blocks:
        lines.append("        " + _render_block_html(blk, force_no_number=True))
    if m.working_paper_notice:
        lines.append(
            f'        <p class="no-number doc-wp-notice" style="line-height: 1.2; font-style: italic; color: #444;">{html.escape(m.working_paper_notice)}</p>'
        )
    lines.append("    </div>")

    for sec in doc.sections:
        lines.append(f'    <div class="section_div" id="{html.escape(sec.section_id)}">')
        lines.append(f"        <h2>{html.escape(sec.heading)}</h2>")
        for blk in sec.blocks:
            lines.append("        " + _render_block_html(blk))
        lines.append("    </div>")

    if doc.footnotes:
        lines.append('    <div class="section_div" id="Footnotes">')
        lines.append("        <h2>Footnotes</h2>")
        for fn in doc.footnotes:
            n = html.escape(fn.number)
            body = _render_inlines_html(fn.inlines)
            lines.append(
                f'        <p class="no-number" data-fn-number="{n}"><sup><a href="#ref{n}" id="fn{n}">{n}</a></sup> {body}</p>'
            )
        lines.append("    </div>")

    lines.extend(
        [
            "</div>",
            '<script src="./assets/assets_bundle.js"></script>',
            '<script src="./js/assetLoader.js"></script>',
            '<script src="./js/interactiveExplorer.js"></script>',
            '<script src="./js/numberParagraphs.js"></script>',
            '<script src="./js/sidebar.js"></script>',
            "</body>",
            "</html>",
        ]
    )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# HTML -> IR
# ---------------------------------------------------------------------------
_MATH_SPLIT_RE = re.compile(r"(\$[^$]+\$)")


def _split_text_with_math(raw: str) -> list[InlineNode]:
    if "$" not in raw:
        return [TextSpan(raw)] if raw else []
    out: list[InlineNode] = []
    for tok in _MATH_SPLIT_RE.split(raw):
        if not tok:
            continue
        if tok.startswith("$") and tok.endswith("$") and len(tok) >= 3:
            out.append(MathSpan(tok[1:-1]))
        else:
            out.append(TextSpan(tok))
    return out


def _parse_inlines_from_tag(parent: HtmlElement, *, skip_first_sup: bool = False) -> tuple[InlineNode, ...]:
    nodes: list[InlineNode] = []
    skipped_sup = False
    for child in parent.children:
        if isinstance(child, str):
            txt = re.sub(r"\s+", " ", child)
            nodes.extend(_split_text_with_math(txt))
        elif isinstance(child, HtmlElement):
            name = child.tag
            if skip_first_sup and not skipped_sup and name == "sup":
                skipped_sup = True
                continue
            if name in ("em", "i"):
                nodes.append(EmphSpan(_parse_inlines_from_tag(child)))
            elif name in ("strong", "b"):
                nodes.append(StrongSpan(_parse_inlines_from_tag(child)))
            elif name == "code":
                nodes.append(CodeSpan(child.get_text()))
            elif name == "sup":
                a = child.find("a")
                href = a.get("href") if a else ""
                if href.startswith("#fn"):
                    nodes.append(FootnoteRefSpan(href[3:]))
                else:
                    nodes.extend(_split_text_with_math(child.get_text()))
            elif name == "a":
                href = child.get("href")
                nodes.append(LinkSpan(href, _parse_inlines_from_tag(child)))
            else:
                nodes.extend(_parse_inlines_from_tag(child))
    cleaned = merge_adjacent_text(nodes)
    # Trim leading/trailing single whitespace on outer edges of block text
    if cleaned and isinstance(cleaned[0], TextSpan):
        t0 = cleaned[0].text.lstrip()
        cleaned = ((TextSpan(t0),) if t0 else ()) + cleaned[1:]
    if cleaned and isinstance(cleaned[-1], TextSpan):
        tn = cleaned[-1].text.rstrip()
        cleaned = cleaned[:-1] + ((TextSpan(tn),) if tn else ())
    return cleaned


def _parse_blocks_from_section(sec_div: HtmlElement, *, skip_metadata: bool = False) -> tuple[BlockNode, ...]:
    blocks: list[BlockNode] = []
    metadata_classes = {"doc-title", "doc-subtitle", "doc-authors", "doc-affiliations", "doc-date", "doc-pdf-link", "doc-wp-notice"}
    for child in sec_div.children:
        if not isinstance(child, HtmlElement):
            continue
        name = child.tag
        classes = child.classes
        if name == "h2":
            continue
        if skip_metadata and (classes & metadata_classes):
            continue
        if name == "p":
            inlines = _parse_inlines_from_tag(child)
            if not inlines:
                continue
            numbered = "no-number" not in classes
            blocks.append(ParagraphBlock(inlines=inlines, numbered=numbered))
        elif name in ("h3", "h4"):
            blocks.append(SubheadingBlock(title=child.get_text(strip=True), level=int(name[1])))
        elif name == "blockquote":
            blocks.append(BlockquoteBlock(inlines=_parse_inlines_from_tag(child)))
        elif name in ("ul", "ol"):
            items = tuple(
                _parse_inlines_from_tag(li) for li in child.find_all("li", recursive=False)
            )
            blocks.append(ListBlock(items=items, ordered=(name == "ol")))
        elif name == "div" and "imported-asset" in classes:
            atype = child.get("data-asset-type") or "table"
            aid = child.get("data-asset-id") or child.get("id").removesuffix("-container")
            html_src = child.get("data-src")
            latex_src = child.get("data-latex-src") or _default_latex_src(atype, aid, html_src)
            blocks.append(
                ImportedAssetBlock(
                    asset_type=atype,  # type: ignore[arg-type]
                    asset_id=aid,
                    html_src=html_src,
                    latex_src=latex_src,
                    caption=child.get("data-caption"),
                    note=child.get("data-note"),
                )
            )
    return tuple(blocks)


def _default_latex_src(atype: str, aid: str, html_src: str) -> str:
    if atype == "table":
        return re.sub(r"\.html$", ".tex", html_src) or f"tables/{aid}.tex"
    if atype == "bibliography":
        return "bibliography/references.tex"
    if atype == "figure":
        return re.sub(r"\.json$", ".pdf", html_src) or f"figures/{aid}.pdf"
    return html_src


def html_to_ir(html_text: str) -> Document:
    """Parse a commodityMoney-standard HTML manuscript into a Document IR."""
    validate_html_no_hardcoded_assets(html_text)
    root = parse_html(html_text)

    abs_div = root.find("div", elem_id="Abstract")
    if abs_div is None:
        raise ValueError("HTML manuscript is missing <div class='section_div' id='Abstract'>.")

    def _meta_text(cls: str, default: str = "") -> str:
        el = abs_div.find("p", class_name=cls)
        return el.get_text(strip=True) if el else default

    def _meta_text_no_sup(cls: str, default: str = "") -> str:
        el = abs_div.find("p", class_name=cls)
        if not el:
            return default
        def _collect(node) -> str:
            if isinstance(node, str):
                return node
            if isinstance(node, HtmlElement):
                if node.tag == "sup":
                    return ""
                return "".join(_collect(c) for c in node.children)
            return ""
        return _collect(el).strip()

    title = _meta_text("doc-title")
    subtitle = _meta_text("doc-subtitle")
    authors = _meta_text_no_sup("doc-authors")
    affiliations = _meta_text_no_sup("doc-affiliations")
    date_note = _meta_text("doc-date")
    wp_notice = _meta_text("doc-wp-notice")
    pdf_el = abs_div.find("p", class_name="doc-pdf-link")
    pdf_a = pdf_el.find("a") if pdf_el else None
    pdf_href = (pdf_a.get("href") or "manuscript.pdf") if pdf_a else "manuscript.pdf"
    pdf_filename = pdf_href.removeprefix("./")

    abstract_blocks = _parse_blocks_from_section(abs_div, skip_metadata=True)

    sections: list[SectionNode] = []
    footnotes: list[FootnoteDef] = []

    for sec_div in root.find_all("div", class_name="section_div"):
        sec_id = sec_div.get("id")
        if sec_id == "Abstract":
            continue
        if sec_id == "Footnotes":
            for p in sec_div.find_all("p", recursive=False):
                num = p.get("data-fn-number")
                sup = p.find("sup")
                if not num and sup:
                    num = sup.get_text(strip=True)
                inlines = _parse_inlines_from_tag(p, skip_first_sup=True)
                footnotes.append(FootnoteDef(number=num, inlines=inlines))
            continue
        h2 = sec_div.find("h2")
        heading = h2.get_text(strip=True) if h2 else sec_id
        blocks = _parse_blocks_from_section(sec_div, skip_metadata=False)
        sections.append(SectionNode(section_id=sec_id, heading=heading, blocks=blocks))

    metadata = DocumentMetadata(
        title=title,
        subtitle=subtitle,
        authors=authors,
        date_note=date_note,
        pdf_filename=pdf_filename,
        working_paper_notice=wp_notice,
        affiliations=affiliations,
    )
    return Document(
        metadata=metadata,
        abstract_blocks=abstract_blocks,
        sections=tuple(sections),
        footnotes=tuple(footnotes),
    )
