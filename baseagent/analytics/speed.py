"""Within-period speed: the gains a market has realized by the end of each turn of each period (EXPERIMENTAL).

A period's *level path* is E(t) = G(t) / M: the gains realized by the end of turn t, over the maximum possible gains
per period, M. Its end point is the period's efficiency. This module builds those paths from a run's event stream,
defines the file that carries them (`baseagent-turn-paths/v2`; v1 is still read), and checks a path against the run
it belongs to. It is pure: no file, network or simulation access. The methods that summarise the paths are set out in agenticStats'
`Projects/within-period-speed/` plan (D1, commit c0917f18); this module only records the paths.

The event stream is the cda v15 stream (docs/specs/cda-v15.spec.md): `pstart` opens period p (0-based), each `opp`
with `o == "trade"` is a trade at turn `t` (0-based within the period) between the buyer and seller its `tr` names,
and `pend` closes the period with `ticks`, the turns used, `trades`, the driver's count of the period's trades, and
`stop`, its cause (`turn_limit`, `quiet` or
`capacity`; a `capacity` stop can fall partway through a turn, spec §3). A trade's gains are the buyer's value minus
the seller's cost, whatever the price. Turn t (0-based) is reported as turn t + 1.

`baseagent-turn-paths/v2` (v1 is the same without `n_buyers`, `n_sellers`, `trades` and `stop`):

    {"schema": "baseagent-turn-paths/v2", "kind": "controls" | "t51", "turns": T,
     "source": {...}, "config_sha256": "<64 hex>", "made_by": {...},
     "runs": [{"key": "<run key>", "trace_sha": "<64 hex>", "max_gains": M, "n_buyers": nb, "n_sellers": ns,
               "periods": [{"gains": [G(1), ..., G(T)], "stop_turn": T_p, "stop": "<cause>",
                            "trades": [[turn, buyer, seller], ...]}, ...]}]}

v2's `trades` (1-based turns, cda trader ids: buyers 0..nb-1, sellers nb..nb+ns-1, in stream order) and `stop` are what
agenticStats' discrete-time hazard needs (each trader's trade turn, and whether the last turn was cut short), and its
exact gains (each trade's turn and, from the values and costs, its gains). Gains alone cannot recover them.

`key` is "<world>|<arm>|<Q>|g<grid>|<seed>" for controls (Q written as in the record: "None" or the cap) and the result
file's stem ("<cell>_<tier>_<seed>", as the T51 adapter names them) for T51. Gains are the cumulative totals by turn, so G is non-decreasing where
losses are impossible and G(t) = G(T_p) for t > T_p.
"""
from __future__ import annotations

import math
import re
from typing import Iterable, Optional

SCHEMA = "baseagent-turn-paths/v2"       # what is written
SCHEMA_V1 = "baseagent-turn-paths/v1"    # still read: gains and stop turns only
SCHEMAS = (SCHEMA_V1, SCHEMA)
KINDS = ("controls", "t51")
STOPS = ("turn_limit", "quiet", "capacity")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
TOLERANCE = 1e-9       # |final gains / M - the run's recorded period efficiency| allowed when attaching a path


