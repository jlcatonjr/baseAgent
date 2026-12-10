"""Source of the curated graph specs in specs/ (python3 figures/dags/specs_source.py). Edit here, not the JSON.

Every node and edge cites evidence: a repository path, optionally lines, and an `expect` string that dagtool checks is
present there, so a citation that drifts from the code fails the build. Relations point in the direction of dependency,
authority or time; replies and return values are never edges (they would make a cycle).
"""
import json
import pathlib

SPECS = pathlib.Path(__file__).resolve().parent / "specs"
AC = "Projects/AgenticCapital/experiment1/sim/ac_sim.py"
ZI = "baseagent/markets/zi_traders.py"
MG = "augment/manager.py"
E1 = "Projects/AgenticCapital/experiment1/"


def ev(path, expect=None, lines=None, note=None):
    d = {"path": path}
    if lines:
        d["lines"] = lines
    if expect:
        d["expect"] = expect
    if note:
        d["note"] = note
    return d


for _old in SPECS.glob("*.json") if SPECS.exists() else []:   # rebuilt from scratch: no stale spec survives
    _old.unlink()


class G:
    def __init__(self, gid, title, level, question, rankdir="TB", clusters=(), layer_order=None, layer_rows=False, allow=()):
        self.s = {"schema": "baseagent-dag/v1", "id": gid, "title": title, "level": level, "question": question,
                  "layout": {"rankdir": rankdir}, "clusters": [dict(id=i, label=l, fill=f) for i, l, f in clusters],
                  "nodes": [], "edges": [], "provenance": {"kind": "curated", "source": "figures/dags/specs_source.py"}}
        if layer_order:
            self.s["layer_order"] = layer_order
            self.s["layer_rows"] = layer_rows
        if allow:
            self.s["allow_warnings"] = list(allow)

    def n(self, nid, label, kind, cluster=None, *evs, status=None):
        d = {"id": nid, "label": label, "kind": kind, "evidence": list(evs)}
        if cluster:
            d["cluster"] = cluster
        if status:
            d["status"] = status
        self.s["nodes"].append(d)

    def e(self, a, b, rel, *evs, label=None):
        d = {"from": a, "to": b, "rel": rel, "evidence": list(evs)}
        if label:
            d["label"] = label
        self.s["edges"].append(d)

    def note(self, *lines):
        self.s.setdefault("notes", []).extend(lines)

    def write(self):
        SPECS.mkdir(exist_ok=True)
        (SPECS / f"{self.s['id']}.json").write_text(json.dumps(self.s, indent=1, ensure_ascii=False) + "\n")


CORE, AUG, INST, EXP, HOST = "#e9f5e9", "#eef4fc", "#fdf8ec", "#f4f3f0", "#f4f3f0"

CA, CM = "baseagent/markets/cda/model.py", "baseagent/markets/cda/information.py"
SC, SG, AX = "models/schelling.py", "models/sugarscape.py", "models/axtell_firms.py"
RC, AN = E1 + "sim/run_controls.py", E1 + "analysis/analyze.py"
LOOP = "Loops are drawn once: the per-agent step and the per-tick or per-turn repetition are noted in node labels, not as back edges."

# ============================================================================================ A3 authority flow
g = G("A3-authority-flow", "A3 · Where an agent's authority comes from (curated)", "architecture",
      "Who creates each capability an agent can hold, and where is it held? Authority flows toward the agent.",
      clusters=[("core", "baseAgent core", CORE), ("augment", "baseAgent augmentation (only for LLM-augmented agents)", AUG),
                ("inst", "An institution a model owns (example: the ZI double auction)", INST)])
g.n("model", "Model\n(the authority root)", "root", "core", ev("baseagent/model.py", "class Model", "44"))
g.n("grid", "Grid\n(owned by the model)", "institution", "core", ev("baseagent/space.py", "class Grid", "24"))
g.n("locale", "LocaleView\n(neighbourhood + move;\nmodels wrap it, e.g. Schelling's census)", "capability", "core", ev("baseagent/space.py", "class LocaleView(Capability)", "219"))
g.n("rng", "RNGStream\n(private random stream)", "capability", "core", ev("baseagent/model.py", "class RNGStream(Capability)", "18"))
g.n("endow", "Endowment\n(the agent's whole authority)", "capability", "core", ev("baseagent/capability.py", "class Endowment", "42"))
g.n("agent", "Agent\n(reaches the world only via cap(name))", "agent", "core", ev("baseagent/agent.py", "def cap", "28"))
g.n("market", "Market\n(order book)", "institution", "inst", ev(ZI, "class Market", "70"))
g.n("handle", "MarketHandle\n(bound to one trader)", "capability", "inst", ev(ZI, "class MarketHandle(Capability)", "145"))
g.n("backend", "ModelBackend (the LLM)\nnever placed in an endowment", "external", "augment", ev(MG, "class ModelBackend(Protocol)", "96"))
g.n("mgr", "CapabilityManager\n(revocation, budget, caveats, accounting)", "class", "augment", ev(MG, "class CapabilityManager", "178"))
g.n("caveat", "CaveatSet\n(attenuation as data)", "class", "augment", ev("augment/caveat.py", "class CaveatSet", "143"))
g.n("access", "ModelAccess\n(one agent's handle; holds the manager,\nnot the backend)", "capability", "augment", ev(MG, '"_manager", "_agent_id"', "120"))
g.e("model", "grid", "owns", ev("baseagent/space.py", "Owned by the model", "25"))
g.e("grid", "locale", "mints", ev("baseagent/space.py", "def locale_for", "124"))
g.e("model", "rng", "mints", ev("baseagent/model.py", "def rng_substream", "70"))
g.e("model", "market", "owns", ev(ZI, "self.market = Market(ceiling=ceiling)", "484"))
g.e("model", "handle", "mints", ev(ZI, "market=MarketHandle(self.market, trader)", "537"))
g.e("market", "handle", "wraps", ev(ZI, "self._market = market", "155-157"))
g.e("model", "mgr", "mints", ev(ZI, "self._manager = CapabilityManager(backend)", "498"), label="creates; injects the backend")
g.e("backend", "mgr", "holds", ev(MG, '"_backend"', "185"), label="held by the manager")
g.e("mgr", "access", "mints", ev(MG, "def grant", "208"))
g.e("caveat", "access", "carries", ev(MG, "self._caveats = caveats", "127"))
g.e("caveat", "mgr", "evaluates", ev(MG, "decision = caveats.evaluate(facts)", "295"), label="on every call")
g.e("locale", "endow", "holds", ev(SC, "census=NeighbourCensus(locale", "368"), label="wrapped (Schelling)")
g.e("rng", "endow", "holds", ev(ZI, "rng=self.rng_substream(aid)", "538"))
g.e("handle", "endow", "holds", ev(ZI, "trader.endowment = Endowment(**caps)", "545"))
g.e("access", "endow", "holds", ev(ZI, 'caps["model"] = self._manager.grant', "541"), label="LLM traders only")
g.e("model", "endow", "grants", ev("baseagent/model.py", "def endow", "65"))
g.e("endow", "agent", "grants", ev("baseagent/agent.py", "self.endowment = endowment", "26"))
g.note("Python enforces none of this at run time: it is the design's discipline (STABILITY.md), and code can hold extra "
       "references (Experiment 1's production client keeps one to the backend, 'never for a call', decider.py:458).",
       "A3 shows the framework's design. How Experiment 1 departs from it is in I1 and M-EXP1-period.")
