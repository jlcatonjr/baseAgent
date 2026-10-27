# Bringing AgenticCapital into conformity with baseAgent's ZI template

*27 October 2026. Status: plan for decision. Nothing in Experiment 1's code, configuration, prompts, specification or
golden files has been changed, and nothing in this plan changes them before Experiment 1 v1.0 is written. Revised after
review by @adversarial and @conflict-auditor (section 7). Release target corrected later the same day: baseAgent's
framework is at 1.0.1 and `main` is 1.1.0.dev0, so there is no "0.3"; the work goes on the local alignment branch
(`BRANCH_PLAN.md`), and its release version is set when the branch is merged.*

## Timing (Kevin's decisions of 27 October 2026)

Kevin agrees that AgenticCapital should align with baseAgent, and wants version 1.0 of the paper written from the
registered Experiment 1 results. The plan is timed accordingly:

- **Experiment 1 keeps the registered prose design.** No hypothesis is re-stated. The paper states what the LLM
  traders were given and names the script design as the next test.
- **The script design goes into the next experiment and the core market.** Script arms for ZI-C and ZI-U can come
  later, registered separately (for example with the replication work).
- **Kevin's features to keep in any aligned design:**
  - a stated objective and payoff;
  - accurate market rules wherever a design states them;
  - Tier B's computed consequences as a treatment of their own (Q4, C7);
  - an unusable reply recorded as no quote, never replaced by the ZI draw.
- **Script-design reply format:** a price, checked against the menu. Experiment 1 keeps the index; the paper reports the
  upper bound on prices misread as indices.

So the plan has a freeze phase while v1.0 is written, framework work that does not touch Experiment 1's pin, and
alignment of the next experiment after v1.0.

## 1. What is being compared

**Experiment 1's model** is its 0.2 driver, `sim/ac_sim02.py`, run on configuration v20 with baseAgent v0.2.7 (commit
`c0ee551`, pinned by wheel hash in `plan/T5-1-APPROVED-v20.json`). It runs on baseAgent's `cda` market package plus its
own driver:
- `baseagent/markets/cda`: `CDAMarketModel` with the `kevin_cda` institution, the strategies, the information views
  and Kevin's prompt renderer;
- the `Market` and `MarketHandle` classes from `baseagent/markets/zi_traders.py`;
- the production layer `baseagent/production`.

Integration plan item T3-1 moved it there (closed 13 October). The 0.1 driver `sim/ac_sim.py`, with its pinned clone
and its own strategies, is kept only for the v0.1.0 record.

**baseAgent's ZI template** is `baseagent/markets/zi_traders.py`: `Market`, `MarketHandle`, `ZITrader`, `LLMTrader`,
`ZIMarketModel`, `make_schedule`, `run_period` and `run_simulation`.

The two share only `Market`, `MarketHandle`, the `ZITrader` base class and the scheduler. Experiment 1's period
loop (`_period_kevin` in `cda/model.py`), quote mirror, strategies, information views and LLM seam are `cda` or driver
code, not template code. Since the v0.2.7 pin, the market package on `main` has changed only comment lines.
`ac_sim02.py` has changed only its documentation, its default configuration and a helper for the decisions-only model's
profile (`git diff c0ee551 HEAD`).

## 2. Feature comparison

The enumerations behind this table were made from source by two read-only reviews; they cite every line. Their
recorded claims were not re-run, except the two checks marked *run here*. In the last column:
- **Shared**: the same code;
- **Template fix**: a defect or gap in `zi_traders.py` worth fixing in place;
- **→ general market**: Experiment 1's feature belongs in baseAgent's general market (`cda`), not in `zi_traders.py`,
  which stays the minimal plain-agent reference. Plain agents must pay nothing for features they do not use (the
  project goal), so the recorders, ledgers, strategies, views and production layer stay out of the minimal model;
- **Parameter**: both are legitimate, so the difference becomes a declared setting of the general market.

