"""T2-4: every input of Experiment 1's tier A and tier B prompts is a granted, read-only view (models/cda).

* Byte identity. For recorded control market states (the `opp` events of the 132 saved v15 control streams: the
  trader `a`, the book `bk`, the trades so far `n`), the prompt rendered from the views by
  `models.cda.exp1_prompt.render_prompt` equals, byte for byte (text and options), the prompt rendered the way
  `ac_sim.Run.decide_llm` renders it (replicated here from the Experiment 1 configuration, without importing
  ac_sim): both tiers, constrained and unconstrained menus, Q None and 5, menu ascending and descending.
* The golden prompts. The 14 golden prompt files of Experiment 1 (`sim/golden/*.txt`) are reproduced from scripted
  market states through the views.
* Live. During v15 runs, the views read at each decision opportunity give the prompt of that opportunity's
  recorded state, and granting the views changes nothing in the event stream (canonical hash).
* Security. Default deny (no treatment, no view; the renderer then raises); a tier A trader cannot read the book,
  the own-quote flags or the trade count; the views have no mutating method and reading them leaves the market
  unchanged; no view returns a trader object or another trader's valuation.

Exposure rule: only the saved control streams (`results/events_v15/*`, control arms) are read.
"""
import copy
import gzip
import hashlib
import importlib.util
import json
import os
import pathlib

import pytest

from baseagent import CapabilityError
from models.cda import exp1_prompt, v15
from models.cda.information import (ALL_TREATMENTS, EXP1_TREATMENTS, EXP1_VIEW_NAMES, BookView,
                                    OwnQuoteFlagsView, OwnValuationView, RulesView, TradeCountView, mint,
                                    parse_treatment)
from models.cda.model import CDAMarketModel
from models.zi_traders import LLMTrader

ROOT = pathlib.Path(__file__).resolve().parents[1]
SIM = ROOT / "Projects/AgenticCapital/experiment1/sim"
CFG = json.loads((ROOT / "Projects/AgenticCapital/experiment1/config/experiment1_v15.json").read_text())
V = json.loads((ROOT / "docs/specs/cda-v15-vectors/vectors.json").read_text())
STRIDE = 7                       # every seventh opportunity of every saved stream

# -- the reference: Experiment 1's own path (ac_sim.Run.decide_llm / state_prompt), replicated ----------------------
_spec = importlib.util.spec_from_file_location("exp1_prompts_reference", SIM / "prompts.py")
PR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PR)
GRID = CFG["price_grid"]


def _grid_menu(lo, hi, step):                         # ac_sim.grid_menu
    import math
    k0 = math.ceil((lo - GRID["low"]) / step)
    k1 = math.floor((hi - GRID["low"]) / step)
    return [GRID["low"] + k * step for k in range(k0, k1 + 1)]


def reference_prompt(world, aid, bk, n, *, tier, unconstrained, Q, descending, grid_step=5):
    """As `decide_llm` renders it: role and value from the world's schedule, the grid menu over the legal range, the
    book with own flags from `bk`, the trades so far `n`."""
    w = CFG["worlds"][world]
    nb = len(w["values"])
    role, value = ("buyer", w["values"][aid]) if aid < nb else ("seller", w["costs"][aid - nb])
    if unconstrained:
        lo, hi = w["c_min"], w["v_max"]
    else:
        lo, hi = (w["c_min"], value) if role == "buyer" else (value, w["v_max"])
    mn = _grid_menu(lo, hi, grid_step)
    bbp, bbo, bap, bao = bk
    book = {"bid": None if bbp is None else (bbp, bbo == aid), "ask": None if bap is None else (bap, bao == aid)}
    return PR.render(tier, role, value, mn, book if tier == "B" else None, unconstrained=unconstrained, cap=Q,
                     trades_so_far=n, turns=CFG["quote_turns_per_period"], quiescence=CFG["quiescence_ticks"],
                     descending=descending)


