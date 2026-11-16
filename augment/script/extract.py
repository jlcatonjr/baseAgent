"""Source extraction for script cards: the rule's own code, read from the installed module at render time.

Nothing here is copied by hand. A code block is `inspect.getsource` of a function or method, parsed and re-emitted by
`ast` under declared transformations, each asserted to apply exactly as stated:

  T1  comments and docstrings removed (docstrings at every nesting level; `ast.unparse` drops comments);
  T3  declared renames (e.g. ``def quote(self, trader):`` -> ``def quote(trader):``), each matching exactly once;
  T4  banned words (e.g. strategy names) must not appear in any block, case-insensitively.

(T2, a hole in place of the draw, was withdrawn on 27 October 2026: the model runs the script.)

`ast.unparse` output can differ between Python versions, so every card manifest records the version
(`docs/specs/script-card.spec.md`, section 5). This module is the generalization of
`Projects/AgenticCapital/experiment1/exploratory/script_prompt_battery/script_prompt.py` (`_method`, `_sub`,
`code_blocks`), whose six golden prompts the CDA seam reproduces byte for byte (tests/test_script_seams.py).
"""
from __future__ import annotations

import ast
import hashlib
import inspect
from typing import Callable, Iterable, Sequence


class TransformError(ValueError):
    """A declared transformation did not apply exactly as stated (the card is refused, never rendered loosely)."""


def _strip_docstrings(node: ast.AST) -> None:
    for sub in ast.walk(node):
        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            body = sub.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                sub.body = body[1:] or [ast.Pass()]


def source_of(fn: Callable) -> str:
    """T1: the source of `fn` (a function or a method, looked up on its class) with docstrings and comments removed."""
    src = inspect.getsource(fn)
    tree = ast.parse(inspect.cleandoc("\n" + src))
    _strip_docstrings(tree)
    return ast.unparse(tree)


def apply_renames(text: str, renames: Sequence[tuple[str, str]]) -> str:
    """T3: each `(old, new)` must match exactly once."""
    for old, new in renames:
        n = text.count(old)
        if n != 1:
            raise TransformError(f"transformation does not apply exactly once: {old!r} ({n} matches)")
        text = text.replace(old, new)
    return text


def check_banned(texts: Iterable[str], banned: Sequence[str]) -> None:
    """T4: no banned word in any block (case-insensitive)."""
    joined = "\n".join(texts).lower()
    for word in banned:
        if word.lower() in joined:
            raise TransformError(f"card code contains the banned word {word!r}")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


__all__ = ["TransformError", "source_of", "apply_renames", "check_banned", "sha256_text"]