### A. Agents and population

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Base agent, aid, endowment-only access | `ZITrader` subclasses (`CDATrader`, `Exp1LLMTrader`) | `ZITrader`, `LLMTrader` | Shared |
| Population | 15 buyers, 15 sellers; three worlds (symmetric, steep, lopsided) within 10–110 | 20 buyers valued 200 to 10, 20 sellers costing 10 to 200, fixed | Parameter: the template takes a schedule argument (`make_schedule` is fixed today) |
| Mixed populations | Arms homogeneous (`llm_agents=True`, no draw) | `llm_agents` fraction draws a Bernoulli on the model's main stream | Template fix: draw membership from an off-sequence substream, as the harness switch already does |
| Scheduler | `RandomActivation`, a fresh shuffle each turn | Same | Shared |
| Lineage | None | None | Not in scope (section 4, phase 3) |

### B. Endowment and capabilities

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Market handle, private RNG substream | `MarketHandle` plus `rng_substream(aid)` | Same | Shared |
| Information as capabilities | Tier A and B views minted as capabilities (`cda/information.py`) | None; the LLM prompt reads the handle directly | → general market (already in `cda`); template fix: the template's LLM prompt reads only its own value and range |
| Model access | Per-trader `ModelAccess` in the endowment (`endowment_custody`), budget 100 successful calls | `CapabilityManager.grant` per trader, optional budget, built with `Endowment(**caps)` | → general market (production layer); template fix: a finite budget by default |
| Decision seam | `decide` capability bound to one trader (`Exp1Decision`) | None; the trader calls `request_value` itself | → general market |
| Public event feed | `ShoutFeed` for learning strategies | None | → general market (already in `cda`) |

### C. Order book and matching

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Book, crossing, standing-price rule, strict improvement, clearing on trade | `Market.submit_bid`/`submit_ask` | Same | Shared |
| Quote mirror and statuses (crossed, taken, cleared, displaced, standing, ignored, expired) | `cda/market.py` | None | → general market (already in `cda`) |
| End-of-period expiry | Explicit, recorded | Implicit in `reset_period` | → general market |
| A resting order's fill | Booked on the owner's next turn, or at period end | Booked on the owner's next activation; a fill not booked when the period resets is wiped with `_fills` | Template fix, opt-in: book at period end (at the `max_ticks` cap the template can drop a trade from a trader's surplus) |
| Transition check on every submission | In the driver | None | → general market (already in the driver; move to `cda` tests) |

### D. Period and run structure

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Turn limit | 20 turns | 200 ticks | Parameter |
| Quiet stop | 8 tradeless turns with an empty book | Same rule, but it cannot fire while any trader is active, because ZI traders post every tick and only a trade empties the book. *Run here:* every period of seeds 0–2 ran 200 ticks, with 16 to 20 traders still active | Template fix, opt-in. `kevin_cda` has the same rule (`cda/model.py:339-343`); there its 20-turn cap bounds the period. `max_ticks` already is a turn cap |
| Capacity cap Q | Stops at the Q-th trade (capped cells) | None | → general market (already in `cda`) |
| Periods | 5 per run | `run_simulation` default 25 | Parameter |
| Period reset; learning state carried over | Yes | Reset only (no learning strategies) | Shared, plus F |

### E. Price space and legality

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Prices | Grid 10–110, step 5 (step 1 in two cells) | All integers | Parameter: grid step, with 1 as the integer case |
| ZI-C range | Buyer `[10, value]`, seller `[cost, 110]` | Buyer `[1, value]`, seller `[cost, 200]` | Parameter: floor and ceiling |
| ZI-U | `[10, 110]` for both roles | Absent | → general market |
| Legality | By the menu; the market accepts any integer; violations checked afterwards | By construction for ZI; by `request_value`'s range for LLM; the market checks nothing | Shared (both rely on the menu or range); keep the after-the-fact check (C) |

### F. Decision rules

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| ZI-C | A uniform menu index (`ZIC.quote`) | `rng.randint` on the integer range | Shared rule, different price space (E) |
| ZI-U, TAKE, ZIP, GD | Present (`cda/strategies.py`) | Absent | → general market (already in `cda`) |
| Minimal harness switch | Not used | `uses_harness`, with an identical (placebo) draw | Keep in the template; not used by the experiments |

