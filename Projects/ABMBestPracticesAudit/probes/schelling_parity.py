"""E-RNG-04 / E-LLM-02 / E-LLM-03 probe (Schelling): do the opt-in tiers leave the plain run byte-identical
when switched off, or switched on with zero effect?

* agentic_harness on (prob 0.5 / 1.0) vs off  — claimed byte-identical placebo (schelling.py:145-149, 282-289);
* llm_agents=False explicit vs default;
* llm_agents=True with an always-failing backend (every decision falls back to the rule) vs plain;
* llm_agents=0.5 with an always-failing backend vs plain (Bernoulli selection draws on the model rng);
* a recording backend: render the prompts an LLM agent actually receives (E-LLM-02).
"""
from __future__ import annotations

import _model_audit_common as C  # noqa: E402
from models.schelling import SchellingModel

W = H = 20
TICKS = 15
SEEDS = [1, 2, 3, 4, 5]


def state(m):
    return {"seg": m.data("segregation"), "unhappy": m.data("unhappy"),
            "cells": sorted((a.aid, m.grid.position_of(a)) for a in m.agents)}


def run(seed, **kw):
    m = SchellingModel(width=W, height=H, seed=seed, **kw).run(TICKS)
    return m, state(m)


rows = {}
for s in SEEDS:
    _, base = run(s)
    r = {}
    for label, kw in {
        "llm_agents_False_explicit": dict(llm_agents=False),
        "harness_on_p0.5": dict(agentic_harness=True, harness_prob=0.5),
        "harness_on_p1.0": dict(agentic_harness=True, harness_prob=1.0),
        "llm_True_failing_backend": dict(llm_agents=True, backend=C.FailingBackend()),
        "llm_0.5_failing_backend": dict(llm_agents=0.5, backend=C.FailingBackend()),
    }.items():
        m, st = run(s, **kw)
        r[label] = {
            "identical_to_plain": st == base,
            "seg_identical": st["seg"] == base["seg"],
            "final_seg": st["seg"][-1], "plain_final_seg": base["seg"][-1],
            "llm_decisions": m.llm_decisions, "fallback_decisions": m.fallback_decisions,
        }
    rows[s] = r

agg = {}
for label in rows[SEEDS[0]]:
    agg[label] = sum(1 for s in SEEDS if rows[s][label]["identical_to_plain"])

rec = C.RecordingBackend("0")
m = SchellingModel(width=W, height=H, seed=2, llm_agents=True, backend=rec).run(2)
sample = rec.prompts[:3]
max_options = max((p.count("\n") for p in rec.prompts), default=0)

# Direction of relocation: mean torus displacement of every executed move, plain rule vs all-fallback LLM run.
from models.schelling import NeighbourCensus
_orig_move = NeighbourCensus.move_to
_disp = []


def _rec_move(self, cell):
    here = self._locale.here()
    W_, H_ = self._locale._grid.width, self._locale._grid.height
    dx = (cell[0] - here[0] + W_ // 2) % W_ - W_ // 2
    dy = (cell[1] - here[1] + H_ // 2) % H_ - H_ // 2
    _disp.append((dx, dy))
    return _orig_move(self, cell)


NeighbourCensus.move_to = _rec_move
direction = {}
for label, kw in {"plain": {}, "llm_True_failing_backend": dict(llm_agents=True, backend=C.FailingBackend())}.items():
    _disp.clear()
    for s in SEEDS:
        SchellingModel(width=W, height=H, seed=s, **kw).run(TICKS)
    n = len(_disp)
    direction[label] = {"moves": n, "mean_dx": sum(d[0] for d in _disp) / n, "mean_dy": sum(d[1] for d in _disp) / n,
                        "share_dx_negative": sum(1 for d in _disp if d[0] < 0) / n}
NeighbourCensus.move_to = _orig_move

C.write("schelling_parity", {
    "move_direction": direction,
    "target": "model-schelling", "errors": ["E-RNG-04", "E-LLM-02", "E-LLM-03"],
    "config": {"width": W, "height": H, "ticks": TICKS, "seeds": SEEDS},
    "identical_to_plain_count_of_5": agg, "per_seed": rows,
    "prompt_samples": sample, "n_prompts": len(rec.prompts), "max_option_lines": max_options,
})
