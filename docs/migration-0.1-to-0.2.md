# Migrating a model or experiment from baseAgent 0.1 to 0.2

Status: 2026-10-12, for `0.2.0`. Integration plan item T2-9
(`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/PLAN.md`). This guide will be revised at
the 0.2.0 release (T3-3).

This guide is for a scholar who built a study on baseAgent 0.1 the way AgenticCapital's Experiment 1 did: a driver
around `models/zi_traders.py`, with the market and the model-access layer imported from a pinned checkout. For each
0.1 pattern it gives what the pattern was, why it was needed, what replaces it in 0.2, a short example, and its
deprecation status.

**Every example in this guide is run by `tests/test_migration_examples.py`**, offline, with scripted backends only.
That test also checks that every `file:line` this guide cites exists.

## 1. Before you start: versions and identity

- **0.1 is a commit, not a string.** The annotated tag `v0.1.0` is commit `281a8de`, the same commit as
  `harness-a12-v5`, the code behind Experiment 1's existing record (`CHANGELOG.md`, `[0.1.0]`).
- **The version string is not the identity.** `harness-a12-v1` (`06fdbc7`) predates `baseagent/_version.py`, and
  `harness-a12-v2` to `harness-a12-v5` all report `0.1.0` though their code differs. Name a 0.1 tree by its commit,
  or by Experiment 1's code identity (the hashes of the files in `HARNESS_FILES`,
  `baseagent/production/identity.py:23-30`, `baseagent/production/identity.py:35-36`), never by `__version__`. The
  same holds for 0.2: `main` reported `0.2.0.dev0` at every development commit before the 0.2.0 release; name a tree by its commit, not its version string.
- **`release/0.1` is frozen except for documentation and security fixes.** Nothing on it changes a pinned file, so
  the code identity of a 0.1 study stays reproducible. Run 0.1 studies, and reproduce 0.1 records, from `v0.1.0`
  (`docs/tutorials/zi-vs-llm-on-baseagent.md`, Route A).
- **Pinned files may change on 0.2.** The in-suite pin guards are scoped to the 0.1 line: they skip when
  `__version__` does not start with `0.1` (`tests/test_harness_pin_guard.py:16`, `tests/test_harness_pin_guard.py:30`;
  `tests/test_failure_labels.py:374`). On `release/0.1`, CI checks every pinned path against `v0.1.0`
  (`.github/workflows/tests.yml:77-100`). So far 0.2 has changed `augment/llm_choice.py` (T2-6),
  `augment/harness.py` (T2-7), and `augment/manager.py` and the production layer (T2-5). The ZI-traders market moved
  to `baseagent/markets/zi_traders.py` (T2-8) with its 0.1 behaviour unchanged; `models/zi_traders.py` is now an alias
  shim.
- **Moving changes your code identity.** A study that moves to 0.2 gets a new code identity and must record that as a
  new configuration version, as Experiment 1 will (plan items T3-1 and T5-1; decision D21). Its 0.1 runs stay
  attached to `v0.1.0` and are never relabelled.
- **Packaged names (T2-8).** The 0.2 replacements below are packaged: the markets as `baseagent.markets.zi_traders`
  and `baseagent.markets.cda.*` (`model`, `strategies`, `market`, `information`, `exp1_prompt`, `v15`), and the
  production layer as `baseagent.production.*` (`decider`, `journal`, `identity`, ...); the decision protocol stays
  `augment.llm_choice`. This guide uses the packaged names. The old checkout paths `models.zi_traders`, `models.cda.*`
  and `experiments.agenticcapital_production.*` are deprecated aliases that resolve to the same module objects
  (`baseagent/_alias.py`); they are not in the wheel.

## 2. The four 0.1 workarounds

The integration review of 2026-10-12 (gap G-04; matrix rows C-03, C-04 and C-20) found four workarounds in
Experiment 1's driver, `Projects/AgenticCapital/experiment1/sim/ac_sim.py`, which is unchanged between `v0.1.0` and
the 0.2 base. Each reaches baseAgent through a door the design did not offer, because 0.1 had no public one.

