"""`baseagent.markets` — the double-auction market, packaged (baseAgent 0.2, plan item T2-8).

* `baseagent.markets.zi_traders`: the zero-intelligence traders market (Gode and Sunder's ZI-C/ZI-U on a continuous
  double auction; `Market`, `MarketHandle`, `ZITrader`, `LLMTrader`, `ZIMarketModel`, `competitive_equilibrium`).
* `baseagent.markets.cda`: the reusable double auction (`CDAMarketModel`), its strategies (ZI-C, ZI-U, TAKE, ZIP, GD),
  information views granted as capabilities, Experiment 1's prompt renderer from those views (`exp1_prompt`) and the
  v15 market (`v15`, against `docs/specs/cda-v15.spec.md`).

The public names are listed in `STABILITY.md`. Before 0.2 these lived in the checkout as `models.zi_traders` and
`models.cda`; those paths remain as aliases in a checkout (`baseagent/_alias.py`). There is deliberately no top-level
`models` package (STABILITY.md, the PEP 420 note).
"""
__all__ = ["cda", "zi_traders"]
