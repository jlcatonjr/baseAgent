"""Shared helpers for the model-schelling / model-sugarscape audit probes (ABM best-practices audit, 2026-10-12).

Probes run from the repository root (`python3 Projects/ABMBestPracticesAudit/probes/<name>.py`). They only
import repository code and monkeypatch inside their own process; they write only under
`Projects/ABMBestPracticesAudit/data/probes/`. No network, no LLM: the only backends are local stubs with the
same `answer(prompt) -> str` shape as `tests/test_schelling_llm.py::FakeBackend` and
`tests/test_sugarscape_llm_integration.py::{StubController, BrokenController}`.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[3]
AUDIT = REPO / "Projects" / "ABMBestPracticesAudit"
OUT_DIR = AUDIT / "data" / "probes"
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
sys.dont_write_bytecode = True

from baseagent.scheduler import Scheduler  # noqa: E402


class FixedOrder(Scheduler):
    """Activate agents in population-list order every tick (no shuffle) — the E-SCH-01 counterfactual."""

    def order(self, agents, rng):
        return list(agents)


class ReverseOrder(Scheduler):
    def order(self, agents, rng):
        return list(reversed(agents))


class FailingBackend:
    """Same shape as tests/test_schelling_llm.py FakeBackend(raise_exc=True) / BrokenController."""

    def __init__(self):
        self.calls = 0

    def answer(self, prompt: str) -> str:
        self.calls += 1
        raise RuntimeError("backend down")


class RecordingBackend:
    """Same shape as tests' FakeBackend(answer=...) but records each rendered prompt."""

    def __init__(self, answer: str = "0"):
        self._answer = answer
        self.prompts: list[str] = []

    def answer(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self._answer


def sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=repr).encode()).hexdigest()


def mean_sd(xs):
    n = len(xs)
    if n == 0:
        return float("nan"), float("nan")
    m = sum(xs) / n
    if n < 2:
        return m, 0.0
    v = sum((x - m) ** 2 for x in xs) / (n - 1)
    return m, math.sqrt(v)


def welch_t(a, b):
    ma, sa = mean_sd(a)
    mb, sb = mean_sd(b)
    se = math.sqrt(sa ** 2 / len(a) + sb ** 2 / len(b))
    return (ma - mb) / se if se > 0 else (0.0 if ma == mb else float("inf"))


def write(name: str, payload: dict) -> pathlib.Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{name}.json"
    payload = dict(payload)
    payload.setdefault("probe", name)
    payload.setdefault("python", sys.version.split()[0])
    payload.setdefault("PYTHONHASHSEED", os.environ.get("PYTHONHASHSEED"))
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, default=repr) + "\n")
    print(f"wrote {path.relative_to(REPO)}")
    return path
