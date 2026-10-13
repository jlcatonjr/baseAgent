"""Source of the review's synthesis data (python3 scripts/data_source.py). Edit here, not the JSON.

Writes data/depth-scale.json, data/integration-matrix.json, data/decision-paths.json, data/pathway.json,
data/gaps.json and data/paper-claims.json. Every evidence path is repository-relative and was read on 2026-10-12;
runtime counts come from data/runtime-trace.json (probes/runtime_trace.py), import facts from
data/import-graph.json (scripts/import_graph.py).
"""
import json
import pathlib

D = pathlib.Path(__file__).resolve().parents[1] / "data"
E1 = "Projects/AgenticCapital/experiment1/"
AC = E1 + "sim/ac_sim.py"
DEC = "experiments/agenticcapital_production/decider.py"
IDN = "experiments/agenticcapital_production/identity.py"
ZI = "models/zi_traders.py"


def ev(path, lines=None, note=None):
    d = {"path": path}
    if lines:
        d["lines"] = lines
    if note:
        d["note"] = note
    return d


DEPTH_RULE = ("Each row is rated by the least-native path that runs within its scope; where one component has a "
              "native path and an adapted one, it is split into two rows (C-07 and C-20; C-01 and C-19). Code written for "
              "the experiment but hosted in baseAgent's repository is shown separately, not counted as baseAgent.")
DEPTH = [
    {"level": 3, "id": "native", "label": "Native",
     "meaning": "baseAgent code runs, reached through its own API in the place the design intends."},
    {"level": 2, "id": "adapted", "label": "Adapted",
     "meaning": "baseAgent code runs, but is reached by a workaround (a rebuilt constructor, a swapped class, private "
                "state, a direct write) or held somewhere other than where the design puts it."},
    {"level": 1, "id": "parallel", "label": "Parallel",
     "meaning": "baseAgent offers this, but the experiment does it with its own code."},
    {"level": 0, "id": "unused", "label": "Not used",
     "meaning": "baseAgent offers this; the experiment neither uses it nor needs an equivalent."},
    {"level": -1, "id": "hosted", "label": "Hosted",
     "meaning": "Experiment code that lives in baseAgent's repository (Kevin Vallier's production layer); not counted as "
                "baseAgent."},
]

# ---------------------------------------------------------------------------------------------------- matrix
M = []


def row(i, layer, component, provides, use, depth, verified, evidence, runtime, scholar, deliberate=None):
    M.append(dict(id=f"C-{i:02d}", layer=layer, component=component, provides=provides, use=use, depth=depth,
                  verified=verified, evidence=evidence, runtime=runtime, scholar_note=scholar, deliberate=deliberate))


row(1, "Core", "Agents, endowments and the authority to act (`Agent`, `Endowment`, `Agent.cap`)",
    "Each agent is an object that can act only through the capabilities it was granted.",
    "Every trader is a baseAgent `Agent`, built by the harness with an endowment of exactly two capabilities: a "
    "`MarketHandle` bound to that trader and a private random stream. Every order a trader places goes through its own "
    "`cap('market')`. (What a decision may read is a separate question: see C-19.)",
    3, "pinned: `baseagent/agent.py` and `capability.py` are among the 41 hashed harness files",
    [ev(ZI, "380-397", "_make_trader: Endowment(market=MarketHandle(...), rng=rng_substream(aid))"),
     ev(IDN, "22-31", "HARNESS_FILES")],
    "control runs: `Agent.cap` and `Endowment.get` 7,714 calls each; scripted-model run: 5,625",
    "Use as is. This is the part of baseAgent a new experiment inherits with no adaptation.")
row(2, "Core", "Per-agent randomness (`Model.rng_substream`, `RNGStream`)",
    "A private, reproducible random stream per agent, derived from the model seed and the agent's id.",
    "Every random draw a strategy makes comes from the trader's own substream (`a.cap('rng')`), so draws are "
    "independent of activation order and of other traders.",
    3, "pinned; the experiment's tests check its scheduler draws equal the harness's",
    [ev("baseagent/model.py", "65-72"), ev(AC, "352-354", "policy_zi draws from the trader's rng capability")],
    "control runs: 60 substreams, 1,554 `RNGStream.randint` draws (1,551 ZI-C quotes and 3 GD cold-start fallbacks to "
    "the ZI rule)",
    "Use as is; it gives common random numbers across arms for free when membership and order draws are kept off it.")
row(3, "Core", "Model construction (`ZIMarketModel.__init__`, `Model.add`)",
    "The model builds the world, the population and each agent's endowment.",
    "The experiment needs its own supply and demand schedules, which `ZIMarketModel` reads from a module-level "
    "`make_schedule()`. Instead of patching that global, it re-runs the constructor's own code with one global replaced. "
    "Everything the constructor does is the harness's, but the entry point is a workaround.",
    2, "pinned; documented in the code as Kevin's change K12 step 3, which removes risk 5 of the production-science seam map (K9)",
    [ev(AC, "223-235", "market_model(): FunctionType(init.__code__, globals with make_schedule replaced)"),
     ev("Projects/AgenticCapital/integration/kevin-2026-09-30/K9-production-science-seam.md", "165-166")],
    "`market_model` 2 calls (control), `ZIMarketModel.__init__` and `_make_trader` run as the harness wrote them",
    "A `schedule=` parameter on the model (as `models/cda`'s `CDAMarketModel` has) would remove the workaround.",
    "Chosen over patching the module global, which any concurrent construction would see.")
