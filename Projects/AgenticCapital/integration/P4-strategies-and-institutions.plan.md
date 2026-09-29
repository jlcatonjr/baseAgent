# P4 — Kevin's CDA, strategies and the call auction as reusable Python models

- **Parent:** `00-metaplan.md` · **Branch:** `ac-p4-models` · **Status:** MERGED to `main` 2026-09-29 (plan REVISED v3 (second `@conflict-auditor` pass applied)) (after `@adversarial` and
  `@conflict-auditor`, 2026-09-29)
- **Language:** Python (operator directive: Kevin's language). **`models/zi_traders.py` is not edited.**

## 1. Why the first draft was wrong, briefly

ZIP and GD learn from **every market event** (other traders' shouts, and whether each was accepted, rejected
or displaced), not only on their own turn; Kevin's code tracks a quote lifecycle the harness `Market` lacks
(`ac_sim.py` `zip_event`, `gd_window`, `submit`, `end_period`). `ZIMarketModel.__init__` hard-codes
`make_schedule()` and its equilibrium (`zi_traders.py:334, 345`), so a subclass cannot take a schedule by
overriding trader construction alone. And the institution the operator asked for is **Kevin's CDA variant**,
which differs from `run_period` (grid, menus, turns, capacity stop, late-fill booking).

## 2. Model core (`models/cda/`, new package)

- `market.py` — `ObservedMarket(Market)`: overrides `submit_bid`/`submit_ask` to emit a public shout event
  `(qid, side, price, outcome ∈ {accepted, standing, displaced, rejected}, period, turn)`, keeps a quote
  lifecycle mirror (displacement and end-of-period expiry mark quotes rejected), and never exposes identities
  or valuations in events. In an oral double auction all shouts are public.
- `capabilities.py` — `ShoutFeed` capability: delivers public events to subscribed learners (ZIP, GD).
- `model.py` — `CDAMarketModel(Model)`: its own `__init__` (no monkeypatching) that takes
  `schedule` (values, costs), `institution` (§3), `strategies` (a per-trader strategy mix), `information`
  (P3 treatment, default `"none"`), `seed`; **Composition (same sentence in metaplan, P3, P4):** P4 step 1 ships `CDAMarketModel(information="none")` with a hook that calls `models.cda.information.mint(model, trader, treatment)`; P3 owns `information.py` only and never edits `model.py`. P4 records the treatment in trace metadata; reuses `Market` pieces, `MarketHandle`, `ZITrader`,
  `competitive_equilibrium` and `RandomActivation` from `zi_traders.py`; ports `run_period`.
- **Golden test:** with `institution="harness"`, the symmetric `make_schedule()`, all ZI-C and the same seed,
  transactions are byte-identical to `ZIMarketModel` (proves the port did not drift).

## 3. Institutions

| Variant | Definition | Source |
|---|---|---|
| `harness` | today's `run_period` semantics | `zi_traders.py:422` |
| `kevin_cda` | price grid (step and points from config), buyer menus `[c_min, value]` and seller menus `[cost, v_max]`, ZI draws as a uniform menu index, a fixed number of quote turns (20), first-come-first-served stop at capacity `Q`, end-of-period booking of late fills | `experiment1_v8.json`; `ac_sim.py` period driver |
| `call` | call market: sort bids descending and asks ascending, clear the **breakeven prefix**, truncate at `Q` (default `None` = no truncation), price `p* = k·bid_(m) + (1−k)·ask_(m)` on the marginal pair with `k = 1/2`; owners carried through the sort, ties broken in population order; pay exactly the owners who cleared | `HARNESS_ALIGNMENT.md` §1–2; Lean `ZITCallAuction`, `ZITOwnedProfits` |

Posted offer: **deferred** (Kevin built none; it is on the Vernon Smith menu, and it would double P5 work).

## 4. Strategies (`models/cda/strategies.py`)

Ported from Kevin's code with attribution (Kevin Vallier, commit `84042e9`): `ZI-C` (harness), `ZI-U`, `TAKE`,
`ZIP` (published and tuned parameters as configuration), `GD`. Each acts through `MarketHandle` and, for ZIP and
GD, learns through `ShoutFeed`. Declared deviations are written in the module docstring, e.g. GD's belief is
evaluated on grid points (Gjerstad and Dickhaut use a cubic spline), and ZI-U's draw range follows Kevin's
`[c_min, v_max]`, not Gode and Sunder's `[1, ceiling]`.

## 5. Parity with Kevin's implementation

- **Draw-level parity (preferred):** in a scratch copy of `experiment1/` with a non-git copy of the harness at
  `experiment1/baseAgent` (Kevin's module hashes harness files and reads git HEAD at import; a non-git fixture
  copy yields HEAD `None`, which fixture runs allow — verify before relying on it), construct Kevin's
  `Run(world, arm, Q, seed)` and ours with the same world, arm and seed, and require identical event streams
  for ZI-C, ZI-U and TAKE, and identical quotes for ZIP and GD, reproducing Kevin's draw order (ZIP
  initialization draws three per trader; `zip_event` draws from each trader's stream, interleaved with quotes).
- **Fallback:** efficiency means within Kevin's reported 95% intervals in `controls_v8.json` for matching
  `world|arm|Q` cells, over the same seed count. The report states which parity each arm achieved.

## 6. Outputs

- Traces in `baseagent-trace/v1` (`baseagent/trace.py`).
- Registry rows (after P2 adds `prompt_regime`). `CDA-W1` stays `build`: the model and its LLM tier exist, but
  the harness runner does not yet run the cell.
- Citations through `@reference-manager` into `Projects/AgenticCapital/references/bibliography.bib`, none from
  memory: Gode and Sunder 1993; Cliff 1997 (an HP Labs technical report, HPL-97-91 — primary but not
  peer-reviewed, flagged as such); Gjerstad and Dickhaut 1998. Kevin's config labels its ZIP "published"
  parameters "BSE reference parameters [verify]"; they are reported as Kevin's, not Cliff's, until verified.

## 7. Verification

Golden test (§2); draw-level or statistical parity (§5); call-auction tests against the rule in §3 (prefix
count, `Q` truncation, k-price, owner allocation, and each cleared owner's profits summing to the aggregate,
mirroring `ownedProfits_sum_eq_callProfits`); no-loss constraints where defined; ZIP margin direction; GD
belief monotonicity on the grid; seeds reproducible.

## 8. Steps

| # | Step | Depends |
|---|---|---|
| 1 | `ObservedMarket`, `ShoutFeed`, `CDAMarketModel` with `harness` variant + golden test | — |
| 2 | `kevin_cda` variant | 1 |
| 3 | Strategies ZI-U, TAKE, ZIP, GD | 1 |
| 4 | Parity harness (draw-level, fallback statistical) | 2, 3, P1 |
| 5 | `call` institution + rule tests | 1 |
| 6 | Traces, registry rows (after P2 merged), citations via `@reference-manager` | 1–5, P2 |
| 7 | `@code-hygiene`; merge | all |
