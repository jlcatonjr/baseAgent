"""Axtell firm-formation model (Axtell 1999/2018) on the baseAgent POLA core.

Reproduces the central Axtell result: **firms emerge, grow, and perish** in a population of
heterogeneous, self-interested agents with **local increasing returns to effort**, and the
*aggregate* firm-size distribution becomes **right-skewed / heavy-tailed** even though every
individual firm is perpetually churning. The mechanism is free-riding: equal profit sharing makes a
large firm's per-member payoff nearly insensitive to any one member's effort, so effort collapses,
and agents migrate away — the large firm declines while new ones are founded.

    Axtell, R. L. "The Emergence of Firms in a Population of Agents: Local Increasing Returns,
    Unstable Nash Equilibria, and Power Law Size Distributions." (Brookings CSED / Santa Fe
    Institute working paper; later journal publication.)

This is a FAITHFUL port of John Schuler's continuous-effort semantic baseline
(`github.com/jsschuler/firmsAgents`, commit 9ec1b58 — snapshot under
`Projects/SpecificABMModelResearchProjects/AxtellFirmModel/agent-docs/schuler-source/`). Every
economic primitive below matches Schuler's Julia source line-for-line in meaning:

  * production(E) = a·E + b·E^β                                   (Production.jl)
  * income_i     = firm_output / |members|   (EQUAL sharing)      (Production.jl)
  * U_i(e)       = (income)^θ_i · (1 − e)^(1 − θ_i)               (Utility.jl)
  * optimal_effort: golden-section search on [0,1], then argmax over {0, interior, 1}  (BestResponse.jl)
  * candidates   = {current firm} ∪ {neighbours' firms} ∪ {one new startup}            (Candidates.jl)
  * choose       : max welfare; ties within `utility_tolerance` broken by tie_break mod n (BestResponse.jl)
  * step         : baseline_transition ∘ nine INERT extension operators (exact pathwise recovery)  (Transition.jl)

POLA / capability structure (doc 01, `baseagent/capability.py`)
--------------------------------------------------------------
Schuler's model is a global deterministic transition over a flat state record. This port realizes
the SAME semantics in the baseAgent object-capability idiom, so it is a real baseAgent model, not a
transliteration: an `AxtellAgent` is a *plain* agent ENDOWED with exactly

  * a `FirmView` capability — its attenuated window on firm formation: enumerate the firms it may
    join (its own + its ν fixed neighbours' + a fresh startup), read each candidate's aggregate
    conditions (others' total effort, resulting size) as COUNTS not objects, and COMMIT its chosen
    (effort, firm). It exposes no firm registry, no other agent object, and no neighbour's private
    θ — the Schelling "census pattern" applied to firms.
  * an `rng` (`RNGStream`) — its private randomness (the activation tie-break; POLA for stochasticity).

The `FirmRegistry` (the authority-bearing world object that indexes membership and mints firm ids)
is owned by the MODEL and defined HERE, never in `baseagent/`, exactly as ZI-traders keeps its
`Market` out of the frozen core. Honest ceiling (doc 01 §2/§8): in Python this POLA is discipline +
trust, not a runtime boundary — plain agents are trusted modeler code. The Endo.js/SES port makes
the same boundary a runtime one; the Rust port makes it compile-time.

Agentic extension (Schuler's Layer-AI; operator decision 2026-09-05: include it)
--------------------------------------------------------------------------------
Schuler's `Config` carries nine feature flags (allow_compute, allow_spawn, …). In the upstream repo
every extension operator is an INERT identity **even when its flag is true** (`Extensions.jl`:
"Enabled milestone placeholders remain inert until their milestone is active"). We port that exactly:
the flag scaffolding, the extension state fields (`compute`, `parent`, `specialization`), and the
nine-operator dispatch chain are all present, but their economic content is deferred upstream, so it
is a labelled no-op here too. This means the **exact-pathwise-recovery invariant** holds by
construction: with any flag configuration the trajectory equals the baseline trajectory, because the
operators are identities.

    ⚠ There is NO oracle for a flag's ON economics, and Schuler specifies none. Any future ON-path
    behaviour added here would be AUTHOR EXTRAPOLATION — unverified and not Schuler-specified. Do
    not read "extension included" as "extension economics implemented": it is the scaffolding +
    recovery invariant that is faithful, matching upstream.

Run:  python3 models/axtell_firms.py         (prints emergent firm-size / free-riding summary)
Test: python3 -m pytest tests/test_axtell_firms.py
"""
from __future__ import annotations