row(4, "Core", "Agent behaviour (`ZITrader.step`, `LLMTrader`)",
    "A trader's decision rule lives in its `step()`; the opt-in `LLMTrader` asks a model for its price.",
    "After construction each trader's class is swapped for a run-bound subclass whose `step()` calls the experiment's "
    "driver. All five strategies (ZI-C, ZI-U, TAKE, ZIP, GD) and the LLM decision are the experiment's own code. "
    "`ZITrader.step` and `LLMTrader` never run; the run asserts that the harness LLM tier is off.",
    2, "the strategies are the experiment's; they are not in the pinned harness",
    [ev(AC, "213-219", "class Trader(Z.ZITrader): step() -> self._run.agent_step(self)"),
     ev(AC, "250-252", "a.__class__ = cls for every agent"), ev(AC, "352-514", "the strategies and dispatch"),
     ev(AC, "793", "assert m._manager is None")],
    "`ZITrader.step` 0 calls; `Run.agent_step` 6,000 (control), 3,000 (scripted-model run)",
    "A strategy-injection hook (as `models/cda` has with `make_strategy`) would let a scholar add strategies without "
    "swapping classes.",
    "The strategies follow Kevin's specification and are checked against it; the harness has no strategy hook to use.")
row(5, "Core", "Activation (`RandomActivation`)",
    "A fresh random activation order every tick, from the model's stream.",
    "The driver asks the harness scheduler for each turn's order and then steps the agents itself, so the draws are the "
    "harness's (a test checks this) while the loop is the experiment's.",
    3, "a test asserts the driver draws the same scheduler order as the harness",
    [ev(AC, "684-690"), ev("baseagent/scheduler.py", "27-33"),
     ev(E1 + "sim/test_ac_sim.py", "118-141", "test_driver_draws_the_same_scheduler_order_as_the_harness")],
    "`RandomActivation.order` 200 calls (control), 100 (scripted-model run); `Scheduler.step` 0",
    "Use `order()` when the driver needs to act between activations; use `step()` otherwise.")
row(6, "Core", "Run loop (`Model.step`/`run`, `ZIMarketModel.run_period`)",
    "The model advances time, steps the population and records metrics.",
    "Replaced by the experiment's period driver, which departs from `run_period` in seven ways: (1) a 20-turn cap "
    "instead of 200 ticks; (2) a capacity stop in mid-turn; (3) settlement of every open fill at period end; (4) expiry "
    "of standing orders at period end; (5) a recorded stop cause; (6) a check of every submission against the declared "
    "institution; (7) no LLM tally. Adopting (2), (3) and (6) into baseAgent as an opt-in driver (\"item 7\" of the "
    "harness work list: end-of-period settlement, the capacity stop and the transition check) was deferred on 30 September: Experiment 1 does not need it, it would have added a parity burden "
    "to a release meant to unblock Kevin's screens, and it fits the later entry and exit work. The driver's hash is "
    "recorded as the reference for that adoption.",
    1, "the driver's own tests; a recorded reference hash for item 7",
    [ev(AC, "674-789", "Run.run_period / end_period"), ev(ZI, "422-443", "the harness run_period"),
     ev(E1 + "spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md", "1448-1450", "item 7 deferred"),
     ev("Projects/AgenticCapital/integration/kevin-2026-09-30/K4-run-period-item7.plan.md", "4,14-23")],
    "`Model.step`, `Model.run`, `run_period` 0 calls; `Run.run_period` 10 (control: 2 runs × 5 periods)",
    "This is the largest piece a scholar would otherwise have to write. Adopting item 7 as an opt-in harness driver "
    "would make it reusable.",
    "Deferred on 30 September, proposed by Jim and approved by Kevin, with Kevin's driver as the named reference.")
row(7, "Institution", "Order book and matching (`Market`, `MarketHandle`)",
    "The continuous double auction's order book, owned by the model; each trader reaches it only through a handle "
    "bound to itself.",
    "Every quote goes through the trader's own handle (`post_bid`, `post_ask`, `my_fill`), so the matching rule is "
    "baseAgent's, unmodified and pinned, and every submission is also checked against an independent statement of the "
    "institution. (The period's lifecycle around the book is C-20.)",
    3, "pinned (`models/zi_traders.py` hash); every submission checked against the declared institution",
    [ev(AC, "613", "submissions through the handle"), ev(AC, "542", "my_fill"), ev(AC, "572-586", "expected_transition")],
    "control: `Market.submit_bid` 1,519, `submit_ask` 1,518, `_execute` 86; scripted-model run: 1,405 each, 5 trades",
    "Use the handle as is.")
row(8, "Augmentation", "LLM capability (`CapabilityManager`, `ModelAccess`)",
    "The LLM is a capability granted per agent: one mediated handle, with optional budget, caveats and revocation.",
    "Every model call goes through `CapabilityManager._ask` via a `ModelAccess` handle granted per trader, so mediation "
    "is baseAgent's. But the handles are held by the run's client in the production layer, keyed by trader id, not "
    "placed in the traders' endowments; the per-trader budget, caveats and revocation are not used (cost is governed by "
    "the run's call cap and the production layer's ceilings).",
    2, "pinned (`augment/manager.py`, `caveat.py` hashed)",
    [ev(DEC, "366-375", "MediatedClient: CapabilityManager(backend); paid runs set no per-trader budget"),
     ev(DEC, "422-427", "grant(aid, budget=b) held in self.caps"), ev("augment/manager.py", "255-312", "_ask"),
     ev(ZI, "388-396", "the design's place: caps['model'] = manager.grant(...) in the endowment")],
    "scripted-model run: `CapabilityManager.grant` 30 (once per trader), `ModelAccess.ask` and `_ask` 2,810 each",
    "For a new experiment, put the handle in the endowment (`Endowment.augmented(model=...)`) as `LLMTrader` does; "
    "keep the production layer for journaling and cost.",
    "Custody follows the production layer's design: every call is journalled before it is sent, so the client, not the "
    "trader, makes it.")