class PathError(ValueError):
    """A turn-paths file, or one of its entries, that does not meet the format or does not match its run."""


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def paths_from_events(events: Iterable[dict], values: list, costs: list, turns: int) -> list:
    """Every period of a v15 event stream, as [{"gains": [G(1)..G(T)], "stop_turn": T_p, "stop": cause,
    "trades": [[turn, buyer, seller], ...]}] (the v2 period; turns 1-based).

    `values` are the buyers' values and `costs` the sellers' costs, in trader order: trader ids 0 to len(values) - 1
    are the buyers and the next len(costs) the sellers (cda's roles). `turns` is T, the turns allowed per period."""
    if not isinstance(turns, int) or isinstance(turns, bool) or turns < 1:
        raise PathError("turns must be a positive integer")
    worth = list(values) + list(costs)
    nb = len(values)
    periods, cur = [], None
    for e in events:
        k = e.get("k")
        if k == "pstart":
            if cur is not None:
                raise PathError("a period starts before the previous one ended")
            cur = {"p": e.get("p"), "by_turn": [0] * turns, "trades": [], "traded": set()}
        elif k == "opp" and e.get("o") == "trade":
            if cur is None:
                raise PathError("a trade outside a period")
            tr = e.get("tr") or {}
            b, s, t = tr.get("buyer"), tr.get("seller"), e.get("t")
            if not (isinstance(b, int) and 0 <= b < nb and isinstance(s, int) and nb <= s < len(worth)):
                raise PathError(f"a trade names traders {b!r} and {s!r}, not a buyer and a seller")
            if not (isinstance(t, int) and 0 <= t < turns):
                raise PathError(f"a trade at turn {t!r}, outside 0..{turns - 1}")
            if cur["trades"] and t + 1 < cur["trades"][-1][0]:
                raise PathError("trades out of turn order")
            if b in cur["traded"] or s in cur["traded"]:
                raise PathError(f"trader {b if b in cur['traded'] else s} trades twice in one period")
            cur["traded"].update((b, s))
            cur["by_turn"][t] += worth[b] - worth[s]
            cur["trades"].append([t + 1, b, s])
        elif k == "pend":
            if cur is None:
                raise PathError("a period ends that never started")
            used = e.get("ticks")
            if not (isinstance(used, int) and 1 <= used <= turns):
                raise PathError(f"a period used {used!r} turns, outside 1..{turns}")
            if any(tr[0] > used for tr in cur["trades"]):
                raise PathError("a trade after the period's last turn")
            n = e.get("trades")
            if not isinstance(n, int) or isinstance(n, bool) or n != len(cur["trades"]):
                raise PathError(f"a period ends with a trade count of {n!r}, but {len(cur['trades'])} trades were recorded")
            stop = e.get("stop")
            if stop not in STOPS:
                raise PathError(f"a period ends with stop {stop!r}, not one of {list(STOPS)}")
            total, cum = 0, []
            for g in cur["by_turn"]:
                total += g
                cum.append(total)
            periods.append({"gains": cum, "stop_turn": used, "stop": stop, "trades": cur["trades"]})
            cur = None
    if cur is not None:
        raise PathError("the stream ends inside a period")
    return periods


def validate(doc) -> dict:
    """`doc` if it is a well-formed `baseagent-turn-paths/v1` or `/v2` document; else PathError naming the first
    problem. For v2 it also checks each period's trades and stop cause (one trade per trader per period, turns within
    1..stop_turn, ids within the run's buyers and sellers). It cannot check the trades against the gains, which needs
    the values and costs; `trades_match_gains` does that."""
    if not isinstance(doc, dict) or doc.get("schema") not in SCHEMAS:
        raise PathError(f"not a baseagent-turn-paths document ({' or '.join(SCHEMAS)})")
    v2 = doc["schema"] == SCHEMA
    if doc.get("kind") not in KINDS:
        raise PathError(f"kind must be one of {list(KINDS)}")
    turns = doc.get("turns")
    if not isinstance(turns, int) or isinstance(turns, bool) or turns < 1:
        raise PathError("turns must be a positive integer")
    if not isinstance(doc.get("config_sha256"), str) or not HEX64.match(doc["config_sha256"]):
        raise PathError("config_sha256 must be 64 lowercase hex characters")
    runs = doc.get("runs")
    if not isinstance(runs, list) or not runs:
        raise PathError("runs must be a non-empty list")
    seen = set()
    for i, r in enumerate(runs):
        where = f"runs[{i}]"
        if not isinstance(r, dict) or not isinstance(r.get("key"), str) or not r["key"]:
            raise PathError(f"{where}: needs a key")
        if r["key"] in seen:
            raise PathError(f"{where}: key {r['key']!r} appears twice")
        seen.add(r["key"])
        if not isinstance(r.get("trace_sha"), str) or not HEX64.match(r["trace_sha"]):
            raise PathError(f"{where}: trace_sha must be 64 lowercase hex characters")
        if not _num(r.get("max_gains")) or r["max_gains"] <= 0:
            raise PathError(f"{where}: max_gains must be a positive number")
        if v2:
            nb, ns = r.get("n_buyers"), r.get("n_sellers")
            if not all(isinstance(x, int) and not isinstance(x, bool) and x >= 1 for x in (nb, ns)):
                raise PathError(f"{where}: n_buyers and n_sellers must be positive integers")
        ps = r.get("periods")
        if not isinstance(ps, list) or not ps:
            raise PathError(f"{where}: periods must be a non-empty list")
        for j, p in enumerate(ps):
            g, st = (p or {}).get("gains"), (p or {}).get("stop_turn")
            if not isinstance(g, list) or len(g) != turns or not all(_num(x) for x in g):
                raise PathError(f"{where}.periods[{j}]: gains must be {turns} numbers")
            if not isinstance(st, int) or isinstance(st, bool) or not 1 <= st <= turns:
                raise PathError(f"{where}.periods[{j}]: stop_turn must be an integer in 1..{turns}")
            if any(x != g[st - 1] for x in g[st:]):
                raise PathError(f"{where}.periods[{j}]: gains change after the stop turn")
            if v2:
                _check_trades(f"{where}.periods[{j}]", p, nb, ns, st)
    return doc