import math
import pathlib
import sys
from dataclasses import dataclass, field, replace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Agent, Capability, Model, RandomActivation
from baseagent.trace import Trace
from baseagent.script_mode import ScriptModeMixin, script_options_from


# =================================================================================================
# Parameters and feature configuration (mirror Schuler Params.jl / Config.jl).
# =================================================================================================
@dataclass(frozen=True)
class ModelParams:
    """Parameters for the continuous-effort semantic Axtell baseline (Schuler Params.jl)."""

    n_max: int = 1000
    a: float = 1.0
    b: float = 1.0
    beta: float = 2.0
    neighbors_per_agent: int = 2
    activations_per_period: int | None = None       # defaults to n_max (≈ one activation/agent)
    initial_effort: float = 0.5
    optimization_tolerance: float = 1e-10
    utility_tolerance: float = 1e-12

    def activations(self) -> int:
        return self.activations_per_period if self.activations_per_period is not None else self.n_max


@dataclass(frozen=True)
class ModelConfig:
    """The nine agentic feature switches (Schuler Config.jl). All default OFF = exact Axtell."""

    faithful_axtell: bool = True
    allow_compute: bool = False
    allow_spawn: bool = False
    allow_termination: bool = False
    allow_delegation: bool = False
    allow_specialization: bool = False
    allow_hierarchy: bool = False
    allow_compute_market: bool = False
    allow_compute_inheritance: bool = False
    allow_agent_mutation: bool = False

    @staticmethod
    def all_extensions_enabled() -> "ModelConfig":
        return ModelConfig(
            allow_compute=True, allow_spawn=True, allow_termination=True,
            allow_delegation=True, allow_specialization=True, allow_hierarchy=True,
            allow_compute_market=True, allow_compute_inheritance=True, allow_agent_mutation=True,
        )


# =================================================================================================
# Pure economic primitives — verbatim-equivalent to Schuler's Julia (Production/Utility/BestResponse).
# These are module-level and pure so the tests can check them against the reference directly.
# =================================================================================================
def production(total_effort: float, p: ModelParams) -> float:
    """Firm output O(E) = a·E + b·E^β  (Production.jl)."""
    return p.a * total_effort + p.b * total_effort ** p.beta


def utility(theta: float, effort: float, others_effort: float, firm_size: int, p: ModelParams) -> float:
    """U = (O(e + E_-i)/N)^θ · (1 − e)^(1 − θ), with Schuler's domain guards (Utility.jl)."""
    if not (0.0 <= theta <= 1.0):
        return -math.inf
    if not (0.0 <= effort <= 1.0):
        return -math.inf
    if firm_size <= 0:
        return -math.inf
    candidate_income = production(effort + others_effort, p) / firm_size
    if candidate_income < 0:
        return -math.inf
    return candidate_income ** theta * (1.0 - effort) ** (1.0 - theta)


def optimal_effort(theta: float, others_effort: float, firm_size: int, p: ModelParams) -> float:
    """Golden-section search on [0,1] to `optimization_tolerance`, then argmax over {0, interior, 1}.

    Faithful to BestResponse.jl: the utility can peak at a corner (e=0 or e=1) or in the interior,
    so after the interior search the endpoints are compared explicitly.
    """
    left, right = 0.0, 1.0
    ratio = (math.sqrt(5.0) - 1.0) / 2.0
    x1 = right - ratio * (right - left)
    x2 = left + ratio * (right - left)

    def objective(effort: float) -> float:
        return utility(theta, effort, others_effort, firm_size, p)

    while right - left > p.optimization_tolerance:
        if objective(x1) < objective(x2):
            left = x1
            x1 = x2
            x2 = left + ratio * (right - left)
        else:
            right = x2
            x2 = x1
            x1 = right - ratio * (right - left)
    choices = (0.0, (left + right) / 2.0, 1.0)
    values = [objective(c) for c in choices]
    best = max(range(len(choices)), key=lambda i: values[i])
    return choices[best]


