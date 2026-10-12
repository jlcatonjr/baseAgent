"""Trait mutation shared by the framework and its models.

`mutate_boolean` lives here, in baseAgent's core, so that `augment.harness` (the minimal agent harness) and
`models.sugarscape_genetics` can both use it without either importing the other: the framework imports no model, and a
plain model pulls in nothing from `augment` (integration plan item T2-7). Not part of `baseagent.__all__`.
"""
from __future__ import annotations


def mutate_boolean(value: bool, r: float, rng) -> bool:
    """Mutate a Boolean trait: flip with probability `r` (Sugarscape genetics, paper p.9 — 'mutation also occurs with
    a probability of r' for Boolean variables). A no-op, drawing nothing, when `r <= 0`."""
    if r <= 0.0:
        return value
    return (not value) if (rng.random() < r) else value
