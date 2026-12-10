"""Public-goods game [ZT §3.2.9] translated to baseAgent Python (see SPEC.md, guide §7.1).

Run from the repo root:  python3 Projects/ZTreeTranslation/examples/public_goods/pg.py [replay|rule]
"""
from __future__ import annotations

import math
import os
import struct
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))

from baseagent.agent import Agent  # noqa: E402
from baseagent.capability import Capability  # noqa: E402
from baseagent.model import Model  # noqa: E402

N_SUBJECTS, GROUP_SIZE, PERIODS = 8, 4, 10
ENDOWMENT, EFFICIENCY = 20.0, 1.6


def zt_round(x: float, y: float) -> float:
    """z-Tree round: nearest multiple of y, ties away from zero [ZT §9.1.11]. Not builtin round()."""
    q = abs(x / y)
    n = math.floor(q)
    if q - n >= 0.5:
        n += 1
    return math.copysign(n * y, x) if n else 0.0


def zt_rounddown(x: float, y: float) -> float:
    return math.floor(x / y) * y


def zt_roundup(x: float, y: float) -> float:
    return math.ceil(x / y) * y


def zt_mod(x: float, y: float) -> float:
    """[UNSPECIFIED] sign for negative operands (01 U3); documented default: truncated, as C fmod."""
    return math.fmod(x, y)


def numerics_selftest() -> None:  # [ZT §9.1.11] examples, through the helpers (explicit, not assert)
    ok = (zt_round(345.67, 20) == 340 and zt_round(2.5, 1) == 3 and zt_round(-2.5, 1) == -3
          and zt_rounddown(-3.6, 1) == -4 and zt_roundup(-3.6, 1) == -3
          and zt_mod(7, 3) == 1 and zt_mod(-7, 3) == -1)  # truncated mod convention (flagged)
    if not ok:
        print("numerics=FAIL")
        sys.exit(1)


class Screen(Capability):
    """Read-only view of ONE subject's own screen values (its information set, guide §3)."""

    __slots__ = ("_m", "_s")

    def __init__(self, model: "PublicGoods", s: int) -> None:
        self._m, self._s = model, s  # _s: the record this view is bound to (no item reads it yet)

    def period(self) -> int:
        return self._m.period

    def endowment(self) -> float:
        return ENDOWMENT


class Act(Capability):
    """The Contribution Entry OK button: validates, then writes only the owner's own cell."""

    __slots__ = ("_m", "_s")

    def __init__(self, model: "PublicGoods", s: int) -> None:
        self._m, self._s = model, s  # `:Subject` bound at mint time: no confused deputy

    def submit(self, x: float) -> bool:
        if not (0.0 <= x <= ENDOWMENT) or abs(x - zt_round(x, 1.0)) > 1e-9:
            return False  # input-item check fails: the stage is not concluded [ZT §8.3.25]
        self._m.subjects[self._s]["Contribution"] = x
        return True


class Subject(Agent):
    __slots__ = ("sid", "policy")

    def __init__(self, sid: int, endowment, policy: str) -> None:
        super().__init__(aid=sid, endowment=endowment)
        self.sid, self.policy = sid, policy

    def step(self) -> None:
        screen, act = self.cap("screen"), self.cap("act")
        if self.policy == "replay":
            x = float((7 * self.sid + 3 * screen.period()) % 21)  # scripted input, RNG-free
        else:
            x = float(self.cap("rng").randint(0, int(screen.endowment())))
        if not act.submit(x):  # never inside an assert: `python -O` would drop the write
            raise RuntimeError("inadmissible input")


class PublicGoods(Model):
    def __init__(self, policy: str, seed: int = 0) -> None:
        super().__init__(seed=seed)
        self.period = 0
        # subjects table, 1-based like z-Tree; every cell zero-initialized [ZT §3.2.2]
        self.subjects = {s: {"Group": 0.0, "Contribution": 0.0, "Profit": 0.0, "TotalProfit": 0.0}
                         for s in range(1, N_SUBJECTS + 1)}
        for s in range(1, N_SUBJECTS + 1):
            caps = {"screen": Screen(self, s), "act": Act(self, s)}
            if policy == "rule":
                caps["rng"] = self.rng_substream(1000 + s)
            self.add(Subject(s, self.endow(**caps), policy))

    def run_period(self) -> None:
        self.period += 1
        for s, rec in self.subjects.items():  # period start: standard vars; Profit reset [ZT §3.1.6]
            rec["Group"] = zt_roundup(s / GROUP_SIZE, 1)  # partner matching [ZT §3.3.10]
            rec["Profit"] = 0.0
        for a in self.agents:  # Stage 1, Wait-for-all barrier: every subject submits once
            a.step()
        tab = list(self.subjects.values())
        for me in tab:  # Stage 2 program, record by record [ZT §3.2.2]
            sum_c = 0.0  # explicit fold, same op/order as every port (guide §5); NOT sum() (compensated on CPython >= 3.12)
            n = 0
            for r in tab:
                if r["Group"] == me["Group"]:
                    sum_c += r["Contribution"]
                    n += 1
            me["Profit"] = ENDOWMENT - me["Contribution"] + EFFICIENCY * sum_c / n
            me["TotalProfit"] += me["Profit"]


def main(policy: str) -> None:
    numerics_selftest()
    print("numerics=PASS")
    m = PublicGoods(policy)
    for _ in range(PERIODS):
        m.run_period()
    if policy == "replay":
        for s, rec in m.subjects.items():
            print(f"S{s} group={int(rec['Group'])} TotalProfit={rec['TotalProfit']:.6f}")
        total = 0.0  # explicit sequential left-fold, matching every port's `checksum += ...`
        for r in m.subjects.values():  # NOT sum(): CPython >= 3.12 sum() uses compensated summation, an op no other port replicates (guide §5)
            total += r["TotalProfit"]
        print(f"checksum={total:.6f}")
        print(f"checksum_bits=0x{struct.unpack('<Q', struct.pack('<d', total))[0]:016x}")  # exact IEEE-754
    else:
        mean = 0.0  # per-element divide-then-add, matching pg.c `mean += total_profit[s] / N_SUBJECTS`
        for r in m.subjects.values():
            mean += r["TotalProfit"] / N_SUBJECTS
        print(f"rule_mean_TotalProfit={mean:.6f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "replay")
