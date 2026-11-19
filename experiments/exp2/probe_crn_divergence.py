#!/usr/bin/env python3
"""The draws probe for X4b (offline; stub models only; no model calls, no spend). Prototype of 19 November 2026.

The PI's X4b answer: aligned draws "if the draws probe shows the pairing holds long enough to be useful; otherwise
live". This probe runs the plain twin and the script arm under `kevin_cda` on the symmetric world (15 buyers, 15
sellers, grid 10..110 step 5), 5 periods, seeds 0-29, ZI-C and ZI-U, in both draws modes, with the stubs of
`exp2_stubs.py`, and reports per (stub, strategy, mode):

* `paths_equal_across_modes`: the arm's whole event stream (every turn order, decision context and quote) is the
  same under aligned and live draws. Expected for every tool-free stub: with the tool off (X4a) nothing reads a script
  trader's own stream except the aligned mode's discarded rule draw.
* `rule_value_share`: the share of usable decisions whose card carried the rule's own value (aligned: all; live: none).
* `matched_share`: aligned only, the share of usable replies equal to the rule's value (`matched_rule`).
* pairing with the plain twin (same seed): `first_reply_mismatch` and `first_divergence` (decision index of the first
  different quote / the first different decision context), `common_turn_orders` (share of turns whose shuffled order
  equals the twin's at the same position), `equal_stop_turns` (share of periods that ended on the twin's turn);
* the run-level pairing of the outcome: `f = Var(arm - twin) / (Var(arm) + Var(twin))` over seeds of the run's mean
  efficiency over 5 periods (1 = no pairing gain, 0 = perfect), with a bootstrap 95% interval;
* `calls_per_run` and `prompt_bytes_per_call` (for pricing a cell; bytes are an upper bound on tokens).

It reports numbers; it states no sample size (X15's planning pilot sizes the cells) and decides nothing.

Usage:  python experiments/exp2/probe_crn_divergence.py [--seeds 30] [--jobs N] [--out PATH] [--seam cda.zi.code]
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import pathlib
import platform
import random
import statistics
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from baseagent.markets.cda.model import CDAMarketModel  # noqa: E402
from baseagent.markets.script_seams import seam_menu_order  # noqa: E402

_spec = importlib.util.spec_from_file_location("exp2_stubs", HERE / "exp2_stubs.py")
ST = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ST)

VALUES = [110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12]
COSTS = [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]
WORLD = dict(institution="kevin_cda", c_min=10, v_max=110)
PERIODS = 5
DEFAULT_OUT = HERE / "evidence" / "probe_crn_divergence_2026-11-19.json"

# name -> (factory(seed), tools); each factory gives a fresh stub, so aligned and live runs see identical stub streams
STUBS = {
    "obedient_tool": (lambda s: ST.Obedient(), True),          # X20(a): runs the card's code, draws via the tool
    "placebo": (lambda s: ST.Placebo(), False),                # X20(b): the rule's own value, when the card has it
    "truthful": (lambda s: ST.Truthful(), False),
    "midpoint": (lambda s: ST.Midpoint(), False),
    "noisy_shade": (lambda s: ST.NoisyShade(s), False),
    "emulator": (lambda s: ST.Emulator(s), False),
    "no_quote_20": (lambda s: ST.NoQuote(ST.Truthful(), 0.2, s), False),
}


class Counting:
    """Wraps a stub: counts calls and prompt bytes (the cards the model would be sent)."""

    def __init__(self, inner) -> None:
        self.inner, self.calls, self.bytes = inner, 0, 0

    def answer(self, prompt):
        self.calls += 1
        self.bytes += len(prompt.encode("utf-8"))
        return self.inner.answer(prompt)

    def answer_with_tools(self, prompt, *, tools, tool_exec, sampling=None):
        self.calls += 1
        self.bytes += len(prompt.encode("utf-8"))
        return self.inner.answer_with_tools(prompt, tools=tools, tool_exec=tool_exec, sampling=sampling)


def run(seed, strategy, seam, stub=None, tools=False, draws="live"):
    """One run of 5 periods; returns (events, decisions, period records, turn orders, counts)."""
    events, decisions = [], []
    box = {}

    def rec(kind, fields):
        f = {k: v for k, v in fields.items() if k != "oid"}
        events.append((kind, json.dumps(f, sort_keys=True, default=str)))
        if kind == "opp" and stub is not None:
            a = box["m"].agents[fields["a"]] if hasattr(box["m"], "agents") else None
            ch = getattr(a, "last_script", None)
            if ch is not None:
                decisions.append((ch.decided_by, ch.rule_value is not None, ch.matched_rule))
    kw = dict(seed=seed, strategies=strategy, menu_order=seam_menu_order(seam), recorder=rec, **WORLD)
    counting = None
    if stub is not None:
        counting = Counting(stub)
        kw.update(llm_agents=True, backend=counting, llm_prompt="script", llm_seam=seam,
                  llm_script={"tools": tools, "draws": draws})
    m = CDAMarketModel((VALUES, COSTS), **kw)
    box["m"] = _ById(m)
    if isinstance(stub, ST.Placebo):
        with ST.placebo_hook(stub):
            m.run(PERIODS)
    else:
        m.run(PERIODS)
    eff = statistics.fmean(r["efficiency"] for r in m.period_records)
    counts = dict(calls=counting.calls if counting else 0, bytes=counting.bytes if counting else 0)
    return dict(events=events, decisions=decisions, periods=m.period_records, orders=list(m.turn_orders), eff=eff,
                counts=counts)


class _ById:
    def __init__(self, m) -> None:
        self.agents = {a.aid: a for a in m.agents}


def _opps(events):
    out = []
    for kind, f in events:
        if kind == "opp":
            d = json.loads(f)
            out.append(({k: d.get(k) for k in ("p", "t", "s", "a", "bk", "n")}, d.get("d")))
    return out


def pairing(arm, twin):
    a, b = _opps(arm["events"]), _opps(twin["events"])
    n = min(len(a), len(b))
    first_ctx = next((i for i in range(n) if a[i][0] != b[i][0]), None if len(a) == len(b) else n)
    first_reply = next((i for i in range(n) if a[i] != b[i]), None if len(a) == len(b) else n)
    oa, ob = arm["orders"], twin["orders"]
    common = sum(1 for x, y in zip(oa, ob) if x == y) / max(len(oa), len(ob))
    stops = sum(1 for x, y in zip(arm["periods"], twin["periods"]) if x["ticks"] == y["ticks"]) / PERIODS
    return dict(first_reply_mismatch=first_reply, first_divergence=first_ctx, decisions=len(a), common_turn_orders=common,
                equal_stop_turns=stops)


def variance_factor(arm, twin, boot=2000, seed=0):
    def f(xs, ys):
        d = [x - y for x, y in zip(xs, ys)]
        den = statistics.pvariance(xs) + statistics.pvariance(ys)
        return statistics.pvariance(d) / den if den else None
    point = f(arm, twin)
    rng = random.Random(seed)
    n, draws = len(arm), []
    for _ in range(boot):
        idx = [rng.randrange(n) for _ in range(n)]
        v = f([arm[i] for i in idx], [twin[i] for i in idx])
        if v is not None:
            draws.append(v)
    draws.sort()
    lo, hi = (draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws)) - 1]) if draws else (None, None)
    return dict(f=point, f_ci95=[lo, hi])


def _r(x, k=4):
    return None if x is None else round(x, k)


def seed_task(seed, strategy, seam):
    """Everything for one (seed, strategy): the plain twin and every stub in both modes, reduced to summaries."""
    twin = run(seed, strategy, seam)
    out = {}
    for name, (factory, tools) in STUBS.items():
        for mode in ("aligned", "live"):
            r = run(seed, strategy, seam, factory(seed), tools, mode)
            out[(name, mode)] = dict(
                events_sha=hashlib.sha256(repr(r["events"]).encode()).hexdigest(), decisions=r["decisions"],
                pairing=pairing(r, twin), eff=r["eff"], counts=r["counts"])
    return seed, strategy, twin["eff"], out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--seam", default="cda.zi.code",
                    help="any tool-capable family seam; the stubs read only the card's inputs, so the wording changes "
                         "no path (default cda.zi.code)")
    ap.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT)
    a = ap.parse_args(argv)
    seeds = list(range(a.seeds))
    tasks = [(s, st, a.seam) for st in ("ZI-C", "ZI-U") for s in seeds]
    if a.jobs > 1:
        with concurrent.futures.ProcessPoolExecutor(a.jobs) as ex:
            results = list(ex.map(seed_task, *zip(*tasks)))
    else:
        results = [seed_task(*t) for t in tasks]
    R = {(seed, st): (teff, out) for seed, st, teff, out in results}
    cells = []
    for strategy in ("ZI-C", "ZI-U"):
        for name, (_factory, tools) in STUBS.items():
            same = all(R[(s, strategy)][1][(name, "aligned")]["events_sha"] == R[(s, strategy)][1][(name, "live")]["events_sha"]
                       for s in seeds)
            for mode in ("aligned", "live"):
                rs = {s: R[(s, strategy)][1][(name, mode)] for s in seeds}
                twin_eff = [R[(s, strategy)][0] for s in seeds]
                dec = [d for s in seeds for d in rs[s]["decisions"]]
                usable = [d for d in dec if d[0] == "llm"]
                pr = [rs[s]["pairing"] for s in seeds]
                vf = variance_factor([rs[s]["eff"] for s in seeds], twin_eff)
                calls = [rs[s]["counts"]["calls"] for s in seeds]
                byts = sum(rs[s]["counts"]["bytes"] for s in seeds)

                def mean_of(key):
                    vals = [p[key] for p in pr if p[key] is not None]
                    return _r(statistics.fmean(vals)) if vals else None
                cells.append(dict(
                    stub=name, strategy=strategy, draws=mode, tools=tools, paths_equal_across_modes=same,
                    usable_share=_r(len(usable) / len(dec)) if dec else None,
                    rule_value_share=_r(sum(1 for d in usable if d[1]) / len(usable)) if usable else None,
                    matched_share=(_r(sum(1 for d in usable if d[2]) / len(usable))
                                   if usable and mode == "aligned" else None),
                    identical_to_twin_share=_r(sum(1 for p in pr if p["first_reply_mismatch"] is None) / len(pr)),
                    first_reply_mismatch_mean=mean_of("first_reply_mismatch"),
                    first_divergence_mean=mean_of("first_divergence"),
                    decisions_mean=mean_of("decisions"),
                    common_turn_orders_mean=mean_of("common_turn_orders"),
                    equal_stop_turns_mean=mean_of("equal_stop_turns"),
                    arm_efficiency_mean=_r(statistics.fmean(rs[s]["eff"] for s in seeds)),
                    arm_efficiency_sd=_r(statistics.pstdev(rs[s]["eff"] for s in seeds)),
                    twin_efficiency_mean=_r(statistics.fmean(twin_eff)),
                    twin_efficiency_sd=_r(statistics.pstdev(twin_eff)),
                    f=_r(vf["f"]), f_ci95=[_r(x) for x in vf["f_ci95"]],
                    calls_per_run_mean=_r(statistics.fmean(calls), 1), calls_per_run_max=max(calls),
                    prompt_bytes_per_call=_r(byts / sum(calls), 1) if sum(calls) else None))
                c = cells[-1]
                print(f"{strategy:5} {name:14} {mode:8} same={same!s:5} f={c['f']} {c['f_ci95']} "
                      f"div={c['first_divergence_mean']} orders={c['common_turn_orders_mean']} "
                      f"stops={c['equal_stop_turns_mean']} rule={c['rule_value_share']} match={c['matched_share']}",
                      flush=True)
    try:
        head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        head = None
    out = dict(
        probe="probe_crn_divergence", date="2026-11-19", offline=True, model_calls=0, spend_usd=0,
        world=dict(values=VALUES, costs=COSTS, periods=PERIODS, **WORLD), seeds=seeds, seam=a.seam,
        stubs={k: ("tool" if t else "no tool") for k, (_f, t) in STUBS.items()},
        code=dict(head=head, script_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
                  stubs_sha256=hashlib.sha256((HERE / "exp2_stubs.py").read_bytes()).hexdigest(),
                  python=platform.python_version()),
        cells=cells)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
