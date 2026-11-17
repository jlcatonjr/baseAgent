"""`baseagent.markets.cda.v15`: Experiment 1's v15 market on `CDAMarketModel` (plan items T2-1 to T2-3).

`run(world, arm, Q, seed, grid_step=5)` builds `CDAMarketModel(institution="kevin_cda")` with the v15 parameters
(docs/specs/cda-v15.spec.md §2) and returns its event stream (§8). The stream's `start` event carries `code=None`; the
canonical hash (`canonical_sha`) and the recorded-identity hash (`recorded_sha`, with Experiment 1's recorded code
identity substituted) are the two comparisons the specification defines. Conformance is checked against the record
by tests/test_cda_v15_conformance.py (the 132 saved streams) and by experiments/harness/cda_v15_conformance.py (all
44,000 control runs, at draw level).
"""

# Provenance (kept out of the public docs, which name roles only: P09):
# the market's design is decision D14 (integration plan items T2-1 to T2-3).
from __future__ import annotations

import hashlib
import json

from .model import CDAMarketModel
from .strategies import ZIP_PUBLISHED

PERIODS, TURNS, QUIESCENCE, GRID_LOW, INITIAL_WEALTH = 5, 20, 8, 10, 100
#: The v15 worlds (docs/specs/cda-v15.spec.md, "Worlds"): name -> (15 buyer values, 15 seller costs), in that order.
WORLDS = {
    "symmetric": ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
                  [10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108]),
    "steep": ([110, 95, 80, 65, 50, 47, 44, 41, 38, 35, 32, 29, 26, 23, 20],
              [10, 25, 40, 55, 70, 73, 76, 79, 82, 85, 88, 91, 94, 97, 100]),
    "lopsided": ([110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12],
                 [10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38]),
}
ZIP_TUNED = {"beta_lo": 0.09931934366455454, "beta_hi": 0.15430917194595967, "gamma_lo": 0.09410636327257658,
             "gamma_hi": 0.1420406940239633, "m_lo": 0.025620849224528078, "m_hi": 0.11793171767758118,
             "cr": 0.03461330719729248, "ca": 4.2764120994758725}
#: The control arms as resolved in the record's start events (label, policy, unconstrained, ZIP's settings).
ARMS = {
    "ZI-C": {"policy": "zi", "unconstrained": False},
    "ZI-U": {"policy": "zi", "unconstrained": True},
    "TAKE": {"policy": "take", "unconstrained": False},
    "ZIP": {"policy": "zip", "unconstrained": False, "zip_params": ZIP_PUBLISHED, "zip_learning": "latent"},
    "ZIP-posted": {"policy": "zip", "unconstrained": False, "zip_params": ZIP_PUBLISHED, "zip_learning": "posted"},
    "ZIP-tuned": {"policy": "zip", "unconstrained": False, "zip_params": ZIP_TUNED, "zip_learning": "latent"},
    "GD": {"policy": "gd", "unconstrained": False},
}
_STRATEGY = {"zi": None, "take": "TAKE", "zip": "ZIP", "gd": "GD"}
_ENC = json.JSONEncoder(sort_keys=True, separators=(",", ":"))


def resolve_arm(label: str) -> dict:
    """The control arm `label` (a key of `ARMS`) as a run records it: a fresh copy of its settings with `label` added.
    Raises `KeyError` for an unknown label."""
    spec = dict(ARMS[label], label=label)
    if "zip_params" in spec:
        spec["zip_params"] = dict(spec["zip_params"])
    return spec


def run(world: str, arm: str, Q: int | None, seed: int, grid_step: int = 5) -> list[dict]:
    """One v15 run: the event stream, with `start.code` set to None."""
    spec = resolve_arm(arm)
    values, costs = WORLDS[world]
    name = _STRATEGY[spec["policy"]] or ("ZI-U" if spec["unconstrained"] else "ZI-C")
    params = {"ZIP": {"params": spec["zip_params"], "learning": spec["zip_learning"]}} if name == "ZIP" else None
    events: list[dict] = []

    def record(kind: str, fields: dict) -> None:
        events.append({"e": len(events), "k": kind, **fields})

    m = CDAMarketModel((values, costs), institution="kevin_cda", strategies=name, strategy_params=params, seed=seed,
                       grid_low=GRID_LOW, grid_step=grid_step, turns=TURNS, quiescence=QUIESCENCE, Q=Q,
                       initial_wealth=INITIAL_WEALTH, recorder=record)
    record("start", {"world": world, "arm": spec, "Q": Q, "seed": seed, "periods": PERIODS, "grid_step": grid_step,
                     "descending": False, "code": None})
    m.run(PERIODS)
    return events


def canonical_sha(events: list[dict]) -> str:
    """The canonical hash (spec §8): the stream with `start.code` set to null."""
    ev = list(events)
    ev[0] = dict(ev[0], code=None)
    return hashlib.sha256(_ENC.encode(ev).encode()).hexdigest()


def recorded_sha(events: list[dict], code: dict) -> str:
    """The recorded-identity hash (spec §8): `start.code` set to the identity recorded with the controls."""
    ev = list(events)
    ev[0] = dict(ev[0], code=code)
    return hashlib.sha256(_ENC.encode(ev).encode()).hexdigest()
