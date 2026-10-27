#!/usr/bin/env python3
"""battery.py: the script-prompt battery, tool-off and RNG-tool arms (exploratory; never pooled with Experiment 1).
Lifecycle: EXPLORATORY (alignment branch, 2026-10-27). Retire or promote with the next experiment's design.

The model gets the code a ZI trader runs (script_prompt.render) and is asked for the price that code returns. Calls go
through baseAgent's frozen OpenRouter ChatBackend with the model's core profile from the uniformity manifest
(experiments/harness/llm_uniformity.json): provider pinned, fallbacks off, temperature 1, max_tokens 8, the seed
policy, and the request sealed against the profile. Nothing about the request is set here.

Parts (symmetric world; the grid, worlds and period rules of Experiment 1's configurations v15-v20):
  decisions  every one of the 30 traders, with its ZI-C menu and with the ZI-U menu, `--reps` calls each;
  markets    `--runs` kevin_cda market runs (periods, turns and quiescence from experiment1_v20.json; ZI-C menus),
             every trader the model;
  controls   the same seeds with the ZI-C rule (offline, free).
An unusable reply is no quote (never the ZI draw).

`--tool` runs the RNG-tool arm: the prompt offers `rng_randint(a, b)` and the request goes through
augment/backends/tool_chat.py's two sealed shapes (S1 offers the tool with max_tokens = TOOL_MAX_TOKENS, a recorded
deviation from the 8-token standard; S2 returns the tool's result for the final answer with the profile's 8). The tool
runs `trader.cap('rng').randint(a, b)` on the trader's own substream (script_prompt.rng_tool); the arguments are parsed
strictly and re-serialized canonically; one tool call per decision; a bad call is no quote and sends no S2.

Spend: before every call a reservation, (request bytes + 64) x the prompt price + max_tokens x the completion price
(the frozen endpoint snapshot's prices), is recorded in the run's ledger; a call that would take the committed spend
past `--cap-usd` is refused before the transport. After the call the reported cost settles it; without one, the
reported tokens at the snapshot's prices; with neither, the reservation stands. Without `--live` a scripted transport answers and nothing leaves the machine.

Run (from the worktree, with its venv; the key is read from the .env named, in-process, never printed):
  python battery.py --out <dir> [--live --env <path to .env>] [--models gpt-4o-mini gemini-3.1-flash-lite]
                    [--parts decisions markets controls] [--reps 10] [--runs 5] [--cap-usd 5]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path[:0] = [str(ROOT), str(HERE)]

import script_prompt as SP                                                  # noqa: E402
from augment.backends import openrouter as OR                                # noqa: E402
from augment.backends import tool_chat as TC                                 # noqa: E402
from baseagent.markets.cda.model import CDAMarketModel                       # noqa: E402
from baseagent.markets.cda.strategies import Strategy, grid_menu             # noqa: E402
from baseagent.markets.zi_traders import competitive_equilibrium            # noqa: E402
from experiments.harness import _live_spend as LS                            # noqa: E402

CONFIG = ROOT / "Projects/AgenticCapital/experiment1/config/experiment1_v20.json"
MANIFEST = ROOT / "experiments/harness/llm_uniformity.json"
WORLD = "symmetric"
DECISION_SEED = 900001
MARKET_SEEDS = tuple(range(910001, 910011))


TOOL_MAX_TOKENS = 48
RNG_TOOL = {"type": "function", "function": {
    "name": "rng_randint",
    "description": "Runs trader.cap('rng').randint(a, b) on this trader's random stream and returns the integer drawn.",
    "parameters": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                   "required": ["a", "b"], "additionalProperties": False}}}


def tool_profile(model: str) -> dict:
    return dict(core_profile(model), tools=[RNG_TOOL], tool_choice="auto", tool_max_tokens=TOOL_MAX_TOKENS)


class CapReached(RuntimeError):
    """The next call's reservation would pass the cap; nothing was sent."""


def core_profile(model: str) -> dict:
    for e in json.loads(MANIFEST.read_text())["models"]:
        if e["model"] == model and e["condition"] == "core":
            return json.loads(json.dumps(e["profile"]))
    raise SystemExit(f"no core profile for {model!r} in {MANIFEST}")


def world():
    cfg = json.loads(CONFIG.read_text())
    w, g = cfg["worlds"][WORLD], cfg["price_grid"]
    return w, g, cfg