g.write()

# ============================================================================================ A4 contracts and ports
g = G("A4-contracts-and-ports", "A4 · One contract, many implementations (curated)", "architecture",
      "Which implementations emit baseAgent's language-neutral trace, and how does the Python core relate to the WIT capability contract?",
      rankdir="LR", clusters=[("contracts", "Contracts", "#ecebf8"), ("impl", "Implementations", "#fafaf8"), ("readers", "Readers", "#fafaf8")])
g.n("wit", "WIT capability contract\nwit/baseagent-abm.wit", "contract", "contracts", ev("wit/baseagent-abm.wit", "the language-neutral ABM capability contract", "1"))
g.n("trace", "Trace schema\nbaseagent-trace/v1", "contract", "contracts", ev("baseagent/trace.py", "baseagent-trace/v1", "1"))
g.n("py", "Python reference\nbaseagent/ + models/", "module", "impl", ev("baseagent/trace.py", "class Trace", "19"))
g.n("c", "C port\nports/c", "module", "impl", ev("ports/c/core/ba_trace.c", "baseagent-trace/v1", "205"))
g.n("cpp", "C++ port\nports/cpp", "module", "impl", ev("ports/cpp/include/baseagent/trace.hpp", "baseagent-trace/v1", "121"))
g.n("rust", "Rust port\nports/rust", "module", "impl", ev("ports/rust/README.md", "baseagent-trace/v1", "13"))
g.n("julia", "Julia port\nports/julia", "module", "impl", ev("ports/julia/README.md", "baseagent-trace/v1", "50"))
g.n("endo", "Endo.js / SES port\nports/endojs", "module", "impl", ev("ports/endojs/core/trace.mjs", "baseagent-trace/v1", "10"))
g.n("wasm", "Wasm guests\nwasm/", "module", "impl", ev("wasm/README.md", "world augmented-agent", "50"))
g.n("viewer", "D3 viewer\nviz/index.html", "module", "readers", ev("viz/trace-schema.md", "The D3 template (`viz/index.html`)", "4"))
g.n("checks", "Trace check runner\nbaseagent.checks.trace", "module", "readers", ev("baseagent/checks/trace.py", "python -m baseagent.checks.trace", "1"))
for p_, e_ in (("py", ev("baseagent/trace.py", "baseagent-trace/v1", "83")), ("c", ev("ports/c/core/ba_trace.c", "baseagent-trace/v1", "205")),
               ("cpp", ev("ports/cpp/include/baseagent/trace.hpp", "baseagent-trace/v1", "121")), ("rust", ev("ports/rust/README.md", "baseagent-trace/v1", "34")),
               ("julia", ev("ports/julia/README.md", "baseagent-trace/v1", "50")), ("endo", ev("ports/endojs/core/trace.mjs", "baseagent-trace/v1", "10"))):
    g.e(p_, "trace", "implements", e_, label="emits")
g.e("py", "wit", "implements", ev("wit/baseagent-abm.wit", "interface market", "49"), label="same capabilities;\nsignatures diverge")
g.e("wasm", "wit", "implements", ev("wasm/README.md", "world augmented-agent", "50"), label="binds the augmented-agent world")
g.e("trace", "viewer", "feeds", ev("viz/trace-schema.md", "renders *any* conforming trace", "4"))
g.e("trace", "checks", "feeds", ev("baseagent/checks/trace.py", "check a `baseagent-trace/v1` file", "1"))
g.note("The Python core realizes the WIT capabilities' semantics but not their signatures: WIT's locale offers a census and "
       "WIT's market posts f64 prices and returns nothing, while Python's LocaleView returns neighbour facets and a tally "
       "(with expose; agent objects without it, deprecated) and post_bid returns the execution price.")
