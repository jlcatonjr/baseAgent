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
    assert len(pairs) == 13 + 5 * 11               # run 1's 13, plus each mixture at 11 run counts against ZI-U
    assert ("ZI-U/symmetric", 141, "ZI-U/symmetric", 1000) in pairs
    assert all(p[3] == 1000 for p in pairs)


def test_mixtures(C):
    singles, pairs = C.grid()
    ns = [60, 62, 70, 90, 100, 140, 141, 160, 200, 240, 1000]
    assert sorted(C.MIX) == sorted(f"MIX-{q}/symmetric" for q in (0.002, 0.005, 0.01, 0.02, 0.05))
    for m, (base, other, q) in C.MIX.items():
        assert (base, other) == ("ZI-U/symmetric", "ZI-C/symmetric")
        assert singles[m] == ns
        assert {(p[1], p[2]) for p in pairs if p[0] == m} == {(n, base) for n in ns}
    assert min(n * q for n in ns for q in C.MIX_Q) == pytest.approx(0.12)
    assert max(n * q for n in ns for q in C.MIX_Q) == pytest.approx(50)


def test_bounds(C):
    assert C.bounds(-0.2, "A") == C.bounds(-0.2, "path") == (-0.2, 1.0)
    lo, hi = C.bounds(-0.2, "D")
    assert lo == pytest.approx(19 * -0.2 / 20) and hi == pytest.approx(19 / 20)


def test_draw_and_regime(C):
    """A mixture draw takes k ~ Binomial(n, q) runs from the other pool and keeps the base runs disjoint from ``avoid``;
    a turn's regime follows the band's markers."""
    from types import SimpleNamespace as NS
    T = C.T
    pools = {"ZI-U/symmetric": {"A": -np.arange(1.0, 501), "D": np.zeros(500), "path": np.zeros((500, T))},
             "ZI-C/symmetric": {"A": np.ones(500), "D": np.ones(500), "path": np.ones((500, T))}}
    C._POOLS.clear()
    C._POOLS.update(pools)
    rng = np.random.default_rng(1)
    A, D, path, idx = C._draw("MIX-0.05/symmetric", 400, rng, avoid=np.arange(0, 50))
    assert idx is None and A.size == D.size == path.shape[0] == 400
    k = int((A == 1).sum())
    assert 5 <= k <= 40                              # about 20 runs from ZI-C
    base = -A[A < 0] - 1                             # the base-pool indices drawn
    assert base.size == 400 - k and base.min() >= 50 and np.unique(base).size == base.size   # disjoint from avoid
    with pytest.raises(ValueError):                  # only 10 base runs are free: 400 - k cannot be drawn
        C._draw("MIX-0.05/symmetric", 400, np.random.default_rng(2), avoid=np.arange(0, 490))
    C._POOLS.clear()
    f, t_ = np.zeros(T, bool), np.ones(T, bool)
    single = NS(constant_turns=t_, exact_turns=t_, exact_turns_a=None, exact_turns_b=None)
    assert C._regime(single, 0) == "constant"
    assert C._regime(NS(constant_turns=f, exact_turns=t_, exact_turns_a=None, exact_turns_b=None), 0) == "exact"
    diff = NS(constant_turns=f, exact_turns=f, exact_turns_a=t_, exact_turns_b=f)
    assert C._regime(diff, 0) == "one exact"
    other = NS(constant_turns=f, exact_turns=f, exact_turns_a=f, exact_turns_b=f)
    assert C._regime(other, 0) == "other"


def test_exact_record(C):
    """The bootstrap-beside coverage counts only replicates whose reported interval was exact."""
    recs = [{"ex": {"R1 interval": (True, False)}}, {"ex": {"R1 interval": (True, True)}},
            {"ex": {"R1 interval": (False, False)}}, {"ex": {"R1 interval": (False, False)}},
            {"ex": {"R1 interval": (True, None)}}]          # a constant set: exact, no bootstrap interval
    r = C._exact_record(recs, "R1 interval")
    assert r["exact_share"] == 0.6
    assert r["bootstrap_beside_n"] == 2 and r["bootstrap_beside_coverage"] == 0.5


def test_betting_scoring(C):
    """An empty betting interval is reported and misses; a path is scored turn by turn and the band needs every turn."""
    from types import SimpleNamespace as NS
    T = C.T
    assert C._bet_iv(None, 0.5)[:2] == (False, False)
    hit, rep, w = C._bet_iv(NS(empty=True, lo=None, hi=None), 0.5)
    assert (hit, rep) == (False, True) and w != w          # NaN width
    assert C._bet_iv(NS(empty=False, lo=0.4, hi=0.6), 0.5)[:2] == (True, True)
    truth = np.full(T, 0.5)
    lo, hi = np.full(T, 0.4), np.full(T, 0.6)
    lo2 = lo.copy(); lo2[3] = np.nan
    bp = NS(pointwise_lo=lo2, pointwise_hi=hi, band_lo=lo, band_hi=hi, pointwise_empty=np.isnan(lo2),
            band_empty=np.zeros(T, bool))
    band, pw, pe, be = C._bet_path(bp, truth)
    assert band[0] is True and pe == 1 and be == 0
    assert pw[3][:2] == (False, True) and all(x[0] for i, x in enumerate(pw) if i != 3)
    bp.band_lo = lo2
    assert C._bet_path(bp, truth)[0][0] is False


def test_pin(C):
    assert C.PIN == "0a251523d607eb7674d4199e293110bfdb055c28"
    assert C.AS_FILES["agenticstats/inference/cluster_bootstrap.py"] == \
        "3af6cf980909d98ac954462310c96fdf7ef7430e8d2770f0a6ebbfba6ddaed84"
    assert C.AS_FILES["agenticstats/inference/betting_ci.py"] == \
        "57ef95b4bfb259e6ee2b580b0c790a4aca65bf018cc5e65f87df4d2941a3c754"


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