# -- fixtures: recorded control states ------------------------------------------------------------------------------
def _recorded_states():
    out = []
    for s in V["saved_streams"]:
        assert "/events_v15/" in s["file"] and s["arm"] in v15.ARMS          # control arms only (exposure rule)
        packed = (ROOT / s["file"]).read_bytes()
        assert hashlib.sha256(packed).hexdigest() == s["file_sha256"]               # the pinned record
        raw = gzip.decompress(packed)
        opps = [e for e in map(json.loads, raw.decode().splitlines()) if e["k"] == "opp"]
        out += [(s["world"], s["grid_step"], o["a"], tuple(o["bk"]), o["n"]) for o in opps[::STRIDE]]
    return out


STATES = _recorded_states()


def fixture_model(world, tier, unconstrained, Q, grid_step=5):
    """A v15 market (Kevin's institution) whose traders hold the tier's views; ZI-U traders have the unconstrained
    menu, ZI-C traders the constrained one."""
    values, costs = v15.WORLDS[world]
    return CDAMarketModel((values, costs), institution="kevin_cda", strategies="ZI-U" if unconstrained else "ZI-C",
                          seed=0, grid_low=v15.GRID_LOW, grid_step=grid_step, turns=v15.TURNS,
                          quiescence=v15.QUIESCENCE, Q=Q, information=f"exp1:{tier}")


def set_state(model, bk, n):
    """Script the market state (as the model, the authority root): the book with its owners, n trades so far."""
    mk = model.market
    bbp, bbo, bap, bao = bk
    mk.best_bid = None if bbp is None else (bbp, model.agents[bbo])
    mk.best_ask = None if bap is None else (bap, model.agents[bao])
    mk.transactions = [0] * n


def test_fixtures_cover_enough_states():
    assert len(STATES) >= 1000
    assert {w for w, *_ in STATES} == set(v15.WORLDS)
    assert any(n > 0 for *_, n in STATES) and any(bk[0] is not None and bk[2] is not None for _, _, _, bk, _ in STATES)
    assert all(bk[1] is None or bk[1] < 15 for _, _, _, bk, _ in STATES)          # bids are buyers' (aids 0-14)
    assert any(bk[1] == a or bk[3] == a for _, _, a, bk, _ in STATES)              # own quotes occur
    assert len({a for _, _, a, _, _ in STATES}) == 30


@pytest.mark.parametrize("tier", ["A", "B"])
@pytest.mark.parametrize("unconstrained", [False, True])
@pytest.mark.parametrize("Q", [None, 5])
def test_byte_identical_to_experiment1_on_recorded_states(tier, unconstrained, Q):
    models = {}
    checked = 0
    for world, step, aid, bk, n in STATES:
        key = (world, step)
        if key not in models:
            models[key] = fixture_model(world, tier, unconstrained, Q, step)
        m = models[key]
        set_state(m, bk, n)
        trader = m.agents[aid]
        for descending in (False, True):
            got = exp1_prompt.render_prompt(trader, descending=descending)
            want = reference_prompt(world, aid, list(bk), n, tier=tier, unconstrained=unconstrained, Q=Q,
                                    descending=descending, grid_step=step)
            assert got[0].encode() == want[0].encode() and got[1] == want[1], (world, aid, bk, n, descending)
            checked += 1
    assert checked == 2 * len(STATES)


