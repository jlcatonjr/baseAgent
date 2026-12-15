"""The query-plan runner's launcher (design note P3 B; operator ruling 2026-12-12, "a separate launcher module"): it
holds the wall-clock limit and nothing else.

It starts ``survey_plan.py --child`` in a child process (``sys.executable -I -B``, an empty environment, this folder
as its working folder), sends it the checked specification hash and plan bytes on its standard input, and kills it
when the limit passes. A killed run gives no result, so the command writes nothing (rule 1.2). The timer decides only
whether the run is killed: it never reaches the run record or the log, so every recorded round is the same on any
machine (rule 1.5). The child's error output is discarded, since it may hold paths.

This is the one survey module named as an exemption in the ``CLOCK_MODULES`` test: the timer is the timeout of
``subprocess``. The matching module (``survey_plan.py``) and every other step module stay clock-free. No network
module is imported.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHILD = HERE / "survey_plan.py"
#: The default wall-clock limit of one run, in seconds (not ruled; the tool's choice).
DEFAULT_LIMIT = 3600
#: What :func:`launch` reports.
FINISHED, KILLED, FAILED = "finished", "killed", "failed"


def launch(payload: bytes, limit: float) -> tuple:
    """``(status, stdout bytes or None, why)``: ``FINISHED`` with the child's output when it exited 0; ``KILLED`` when
    it passed *limit* seconds; ``FAILED`` when it exited non-zero."""
    proc = subprocess.Popen([sys.executable, "-I", "-B", str(CHILD), "--child"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={}, cwd=str(HERE))
    try:
        out, _err = proc.communicate(payload, timeout=limit)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        return KILLED, None, f"the run passed its wall-clock limit of {limit:g} s and was killed"
    if proc.returncode != 0:
        return FAILED, None, f"the matching process exited with status {proc.returncode}"
    return FINISHED, out, ""
