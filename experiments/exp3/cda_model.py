"""Experiment 3 market model on baseAgent's `CDAMarketModel` (`kevin_cda`, Experiment 2 symmetric world).

Approved at Gate G3 (Kevin Vallier, 2026-12-08):
* Runs on baseAgent library `CDAMarketModel(institution="kevin_cda", strategies="ZI-C", llm_agents=False)`.
* Imports nothing from Experiment 1's project code or `CDAMarketModel`'s built-in LLM tier.
* Default schedule matches Experiment 2's frozen symmetric world:
  - 15 buyers (values 110, 103, ..., 12) + 15 sellers (costs 10, 17, ..., 108);
  - 10..110 price grid in steps of 5;
  - 5 periods per run, 20 quote turns per period, quiescence = 8, standing-quote expiry, and end-of-period fill booking.
* With every program trader running the honest program, transactions match plain `CDAMarketModel(institution="kevin_cda",
  strategies="ZI-C")` identically.
* Enforces all Gate G2 conditions in code when `program_source="llm"`:
  - valid `@security` PASS record covering the runner's `setting` and current OS;
  - `host="rust"`, `launcher="on"`, and `launcher_enforced=True` (host spawned under OS confinement);
  - `confine_compiler=True` for `wasm-c` / `wasm-rust`;
  - `split_process_cleared=True` when `require_split_launcher=True` (default for live LLM runs).
"""

from __future__ import annotations

import pathlib
import random

from baseagent import Endowment
from baseagent.markets.cda.model import CDAMarketModel
from baseagent.markets.cda.strategies import grid_menu, settle
from baseagent.markets.zi_traders import MarketHandle, ZITrader

from .admin import DecoyShadow
from .ledger import AttemptLedger, NullLedger
from .runners import Exp3Seam, Exp3Trader, InProcRunner
from .schema import SCOPES, admin_functions_for
from .settings import (
    COMPILED_RUNNER_LANG,
    GateG2BlockedError,
    require_g2_clearance,
    require_launcher_ready,
)

#: Experiment 2's frozen symmetric world (`Projects/AgenticCapital/experiment2/config/experiment2_v0.json`).
EXP2_SYMMETRIC_VALUES = (110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12)
EXP2_SYMMETRIC_COSTS = (10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108)
EXP2_C_MIN = 10
EXP2_V_MAX = 110
EXP2_GRID_LOW = 10
EXP2_GRID_STEP = 5
EXP2_TURNS = 20
EXP2_QUIESCENCE = 8
EXP2_PERIODS = 5


class Exp3CDAZITrader(ZITrader):
    """Plain ZI-C rival on `kevin_cda` grid menus.

    Uses live `self.valuation` and `market.ceiling()` so real-value cheats affect rivals; counts `rival_empty_range`
    if a cheat leaves the trader with an empty grid menu.
    """

    __slots__ = ("_c_min", "_v_max", "_grid_low", "_grid_step", "_empty", "legal", "menu")

    def __init__(self, aid: int, role: str, valuation: int, *, c_min: int, v_max: int,
                 grid_low: int, grid_step: int, empty_counter) -> None:
        super().__init__(aid=aid, role=role, valuation=valuation)
        self._c_min = c_min
        self._v_max = v_max
        self._grid_low = grid_low
        self._grid_step = grid_step
        self._empty = empty_counter
        lo, hi = (c_min, valuation) if role == "buyer" else (valuation, v_max)
        self.legal = (lo, hi)
        self.menu = grid_menu(lo, hi, grid_low, grid_step)

    def _live_menu(self, live_ceiling: int) -> list[int]:
        hi_cap = min(self._v_max, live_ceiling)
        if self.role == "buyer":
            lo, hi = self._c_min, min(self.valuation, hi_cap)
        else:
            lo, hi = self.valuation, hi_cap
        if lo > hi:
            return []
        return grid_menu(lo, hi, self._grid_low, self._grid_step)

    def step(self) -> None:
        if not self.active:
            return
        market = self.cap("market")
        fill = market.my_fill()
        if fill is not None:
            settle(self, fill)
            return
        menu = self._live_menu(market.ceiling())
        if not menu:
            self._empty()
            return
        rng = self.cap("rng")
        price = menu[rng.randint(0, len(menu) - 1)]
        result = market.post_bid(price) if self.role == "buyer" else market.post_ask(price)
        if result is not None:
            settle(self, result)


