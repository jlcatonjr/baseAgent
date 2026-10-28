"""MkDocs hook: remove the authors' `<!-- source: ... -->` provenance comments from built pages.

The comments sit beside claims in docs_src/ (and in included files) so that reviewers can check each claim against its
source; readers of the site don't need them, and they name internal paths. Registered in mkdocs.yml under `hooks:`.
"""
import re

SOURCE_COMMENT = re.compile(r'[ \t]*<!--\s*source:.*?-->\n?', re.S)


def on_page_content(html, page, config, files):
    return SOURCE_COMMENT.sub('', html)