row(9, "Augmentation", "LLM decision protocol (`augment.llm_choice`)",
    "Ask a model to pick an option or a bounded value; a reply that cannot be used fails closed to a default.",
    "Only the strict parsers (`parse_index`, `_strict_int`) are used, wrapped so no reply can raise. An unusable reply "
    "becomes a recorded no-quote rather than the default the protocol substitutes.",
    2, "pinned (`augment/llm_choice.py` hashed)",
    [ev(AC, "148-167", "classify_reply wraps the parsers"), ev(AC, "470-471", "unusable -> price None"),
     ev("augment/llm_choice.py", "13-16", "the fail-closed contract")],
    "scripted-model run: `parse_index` and `_strict_int` 2,810 each; `request_value` 0",
    "Document \"no substitution\" as a supported mode of the protocol, with its labels.",
    "A scientific choice: substituting the ZI default would mix ZI behaviour into the LLM treatment.")
row(10, "Augmentation", "Sealed backends and uniformity (`augment.backends`)",
    "Frozen per-model request profiles, pinned providers, per-call seeds, and a manifest that every model must match.",
    "Used as designed through the production layer: sealed `ChatBackend`/`JevBackend`, the uniformity manifest and policy "
    "pin, per-worker session checks, and per-call provenance (served provider, model, fingerprint, tokens, cost, digests, "
    "seed).",
    3, "pinned (backends, uniformity files and endpoint snapshots hashed); offline preflights",
    [ev("augment/backends/openrouter.py", "358-365,510-527,560-583"), ev(DEC, "373-374"),
     ev("experiments/agenticcapital_production/llm_runner.py", "518-528,2064-2101")],
    "not exercised by the trace (scripted backend; no network); described from the code",
    "Outside the stable API today (`STABILITY.md`); the recipe exists only in docstrings and plan files.")
row(11, "Hosted", "Kevin Vallier's production layer (`experiments/agenticcapital_production`)",
    "The paid-run machinery: one decision interface, an append-only journal written before and after each call, call "
    "caps, the coordinator gate, failure labels and resume.",
    "Experiment code, not framework: Kevin's production code moved into baseAgent's repository unchanged in behaviour "
    "(his migration plan K9, step 3), then pointed at baseAgent's own sealed backends and gates (step 4). The "
    "simulation calls `Decider.decide` for every LLM decision.",
    -1, "pinned as a directory; Kevin's 136 tests were the acceptance gate",
    [ev("experiments/agenticcapital_production/__init__.py", "1-36"), ev(DEC, "92-160"), ev(AC, "60-61,487")],
    "scripted-model run: `Decider.decide` 2,810, `MediatedClient.ask` 2,810",
    "Reusable by other experiments in principle, but not packaged or documented as API; credit it as Kevin's.")
row(12, "Provenance", "Code identity and pins (`identity.py`; `baseagent/checks`)",
    "baseAgent ships manifest and drift checks; the production layer composes a code identity from hashed files.",
    "The experiment uses the production layer's identity: 41 hashed files, a refusal to run paid work on an unverified "
    "or dirty harness, and the identity in every run's first event. `baseagent/checks` (manifest, drift, trace checks) "
    "is not used.",
    1, "the identity is re-verified at every re-pin (v1-v5)",
    [ev(IDN, "22-31,67-84,130-144"), ev(AC, "80,307-308"),
     ev("Projects/AgenticCapital/integration/harness-a12-v5-repin.md", "4")],
    "`identity.compose` runs when the simulation module loads (code-read; it is outside the traced calls); "
    "`baseagent.checks` 0 calls",
    "Two provenance systems exist; document which a new study should use.",
    "Built for paid runs: it refuses to start on an unverified or modified harness, which `baseagent/checks` does not do.")
row(13, "Provenance", "Trace format (`baseagent/trace.py`, `baseagent-trace/v1`)",
    "One language-neutral trace that every port emits and the D3 viewer reads.",
    "The experiment writes its own append-only event stream, hashes it (`stream_sha`) and replays it; it does not emit "
    "`baseagent-trace/v1`.",
    1, "replay of recorded runs; trace hashes",
    [ev(AC, "143-145,313-328,835-852"), ev("baseagent/trace.py", "1-12")],
    "`Trace` 0 calls",
    "An exporter from the event stream to `baseagent-trace/v1` would let the shared viewer show Experiment 1 runs.",
    "The event stream supports exact replay of every recorded decision, which the viewer format was not designed for.")
row(14, "Validity", "Validity gates (`augment/validity.py`: RAN, MOVED, WHY)",
    "Gates for whether an LLM tier ran, moved results beyond seed noise, and beat random and informed controls.",
    "Replaced by the experiment's own, stronger preregistered analysis (power-planned runs, a frozen analysis, bootstrap "
    "intervals, comparator controls).",
    1, "-", [ev(E1 + "analysis/analyze.py", None, "the registered decision procedure")], "0 calls",
    "The experiment shows what a full analysis looks like; the gates are a lighter alternative for exploratory work.",
    "A preregistered confirmatory analysis is the right tool for a paid study.")