### G. LLM decision seam

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Prompt | Kevin's prose prompt: persona, objective and payoff, rules, menu; Tier B adds the book and computed consequences | One line: role, best bid and ask, ceiling, integer range; no value, payoff or objective | Both change. Template: adopt the script design with a stated objective and payoff (Kevin's features). Next experiment: the script design, with Tier B's consequences kept as a separate treatment |
| Reply | Menu index | Integer price in range | Script design: a price checked against the menu (Kevin's decision 3) |
| Unusable reply | No quote, reason recorded | Replaced by the ZI draw (`request_value` substitutes; no-quote mode exists on `request_choice` only) | Template fix: no quote (Kevin's feature) |
| Effect on the trader's stream | LLM traders never draw | A fallback draws, so the stream depends on how the model answered | Fixed by the no-quote rule |
| Mediation | Production decider: journal before every call, call cap, retries, coordinator gate, sealed profile | Manager grant; no journal | → general market (production layer) |
| Reasoning handling | A reply reporting reasoning sets the run aside and reruns the seed | None | → general market (production layer) |

### H. Economy dynamics

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Wealth | A ledger from 100, plus surplus; constrains nothing | None (per-period surplus only) | → general market (already in `cda`) |
| Rent, exit, entry, lineage, reproduction | Off (`rent` 0 and `reproduction` false; not implemented) | Not implemented | Neither has them. `HARNESS_ALIGNMENT.md` §1 requires them for the population theorems; phase 3 |
| Capacity Q | Active per cell | None | See D |

### I. Observation and records

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Event stream and trace hash | The v15 stream (start, pstart, turn, opp, book, pend, end), SHA-256 of the canonical JSON | None; `run_period` returns prices | → general market (already in `cda`) |
| Measures | Efficiency, price error, alpha, spread, take and claim measures, violations, and others | Efficiency, mean prices, trades per period | → general market |
| LLM telemetry | `decided_by`, reasons, journal | `decided_by`, `fallback_rate`, `assert_llm_ran` | Both kept |

### J. Reproducibility and identity

| Feature | Experiment 1 (0.2) | ZI template | Direction |
|---|---|---|---|
| Seeding | Model stream for turn order; one substream per trader | Same | Shared |
| Code identity, paid-run gate, replay, resumption | Composed identity, approval artifact, replay of recorded replies, journal resumption | None | → general market (production layer) |
| Stale comment | — | `zi_traders.py:361-363` still says substreams are keyed on `hash((seed, aid))`; `model.py` keys them on a stable string | Template fix |

### What the comparison shows

Experiment 1 runs on baseAgent's `cda` package and its own driver. It shares only `Market`, `MarketHandle`, the
`ZITrader` base and the scheduler with `zi_traders.py`. Most remaining differences are features Experiment 1 has and the
template lacks, and they already live in baseAgent (`cda`, the information views, the production layer). The template
also lacks two features Kevin wants kept: no quote on an unusable reply, and a stated objective and payoff. The
recommended reading of conformity is:
1. `CDAMarketModel` is baseAgent's general market, and `zi_traders.py` stays the minimal plain-agent reference
   (section 6, item 2);
2. fix the template's defects in place, opt-in where they change outputs;
3. move the next experiment onto the script design on the general market;
4. leave Experiment 1 v1.0 untouched.

## 3. Defects found in the template

Each of these is worth fixing whatever the experiments do:

1. **The quiet stop cannot fire** while a ZI trader is active, so every period runs 200 ticks (*run here*, seeds 0–2).
2. **An unbooked fill is wiped at period reset**, so a resting order filled late in a period can be lost from its
   owner's surplus. This is derived from the code; it has not been run.
3. **`LLMTrader` substitutes the ZI draw** for an unusable reply, mixing the rule into the LLM arm. The
   `augment/llm_choice.py` module docstring (lines 19-24) warns against this.
4. **`LLMTrader`'s prompt states no value, payoff or objective.**
5. **Fractional LLM membership draws on the main stream**, so the activation order depends on the share of LLM traders.
6. **A stale comment** on substream keying (`zi_traders.py:361-363`).

## 4. Plan

### Phase 0: freeze while v1.0 is written (now until the v1.0 results are recorded)

- Change nothing that Experiment 1's identity covers: `sim/`, `config/`, `spec/`, golden files, and the v0.2.7 wheel and
  commit.
- Paid runs refuse any framework but the hash-pinned 0.2.7 wheel (`require_paid_v02`). Unpaid replays, analyses and D7
  control-run checks default to the checkout (`ac_sim02.py:89-92`), so they must set `EXP1_FRAMEWORK=installed` in
  `.venv-exp1` when run from the alignment worktree; the main checkout stays on `main`. `Exp1LLMTrader` subclasses `LLMTrader` (`ac_sim02.py:317`), so phase 1
  changes to `Market`, `ZITrader` or `LLMTrader` must be opt-in, so that Experiment 1's control trace hashes and
  replays still reproduce on the alignment branch. Framework work goes on that one local branch (`BRANCH_PLAN.md`), not on `main` and not on the 0.2 line.
- For Kevin's paper (his items, not changed here):
  - the statement of what the LLM traders were given;
  - the price-misread upper bound;
  - the erratum candidate in section 5.
- D9 holds: LLM-arm records stay unread on this side until John and Kevin release them.

### Phase 1: template upgrades on the alignment branch (can start now; merged only when Jim and Kevin say so, after v1.0)

| Step | Work | Acceptance |
|---|---|---|
| 1.1 | `request_value` gets the no-substitution mode; `LLMTrader` gains an opt-in no-quote setting, made the default for new code only in the release that merges the branch, never for `Exp1LLMTrader`, which overrides `step` | Tests: no draw on the trader's stream after an unusable reply; `decided_by` "none" with the reason; Experiment 1's replay unchanged |
| 1.2 | Script-design renderer as a framework facility (from `exploratory/script_prompt_battery/script_prompt.py`): source extraction, declared transformations asserted, a hole, a stated objective and payoff, a price reply checked against the menu | Golden prompts per rule and role; a test that the transformations are the only differences from the source |
| 1.3 | `LLMTrader` uses 1.2 by default; the current one-line prompt is kept only as a named legacy option | The prompt states value, payoff and objective (Kevin's feature) |
| 1.4 | A named `period_rules` option, default off: a quiet stop that can fire, and end-of-period booking. `cda`'s `harness` institution changes in lockstep. The `kevin_cda` rule is not copied, because it has the same dead quiet stop | `tests/test_cda_model.py:30-37` passes unchanged at the default; a deterministic test reproduces section 3 item 2 at the `max_ticks` cap, and the option fixes it |
| 1.5 | Documentation: `CDAMarketModel` is the general market (schedule, grid, floor and ceiling, strategies, institutions, recorder, ledger) and `zi_traders.py` the minimal reference; a guide maps each `zi_traders.py` feature to its `cda` setting | Decision 2 recorded |
| 1.6 | LLM membership from an off-sequence substream, opt-in (it changes draws for fractional shares); fix the stale comment | Activation order is independent of the LLM share when set; default outputs unchanged |

If Jim prefers `zi_traders.py` to absorb the general features instead (decision 2), the general features of step 1.5 become
parameters added to it, each off by default, with a cost test for plain runs.

### Phase 2: the next experiment on the aligned template (after v1.0)

- Registered separately, with its own screens, planning pilot, seed blocks and reserve. It is never pooled with
  Experiment 1.
- Candidate arms (registration timing per Kevin; for example with the replication work):
  - ZI-C and ZI-U script arms (price reply, stated objective and payoff, no quote on an unusable reply) against their
    rules;
  - Tier B's computed consequences kept as a treatment of their own, so that Q4 and C7 can be re-tested;
  - where a design states market rules, the rules stated accurately (Kevin's feature).
- Reuse from Experiment 1: the production layer, the identity and approval gates, the comprehension and screening
  procedures. The screens are re-run on the new prompts; the prose screens do not transfer.
- The open validity items from the script proposal (`experiment1/proposals/SCRIPT_PROMPT_PROPOSAL_2026-10-27.md`,
  section 4) become pre-registration items: the information criterion, contamination probe, comprehension gate,
  position diagnostic and token-based cost.

### Phase 3: the evolutionary layer (separate decision)

Rent, exit, entry, lineage and a bankroll (`HARNESS_ALIGNMENT.md` §1) exist in no baseAgent market and in no plan
item. The population theorems have no market harness until they are built. This is a framework feature for later
experiments, not a conformity gap in Experiment 1, which runs with rent 0 and no reproduction.

### The exploratory script-prompt battery

The basic script prompt is ready (`experiment1/exploratory/script_prompt_battery/`), outside Experiment 1's identity
and results. A small battery can run during phase 0 without touching v1.0. Its comparison with the prose LLM arms
waits for the v1.0 release under D9; until then it can be compared with the ZI rule's known uniform draw and with
control runs. The battery creates no Experiment 1 record, but if it used Experiment 1's model, worlds and menus it would
show Jim evidence close to the unreleased LLM arms. Whether that is acceptable before release is for John and Kevin
under D9 (section 6, item 4).

## 5. For Kevin's v1.0 (no change made here)

- **Erratum candidate.** Spec Part A, A5 (line 582) says "Paid runs set no per-trader budget". Configurations v16,
  v18 and v20 set `trader_budget_paid` to 100 for the 0.2 driver, and the production layer requires it
  (`check_trader_budget`).
- **Kevin's misread-count script.** It is on Kevin's machine. It goes to `main` through Kevin's session, or into the local
  alignment branch only through Jim (`BRANCH_PLAN.md` section 2); the branch is not pushed.

## 6. Decisions needed

1. Jim: approve the phase structure and its timing.
2. Jim, with Kevin: whether the template becomes `CDAMarketModel` with `zi_traders.py` as one configuration, or
   `zi_traders.py` absorbs the features (phase 1).
3. Jim: the script design's open items, decisions 0, 2 and 3 of the script proposal (the hole reading, the information
   criterion, and the transformation list as implemented in `script_prompt.py` (T1–T4), which supersedes the
   proposal's section 3.1 list), before step 1.2.
4. Jim, with John and Kevin under D9: whether to run the exploratory battery now, on which model, worlds and menus, at
   what size and spend cap, or after the v1.0 release.

## Decided (Jim, 27 October 2026, in session)

- **Phases:** approved as written.
- **General market:** `CDAMarketModel` (`cda`) is baseAgent's general market; `zi_traders.py` stays the minimal
  plain-agent reference, with only its defects fixed (section 3).
- **Script design: the model runs the script.** The rule's draw stays in the code unchanged, and the reply is the price
  the script returns, checked against the menu (Kevin's decision 3). This replaces the proposal's `DECISION` hole.
- **The RNG tool, switchable on and off:** it is the non-LLM agents' own tool, imported, not reimplemented. The model
  may call `rng_randint(a, b)`, which runs `trader.cap('rng').randint(a, b)` on the trader's own substream: baseAgent's
  shared CPython MT19937 generator, specified for every port in `docs/specs/rng-cpython-mt19937.spec.md`. Only the
  bounds check and the result's format are added. Checked offline: on the 30 symmetric-world traders under
  `kevin_cda`, the tool and the ZI-C rule drew identical prices in 1,500 of 1,500 draws.
- **The branch:** `BRANCH_PLAN.md`.

## 7. Changes after review

- The freeze now covers unpaid replays and analyses, which load the checkout by default, and requires every phase 1
  change to `Market`, `ZITrader` or `LLMTrader` to be opt-in (@adversarial).
- The shared code is stated exactly: four pieces, not the whole model (@adversarial).
- The direction column no longer moves Experiment 1's machinery into `zi_traders.py`. `cda` is recommended as the
  general market and `zi_traders.py` stays minimal, in keeping with the project goal that plain agents pay nothing for
  unused features (@adversarial).
- The template defect fixes are opt-in behind `period_rules`, keep the `harness` golden test passing, and do not copy
  `kevin_cda`'s identical quiet-stop rule (@adversarial).
- The battery's D9 question is put to John and Kevin; the phase 2 arms are candidates, registered when Kevin decides
  (@adversarial).
- The `llm_choice` warning is attributed to its module, and the transformation list is the implemented one
  (@conflict-auditor).
