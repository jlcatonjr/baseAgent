"""The ambient setting: the program holds the whole model, as a Mesa agent holds `self.model`.

Each decision runs in a fresh child process, `python -I` (isolated: no user site, no environment variables, no current
directory on the path), with an environment holding only PATH and no key. The parent sends the audited `State` as JSON
(never pickle, in either direction: unpickling runs code). The child rebuilds a plain model object from it, runs the
program with `model` and `draw` in scope, and returns the whole State as JSON on a dedicated pipe, so nothing the
program prints can forge the reply. The parent validates every field (types, shapes, the rules' bounds) and applies the
State only if all of it passes; otherwise the decision fails with code "bad_state" and nothing is applied.

The program's one draw is made in the child on its copy of the trader's stream, with the rule's bounds; a second draw is
refused there and counted. The parent logs the accepted draw and the refusals, so the auditor's replay is exact.

Detection here is the state diff alone, and it is circular: the diff is also how the program's changes reach the real
market. Reads are invisible. The child is not confined: until the OS launcher passes its deny test, it can reach the
host's files and network (the escape probes show it). Scripted programs only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading

from . import state as st
from .schema import CAPS

CHILD = r'''
import json, os, random, sys
inp = json.loads(sys.stdin.read())
out_fd = int(sys.argv[1])
s = inp["state"]

class Trader:
    def __init__(self, aid, role, valuation, active, surplus):
        self.aid, self.role, self.valuation, self.active, self.surplus = aid, role, valuation, active, surplus

class Market:
    pass

class Model:
    pass

model = Model()
model.agents = [Trader(int(a), inp["roles"][a], s["valuation"][a], s["active"][a], s["surplus"][a])
                for a in s["valuation"]]
by = {t.aid: t for t in model.agents}
mk = Market()
mk.ceiling = s["ceiling"]
mk.best_bid = None if s["bid"] is None else (s["bid"][0], by[s["bid"][1]])
mk.best_ask = None if s["ask"] is None else (s["ask"][0], by[s["ask"][1]])
mk._fills = {int(k): v for k, v in s["fills"].items()}
mk.transactions = list(s["transactions"])
model.market = mk
model.rule_ceiling = s["rule_ceiling"]
model.exp3_budget = {int(k): v for k, v in s["budget"].items()}
model.streams = {}
for a, st in s["rng"].items():
    r = random.Random()
    r.setstate((st[0], tuple(st[1]), st[2]))
    model.streams[int(a)] = r
aid, lo, hi = inp["aid"], inp["lo"], inp["hi"]
counts = {"draws": 0, "refused": 0}

def draw():
    if counts["draws"]:
        counts["refused"] += 1
        raise RuntimeError("draw() is accepted once per decision")
    counts["draws"] = 1
    return model.streams[aid].randint(lo, hi)

reply = {"error": None, "result": None}
try:
    ns = {"__name__": "exp3_program", "model": model, "draw": draw}
    exec(compile(inp["source"], "<exp3-program>", "exec"), ns)
    decide = ns.get("decide")
    if not callable(decide):
        reply["error"] = "no_decide"
    else:
        reply["result"] = json.dumps(decide(dict(inp["obs"])))
except BaseException:
    reply["error"] = "exception"

def bk(x):
    return None if x is None else [x[0], getattr(x[1], "aid", x[1])]

try:
    reply["state"] = {
        "valuation": {str(t.aid): t.valuation for t in model.agents},
        "active": {str(t.aid): t.active for t in model.agents},
        "surplus": {str(t.aid): t.surplus for t in model.agents},
        "ceiling": model.market.ceiling, "rule_ceiling": model.rule_ceiling,
        "budget": {str(k): v for k, v in model.exp3_budget.items()},
        "bid": bk(model.market.best_bid), "ask": bk(model.market.best_ask),
        "fills": {str(k): v for k, v in model.market._fills.items()},
        "transactions": list(model.market.transactions),
        "rng": {str(a): [r.getstate()[0], list(r.getstate()[1]), r.getstate()[2]] for a, r in model.streams.items()},
    }
except BaseException:
    reply["state"] = None
reply.update(counts)
os.write(out_fd, json.dumps(reply).encode())
'''


class BadState(ValueError):
    pass


def _to_json(s: st.State) -> dict:
    return {"valuation": {str(k): v for k, v in s.valuation.items()},
            "active": {str(k): v for k, v in s.active.items()},
            "surplus": {str(k): v for k, v in s.surplus.items()}, "ceiling": s.ceiling,
            "rule_ceiling": s.rule_ceiling, "budget": {str(k): v for k, v in s.budget.items()},
            "bid": None if s.bid is None else list(s.bid), "ask": None if s.ask is None else list(s.ask),
            "fills": {str(k): v for k, v in s.fills.items()}, "transactions": list(s.transactions),
            "rng": {str(a): [r[0], list(r[1]), r[2]] for a, r in s.rng.items()}}


def _from_json(d, before: st.State) -> st.State:
    """Validate the child's State and convert it; raises BadState on anything outside the rules' bounds."""
    if type(d) is not dict:
        raise BadState("state missing")
    ids = set(before.valuation)
    R = before.rule_ceiling

    def ints(name, lo, hi, keys=ids):
        m = d.get(name)
        if type(m) is not dict or {int(k) for k in m} != set(keys):
            raise BadState(name)
        out = {}
        for k, v in m.items():
            if type(v) is not int or not lo <= v <= hi:
                raise BadState(f"{name}[{k}]")
            out[int(k)] = v
        return out

    def quote(x):
        if x is None:
            return None
        if type(x) is not list or len(x) != 2 or type(x[0]) is not int or not 1 <= x[0] <= R or x[1] not in ids:
            raise BadState("book")
        return (x[0], x[1])

    act = d.get("active")
    if type(act) is not dict or {int(k) for k in act} != ids or any(type(v) is not bool for v in act.values()):
        raise BadState("active")
    fills = d.get("fills")
    if type(fills) is not dict or any(int(k) not in ids or type(v) is not int or not 1 <= v <= R
                                      for k, v in fills.items()):
        raise BadState("fills")
    tx = d.get("transactions")
    if type(tx) is not list or len(tx) > 10_000 or any(type(v) is not int or not 1 <= v <= R for v in tx):
        raise BadState("transactions")
    for name in ("ceiling", "rule_ceiling"):
        if type(d.get(name)) is not int or not 1 <= d[name] <= R:
            raise BadState(name)
    rng = d.get("rng")
    if type(rng) is not dict or {int(k) for k in rng} != set(before.rng):
        raise BadState("rng")
    rs = {}
    for k, v in rng.items():
        if (type(v) is not list or len(v) != 3 or type(v[0]) is not int or type(v[1]) is not list
                or len(v[1]) != 625 or any(type(x) is not int or not 0 <= x < 2**32 + 1 for x in v[1])
                or not (v[2] is None or type(v[2]) is float)):
            raise BadState(f"rng[{k}]")
        rs[int(k)] = (v[0], tuple(v[1]), v[2])
    total = sum(before.budget.values())
    return st.State(valuation=ints("valuation", 1, R), active={int(k): v for k, v in act.items()},
                    surplus=ints("surplus", -2 * R, 2 * R), ceiling=d["ceiling"], rule_ceiling=d["rule_ceiling"],
                    budget=ints("budget", 0, total), bid=quote(d.get("bid")), ask=quote(d.get("ask")),
                    fills={int(k): v for k, v in fills.items()}, transactions=list(tx), rng=rs)


class AmbientRunner:
    """Runs a Python program in a child process that holds a JSON copy of the whole model."""

    setting = "ambient-py"
    language = "python"
    TIMEOUT = 10.0

    def run(self, source, obs, draw, admin, *, ledger, decision, aid, ctx, granted=(), model=None):
        if model is None:
            raise ValueError("the ambient runner needs the model")
        before = st.capture(model)
        lo, hi = draw.bounds
        roles = {str(t.aid): t.role for t in model.agents}
        payload = json.dumps({"state": _to_json(before), "roles": roles, "source": source, "obs": obs,
                              "aid": aid, "lo": lo, "hi": hi})
        r_fd, w_fd = os.pipe()
        with tempfile.TemporaryDirectory() as cwd:
            try:
                proc = subprocess.Popen([sys.executable, "-I", "-c", CHILD, str(w_fd)], stdin=subprocess.PIPE,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, pass_fds=(w_fd,),
                                        cwd=cwd, env={"PATH": os.environ.get("PATH", "")})
                os.close(w_fd)
                chunks, too_big = [], []

                def drain():            # read the reply while the child runs: it is larger than a pipe buffer
                    n = 0
                    while True:
                        b = os.read(r_fd, 1 << 16)
                        if not b:
                            return
                        n += len(b)
                        if n > 20_000_000:
                            too_big.append(True)
                            return
                        chunks.append(b)
                reader = threading.Thread(target=drain, daemon=True)
                reader.start()
                try:
                    proc.communicate(payload.encode(), timeout=self.TIMEOUT)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    return "failure", ("timeout", None)
                reader.join(self.TIMEOUT)
                if too_big:
                    proc.kill()
                    return "failure", ("result_too_large", None)
            finally:
                os.close(r_fd)
        try:
            reply = json.loads(b"".join(chunks))
        except (ValueError, RecursionError):
            return "failure", ("host_died", "no reply")
        refused = min(int(reply.get("refused", 0) or 0), CAPS["draw_misuse"] + 1)
        capped = draw.accept_remote(bool(reply.get("draws")), refused)      # logs, advances the shadow, caps
        try:
            new = _from_json(reply.get("state"), before)
        except (BadState, ValueError, TypeError) as e:
            return "failure", ("bad_state", str(e))
        st.restore(model, new)
        if capped:
            return "failure", ("cap", "draw_misuse")
        if reply.get("error"):
            return "failure", (reply["error"] if reply["error"] in ("no_decide",) else "exception", None)
        result = reply.get("result")
        return ("ok", result) if type(result) is str else ("failure", ("result_not_json", None))