| | 0.1 workaround | Where (0.1 driver) | 0.2 replacement | Status |
|---|---|---|---|---|
| W1 | The constructor rebuild: `market_model` re-runs `ZIMarketModel.__init__` with `make_schedule` swapped in its globals | `Projects/AgenticCapital/experiment1/sim/ac_sim.py:223-235` | `CDAMarketModel((values, costs), ...)`; Experiment 1's market: `baseagent.markets.cda.v15.run` | deprecated in 0.2 |
| W2 | The class swap: each trader's `__class__` becomes a run-bound `RunTrader` whose `step()` calls the driver | `Projects/AgenticCapital/experiment1/sim/ac_sim.py:213-219`, `Projects/AgenticCapital/experiment1/sim/ac_sim.py:250-252` | `strategies=`, `strategy_params=`; LLM traders: `llm_agents=`, `backend=`, `llm_agent_cls=` | deprecated in 0.2 |
| W3 | Private reads: `market._fills` and the agents' `_settle` | `Projects/AgenticCapital/experiment1/sim/ac_sim.py:376-377`, `Projects/AgenticCapital/experiment1/sim/ac_sim.py:595-620`, `Projects/AgenticCapital/experiment1/sim/ac_sim.py:641` | `Market.fill_for`, `MarketHandle.my_fill`, `baseagent.markets.cda.strategies.settle` | deprecated in 0.2 |
| W4 | The direct book write at period end: `mk.best_bid = None; mk.best_ask = None`, then settling open fills | `Projects/AgenticCapital/experiment1/sim/ac_sim.py:719-726` | `institution="kevin_cda"` does both; driving it yourself: `ObservedMarket.expire_standing(clear_book=True)` | deprecated in 0.2 |

### W1. The constructor rebuild

- **What it was.** `ZIMarketModel` reads its supply and demand schedule from the module-level `make_schedule()`.
  Experiment 1 needs its own worlds, so `market_model` builds a copy of the constructor's function with a globals
  dictionary in which `make_schedule` returns the world's values and costs
  (`Projects/AgenticCapital/experiment1/sim/ac_sim.py:223-235`).
- **Why it was needed.** 0.1 had no `schedule=` parameter. Patching the module global would have been seen by any
  concurrent construction; rebuilding the function keeps the harness's constructor code and draws unchanged.
- **0.2.** `CDAMarketModel` takes the schedule, and every v15 period rule, as arguments
  (`baseagent/markets/cda/model.py:114`). For Experiment 1's exact market, `baseagent.markets.cda.v15.run(world, arm, Q, seed, grid_step)`
  builds it with the v15 parameters and returns the v15 event stream (`baseagent/markets/cda/v15.py:51`).

```python
from baseagent.markets.cda.model import CDAMarketModel

m = CDAMarketModel((values, costs), institution="kevin_cda", seed=7,
                   grid_low=10, grid_step=5, turns=20, quiescence=8, initial_wealth=100)
# traders are built buyers first, then sellers, as in 0.1, so per-trader random streams match

from baseagent.markets.cda import v15
events = v15.run("symmetric", "ZI-C", None, 1)   # Experiment 1's v15 market, one control run
```

### W2. The class swap

- **What it was.** After construction, every trader's class is replaced by a per-run subclass, `RunTrader`, whose
  `step()` hands the trader to the driver's `agent_step`; the five strategies and the LLM decision are the driver's
  own code (`Projects/AgenticCapital/experiment1/sim/ac_sim.py:213-219`,
  `Projects/AgenticCapital/experiment1/sim/ac_sim.py:250-252`).
- **Why it was needed.** 0.1's `ZITrader` has one rule (ZI-C) and no strategy hook.
- **0.2, rule-based strategies.** `CDAMarketModel` builds each trader with its strategy: `strategies=` is one name for
  all traders or one name per trader (buyers first), from ZI-C, ZI-U, TAKE, ZIP and GD, and `strategy_params=` sets
  ZIP's parameters and learning mode. T2-2 brought them to the v15 specification
  (`docs/specs/cda-v15.spec.md`, §6).

```python
mix = ["ZIP"] * 15 + ["GD"] * 15                       # buyers ZIP, sellers GD
m = CDAMarketModel((values, costs), institution="kevin_cda", strategies=mix, seed=3,
                   grid_low=10, strategy_params={"ZIP": {"learning": "posted"}})
```

- **0.2, LLM traders.** Pass the trader class to the constructor (`llm_agent_cls=`); the model grants each LLM
  trader its model handle in its endowment (`baseagent/markets/cda/model.py:211`, `baseagent/markets/cda/model.py:223`) and mints the
  information views you name (below). The example renders Experiment 1's prompt from the trader's views and records
  an unusable reply as a no-quote. It is a sketch of what T3-1's trader will do, not Experiment 1's 0.2 driver.

