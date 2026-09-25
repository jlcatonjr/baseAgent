"""augment/llm_params.py — the provider-keyed MUTATABLE LLM-PARAMETER registry (reproduction GA/RL tier).

Purpose. When an LLM-augmented agent reproduces under the GA/RL tier, its child may inherit and MUTATE a
subset of the *sampling* parameters of the LLM behind its `model` capability (temperature, top_p, …).
Which parameters exist — and their legal ranges — depend on the selected `(provider, model)`. This module
is the single source of truth for that: the descriptors, the mutation/clamp operators, and the strict
`egress_safe` allowlist that decides *which fields are even eligible*.

What this module is, and is NOT (POLA + the confused-deputy guard, per the reproduction report §7 and the
`@adversarial` finding 3):

  * It is **pure data + pure functions**. It imports only stdlib. It holds **no backend reference**, opens
    **no network connection**, reads/writes **no environment or config**, and performs **no egress**. It
    cannot, by construction, talk to a provider.
  * The **MODEL** (never the child, never the agent) calls `to_call_kwargs(...)` and writes the returned
    sampling kwargs into a PER-CALL recipe/env copy at the already-mediated `ModelAccess.ask` seam
    (`augment.manager`). This module only *computes the values*; applying them stays behind the existing
    fail-closed capability boundary.
  * **`egress_safe` guards field IDENTITY, which range-clamping cannot.** A mutated value is
    agent-influenced data steering a privileged egress the agent cannot make itself — the textbook
    confused-deputy shape. Clamping bounds a NUMBER; it does nothing about a field like `stop`, `system`,
    `logit_bias`, or a provider routing key that could carry free text or redirect the call. So only
    fields in the pinned `SAMPLING_ONLY_FIELDS` allowlist may ever be marked `egress_safe=True`, and only
    `egress_safe=True` descriptors are ever returned as mutatable. `assert_schema_ok()` enforces this and
    is called at import — a mis-declared registry fails LOUD, at load, not silently at run time.
  * **Fail-closed.** An unknown `(provider, model)` yields an EMPTY mutatable set (no defaults, no
    fallback provider), so a typo or an unregistered model disables mutation rather than guessing.

CALLER CONTRACT (REQUIRED — this module cannot enforce it; the wiring step and its `@security` review must).
`to_call_kwargs` hands back a plain dict of clamped numbers. The confused-deputy closure is only real if the
MODEL merges it into a **fresh per-call copy** of the recipe/env at the `augment.manager` / `ModelAccess.ask`
seam and NEVER into a shared or persistent recipe, so one child's mutated sampling cannot bleed into another
agent's calls or outlive the call. Applying these kwargs is out of scope here and is a gated obligation of
the model-side wiring (see `tmp/by-week/2026-W38/llm-param-mutation-registry.plan.md`); a test at that step
must prove per-call isolation.

KNOWN NON-EGRESS INFLUENCE CHANNEL (documented, not a leak). `egress_safe` stops free-text/routing fields; it
does NOT stop a child from mutating a numeric sampler toward a degenerate regime — e.g. `temperature→0` or
`top_k→1` force near-greedy/deterministic decoding. That is not an egress and not a confused deputy; it is a
reproduction-fitness / output-shaping vector. If a downstream consumer mis-trusts near-deterministic output,
that is the consumer's boundary to defend. Flagged so the GA/RL tier monitors it; not clamped away here
because `temperature=0` is a legitimate setting.

Honest ceiling. In Python the capability boundary is discipline, not unforgeability (see `augment/README`).
This module raises the bar it *can* raise — field-identity allowlisting and load-time schema validation —
and leaves the unforgeable-boundary work to the SES/WASM/OS layer stack, exactly as the S1/S2/S10 tiers do.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping, Tuple


# --------------------------------------------------------------------------------------------------
# The pinned allowlist: the ONLY field names that may ever be exposed as mutatable. Every name here is a
# pure SAMPLING control — it changes how tokens are drawn, never what text is sent, where the call is
# routed, or when it stops on a string. Adding a name here is a SECURITY change (schema review required).
# --------------------------------------------------------------------------------------------------
SAMPLING_ONLY_FIELDS: frozenset[str] = frozenset({
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "typical_p",
    "repeat_penalty",
    "frequency_penalty",
    "presence_penalty",
})

# Field names that are DELIBERATELY excluded and must NEVER be added to a descriptor as mutatable. Listed
# explicitly so a future editor sees the intent, not just an absence. These can carry free text or steer
# routing/termination — not sampling — and are outside the confused-deputy-safe envelope.
_FORBIDDEN_FIELDS: frozenset[str] = frozenset({
    "stop", "system", "prompt", "logit_bias", "grammar", "response_format",
    "tools", "tool_choice", "provider", "model", "route", "transforms", "seed",
})


@dataclass(frozen=True)
class ParamDescriptor:
    """One mutatable sampling parameter for a given `(provider, model)`.

    `kind` ∈ {"continuous", "integer"}; continuous params mutate multiplicatively-symmetric-in-log when
    `log=True` (matching `sugarscape_genetics.mutate_continuous`), additively otherwise. `lo`/`hi` are the
    inclusive legal bounds every mutation/clamp respects. `egress_safe` MUST be True for a descriptor to be
    returned as mutatable, and its `name` MUST be in `SAMPLING_ONLY_FIELDS` (checked by `assert_schema_ok`).
    """

    name: str
    kind: str
    lo: float
    hi: float
    default: float
    log: bool = False
    egress_safe: bool = False

    def clamp(self, value: float) -> float:
        v = max(self.lo, min(self.hi, value))
        return int(round(v)) if self.kind == "integer" else float(v)


# --------------------------------------------------------------------------------------------------
# The registry. Keyed by (provider, model) EXACTLY as `GOOSE_PROVIDER` / `GOOSE_MODEL` name them
# (`augment/live_goose.py`, `augment/backends/*`). Only sampling fields the provider actually accepts are
# listed, and each is `egress_safe=True` (they are all in the allowlist). Anything else is simply absent.
# --------------------------------------------------------------------------------------------------
# OpenRouter continuous, cliff-free sampling set, shared by every keyed OpenRouter model. `top_k` is
# omitted (see note below): OpenRouter's top_k=0 "disabled" cliff breaks smooth integer mutation.
_OPENROUTER_CONTINUOUS: Tuple[ParamDescriptor, ...] = (
    ParamDescriptor("temperature", "continuous", 0.0, 2.0, 0.8, log=False, egress_safe=True),
    ParamDescriptor("top_p", "continuous", 0.0, 1.0, 0.9, log=False, egress_safe=True),
    ParamDescriptor("frequency_penalty", "continuous", -2.0, 2.0, 0.0, log=False, egress_safe=True),
    ParamDescriptor("presence_penalty", "continuous", -2.0, 2.0, 0.0, log=False, egress_safe=True),
)

MUTATABLE_LLM_PARAMS: Dict[Tuple[str, str], Tuple[ParamDescriptor, ...]] = {
    # Local Ollama on loopback — the POLA-preferred, smallest-egress default (no credential).
    ("ollama", "qwen3:8b"): (
        ParamDescriptor("temperature", "continuous", 0.0, 2.0, 0.8, log=False, egress_safe=True),
        ParamDescriptor("top_p", "continuous", 0.0, 1.0, 0.9, log=False, egress_safe=True),
        ParamDescriptor("top_k", "integer", 1, 100, 40, log=False, egress_safe=True),
        ParamDescriptor("min_p", "continuous", 0.0, 1.0, 0.0, log=False, egress_safe=True),
        ParamDescriptor("repeat_penalty", "continuous", 0.8, 1.5, 1.1, log=True, egress_safe=True),
    ),
    # Keyed provider (OpenRouter). Subset it reliably accepts. `top_k` is DELIBERATELY OMITTED: OpenRouter
    # treats top_k=0 as "disabled", so 0 and 1 are a semantic cliff (off vs near-greedy) that the smooth
    # integer mutation would cross as if they were neighbours, and top_k support varies by underlying model.
    # Keeping the mutatable set to params with continuous, cliff-free semantics avoids that trap.
    ("openrouter", "qwen/qwen3.8-flash"): _OPENROUTER_CONTINUOUS,
    # DGA in-loop battery models (Config 2: the distributed GA evolves these sampling params toward the
    # best workflow-following values). Same continuous, cliff-free set — top_k omitted for the reason
    # above. Any model NOT listed here draws an empty genome (mutation disabled, fail-closed), so an
    # unregistered model runs at provider defaults and the GA simply has nothing to evolve for it.
    ("openrouter", "mistralai/mistral-nemo"): _OPENROUTER_CONTINUOUS,
    ("openrouter", "google/gemma-2-9b-it"): _OPENROUTER_CONTINUOUS,
    ("openrouter", "qwen/qwen-2.5-7b-instruct"): _OPENROUTER_CONTINUOUS,
    ("openrouter", "meta-llama/llama-3.1-8b-instruct"): _OPENROUTER_CONTINUOUS,
    ("openrouter", "deepseek/deepseek-chat"): _OPENROUTER_CONTINUOUS,
}


def assert_schema_ok() -> None:
    """Validate the whole registry, fail-closed and LOUD. Called at import so a mis-declared schema breaks
    at load, never silently at run time. Guarantees: every descriptor marked `egress_safe` has a `name` in
    `SAMPLING_ONLY_FIELDS` and not in `_FORBIDDEN_FIELDS`; `lo<=hi`; `default` is within bounds; `kind` is
    known. A descriptor that is NOT `egress_safe` is allowed to exist (documentation of a known-but-unsafe
    field) but can never be returned by `mutatable_params`.
    """
    for (provider, model), descs in MUTATABLE_LLM_PARAMS.items():
        if not provider or not model:
            raise ValueError("registry key must be a non-empty (provider, model)")
        for d in descs:
            if d.kind not in ("continuous", "integer"):
                raise ValueError(f"{provider}/{model}:{d.name}: unknown kind {d.kind!r}")
            if d.lo > d.hi:
                raise ValueError(f"{provider}/{model}:{d.name}: lo>hi ({d.lo}>{d.hi})")
            if not (d.lo <= d.default <= d.hi):
                raise ValueError(f"{provider}/{model}:{d.name}: default {d.default} out of [{d.lo},{d.hi}]")
            if d.egress_safe:
                if d.name in _FORBIDDEN_FIELDS:
                    raise ValueError(f"{provider}/{model}:{d.name}: forbidden field marked egress_safe")
                if d.name not in SAMPLING_ONLY_FIELDS:
                    raise ValueError(
                        f"{provider}/{model}:{d.name}: egress_safe requires membership in "
                        f"SAMPLING_ONLY_FIELDS (field-identity guard)")


def mutatable_params(provider: str, model: str) -> Tuple[ParamDescriptor, ...]:
    """The mutatable sampling parameters for `(provider, model)` — ONLY `egress_safe` descriptors.

    Fail-closed: an unknown `(provider, model)` returns an empty tuple (mutation disabled), never a default
    set. A non-`egress_safe` descriptor is defensively filtered out even if present in the registry.
    """
    return tuple(d for d in MUTATABLE_LLM_PARAMS.get((provider, model), ()) if d.egress_safe)


def draw_genome(provider: str, model: str, rng=None) -> Dict[str, float]:
    """The initial `llm_params` genome for a fresh augmented agent: each mutatable param at its provider
    default. `rng` is accepted for signature symmetry with the other genome draws but is unused here — the
    genome starts at defaults and only diverges through mutation at birth (so a non-reproducing run is
    parity-preserving). Unknown provider/model ⇒ empty genome.
    """
    return {d.name: d.default for d in mutatable_params(provider, model)}


def mutate_param(desc: ParamDescriptor, value: float, r: float, rng) -> float:
    """Mutate one parameter at per-agent rate `r`, clamped to the descriptor's bounds. Continuous+`log`
    params take a symmetric-in-log multiplicative step (up/down reciprocal, E[Δln]=0), matching
    `sugarscape_genetics.mutate_continuous`; other continuous params take a symmetric additive step scaled
    to the range; integer params take a ±1 step. A no-op when it does not fire (`rng.random() >= r`) or
    `r<=0`. `rng` is the agent's private RNGStream substream (POLA + determinism).
    """
    if r <= 0.0:
        return desc.clamp(value)
    if rng.random() >= r:
        return desc.clamp(value)
    phi = 1.0 if rng.random() < 0.5 else -1.0
    if desc.kind == "integer":
        return desc.clamp(value + phi)
    if desc.log and value > 0.0:
        return desc.clamp(value * ((1.0 + r) ** phi))
    step = r * (desc.hi - desc.lo)
    return desc.clamp(value + phi * step)


def mutate_genome(provider: str, model: str, genome: Mapping[str, float], r: float, rng) -> Dict[str, float]:
    """Mutate every mutatable param in `genome` at rate `r` (child inheritance step). Only keys with a
    live `egress_safe` descriptor for `(provider, model)` are touched; anything else is dropped (fail-
    closed — a stale key from a provider switch cannot leak through). Draw order is the registry order, so
    a seeded run is reproducible.
    """
    out: Dict[str, float] = {}
    for d in mutatable_params(provider, model):
        cur = genome.get(d.name, d.default)
        out[d.name] = mutate_param(d, cur, r, rng)
    return out


def to_call_kwargs(provider: str, model: str, genome: Mapping[str, float]) -> Dict[str, float]:
    """The sampling kwargs the MODEL writes into a PER-CALL recipe/env copy at the mediated seam.

    Returns ONLY `egress_safe` params for `(provider, model)`, each clamped to its bounds. A key present in
    `genome` but not backed by a live egress_safe descriptor is DROPPED (the field-identity guard again:
    nothing outside the allowlist can reach a provider call through this path). Unknown provider/model ⇒
    empty dict ⇒ the call falls back to the provider/recipe defaults (fail-closed).
    """
    return {d.name: d.clamp(genome[d.name]) for d in mutatable_params(provider, model) if d.name in genome}


# Validate the shipped schema at import — a mis-declared registry must fail LOUD, at load.
assert_schema_ok()