# =================================================================================================
# The world object (authority root): a firm registry over the population. MODEL-owned.
# =================================================================================================
@dataclass
class AgentRecord:
    """Canonical membership store (Schuler: membership is canonical in the agent, not the firm)."""

    aid: int
    theta: float
    effort: float
    firm_id: int
    neighbors: list[int]
    compute: float = 0.0                      # inert extension scaffolding
    parent: int | None = None                 # inert extension scaffolding (lineage)
    specialization: int = 0                   # inert extension scaffolding


class FirmRegistry:
    """The authority-bearing world object: it indexes which agents belong to which firm, computes
    firm-level aggregates, and mints new firm ids. Agents never hold it — the model wraps it in a
    per-agent `FirmView`. It never surfaces a neighbour's private θ or an agent object across the
    boundary; the view returns only aggregates (effort sums, sizes, firm ids)."""

    def __init__(self, records: dict[int, AgentRecord], next_firm_id: int) -> None:
        self._records = records                # aid -> AgentRecord (canonical)
        self._next_firm_id = next_firm_id

    # -- reads (used by the FirmView; aggregates only) ------------------------------------------
    def record(self, aid: int) -> AgentRecord:
        return self._records[aid]

    def firm_members(self, firm_id: int) -> list[int]:
        return [aid for aid, r in self._records.items() if r.firm_id == firm_id]

    def firm_effort(self, firm_id: int) -> float:
        return sum(self._records[aid].effort for aid in self.firm_members(firm_id))

    def active_firm_ids(self) -> list[int]:
        """Empty firms vanish automatically: the active set is exactly the firm ids agents hold."""
        return sorted({r.firm_id for r in self._records.values()})

    # -- the one write the view can trigger, bound to its owner ---------------------------------
    def commit(self, owner_aid: int, firm_id: int, effort: float, startup: bool) -> None:
        rec = self._records[owner_aid]
        rec.effort = effort
        rec.firm_id = firm_id
        if startup:
            self._next_firm_id += 1

    def peek_next_firm_id(self) -> int:
        return self._next_firm_id


@dataclass(frozen=True)
class FirmCandidate:
    firm_id: int
    startup: bool


class FirmView(Capability):
    """A trader's-eye view of firm formation, bound to ONE owner agent (POLA).

    Attenuates the `FirmRegistry` to exactly: enumerate my candidate firms (my own, my neighbours',
    a fresh startup), read a candidate's aggregate conditions (others' effort, resulting size), and
    commit my chosen (effort, firm). No registry handle, no other agent object, no neighbour θ.
    """

    __slots__ = ("_registry", "_owner")

    def __init__(self, registry: FirmRegistry, owner_aid: int) -> None:
        self._registry = registry
        self._owner = owner_aid

    def candidate_firms(self) -> list[FirmCandidate]:
        """Current firm + each neighbour's firm (deduped) + one new startup (Candidates.jl)."""
        me = self._registry.record(self._owner)
        candidates = [FirmCandidate(me.firm_id, False)]
        seen = {me.firm_id}
        for nb in me.neighbors:
            nb_firm = self._registry.record(nb).firm_id
            if nb_firm not in seen:
                candidates.append(FirmCandidate(nb_firm, False))
                seen.add(nb_firm)
        candidates.append(FirmCandidate(self._registry.peek_next_firm_id(), True))
        return candidates

    def conditions(self, candidate: FirmCandidate) -> tuple[float, int]:
        """(others_effort, size) for a candidate (candidate_conditions in Candidates.jl).

        Startup ⇒ (0, 1). Otherwise others_effort excludes me; size = members, +1 if I am joining a
        firm I am not already in.
        """
        if candidate.startup:
            return (0.0, 1)
        me = self._registry.record(self._owner)
        members = self._registry.firm_members(candidate.firm_id)
        others = sum(
            self._registry.record(m).effort for m in members if m != self._owner
        )
        size = len(members) + (0 if me.firm_id == candidate.firm_id else 1)
        return (others, size)

    def commit(self, candidate: FirmCandidate, effort: float) -> None:
        self._registry.commit(self._owner, candidate.firm_id, effort, candidate.startup)