row(15, "Confinement", "Runtime confinement (`sandbox/`, Goose harness, WASM guests)",
    "OS sandboxing, the Goose agentic harness and WASM confinement for adversarial, tool-using LLM agents.",
    "Not used, and not needed by this design: the LLM chooses from a computed menu, holds no tools, and every call is "
    "a sealed request through a direct transport. The paper must not claim confinement.",
    0, "-", [ev("augment/backends/openrouter.py", "286-311", "curl transport, no confine-run wrapper"),
             ev("Projects/AgenticCapital/integration/P5-wasm-compatibility.plan.md", "16-21,67-69")],
    "0 calls", "Needed only when LLM agents get tools or code execution.")
row(16, "Sibling", "The CDA package (`models/cda`)",
    "A baseAgent-native CDA: `CDAMarketModel(Model)` with harness, Kevin and call-market institutions, five strategies, "
    "Hayek information treatments as capabilities, and `baseagent-trace/v1` output.",
    "Not used by Experiment 1. It is a port of Kevin's v8 code (commit 84042e9), parity-checked against it (1,200 of "
    "1,200 runs identical per arm), not against v15. It is the most idiomatic baseAgent integration of the CDA.",
    0, "draw-level parity with Kevin's v8 code; golden test against `ZIMarketModel`",
    [ev("models/cda/model.py", "92,122,213-221"), ev("experiments/harness/cda_parity_check.py", "1-30,56-59")],
    "0 calls", "The natural starting point for a scholar's CDA experiment, once re-synced with v15.")
row(17, "Sibling", "WASM worlds and language ports",
    "JS host worlds for the CDA and call market; native ZI-C ports in C, C++, Rust, Julia and Endo.js.",
    "Not used by Experiment 1; they mirror `models/cda`'s harness institution and the plain ZI model.",
    0, "WASM draw-level parity with `models/cda` (20 of 20 seeds per strategy)",
    [ev("wasm/demo/model-hosts.mjs", "505-805"), ev("experiments/harness/wasm_cda_draw_parity.py", "1-16")],
    "0 calls", "They show portability; they are not part of the experiment's evidence.")
row(18, "Formal", "Lean alignment (`HARNESS_ALIGNMENT.md`)",
    "Kevin's machine-checked ZIT theorems, tied to the harness by named citations.",
    "Citation-level: the experiment's own capacity, round-cap and conservation checks mirror formal results, and "
    "`clear_call` and its tests cite Lean names; no automated check links a Lean term to a Python function.",
    1, "kernel-checked proofs; Python mirrors tested",
    [ev("Projects/AgenticCapital/HARNESS_ALIGNMENT.md", "9-72"), ev(AC, "734-749"),
     ev("models/cda/institutions.py", "7-29")],
    "the experiment's formal checks run per period", "A distinctive strength to describe, at its actual (citation) level.")

row(19, "Core", "What a decision may read (the information set)",
    "In baseAgent's design, what an agent may observe is also a granted capability: `models/cda` grants information as "
    "views (`OwnValuationView`, `HistoryView`, `ShoutView`, `OwnQuoteView`).",
    "Decisions are computed by the experiment's driver, which holds the whole model: it reads the best bid and ask and "
    "whether the standing quote is the trader's own, the transaction history (GD, ZIP) and the fill map, directly from "
    "the market object, and renders the LLM's prompt from them. What each strategy may see is specified and tested in the "
    "experiment, not enforced by capabilities.",
    1, "the experiment's golden prompt files and tests fix what each prompt shows",
    [ev(AC, "334-345", "native_book / book_prices read the market object"), ev(AC, "374-377", "zip_available reads _fills"),
     ev(AC, "475-484", "the prompt is rendered from the driver's view"), ev("models/cda/information.py", "81-175", "information as capabilities")],
    "`Market.best_bid_price` and `best_ask_price` 1,486 calls each (control), from the driver",
    "For a study whose claims turn on what agents know, grant information as views, as `models/cda` does.",
    "The information each arm sees is a declared treatment, fixed in the specification and golden files.")
row(20, "Institution", "Period lifecycle and settlement (fill map, `_settle`, book expiry)",
    "The model settles fills and resets the book between periods (`ZIMarketModel.run_period`, `reset_period`).",
    "At each submission the driver snapshots the private fill map; at period end it clears the book by writing "
    "`best_bid` and `best_ask` directly and books every open fill by calling the agents' private `_settle`.",
    2, "the experiment's conservation and ledger checks run every period",
    [ev(AC, "595-600", "pre_fills = dict(mk._fills) on every submission"), ev(AC, "719-726", "book expiry and settlement")],
    "`Run.end_period` 10 (control); `Market.reset_period` 12",
    "Public `settle_open_fills()` and `expire_book()` methods on the market would remove the private access.",
    "End-of-period settlement is the rule that keeps the experiment free of the harness's lost-surplus defect.")