```python
from augment.llm_choice import NO_QUOTE, request_choice
from baseagent.markets.cda.exp1_prompt import render_prompt
from baseagent.markets.cda.strategies import settle
from baseagent.markets.zi_traders import LLMTrader

class Exp1LLMTrader(LLMTrader):
    __slots__ = ()
    READS_EXP1_VIEWS = True          # declares that it renders with render_prompt

    def step(self):
        self.decided_by = None
        if not self.active:
            return
        market = self.cap("market")
        fill = market.my_fill()
        if fill is not None:         # a standing quote was hit: book it on this turn
            settle(self, fill)
            return
        text, options = render_prompt(self)
        choice = request_choice(self.cap("model"), options, prompt=text, on_unusable=NO_QUOTE)
        self.decided_by, self.decide_reason = choice.decided_by, choice.reason
        if choice.value is None:     # unusable reply: a no-quote, nothing substituted
            return
        res = market.post_bid(choice.value) if self.role == "buyer" else market.post_ask(choice.value)
        if res is not None:
            settle(self, res)

m = CDAMarketModel((values, costs), institution="kevin_cda", seed=4, grid_low=10,
                   information="exp1:B", llm_agents=True, backend=backend,
                   llm_agent_cls=Exp1LLMTrader, llm_budget=50)
```

- **Not yet covered.** 0.2.0 has no public hook for a sixth, new rule-based strategy: `make_strategy` knows
  the five names only. Propose a new strategy for `baseagent/markets/cda/strategies.py` rather than swapping
  classes.

### W3. Private reads of the fill map and `_settle`

- **What it was.** The driver reads `market._fills` to check whether a trader may still quote (ZIP) and to check each
  submission's transition, and calls the agents' private `_settle` to book a trade
  (`Projects/AgenticCapital/experiment1/sim/ac_sim.py:376-377`,
  `Projects/AgenticCapital/experiment1/sim/ac_sim.py:595-620`, `Projects/AgenticCapital/experiment1/sim/ac_sim.py:641`).
- **Why it was needed.** The driver, not the trader, ran each turn (W2), so it needed the trader's and the market's
  private state.
- **0.2.** The model side reads a fill through `Market.fill_for(agent)` (`baseagent/markets/zi_traders.py:86-87`); a trader reads
  its own through its handle, `cap("market").my_fill()`. Booking goes through `baseagent.markets.cda.strategies.settle(trader,
  price)` (`baseagent/markets/cda/strategies.py:61-65`), the one place in `baseagent/markets/cda` that reaches `_settle`. The quote and
  trade mirror the driver kept itself is now the market's (`ObservedMarket.quotes`, `.trades`), and the transition
  of every submission is in the event stream (`opp` events, field `o`; spec §8).

```python
assert buyer.cap("market").post_bid(100) is None       # stands
assert seller.cap("market").post_ask(90) == 100        # crosses at the standing bid
assert m.market.fill_for(buyer) == 100 == buyer.cap("market").my_fill()
settle(seller, 100)
```

### W4. The direct book write at period end

- **What it was.** At period end the driver clears the book by assigning `mk.best_bid = None; mk.best_ask = None`, then
  books every open fill through `_fills` and `_settle` (`Projects/AgenticCapital/experiment1/sim/ac_sim.py:719-726`).
- **Why it was needed.** The harness book resets only at the next period's start, and 0.1's `run_period` has no
  end-of-period settlement. Settling every open fill is the rule that keeps Experiment 1 free of the harness's
  lost-surplus defect.
- **0.2.** `institution="kevin_cda"` does both at period end (`baseagent/markets/cda/model.py:294`,
  `baseagent/markets/cda/model.py:331`): standing quotes expire, the book is cleared, every open fill is booked, and the stop
  cause (`turn_limit`, `quiet` or `capacity`) is recorded in `period_records` and in the `pend` event. A study that
  drives its own periods calls `ObservedMarket.expire_standing(clear_book=True)` (`baseagent/markets/cda/market.py:103`) instead
  of writing the book.