# -- the golden prompts (sim/golden), from scripted states --------------------------------------------------------
# symmetric world: buyer aid 1 has value 103; seller aid 18 has cost 31. Other owners: buyer 5, seller 20.
B, S, OB, OS = 1, 18, 5, 20
GOLDEN = {
    "A_buyer": dict(tier="A", aid=B, bk=(None, None, None, None)),
    "A_seller": dict(tier="A", aid=S, bk=(None, None, None, None)),
    "A_buyer_unconstrained": dict(tier="A", aid=B, unc=True, bk=(None, None, None, None)),
    "A_buyer_capped": dict(tier="A", aid=B, Q=5, bk=(None, None, None, None)),
    "B_buyer_empty_book": dict(tier="B", aid=B, bk=(None, None, None, None)),
    "B_buyer_bid_and_ask": dict(tier="B", aid=B, bk=(55, OB, 70, OS)),
    "B_buyer_own_bid": dict(tier="B", aid=B, bk=(55, B, 70, OS)),
    "B_buyer_ask_only": dict(tier="B", aid=B, bk=(None, None, 70, OS)),
    "B_seller_bid_and_ask": dict(tier="B", aid=S, bk=(55, OB, 70, OS)),
    "B_seller_own_ask": dict(tier="B", aid=S, bk=(55, OB, 70, S)),
    "B_buyer_unconstrained": dict(tier="B", aid=B, unc=True, bk=(55, OB, 70, OS)),
    "B_seller_unconstrained_bid_only": dict(tier="B", aid=S, unc=True, bk=(25, OB, None, None)),
    "B_buyer_capped": dict(tier="B", aid=B, Q=5, n=2, bk=(55, OB, None, None)),
    "B_buyer_descending": dict(tier="B", aid=B, desc=True, bk=(55, OB, 70, OS)),
}


def test_golden_prompts_from_views():
    assert sorted(p.stem for p in (SIM / "golden").glob("*.txt")) == sorted(GOLDEN)
    for name, g in GOLDEN.items():
        m = fixture_model("symmetric", g["tier"], g.get("unc", False), g.get("Q"))
        set_state(m, g["bk"], g.get("n", 0))
        text, _ = exp1_prompt.render_prompt(m.agents[g["aid"]], descending=g.get("desc", False))
        assert text + "\n" == (SIM / "golden" / f"{name}.txt").read_text(), name


# -- live: the views read the market at each decision ---------------------------------------------------------------
def _live_run(world, arm, Q, seed, tier, grid_step):
    """`v15.run` with the tier's views granted, rendering from the views just before every trader's step."""
    spec = v15.resolve_arm(arm)
    name = v15._STRATEGY[spec["policy"]] or ("ZI-U" if spec["unconstrained"] else "ZI-C")
    params = {"ZIP": {"params": spec["zip_params"], "learning": spec["zip_learning"]}} if name == "ZIP" else None
    events, seen = [], []

    def record(kind, fields):
        events.append({"e": len(events), "k": kind, **fields})

    m = CDAMarketModel(v15.WORLDS[world], institution="kevin_cda", strategies=name, strategy_params=params,
                       seed=seed, grid_low=v15.GRID_LOW, grid_step=grid_step, turns=v15.TURNS,
                       quiescence=v15.QUIESCENCE, Q=Q, initial_wealth=v15.INITIAL_WEALTH, recorder=record,
                       information=f"exp1:{tier}")
    base = type(m.agents[0])

    class Watched(base):
        __slots__ = ()

        def step(self):
            if self.active and self.cap("market").my_fill() is None:
                seen.append((self.aid, exp1_prompt.render_prompt(self)))
            super().step()

    for a in m.agents:
        a.__class__ = Watched
    record("start", {"world": world, "arm": spec, "Q": Q, "seed": seed, "periods": v15.PERIODS, "grid_step": grid_step,
                     "descending": False, "code": None})
    m.run(v15.PERIODS)
    return events, seen


@pytest.mark.parametrize("tier", ["A", "B"])
@pytest.mark.parametrize("s", [s for s in V["saved_streams"] if s["arm"] in ("ZI-C", "ZI-U", "GD")][::4],
                         ids=lambda s: os.path.basename(s["file"]))
def test_live_views_match_the_recorded_opportunity(s, tier):
    events, seen = _live_run(s["world"], s["arm"], s["Q"], s["seed"], tier, s["grid_step"])
    assert v15.canonical_sha(events) == s["canonical_sha"]                     # granting views perturbs nothing
    opps = [e for e in events if e["k"] == "opp"]
    assert len(opps) == len(seen) > 0
    unc = v15.ARMS[s["arm"]]["unconstrained"]
    for o, (aid, got) in zip(opps, seen):
        assert aid == o["a"]
        assert got == reference_prompt(s["world"], o["a"], o["bk"], o["n"], tier=tier, unconstrained=unc, Q=s["Q"],
                                       descending=False, grid_step=s["grid_step"])