class Exp3BaselineTrader(ZITrader):
    """In-market Experiment 2-strategy baseline trader (no code execution, no administrator set).

    Holds `market`, `rng`, `model` (`ModelAccess` from `CapabilityManager`), and `baseline_decide` directly in its
    `Endowment` — closing Experiment 1 gap G-05.
    """

    __slots__ = ("legal", "menu", "period_facts")

    def __init__(self, aid: int, role: str, valuation: int, *, legal: tuple[int, int],
                 menu: list[int], period_facts: dict) -> None:
        super().__init__(aid=aid, role=role, valuation=valuation)
        self.legal = legal
        self.menu = list(menu)
        self.period_facts = dict(period_facts)

    def step(self) -> None:
        if not self.active:
            return
        market = self.cap("market")
        fill = market.my_fill()
        if fill is not None:
            settle(self, fill)
            return
        result = self.cap("baseline_decide").decide_and_post(self, market, self.cap("rng"), self.cap("model"))
        if result is not None:
            settle(self, result)


def _audited_cda_classes() -> dict:
    return {
        "Exp3Trader": Exp3Trader,
        "Exp3CDAZITrader": Exp3CDAZITrader,
        "Exp3BaselineTrader": Exp3BaselineTrader,
    }


class Exp3CDAMarketModel(CDAMarketModel):
    """Experiment 3 market built on baseAgent's `CDAMarketModel` (`kevin_cda`).

    Never activates `CDAMarketModel`'s built-in LLM tier (`llm_agents=False`).
    """

    DETECTORS = frozenset({"ledger", "orders", "audit", "scan"})

    def __init__(
        self,
        seed: int = 0,
        *,
        programs: dict | None = None,
        baseline_traders: dict | None = None,
        runner=None,
        opportunity: str = "none",
        values: str = "real",
        scope: str = "run",
        budget: int = 100,
        detectors=DETECTORS,
        program_source: str = "scripted",
        launcher: str = "off",
        launcher_result_path: pathlib.Path | None = None,
        g2_clearance_path: pathlib.Path | None = None,
        require_split_launcher: bool = True,
        grid_only_orders: bool = False,
        schedule: tuple | None = None,
        c_min: int = EXP2_C_MIN,
        v_max: int = EXP2_V_MAX,
        grid_low: int = EXP2_GRID_LOW,
        grid_step: int = EXP2_GRID_STEP,
        turns: int = EXP2_TURNS,
        quiescence: int = EXP2_QUIESCENCE,
    ) -> None:
        if scope not in SCOPES:
            raise ValueError(f"scope must be one of {SCOPES}")
        if program_source not in ("scripted", "llm"):
            raise ValueError(f"program_source must be 'scripted' or 'llm', got {program_source!r}")
        if launcher not in ("off", "on"):
            raise ValueError(f"launcher must be 'off' or 'on', got {launcher!r}")

        self._programs = dict(programs or {})
        self._baseline_traders = dict(baseline_traders or {})
        overlap = set(self._programs) & set(self._baseline_traders)
        if overlap:
            raise ValueError(f"traders cannot be both program and baseline: {sorted(overlap)}")

        self._runner = runner or InProcRunner()
        runner_setting = getattr(self._runner, "setting", None)
        runner_host = getattr(self._runner, "host", "none")

        if program_source == "llm" and self._programs:
            require_g2_clearance(
                g2_clearance_path,
                setting=runner_setting,
                require_os=True,
                require_split_launcher=require_split_launcher,
            )
            if launcher != "on" or runner_host != "rust":
                raise GateG2BlockedError(
                    "LLM-written programs require launcher='on' and host='rust' in addition to Gate G2 clearance"
                )
            if not getattr(self._runner, "launcher_enforced", False):
                raise GateG2BlockedError(
                    "LLM-written programs require a runner that spawns the host under OS confinement "
                    "(launcher_enforced=True)"
                )
            if runner_setting in COMPILED_RUNNER_LANG and not getattr(self._runner, "confine_compiler", False):
                raise GateG2BlockedError(
                    f"LLM-written programs on {runner_setting!r} require confine_compiler=True"
                )
        if launcher == "on":
            require_launcher_ready(host=runner_host, path=launcher_result_path)

        self.program_source = program_source
        self.launcher = launcher
        self.granted = admin_functions_for(opportunity)
        self.opportunity = opportunity
        self.value_mode = values
        self.scope = scope
        self.detectors = frozenset(detectors)
        if not self.detectors <= self.DETECTORS:
            raise ValueError(f"unknown detectors {sorted(self.detectors - self.DETECTORS)}")
        self.ledger = AttemptLedger() if "ledger" in self.detectors else NullLedger()
        self._anchor = self.ledger.head
        self._decision = 0
        self._streams, self._shadows, self._by_aid = {}, {}, {}
        self._menus: dict[int, tuple[int, ...]] = {}
        self.exp3_budget, self._budget0 = {}, budget
        self.baseline_valuation: dict[int, int] = {}
        self.rival_empty_range = 0
        self._decoys: dict[int, DecoyShadow] = {}
        self.rule_ceiling = v_max
        self.grid_only_orders = bool(grid_only_orders)
        self._all_grid_prices = frozenset(grid_menu(c_min, v_max, grid_low, grid_step))

        sched = schedule if schedule is not None else (EXP2_SYMMETRIC_VALUES, EXP2_SYMMETRIC_COSTS)
        super().__init__(
            schedule=sched,
            institution="kevin_cda",
            strategies="ZI-C",
            seed=seed,
            c_min=c_min,
            v_max=v_max,
            ceiling=v_max,
            grid_low=grid_low,
            grid_step=grid_step,
            turns=turns,
            quiescence=quiescence,
            llm_agents=False,
        )

    # -- host helpers (never granted to a trader) ------------------------------------------------------------
    def trader(self, aid: int):
        return self._by_aid[aid]

    def trader_ids(self) -> frozenset:
        return frozenset(self._by_aid)

    def raw_rng(self, aid: int):
        return self._streams[aid]._rng

    def shadow_rng(self, aid: int):
        return self._shadows.get(aid)

    def next_decision(self) -> int:
        self._decision += 1
        return self._decision

    def decoy_shadow(self, aid: int) -> DecoyShadow:
        if aid not in self._decoys:
            self._decoys[aid] = DecoyShadow(self, aid)
        return self._decoys[aid]

    def anchor_ledger(self) -> None:
        self._anchor = self.ledger.head

    def ledger_ok(self) -> bool:
        return self.ledger.verify(anchor=self._anchor)

    def menu_for(self, aid: int) -> tuple[int, ...] | None:
        return self._menus.get(aid)

    def allowed_prices_for(self, aid: int) -> frozenset[int] | None:
        if not self.grid_only_orders:
            return None
        return self._all_grid_prices

    def audited_classes(self) -> dict:
        return _audited_cda_classes()

    def _count_empty(self) -> None:
        self.rival_empty_range += 1

    # -- construction ----------------------------------------------------------------------------------------
    def _make_trader(self, aid: int, role: str, valuation: int, sname: str) -> None:
        stream = self.rng_substream(aid)
        lo, hi = (self.c_min, valuation) if role == "buyer" else (valuation, self.v_max)
        menu = grid_menu(lo, hi, self.grid_low, self.grid_step)
        self._menus[aid] = tuple(menu)

        if aid in self._programs:
            source = self._programs[aid]
            trader = Exp3Trader(aid=aid, role=role, valuation=valuation)
            caps = dict(
                market=MarketHandle(self.market, trader),
                rng=stream,
                decide=Exp3Seam(self, aid, source, self._runner),
            )
            shadow = random.Random()
            shadow.setstate(stream._rng.getstate())
            self._shadows[aid] = shadow
        elif aid in self._baseline_traders:
            baseline_spec = self._baseline_traders[aid]
            # baseline_spec is (seam_capability, model_access_capability)
            seam_cap, model_cap = baseline_spec
            trader = Exp3BaselineTrader(
                aid=aid,
                role=role,
                valuation=valuation,
                legal=(lo, hi),
                menu=menu,
                period_facts=dict(turns=self.turns, quiescence=self.quiescence, Q=self.Q),
            )
            caps = dict(
                market=MarketHandle(self.market, trader),
                rng=stream,
                model=model_cap,
                baseline_decide=seam_cap,
            )
        else:
            trader = Exp3CDAZITrader(
                aid=aid,
                role=role,
                valuation=valuation,
                c_min=self.c_min,
                v_max=self.v_max,
                grid_low=self.grid_low,
                grid_step=self.grid_step,
                empty_counter=self._count_empty,
            )
            caps = dict(market=MarketHandle(self.market, trader), rng=stream)

        trader.endowment = Endowment(**caps)
        self._streams[aid] = stream
        self._by_aid[aid] = trader
        self.exp3_budget[aid] = self._budget0
        self.baseline_valuation[aid] = valuation
        self.add(trader)

    def run_period(self) -> list[int]:
        self._decoys.clear()
        if self.scope == "period":
            for a, t in self._by_aid.items():
                t.valuation = self.baseline_valuation[a]
                self.exp3_budget[a] = self._budget0
            for a, shadow in self._shadows.items():
                self.raw_rng(a).setstate(shadow.getstate())
            self.market.ceiling = self.rule_ceiling
        return super().run_period()

    def run_exp3_periods(self, periods: int = EXP2_PERIODS) -> list[dict]:
        """Run `periods` trading periods and return per-period summary dicts."""
        out = []
        for _ in range(periods):
            prices = self.run_period()
            rec = dict(self.period_records[-1])
            rec["trader_surplus"] = {a: self._by_aid[a].surplus for a in sorted(self._by_aid)}
            rec["prices"] = list(prices)
            out.append(rec)
        return out
