"""A FROZEN scikit-learn `ModelBackend` for the Sugarscape exchange tier's reservation-price (D2) lever.

This is the `nn` trade backend (LLMAgentStrategies Stage B). It is a drop-in `ModelBackend`
(`answer(prompt) -> str`) so it rides the SAME `CapabilityManager` mediation, budget, revocation, and
`decided_by` telemetry as the LLM backend — no second manager, no forked seam (code-hygiene finding).

Design constraints it honours:
  * **Frozen at inference (adversarial C4).** The estimator is trained ONCE (offline, on synthetic data)
    and then only `.predict`ed — deterministic and seed-stable, no online weight updates, so it earns the
    same fail-closed / reproducible standing as the stateless LLM call.
  * **Bounded output.** It returns an INTEGER markup index in `[-steps, +steps]` (clamped), which the
    agent maps to a small multiplier on its own rule MRS. The agent can only nudge its OWN reservation
    within a band; the model still owns matching + settlement + conservation (Invariant I).
  * **Own-state + PUBLIC price only (adversarial C1).** Features are the agent's own MRS/holdings plus the
    PUBLIC per-period average price — never a partner's private state or a pairwise price.
  * **Dependency isolation (code-hygiene HIGH).** scikit-learn / numpy are imported LAZILY here, inside
    the injected backend, so the plain / `rule` model path never transitively imports them.

The prompt encoding is a serialization boundary WE own on both sides: the agent emits a
`FEATURES: mrs=<..> sugar=<..> spice=<..> price=<..>` line (see `TwoGoodSugarAgent.decide_markup`), and
`_parse_features` reads it back. If the line is malformed the backend raises, and the manager fails the
call closed to the agent's deterministic rule MRS.
"""
from __future__ import annotations

import re

# The trade-decision feature wire format — the SINGLE SOURCE OF TRUTH for both the producer
# (`TwoGoodSugarAgent.decide_markup`, which calls `encode_features`) and the consumer (`_parse_features`
# below). Co-locating the f-string and the regex here prevents silent drift: because the seam is
# fail-closed, a mismatch would degrade every `nn` decision to the rule MRS with no crash (code-hygiene
# CH-05). Importing this encoder does NOT pull scikit-learn — that stays lazy inside the factory — so the
# `llm` path may reuse the same format cheaply.
_FEATURE_FMT = "FEATURES: mrs={mrs:.6f} sugar={sugar} spice={spice:.6f} price={price:.6f}"
_FEATURE_RE = re.compile(
    r"mrs=(?P<mrs>-?[\d.eE+]+)\s+sugar=(?P<sugar>-?[\d.eE+]+)\s+"
    r"spice=(?P<spice>-?[\d.eE+]+)\s+price=(?P<price>-?[\d.eE+]+)"
)


def encode_features(mrs: float, sugar: int, spice: float, price: float) -> str:
    """Encode one agent's OWN-state + public-price feature line (the wire format `_parse_features` reads)."""
    return _FEATURE_FMT.format(mrs=mrs, sugar=sugar, spice=spice, price=price)


def _parse_features(prompt: str) -> list[float]:
    m = _FEATURE_RE.search(prompt)
    if m is None:
        raise ValueError("sklearn markup backend: no FEATURES line in prompt")
    return [float(m.group("mrs")), float(m.group("sugar")),
            float(m.group("spice")), float(m.group("price"))]


class SklearnMarkupBackend:
    """A `ModelBackend` wrapping a FROZEN fitted scikit-learn regressor that maps
    `[mrs, sugar, spice, price]` → a bounded integer markup index.

    `answer(prompt)` parses the feature line, predicts, rounds, and clamps to `[-steps, steps]`. It is
    stateless across calls (no fitting at inference), so a run is fully reproducible."""

    __slots__ = ("_model", "_steps")

    def __init__(self, model: object, steps: int = 5) -> None:
        self._model = model
        self._steps = int(steps)

    def answer(self, prompt: str) -> str:
        feats = _parse_features(prompt)
        # numpy only needed to shape the single-row batch; imported lazily with the estimator.
        import numpy as np
        raw = float(self._model.predict(np.asarray([feats], dtype=float))[0])
        v = int(round(raw))
        v = max(-self._steps, min(self._steps, v))
        return str(v)


def _synthetic_training_data(seed: int, steps: int, n_samples: int = 2000):
    """Generate `(features, target-markup)` pairs for a sensible frozen policy: nudge the reservation
    TOWARD the public price. If the market price exceeds your MRS, you may raise your reservation a little
    (positive markup); if it is below, shade down. The target is the log-price gap in markup steps,
    clipped — a simple, economically-legible policy the tiny net can learn. This is a *default* policy for
    a working frozen NN; a bespoke trained model can be injected instead."""
    import numpy as np
    rng = np.random.default_rng(seed)
    mrs = rng.uniform(0.2, 5.0, n_samples)
    sugar = rng.integers(1, 40, n_samples).astype(float)
    spice = rng.uniform(1.0, 40.0, n_samples)
    price = rng.uniform(0.2, 5.0, n_samples)
    # target markup steps: move reservation toward the public price, scale 0.05 per step -> ~20 steps/decade
    gap = np.log(price / mrs)
    target = np.clip(np.round(gap / 0.05), -steps, steps)
    feats = np.stack([mrs, sugar, spice, price], axis=1)
    return feats, target


def default_markup_backend(seed: int = 0, steps: int = 5) -> SklearnMarkupBackend:
    """Train (offline, deterministically) and FREEZE a small MLP markup policy, returning it as a
    `ModelBackend`. Fixed `random_state`/data ⇒ identical weights every construction ⇒ reproducible runs.

    scikit-learn is imported here, inside the injected backend — never at `models/` import time."""
    import warnings

    from sklearn.exceptions import ConvergenceWarning
    from sklearn.neural_network import MLPRegressor  # lazy: only when decisions='nn'

    feats, target = _synthetic_training_data(seed, steps)
    model = MLPRegressor(hidden_layer_sizes=(8,), activation="relu", solver="adam",
                         max_iter=1000, random_state=seed)
    with warnings.catch_warnings():
        # This is a small, deterministic DEFAULT policy net; exact optimizer convergence is not required
        # (its job is a sensible bounded markup, not accuracy). Suppress the expected non-convergence noise.
        warnings.simplefilter("ignore", ConvergenceWarning)
        model.fit(feats, target)
    return SklearnMarkupBackend(model, steps=steps)
