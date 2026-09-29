"""zt_semantics.py: a minimal Mode-R kernel for z-Tree program semantics, with self-tests.

This file backs `02-translation-guide.md` §4 and §8 step 2. It implements just enough of z-Tree's
evaluation model to reproduce the manual's own worked examples:

  * record-by-record program execution           [ZT §3.2.2]
  * table functions over live columns             [ZT §3.2.1]
  * the scope operator `:` passed as an explicit outer record   [ZT §3.2.4]
  * zero-valued unassigned cells                  [ZT §3.2.2, §3.2.10]
  * round/rounddown/roundup, ties away from zero  [ZT §9.1.11]
  * array index round-to-nearest + clamp          [ZT §3.12.5]
  * `for` leaves the loop variable at its last value  [ZT §3.10.2]

HONEST SCOPE: the expected values below are the outcomes *documented in the manual* (z-Tree 4.1,
Fischbacher, Bendrick & Schmid 2019). Passing these tests shows the kernel agrees with the manual.
It does NOT show agreement with a running z-Tree binary; that needs the replay oracle (guide §8, rung 3).

Run:  python3 Projects/ZTreeTranslation/examples/zt_semantics.py
"""
from __future__ import annotations

import math
import sys
from typing import Callable, Iterable

# ----------------------------------------------------------------------------- numerics helpers


def zt_round(x: float, y: float) -> float:
    """z-Tree round(x, y): the multiple of y nearest x, ties away from zero [ZT §9.1.11].

    Python's built-in round() rounds half to even and must never be used for z-Tree values.
    """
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
    """[UNSPECIFIED] for negative operands (01 U3). Documented default here: truncated (C fmod)."""
    return math.fmod(x, y)


class ZtArray:
    """z-Tree `array v[lo, hi, step]`: indices round to the nearest slot and clamp [ZT §3.12.5]."""

    def __init__(self, lo: float, hi: float | None = None, step: float = 1.0, fill: object = 0.0):
        if hi is None:  # `array v[n]` means indices 1..n
            lo, hi = 1.0, lo
        self.lo, self.step = lo, step
        self.n = int(zt_round((hi - lo) / step, 1)) + 1
        self.v = [fill] * self.n

    def _slot(self, idx: float) -> int:
        k = int(zt_round((idx - self.lo) / self.step, 1))  # tie rule [UNSPECIFIED] (01 U5)
        return min(max(k, 0), self.n - 1)

    def __getitem__(self, idx: float) -> object:
        return self.v[self._slot(idx)]

    def __setitem__(self, idx: float, val: object) -> None:
        self.v[self._slot(idx)] = val


# ----------------------------------------------------------------------------- tables + evaluation


class Table:
    """An ordered list of records. An unassigned cell reads as 0 [ZT §3.2.2]."""

    def __init__(self, rows: Iterable[dict]):
        self.rows = [dict(r) for r in rows]

    @staticmethod
    def get(rec: dict, var: str) -> float:
        return rec.get(var, 0.0)

    # table functions: `cond` and `expr` receive (inner_record, outer_record) = (r, :r)
    def sum(self, expr, cond=None, outer=None) -> float:
        return sum(expr(r, outer) for r in self.rows if cond is None or cond(r, outer))

    def count(self, cond=None, outer=None) -> int:
        return sum(1 for r in self.rows if cond is None or cond(r, outer))

    def minimum(self, expr, cond=None, outer=None) -> float:
        vals = [expr(r, outer) for r in self.rows if cond is None or cond(r, outer)]
        return min(vals)  # empty selection: [UNSPECIFIED] (01 U4); raises here

    def find(self, expr, cond=None, outer=None) -> float:
        for r in self.rows:  # first match from the top [ZT §3.2.1]
            if cond is None or cond(r, outer):
                return expr(r, outer)
        raise LookupError("find: no match ([UNSPECIFIED], 01 U4)")


def run_program(table: Table, prog: Callable[[dict, Table], None]) -> None:
    """Record-by-record: ALL statements of `prog` for record 1, then record 2, … [ZT §3.2.2]."""
    for rec in table.rows:
        prog(rec, table)


# ----------------------------------------------------------------------------- manual examples


def test_numerics() -> None:
    # [ZT §9.1.11] rounding examples, verbatim
    assert zt_round(345.67, 20) == 340
    assert abs(zt_round(345.67, 0.1) - 345.7) < 1e-9
    assert zt_round(2.5, 1) == 3
    assert zt_round(-2.5, 1) == -3
    assert zt_rounddown(-3.6, 1) == -4
    assert zt_roundup(-3.6, 1) == -3
    assert round(2.5) == 2  # the trap: Python's built-in differs from z-Tree
    # [ZT §3.4.1] layout 0.2 displays 52.31 as 52.4
    assert abs(zt_round(52.31, 0.2) - 52.4) < 1e-9