# ---------------------------------------------------------------------------------------------------- decision paths
PATHS = [
    {"id": "plain", "title": "One ZI-C quote (control arm)", "steps": [
        {"who": "experiment", "where": f"{AC}:684", "what": "`m.scheduler.order(m.agents, m.rng)` gives this turn's order",
         "calls": "`RandomActivation.order` 200"},
        {"who": "experiment", "where": f"{AC}:218-219", "what": "the swapped `step()` hands the trader to `Run.agent_step`",
         "calls": "`Run.agent_step` 6,000"},
        {"who": "baseAgent", "where": f"{ZI}:156-157", "what": "`a.cap('market').my_fill()`: was I filled while standing?",
         "calls": "`MarketHandle.my_fill` 3,123"},
        {"who": "experiment", "where": f"{AC}:352-354", "what": "`policy_zi` picks a grid price inside the no-loss range, from market state the driver reads",
         "calls": "`Run.policy_zi` 1,554 (1,551 ZI-C, 3 GD fallbacks)"},
        {"who": "baseAgent", "where": "baseagent/model.py:30-31", "what": "the draw comes from the trader's own `RNGStream`",
         "calls": "`RNGStream.randint` 1,554 (incl. 3 GD fallbacks)"},
        {"who": "baseAgent", "where": f"{ZI}:141-145", "what": "`post_bid` / `post_ask` through the trader's handle",
         "calls": "`MarketHandle.post_bid` 1,519, `post_ask` 1,518"},
        {"who": "baseAgent", "where": f"{ZI}:93-120", "what": "the harness order book matches and executes",
         "calls": "`Market._execute` 86"},
        {"who": "experiment", "where": f"{AC}:572-586,719-726", "what": "the driver checks the transition, then settles and expires at period end",
         "calls": "`Run.end_period` 10"},
    ]},
    {"id": "llm", "title": "One LLM quote (scripted backend)", "steps": [
        {"who": "experiment", "where": f"{AC}:475-484", "what": "`decide_llm` renders the prompt from the menu and book, and hashes it",
         "calls": "`prompts.render` 2,810"},
        {"who": "production layer", "where": f"{DEC}:92-160", "what": "`Decider.decide`: call cap, gate, journal `req` record",
         "calls": "`Decider.decide` 2,810"},
        {"who": "production layer", "where": f"{DEC}:422-427", "what": "`MediatedClient.ask` uses the handle granted to that trader (granted once per trader, 30 in all)",
         "calls": "`MediatedClient.ask` 2,810"},
        {"who": "baseAgent", "where": "augment/manager.py:128-130,255-312", "what": "`ModelAccess.ask` → `CapabilityManager._ask`: revocation, budget, caveats, then the backend",
         "calls": "`ModelAccess.ask` 2,810, `_ask` 2,810"},
        {"who": "backend", "where": "augment/backends/openrouter.py:560-583", "what": "in paid runs, a sealed request to the pinned provider (here a scripted stand-in)",
         "calls": "not traced (no network)"},
        {"who": "baseAgent", "where": "augment/llm_choice.py", "what": "the strict parsers turn the reply into a menu index or none",
         "calls": "`parse_index` 2,810"},
        {"who": "baseAgent", "where": f"{ZI}:141-145", "what": "a usable reply is posted through the trader's handle; an unusable one is a recorded no-quote",
         "calls": "`post_bid` 1,405, `post_ask` 1,405"},
    ]},
]

# ---------------------------------------------------------------------------------------------------- pathway
P = []


ROUTES = [
    {"id": "A", "title": "Route A: replicate or extend Experiment 1",
     "what": "Use `ZIMarketModel` and Experiment 1's driver (`sim/ac_sim.py`) at the pinned tag harness-a12-v5. This is the "
             "published model, with its workarounds; it is the right route for replication and for new arms of the same "
             "study."},
    {"id": "B", "title": "Route B: a new double-auction design",
     "what": "Start from `models/cda` (`CDAMarketModel`), which takes schedules, institutions and strategies as arguments "
             "and grants information as capabilities. Note that it implements Kevin's earlier (v8) semantics, is outside "
             "the stable API, and is not the published model until it is re-synced with v15 (G-07)."},
]


def step(i, title, api, documented, exp1, advice, components):
    P.append(dict(n=i, title=title, api=api, documented=documented, experiment1=exp1, advice=advice, components=components))


step(1, "Get and pin baseAgent",
     "`pip install -e .` from a checkout (Python ≥ 3.11); record the commit or tag your results depend on.",
     "partial: `STABILITY.md` covers versions and the stable API; the root README has no install section",
     "A nested clone at `experiment1/baseAgent`, detached at `harness-a12-v5`, with 41 files hashed into the code identity.",
     "Pin a tag and hash what you depend on; prefer an installed package over a nested clone.", ["C-12"])
step(2, "Build the world: a model that owns the institution",
     "Subclass `Model`; own the market object; take the schedule as a parameter.",
     "yes: `docs/baseAgentForBeginners/for-developers/part-ii-the-base.md`",
     "Re-ran `ZIMarketModel`'s constructor with a replaced `make_schedule` global.",
     "Route A: keep the constructor workaround, which runs the pinned code unchanged. Route B: `CDAMarketModel` takes the "
     "schedule and institution as arguments.", ["C-03", "C-16"])
step(3, "Make every trader a plain agent with a minimal endowment",
     "`Endowment(market=MarketHandle(market, trader), rng=model.rng_substream(aid))`.",
     "yes: the base agent guide and the `zi_traders.py` header",
     "Exactly this, done by the harness: one market handle and one private RNG per trader.",
     "Use as is; it is baseAgent's core contribution and needs no adaptation.", ["C-01", "C-02"])
step(4, "Write strategies as `step()` rules",
     "Subclass the trader and implement `step()`, drawing only from `cap('rng')` and acting only through `cap('market')`.",
     "partial: concepts and examples, no step-by-step guide",
     "Swapped each trader's class for one whose `step()` calls the experiment's strategies (ZI-C, ZI-U, TAKE, ZIP, GD).",
     "Route A: Experiment 1's strategies, as specified and tested there. Route B: `models/cda`'s `make_strategy` hook.", ["C-04", "C-19"])