# =================================================================================================
# The agent: a plain, POLA-endowed Axtell agent.
# =================================================================================================
def tied_alternatives(alternatives, tolerance):
    """The argmax-welfare set: every alternative (candidate, effort, welfare, ...) within `tolerance` of the best welfare.
    Floating-point arithmetic, so a script-mode agent is handed its result (the "math via tools" contract)."""
    max_welfare = max(alt[2] for alt in alternatives)
    return [alt for alt in alternatives if max_welfare - alt[2] <= tolerance]


def choose_among(tied, rng):
    """The tie-break: one uniform `randint` over the tied alternatives (seam `axtell.firm`'s script)."""
    return tied[rng.randint(0, len(tied) - 1)]


class AxtellAgent(Agent):
    """A plain agent. Its whole authority is a `FirmView` + an `rng` stream; θ is private state.

    On activation it evaluates each candidate firm, computes its optimal effort and resulting
    welfare there, and moves to (commits) the welfare-maximizing option — precisely Schuler's
    `choose_alternative`. Ties (within `utility_tolerance`) are broken by a private random draw.
    """

    # `uses_harness` (base slot, inherited by LLMFirmAgent): per-agent MINIMAL-HARNESS membership. False
    # unless the model runs with `agentic_harness=True`; then assigned at construction from a dedicated
    # off-sequence substream. When True the agent breaks the argmax-welfare tie via
    # `augment.harness.minimal_decide` (the SAME `rng.randint` draw — byte-identical placebo). Not
    # heritable (θ is fixed; no reproduction). Meaningful on plain agents only.
    __slots__ = ("theta", "params", "uses_harness")

    def __init__(self, aid: int, theta: float, params: ModelParams) -> None:
        super().__init__(aid)
        self.theta = theta
        self.params = params
        self.uses_harness = False   # model overrides after construction when agentic_harness is on

    #: The tie set and tie-break rule this class runs: the plain path calls them, and a script card shows them and
    #: checks these bindings.
    TIE_SET = staticmethod(tied_alternatives)
    TIE_RULE = staticmethod(choose_among)

    def firm_alternatives(self, view) -> list:
        """The (candidate, best-response effort, welfare) of every candidate firm: the computed inputs of this agent's
        firm decision. Shared by the plain path and the script-mode LLM path, so the card's tied set is computed from
        exactly what the rule uses."""
        p = self.params
        out = []
        for candidate in view.candidate_firms():
            others, size = view.conditions(candidate)
            effort = optimal_effort(self.theta, others, size, p)
            welfare = utility(self.theta, effort, others, size, p)
            out.append((candidate, effort, welfare))
        return out

    def step(self) -> None:
        view: FirmView = self.cap("firm")
        rng = self.cap("rng")
        p = self.params

        alternatives = self.firm_alternatives(view)   # the one input path, shared with the script-mode LLM agent
        tied = type(self).TIE_SET(alternatives, p.utility_tolerance)
        # MINIMAL HARNESS (the once-per-activation, sole-rng-consumer tie-break seam): the argmax-welfare
        # enumeration stays the rule; only the tie-break draw is the agent's decision, routed through
        # `minimal_decide` when `uses_harness` — the SAME `rng.randint` (inside `choose_among`), byte-identical placebo.
        tie_rule = type(self).TIE_RULE
        rule = lambda: tie_rule(tied, rng)   # noqa: E731 - private tie-break draw
        if self.uses_harness:
            from augment.harness import minimal_decide  # lazy: plain path never imports it
            candidate, effort, _ = minimal_decide(rule)
        else:
            candidate, effort, _ = rule()
        view.commit(candidate, effort)


