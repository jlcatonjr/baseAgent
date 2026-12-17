"""MkDocs hook: remove the authors' `<!-- source: ... -->` provenance comments from built pages.

The comments sit beside claims in docs_src/ (and in included files) so that reviewers can check each claim against its
source; readers of the site don't need them, and they name internal paths and the people behind rulings (P09: the
public site names roles, and tests/test_public_site_exposure.py checks the built site). Registered in mkdocs.yml under
`hooks:`.

`on_post_build` also removes the `% source: <path>` lines from the copied `references.bib`: they record which project
bibliography each entry came from, which is internal. The file in docs_src/ keeps them.
"""
import re
from pathlib import Path

SOURCE_COMMENT = re.compile(r'[ \t]*<!--\s*source:.*?-->\n?', re.S)
BIB_SOURCE_LINE = re.compile(r'^%\s*source:.*\n?', re.M)


def on_page_content(html, page, config, files):
    return SOURCE_COMMENT.sub('', html)


def on_post_build(config):
    site_dir = Path(config["site_dir"])
    bib = site_dir / "references.bib"
    if bib.is_file():
        text = bib.read_text(encoding="utf-8")
        bib.write_text(BIB_SOURCE_LINE.sub('', text), encoding="utf-8")
    # Promote the unified interactive landing app (docs_src/landing/index.html) to the site root,
    # then remove the duplicate _site/landing/index.html (its root-relative URLs only resolve at /).
    landing = site_dir / "landing" / "index.html"
    if landing.is_file():
        (site_dir / "index.html").write_text(landing.read_text(encoding="utf-8"), encoding="utf-8")
        landing.unlink()