step(5, "Run periods with explicit rules",
     "`model.run(n)`, or the institution's period loop; state the stop rule and when fills settle.",
     "partial: `Model.run` is documented; period semantics are in model docstrings",
     "Its own period driver, with seven departures from `run_period` (C-06): a 20-turn cap, a capacity stop, settlement "
     "at period end, order expiry, a recorded stop cause, per-submission checks, no LLM tally.",
     "Route A: reuse the driver at the pin; it is written against `ZIMarketModel`'s internals and will not fit "
     "`CDAMarketModel` as is. Route B: `CDAMarketModel`'s own period loop. Either way, state the stop rule and when fills "
     "settle.", ["C-05", "C-06", "C-07", "C-20"])
step(6, "Grant the LLM as a capability",
     "`CapabilityManager(backend).grant(aid, budget=...)` → `Endowment.augmented(model=handle)`.",
     "yes: `augment/README.md` and `STABILITY.md` (public)",
     "Granted per trader through `CapabilityManager`, but held by the run's client in the production layer, not in the endowment.",
     "Put the handle in the endowment, as `LLMTrader` does; use budget and caveats where the design needs them.", ["C-08"])
step(7, "Ask for a choice and handle failure honestly",
     "`augment.llm_choice` (choose an index or a bounded value; strict parsers).",
     "partial: in the README, not in `augment.__all__`, so not stable API",
     "Strict parsers only; an unusable reply is a recorded no-quote, never a substituted default.",
     "Decide between substitution and no-quote before collecting data, and label every outcome.", ["C-09"])
step(8, "Seal the model calls and record provenance",
     "`augment.backends.openrouter` sealed profiles; the uniformity manifest; per-call `Reply.meta`.",
     "no: outside the stable API; documented in docstrings and plan files",
     "Used fully: frozen profiles, pinned providers, per-call seeds, a manifest check, and per-call meta in the journal.",
     "Follow Experiment 1's recipe; this is the part most worth turning into documented API.", ["C-10"])
step(9, "Journal paid runs and cap their cost",
     "`experiments/agenticcapital_production` (Decider, journal, call log, conformance).",
     "no: in the repository, not packaged or documented as API",
     "The production layer, moved into baseAgent from Kevin's code.",
     "Reuse it as a library, credited to Kevin; it needs a README and an entry in `STABILITY.md`.", ["C-11"])
step(10, "Plan seeds, replications and controls",
     "`Model(seed=...)`; per-agent substreams; comparator arms.",
     "partial: no batch runner is documented",
     "Seed blocks in the configuration, power-planned run counts, 1,000-run comparators, and a frozen analysis.",
     "Experiment 1's design is the model to follow; the ABM best-practices audit of the same date lists the checks it "
     "passes.", ["C-02", "C-14"])
step(11, "Record runs so others can replay them",
     "`baseagent-trace/v1` for viewing; an event stream for replay.",
     "yes for the trace format; no for an experiment journal",
     "Its own event stream with a stream hash and a replay mode; no `baseagent-trace/v1`.",
     "Emit both: the event stream for replay and a `baseagent-trace/v1` view for the shared viewer.", ["C-13"])
step(12, "Confine only when the LLM can act beyond a menu",
     "`sandbox/`, the Goose harness, WASM guests.",
     "yes: architecture documents; operator steps",
     "Not used: the LLM picks from a computed menu and holds no tools.",
     "State the threat model; confinement matters when agents get tools or code.", ["C-15"])

# ---------------------------------------------------------------------------------------------------- gaps
G = []


POST = ("After Experiment 1 closes: this changes pinned code, so it needs a re-pin and a new code identity. Verifier: "
        "replaying every recorded run gives identical stream hashes."
        " Superseded on 2026-10-12 by decision D21 (all changes are integrated before the final runs; integration plan, revision 2).")
NOW = "Now: no pinned code changes."


def gap(i, sev, title, finding, recommendation, owner, components, evidence, timing=NOW):
    G.append(dict(id=f"G-{i:02d}", priority=sev, title=title, finding=finding, recommendation=recommendation,
                  owner=owner, components=components, evidence=evidence, timing=timing))


gap(1, "high", "The paper does not name baseAgent",
    "The drafted Methodology section calls the software \"the simulation\" and credits provenance to the Lean proofs; "
    "baseAgent, its market, its capability layer and the pin appear nowhere.",
    "Add a short \"Software\" subsection: the baseAgent tag and commit, what the experiment takes from it (agents and "
    "their authority to act, random streams, the order book, mediated model access, sealed backends), what the study "
    "adds (strategies, the period driver, the event record, the production layer), and where the code lives. A draft is "
    "under \"For the paper\".",
    "Paper authors", ["C-01", "C-07", "C-08", "C-10"],
    [ev("Projects/AgenticCapital/paper/manuscript.Rmd", "67-69,121-123,276-277,332-357")])
gap(2, "high", "What the experiment needs is outside baseAgent's stable API",
    "`STABILITY.md` excludes `models/`, `experiments/`, `augment.backends` and the live LLM paths; `augment.llm_choice` "
    "is not in `augment.__all__`. A scholar following the paper would build on unstable surfaces.",
    "Promote the pieces the pathway needs (the CDA model, `llm_choice`, the sealed backend recipe, the production layer) "
    "into a documented, versioned surface, or state plainly in the paper that they are research code at a pinned tag.",
    "Jim", ["C-07", "C-09", "C-10", "C-11"], [ev("STABILITY.md", "16-45"), ev("augment/__init__.py", "24-31")],
    "Now for the statement in the paper; after Experiment 1 closes for any API promotion. Superseded on 2026-10-12 by decision D21 (all changes are integrated before the final runs; integration plan, revision 2).")
