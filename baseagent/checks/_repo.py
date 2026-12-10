"""baseagent.checks._repo — find the repository checkout and read the policy pin without importing it.

`experiments/` and `models/` are not packaged: they are used from a checkout. A runner that needs them (the default
manifest path, the policy pin, the `--live` drift logic) looks for the checkout and, installed outside one, refuses
rather than guessing.
"""
from __future__ import annotations

import ast
import pathlib
import re
from typing import Optional

from baseagent.errors import CheckInputError

__all__ = ["find_repo", "read_policy_pin", "MANIFEST_REL", "PIN_REL", "DRIFT_REL", "HEX64"]

MANIFEST_REL = pathlib.Path("experiments/harness/llm_uniformity.json")
PIN_REL = pathlib.Path("experiments/harness/uniformity_policy_pin.py")
DRIFT_REL = pathlib.Path("experiments/harness/check_snapshot_drift.py")
HEX64 = re.compile(r"[0-9a-f]{64}")   # a sha256 hex digest; always used with fullmatch


def _package_root() -> pathlib.Path:
    """The directory that holds the `baseagent` package being run (a checkout, or site-packages when installed)."""
    return pathlib.Path(__file__).resolve().parent.parent.parent


def find_repo(marker: pathlib.Path) -> Optional[pathlib.Path]:
    """The repository checkout that holds the RUNNING `baseagent` package, if it contains `marker` (a relative path
    such as `experiments/harness/uniformity_policy_pin.py`); else None (e.g. installed in site-packages).

    Only that one directory is trusted: never the current directory, a parent directory or the manifest's directory,
    so a directory a user merely runs from (or a manifest bundle) cannot supply its own policy pin or drift code, and
    the manifest, the pin and the snapshots (`augment` is imported from the same tree) always come from one checkout.
    Run from a checkout's root, `python -m` puts that checkout first on `sys.path`, so it is the running package."""
    root = _package_root()
    return root if (root / marker).is_file() and (root / "baseagent" / "_version.py").is_file() else None


def read_policy_pin(path: pathlib.Path) -> str:
    """`APPROVED_POLICY_SHA256` from the pin file, read with `ast` (the file is never imported or executed): the
    value of a module-level `APPROVED_POLICY_SHA256 = "<64 lowercase hex>"` assignment, which must occur exactly
    once. Anything else raises CheckInputError."""
    try:
        tree = ast.parse(pathlib.Path(path).read_text(encoding="utf-8"), filename=str(path))
    except (OSError, SyntaxError, ValueError) as exc:
        raise CheckInputError(f"policy pin file unreadable: {type(exc).__name__}") from None
    values = []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else \
            [node.target] if isinstance(node, ast.AnnAssign) else []
        if any(isinstance(t, ast.Name) and t.id == "APPROVED_POLICY_SHA256" for t in targets):
            v = node.value
            values.append(v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else None)
    if len(values) != 1 or values[0] is None or not HEX64.fullmatch(values[0]):
        raise CheckInputError("the policy pin file must assign APPROVED_POLICY_SHA256 exactly once, to a literal "
                              "64-hex string")
    return values[0]