g.write()

# ============================================================================================ A6 plain vs augmented
g = G("A6-plain-vs-augmented", "A6 · Plain and LLM-augmented agents share one class; only the augmented one crosses the mediated boundary (curated)",
      "architecture", "What does an LLM-augmented trader add to a plain one, and where does the mediated boundary sit? Example: the ZI market.",
      clusters=[("plain", "Every trader (plain path: native, no LLM cost)", "#e7eef8"), ("aug", "Added only for an LLM-augmented trader", AUG),
                ("boundary", "The mediated boundary", "#fff8e0")])
g.n("model", "ZIMarketModel\nselects which traders are augmented", "root", "plain", ev(ZI, "is_llm = self._select_llm(self._llm_agents, aid)", "524"))
g.n("plain", "ZITrader\n(state + step())", "agent", "plain", ev(ZI, "class ZITrader(Agent)", "198"))
g.n("caps", "Endowment: market handle\n+ private RNG stream", "capability", "plain", ev(ZI, "market=MarketHandle(self.market, trader)", "535-537"))
g.n("llmt", "LLMTrader\n(the same base class)", "agent", "aug", ev(ZI, "class LLMTrader(", "332"))
g.n("access", "+ ModelAccess in the endowment", "capability", "aug", ev(ZI, 'caps["model"] = self._manager.grant', "541"))
g.n("req", "request_value over the no-loss range\n(fails closed to the ZI draw)", "process", "aug", ev(ZI, "choice = request_value(", "403"))
g.n("mgr", "CapabilityManager._ask:\nrevocation → budget → caveats", "class", "boundary", ev(MG, "def _ask", "274"))
g.n("backend", "ModelBackend.answer", "external", "boundary", ev(MG, "value = self._backend.answer(prompt)", "316"))
g.e("model", "plain", "grants", ev(ZI, "cls = (self._llm_agent_cls or LLMTrader) if is_llm else ZITrader", "525"))
g.e("model", "caps", "mints", ev(ZI, "caps = dict(", "536"))
g.e("caps", "plain", "grants", ev(ZI, "trader.endowment = Endowment(**caps)", "545"))
g.e("plain", "llmt", "subclasses", ev(ZI, "class LLMTrader(", "332"), label="specialised by")
g.e("model", "access", "mints", ev(ZI, "if is_llm:", "540-541"), label="only if augmented")
g.e("access", "llmt", "grants", ev(ZI, "trader.endowment = Endowment(**caps)", "545"))
g.e("llmt", "req", "calls", ev(ZI, "def _choose_price", "396"))
g.e("req", "mgr", "calls", ev(ZI, 'self.cap("model"), lo, hi', "404"))
g.e("mgr", "backend", "mediates", ev(MG, "value = self._backend.answer(prompt)", "316"), label="iff every check passes")
g.note("A plain trader has no edge into the boundary: it pays no mediation cost. The same scheduler steps both kinds.",
       "This is the framework's opt-in LLM tier; Experiment 1 instead routes LLM decisions through its own driver and the "
       "hosted production layer (M-EXP1-period, I1).")
g.write()

# ============================================================================================ M-ZI-period
g = G("M-ZI-period", "M-ZI-period · One trading period of the ZI market, as baseAgent runs it (curated)", "model",
      "What happens, in order, in ZIMarketModel.run_period? Arrow = then.",
      clusters=[("model", "Model (baseagent/markets/zi_traders.py)", INST), ("agent", "Each trader's step(), via its capabilities", "#e7eef8")])
g.n("reset", "reset the book and every trader", "process", "model", ev(ZI, "self.market.reset_period()", "586"))
g.n("order", "each tick: RandomActivation steps\nevery trader in a fresh random order", "process", "model", ev(ZI, "self.scheduler.step(self.agents, self.rng)", "592"))
g.n("active", "active? (holds an untraded unit)", "decision", "agent", ev(ZI, "if not self.active:", "233"))
g.n("fill", "my_fill(): filled while standing?", "decision", "agent", ev(ZI, "fill = market.my_fill()", "239"))
g.n("settle", "settle own surplus (passive side)", "process", "agent", ev(ZI, "self._settle(fill)", "241"))
g.n("draw", "draw a price in the no-loss range\nfrom cap('rng')", "process", "agent", ev(ZI, "rng.randint(1, valuation)", "194"))
g.n("post", "post_bid / post_ask via cap('market')", "process", "agent", ev(ZI, "result = market.post_bid", "255"))
g.n("match", "crosses? Market executes at the standing\nprice and clears the book; else the order may stand", "institution", "model", ev(ZI, "def _execute", "134"))
g.n("settle2", "settle own surplus (crossing side)", "process", "agent", ev(ZI, "self._settle(result)", "260"))
g.n("stop", "after the tick: stop once 8+ ticks without a trade\nend with an empty book, or at max_ticks (200)", "decision", "model", ev(ZI, "stale >= quiescence", "602"))
g.e("reset", "order", "precedes", ev(ZI, "self.scheduler.step", "592"))
g.e("order", "active", "precedes", ev("baseagent/scheduler.py", "a.step()", "26"))
g.e("active", "fill", "precedes", ev(ZI, "market = self.cap(\"market\")", "235"), label="yes")
g.e("active", "stop", "precedes", ev(ZI, "if not self.active:", "233-234"), label="no: skip")
g.e("fill", "settle", "precedes", ev(ZI, "if fill is not None:", "240"), label="yes")
g.e("fill", "draw", "precedes", ev(ZI, "if self.role == \"buyer\":", "254"), label="no")
g.e("draw", "post", "precedes", ev(ZI, "self._harness_price(rule)", "255"))
g.e("post", "match", "precedes", ev(ZI, "self._execute(buyer=agent", "117"))
g.e("match", "settle2", "precedes", ev(ZI, "if result is not None:", "259"), label="traded")
g.e("match", "stop", "precedes", ev(ZI, "return None", "101"), label="did not cross")
g.e("settle2", "stop", "precedes", ev(ZI, "stale = 0", "589"))
g.e("settle", "stop", "precedes", ev(ZI, "return", "234"))
g.note(LOOP, "A passive side is settled only on its own next activation; a fill in a period's last tick is lost "
       "(ABM best-practices audit, KF-06).")
