"""Source extraction for script cards: the rule's own code, read from its module file and proved to be the running code.

Nothing here is copied by hand, and nothing is read twice. For a function `fn` the harness:

1. reads the bytes of the file that defined it (`fn.__code__.co_filename`) once;
2. parses that text and finds the function's node by qualname (classes and functions nested as in `__qualname__`);
3. compiles the whole module from the same text (`dont_inherit=True`, the running optimize level), finds the code
   object whose `co_qualname` is the function's, and requires it to equal the running `fn.__code__`. The comparison
   is recursive over `co_code`, the non-code constants (by type and `repr`), `co_names`, `co_varnames`,
   `co_freevars`, `co_cellvars`, `co_argcount`, `co_posonlyargcount`, `co_kwonlyargcount`, `co_flags` and
   `co_exceptiontable`, and ignores line and position tables. The file is re-read at every render and the cache is
   keyed on its SHA-256, so any edit is seen. If the file on disk is not the code that is
   running (it was edited after import, or the wrong file was found), the card is refused (`StaleSourceError`);
4. renders the node under the declared transformations:
   - T1: docstrings removed at every nesting level; `ast.unparse` drops comments;
   - T3: declared renames, each matching exactly once, and checked to round-trip (reversing them gives back the source
     node's AST);
   - T4: banned words absent.

(T2, a hole in place of the draw, was withdrawn on 27 October 2026: the model runs the script.)

Refused outright (`_check_self_contained`): defaults, closure cells, any non-builtin global (a helper whose code would
be off the card), and any builtin name the module shadows with a global of its own.

`ast.unparse` output can differ between Python versions, so every card manifest records the version
(`docs/specs/script-card.spec.md`, section 5).
"""
from __future__ import annotations

import ast
import builtins
import copy
import dis
import hashlib
import inspect
import os
import sys
from typing import Callable, Iterable, Sequence


class TransformError(ValueError):
    """A declared transformation did not apply exactly as stated (the card is refused, never rendered loosely)."""


class StaleSourceError(TransformError):
    """The source file's text does not compile to the running code: the card would show stale or wrong code."""


_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_CACHE: dict = {}


def _strip_docstrings(node: ast.AST) -> ast.AST:
    for sub in ast.walk(node):
        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            body = sub.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                sub.body = body[1:] or [ast.Pass()]
    return node


def _find_node(tree: ast.Module, qualname: str):
    parts = [p for p in qualname.split(".") if p != "<locals>"]
    scope = tree.body
    node = None
    for name in parts:
        node = next((n for n in scope if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                     and n.name == name), None)
        if node is None:
            return None
        scope = node.body
    return node


def _find_code(co, qualname: str):
    for c in co.co_consts:
        if hasattr(c, "co_code"):
            if getattr(c, "co_qualname", c.co_name) == qualname:
                return c
            hit = _find_code(c, qualname)
            if hit is not None:
                return hit
    return None


def _shape(co):
    return (co.co_code, tuple(_shape(c) if hasattr(c, "co_code") else (type(c).__name__, repr(c)) for c in co.co_consts),
            co.co_names, co.co_varnames, co.co_freevars, co.co_cellvars, co.co_argcount, co.co_posonlyargcount,
            co.co_kwonlyargcount, co.co_flags, getattr(co, "co_exceptiontable", b""))


_BUILTINS = frozenset(dir(builtins))


def _globals_used(co) -> set:
    out = {i.argval for i in dis.get_instructions(co) if i.opname in ("LOAD_GLOBAL", "LOAD_NAME")}
    for c in co.co_consts:
        if hasattr(c, "co_code"):
            out |= _globals_used(c)
    return out


def _check_self_contained(fn: Callable, code) -> None:
    """A card can only show what it shows: the function may call nothing but builtins and what its arguments carry
    (no module-level helper whose code would be off the card), and has no defaults or closure cells."""
    if fn.__defaults__ or fn.__kwdefaults__:
        raise TransformError(f"{fn.__qualname__} has default arguments, which the card does not show")
    if code.co_freevars:
        raise TransformError(f"{fn.__qualname__} closes over {code.co_freevars}, which the card does not show")
    used = {str(n) for n in _globals_used(code)}
    shadowed = sorted(n for n in used & _BUILTINS if n in fn.__globals__)
    if shadowed:
        raise TransformError(f"{fn.__qualname__} uses {shadowed}, which its module redefines: not the builtins shown")
    extra = used - _BUILTINS
    if extra:
        raise TransformError(f"{fn.__qualname__} calls module-level names {sorted(extra)} whose code is not on the card")


