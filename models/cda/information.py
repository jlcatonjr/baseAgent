"""Information-treatment hook for `CDAMarketModel` — **minimal stub shipped by P4; P3 replaces this file.**

Composition (same sentence in the metaplan, P3 and P4): P4 step 1 ships `CDAMarketModel(information="none")`
with a hook that calls `models.cda.information.mint(model, trader, treatment)`; P3 owns `information.py` only and
never edits `model.py`.

This stub defines the contract P3 must keep: `mint` is called once per trader at construction, after the trader's
base endowment (market handle, RNG, optional ShoutFeed) is granted, and returns a mapping of extra capabilities
(name -> capability) that the model adds to the trader's endowment. It must consume no random draws (P3's placebo
check). Under `"none"` it grants nothing; the other treatments are P3's (`HistoryView`, `OwnQuoteView`,
`ScheduleView`) and raise `NotImplementedError` here.
"""
from __future__ import annotations

TREATMENTS = ("none", "private", "complete")


def mint(model, trader, treatment: str) -> dict:
    """Capabilities to add to `trader`'s endowment under `treatment` (stub: nothing under "none")."""
    if treatment == "none":
        return {}
    if treatment in TREATMENTS:
        raise NotImplementedError(
            f"information treatment {treatment!r} is implemented by P3 (models/cda/information.py); "
            "this P4 stub supports only 'none'")
    raise ValueError(f"unknown information treatment {treatment!r}; expected one of {TREATMENTS}")