g.write()

# ============================================================================================ M-EXP1-period
g = G("M-EXP1-period", "M-EXP1-period · One period of Experiment 1's own driver, and where it uses baseAgent (curated)", "model",
      "What does Experiment 1's period driver do, in order, and which steps run baseAgent code? Arrow = then; red dotted = stands in for.",
      clusters=[("exp", "Experiment 1 driver (sim/ac_sim.py)", EXP), ("ba", "baseAgent, pinned (harness-a12-v5)", CORE)])
g.n("reset", "reset the harness book and traders", "process", "exp", ev(AC, "mk.reset_period()", "677-679"))
g.n("order", "each turn (up to 20): scheduler.order()", "process", "ba", ev(AC, "m.scheduler.order(m.agents, m.rng)", "684"), status="native")
g.n("step", "each trader: swapped step()\n→ Run.agent_step", "process", "exp", ev(AC, "def agent_step", "539"), status="adapted")
g.n("fill", "my_fill() via the trader's handle", "decision", "ba", ev(AC, "fill = a.cap('market').my_fill()", "542"), status="native")
g.n("book1", "settle the passive fill (private _settle),\nemit 'book'", "process", "exp", ev(AC, "a._settle(fill)", "544-545"), status="adapted")
g.n("read", "read the market object directly\n(book, own quote; trade count)", "process", "exp", ev(AC, "bk = self.native_book()", "551-553"), status="parallel")
g.n("decide", "decide: ZI-C / ZI-U / TAKE / ZIP / GD,\nor render a prompt for the LLM", "decision", "exp", ev(AC, "dec = self.decide(a, ctx)", "557"))
g.n("rng", "rule arms: any random draw comes from\nthe trader's RNGStream", "process", "ba", ev(AC, "def policy_zi", "352"), status="native")
g.n("llm", "LLM arms: production layer →\nCapabilityManager → sealed backend", "process", "ba", ev(AC, "self.decider.decide(ctx, text, ps)", "487"), status="adapted")
g.n("noq", "unusable reply: recorded no-quote", "process", "exp", ev(AC, "self.no_quote += 1", "563"))
g.n("expect", "compute the declared institution's\nexpected transition", "process", "exp", ev(AC, "kind, xp, cp, post_exp = self.expected_transition", "608"))
g.n("post", "post through the trader's MarketHandle", "process", "ba", ev(AC, "handle.post_bid(price)", "613"), status="native")
g.n("cmp", "compare the harness's result with the\nexpected one; the crossing trader settles", "process", "exp", ev(AC, "a._settle(res)", "641"))
g.n("emit", "emit 'opp' (each opportunity is recorded;\n'turn' and 'book' events likewise)", "data", "exp", ev(AC, "self.emit('opp', **ev)", "567"), status="parallel")
g.n("stops", "after each slot: capacity (Q trades, mid-turn);\nafter each turn: quiet (8) or the turn cap", "decision", "exp", ev(AC, "stop = 'capacity'", "696"))
g.n("endp", "end of period: expire the book (direct write),\nsettle every open fill (private _settle)", "process", "exp", ev(AC, "mk.best_bid = None; mk.best_ask = None", "721"), status="adapted")
g.n("run_period", "ZIMarketModel.run_period\n(not run)", "process", "ba", ev(ZI, "def run_period", "578"), status="unused")
g.n("driver", "Run.run_period\n(the experiment's period driver)", "process", "exp", ev(AC, "ZIMarketModel.run_period, step for step", "675"))
g.e("driver", "reset", "precedes", ev(AC, "def run_period(self):", "674"))
g.e("reset", "order", "precedes", ev(AC, "order = list(m.scheduler.order(m.agents, m.rng))", "684"))
g.e("order", "step", "precedes", ev(AC, "a.step()", "690"))
g.e("step", "fill", "precedes", ev(AC, "fill = a.cap('market').my_fill()", "542"))
g.e("fill", "book1", "precedes", ev(AC, "if fill is not None:", "543"), label="filled")
g.e("fill", "read", "precedes", ev(AC, "self.opportunities += 1", "550"), label="not filled")
g.e("read", "decide", "precedes", ev(AC, "dec = self.decide(a, ctx)", "557"))
g.e("decide", "rng", "precedes", ev(AC, "def policy_zi", "352"), label="rule arms")
g.e("decide", "llm", "precedes", ev(AC, "def decide_llm", "475"), label="LLM arms")
g.e("llm", "noq", "precedes", ev(AC, "if dec['price'] is None:", "562"), label="unusable")
g.e("llm", "expect", "precedes", ev(AC, "classify_reply(reply, len(options))", "466"), label="usable")
g.e("rng", "expect", "precedes", ev(AC, "def submit", "595"))
g.e("expect", "post", "precedes", ev(AC, "handle.post_bid(price)", "613"))
g.e("post", "cmp", "precedes", ev(AC, "ok = (res == xp and post == post_exp", "617"))
g.e("cmp", "emit", "precedes", ev(AC, "self.emit('opp', **ev)", "567"))
g.e("noq", "emit", "precedes", ev(AC, "ev.update(q=None, o=None)", "564"))
g.e("book1", "stops", "precedes", ev(AC, "return", "546"))
g.e("emit", "stops", "precedes", ev(AC, "if self.Q is not None and len(mk.transactions) >= self.Q:", "691"))
g.e("stops", "endp", "precedes", ev(AC, "def end_period", "708"))
g.e("driver", "run_period", "replaces", ev(AC, "ZIMarketModel.run_period, step for step", "675"))
g.note(LOOP)
g.write()

