"""Minimal zero-dependency HTML DOM built on Python's stdlib `html.parser`."""
from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Iterator

VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})


@dataclass
class HtmlElement:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list["HtmlElement | str"] = field(default_factory=list)

    @property
    def classes(self) -> set[str]:
        return set(self.attrs.get("class", "").split())

    def get(self, key: str, default: str = "") -> str:
        return self.attrs.get(key, default)

    def get_text(self, strip: bool = False) -> str:
        parts: list[str] = []
        for ch in self.children:
            if isinstance(ch, str):
                parts.append(ch)
            else:
                parts.append(ch.get_text(strip=False))
        txt = "".join(parts)
        return txt.strip() if strip else txt

    def iter_elements(self) -> Iterator["HtmlElement"]:
        for ch in self.children:
            if isinstance(ch, HtmlElement):
                yield ch
                yield from ch.iter_elements()

    def find(self, tag: str, *, elem_id: str | None = None, class_name: str | None = None, attr: tuple[str, str] | None = None) -> "HtmlElement | None":
        for el in self.find_all(tag, elem_id=elem_id, class_name=class_name, attr=attr):
            return el
        return None

    def find_all(
        self,
        tag: str,
        *,
        elem_id: str | None = None,
        class_name: str | None = None,
        attr: tuple[str, str] | None = None,
        recursive: bool = True,
    ) -> list["HtmlElement"]:
        out: list[HtmlElement] = []
        pool = self.iter_elements() if recursive else (c for c in self.children if isinstance(c, HtmlElement))
        for el in pool:
            if el.tag != tag:
                continue
            if elem_id is not None and el.attrs.get("id") != elem_id:
                continue
            if class_name is not None and class_name not in el.classes:
                continue
            if attr is not None and el.attrs.get(attr[0]) != attr[1]:
                continue
            out.append(el)
        return out


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = HtmlElement(tag="#document")
        self._stack: list[HtmlElement] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        el = HtmlElement(tag=t, attrs={k.lower(): (v or "") for k, v in attrs})
        self._stack[-1].children.append(el)
        if t not in VOID_TAGS:
            self._stack.append(el)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        el = HtmlElement(tag=tag.lower(), attrs={k.lower(): (v or "") for k, v in attrs})
        self._stack[-1].children.append(el)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        for idx in range(len(self._stack) - 1, 0, -1):
            if self._stack[idx].tag == t:
                del self._stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if data:
            self._stack[-1].children.append(data)


def parse_html(html_text: str) -> HtmlElement:
    builder = _TreeBuilder()
    builder.feed(html_text)
    builder.close()
    return builder.root