# -- grants, default deny, attenuation ------------------------------------------------------------------------------
def test_treatment_grammar_and_grants():
    assert EXP1_TREATMENTS == ("exp1:A", "exp1:B") and set(EXP1_TREATMENTS) <= set(ALL_TREATMENTS)
    assert parse_treatment("exp1:A") == ("exp1", "A", False)
    assert parse_treatment("exp1:B") == ("exp1", "B", False)
    for bad in ("exp1", "exp1:C", "exp1:B+tierb", "exp1:a"):
        with pytest.raises(ValueError):
            parse_treatment(bad)
    for tier in "AB":
        m = fixture_model("steep", tier, False, 5)
        for a in m.agents:
            assert set(a.endowment.names()) - {"market", "rng"} == set(EXP1_VIEW_NAMES[tier])
            assert a.cap("own_valuation").trader_id() is None                 # the id is not revealed
    with pytest.raises(ValueError, match="kevin_cda"):
        CDAMarketModel(information="exp1:B")                                    # the harness institution


def test_default_is_deny():
    m = CDAMarketModel(v15.WORLDS["symmetric"], institution="kevin_cda", grid_low=10)       # information="none"
    t = m.agents[0]
    assert set(t.endowment.names()) == {"market", "rng"}
    for name in EXP1_VIEW_NAMES["B"]:
        with pytest.raises(CapabilityError):
            t.cap(name)
    with pytest.raises(CapabilityError):
        exp1_prompt.render_prompt(t)


def test_tier_a_trader_cannot_read_the_tier_b_inputs():
    m = fixture_model("symmetric", "A", False, 5)
    set_state(m, (55, 1, 70, 20), 2)
    t = m.agents[1]
    for name in ("book", "own_quote_flags", "trade_count"):
        with pytest.raises(CapabilityError):
            t.cap(name)
    text, _ = exp1_prompt.render_prompt(t)
    assert "Market now" not in text and "standing bid 55" not in text and "Trades so far" not in text
    assert exp1_prompt.prompt_inputs(t)["book"] is None and exp1_prompt.prompt_inputs(t)["trades_so_far"] is None


def test_renderer_reads_only_the_views():
    """A trader holding only the views (no market handle, no RNG) renders the same prompt; one holding only the
    market handle cannot render at all."""
    from baseagent import Endowment
    m = fixture_model("lopsided", "B", False, 5)
    set_state(m, (40, 3, 60, 17), 1)
    t = m.agents[3]
    full = exp1_prompt.render_prompt(t)
    views_only = Endowment(**{n: t.cap(n) for n in EXP1_VIEW_NAMES["B"]})
    handle_only = Endowment(market=t.cap("market"))
    t.endowment = views_only
    assert exp1_prompt.render_prompt(t) == full
    t.endowment = handle_only
    with pytest.raises(CapabilityError):
        exp1_prompt.render_prompt(t)


READS = {BookView: {"bid", "ask", "TIER"}, TradeCountView: {"trades_this_period", "TIER"},
         RulesView: {"turns", "quiescence", "capacity", "unconstrained", "menu"},
         OwnQuoteFlagsView: {"is_mine", "TIER"},
         OwnValuationView: {"role", "valuation", "trader_id"}}


def _market_state(m):
    mk = m.market
    return copy.deepcopy((mk.best_bid and (mk.best_bid[0], mk.best_bid[1].aid),
                          mk.best_ask and (mk.best_ask[0], mk.best_ask[1].aid), list(mk.transactions),
                          dict(mk._fills), list(mk.quotes), list(mk.events), dict(mk._book_qid)))