class LLMFirmAgent(ScriptModeMixin, AxtellAgent):
    """An Axtell agent whose FIRM choice (which firm to migrate to) is a mediated LLM pick over the
    same host-enumerated candidate set, via the shared `request_choice` protocol.

    FIRM-CHOICE-ONLY (post-audit resolution C1): the LLM picks *which* candidate firm; the committed
    **effort stays the golden-section best-response** for that firm (`optimal_effort`), so Invariant I
    holds over a small discrete set and no continuous-range escape is opened. This exercises Axtell's
    *mobility/migration* half — the "agents migrate away → large firms decline" mechanism — not effort
    deviation (an effort-grid variant is the deferred AX-W1b). The `describe` callback exposes ONLY the
    aggregate conditions the `FirmView` already surfaces (others' total effort, resulting size, the
    agent's own projected welfare, startup flag) — never a neighbour's private θ. On ANY LLM
    failure/refusal the choice fails closed to the mechanical argmax-welfare tie-broken pick — exactly
    plain `AxtellAgent.step` — so a degraded run is a plain Axtell run, never an illegal move.
    """

    __slots__ = ("decided_by", "decide_reason", "script_options", "last_script")

    #: The methods that consult the script card; a subclass overriding one is refused script mode.
    SCRIPT_ENTRY = ("step", "_script_step", "firm_alternatives", "prompt_style")

    #: "prose" (default) or "script" (experimental since 1.2: seam ``axtell.firm``; the agent picks among the tied
    #: best-welfare firms, computed in code; an unusable reply keeps its current firm at best-response effort, a
    #: declared fallback recorded as decided_by "none", reason prefixed "stay:").

    def __init__(self, aid: int, theta: float, params: ModelParams) -> None:
        super().__init__(aid, theta, params)
        self.decided_by = None
        self.decide_reason = None
        self._init_script_markers()

    def step(self) -> None:
        view: FirmView = self.cap("firm")
        if self.prompt_style == "script":
            self._script_step(view)
            return
        from augment.llm_choice import request_choice   # lazy: prose path only
        rng = self.cap("rng")
        p = self.params

        # alt = (candidate, effort*, welfare, others_effort, size); effort* is best-response for that firm
        # the same input path as the plain rule, plus the aggregate conditions the prose describe line shows
        alts = [(c, e, w, *view.conditions(c)) for c, e, w in self.firm_alternatives(view)]

        def _default():
            """Plain AxtellAgent behaviour: argmax welfare, ties broken by the private rng draw (the rule's own
            functions, so the fallback cannot drift from the rule)."""
            return type(self).TIE_RULE(type(self).TIE_SET(alts, p.utility_tolerance), rng)

        choice = request_choice(
            self.cap("model"),
            alts,
            describe=lambda a: (f"firm: others_effort={a[3]:.3f} size={a[4]} "
                                f"projected_welfare={a[2]:.5f} startup={a[0].startup}"),
            default=_default,
        )
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
        candidate, effort, _w, _o, _s = choice.value
        view.commit(candidate, effort)

    def _script_step(self, view) -> None:
        """Script mode: the card shows `choose_among` over the tied set (computed by `tied_alternatives`), each
        alternative labelled by its position k in `alts`; the reply is k. Unusable reply: stay in the current firm
        (`alts[0]`) at its best-response effort (Jim's decision of 16 November 2026; a declared fallback)."""
        from augment.script import ask_card                  # lazy: script mode only
        from models.script_seams import AXTELL
        alts = self.firm_alternatives(view)                  # the same input path as the plain rule
        labelled = [(k, a[1], a[2]) for k, a in enumerate(alts)]
        tied = type(self).TIE_SET(labelled, self.params.utility_tolerance)
        ch = ask_card(self, AXTELL, ctx={"tied": tied})
        if ch.value is not None:
            candidate, effort = alts[ch.value][0], alts[ch.value][1]
        else:
            candidate, effort = alts[0][0], alts[0][1]       # stay (current firm is candidate 0)
            self.decide_reason = "stay:" + ch.reason
        view.commit(candidate, effort)


