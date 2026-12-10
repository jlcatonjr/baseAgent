#!/usr/bin/env python3
"""python_askline_reference.py — the python-native REFERENCE leg for certifying python-askline (P0-PY-ASK).

It prints one JSON object for (seam, seed, config). It never calls a provider: the only backend is an
in-process recorder that returns "" (every decision falls back to the rule) and records each prompt the
LEGACY Python call site builds (build_schelling_prompt / encode_choices / request_value).

  config=inloop  runs run_inloop.py's own sim_* functions (backend=None for the deterministic baseline, and the
                 recorder for the LLM leg; per-agent budget None, so every decision reaches the recorder). The
                 model instance is captured by a transparent subclass, so the END line is also read at FULL
                 precision. run_inloop's own rounded result dicts are returned as well.
  config=ports   sugarscape at the operator's D7 pin, n=400, 50x50, 40 ticks, built directly (run_inloop has no
                 such config). The other SugarscapeModel defaults are vision 1..6, metabolism 1..4,
                 sugar 5..25, growback 1 (ports/c/sugarscape.c:340).

The END lines use models/ask_entry.py's formatters (end_*), so formatting cannot drift between the legs. The
VALUES are independently checked against run_inloop's own returned dicts (rounded) by the caller.

Usage: python3 experiments/battery/python_askline_reference.py --seam S --seed K [--config inloop|ports] [--steps T]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from models import ask_entry as AE  # noqa: E402  (END formatters only)


class Recorder:
    """ModelBackend: record the prompt and return "" (unparseable, so the agent falls back to its rule)."""

    def __init__(self):
        self.prompts = []

    def answer(self, prompt, **_kw):
        self.prompts.append(prompt)
        return ""


def _capturing(module, name, wrap_period=False):
    """Swap module.<name> for a subclass that records each constructed instance (and, for zi, per-period
    prices and surplus). Returns (captured_list, restore_fn)."""
    orig = getattr(module, name)
    captured = []

    class Cap(orig):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pp, self._ps = [], []
            captured.append(self)

        if wrap_period:
            def run_period(self, *a, **k):
                r = super().run_period(*a, **k)
                self._pp.append(list(r))
                self._ps.append(sum(x.surplus for x in self.agents))
                return r

    setattr(module, name, Cap)
    return captured, (lambda: setattr(module, name, orig))


def _nan_to_none(v):
    if isinstance(v, float) and v != v:
        return None
    if isinstance(v, dict):
        return {k: _nan_to_none(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_nan_to_none(x) for x in v]
    return v


def _end(seam, m):
    if seam == "schelling":
        return AE.end_schelling(m)
    if seam == "sugarscape":
        return AE.end_sugarscape(m)
    return AE.end_zi(m, m._pp, m._ps)


def run_inloop_leg(seam, seed, backend):
    import run_inloop as R
    mod = {"schelling": "models.schelling", "sugarscape": "models.sugarscape", "zi": "models.zi_traders"}[seam]
    cls = {"schelling": "SchellingModel", "sugarscape": "SugarscapeModel", "zi": "ZIMarketModel"}[seam]
    module = __import__(mod, fromlist=[cls])
    captured, restore = _capturing(module, cls, wrap_period=(seam == "zi"))
    try:
        res = R.SEAMS[seam](backend, seed, None)       # per_agent_budget=None: unlimited, all reach the recorder
    finally:
        restore()
    assert len(captured) == 1, f"expected one model instance, got {len(captured)}"
    return _end(seam, captured[0]), res


def ports_leg(seam, seed, steps, backend):
    if seam != "sugarscape":
        raise SystemExit("config=ports is defined here for sugarscape only (schelling/zi are config-identical)")
    from models.sugarscape import SugarscapeModel
    kw = dict(n=400, width=50, height=50, seed=seed)  # D7 pin; the rest are the ports' defaults
    if backend is not None:
        kw.update(llm_agents=True, backend=backend, llm_budget=None)
    m = SugarscapeModel(**kw).run(steps)
    res = {"population": len(m.agents), "llm": m.llm_decisions, "fallback": m.fallback_decisions}
    return AE.end_sugarscape(m), res


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--seam", required=True, choices=("schelling", "sugarscape", "zi"))
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--config", choices=("inloop", "ports"), default="inloop")
    p.add_argument("--steps", type=int, default=40)
    a = p.parse_args(argv)
    rec = Recorder()
    if a.config == "inloop":
        end_plain, res_plain = run_inloop_leg(a.seam, a.seed, None)
        end_llm, res_llm = run_inloop_leg(a.seam, a.seed, rec)
    else:
        end_plain, res_plain = ports_leg(a.seam, a.seed, a.steps, None)
        end_llm, res_llm = ports_leg(a.seam, a.seed, a.steps, rec)
    out = {"seam": a.seam, "seed": a.seed, "config": a.config, "python": sys.version.split()[0],
           "end_plain": end_plain, "end_legacy_allfallback": end_llm,
           "inloop_plain": res_plain, "inloop_llm": res_llm, "prompts": rec.prompts}
    json.dump(_nan_to_none(out), sys.stdout, allow_nan=False)   # strict JSON for node's JSON.parse
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
