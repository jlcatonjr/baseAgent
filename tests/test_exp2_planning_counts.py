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


def _noisy_eff():
    import random
    rng = random.Random(7)
    return {c: {str(b): 0.5 + rng.gauss(0, 0.05) for b in range(1, 11)} for c in
            ("LC-0", "LU-0", "LC-R", "LU-R", "LC-0-M", "LU-0-M", "LC-R-M", "LU-R-M", "ZI-C", "ZI-U")}


def test_drop_pair_uses_two_contrasts_at_2_5_percent():
    complete = {f: list(range(1, 11)) for f in PC.CONTRASTS}
    per, _, _ = PC.counts(_noisy_eff(), complete, {}, drop_pair=True)
    sec = {k: v for k, v in per.items() if v["family"].startswith("secondary")}
    assert set(sec) == {"LC-0-M vs ZI-C", "LU-0-M vs ZI-U"}
    assert all(v["alpha"] == 0.025 for v in sec.values())


def test_loss_share_above_floor_raises_the_count():
    complete = {f: list(range(1, 11)) for f in PC.CONTRASTS}
    _, fam, total = PC.counts(_noisy_eff(), complete, {"primary": 0.2})
    assert fam["primary"]["L_f"] == 0.2
    assert fam["primary"]["blocks"] == math.ceil(max(fam["primary"]["n_f"], 100) / 0.8)


def test_loss_shares_count_explained_losses_and_refuse_others():
    import pytest
    fams = list(PC.CONTRASTS)
    s = {"status": {str(b): "closed" for b in range(1, 11)},
         "complete": {"primary": list(range(1, 10)), fams[1]: list(range(1, 11))},
         "failures": {"10": {"cell": "LU-R"}}, "breaches": []}
    assert PC.loss_shares(s, fams) == {"primary": 0.1, fams[1]: 0.0}
    s["failures"] = {}
    with pytest.raises(SystemExit):
        PC.loss_shares(s, fams)


def test_calendar_matches_hand_case():
    # one LLM cell of 1 hour, 6 blocks, 3 in flight, ample workers: two waves of one hour
    cal = PC.calendar(6, {"LC-0": {1: 1.0}}, {1: ["LC-0", "ZI-C"]}, W=48, B=3, reps=5)
    assert abs(cal["median_days"] - 2 / 24) < 1e-9
    # one worker: six hours in series
    cal = PC.calendar(6, {"LC-0": {1: 1.0}}, {1: ["LC-0"]}, W=1, B=3, reps=5)
    assert abs(cal["median_days"] - 6 / 24) < 1e-9
