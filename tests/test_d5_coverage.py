"""D5 coverage study (Projects/AgenticCapital/experiment1/exploratory/within-period-speed/coverage/d5_coverage.py):
the committed grid, its cross-checks against the approved plans and configurations, and the scoring helpers. The study
itself needs agenticStats at its pin and runs outside CI."""
import importlib.util
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "Projects/AgenticCapital/experiment1/exploratory/within-period-speed/coverage/d5_coverage.py"


@pytest.fixture(scope="module")
def C():
    spec = importlib.util.spec_from_file_location("d5_coverage", PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_repo_root(C):
    assert C.REPO == ROOT


def test_grid(C):
    singles, pairs = C.grid()
    assert singles["ZI-C/symmetric"] == [70, 100, 140, 160, 1000]
    assert singles["GD/symmetric"] == singles["ZI-C/symmetric"] == singles["ZI-C-Q5/symmetric"]
    assert singles["ZI-C/steep"] == singles["GD/steep"] == [70, 90, 200, 240, 1000]
    assert singles["ZI-C/lopsided"] == singles["GD/lopsided"] == [60, 1000]
    assert singles["ZI-U/symmetric"] == [60, 62, 141, 240, 1000]
    assert len(pairs) == 13
    assert ("ZI-U/symmetric", 141, "ZI-U/symmetric", 1000) in pairs
    assert all(p[3] == 1000 for p in pairs)


def test_pool_seeds_outside_experiment_blocks(C):
    lo, hi = C.SEED_FIRST, C.SEED_FIRST + C.POOL_N - 1
    assert (lo, hi) == (800001, 850000)
    assert lo > 660001 + 60          # the last block the configurations name (extensions)


def test_run_counts_match_plans(C):
    C.check_run_counts()             # exits on any difference


def test_configs_share_the_rule_trader_market(C):
    C.check_configs()


def test_scoring(C):
    pytest.importorskip("scipy")
    r = C.rate([True] * 930 + [False] * 70, [True] * 1000, [0.1] * 1000)
    assert r["coverage_misses_counted"] == pytest.approx(0.93)
    assert C.flag(r, 0.95)
    ok = C.rate([True] * 935 + [False] * 65, [True] * 1000)
    assert not C.flag(ok, 0.95)                     # 0.935 + 2 SE >= 0.95
    miss = C.rate([True] * 10, [True] * 5 + [False] * 5)
    assert miss["share_not_reported"] == 0.5
    p = C.chance_of_flag(1000, 0.95)
    assert 0 < p < 0.05