gap(3, "medium", "The run loop is parallel code",
    "The experiment's period driver replaces `run_period`; adopting its settlement, capacity stop and transition check "
    "into the harness is deferred (item 7).",
    "Adopt item 7 as an opt-in driver with the experiment's driver hash as its reference, so a scholar can reuse the "
    "rules instead of copying about 115 lines.",
    "Jim, with Kevin (harness re-pin)", ["C-06"], [ev("Projects/AgenticCapital/integration/kevin-2026-09-30/K4-run-period-item7.plan.md", "4,14-23,49-50")],
    POST)
gap(4, "medium", "Four workarounds stand in for missing hooks",
    "A rebuilt constructor (schedule), a swapped class (strategies), reads of private state (`_fills`, `_settle`) and a "
    "direct book write (expiry).",
    "Add a `schedule=` parameter, a strategy hook, and public `settle_open_fills()` and `expire_book()` to the market "
    "model; each workaround then becomes one documented call.",
    "Jim, with Kevin (re-pin)", ["C-03", "C-04", "C-20"], [ev(AC, "223-235,250-252,719-726")], POST)
gap(5, "medium", "The LLM capability is mediated but not endowed",
    "Every call goes through `CapabilityManager`, one handle per trader, but the handles are held by the run's client in "
    "the production layer, not in the traders' endowments; per-trader budget, caveats and revocation are unused. This "
    "follows the production layer's journal-before-call design.",
    "Document client custody as a supported pattern (now), and describe it accurately in the paper; for new studies, "
    "offer the endowment route that `LLMTrader` shows.",
    "Jim", ["C-08"], [ev(DEC, "361-375,422-427"), ev(ZI, "388-396")])
gap(6, "medium", "Two provenance and record systems",
    "The experiment's code identity and event stream run beside `baseagent/checks` and `baseagent-trace/v1`.",
    "Keep the experiment's identity and event stream, document them as the paid-run path, and add an exporter to "
    "`baseagent-trace/v1` beside them (it reads recorded streams, so it changes nothing pinned).",
    "Jim", ["C-12", "C-13"], [ev(IDN, "22-31"), ev("baseagent/trace.py", "1-12")])
gap(7, "medium", "`models/cda` is the idiomatic CDA, but it is not the experiment's and lags it",
    "It subclasses `Model`, `Market` and `ZITrader` and takes schedules and strategies as arguments, but it was ported "
    "from Kevin's v8 code and checked against v8, not v15.",
    "Re-sync `models/cda` with the v15 driver and re-run the parity check, so the reusable CDA and the published one are "
    "the same model; then drop Route B's v8 caveat.",
    "Jim, with Kevin", ["C-16"], [ev("experiments/harness/cda_parity_check.py", "56-59")],
    "After Experiment 1 closes (it changes `models/cda`, not the pinned files, but its target is the published v15 model). Superseded on 2026-10-12 by decision D21 (all changes are integrated before the final runs; integration plan, revision 2).")
gap(8, "medium", "No tutorial; overloaded terms",
    "There is no walkthrough from install to a ZI-versus-LLM run; \"harness\" means six different things; the "
    "changelog stops at 0.1.0; the experiment README says Python 3.9 while the package needs 3.11.",
    "Write a tutorial that follows this report's pathway; add a glossary entry for each meaning of \"harness\"; record "
    "the `harness-a12` tags in the changelog. The tutorial should follow Route A and Route B of this report's pathway.",
    "Jim", ["C-12"], [ev("CHANGELOG.md", "7-25"), ev(E1 + "README.md", "68")])
gap(9, "low", "The decision protocol's no-substitution mode should be documented",
    "The experiment uses `llm_choice`'s parsers but, by design, not its fail-closed default: substituting the ZI default "
    "would mix ZI behaviour into the LLM treatment. The protocol's documentation describes only the substituting mode.",
    "Document the no-substitution mode and its labels in `augment/README.md` now (it is not a pinned file); bring the "
    "docstring of `augment/llm_choice.py`, which is pinned, into line after the study.", "Jim", ["C-09"],
    [ev("augment/llm_choice.py", "13-16")], "Now for the README; after Experiment 1 closes for the pinned docstring. Superseded on 2026-10-12 by decision D21 (all changes are integrated before the final runs; integration plan, revision 2).")
gap(10, "low", "Confinement and formal ties should be described at their real level",
    "No runtime confinement is used (none is needed for menu choices), and the Lean ties are citation-level.",
    "In the paper, say the LLM is mediated and sealed, not confined; and that formal results are mirrored by tested "
    "checks, not mechanically linked to the code.", "Paper authors", ["C-15", "C-18"],
    [ev("Projects/AgenticCapital/HARNESS_ALIGNMENT.md", "9-72")])