```python
m = CDAMarketModel((values, costs), institution="kevin_cda", seed=5, grid_low=10)
m.run(3)
assert m.market.best_bid is None and m.market.best_ask is None
print([r["stop"] for r in m.period_records])

# driving a period yourself
expired = m.market.expire_standing(clear_book=True)    # in place of mk.best_bid = None
for a in m.agents:                                      # in place of mk._fills / a._settle
    f = m.market.fill_for(a)
    if f is not None and a.active:
        settle(a, f)
```

## 3. Other 0.1 patterns, and what replaces them

These are not workarounds in the review's sense (they use baseAgent where it is, or replace it with the study's own
code), but a study that moves to 0.2 should move them too.

| 0.1 pattern (review row) | 0.2 replacement | Plan item |
|---|---|---|
| The driver's own period loop (C-06): `Run.run_period` / `end_period`, `Projects/AgenticCapital/experiment1/sim/ac_sim.py:674-726` | `CDAMarketModel.run(periods)` / `run_period()` under `kevin_cda`: turn cap, quiescence and capacity stops, settlement and expiry, the stop cause | T2-1 |
| The driver reads the market for decisions and prompts (C-19): `native_book`, `book_prices`, `decide_llm`, `Projects/AgenticCapital/experiment1/sim/ac_sim.py:336-343`, `Projects/AgenticCapital/experiment1/sim/ac_sim.py:475-488` | Granted, read-only views: `information="exp1:A"` or `"exp1:B"` (`baseagent/markets/cda/information.py:391`), and `baseagent.markets.cda.exp1_prompt.render_prompt` (`baseagent/markets/cda/exp1_prompt.py:77`), which raises `CapabilityError` for an input the trader was not granted | T2-4 |
| The study's own event stream and hash (C-13): `stream_sha`, `Projects/AgenticCapital/experiment1/sim/ac_sim.py:143-145` | `CDAMarketModel(recorder=...)` emits the v15 stream (spec §8; `kevin_cda` only); `v15.canonical_sha` and `v15.recorded_sha`; `trace()` gives a `baseagent-trace/v1` view; recorded 0.1 streams export with `experiments/harness/exp1_trace_export.py` | T2-3, T1-3 |
| `classify_reply` written in the study (C-09): `Projects/AgenticCapital/experiment1/sim/ac_sim.py:148-167` | `augment.llm_choice.classify_reply` and `request_choice(..., on_unusable=NO_QUOTE)` (`augment/llm_choice.py:119-122`): same outcomes (`empty`, `out_of_range`, `unparseable`) | T2-6 |
| Client custody of model handles (C-08): `MediatedClient` (`baseagent/production/decider.py:443`) | Endowment custody: `endowment_custody(backend, profile, budget=...)` (`baseagent/production/decider.py:619`); or, without the production layer, `CDAMarketModel(llm_agents=..., backend=..., llm_budget=...)` | T2-5 |
| `from models.sugarscape_genetics import mutate_boolean` | `from baseagent.mutation import mutate_boolean`; the old path re-exports it (`models/sugarscape_genetics.py:25`) | T2-7 |

**The information set.** Under `"none"` (the default) a trader holds no view, and the renderer refuses. Tier A grants
`own_valuation` and `rules`; tier B adds `book`, `own_quote_flags` and `trade_count`. The renderer is Kevin Vallier's
`prompts.py`, loaded by hash (`baseagent/markets/cda/exp1_prompt.py:37`), and T2-4's tests show its prompts are byte-identical to
`decide_llm`'s.

```python
from baseagent.markets.cda import exp1_prompt
m = CDAMarketModel((values, costs), institution="kevin_cda", seed=1, grid_low=10, information="exp1:B")
text, options = exp1_prompt.render_prompt(m.agents[0])
```

**The decision protocol.** Experiment 1 wrapped the strict parsers so that an unusable reply is a recorded no-quote,
not the ZI default. 0.2 makes that a named mode of the protocol; the default mode still substitutes.

```python
from augment.llm_choice import NO_QUOTE, classify_reply, request_choice
classify_reply("9", 5)                      # (None, "out_of_range")
ch = request_choice(handle, [10, 15, 20], prompt=text, on_unusable=NO_QUOTE)
# ch.value is None, ch.decided_by == "none", ch.reason == "unparseable" for a reply such as "seven"
```