# =================================================================================================
# The model (authority root): owns the registry + population; runs event-based asynchronous
# activation; applies the nine inert extension operators; emits the trace.
# =================================================================================================
class AxtellModel(Model):
    def __init__(self, seed: int = 0, params: ModelParams | None = None,
                 config: ModelConfig | None = None,
                 llm_agents: object = False, backend: object = None, llm_budget=None,
                 llm_agent_cls: object = None,
                 agentic_harness: bool = False, harness_prob: float = 0.0,
                 llm_prompt: str = "prose", llm_script: object = None) -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.params = params if params is not None else ModelParams()
        self.config = config if config is not None else ModelConfig()
        # MINIMAL AGENT HARNESS (opt-in, default OFF) — see augment/harness.py + AxtellAgent.step. Master
        # switch off ⇒ prob must be 0, every uses_harness False (no draw). Membership drawn from a
        # dedicated ("harness", aid) substream — off the MAIN activation rng — so a minimal harness never
        # perturbs the event sequence (the exact-pathwise-recovery gate holds at default AND under a
        # minimal harness). Not heritable (θ fixed; no reproduction). `harness_share()` is the observable.
        from augment.harness import validate_harness  # lazy
        validate_harness(agentic_harness, harness_prob)
        self._agentic_harness = bool(agentic_harness)
        self._harness_prob = float(harness_prob)

        # LLM tier — OPT-IN, default OFF (shared shape with SchellingModel / ZIMarketModel /
        # SugarscapeModel). FIRM-CHOICE-ONLY: an LLM agent's migration target is a mediated pick over
        # the host-enumerated candidate firms; effort stays the golden-section best-response. Fail-closed
        # (H4): `llm_agents` set with no injected backend REFUSES rather than silently running plain.
        self._llm_agents = llm_agents
        self._llm_agent_cls = llm_agent_cls
        # Script mode (experimental since 1.2; `augment.script`, seam `axtell.firm`). Prose (default) is unchanged.
        self._llm_script = script_options_from(llm_prompt, llm_script, llm_agents)
        if llm_agents and backend is None:
            raise ValueError(
                "llm_agents is set but no backend was injected — refusing to run plain while claiming "
                "LLM (fail-closed). Pass backend=augmented_goose_backend(...) or a test stub."
            )
        if backend is not None:
            from augment.manager import CapabilityManager  # lazy: a plain model never pulls augment
            self._manager = CapabilityManager(backend)
        else:
            self._manager = None
        self.llm_decisions = 0
        self.fallback_decisions = 0
        self.no_decisions = 0   # script mode: unusable replies (the declared stay fallback ran)

        # -- initialize: every agent a singleton firm; ν distinct random fixed neighbours;
        #    θ ~ U[0,1]; effort = initial_effort (Initialization.jl) ------------------------------
        n = self.params.n_max
        ids = list(range(1, n + 1))
        records: dict[int, AgentRecord] = {}
        for aid in ids:
            pool = [i for i in ids if i != aid]
            neighbors: list[int] = []
            for _ in range(self.params.neighbors_per_agent):
                idx = self.rng.randint(0, len(pool) - 1)
                neighbors.append(pool.pop(idx))
            records[aid] = AgentRecord(
                aid=aid, theta=self.rng.random(), effort=self.params.initial_effort,
                firm_id=aid, neighbors=neighbors,
            )
        self.registry = FirmRegistry(records, next_firm_id=n + 1)

        for aid in ids:
            is_llm = self._select_llm(llm_agents)
            cls = (llm_agent_cls or LLMFirmAgent) if is_llm else AxtellAgent
            agent = cls(aid, records[aid].theta, self.params)
            if self._agentic_harness:                        # off-sequence draw; no-op when switch off
                from augment.harness import assign_uses_harness
                agent.uses_harness = assign_uses_harness(
                    self._agentic_harness, self._harness_prob, self.rng_substream(("harness", aid)))
            caps = dict(
                firm=FirmView(self.registry, aid),
                rng=self.rng_substream(aid),
            )
            if is_llm:
                caps["model"] = self._manager.grant(aid, budget=llm_budget)
                if self._llm_script is not None:
                    from augment.script import configure_agent
                    configure_agent(agent, self._llm_script)
            agent.endowment = self.endow(**caps)
            self.add(agent)
        self._by_id = {a.aid: a for a in self.agents}

    def harness_share(self) -> float:
        """Share of the fixed agent population that uses a minimal harness (the slider's observable; 0.0
        when the master switch is off). No per-activation counter here — `harness_share` is the exact,
        primary telemetry, and the population is fixed (no reproduction)."""
        return (sum(1 for a in self.agents if a.uses_harness) / len(self.agents)) if self.agents else 0.0

    # -- LLM tier plumbing (shared shape with SchellingModel / ZIMarketModel) ---------------------
    def _select_llm(self, llm_agents: object) -> bool:
        """False/0 → no draw (plain rng stream preserved, P0 byte-identical); True/1 → all LLM; a
        fraction → Bernoulli on the model rng."""
        if llm_agents is False or llm_agents == 0:
            return False
        if llm_agents is True or llm_agents == 1:
            return True
        return self.rng.random() < float(llm_agents)

    def fallback_rate(self) -> float:
        total = self.llm_decisions + self.fallback_decisions
        return (self.fallback_decisions / total) if total else 0.0

    def assert_llm_ran(self) -> None:
        """H4 detector: raise if the LLM tier is configured but produced zero llm-decided migrations."""
        if self._manager is not None and self.llm_decisions == 0:
            raise AssertionError(
                "no LLM decisions occurred though llm_agents is set — the LLM tier silently fell back "
                "to the mechanical Axtell choice (check the injected backend). See adversarial H4."
            )

    # -- the nine agentic extension operators (Transition.jl order). Each is an INERT identity,
    #    faithful to Schuler's Extensions.jl (inert even when the flag is true). Present for the
    #    exact-pathwise-recovery invariant + future milestones; NOT invented economics. -----------
    def _apply_extensions(self, activated_aid: int) -> None:
        c = self.config
        for flag in (
            c.allow_compute, c.allow_spawn, c.allow_termination, c.allow_delegation,
            c.allow_specialization, c.allow_hierarchy, c.allow_compute_market,
            c.allow_compute_inheritance, c.allow_agent_mutation,
        ):
            if flag:
                pass  # inert placeholder (Schuler: "remain inert until their milestone is active")

    def run_period(self) -> None:
        """One reporting period = `activations` asynchronous single-agent events (sample_draw:
        an agent chosen uniformly at random WITH replacement), each applying that agent's choice."""
        for _ in range(self.params.activations()):
            aid = self.rng.randint(1, self.params.n_max)   # uniform activated agent (Draws.jl)
            agent = self._by_id[aid]
            agent.step()                                   # baseline_transition
            # Per-ACTIVATION H4 tally (not once-per-period): activation is with replacement, so an agent
            # may decide 0..k times per period; a once-per-period reset would miscount. Guarded behind the
            # manager so a plain (no-LLM) run does no extra work and stays byte-identical.
            if self._manager is not None:
                dec = getattr(agent, "decided_by", None)
                if dec == "llm":
                    self.llm_decisions += 1
                elif dec == "default":
                    self.fallback_decisions += 1
                elif dec == "none":
                    self.no_decisions += 1
                if dec is not None:
                    agent.decided_by = None
            self._apply_extensions(aid)                    # nine inert operators
        self.ticks += 1

    # -- diagnostics (Diagnostics.jl) -----------------------------------------------------------
    def firm_sizes(self) -> dict[int, int]:
        sizes: dict[int, int] = {}
        for r in self.registry._records.values():
            sizes[r.firm_id] = sizes.get(r.firm_id, 0) + 1
        return sizes

    def firm_outputs(self) -> dict[int, float]:
        return {fid: production(self.registry.firm_effort(fid), self.params)
                for fid in self.registry.active_firm_ids()}

    def mean_effort(self) -> float:
        recs = self.registry._records
        return sum(r.effort for r in recs.values()) / len(recs)

    def free_rider_share(self, threshold: float = 0.05) -> float:
        """Fraction of agents supplying almost no effort — the free-riding signature of large firms."""
        recs = self.registry._records
        return sum(1 for r in recs.values() if r.effort <= threshold) / len(recs)

    def largest_firm_size(self) -> int:
        sizes = self.firm_sizes()
        return max(sizes.values()) if sizes else 0


