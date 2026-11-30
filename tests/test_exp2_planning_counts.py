"""EP8: the counts tool's numerical routines (pure Python) against reference values, and the registered formula."""
import importlib.util
import math
import pathlib

_P = pathlib.Path(__file__).resolve().parents[1] / "experiments" / "exp2" / "planning_counts.py"
_spec = importlib.util.spec_from_file_location("planning_counts", _P)
PC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PC)


def test_selfcheck_matches_registration_ratio():
    assert abs(PC.selfcheck() - 1.4695) < 1e-3          # registration section 9: 1.47 at k = 10


def test_reference_quantiles():
    assert abs(PC.chi2_ppf(0.10, 9) - 4.1682) < 1e-3
    assert abs(PC.t_ppf(0.975, 30) - 2.0423) < 1e-3
    assert abs(PC.chi2_ppf(0.95, 1) - 3.8415) < 1e-3


def test_required_n_monotone_and_powered():
    n1 = PC.required_n(0.05, 0.0125)
    n2 = PC.required_n(0.10, 0.0125)
    assert n2 > n1
    assert PC.t_power(n2, 0.03 / 0.10, 0.0125) >= 0.80
    assert PC.t_power(n2 - 1, 0.03 / 0.10, 0.0125) < 0.80
    assert PC.required_n(0.10, 0.025) < n2              # the X23 fallback's 2.5% needs fewer


def test_count_formula_floor_and_losses():
    eff = {c: {str(b): 0.5 + 0.001 * b for b in range(1, 11)} for c in
           ("LC-0", "LU-0", "LC-R", "LU-R", "LC-0-M", "LU-0-M", "LC-R-M", "LU-R-M", "ZI-C", "ZI-U")}
    complete = {f: list(range(1, 11)) for f in PC.CONTRASTS}
    _, fam, total = PC.counts(eff, complete, {})
    assert total == math.ceil(100 / 0.95)                # the floor of 100, met by complete blocks at L_f 5%
    assert all(v["L_f"] == 0.05 for v in fam.values())
