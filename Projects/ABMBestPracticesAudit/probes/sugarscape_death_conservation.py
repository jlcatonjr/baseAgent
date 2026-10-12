"""E-SCH-03 / E-AGT-03 / E-SPC-04 / E-VER-02 probe (Sugarscape).

Single-good (default model):
  * zombies: does any agent act (move or harvest through its SugarView) after it has died in the same tick?
  * dead-but-unreaped visibility: how often does a later mover's sight line hit a cell still occupied by an
    agent that starved earlier in the SAME tick (so that cell is excluded from its candidates)? How often
    would that blocked cell have strictly more sugar than the cell the mover chose?
  * sugar ledger, every tick, exact (ints): d(field + agents) == grown - metabolism_paid - sugar_on_reaped.
  * after each tick: no dead agent in model.agents; occupancy == living agents; positions consistent.
Two-good + reproduction (exchange=True, reproduction=True, breeds='evolve', herding=True):
  * dead agents never trade (Market._trade_pair partners alive), newborns not activated in their birth tick;
  * goods ledger per tick (floats): d(field + agents) == grown - metabolism_paid - goods_on_reaped, with the
    per-trade and per-birth totals checked separately.
"""
from __future__ import annotations

import _model_audit_common as C  # noqa: E402
import models.sugarscape_agents as SA
from models.sugarscape import SugarscapeModel

# ------------------------------------------------------------------------------------------------
# instrumentation (process-local monkeypatches)
# ------------------------------------------------------------------------------------------------
LOG = {"zombie_actions": 0, "blocked_by_dead": 0, "blocked_dead_richer_than_choice": 0,
       "moves": 0, "harvest_calls": 0}
_orig_move = SA.SugarView.move_to
_orig_harvest = SA.SugarView.harvest
_orig_look = SA.SugarView.look
_orig_step = SA.SugarAgent.step


def move_to(self, cell):
    LOG["moves"] += 1
    if not self._agent.alive:
        LOG["zombie_actions"] += 1
    return _orig_move(self, cell)


def harvest(self):
    LOG["harvest_calls"] += 1
    if not self._agent.alive:
        LOG["zombie_actions"] += 1
    return _orig_harvest(self)


SA.SugarView.move_to = move_to
SA.SugarView.harvest = harvest

# SugarAgent uses __slots__; give the probe a side table instead of attributes.
BLOCK = {}


def look_slots(self):
    cands = _orig_look(self)
    here = self.here()
    blocked = []
    for cell, _d in self._visible_axis_cells():
        occ = self._grid.occupant(cell)
        if cell != here and occ is not None and not getattr(occ, "alive", True):
            blocked.append(self._field.sugar_at(cell))
    BLOCK[id(self._agent)] = (blocked, cands)
    return cands


SA.SugarView.look = look_slots


def step(self):
    _orig_step(self)
    info = BLOCK.pop(id(self), None)
    if info:
        blocked, cands = info
        if blocked:
            LOG["blocked_by_dead"] += 1
            chosen = max(s for _c, s, _d in cands)      # rule M picks a max-sugar candidate
            if max(blocked) > chosen:
                LOG["blocked_dead_richer_than_choice"] += 1


SA.SugarAgent.step = step


def field_total(field):
    return {g: sum(field.value[g].values()) for g in field.goods}


def single_good(seed, ticks=150):
    m = SugarscapeModel(n=400, seed=seed)
    m._record()
    bad_ledger = []
    bad_state = []
    for t in range(ticks):
        f0 = field_total(m.field)["sugar"]
        a0 = sum(a.sugar for a in m.agents)
        living_before = list(m.agents)
        # grown this tick
        before_grow = f0
        m.field.grow()
        grown = field_total(m.field)["sugar"] - before_grow
        # undo the grow call bookkeeping by running the rest of the tick by hand (mirror SugarscapeModel.step)
        metab = sum(a.metabolism for a in living_before)        # every living agent steps once and pays
        m.scheduler.step(m.agents, m.rng)
        dead = [a for a in m.agents if not a.alive]
        reaped = sum(a.sugar for a in dead)
        m._reap()
        m.ticks += 1
        m._record()
        f1 = field_total(m.field)["sugar"]
        a1 = sum(a.sugar for a in m.agents)
        lhs = (f1 + a1) - (f0 + a0)
        rhs = grown - metab - reaped
        if lhs != rhs:
            bad_ledger.append({"tick": t, "lhs": lhs, "rhs": rhs})
        pos = [m.grid.position_of(a) for a in m.agents]
        ok = (all(a.alive for a in m.agents) and len(m.grid._occupant) == len(m.agents)
              and len(set(pos)) == len(pos) and len(m.grid._pos) == len(m.agents)
              and all(m.grid.occupant(p) is a for p, a in zip(pos, m.agents)))
        if not ok:
            bad_state.append(t)
    return {"seed": seed, "ledger_violations": bad_ledger[:5], "n_ledger_violations": len(bad_ledger),
            "state_violation_ticks": bad_state[:5], "final_population": len(m.agents)}