# =================================================================================================
# Trace emission + a headline run.
# =================================================================================================
def build_trace(seed: int, model: AxtellModel, periods: int, snapshots: list[dict]) -> Trace:
    """Non-spatial trace (`baseagent-trace/v1`): a network model, so NO grid/cells — time-series of
    the aggregate firm statistics per reporting period + firm-founded/dissolved point events."""
    tr = Trace("axtell_firms", seed=seed)
    tr.series("n_firms", [s["n_firms"] for s in snapshots])
    tr.series("mean_firm_size", [s["mean_firm_size"] for s in snapshots])
    tr.series("largest_firm_size", [s["largest_firm_size"] for s in snapshots])
    tr.series("mean_effort", [s["mean_effort"] for s in snapshots])
    tr.series("free_rider_share", [s["free_rider_share"] for s in snapshots])
    tr.series("total_output", [s["total_output"] for s in snapshots])
    return tr


def run_simulation(seed: int = 0, periods: int = 40, n_max: int = 1000,
                   config: ModelConfig | None = None) -> dict:
    params = ModelParams(n_max=n_max)
    model = AxtellModel(seed=seed, params=params, config=config)

    def snapshot() -> dict:
        sizes = model.firm_sizes()
        return {
            "n_firms": len(sizes),
            "mean_firm_size": model.params.n_max / len(sizes),
            "largest_firm_size": model.largest_firm_size(),
            "mean_effort": model.mean_effort(),
            "free_rider_share": model.free_rider_share(),
            "total_output": sum(model.firm_outputs().values()),
        }

    snapshots = [snapshot()]
    for _ in range(periods):
        model.run_period()
        snapshots.append(snapshot())

    final_sizes = sorted(model.firm_sizes().values(), reverse=True)
    return {
        "seed": seed, "n_max": n_max, "periods": periods,
        "snapshots": snapshots,
        "final_firm_size_distribution": final_sizes,
        "final_n_firms": len(final_sizes),
        "final_largest_firm": final_sizes[0] if final_sizes else 0,
        "final_mean_effort": snapshots[-1]["mean_effort"],
        "final_free_rider_share": snapshots[-1]["free_rider_share"],
        "model": model,
    }


