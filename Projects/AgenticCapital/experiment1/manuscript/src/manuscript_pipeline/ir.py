"""Typed Document Intermediate Representation (IR) and zero-hardcoding validators.

Decouples semantic manuscript structure from HTML and LaTeX surface syntax so
conversion works losslessly in both directions (HTML <-> Document IR <-> LaTeX)
while enforcing the invariant that tables, figures, widgets, and bibliography
entries are always imported from external files and never hardcoded inline.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal, Union

from ._html_dom import parse_html

AssetKind = Literal["table", "figure", "bibliography", "widget"]


class HardcodedAssetError(ValueError):
    """Raised when an HTML or LaTeX manuscript embeds hardcoded tables, figures, or references."""


# ---------------------------------------------------------------------------
# Inline AST nodes
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TextSpan:
    text: str


@dataclass(frozen=True)
class EmphSpan:
    children: tuple["InlineNode", ...]


@dataclass(frozen=True)
class StrongSpan:
    children: tuple["InlineNode", ...]


@dataclass(frozen=True)
class CodeSpan:
    code: str


@dataclass(frozen=True)
class MathSpan:
    latex: str


@dataclass(frozen=True)
class LinkSpan:
    href: str
    children: tuple["InlineNode", ...]


@dataclass(frozen=True)
class FootnoteRefSpan:
    number: str


InlineNode = Union[
    TextSpan,
    EmphSpan,
    StrongSpan,
    CodeSpan,
    MathSpan,
    LinkSpan,
    FootnoteRefSpan,
]


# ---------------------------------------------------------------------------
# Block AST nodes
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ParagraphBlock:
    inlines: tuple[InlineNode, ...]
    numbered: bool = True


@dataclass(frozen=True)
class SubheadingBlock:
    title: str
    level: int = 3


@dataclass(frozen=True)
class BlockquoteBlock:
    inlines: tuple[InlineNode, ...]


@dataclass(frozen=True)
class ListBlock:
    items: tuple[tuple[InlineNode, ...], ...]
    ordered: bool = False


@dataclass(frozen=True)
class ImportedAssetBlock:
    """Reference to an externally imported table, figure, bibliography, or interactive widget."""

    asset_type: AssetKind
    asset_id: str
    html_src: str
    latex_src: str
    caption: str = ""
    note: str = ""


BlockNode = Union[
    ParagraphBlock,
    SubheadingBlock,
    BlockquoteBlock,
    ListBlock,
    ImportedAssetBlock,
]


# ---------------------------------------------------------------------------
# Top-level Document nodes
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SectionNode:
    section_id: str
    heading: str
    blocks: tuple[BlockNode, ...]


@dataclass(frozen=True)
class FootnoteDef:
    number: str
    inlines: tuple[InlineNode, ...]


@dataclass(frozen=True)
class DocumentMetadata:
    title: str
    subtitle: str
    authors: str
    date_note: str
    pdf_filename: str
    working_paper_notice: str = (
        "This is a working paper. Do not cite or share without permission of the authors."
    )
    affiliations: str = ""


@dataclass(frozen=True)
class Document:
    metadata: DocumentMetadata
    abstract_blocks: tuple[BlockNode, ...]
    sections: tuple[SectionNode, ...]
    footnotes: tuple[FootnoteDef, ...] = field(default_factory=tuple)


# ---------------------------------------------------------------------------
# Normalization & Zero-hardcoding validators
# ---------------------------------------------------------------------------
def merge_adjacent_text(nodes: list[InlineNode] | tuple[InlineNode, ...]) -> tuple[InlineNode, ...]:
    """Coalesce adjacent TextSpan nodes and normalize interior whitespace."""
    merged: list[InlineNode] = []
    for node in nodes:
        if isinstance(node, TextSpan):
            if not node.text:
                continue
            if merged and isinstance(merged[-1], TextSpan):
                merged[-1] = TextSpan(merged[-1].text + node.text)
            else:
                merged.append(node)
        elif isinstance(node, EmphSpan):
            merged.append(EmphSpan(merge_adjacent_text(node.children)))
        elif isinstance(node, StrongSpan):
            merged.append(StrongSpan(merge_adjacent_text(node.children)))
        elif isinstance(node, LinkSpan):
            merged.append(LinkSpan(node.href, merge_adjacent_text(node.children)))
        else:
            merged.append(node)
    return tuple(merged)


def validate_html_no_hardcoded_assets(html_text: str) -> None:
    """Reject HTML manuscripts containing inline <table>, <img>, <svg>, or hardcoded bibliography entries."""
    root = parse_html(html_text)
    if root.find("table") is not None:
        raise HardcodedAssetError("Hardcoded <table> tag found in HTML manuscript; tables must be imported.")
    if root.find("img") is not None:
        raise HardcodedAssetError("Hardcoded <img> tag found in HTML manuscript; figures must be imported.")
    if root.find("svg") is not None:
        raise HardcodedAssetError("Hardcoded <svg> tag found in HTML manuscript; figures must be imported.")
    bib_sec = root.find("div", elem_id="Bibliography")
    if bib_sec is not None:
        if bib_sec.find("div", attr=("data-asset-type", "bibliography")) is None:
            raise HardcodedAssetError(
                "#Bibliography section lacks an external data-asset-type='bibliography' import container."
            )
        if bib_sec.find("p") is not None:
            raise HardcodedAssetError("Hardcoded <p> reference entry found inside #Bibliography section.")


def validate_latex_no_hardcoded_assets(latex_text: str) -> None:
    """Reject LaTeX manuscripts containing inline tabulars, figures, or thebibliography environments."""
    body_match = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", latex_text, flags=re.DOTALL)
    body = body_match.group(1) if body_match else latex_text
    forbidden = (
        (r"\\begin\{tabular", "Hardcoded tabular environment found in LaTeX manuscript; use \\importtable."),
        (r"\\begin\{longtable", "Hardcoded longtable environment found in LaTeX manuscript; use \\importtable."),
        (
            r"\\begin\{thebibliography\}",
            "Hardcoded thebibliography found in LaTeX manuscript; use \\importbibliography.",
        ),
        (r"\\includegraphics", "Direct \\includegraphics found in LaTeX body; use \\importfigure."),
    )
    for pattern, msg in forbidden:
        if re.search(pattern, body):
            raise HardcodedAssetError(msg)
