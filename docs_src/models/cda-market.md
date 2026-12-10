# CDA market

## The question

The [zero-intelligence traders](zi-traders.md) model fixes one schedule, one institution and one strategy. The CDA
market varies all three, and adds an information treatment, so one can ask how efficiency and prices depend on the
market's rules and on how traders choose prices. It is also the market of Experiment 1, whose v15 version is specified
in `docs/specs/cda-v15.spec.md`.

## How it works

`CDAMarketModel` is in `baseagent/markets/cda/model.py`. It reuses the ZI traders' `MarketHandle`, `ZITrader`,
`make_schedule` and `competitive_equilibrium`. The default schedule is `make_schedule()`.

**Institutions.**

- `"harness"`: the ZI traders' period, step for step. With the same schedule, all ZI-C traders and the same seed, its
  transactions are byte-identical to `ZIMarketModel`.
- `"kevin_cda"`: a port of Experiment 1's CDA variant. <!-- source: the variant is Kevin Vallier's --> Prices come from a grid menu; a period has a fixed number of
  quote turns, stops early when quiet or when an optional capacity `Q` is reached, and at the end expires standing
  quotes and books late fills.
- `"call"`: a uniform-price call market. Each trader submits one sealed quote per period, and the market clears the
  breakeven prefix at one price weighted by `k`.

A posted-offer institution is deferred and refused.

**Strategies.** `ZI-C`, `ZI-U`, `TAKE`, `ZIP` and `GD`, one name for all traders or one per trader. The strategies are
ported from the Experiment 1 simulation, and their docstring lists the declared deviations from the
published versions. <!-- source: the Experiment 1 simulation is Kevin Vallier's --> `ZIP` and `GD` learn from public market events and are refused under the call market.

**The agents.** Under `"harness"` a ZI-C trader is the plain `ZITrader`. Otherwise a trader is a `CDATrader`: the same
trader plus a strategy object, its legal price range and its price menu, which the model sets at construction. Every
trader is endowed with `market` (a `MarketHandle` bound to it) and its own `rng`. A ZIP or GD trader also gets `feed`, a
`ShoutFeed`: it can subscribe one listener to public events and read the public event log, and it learns no trader's
identity or valuation. An information treatment (`information=...`, default `"none"`) may add further views to the
endowment.

**The schedule.** `run_period()` runs one period under the chosen institution and records its trades, prices and
efficiency (gains over the maximum surplus); `run(periods)` runs several. `efficiency()` is the mean per-period
efficiency. `trace()` returns a `baseagent-trace/v1` document with one frame per period.

## What each agent is granted

--8<-- "docs_src/models/_generated/cda-market-grants.md"

## Parameters

--8<-- "docs_src/models/_generated/cda-market-params.md"

## Run it

```python
--8<-- "docs_src/snippets/models/cda-market.py"
```

Output (Python 3.11 and 3.12 print the same):

```text
harness   ZI-C  efficiency = 0.9516
kevin_cda ZI-C  efficiency = 0.9396
call      ZI-C  efficiency = 0.4092
kevin_cda ZIP   efficiency = 0.9484
ZIP trader 0 holds: Endowment(feed, market, rng)
```

**Endo.js.** The v15 market is in `ports/endojs/cda_v15/`. Its README gives:

```bash
node ports/endojs/cda_v15/check_rng_vectors.mjs   # RNG vectors
python3 experiments/harness/cda_v15_port_conformance.py --port endojs --per-cell 3   # fast subset
python3 experiments/harness/cda_v15_port_conformance.py --port endojs                # all runs
```

**Other ports.** Each has a `cda_v15/` directory with its own README.

```bash
bash ports/c/cda_v15/build.sh                                          # C
bash ports/cpp/cda_v15/build.sh                                        # C++
cargo build --release --offline --manifest-path ports/rust/cda_v15/Cargo.toml   # Rust
julia --startup-file=no ports/julia/cda_v15/rng_check.jl               # Julia
python3 experiments/harness/cda_v15_port_conformance.py --port <c|cpp|julia> --build
```

## Results you can check

From the run above: the default schedule (`make_schedule()`), seed 0, 25 periods, every other parameter at its default.

| Institution | Strategy | Mean per-period efficiency |
|---|---|---|
| `harness` | ZI-C | 0.9516 |
| `kevin_cda` | ZI-C | 0.9396 |
| `call` | ZI-C | 0.4092 |
| `kevin_cda` | ZIP | 0.9484 |

The `harness` figure equals the ZI traders' efficiency at seed 0 and 25 periods (0.9516), as the byte-identity claim
predicts. These runs use the 40-trader ZI schedule, not Experiment 1's 15-by-15 worlds.

## Research material

This market has no formal citation here. See the
[v15 specification](https://github.com/jlcatonjr/baseAgent/blob/main/docs/specs/cda-v15.spec.md), which fixes the
parameters, worlds, strategies, event stream and conformance levels.

The CDA market has no view in the explorer.
