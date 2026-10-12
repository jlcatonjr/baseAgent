"""`baseagent.markets.cda` — Kevin Vallier's CDA variant, strategies and a call market as reusable baseAgent models (P4).

Modules: `market` (ObservedMarket, ShoutEvent), `capabilities` (ShoutFeed), `strategies` (CDATrader; ZI-C, ZI-U,
TAKE, ZIP, GD), `institutions` (clear_call), `model` (CDAMarketModel), `information` (the P3
information hook; a stub until P3 lands), `v15` (Experiment 1's v15 market: `run` returns the v15 event stream;
docs/specs/cda-v15.spec.md). `baseagent/markets/zi_traders.py` is reused by import and never edited.
"""
import baseagent.markets  # noqa: F401  (the parent package, named so that a static import reader reaches it)
from .model import CDAMarketModel  # noqa: F401

__all__ = ["CDAMarketModel"]
