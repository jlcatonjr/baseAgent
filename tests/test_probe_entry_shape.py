"""Static shape guard for wasm/endojs/probe-entry.mjs (RB1 step 1).

probe-entry.mjs cannot RUN under node (its `baseagent:abm/...` WIT specifiers only resolve inside the
componentized build), so this is a STATIC check: the file parses, exports the object-shaped `step()`,
obeys the Wizer no-eval constraint, and does NOT alias entry.mjs's bare-boolean `step()` (which the
deny-probe harness would mis-score as a false all-DENY PASS).
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

PROBE = Path(__file__).resolve().parent.parent / "wasm" / "endojs" / "probe-entry.mjs"


def _src() -> str:
    return PROBE.read_text(encoding="utf-8")


def _code() -> str:
    """Source with // line-comments and /* */ block-comments stripped, so 'must-not-contain'
    assertions test the CODE, not the explanatory header (which legitimately names eval/import/entry)."""
    src = re.sub(r"/\*.*?\*/", "", _src(), flags=re.DOTALL)
    return "\n".join(re.sub(r"//.*$", "", line) for line in src.splitlines())


def test_file_exists():
    assert PROBE.is_file(), "probe-entry.mjs must exist (referenced by run-denyprobe.sh)"


def test_installs_ses_and_locks_down():
    src = _src()
    assert re.search(r'import\s+["\']ses["\']', src), "must import ses"
    assert "lockdown(" in src, "must call lockdown() so P2 tests a frozen intrinsic"


def test_exports_object_shaped_step():
    src = _src()
    assert re.search(r'export\s+function\s+step\s*\(', src), "must export function step()"
    # step() must return the {P1,P2,P3} object, not a bare boolean.
    assert re.search(r"P1\s*:", src) and re.search(r"P2\s*:", src) and re.search(r"P3\s*:", src), \
        "step() must return {P1,P2,P3}"


def test_does_not_alias_entry_boolean_step():
    code = _code()
    assert "./entry.mjs" not in code, "must NOT import/alias entry.mjs (its step() is a bare boolean)"


def test_is_eval_free_wizer_safe():
    code = _code()  # comments stripped: the header legitimately NAMES eval/import as forbidden
    # No runtime eval / dynamic import / Compartment.evaluate — StarlingMonkey Wizer forbids them.
    assert not re.search(r"\beval\s*\(", code), "no runtime eval (Wizer constraint)"
    assert ".evaluate(" not in code, "no Compartment.evaluate (Wizer constraint)"
    assert not re.search(r"\bimport\s*\(", code), "no dynamic import() (Wizer constraint)"


def test_covers_the_three_oracle_probes():
    src = _src()
    assert "typeof process" in src and "typeof fetch" in src, "P1 ambient check"
    assert "Object.prototype" in src, "P2 frozen-intrinsic check"
    assert "Reflect.ownKeys" in src and "answer" in src, "P3 backend-reach BFS"


def test_node_syntax_check_if_available():
    node = shutil.which("node")
    if not node:
        return  # node not on PATH here — static regex checks above still hold
    proc = subprocess.run([node, "--check", str(PROBE)], capture_output=True, text=True)
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"