# ---------------------------------------------------------------------------------------------------- paper claims
CLAIMS = {
    "supportable": [
        {"claim": "The market is baseAgent's continuous double auction, used unmodified and pinned by hash: tag "
                  "harness-a12-v5, commit 281a8de, with 41 pinned files from the baseAgent repository (14 framework "
                  "modules, the uniformity manifest and its policy pin, 15 frozen endpoint snapshots, and the study's 10-file "
                  "production layer).",
         "evidence": [ev(IDN, "22-31"), ev("Projects/AgenticCapital/integration/harness-a12-v5-repin.md", "4")],
         "components": ["C-07", "C-12"]},
        {"claim": "Every trader is a baseAgent agent whose authority to act is a handle on the order book bound to "
                  "itself and a private random stream; its decisions are computed by the study's driver from its "
                  "valuation and declared market information.",
         "evidence": [ev(ZI, "380-397")], "components": ["C-01", "C-02"]},
        {"claim": "Every model call is mediated by baseAgent's capability manager through a handle granted for one "
                  "trader and held by the run's client, and is sent as a sealed request whose settings are frozen per model "
                  "and checked against a manifest (the check is described from the code; the trace used a scripted model).",
         "evidence": [ev(DEC, "422-427"), ev("augment/manager.py", "255-312"), ev("augment/backends/openrouter.py", "358-365,510-527")],
         "components": ["C-08", "C-10"]},
        {"claim": "The trading strategies, the period rules and the event record are the study's own code, built on "
                  "baseAgent's agents and market; activation order and every random draw come from baseAgent.",
         "evidence": [ev(AC, "352-514,674-789"), ev(E1 + "sim/test_ac_sim.py", "118-141")],
         "components": ["C-04", "C-05", "C-06"]},
    ],
    "avoid": [
        {"claim": "\"LLM traders are confined\" or \"sandboxed\".",
         "why": "No OS, WASM or Goose confinement is used; calls are mediated and sealed, not confined.", "components": ["C-15"]},
        {"claim": "\"The LLM is part of each trader's endowment\".",
         "why": "The handles are granted per trader but held by the run's client in the production layer.", "components": ["C-08"]},
        {"claim": "\"Traders can see only what their capabilities grant\".",
         "why": "What each arm sees is fixed by the specification and tests, but decisions are computed by a driver that "
                "reads the market directly.", "components": ["C-19"]},
        {"claim": "\"41 framework files are pinned\".",
         "why": "The 41 include endpoint snapshots, the manifest and the production layer; 14 are framework modules.",
         "components": ["C-12"]},
        {"claim": "\"The experiment runs baseAgent's scheduler and run loop\".",
         "why": "It uses the scheduler's order; the loop is its own driver.", "components": ["C-05", "C-06"]},
        {"claim": "\"The CDA package (`models/cda`) is the experiment's market\".",
         "why": "The experiment uses `models/zi_traders.py`; `models/cda` is a parallel port of v8.", "components": ["C-16"]},
        {"claim": "\"The proofs verify the simulation code\".",
         "why": "The ties are named citations mirrored by tested checks; nothing links Lean terms to Python mechanically.",
         "components": ["C-18"]},
    ],
}

# Re-ratings after the review (dated; the review's own `depth` is left as found). Integration plan T3-1 moved Experiment
# 1 onto its 0.2 driver (Projects/AgenticCapital/experiment1/sim/ac_sim02.py); on 2026-10-13 these rows were re-reviewed against it and are native there.
# `depth_now` is the current rating (the plan's regression test reads it); the report shows the review's `depth`.
T31 = "Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/evidence/T3-1-closure-2026-10-13.json"
RERATED = {
    "C-03": "the model is `CDAMarketModel(schedule, ...)`, no constructor rebuild (Projects/AgenticCapital/experiment1/sim/ac_sim02.py:4,15)",
    "C-04": "strategies chosen by name; the model builds the LLM traders, no class swap (Projects/AgenticCapital/experiment1/sim/ac_sim02.py:17)",
    "C-06": "the driver calls `self.model.run(self.periods)` (Projects/AgenticCapital/experiment1/sim/ac_sim02.py:735)",
    "C-08": "endowment custody: each LLM trader holds its own `ModelAccess`; client custody is refused (Projects/AgenticCapital/experiment1/sim/ac_sim02.py:33,399-400)",
    "C-09": "`augment.llm_choice.classify_reply`, the strict parser (Projects/AgenticCapital/experiment1/sim/ac_sim02.py:101,220,495)",
    "C-16": "`baseagent.markets.cda` is the market (Projects/AgenticCapital/experiment1/sim/ac_sim02.py:4,102,104)",
    "C-19": "tier A/B information views granted to the LLM traders, prompts rendered from them only (Projects/AgenticCapital/experiment1/sim/ac_sim02.py:5,28-29,309)",
    "C-20": "fills via `Market.fill_for`, the book via `CDAMarketModel.native_book`, booking via `strategies.settle` (Projects/AgenticCapital/experiment1/sim/ac_sim02.py:20-21,104,324)",
}
for r in M:
    if r["id"] in RERATED:
        r["depth_now"] = 3
        r["rerated"] = {"date": "2026-10-13", "item": "T3-1", "driver": "Projects/AgenticCapital/experiment1/sim/ac_sim02.py", "use": RERATED[r["id"]], "evidence": T31}

for name, obj in (("depth-scale.json", {"schema": "integration-depth/v1", "rule": DEPTH_RULE, "levels": DEPTH}),
                  ("integration-matrix.json", {"schema": "integration-matrix/v1", "date": "2026-10-12", "rows": M}),
                  ("decision-paths.json", {"schema": "integration-paths/v1", "source": "data/runtime-trace.json", "paths": PATHS}),
                  ("pathway.json", {"schema": "integration-pathway/v1", "routes": ROUTES, "steps": P}),
                  ("gaps.json", {"schema": "integration-gaps/v1", "gaps": G}),
                  ("paper-claims.json", {"schema": "integration-claims/v1", **CLAIMS})):
    (D / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
print(len(M), "components;", len(P), "pathway steps;", len(G), "gaps")