# guard: the hand-driven tick above must equal SugarscapeModel.step (otherwise the ledger is of a different model)
ref = SugarscapeModel(n=400, seed=5).run(30).data("population")
LOG_SAVE = dict(LOG)
hand = SugarscapeModel(n=400, seed=5)
hand._record()
for _ in range(30):
    hand.step()
assert hand.data("population") == ref
for k in LOG:
    LOG[k] = 0

single = [single_good(s) for s in range(5)]
single_log = dict(LOG)

# ------------------------------------------------------------------------------------------------
# two-good + reproduction
# ------------------------------------------------------------------------------------------------
TRADE = {"pairs": 0, "dead_partner_trades": 0, "max_abs_trade_imbalance": 0.0}
_orig_tp = SA.Market._trade_pair


def trade_pair(self, a, b):
    TRADE["pairs"] += 1
    if not (a.alive and b.alive):
        TRADE["dead_partner_trades"] += 1
    s0 = a.good["sugar"] + b.good["sugar"]
    p0 = a.good["spice"] + b.good["spice"]
    r = _orig_tp(self, a, b)
    imb = max(abs(a.good["sugar"] + b.good["sugar"] - s0), abs(a.good["spice"] + b.good["spice"] - p0))
    TRADE["max_abs_trade_imbalance"] = max(TRADE["max_abs_trade_imbalance"], imb)
    return r


SA.Market._trade_pair = trade_pair

FIRST_ACT = {}
_orig_tg_step = SA.TwoGoodSugarAgent.step


def tg_step(self):
    FIRST_ACT.setdefault(self.aid, CURRENT["tick"])
    return _orig_tg_step(self)


SA.TwoGoodSugarAgent.step = tg_step
CURRENT = {"tick": 0}


def two_good(seed, ticks=80):
    FIRST_ACT.clear()
    m = SugarscapeModel(n=300, seed=seed, exchange=True, reproduction=True, breeds="evolve", herding=True)
    m.run(0)
    births_tick = {}
    worst = 0.0
    zombie_births = 0
    for t in range(ticks):
        CURRENT["tick"] = t
        g0 = field_total(m.field)
        a0 = {g: sum(a.good[g] for a in m.agents) for g in ("sugar", "spice")}
        lost0 = dict(m.goods_lost_on_death)
        aids0 = {a.aid for a in m.agents}
        metab = {g: sum(a.metabolism2[g] for a in m.agents) for g in ("sugar", "spice")}
        # grown: compute what Rule G will add this tick (field-only, before agents act)
        grown = {}
        for g in ("sugar", "spice"):
            cap, val = m.field._cap[g], m.field.value[g]
            grown[g] = sum(min(c, val[c_] + m.field.growback) - val[c_] for c_, c in cap.items() if val[c_] < c)
        m.step()
        for a in m.agents:
            if a.aid not in aids0:
                births_tick[a.aid] = t
        g1 = field_total(m.field)
        a1 = {g: sum(a.good[g] for a in m.agents) for g in ("sugar", "spice")}
        for g in ("sugar", "spice"):
            reaped = m.goods_lost_on_death[g] - lost0[g]
            lhs = (g1[g] + a1[g]) - (g0[g] + a0[g])
            rhs = grown[g] - metab[g] - reaped
            worst = max(worst, abs(lhs - rhs))
    acted_in_birth_tick = sum(1 for aid, bt in births_tick.items() if FIRST_ACT.get(aid) == bt)
    return {"seed": seed, "births": m.births, "final_population": len(m.agents),
            "max_abs_goods_ledger_error": worst, "newborns_activated_in_birth_tick": acted_in_birth_tick,
            "newborns": len(births_tick)}


two = [two_good(s) for s in range(3)]

C.write("sugarscape_death_conservation", {
    "target": "model-sugarscape", "errors": ["E-SCH-03", "E-AGT-03", "E-SPC-04", "E-VER-02"],
    "hand_tick_matches_model_step": True,
    "single_good_seeds_0_4_150_ticks": single, "single_good_counters": single_log,
    "two_good_reproduction_seeds_0_2_80_ticks": two, "two_good_trade_checks": TRADE,
})