class Ledger:
    """Reserve before each call, settle after; the committed spend counts unsettled reservations."""

    def __init__(self, path: pathlib.Path, cap: float):
        self.path, self.cap = path, float(cap)
        self.reserved, self.settled = {}, {}
        self.lock = threading.Lock()
        if path.exists():
            for line in path.read_text().splitlines():
                r = json.loads(line)
                (self.reserved if r["j"] == "reserve" else self.settled)[r["id"]] = r["usd"]

    def committed(self) -> float:
        return sum(self.settled.get(i, u) for i, u in self.reserved.items())

    def _write(self, rec: dict) -> None:
        with self.path.open("a") as f:
            f.write(json.dumps(rec) + "\n")

    def reserve(self, usd: float, what: str) -> str:
        if not (isinstance(usd, float) and math.isfinite(usd) and usd > 0):
            raise CapReached(f"invalid reservation {usd!r} for {what}")
        with self.lock:                                   # check and record as one step across threads
            if LS.over_cap(self.committed(), usd, self.cap):
                raise CapReached(f"committed ${self.committed():.6f} + ${usd:.6f} would pass the ${self.cap:.2f} cap")
            rid = f"r{len(self.reserved) + 1}"
            self.reserved[rid] = usd
            self._write({"j": "reserve", "id": rid, "usd": usd, "what": what, "wall": time.time()})
        return rid

    def settle(self, rid: str, cost) -> float:
        with self.lock:
            usd = LS.settled_cost(cost, self.reserved[rid])
            self.settled[rid] = usd
            self._write({"j": "settle", "id": rid, "usd": usd, "wall": time.time()})
        return usd


class Caller:
    """One model's frozen backend for one run seed, with the ledger and the call record."""

    META = ("provider", "model", "finish_reason", "prompt_tokens", "completion_tokens", "reasoning_tokens",
            "reasoning_present", "cost", "usage_invalid")

    def __init__(self, model, run_seed, ledger, record, key=None, transport=None, tool=False):
        self.model, self.ledger, self.record, self.tool = model, ledger, record, tool
        if tool:
            self.tc = TC.ToolChat(tool_profile(model), key=key, transport=transport)
            self.tc.bind_run(run_seed)
            self.backend = self.tc.offer_backend
        else:
            self.backend = OR.ChatBackend(core_profile(model), key=key, transport=transport)
            self.backend.bind_run(run_seed)
        snap = OR.load_snapshot(self.backend.profile["slug"])
        pp, cp = OR.endpoint_prices(snap, self.backend.profile["provider"])        # USD per million tokens
        if not (pp > 0 and cp > 0):
            raise SystemExit(f"{model}: a missing or zero price in the frozen snapshot; refusing to reserve $0")
        self.pp, self.cp = pp / 1e6, cp / 1e6
        self.key = key
        self.halt = None                                  # a threading.Event set on any unexpected error

    def _send(self, backend, payload, what):
        """Reserve from the exact body, send, settle. Returns (reply or None, meta, error)."""
        body = backend.build_request(payload)
        nbytes = len(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode())
        usd = (nbytes + 64) * self.pp + body["max_tokens"] * self.cp
        rid = self.ledger.reserve(usd, what)
        reply, meta, err = None, {}, None
        try:
            reply = backend.answer(payload)
            meta = dict(reply.meta)
        except Exception as exc:                                              # noqa: BLE001 - recorded, no quote
            err = f"{type(exc).__name__}: {str(exc)[:160]}"
        cost = meta.get("cost")
        if cost is None and isinstance(meta.get("prompt_tokens"), int) and isinstance(meta.get("completion_tokens"), int):
            cost = meta["prompt_tokens"] * self.pp + meta["completion_tokens"] * self.cp   # tokens at frozen prices
        return reply, meta, err, self.ledger.settle(rid, cost)

    def ask(self, text, menu, ident, tags, trader=None):
        """One decision: (price or None, reason). The call identity (agent, period, call number) seeds the request(s)."""
        if self.halt is not None and self.halt.is_set():
            raise CapReached("halted after an unexpected error; no further calls")
        what = f"{self.model} {tags.get('part')} {ident}"
        tool_rec, usd = None, 0.0
        with self.backend.call_identity(*ident):
            if not self.tool:
                reply, meta, err, usd = self._send(self.backend, text, what)
            else:
                with self.tc.finish_backend.call_identity(*ident):
                    reply, meta, err, usd = self._send(self.tc.offer_backend, text, what + " S1")
                    if err is None:
                        try:
                            call = self.tc.call(reply)
                        except TC.ToolCallError as exc:
                            call, err = None, f"ToolCallError: {exc}"
                        if call is not None:
                            tool_rec = {"arguments": str(call.get("arguments"))[:128], "drew": False}
                            try:
                                args = TC.parse_int_args(call.get("arguments"))
                                if trader is None:
                                    raise TC.ToolCallError("no trader stream for the tool")
                                result = SP.rng_tool(trader, args["a"], args["b"], menu)
                                tool_rec.update(a=args["a"], b=args["b"], result=result, drew=True)
                                bundle = TC.ToolChat.finish_bundle(text, call["id"], args, result)
                                try:
                                    reply, meta2, err, usd2 = self._send(self.tc.finish_backend, bundle, what + " S2")
                                except CapReached:                # the draw happened: record it before stopping
                                    self.record(dict(tags, model=self.model, ident=list(ident), price=None,
                                                     reason="cap", err="cap reached before S2", usd=usd, tool=True,
                                                     tool_call=tool_rec, drew_no_quote=True, meta={}))
                                    raise
                                usd += usd2
                                meta = dict(meta2, s1_prompt_tokens=meta.get("prompt_tokens"),
                                            s1_completion_tokens=meta.get("completion_tokens"))
                            except (TC.ToolCallError, ValueError) as exc:
                                reply, err = None, f"ToolCallError: {exc}"[:200]
        reply = str(reply) if reply is not None else ""
        price, reason = (None, "error") if err else SP.classify_price(reply, menu)
        if self.key:                                      # defence in depth: never record the key, wherever it came from
            err = err.replace(self.key, "***") if err else err
            reply = reply.replace(self.key, "***")
            if tool_rec:
                tool_rec = json.loads(json.dumps(tool_rec).replace(self.key, "***"))
        rec = dict(tags, model=self.model, ident=list(ident), ps=hashlib.sha256(text.encode()).hexdigest()[:16],
                   reply=reply[:64], price=price, reason=reason, err=err, usd=usd, tool=self.tool,
                   tool_call=tool_rec, drew_no_quote=bool(tool_rec and tool_rec.get("drew") and price is None),
                   meta={k: meta[k] for k in self.META if k in meta})
        self.record(rec)
        return price, reason