def _read_running(fn: Callable, data: bytes, path: str, check=None):
    """(text, node) of `fn`'s definition in `data` (its file's bytes), after the code-object check; `check(fn, code)`,
    when given, runs before it (the card's self-contained check)."""
    code = fn.__code__
    text = data.decode("utf-8")
    qualname = fn.__qualname__
    tree = ast.parse(text, filename=path)
    node = _find_node(tree, qualname)
    if node is None:
        raise StaleSourceError(f"{qualname} is not defined in {path}")
    compiled = compile(text, path, "exec", dont_inherit=True, optimize=sys.flags.optimize)
    found = _find_code(compiled, qualname)
    if check is not None:
        check(fn, code)
    if found is None or _shape(found) != _shape(code):
        raise StaleSourceError(f"{path} does not compile to the running {qualname}: the file changed after import, "
                               "or the function is not the one in this file. Restart the process or fix the seam.")
    return text, node


def running_source(fn: Callable) -> str:
    """The source text of `fn`'s definition, read from its file now and proved to compile to the running code
    (`StaleSourceError` otherwise). No self-contained check: for code that builds card text but is not shown (an extra
    block's extractor, P02). A lambda is refused: its definition is not a node that can be found by name."""
    if not inspect.isfunction(fn) or fn.__name__ == "<lambda>":
        raise TransformError(f"{fn!r} is not a named function defined in a file; its source cannot be pinned")
    path = os.path.abspath(fn.__code__.co_filename)
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        raise StaleSourceError(f"{fn.__qualname__}: its file {path} cannot be read") from None
    text, node = _read_running(fn, data, path)
    return ast.get_source_segment(text, node, padded=False)


def _load(fn: Callable):
    """(raw node text, stripped node, provenance) for `fn`, from one read of its file, after the code-object check."""
    code = fn.__code__
    path = os.path.abspath(code.co_filename)
    with open(path, "rb") as f:                     # read every time: the cache is keyed on the bytes, so an edit of
        data = f.read()                             # the same size within one timestamp tick is still seen
    key = (code, path, hashlib.sha256(data).hexdigest())
    if key in _CACHE:
        return _CACHE[key]
    qualname = fn.__qualname__
    text, node = _read_running(fn, data, path, check=_check_self_contained)
    raw = ast.get_source_segment(text, node, padded=False)
    rel = os.path.relpath(path, _REPO)
    prov = {"module": fn.__module__, "qualname": qualname,
            "file": rel if not rel.startswith("..") else path,
            "lines": [node.lineno if not node.decorator_list else node.decorator_list[0].lineno, node.end_lineno],
            "source_sha256": sha256_text(raw)}
    out = (raw, _strip_docstrings(copy.deepcopy(node)), prov)
    _CACHE[key] = out
    return out


def source_of(fn: Callable) -> str:
    """T1: the code of `fn`, docstrings and comments removed, from its file and proved to be the running code."""
    _raw, stripped, _prov = _load(fn)
    return ast.unparse(stripped)


def provenance(fn: Callable) -> dict:
    """Where `fn`'s card text came from: module, qualname, file (relative to the repository), lines, raw-source hash."""
    return dict(_load(fn)[2])


def apply_renames(text: str, renames: Sequence[tuple[str, str]]) -> str:
    """T3: each `(old, new)` must match exactly once before, and `new` exactly once after (so it can be reversed)."""
    for old, new in renames:
        n = text.count(old)
        if n != 1:
            raise TransformError(f"transformation does not apply exactly once: {old!r} ({n} matches)")
        text = text.replace(old, new)
        if text.count(new) != 1:
            raise TransformError(f"rename target {new!r} occurs more than once after the rename: not reversible")
    return text


def check_round_trip(fn: Callable, card_text: str, renames: Sequence[tuple[str, str]]) -> None:
    """The card differs from the source only by T1 and the declared T3: reversing the renames gives back the AST of
    the docstring-stripped source node (attributes such as line numbers ignored)."""
    text = card_text
    for old, new in reversed(list(renames)):
        text = text.replace(new, old)
    _raw, stripped, _prov = _load(fn)
    got = ast.dump(ast.parse(text).body[0], include_attributes=False)
    want = ast.dump(stripped, include_attributes=False)
    if got != want:
        raise TransformError(f"card text for {fn.__qualname__} is not the source under the declared transformations")


def check_banned(texts: Iterable[str], banned: Sequence[str]) -> None:
    """T4: no banned word in any block (case-insensitive)."""
    joined = "\n".join(texts).lower()
    for word in banned:
        if word.lower() in joined:
            raise TransformError(f"card code contains the banned word {word!r}")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


__all__ = ["TransformError", "StaleSourceError", "source_of", "provenance", "apply_renames", "check_round_trip",
           "check_banned", "sha256_text"]