def test_array_clamp() -> None:
    # [ZT §3.12.5]: array p[10,20,5]; p[30] = 3 sets p[20]; x = p[10] + p[20] is 4
    p = ZtArray(10, 20, 5)
    p[10], p[15], p[20] = 1, 5, 2
    p[30] = 3
    assert p[20] == 3 and p[10] + p[20] == 4


def test_for_loop_end_value() -> None:
    # [ZT §3.10.2]: Sum = 0; for (i, 3, 7) { Sum = Sum + i; }  → i == 7 afterwards (not 8)
    s, i = 0, None
    for i in range(3, 7 + 1):
        s += i
    assert s == 25 and i == 7


def test_scope_table() -> None:
    # [ZT §3.2.4]: A = (2,4,8), B = (5,12,7)
    t = Table([{"A": 2, "B": 5}, {"A": 4, "B": 12}, {"A": 8, "B": 7}])

    def prog(me: dict, tab: Table) -> None:
        me["C"] = tab.sum(lambda r, o: r["A"] * r["B"])            # C = sum(A * B)
        me["D"] = tab.sum(lambda r, o: o["A"] * r["B"], outer=me)  # D = sum(:A * B)
        me["E"] = tab.sum(lambda r, o: o["A"] * o["B"], outer=me)  # E = sum(:A * :B)

    run_program(t, prog)
    assert [r["C"] for r in t.rows] == [114, 114, 114]
    assert [r["D"] for r in t.rows] == [48, 96, 192]
    assert [r["E"] for r in t.rows] == [30, 144, 168]


def test_record_by_record_trap() -> None:
    # [ZT §3.2.2]: the flawed single program. Record 1 values to 6 and record 2 to 20; the manual
    # says TotalValue is 6 (+ undefined, "probably 0") for record 1 and the correct 26 for record 2.
    rows = [{"Endowment": 2, "ValuePerUnit": 3}, {"Endowment": 4, "ValuePerUnit": 5}]

    t = Table(rows)

    def flawed(me: dict, tab: Table) -> None:
        me["Value"] = me["Endowment"] * me["ValuePerUnit"]
        me["TotalValue"] = tab.sum(lambda r, o: Table.get(r, "Value"))

    run_program(t, flawed)
    assert [r["TotalValue"] for r in t.rows] == [6, 26]

    # The fix [ZT §3.2.2, Fig. 3.6]: split into two programs, giving column-by-column order.
    t2 = Table(rows)
    run_program(t2, lambda me, tab: me.__setitem__("Value", me["Endowment"] * me["ValuePerUnit"]))
    run_program(t2, lambda me, tab: me.__setitem__("TotalValue", tab.sum(lambda r, o: r["Value"])))
    assert [r["TotalValue"] for r in t2.rows] == [26, 26]


def test_guessing_game_trap() -> None:
    # [ZT §3.2.10]: BestDiff = minimum(same(Group), Diff) in the SAME program as Diff gives 0 for
    # every subject except the last one; a separate program gives the right minimum.
    guesses = [30, 50, 10, 70]
    same_group = lambda r, o: r["Group"] == o["Group"]

    def base_rows():
        return [{"Group": 1, "Guess": g} for g in guesses]

    def diff(me, tab):
        avg = sum(r["Guess"] for r in tab.rows) / len(tab.rows)
        me["Diff"] = abs(me["Guess"] - avg * 2 / 3)

    t = Table(base_rows())
    run_program(t, lambda me, tab: (diff(me, tab), me.__setitem__(
        "BestDiff", tab.minimum(lambda r, o: Table.get(r, "Diff"), same_group, outer=me))))
    assert [r["BestDiff"] for r in t.rows][:-1] == [0.0, 0.0, 0.0]
    assert t.rows[-1]["BestDiff"] > 0

    t2 = Table(base_rows())
    run_program(t2, diff)
    run_program(t2, lambda me, tab: me.__setitem__(
        "BestDiff", tab.minimum(lambda r, o: r["Diff"], same_group, outer=me)))
    best = min(r["Diff"] for r in t2.rows)
    assert all(r["BestDiff"] == best for r in t2.rows)


def test_find_first_from_top() -> None:
    # [ZT §3.2.1]: find(c == 12, d + e) returns d + e of the FIRST record from the top with c == 12
    t = Table([{"c": 1, "d": 0, "e": 0}, {"c": 12, "d": 1, "e": 2}, {"c": 12, "d": 10, "e": 20}])
    assert t.find(lambda r, o: r["d"] + r["e"], lambda r, o: r["c"] == 12) == 3


if __name__ == "__main__":
    if not __debug__:  # the tests are asserts; `python -O` would pass them vacuously
        sys.exit("zt_semantics: run without -O")
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"zt_semantics: {len(tests)}/{len(tests)} manual-documented behaviours reproduced")