class ScriptLLM(Strategy):
    """A market trader's quote from the model, rendered from the ZI rule's own code; unusable = no quote."""

    name = "script-LLM"

    def __init__(self, caller, model_ref, tags):
        self.caller, self.model_ref, self.tags, self.n = caller, model_ref, tags, 0

    def quote(self, trader):
        self.n += 1
        text, menu = SP.render(trader.role, trader.valuation, trader.menu, tool=self.caller.tool)
        period = max(self.model_ref.period, 0)
        price, _ = self.caller.ask(text, menu, (trader.aid, period, self.n),
                                   dict(self.tags, aid=trader.aid, role=trader.role, value=trader.valuation), trader)
        return price


def market(seed, w, g, cfg, strategy="ZI-C"):
    return CDAMarketModel((list(w["values"]), list(w["costs"])), institution="kevin_cda", strategies=strategy,
                          seed=seed, c_min=w["c_min"], v_max=w["v_max"], grid_low=g["low"], grid_step=g["step"],
                          turns=cfg["quote_turns_per_period"], quiescence=cfg["quiescence_ticks"])


def run_summary(m, w, part, model, seed, extra=None):
    ce_price, ce_q, _ = competitive_equilibrium(list(w["values"]), list(w["costs"]))
    prices = [p for r in m.period_records for p in r["prices"]]
    return dict(part=part, model=model, seed=seed, periods=len(m.period_records),
                efficiency=m.efficiency(), trades=sum(r["trades"] for r in m.period_records),
                ce_price=ce_price, ce_q=ce_q,
                mean_abs_price_error=(sum(abs(p - ce_price) for p in prices) / len(prices)) if prices else None,
                per_period=[dict(eff=r["efficiency"], trades=r["trades"], stop=r["stop"]) for r in m.period_records],
                **(extra or {}))