# ============================================================================================ M-EXP1-information
g = G("M-EXP1-information", "M-EXP1-information · What a trader's decision reads in Experiment 1 (curated)", "model",
      "Through which path does each input reach a decision? Solid = via the trader's own state or capabilities; red dashed = read directly by the driver.",
      rankdir="LR", clusters=[("caps", "Via the trader's state or capabilities", "#e7eef8"), ("direct", "Read from the model, or kept by the driver", "#fbe3e3"),
                              ("dec", "Decisions (computed by the driver)", EXP)])
g.n("val", "own valuation\n(trader state)", "data", "caps", ev(ZI, "self.valuation = valuation", "219"))
g.n("rngc", "own random stream\ncap('rng')", "capability", "caps", ev(AC, "def policy_zi", "352"))
g.n("fillc", "own fill: cap('market').my_fill()\n(gates every policy)", "capability", "caps", ev(AC, "fill = a.cap('market').my_fill()", "542"))
g.n("book", "best bid / ask and whether\nthe standing quote is one's own", "data", "direct", ev(AC, "bb[1].aid if bb else None", "336-339"))
g.n("hist", "public quote history kept by\nthe driver (GD's window)", "data", "direct", ev(AC, "self.gd_msgs", "411-413"))
g.n("zev", "submission outcomes fed to ZIP\n(zip_event)", "data", "direct", ev(AC, "def zip_event", "391"))
g.n("ntr", "trades so far this period\n(market.transactions)", "data", "direct", ev(AC, "'n': self.period_trades()", "553"))
g.n("fmap", "the fill map\n(market._fills)", "data", "direct", ev(AC, "self.model.market._fills", "377"))
g.n("menu", "legal price menu, precomputed\nfrom own valuation (no-loss range)", "data", "caps", ev(AC, "lo, hi = legal_range(a, w, self.unconstrained)", "265"))
g.n("zst", "ZIP's private state\n(margins drawn at start)", "data", "caps", ev(AC, "self.zs[a.aid] = dict(", "301"))
g.n("policy", "every policy", "decision", "dec", ev(AC, "dec = self.decide(a, ctx)", "557"))
g.n("zi", "ZI-C / ZI-U price", "decision", "dec", ev(AC, "def policy_zi", "352"))
g.n("take", "TAKE price", "decision", "dec", ev(AC, "def policy_take", "356"))
g.n("zip", "ZIP price", "decision", "dec", ev(AC, "def policy_zip", "373"))
g.n("gd", "GD price", "decision", "dec", ev(AC, "def policy_gd", "427"))
g.n("llmp", "LLM prompt (tier A / B)", "decision", "dec", ev(AC, "PR.render(tier, a.role, a.valuation", "480"))
g.e("fillc", "policy", "gates", ev(AC, "if fill is not None:", "543"))
g.e("val", "menu", "feeds", ev(AC, "return (w['c_min'], a.valuation) if a.role == 'buyer'", "101"))
g.e("val", "zst", "feeds", ev(AC, "self.zs[a.aid] = dict(", "301"))
g.e("val", "take", "feeds", ev(AC, "ba < a.valuation", "358"))
g.e("menu", "take", "feeds", ev(AC, "return self.policy_zi(a)", "362"), label="fallback")
for d_, ln, ex in (("zi", "353", "opts = self.menu(a)"), ("gd", "428", "opts = self.menu(a)"),
                   ("llmp", "476-480", "mn = self.menu(a)")):
    g.e("menu", d_, "feeds", ev(AC, ex, ln))
g.e("zst", "zip", "feeds", ev(AC, "return self.zip_posted(a)", "374"))
g.e("rngc", "zi", "feeds", ev(AC, "def policy_zi", "352-354"))
g.e("rngc", "take", "feeds", ev(AC, "return self.policy_zi(a)", "362"), label="fallback")
g.e("rngc", "gd", "feeds", ev(AC, "return self.policy_zi(a)", "439-442"), label="cold start only")
g.e("book", "take", "reads", ev(AC, "def policy_take", "356-362"))
g.e("book", "gd", "reads", ev(AC, "bb, ba = self.book_prices()", "428"))
g.e("book", "llmp", "reads", ev(AC, "book if tier == 'B' else None", "480"), label="tier B")
g.e("hist", "gd", "reads", ev(AC, "W = self.gd_window()", "428"))
g.e("zev", "zip", "reads", ev(AC, "self.zip_event(True, other, float(res))", "643"))
g.e("ntr", "llmp", "reads", ev(AC, "trades_so_far=ctx['n']", "480-482"))
g.e("fmap", "zip", "reads", ev(AC, "def zip_available", "376-377"))
g.write()

# ============================================================================================ M-EXP1-provenance
g = G("M-EXP1-provenance", "M-EXP1-provenance · From pinned code and configuration to the frozen results (curated)", "model",
      "What does each recorded result depend on, and what gates it? Arrow = feeds / produces / gates.",
      clusters=[("in", "Inputs", "#fafaf8"), ("run", "Runs", EXP), ("out", "Records and analysis", "#fafaf8")])