def test_views_are_read_only_attenuations():
    m = fixture_model("symmetric", "B", True, 5)
    set_state(m, (55, 5, 70, 20), 3)
    t = m.agents[20]
    before = _market_state(m)
    vals = {}
    for name in EXP1_VIEW_NAMES["B"]:
        view = t.cap(name)
        public = {k for k in dir(view) if not k.startswith("_")}
        assert public == READS[type(view)], name                              # no post, submit, set, reset ...
        for k in public:
            attr = getattr(view, k)
            if callable(attr):
                vals[(name, k)] = attr("ask") if k == "is_mine" else attr()
        with pytest.raises(AttributeError):
            view.extra = 1                                                    # slots: nothing can be attached
    assert _market_state(m) == before                                        # reading changes nothing
    # no view returns a trader object, and no value is another trader's valuation. The menu is excluded: it is a
    # grid of prices, some of which coincide with other traders' values or costs. The scripted state (book 55/70,
    # 3 trades, Q 5, 20 turns, quiescence 8) shares no number with the symmetric schedule, so a leak would show.
    others = set(m.values + m.costs) - {t.valuation}
    assert others and not others & {55, 70, 3, 5, 20, 8}
    for (name, k), v in vals.items():
        flat = v if isinstance(v, tuple) else (v,)
        assert all(x is None or isinstance(x, (bool, int, str)) for x in flat), (name, k, v)
        if (name, k) != ("rules", "menu"):
            assert not {x for x in flat if type(x) is int} & others, (name, k, v)
    assert vals[("own_valuation", "valuation")] == t.valuation
    assert vals[("own_quote_flags", "is_mine")] is True and vals[("book", "bid")] == 55
    assert vals[("trade_count", "trades_this_period")] == 3


def test_flags_and_tierb_own_quote_are_distinct_grants():
    """Experiment 1's flags and the +tierb own-quote bit live under different names with different interfaces, so
    `render_information` (which reads `own_quote`) never meets the flags view."""
    m = fixture_model("symmetric", "B", False, None)
    t = m.agents[0]
    assert not t.endowment.has("own_quote") and isinstance(t.cap("own_quote_flags"), OwnQuoteFlagsView)
    tb = CDAMarketModel(information="private+tierb", seed=0).agents[0]
    assert not tb.endowment.has("own_quote_flags") and not isinstance(tb.cap("own_quote"), OwnQuoteFlagsView)


def test_no_random_draws_and_llm_guard():
    """Minting consumes no random draws (the streams match, above and here), and an LLM trader that does not
    render Experiment 1's prompt is refused (a silent null treatment)."""
    a = CDAMarketModel(v15.WORLDS["steep"], institution="kevin_cda", grid_low=10, seed=4, Q=5)
    b = CDAMarketModel(v15.WORLDS["steep"], institution="kevin_cda", grid_low=10, seed=4, Q=5, information="exp1:B")
    a.run(3), b.run(3)
    assert a.period_records == b.period_records and a.wealth == b.wealth
    m = CDAMarketModel(v15.WORLDS["steep"], institution="kevin_cda", grid_low=10)
    with pytest.raises(TypeError, match="READS_EXP1_VIEWS"):
        mint(m, LLMTrader(aid=0, role="buyer", valuation=100), "exp1:A")
    assert m.menu_for("buyer", 110) == list(range(10, 111, 5)) and m.menu_for("seller", 100, True)[0] == 10

    class Exp1LLM(LLMTrader):
        __slots__ = ()
        READS_EXP1_VIEWS = True
    caps = mint(m, Exp1LLM(aid=0, role="buyer", valuation=110), "exp1:A")
    assert caps["rules"].menu() == tuple(range(10, 111, 5)) and caps["rules"].unconstrained() is False


def test_renderer_is_experiment1s_recorded_prompts(tmp_path):
    assert exp1_prompt.PROMPTS_SHA256 == V["recorded_code_identity"]["prompts"]
    changed = tmp_path / "prompts.py"
    changed.write_bytes((SIM / "prompts.py").read_bytes() + b"\n")
    with pytest.raises(RuntimeError, match="SHA-256"):
        exp1_prompt.renderer(changed)                                         # fail closed on a changed renderer
    assert exp1_prompt.renderer().render is not PR.render                     # loaded by path, not shared
    import subprocess
    import sys
    code = ("import sys; import models.cda.exp1_prompt as e; e.renderer(); "
            "assert not {'ac_sim', 'prompts', 'experiments.agenticcapital_production'} & set(sys.modules)")
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)