def main() -> None:
    r = run_simulation(seed=0, periods=40, n_max=1000)
    sizes = r["final_firm_size_distribution"]
    print("=" * 78)
    print("Axtell firm-formation model (continuous-effort baseline) — baseAgent Python reference")
    print("=" * 78)
    print(f"population = {r['n_max']}   periods = {r['periods']}   seed = {r['seed']}")
    print(f"firms at start: {r['n_max']} singletons  ->  firms at end: {r['final_n_firms']}")
    print(f"largest firm (end): {r['final_largest_firm']} members")
    print(f"mean effort (end):  {r['final_mean_effort']:.3f}    "
          f"free-rider share (e<=0.05): {r['final_free_rider_share']:.3f}")
    top = sizes[:10]
    print(f"top-10 firm sizes:  {top}")
    print("-" * 78)
    print("EXPECT: many singletons + a right-skewed tail of larger firms (heavy-tailed size dist);")
    print("        mean effort well below 1 and a non-trivial free-rider share (large-firm shirking).")
    print("=" * 78)

    tr = build_trace(r["seed"], r["model"], r["periods"], r["snapshots"])
    path = "viz/samples/python-axtell.trace.json"
    tr.write(path)
    print(f"trace: {path} (written)")


if __name__ == "__main__":
    main()