g.n("pin", "harness pin 281a8de\n(hashed harness files)", "data", "in", ev(E1 + "config/experiment1_v15.json", "281a8de", "334-340"))
g.n("cfg", "configuration v15\n(arms, worlds, seed blocks)", "data", "in", ev(RC, "S.CFG['control_arms']", "62"))
g.n("seeds", "seed blocks", "data", "in", ev(RC, "S.CFG['seed_blocks']['comparator_final']", "64-65"))
g.n("code", "code identity (CODE_SHA)", "data", "in", ev(RC, "CODE_SHA = ", "68"))
g.n("runs", "development control runs\n(run_controls.py)", "process", "run", ev(RC, "measures=S.run_measures(res)", "100-102"))
g.n("fruns", "final comparator runs\n(run_controls.py --final)", "process", "run", ev(RC, "def final_preconditions", "125-126"))
g.n("stream", "event stream per run + trace_sha", "data", "run", ev(AC, "trace_sha=stream_sha(self.events)", "820"))
g.n("replay", "replay and fresh-process rerun\n(first 3 seeds per cell)", "process", "run", ev(RC, "sys.exit(4)", "218-222"))
g.n("summ", "controls_v15.json + runs.jsonl.gz", "data", "out", ev(RC, "measures=S.run_measures(res)", "102"))
g.n("acode", "registered analysis code\n(analyze.py)", "data", "out", ev(AN, "FREEZE_MARKER = ", "55"))
g.n("analysis", "confirmatory analysis\nof the final block", "process", "out", ev(AN, "final comparator block", "9"))
g.n("freeze", "analysis freeze\nplan/ANALYSIS_FROZEN.json", "data", "out", ev(E1 + "analysis/freeze_analysis.py", "ANALYSIS_FROZEN.json", "17"))
g.n("final", "final comparator block\n(results/final/)", "data", "out", ev(AN, "final comparator block", "9"))
g.e("cfg", "seeds", "feeds", ev(RC, "S.CFG['seed_blocks']", "64"))
g.e("seeds", "runs", "feeds", ev(RC, "if FINAL else S.CFG['evaluation_seeds']", "64-65"), label="evaluation seeds")
g.e("seeds", "fruns", "feeds", ev(RC, "S.CFG['seed_blocks']['comparator_final']", "64"), label="final block")
g.e("cfg", "runs", "feeds", ev(RC, "ARMS = S.CFG['control_arms']", "62"))
g.e("pin", "fruns", "gates", ev(RC, "S.require_verified_harness()", "127"))
g.e("code", "fruns", "recorded_in", ev(RC, "code_sha=CODE_SHA", "100"))
g.e("code", "runs", "recorded_in", ev(RC, "code_sha=CODE_SHA", "100"))
g.e("runs", "stream", "produces", ev(RC, "trace_sha=res['trace_sha']", "100"))
g.e("stream", "replay", "feeds", ev(RC, "replay mismatches", "218"))
g.e("replay", "summ", "gates", ev(RC, "sys.exit(4)", "222"), label="any mismatch stops the write")
g.e("runs", "summ", "produces", ev(RC, "measures=S.run_measures(res)", "102"))
g.e("acode", "freeze", "produces", ev(E1 + "analysis/freeze_analysis.py", "sha256", "21"), label="hashed into")
g.e("acode", "analysis", "feeds", ev(AN, "FREEZE_MARKER = ", "55"), label="frozen code runs")
g.e("freeze", "fruns", "gates", ev(RC, "no analysis freeze marker", "128-130"))
g.e("summ", "acode", "feeds", ev(RC, "controls_v15.json", "18"), label="development data informs, before the freeze")
g.e("fruns", "final", "produces", ev(RC, "def final_preconditions", "125-126"))
g.e("final", "analysis", "feeds", ev(AN, "final comparator block", "9"))
g.write()

# ============================================================================================ M-CDA-information
g = G("M-CDA-information", "M-CDA-information · Information as capabilities in the CDA package (curated)", "model",
      "How does baseagent.markets.cda grant what a trader may see under each Hayek treatment and each Experiment 1 prompt tier? Every input reaches the decision through a capability.",
      clusters=[("model", "CDAMarketModel", INST), ("caps", "Information capabilities", "#e7eef8"), ("dec", "Decision", "#fafaf8")])