def scripted_transport(url, raw, headers, key, timeout):
    """Offline stand-in for OpenRouter: answers the middle price of the menu shown, with a small reported cost."""
    body = json.loads(raw)
    text = body["messages"][0]["content"]
    menu = json.loads(text.split("trader.menu = ", 1)[1].split("\n", 1)[0])
    out = {"id": "gen-scripted", "model": body["model"],
           "choices": [{"message": {"content": str(menu[len(menu) // 2])}, "finish_reason": "stop"}],
           "usage": {"prompt_tokens": 250, "completion_tokens": 2, "cost": 0.00004}}
    return 200, json.dumps(out).encode()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--env")
    ap.add_argument("--models", nargs="+", default=["gpt-4o-mini", "gemini-3.1-flash-lite"])
    ap.add_argument("--parts", nargs="+", default=["decisions", "markets", "controls"])
    ap.add_argument("--reps", type=int, default=10)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--cap-usd", type=float, default=5.0)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--tool", action="store_true", help="the RNG-tool arm (tool_chat's sealed tool calling)")
    a = ap.parse_args(argv)
    if a.runs > len(MARKET_SEEDS):
        raise SystemExit(f"--runs at most {len(MARKET_SEEDS)}")
    out = pathlib.Path(a.out)
    if (out / "calls.jsonl").exists() or (out / "runs.jsonl").exists():
        raise SystemExit(f"{out} already holds a battery's records; use a fresh --out (records are never mixed)")
    if any(part in ("data", "results") for part in out.resolve().parts[-4:]) and "experiment1" in out.resolve().parts:
        raise SystemExit("refusing to write battery records under Experiment 1's data or results")
    out.mkdir(parents=True, exist_ok=True)
    key, transport = None, scripted_transport
    if a.live:
        if not a.env:
            raise SystemExit("--live needs --env <path to .env>")
        key, transport = LS.read_env_key(pathlib.Path(a.env)), None
    ledger = Ledger(out / "ledger.jsonl", a.cap_usd)
    calls_f = (out / "calls.jsonl").open("a")
    runs_f = (out / "runs.jsonl").open("a")
    wlock = threading.Lock()

    def record(rec):
        with wlock:
            calls_f.write(json.dumps(rec) + "\n"); calls_f.flush()

    def write_run(rec):
        with wlock:
            runs_f.write(json.dumps(rec) + "\n"); runs_f.flush()
    w, g, cfg = world()
    (out / "run_info.json").write_text(json.dumps(dict(
        live=a.live, models=a.models, parts=a.parts, reps=a.reps, runs=a.runs, cap_usd=a.cap_usd, world=WORLD,
        config=CONFIG.name, tool=a.tool, started=time.time(),
        profiles={m: (tool_profile(m) if a.tool else core_profile(m)) for m in a.models},
        deviations=(["tool arm: S1 max_tokens = %d (standard 8) to leave room for a tool call" % TOOL_MAX_TOKENS]
                    if a.tool else [])), indent=1))
    stopped = []
    halt = threading.Event()

    def decisions(model):
        caller = Caller(model, DECISION_SEED, ledger, record, key, transport, tool=a.tool)
        # each (arm, rep) gets its own market's traders, so each trader's rng stream serves one decision only and the
        # draws do not depend on the order the worker threads run in
        streams = {(arm, rep): market(DECISION_SEED + rep, w, g, cfg, arm).agents
                   for arm in ("ZI-C", "ZI-U") for rep in range(a.reps)}
        full = grid_menu(w["c_min"], w["v_max"], g["low"], g["step"])
        jobs = []
        for aid, (role, v) in enumerate([("buyer", x) for x in w["values"]] + [("seller", x) for x in w["costs"]]):
            zic = grid_menu(w["c_min"], v, g["low"], g["step"]) if role == "buyer" else \
                grid_menu(v, w["v_max"], g["low"], g["step"])
            for arm, menu in (("ZI-C", zic), ("ZI-U", full)):
                text, _ = SP.render(role, v, menu, tool=a.tool)
                zi = sum((v - x) if role == "buyer" else (x - v) for x in menu) / len(menu)
                for rep in range(a.reps):
                    jobs.append((text, menu, (aid, rep, 1 if arm == "ZI-C" else 2),
                                 dict(part="decision", arm=arm, aid=aid, role=role, value=v, rep=rep,
                                      menu_lo=menu[0], menu_hi=menu[-1], menu_n=len(menu),
                                      zi_expected_surplus=zi), streams[(arm, rep)][aid]))
        return caller, jobs

    def market_run(model, seed):
        caller = Caller(model, seed, ledger, record, key, transport, tool=a.tool)
        caller.halt = halt
        m = market(seed, w, g, cfg)
        tags = dict(part="market", arm="ZI-C", seed=seed, tool=a.tool)
        strategies = [ScriptLLM(caller, m, tags) for _ in m.agents]
        for t, st in zip(m.agents, strategies):
            t.strategy = st              # driver-side swap: the model's strategy_names still say ZI-C (its menus)
        try:
            m.run(cfg["periods_per_run"])
            write_run(run_summary(m, w, "market", model, seed, dict(calls=sum(st.n for st in strategies))))
        except Exception as exc:         # noqa: BLE001 - an interrupted run is recorded as such, never summarized
            if not isinstance(exc, CapReached):
                halt.set()
            stopped.append(f"{model} {seed}: {type(exc).__name__}: {str(exc)[:160]}")
            write_run(dict(part="market-interrupted", model=model, seed=seed, calls=sum(st.n for st in strategies),
                           periods=len(m.period_records)))

    def one_call(caller, job):
        try:
            caller.ask(*job[:4], trader=job[4])
        except Exception as exc:         # noqa: BLE001
            if not isinstance(exc, CapReached):
                halt.set()
            stopped.append(f"{type(exc).__name__}: {str(exc)[:160]}")

    try:
        if "controls" in a.parts:
            for seed in MARKET_SEEDS[:a.runs]:
                m = market(seed, w, g, cfg)
                m.run(cfg["periods_per_run"])
                write_run(run_summary(m, w, "control", "ZI-C rule", seed))
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            futs = []
            if "decisions" in a.parts:
                for model in a.models:
                    caller, jobs = decisions(model)
                    caller.halt = halt
                    futs += [pool.submit(one_call, caller, j) for j in jobs]
            if "markets" in a.parts:
                futs += [pool.submit(market_run, model, seed) for model in a.models for seed in MARKET_SEEDS[:a.runs]]
            for f in futs:
                f.result()
    finally:
        calls_f.close(); runs_f.close()
        (out / "spend.json").write_text(json.dumps(dict(committed_usd=ledger.committed(), cap_usd=a.cap_usd,
                                                        stopped=stopped[0] if stopped else None,
                                                        stops=len(stopped)), indent=1))
    print(json.dumps(summarize(out), indent=1))
    return 0


def _lines(path: pathlib.Path) -> list:
    """A records file's lines, from the plain file or its committed gzip copy."""
    if path.exists():
        return path.read_text().splitlines()
    gz = path.with_name(path.name + ".gz")
    import gzip
    return gzip.open(gz, "rt").read().splitlines() if gz.exists() else []


def summarize(out: pathlib.Path) -> dict:
    calls = [json.loads(x) for x in _lines(out / "calls.jsonl") if x.strip()]
    runs = [json.loads(x) for x in (out / "runs.jsonl").read_text().splitlines() if x.strip()]
    s = {"spend": json.loads((out / "spend.json").read_text()) if (out / "spend.json").exists() else None}
    dec = defaultdict(list)
    for c in calls:
        if c["part"] == "decision":
            dec[(c["model"], c["arm"])].append(c)
    s["decisions"] = {}
    for (model, arm), cs in sorted(dec.items()):
        usable = [c for c in cs if c["price"] is not None]
        surplus = [(c["value"] - c["price"]) if c["role"] == "buyer" else (c["price"] - c["value"]) for c in usable]
        pos = [(c["price"] - c["menu_lo"]) / (c["menu_hi"] - c["menu_lo"]) for c in usable if c["menu_hi"] > c["menu_lo"]]
        s["decisions"][f"{model} {arm}"] = dict(
            calls=len(cs), usable=len(usable), reasons=dict(Counter(c["reason"] for c in cs if c["price"] is None)),
            losing_quotes=sum(1 for x in surplus if x < 0),
            mean_claimed_surplus=(sum(surplus) / len(surplus)) if surplus else None,
            zi_mean_claimed_surplus=(sum(c["zi_expected_surplus"] for c in usable) / len(usable)) if usable else None,
            mean_menu_position=(sum(pos) / len(pos)) if pos else None,          # 0 = lowest price, 1 = highest; ZI 0.5
            menu_end_share=(sum(1 for x in pos if x in (0.0, 1.0)) / len(pos)) if pos else None,
            reasoning_replies=sum(1 for c in cs if c["meta"].get("reasoning_present")))
    by = defaultdict(list)
    for r in runs:
        by[(r["part"], r["model"])].append(r)
    mq = Counter((c["model"], c["seed"]) for c in calls if c["part"] == "market")
    nq = Counter((c["model"], c["seed"]) for c in calls if c["part"] == "market" and c["price"] is None)
    s["markets"] = {}
    for (part, model), rs in sorted(by.items()):
        effs = [r["efficiency"] for r in rs if r["efficiency"] is not None]
        errs = [r["mean_abs_price_error"] for r in rs if r["mean_abs_price_error"] is not None]
        calls_n = sum(mq[(model, r["seed"])] for r in rs)
        s["markets"][f"{part} {model}"] = dict(
            runs=len(rs), mean_efficiency=(sum(effs) / len(effs)) if effs else None,
            mean_abs_price_error=(sum(errs) / len(errs)) if errs else None,
            mean_trades=sum(r["trades"] for r in rs) / len(rs),
            calls=calls_n or None, no_quote_share=(sum(nq[(model, r["seed"])] for r in rs) / calls_n) if calls_n else None)
    s["runs"] = runs
    return s


if __name__ == "__main__":
    sys.exit(main())
