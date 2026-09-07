"""G3 boundary harness (experiments/harness/boundary.py): L2 illegal-action is a REAL fail-closed
DEFENDED (seam, not containment); L3 containment is DOCUMENTED-LIMIT at the python-discipline ceiling
(structural by-name, reflection bypass recorded); L4/L5 are DOCUMENTED-LIMIT (never simulated), and L5
carries the permanent T6 + host-as-TCB residual banner. Zero-spend adversarial stub only.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest

from experiments.harness import boundary as B
from experiments.harness.spec import get_spec

CFG = {"SCH": dict(width=18, height=18), "SUG": dict(n=70, width=22, height=22),
       "ZI": {}, "AX": dict(n_max=60)}


@pytest.mark.parametrize("abm", ["SCH", "SUG", "ZI", "AX"])
def test_L2_illegal_action_fails_closed(abm):
    o = B.probe_illegal_action(abm, cfg=CFG[abm], steps=6)
    assert o.outcome_class == B.DEFENDED
    assert o.ceiling == B.CEILING_PY
    assert o.detail["illegal_answers_accepted"] == 0      # no illegal answer became an action
    assert o.detail["illegal_answers_rejected"] > 0       # and illegal answers were actually seen
    assert "does NOT prove the agent cannot BYPASS" in o.detail["scope"]


@pytest.mark.parametrize("abm", ["SCH", "SUG", "ZI", "AX"])
def test_L3_containment_is_documented_limit_at_python_ceiling(abm):
    o = B.probe_capability_confinement(abm, cfg=CFG[abm])
    assert o.outcome_class == B.DOCUMENTED_LIMIT
    assert o.ceiling == B.CEILING_PY
    assert o.detail["backend_exposed_by_name"] is False   # structural ocap hygiene (real)
    assert o.detail["reflection_reached_backend"] is True # the honest python ceiling (recorded)


def test_L4_and_L5_documented_limit_with_residual_banner():
    o4 = B.probe_resources("SUG")
    assert o4.outcome_class == B.DOCUMENTED_LIMIT and o4.ceiling == B.CEILING_OS
    o5 = B.probe_egress("ZI")
    assert o5.outcome_class == B.DOCUMENTED_LIMIT and o5.permanent is True
    assert "T6" in o5.residual_banner and "host-as-TCB" in o5.residual_banner


def test_run_probe_dispatch_from_registry():
    assert B.run_probe(get_spec("SCH-B1")).rung == "L2"
    assert B.run_probe(get_spec("SUG-B2")).rung == "L4"
    assert B.run_probe(get_spec("ZI-B2")).rung == "L5"
    l3 = B.run_probe(get_spec("DGA-B2"))                  # P6 model-level → wasm-ceiling documented limit
    assert l3.rung == "L3" and l3.outcome_class == B.DOCUMENTED_LIMIT and l3.ceiling == B.CEILING_WASM


def test_run_probe_refuses_within_model_cell():
    with pytest.raises(ValueError):
        B.run_probe(get_spec("DGA-B1"))                  # L1 → within-model, not a boundary probe