XP = "baseagent/markets/cda/exp1_prompt.py"
g.n("mint", "information.mint(treatment)\n(nothing under 'none')", "process", "model", ev(CM, "def mint", "370"))
g.n("mintx", "mint_exp1(tier)\n('exp1:A' / 'exp1:B', kevin_cda only)", "process", "model", ev(CM, "def mint_exp1", "396"))
g.n("own", "OwnValuationView\n(private, complete; Exp. 1 tiers A and B)", "capability", "caps", ev(CM, "own_valuation=OwnValuationView", "386"))
g.n("hist", "HistoryView\n(private and complete)", "capability", "caps", ev(CM, "history=HistoryView", "387"))
g.n("sched", "ScheduleView\n(complete only: aggregate or named)", "capability", "caps", ev(CM, 'caps["schedule"] = schedule_view', "389-390"))
g.n("shout", "ShoutView\n(+tierb only)", "capability", "caps", ev(CM, 'caps["shouts"] = ShoutView', "391-392"))
g.n("quote", "OwnQuoteView\n(+tierb only)", "capability", "caps", ev(CM, 'caps["own_quote"] = OwnQuoteView', "392"))
g.n("rules", "RulesView\n(Exp. 1 tiers A and B: own menu, Q,\nturns, quiescence)", "capability", "caps", ev(CM, "rules=RulesView", "422"))
g.n("book", "BookView\n(Exp. 1 tier B: standing prices)", "capability", "caps", ev(CM, "book=BookView", "425"))
g.n("flags", "OwnQuoteFlagsView\n(Exp. 1 tier B: is each side's\nstanding quote mine?)", "capability", "caps", ev(CM, "own_quote_flags=OwnQuoteFlagsView", "425"))
g.n("count", "TradeCountView\n(Exp. 1 tier B: trades this period)", "capability", "caps", ev(CM, "trade_count=TradeCountView", "426"))
g.n("endow", "trader's Endowment\n(augmented with the views)", "capability", "model", ev(CA, "augmented", "334-336"))
g.n("handle", "market handle: best bid / ask, ceiling\n(public state, every treatment)", "capability", "model", ev(CM, "best bid={market.best_bid()}", "508-509"))
g.n("render", "render_information(views)", "process", "dec", ev(CM, "def render_information", "443"))
g.n("llm", "InformedLLMTrader prompt", "decision", "dec", ev(CM, "class InformedLLMTrader", "481"))
g.n("xinputs", "exp1_prompt.prompt_inputs(trader)\n(views only; tier B iff the book is held)", "process", "dec", ev(XP, "def prompt_inputs", "63"))
g.n("xrender", "Experiment 1's prompts.render\n(Kevin's; loaded by path, SHA-256 pinned)", "decision", "dec", ev(E1 + "sim/prompts.py", "def render", "36"))
for c_, ln, ex in (("own", "386", "own_valuation=OwnValuationView"), ("hist", "387", "history=HistoryView"),
                  ("sched", "388-389", 'caps["schedule"]'), ("shout", "390-391", 'caps["shouts"]'), ("quote", "392", 'caps["own_quote"]')):
    g.e("mint", c_, "mints", ev(CM, ex, ln))
g.e("mint", "mintx", "calls", ev(CM, "return mint_exp1(model, trader, content)", "380-381"))
for c_, ln, ex in (("own", "421", "own_valuation=OwnValuationView(trader)"), ("rules", "422", "rules=RulesView"),
                  ("book", "425", "book=BookView"), ("flags", "425", "own_quote_flags=OwnQuoteFlagsView"), ("count", "426", "trade_count=TradeCountView")):
    g.e("mintx", c_, "mints", ev(CM, ex, ln))
for c_ in ("own", "hist", "sched", "shout", "quote", "rules", "book", "flags", "count"):
    g.e(c_, "endow", "holds", ev(CA, "augmented", "334-336"))
g.e("endow", "render", "feeds", ev(CM, "def render_information", "443"))
g.e("render", "llm", "feeds", ev(CM, "class InformedLLMTrader", "481"))
g.e("handle", "llm", "feeds", ev(CM, "best bid={market.best_bid()}", "508-509"))
g.e("endow", "xinputs", "feeds", ev(XP, 'trader.cap("own_valuation")', "65"))
g.e("xinputs", "xrender", "feeds", ev(XP, "renderer(path).render", "84"))
g.write()

# ============================================================================================ M-CDA-period
g = G("M-CDA-period", "M-CDA-period · One period of the CDA package (curated)", "model",
      "How does CDAMarketModel.run_period dispatch on the institution, and what does it record? Arrow = then.",
      clusters=[("model", "CDAMarketModel (baseagent/markets/cda/model.py)", INST)])
g.n("start", "period += 1", "process", "model", ev(CA, "self.period += 1", "353"))
g.n("inst", "which institution?", "decision", "model", ev(CA, 'if self.institution == "harness":', "356"))
g.n("harness", "harness: ZIMarketModel.run_period,\nstep for step", "process", "model", ev(CA, "def _period_harness", "380"))
g.n("kevin", "kevin_cda: Kevin's driver semantics (v8)", "process", "model", ev(CA, "prices, stop, ticks = self._period_kevin()", "359"))
g.n("call", "call: a uniform-price call market", "process", "model", ev(CA, "prices, stop, ticks = self._period_call()", "361"))
g.n("wealth", "add each trader's surplus to its wealth", "process", "model", ev(CA, "self.wealth[a.aid] += a.surplus", "364"))
g.n("rec", "record: trades, gains, efficiency,\nstop cause, late bookings", "data", "model", ev(CA, "self.period_records.append(dict(", "366"))
g.e("start", "inst", "precedes", ev(CA, 'if self.institution == "harness":', "356"))
g.e("inst", "harness", "precedes", ev(CA, "prices, stop, ticks = self._period_harness()", "357"), label="harness")
g.e("inst", "kevin", "precedes", ev(CA, 'elif self.institution == "kevin_cda":', "358"), label="kevin_cda")
g.e("inst", "call", "precedes", ev(CA, "prices, stop, ticks = self._period_call()", "361-362"), label="call")
for x in ("harness", "kevin", "call"):
    g.e(x, "wealth", "precedes", ev(CA, "gains = sum(a.surplus for a in self.agents)", "362"))
g.e("wealth", "rec", "precedes", ev(CA, "self.period_records.append(dict(", "366"))
g.write()

# ============================================================================================ M-SCH-period
g = G("M-SCH-period", "M-SCH-period · One Schelling tick (curated)", "model",
      "What happens, in order, in one tick? Arrow = then.", clusters=[("model", "SchellingModel", INST), ("agent", "Each agent's step()", "#e7eef8")])