**Model-access custody.** In 0.1 the production layer's `MediatedClient` held one handle per trader. In 0.2 each
augmented trader holds its own `ModelAccess` in its endowment; the client holds only the seal's view and asks through
the trader's handle, journaling each request before the call. A finite per-trader budget is required, or an
opt-out whose reason the journal records. The equivalence check is
`experiments/harness/t25_custody_equivalence.py`: scripted-run journals equal v0.1.0's once `wall`, `latency_ms` and
the code identity are removed.

```python
from baseagent.production import decider as DC   # after the simulation is bound
client, manager = DC.endowment_custody(backend, profile, budget=5)  # the driver keeps the manager (revocation)
client.attach_run(run)          # the one-shot grant into each endowment (the decider calls this when the run attaches)
```

## 4. Checking that the move changed nothing

A study that moves should show that its 0.2 runs are the 0.1 runs. For Experiment 1's market the checks exist:

- **The conformance runner** `experiments/harness/cda_v15_conformance.py` checks `baseagent.markets.cda` at both conformance
  levels of the v15 specification (§10): replay (every saved stream gives the same canonical hash) and draw level
  (every control run hashes to its recorded `trace_sha` once `start.code` is the recorded identity). On the 0.2 base
  it reported zero mismatches over 44,000 control runs and 132 saved streams at commit `da59d8f` (T2-10 evidence,
  `Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/evidence/T2-10-cda-reproduces-record.json`).
- **The replay oracle** `experiments/harness/exp1_replay_oracle.py` (T0-3) checks any candidate tree with Experiment
  1's layout against the record; it builds `v0.1.0` as the reference in a scratch directory. Its inputs are
  restricted to the control record (decision D9).
- **A spot check without the record.** The specification's vectors carry the run parameters and expected hashes, so
  one saved stream can be checked without opening a results file:

```python
import json
from baseagent.markets.cda import v15
V = json.load(open("docs/specs/cda-v15-vectors/vectors.json"))
s = V["saved_streams"][0]
ev = v15.run(s["world"], s["arm"], s["Q"], s["seed"], s["grid_step"])
assert v15.canonical_sha(ev) == s["canonical_sha"]
assert v15.recorded_sha(ev, V["recorded_code_identity"]) == s["trace_sha"]
```

For a model of your own, follow the same pattern: record the canonical stream and its hash at 0.1, re-run the same
seeds on 0.2, and compare the hashes with the code identity removed.

## 5. Deprecation policy for the 0.1 workarounds

**Proposed for Jim's decision; not yet adopted.**

1. **Supported, deprecated in 0.2.** W1 to W4, the 0.1 driver's `classify_reply` wrapper and client custody
   (`MediatedClient`) keep working in 0.2: the ZI-traders market moved to `baseagent/markets/zi_traders.py` (the
   `models/zi_traders.py` alias shim reaches it) with its 0.1 behaviour unchanged, so `ZIMarketModel`'s constructor
   globals, `Market._fills`, `ZITrader._settle` and direct writes to `Market.best_bid` behave as in 0.1.
   New code should not use them. 0.2 adds no runtime warning; this guide is the deprecation notice.
2. **Removal no earlier than 0.3, decided by Jim.** None of them is removed in any 0.2 release. A removal is
   announced in `CHANGELOG.md` at least one minor release before it takes effect.
3. **Formally internal already.** `_fills` and `_settle` are underscore names, and `models/` and `experiments/` are
   outside `STABILITY.md`'s public surface, so 0.x owes them no compatibility. The policy keeps them anyway because a
   published record depends on them.
4. **Old import paths stay as shims.** `models.sugarscape_genetics.mutate_boolean` (T2-7) and the paths T2-8
   moved (`models.zi_traders`, `models.cda.*`, `experiments.agenticcapital_production.*`) remain importable at least
   through 0.2; their removal follows rule 2.
5. **0.1 stays reproducible regardless.** `v0.1.0` and `release/0.1` never change behaviour, so a 0.1 record can always
   be reproduced there, whatever 0.3 removes.

## 6. Checklist

1. Pin the 0.1 study by commit (`281a8de`) and keep its records attached to it.
2. Replace W1 to W4 with the constructor arguments and public calls above.
3. Grant every input a decision reads as a view; let the renderer refuse what is not granted.
4. Choose the decision protocol's mode explicitly (`SUBSTITUTE` or `NO_QUOTE`) and record it.
5. Put model handles in the endowments, with a finite per-trader budget.
6. Re-run your seeds on 0.2 and compare hashes with the code identity removed (section 4).
7. Record the move as a new configuration version with the new code identity.