def _check_trades(where: str, p: dict, nb: int, ns: int, st: int) -> None:
    if p.get("stop") not in STOPS:
        raise PathError(f"{where}: stop must be one of {list(STOPS)}")
    trades = p.get("trades")
    if not isinstance(trades, list):
        raise PathError(f"{where}: trades must be a list")
    seen, last = set(), 0
    for tr in trades:
        if not (isinstance(tr, list) and len(tr) == 3 and all(isinstance(x, int) and not isinstance(x, bool) for x in tr)):
            raise PathError(f"{where}: each trade must be [turn, buyer, seller] integers")
        t, b, s = tr
        if not 1 <= t <= st or t < last:
            raise PathError(f"{where}: trade turns must be non-decreasing within 1..{st}")
        if not (0 <= b < nb and nb <= s < nb + ns):
            raise PathError(f"{where}: trade {tr} does not name a buyer and a seller of this run")
        if b in seen or s in seen:
            raise PathError(f"{where}: a trader trades twice in one period")
        seen.update((b, s))
        last = t


def trades_match_gains(period: dict, values: list, costs: list) -> bool:
    """Whether a *validated* v2 period's trades, valued at the buyers' values minus the sellers' costs, give its gains
    path, within TOLERANCE (another writer may sum float worths in another order)."""
    worth = list(values) + list(costs)
    by_turn = [0] * len(period["gains"])
    for t, b, s in period["trades"]:
        by_turn[t - 1] += worth[b] - worth[s]
    total, ok = 0, True
    for g, inc in zip(period["gains"], by_turn):
        total += inc
        ok = ok and abs(g - total) <= TOLERANCE * max(1.0, abs(total))
    return ok


def attach(entry: dict, *, trace_sha: Optional[str], effs: list, turns: int, stops: Optional[list] = None) -> dict:
    """The run record's `turn_paths` block for one validated entry, after checking it against its run: the same
    trace_sha, one path per recorded period, and each path's final gains / M equal to that period's recorded
    efficiency (within TOLERANCE). `effs` are the run's period efficiencies in order (None where not recorded, which
    then is not checked, but at least one must be). `stops`, when given, are the turns each period used, as the run
    records them; each path's stop_turn must equal its period's."""
    if trace_sha != entry["trace_sha"]:
        raise PathError(f"{entry['key']}: its trace_sha differs from the run's; the path is not this run's")
    ps = entry["periods"]
    if len(ps) != len(effs):
        raise PathError(f"{entry['key']}: {len(ps)} paths for {len(effs)} recorded periods")
    m = entry["max_gains"]
    checked = 0
    for j, (p, e) in enumerate(zip(ps, effs)):
        if e is None:
            continue
        if not _num(e) or abs(p["gains"][-1] / m - e) > TOLERANCE:
            raise PathError(f"{entry['key']}: period {j + 1}'s final gains / M is {p['gains'][-1] / m!r}, "
                            f"the run's recorded efficiency {e!r}")
        checked += 1
    if stops is not None:
        for j, (p, st) in enumerate(zip(ps, stops)):
            if st is not None and p["stop_turn"] != st:
                raise PathError(f"{entry['key']}: period {j + 1} stops at turn {p['stop_turn']}, the run records {st!r}")
    if not checked:
        raise PathError(f"{entry['key']}: the run records no period efficiency to check the paths against")
    return {"turns": turns, "max_gains": m, "gains": [list(p["gains"]) for p in ps],
            "stop_turn": [p["stop_turn"] for p in ps]}


def control_key(world, arm, q, grid, seed) -> str:
    """A control run's key in a turn-paths file (Q as the record writes it: None or the cap)."""
    return f"{world}|{arm}|{q}|g{grid}|{seed}"