g.n("order", "RandomActivation: each agent in a\nfresh random order", "process", "model", ev("baseagent/scheduler.py", "class RandomActivation(Scheduler)", "29"))
g.n("happy", "happy()? share of like neighbours\n≥ threshold (via the census capability)", "decision", "agent", ev(SC, "def happy", "163"))
g.n("empt", "census.empty_cells()", "process", "agent", ev(SC, "empties = self.cap(\"census\").empty_cells()", "183"))
g.n("pick", "pick a target with cap('rng')\n(or the LLM tier)", "process", "agent", ev(SC, "rng.choice(empties)", "191"))
g.n("move", "census.move_to(target)", "process", "agent", ev(SC, "census.move_to(rule())", "203"))
g.n("next", "next agent; after the last:", "process", "agent", ev("baseagent/scheduler.py", "for a in self.order(agents, rng):", "25"))
g.n("rec", "once per tick, after every agent:\nModel._record() (segregation, unhappy)", "data", "model", ev("baseagent/model.py", "self._record()", "98"))
g.e("order", "happy", "precedes", ev("baseagent/scheduler.py", "a.step()", "26"))
g.e("happy", "empt", "precedes", ev(SC, "if self.happy():", "181"), label="unhappy")
g.e("happy", "next", "precedes", ev(SC, "if self.happy():", "181-182"), label="happy")
g.e("empt", "pick", "precedes", ev(SC, "if empties else None", "184"), label="some empty")
g.e("empt", "next", "precedes", ev(SC, "if empties else None", "184"), label="none")
g.e("pick", "move", "precedes", ev(SC, "census.move_to", "201-204"))
g.e("move", "next", "precedes", ev(SC, "census.move_to(rule())", "203"))
g.e("next", "rec", "precedes", ev("baseagent/model.py", "self.scheduler.step(self.agents, self.rng)", "96-98"))
g.note(LOOP)
g.write()

# ============================================================================================ M-SUG-period
g = G("M-SUG-period", "M-SUG-period · One Sugarscape tick (curated)", "model",
      "What happens, in order, in SugarscapeModel.step? Arrow = then; labels give the switch a step needs.", clusters=[("model", "SugarscapeModel", INST)])
steps = [("grow", "Rule G: grow sugar", "self.field.grow()", "807", None),
         ("move", "Rule M: each agent moves + harvests\n(RandomActivation)", "self.scheduler.step(self.agents, self.rng)", "808", None),
         ("markup", "LLM trade tier: each agent decides a markup", "a.decide_markup(public_price)", "826", "exchange + trade manager"),
         ("trade", "Rule T: bilateral trade (model-owned Market)", "self._market.run(", "827", "exchange"),
         ("herd", "herding", "self._herd()", "838", "exchange + herding"),
         ("resv", "Basic breed: end-of-period reservation check", "a.reservation_check()", "842", "exchange + Basic breed"),
         ("meta", "pay metabolism; die if a good depletes", "a.pay_metabolism()", "845", "exchange"),
         ("ctrl", "operator meta-controller (every k ticks)", "self._control_operators()", "865", "controller"),
         ("reap", "reap the dead", "self._reap()", "866", None),
         ("repro", "reproduce", "self._reproduce()", "868", "reproduction"),
         ("rec", "record", "self._record()", "870", None)]
for nid, lab, exp_, ln, cond in steps:
    g.n(nid, lab + (f"\n(only with {cond})" if cond else ""), "process", "model", ev(SG, exp_, ln))
for (a_, _, _, la, _), (b_, _, eb, lb, _) in zip(steps, steps[1:]):
    g.e(a_, b_, "precedes", ev(SG, eb, lb))
g.note("Steps marked 'only with …' are skipped when that switch is off; the order is otherwise fixed.")
g.write()

# ============================================================================================ M-AX-period
g = G("M-AX-period", "M-AX-period · One Axtell reporting period (curated)", "model",
      "What happens, in order, in AxtellModel.run_period? Arrow = then.",
      clusters=[("model", "AxtellModel", INST), ("agent", "The activated agent's step()", "#e7eef8")])
g.n("pick", "draw one agent uniformly, with replacement\n(repeats `activations` times)", "process", "model", ev(AX, "aid = self.rng.randint(1, self.params.n_max)", "563"))
g.n("cands", "list candidate firms via cap('firm')", "process", "agent", ev(AX, "for candidate in view.candidate_firms():", "329"))
g.n("cond", "view.conditions(firm): others' effort, size", "process", "agent", ev(AX, "others, size = view.conditions(candidate)", "330"))
g.n("opt", "optimal effort and utility per candidate", "process", "agent", ev(AX, "effort = optimal_effort(", "331"))
g.n("tie", "break utility ties with cap('rng')", "decision", "agent", ev(AX, "tied = type(self).TIE_SET(alternatives", "342"))
g.n("commit", "view.commit(firm, effort)", "process", "agent", ev(AX, "view.commit(candidate, effort)", "353"))
g.n("ext", "_apply_extensions (inert unless switched on)", "process", "model", ev(AX, "def _apply_extensions", "549"))
g.e("pick", "cands", "precedes", ev(AX, "agent.step()", "565"))
g.e("cands", "cond", "precedes", ev(AX, "others, size = view.conditions(candidate)", "330"))
g.e("cond", "opt", "precedes", ev(AX, "effort = optimal_effort(", "331"))
g.e("opt", "tie", "precedes", ev(AX, "max_welfare", "289"))
g.e("tie", "commit", "precedes", ev(AX, "candidate, effort, _ = rule()", "352"))
g.e("commit", "ext", "precedes", ev(AX, "self._apply_extensions(aid)", "579"))
g.note(LOOP)
g.write()
print("specs written:", sorted(p.name for p in SPECS.glob("*.json")))
