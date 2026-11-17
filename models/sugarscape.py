"""SUGARSCAPE MODEL (Epstein & Axtell 1996) on baseAgent — the model + telemetry.

Owns the `Grid` + `SugarField`, endows agents with scoped views, and drives Rule G (growback) + Rule M
(movement), the opt-in two-good exchange market, the distributed-GA reproduction tiers (C1-C3), and the
opt-in LLM-integration tiers (S4/S10 controllers, S3 param one-shot, S1 directed mutation, S2 policy
breed). The agent/environment/market layer lives in `models/sugarscape_agents.py` and is re-exported
below so `from models.sugarscape import …` keeps working unchanged. Only the frozen public core
(`baseagent`) and the pure operator library (`sugarscape_genetics`) are imported; no `baseagent/` edits.
"""
from __future__ import annotations

import math
import sys
import pathlib
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from baseagent import Endowment, Grid, Model, RandomActivation
from baseagent.script_mode import script_options_from
# Pure operator library (re-exported so callers/tests may import these from `models.sugarscape`).
from models.sugarscape_genetics import (  # noqa: E402,F401
    mutate_continuous, mutate_boolean, draw_mut_rate, draw_theta, draw_gamma, draw_delta, inherit_theta,
    draw_weights, mutate_weight, score_candidate, POLICY_FEATURES, THETA_MIN, THETA_MAX,
    GAMMA_MIN, GAMMA_MAX,
)
# Agent/environment/market layer (extracted; re-exported so `from models.sugarscape import …` is stable).
from models.sugarscape_agents import (  # noqa: F401
    SugarField, SugarView, ResourceView, rule_m_choice, cobb_douglas_welfare,
    SugarAgent, LLMSugarAgent, TwoGoodSugarAgent, BasicTwoGoodAgent, PolicyTwoGoodAgent, Market,
)


# ----------------------------------------------------------------------------------------------
# The model: builds the sugar landscape, endows each agent with its scoped view, runs G + M.
# ----------------------------------------------------------------------------------------------
class SugarscapeModel(Model):
    """Owns the `Grid` (occupancy) + `SugarField` (sugar), endows agents, and drives G then M.

    Default parameters follow the classic carrying-capacity setup: a 50x50 torus, a two-peak sugar
    landscape (max capacity 4), agents with vision U[1,6], metabolism U[1,4], initial sugar U[5,25],
    seeded ABOVE carrying capacity so the population dies off to a plateau.
    """

    # Two sugar "mountains" and concentric capacity rings (Euclidean distance -> capacity).
    _RINGS = ((6, 4), (12, 3), (18, 2), (24, 1))

    def __init__(self, n: int = 400, width: int = 50, height: int = 50, growback: int = 1,
                 vision_max: int = 6, metabolism_max: int = 4,
                 vision_min: int = 1, metabolism_min: int = 1, spice_metabolism_min: int = 1,
                 sugar_min: int = 5, sugar_max: int = 25, seed: int = 0,
                 llm_agents: object = False, backend: object = None,
                 llm_budget: Optional[int] = None, llm_agent_cls: object = None,
                 llm_prompt: str = "prose", llm_script: object = None,
                 llm_provider: Optional[str] = None, llm_model: Optional[str] = None,
                 exchange: bool = False, decisions: str = "rule", separation: int = 0,
                 sugar_bias: float = 0.0, landscape: str = "peaks",
                 spice_metabolism_max: int = 4, spice_min: int = 5, spice_max: int = 25,
                 reproduction: bool = False,
                 breeds: object = "optimizer", herding: bool = False,
                 crossover_rate: float = 0.5, breed_mutation: bool = False,
                 operator_controller: object = None, controller_period: int = 10,
                 param_controller: object = None, param_controller_budget: Optional[int] = None,
                 directed_mutation: str = "off", mutation_controller: object = None,
                 mutation_budget: Optional[int] = None,
                 policy: bool = False, policy_controller: object = None,
                 policy_budget: Optional[int] = None, decision_recorder: object = None,
                 agentic_harness: bool = False, harness_prob: float = 0.0) -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        # The SPLIT supply-chain map is BOUNDED, not toroidal. A torus wraps the map edges, and on the
        # DIAGONAL SW->NE divide that wrap forms a SECOND, unintended sugar<->spice seam along the edges,
        # so edge agents teleport across it (~1% of moves, all edge agents) — the "up-left / down-right"
        # bias. A supply chain must be crossed at the divide, not wrapped around, so split turns the torus
        # off. The peaks map is torus-symmetric (classic Sugarscape) and stays toroidal.
        self.grid = Grid(width, height, torus=(landscape != "split"))
        # Agent-heterogeneity floors. Vision ~ U[vision_min, vision_max], metabolism ~ U[metab_min,
        # metab_max] per good. Defaults (min=1) preserve the classic heterogeneous Epstein-Axtell setup.
        # Set min==max for a HOMOGENEOUS population (e.g. vision_min=vision_max=1, metab_min=metab_max=2),
        # the regime under which the authors' reference market prices near unity (see DGA audit doc §7).
        self._vision_min = int(vision_min)
        self._metabolism_min = int(metabolism_min)
        self._spice_metabolism_min = int(spice_metabolism_min)

        # EXCHANGE tier — OPT-IN, default OFF. When off, the construction below is the LITERAL single-good
        # path (byte-identical, adversarial C2 parity firewall). When on, a two-good landscape + market are
        # built and a sibling `TwoGoodSugarAgent` is used, so the single-good agent/rng draw order is never
        # touched. Stage A supports `decisions="rule"` only; `nn`/`llm` trade backends are Stage B.
        self._exchange = bool(exchange)
        self._decisions = decisions
        # Config-2 per-agent LLM MOVEMENT over the two-good exchange (the DGA). Keyed (provider, model)
        # for the GA-evolved `llm_params` sampling genome; None ⇒ the genome is empty (mutation disabled,
        # provider defaults). `_llm_movement_2g` is set True below only when gate 3 is legitimately relaxed
        # (exchange + llm_agents + decisions='rule', non-policy) — trade stays the breed rule, satisfying
        # @security's HALT on per-agent LLM trade for the evolve breed.
        self._llm_provider = llm_provider
        self._llm_model = llm_model
        self._llm_movement_2g = False
        # LANDSCAPE SEPARATION (opt-in, default 0). A pure landscape knob: it reshapes patch capacities
        # only, so it is valid for EVERY trade backend (rule/nn/llm) — gated on exchange=True ONLY (a
        # single good has no second good and no sugar/spice dividing line). Fail-closed on a bad value.
        if not (isinstance(separation, int) and not isinstance(separation, bool) and separation >= 0):
            raise ValueError(f"separation must be a non-negative int (got {separation!r}).")
        if separation > 0 and not self._exchange:
            raise ValueError(
                "separation>0 requires exchange=True — the sugar/spice dividing line is only defined "
                "over the two-good landscape."
            )
        # LANDSCAPE MODE guards.
        if landscape not in ("peaks", "split"):
            raise ValueError(f"landscape must be 'peaks' | 'split' (got {landscape!r}).")
        if landscape == "split" and not self._exchange:
            raise ValueError(
                "landscape='split' requires exchange=True — it is a two-good (sugar/spice) split map."
            )
        if landscape == "split" and separation > 0:
            raise ValueError(
                "landscape='split' and separation>0 are alternative separation mechanisms; the split map "
                "is already a hard single-good-per-region cut, so `separation` (a contour nudge on the "
                "'peaks' map) does not apply. Use one or the other."
            )
        self._separation = separation
        # LANDSCAPE MODE (opt-in). "peaks" (default) = the interleaved opposed peak-pairs (sugar NE/SW,
        # spice NW/SE) — both goods reachable within most regions; supply-chain pressure is soft and the
        # `separation` knob sharpens it along a contour. "split" = the map is CUT ALONG THE SW->NE DIAGONAL
        # into two single-good regions: a sugar mountain in the y>x triangle, a spice mountain in the y<x
        # triangle, each good ZERO on the other side. Every agent can harvest only ONE good locally and
        # must cross the divide (or trade at the border) to consume both — a genuine supply chain. This is
        # the classic w/o-exchange two-peak map split in half (one peak per half), an explicit, harder
        # separation than any `separation` value on the "peaks" map.
        self._landscape = landscape
        # MAP-BIAS SLIDER (opt-in, default 0.0 = balanced). Scales patch capacities so the GLOBAL
        # balance metric (Σsugar_cap − Σspice_cap)/(Σsugar_cap + Σspice_cap) equals `sugar_bias`
        # (exactly, when the base map is symmetric — the default opposed landscape is). Positive → a
        # sugar-richer map, negative → spice-richer. Non-integer scaling floats the capacities (and thus
        # harvest), so it is an opt-in regime; at 0.0 the landscape is byte-identical. Requires exchange.
        if not (isinstance(sugar_bias, (int, float)) and not isinstance(sugar_bias, bool)
                and -1.0 < float(sugar_bias) < 1.0):
            raise ValueError(f"sugar_bias must be a float in the open interval (-1, 1) (got {sugar_bias!r}).")
        if sugar_bias != 0.0 and not self._exchange:
            raise ValueError(
                "sugar_bias != 0 requires exchange=True — the sugar/spice map balance is only defined "
                "over the two-good landscape."
            )
        self._sugar_bias = float(sugar_bias)
        # MINIMAL AGENT HARNESS (opt-in, default OFF). `agentic_harness` is the master switch; when off,
        # `harness_prob` must be 0, every agent's `uses_harness` is False, and it can never be inherited
        # True (validate/assign/inherit enforce all three). When on, `harness_prob` is the per-agent
        # probability of using a harness; a harness agent makes the SAME decision via `minimal_decide`
        # (byte-identical placebo). Membership is drawn from a dedicated ("harness", id) substream so a
        # minimal harness never perturbs the main/genome draws (parity + placebo). See augment/harness.py.
        from augment.harness import validate_harness  # lazy: plain path need not import
        validate_harness(agentic_harness, harness_prob)
        self._agentic_harness = bool(agentic_harness)
        self._harness_prob = float(harness_prob)
        self.harness_decisions = 0     # cumulative living harness-agent activations (telemetry)
        # SURVIVAL RULE. A single, fixed LEONTIEF rule: an agent needs BOTH goods continuously and dies
        # if EITHER good depletes (see TwoGoodSugarAgent.pay_metabolism). Two goods are strict survival
        # complements — there is no subsistence (single-good) tolerance and no per-agent variation.
        self._trade_manager = None
        self._trade_budget = llm_budget
        self._llm_budget = llm_budget        # per-agent movement-cap budget (Config-2), incl. born children
        self.trade_backend_decisions = 0     # trade-tier H4 telemetry (backend decided a reservation)
        self.trade_fallback_decisions = 0    # reservation decisions that fell back to the rule MRS
        # Price-convergence diagnostic: cumulative goods carried out of the world by reaped agents. Runs
        # sugar-negative / spice-positive under the integer-field death asymmetry (see `_reap`).
        self.goods_lost_on_death = {"sugar": 0.0, "spice": 0.0}
        # DISTRIBUTED-GA tier (Stage C1) — OPT-IN, default OFF. When off, no genome is drawn and no
        # reproduction phase runs, so the exchange-only path is byte-identical (parity firewall). It is
        # meaningful only with two goods, so it REQUIRES exchange=True; and a dynamically-born child
        # cannot be granted a trade `model` capability without breaking the scoped-endowment guarantee,
        # so C1 REQUIRES decisions="rule" (nn/llm reproduction is a named later seam).
        self._reproduction = bool(reproduction)
        self._next_aid = n            # monotonic child-id counter → collision-free rng substream keys
        self.births = 0
        # HEURISTIC-BREED + HERDING tier (Stage C2) — OPT-IN, default OFF. `breeds`: "optimizer" (all
        # Optimizer, byte-identical to C1) | "basic" (all Basic) | a fraction in (0,1] = share Basic
        # (rng-selected) | "evolve" (breed is GA-DETERMINED — see below). `herding` enables the crossover
        # operator (fittest-partner trait copy at `crossover_rate`). Both are meaningful only with the
        # two-good market and the rule valuation, so they REQUIRE exchange=True + decisions="rule".
        # `breed_mutation` (Stage C3) lets a child flip breed at its mutation rate (paper p.10); with it
        # OFF, breed is fixed at construction and evolves only via reproduction/selection. When ON, every
        # agent draws a full latent genome (Optimizers too) so a flip inherits gamma/delta.
        #
        # `breeds="evolve"` (2026-W38): BREED is DETERMINED BY THE DISTRIBUTED GA, not the operator — the
        # gen-0 population is seeded MIXED (per-agent Bernoulli), breed flips at each birth (breed_mutation
        # forced on), and market-exit selection prunes the unfit breed. So which strategy type persists is
        # discovered by competition + survival + mutation, exactly like every scalar genome trait. Pair
        # with `herding=True` to also GA-determine the herder strategy and crossover-spread the scalar
        # traits; then breed AND all related parameters (theta, gamma, delta, mut_rate, herder,
        # herd_metric) are GA-determined. Requires reproduction=True (a new breed is realized only at birth).
        self._breed_evolve = (breeds == "evolve")
        self._breeds = breeds
        self._herding = bool(herding)
        self._crossover_rate = float(crossover_rate)
        self._breed_mutation = bool(breed_mutation) or self._breed_evolve
        self._has_basic = self._breed_evolve or not (breeds == "optimizer" or breeds == 0)
        if self._reproduction:
            if not self._exchange:
                raise ValueError(
                    "reproduction=True requires exchange=True — the distributed-GA tier is two-good "
                    "(reservation/reproduction criteria are defined over sugar+spice)."
                )
            # reproduction + LLM trade is ENABLED via birth-time capability INHERITANCE (@security
            # REVISE->CLEAR 2026-09-23): a born child receives a parent-DEBITED, conserved, revocable
            # trade cap delegated by the MODEL (`_delegate_trade_cap` -> `CapabilityManager.delegate`),
            # not a freshly minted grant — so the population's aggregate LLM-trade authority stays bounded
            # by the initial grant. This dissolves the old HALT ("agents silently minting NEW privileges
            # through breeding") rather than overriding it, so no waiver is required.
            if decisions == "llm":
                if llm_budget is None:                    # @security gap 1: conservation needs a finite pool
                    raise ValueError(
                        "reproduction=True with decisions='llm' requires a FINITE per-agent llm_budget — "
                        "birth-time capability inheritance conserves a bounded budget across births; an "
                        "unbounded budget makes conservation vacuous (fail-closed; @security gap 1)."
                    )
            elif decisions != "rule":
                raise ValueError(
                    "reproduction=True supports decisions in {'rule','llm'} — 'rule' (Stage C1) or 'llm' "
                    "(capability inheritance, budget-bounded). 'nn' reproduction is still a deferred seam "
                    "(no delegation path reviewed for the frozen-policy trade tier)."
                )
        # Fail-closed validation of the C2 knobs (consistent with the other constructor guards): breeds
        # must be a known label or a fraction in [0,1]; crossover_rate a probability in [0,1].
        if not (breeds in ("optimizer", "basic", "evolve") or (isinstance(breeds, (int, float))
                                                     and 0.0 <= float(breeds) <= 1.0)):
            raise ValueError(
                f"breeds must be 'optimizer' | 'basic' | 'evolve' | a fraction in [0,1] (got {breeds!r})."
            )
        if not (0.0 <= self._crossover_rate <= 1.0):
            raise ValueError(
                f"crossover_rate must be a probability in [0,1] (got {crossover_rate!r})."
            )
        if self._breed_mutation and not self._reproduction:
            raise ValueError(
                ("breeds='evolve'" if self._breed_evolve else "breed_mutation=True")
                + " requires reproduction=True — breed flips are applied at reproduction (there is no "
                "other point at which a new breed is realized)."
            )
        if (self._has_basic or self._herding or self._breed_mutation):
            if not self._exchange or decisions != "rule":
                raise ValueError(
                    "breeds!='optimizer', herding=True, and breed_mutation=True require exchange=True "
                    "with decisions='rule' (the Basic breed values by gamma, not an MRS-markup backend)."
                )
        # ADAPTIVE OPERATOR-RATE CONTROLLER (Stage S10) — OPT-IN, default OFF. A population-level meta-
        # controller (a ModelBackend) that, once per `controller_period` ticks, adjusts the mutation-
        # intensity scale `_r_scale` from ABSTRACT population signals. Model-mediated (Invariant I): the
        # MODEL owns the manager and a single ModelAccess; no agent holds it (no capability leakage into
        # the per-agent trade path). `_r_scale` multiplies the mutation DRAW MAGNITUDE only, never the
        # stored heritable `mut_rate`, so `operator_controller=None` (scale 1.0) is byte-identical.
        self._operator_controller = operator_controller
        self._controller_period = max(1, int(controller_period))
        self._r_scale = 1.0
        # OPT-IN observability recorder (default None ⇒ byte-identical). Forwarded to the model-owned
        # decide_* one-shots; it can only observe (SC1 — it never affects a decision).
        self._decision_recorder = decision_recorder
        self.controller_decisions = 0        # population-level H4 marker (distinct from per-agent)
        self.controller_fallbacks = 0
        self.controller_reasons = {}         # {reason: count} audit breakdown (ok/clamped/rate-limited/…)
        self._controller_mgr = None
        self._controller_cap = None
        if operator_controller is not None:
            if not (self._reproduction and self._exchange and decisions == "rule"):
                raise ValueError(
                    "operator_controller requires reproduction=True, exchange=True, decisions='rule' "
                    "(it tunes the genetic-algorithm mutation scale over the two-good reproduction tier)."
                )
            from augment.manager import CapabilityManager  # lazy: rule path never pulls augment
            self._controller_mgr = CapabilityManager(operator_controller)
            self._controller_cap = self._controller_mgr.grant("__operator_controller__", budget=llm_budget)
        # AMORTIZED PARAM META-CONTROLLER (Stage S3) — OPT-IN, default OFF. At each birth the MODEL asks
        # this backend ONCE (a model-owned one-shot in _reproduce, AFTER make_child, before endowment) for
        # a bounded adjustment to the child's inherited theta/gamma, fail-closed to normal inheritance.
        # POLA: the cap is MODEL-owned (single reused id + a run-level call BUDGET); the child holds NO
        # cap (no leakage into decide_markup). param_controller=None ⇒ no call ⇒ byte-identical (parity).
        self._param_controller = param_controller
        self._param_mgr = None
        self._param_cap = None
        self.param_controller_decisions = 0     # population-level H4 marker (distinct from per-agent)
        self.param_controller_fallbacks = 0
        self.param_controller_reasons = {}      # {reason: count} audit breakdown
        if param_controller is not None:
            if not (self._reproduction and self._exchange and decisions == "rule"):
                raise ValueError(
                    "param_controller requires reproduction=True, exchange=True, decisions='rule' "
                    "(it sets a born child's heritable params via a model-owned one-shot)."
                )
            from augment.manager import CapabilityManager  # lazy
            self._param_mgr = CapabilityManager(param_controller)
            self._param_cap = self._param_mgr.grant("__param_controller__", budget=param_controller_budget)
        # DIRECTED MUTATION (Stage S1) — OPT-IN, default "off". At each birth the child's inherited theta
        # is nudged by an operator: "elitist" (deterministic — toward the theta of the living agent with
        # the most living children, a causal reproductive-fitness signal) or "llm" (a model-owned one-shot
        # bounded signed step, fail-closed). The two are the informed and treatment arms of the S4
        # two-control falsification; "off" is byte-identical (parity).
        if directed_mutation not in ("off", "elitist", "llm"):
            raise ValueError(f"directed_mutation must be 'off'|'elitist'|'llm' (got {directed_mutation!r}).")
        self._directed_mutation = directed_mutation
        self._mut_mgr = None
        self._mut_cap = None
        self._elitist_theta = None          # cached per _reproduce tick (elitist target)
        self.directed_mut_decisions = 0     # population-level H4 marker (llm arm)
        self.directed_mut_fallbacks = 0
        self.directed_mut_reasons = {}      # {reason: count} audit breakdown (llm arm)
        if directed_mutation != "off":
            if not (self._reproduction and self._exchange and decisions == "rule"):
                raise ValueError(
                    "directed_mutation requires reproduction=True, exchange=True, decisions='rule'."
                )
            if directed_mutation == "llm":
                if mutation_controller is None:
                    raise ValueError("directed_mutation='llm' needs a mutation_controller backend.")
                from augment.manager import CapabilityManager  # lazy
                self._mut_mgr = CapabilityManager(mutation_controller)
                self._mut_cap = self._mut_mgr.grant("__mutation_controller__", budget=mutation_budget)
        # POLICY BREED (Stage S2, @security-cleared bounded-DSL) — OPT-IN, default OFF. Agents move by an
        # evolved WEIGHT VECTOR (pure argmax over the scoped candidates); the optional policy_controller
        # LLM-proposes weights ONCE at birth via the model-owned one-shot, fail-closed. NO child cap; per
        # tick the move is pure arithmetic. policy=False ⇒ no policy agents, no weight draws (parity).
        self._policy = bool(policy)
        self._policy_controller = policy_controller
        self._policy_mgr = None
        self._policy_cap = None
        self.policy_proposal_decisions = 0     # population-level H4 marker (S2 llm birth proposal)
        self.policy_proposal_fallbacks = 0
        self.policy_proposal_reasons = {}      # {reason: count} audit breakdown (per-weight decisions)
        if self._policy or policy_controller is not None:
            if not (self._reproduction and self._exchange and decisions == "rule"):
                raise ValueError(
                    "policy / policy_controller require reproduction=True, exchange=True, decisions='rule'."
                )
            if policy_controller is not None:
                from augment.manager import CapabilityManager  # lazy
                self._policy_mgr = CapabilityManager(policy_controller)
                self._policy_cap = self._policy_mgr.grant("__policy_controller__", budget=policy_budget)
        if self._exchange:
            if decisions not in ("rule", "nn", "llm"):
                raise ValueError(f"decisions must be 'rule' | 'nn' | 'llm' (got {decisions!r}).")
            if llm_agents:
                # Config-2 (@security S-1/S-2 COND-PASS): per-agent LLM MOVEMENT over the two-good
                # exchange IS supported — but ONLY when trade stays the breed rule (decisions='rule')
                # and the policy tier is off. Trade-LLM for the evolve breed is @security HALT (d): the
                # Basic/evolve breed values by gamma-CES and never consults the MRS markup, so an LLM
                # trade seam there is incoherent. Any other combination stays refused (fail-closed).
                if decisions != "rule":
                    raise NotImplementedError(
                        "exchange=True with llm_agents requires decisions='rule' — per-agent LLM TRADE "
                        "is not combined with LLM movement here (@security HALT d for the evolve breed)."
                    )
                if self._policy or policy_controller is not None:
                    raise NotImplementedError(
                        "exchange=True with llm_agents is not combined with the policy tier."
                    )
                self._llm_movement_2g = True
            self.field = SugarField(width, height, growback=growback, goods=("sugar", "spice"))
            if self._landscape == "split":
                # SW->NE diagonal split: sugar-only y>x triangle, spice-only y<x triangle (supply chain).
                self._build_split_landscape(width, height)
            else:
                self._build_two_good_landscape(width, height)
            # LANDSCAPE SEPARATION knob (opt-in, default 0 = no-op). Pushes each patch toward its
            # locally-dominant good, spatially separating sugar and spice. Applied to CAPACITY here at
            # construction (before agents), so growback maintains it; the 0 guard skips the call so the
            # default landscape stays byte-identical (parity firewall). (Guarded off under "split".)
            if self._separation:
                self._apply_separation(width, height)
            # Map-bias slider AFTER separation: separation is per-patch conserving (it preserves each
            # patch's sugar+spice total), so applying the global scale last makes the reported balance
            # equal `sugar_bias` regardless of the separation setting.
            if self._sugar_bias != 0.0:
                self._apply_sugar_bias(width, height)
            self._market = Market(self.grid)
            # Trade decision backend (D2 reservation-price lever) — EITHER-OR: `nn` | `llm`. Both ride ONE
            # CapabilityManager (grant/budget/revoke/telemetry). `nn` self-provisions a frozen sklearn
            # policy if no backend is injected; `llm` requires an injected ModelBackend (fail-closed).
            if decisions in ("nn", "llm"):
                trade_backend = backend
                if trade_backend is None:
                    if decisions == "nn":
                        from augment.backends.sklearn_markup_backend import default_markup_backend
                        trade_backend = default_markup_backend(seed=seed)
                    else:
                        raise ValueError(
                            "decisions='llm' needs an injected backend=(ModelBackend); none given "
                            "(fail-closed — a run must never claim an LLM tier while running the rule)."
                        )
                from augment.manager import CapabilityManager  # lazy: rule path never pulls augment
                self._trade_manager = CapabilityManager(trade_backend)
        else:
            self.field = SugarField(width, height, growback=growback)
            self._build_landscape(width, height)
            self._market = None

        # LLM movement tier — OPT-IN, default OFF (single-good only). `llm_agents`: False (all plain Rule M,
        # unchanged) | True (all LLM) | a fraction in (0,1] (that share LLM, rng-selected). When ANY LLM
        # agent exists a `backend` (a `ModelBackend`) MUST be injected: fail-closed, so a misconfigured run
        # can NEVER masquerade as a plain one (adversarial H4). Confinement + harness live inside the
        # injected backend; this model stays backend-agnostic and testable with a stub at zero spend.
        self._llm_agents = llm_agents
        # Script mode (experimental since 1.2; `augment.script`, seam `sugarscape.rule_m`; single-good LLMSugarAgent
        # movement only). Prose (default) is unchanged.
        self._llm_script = script_options_from(llm_prompt, llm_script, llm_agents)
        if self._llm_script is not None and exchange:
            raise ValueError("llm_prompt='script' is defined for single-good LLMSugarAgent movement only (exchange=False)")
        if llm_agents and backend is None:
            raise ValueError(
                "llm_agents is set but no backend was injected — refusing to run plain while claiming "
                "LLM (fail-closed). Pass backend=augmented_goose_backend(...) or a test stub."
            )
        if backend is not None:
            from augment.manager import CapabilityManager  # lazy: plain model never pulls augment
            self._manager = CapabilityManager(backend)
        else:
            self._manager = None
        self.llm_decisions = 0        # H4 telemetry: LLM-decided agent-steps over the run
        self.fallback_decisions = 0   # agent-steps that fell back to the deterministic Rule-M default
        self.no_decisions = 0         # script-mode agent-steps with an unusable reply (no move; no substitute)
        self.agree_decisions = 0      # LLM-decided steps whose pick was in the Rule-M optimal set (accuracy)

        cells = [(x, y) for x in range(width) for y in range(height)]
        self.rng.shuffle(cells)
        if n > len(cells):
            raise ValueError("more agents than cells")

        if self._exchange:
            self._build_two_good_agents(n, cells, vision_max, metabolism_max, spice_metabolism_max,
                                        sugar_min, sugar_max, spice_min, spice_max)
            self.collect("population", lambda m: len(m.agents))
            self.collect("total_sugar", lambda m: sum(ag.good["sugar"] for ag in m.agents))
            self.collect("total_spice", lambda m: sum(ag.good["spice"] for ag in m.agents))
            self.collect("average_price", lambda m: m._market.period_price)
            # Transactions time (the paper's "Measuring Time"): units settled this tick, and the spread of their
            # prices. Bookkeeping only (no draw), so trajectories are unchanged; the viewer sums `exchanges`.
            self.collect("exchanges", lambda m: len(m._market.period_prices))
            self.collect("price_dispersion", lambda m: _price_dispersion(m._market.period_prices))
            if self._reproduction:
                # Distributed-GA fitness analogues (paper §"Results"): capital = number of firms/agents
                # (each agent is a unit of capital), Y = total wealth (both goods), TFP A = Y/K, and the
                # mean reproduction ratio θ across the population (tracks the evolving fitness function).
                self.collect("births", lambda m: m.births)
                # `capital` is a deliberate GA-framing ALIAS of `population` (each agent = a unit of
                # capital / a firm); kept as its own named series so the macro reading (K in A=Y/K) is
                # legible alongside the demographic `population` series.
                self.collect("capital", lambda m: len(m.agents))
                self.collect("tfp", lambda m: _total_factor_productivity(m))
                self.collect("mean_theta", lambda m: (
                    sum(ag.theta for ag in m.agents) / len(m.agents)) if m.agents else 0.0)
                # mean mutation rate r across the population. NOTE: informative only when r is HERITABLE —
                # i.e. for the Basic breed (Optimizer children redraw r fresh, so an Optimizer-only run
                # pins mean_r near the draw-distribution mean by construction). Used by the E4 search-
                # dynamics experiment to look for the paper's mutation-rate self-regulation.
                self.collect("mean_r", lambda m: (
                    sum(ag.mut_rate for ag in m.agents) / len(m.agents)) if m.agents else 0.0)
                # mean living-offspring count — per-agent reproductive-fitness telemetry; it is also the
                # herding fitness signal the Basic breed will read in Stage C2.
                self.collect("mean_children", lambda m: (
                    sum(ag.n_children for ag in m.agents) / len(m.agents)) if m.agents else 0.0)
                if self._operator_controller is not None:
                    # S10 telemetry: the meta-controller's current mutation-intensity scale over time.
                    self.collect("r_scale", lambda m: m._r_scale)
            if self._has_basic or self._breed_mutation:
                # Heuristic-breed telemetry: share of the population that is Basic, and the mean Basic
                # reservation ratio gamma (tracks where the heuristic strategy converges). Registered
                # when breed_mutation is on too, since Basics can then appear from an all-Optimizer start.
                self.collect("basic_share", lambda m: (
                    sum(1 for a in m.agents if a.breed == "basic") / len(m.agents)) if m.agents else 0.0)
                self.collect("mean_gamma", lambda m: _mean_gamma(m))
            if self._herding:
                self.collect("herder_share", lambda m: (
                    sum(1 for a in m.agents if a.herder) / len(m.agents)) if m.agents else 0.0)
            if self._agentic_harness:
                self.collect("harness_share", lambda m: (
                    sum(1 for a in m.agents if a.uses_harness) / len(m.agents)) if m.agents else 0.0)
            return

        for i in range(n):
            vision = self.rng.randint(self._vision_min, vision_max)
            metabolism = self.rng.randint(self._metabolism_min, metabolism_max)
            sugar = self.rng.randint(sugar_min, sugar_max)
            is_llm = self._select_llm(llm_agents)
            cls = (llm_agent_cls or LLMSugarAgent) if is_llm else SugarAgent
            # construct, place (view is bound to position), then endow the scoped view (+ model if LLM).
            a = cls(aid=i, vision=vision, metabolism=metabolism, sugar=sugar, endowment=Endowment())
            self._assign_harness(a, i)   # off-sequence draw; no-op (False, no draw) when the switch is off
            self.grid.place(a, cells[i])
            caps = dict(
                sugar=SugarView(self.grid, self.field, a, vision),
                rng=self.rng_substream(i),  # private stream for the rule-M random tie-break (POLA)
            )
            if is_llm:
                # the ONLY added authority: a mediated model handle (budget-bounded, revocable).
                caps["model"] = self._manager.grant(i, budget=llm_budget)
                if self._llm_script is not None:
                    from augment.script import configure_agent
                    configure_agent(a, self._llm_script)
            a.endowment = Endowment(**caps)
            self.add(a)

        self.collect("population", lambda m: len(m.agents))
        self.collect("total_sugar", lambda m: sum(ag.sugar for ag in m.agents))
        if self._agentic_harness:
            self.collect("harness_share", lambda m: (
                sum(1 for a in m.agents if a.uses_harness) / len(m.agents)) if m.agents else 0.0)

    def _build_two_good_agents(self, n, cells, vision_max, metabolism_max, spice_metabolism_max,
                               sugar_min, sugar_max, spice_min, spice_max) -> None:
        """Construct the two-good exchange population (used ONLY when exchange=True — separate rng regime
        from the single-good path, which is left byte-identical).

        Parity firewall: the distributed-GA genome (`theta`, `mut_rate`) is drawn ONLY when
        `reproduction=True`, and those draws come AFTER every existing per-agent draw, so with
        reproduction OFF the rng draw order — and therefore every existing exchange test — is untouched.
        The genome draws use each agent's OWN private substream (POLA + cross-process reproducibility),
        not the shared model rng, so they cannot perturb the model-rng sequence either."""
        for i in range(n):
            vision = self.rng.randint(self._vision_min, vision_max)
            m_sugar = self.rng.randint(self._metabolism_min, metabolism_max)
            m_spice = self.rng.randint(self._spice_metabolism_min, spice_metabolism_max)
            sugar = self.rng.randint(sugar_min, sugar_max)
            spice = self.rng.randint(spice_min, spice_max)
            is_basic = self._select_basic()          # no model-rng draw unless breeds is a fraction
            theta = mut_rate = delta = 0.0
            gamma = 1.0
            herder, herd_metric = False, "wealth"
            # Genome is drawn only when a GA/heuristic/herding/breed-mutation tier is active; with all off
            # the exchange path draws nothing extra (parity). Draws come from a DISTINCT ("genome", i)
            # substream so they never correlate with the agent's movement rng and never touch model rng.
            weights = None
            if self._reproduction or self._has_basic or self._herding or self._breed_mutation or self._policy:
                sub = self.rng_substream(("genome", i))
                theta = draw_theta(sub)
                mut_rate = draw_mut_rate(sub)
                # gamma/delta drawn for a Basic (it USES them) and, when breed_mutation is on, for an
                # Optimizer too (LATENT — carried so a future flip to Basic inherits accumulated values).
                # With breed_mutation off, an Optimizer draws no gamma/delta → C2 draw order preserved.
                if is_basic or self._breed_mutation:
                    gamma = draw_gamma(sub)
                    delta = draw_delta(sub)
                if self._herding:                     # initial herder mix (spreads later via inheritance)
                    herder = sub.random() < 0.5
                    herd_metric = "children" if sub.random() < 0.5 else "wealth"
                if self._policy:                      # S2: initial movement-policy weight genome
                    weights = draw_weights(sub)
            if self._policy:
                a = PolicyTwoGoodAgent(aid=i, vision=vision, metabolism_sugar=m_sugar,
                                       metabolism_spice=m_spice, sugar=sugar, spice=spice,
                                       endowment=Endowment(), theta=theta, mut_rate=mut_rate,
                                       herder=herder, herd_metric=herd_metric, weights=weights)
            elif is_basic:
                a = BasicTwoGoodAgent(aid=i, vision=vision, metabolism_sugar=m_sugar,
                                      metabolism_spice=m_spice, sugar=sugar, spice=spice,
                                      endowment=Endowment(), theta=theta, mut_rate=mut_rate,
                                      gamma=gamma, delta=delta, herder=herder, herd_metric=herd_metric)
            else:
                a = TwoGoodSugarAgent(aid=i, vision=vision, metabolism_sugar=m_sugar,
                                      metabolism_spice=m_spice, sugar=sugar, spice=spice,
                                      endowment=Endowment(), theta=theta, mut_rate=mut_rate,
                                      gamma=gamma, delta=delta,   # latent for Optimizers (breed_mutation)
                                      herder=herder, herd_metric=herd_metric)
            self._assign_harness(a, i)   # off-sequence draw; no-op when the switch is off
            self.grid.place(a, cells[i])
            caps = dict(
                resource=ResourceView(self.grid, self.field, a, vision),
                rng=self.rng_substream(i),
            )
            if self._trade_manager is not None:
                # The ONLY added authority for the trade tier: a mediated model handle (budget-bounded,
                # revocable). Its use is confined to the reservation-price (D2) markup; the model still
                # owns matching + settlement (Invariant I).
                caps["model"] = self._trade_manager.grant(i, budget=self._trade_budget)
            elif self._llm_movement_2g:
                # Config-2 per-agent LLM MOVEMENT: a budget-bounded, revocable movement `model` cap
                # carrying the agent's GA-evolved sampling recipe. gen-0 genome = provider defaults
                # (draw_genome consumes NO rng, so parity holds); divergence begins at reproduction.
                from augment.llm_params import draw_genome
                genome = draw_genome(self._llm_provider, self._llm_model)
                caps["model"] = self._mint_movement_cap(a, i, genome)
            a.endowment = Endowment(**caps)
            self.add(a)

    def _mint_movement_cap(self, agent, aid, genome):
        """Config-2: bind the agent's GA-evolved `llm_params` genome and mint its budget-bounded,
        REVOCABLE movement `model` cap (via the model-owned manager), carrying the derived egress_safe
        sampling recipe (`to_call_kwargs`). The MODEL owns the manager; the agent holds only the
        attenuated handle (POLA). Unknown provider/model ⇒ empty genome ⇒ `sampling=None` (provider
        defaults, parity). Returns the ModelAccess to place in the agent's endowment."""
        from augment.llm_params import to_call_kwargs
        provider, model = self._llm_provider, self._llm_model
        agent.llm_params = dict(genome)
        agent.llm_pm = (provider, model)
        sampling = to_call_kwargs(provider, model, genome) if (provider and model) else None
        return self._manager.grant(aid, budget=self._llm_budget, sampling=(sampling or None))

    def _delegate_trade_cap(self, parent, child_aid):
        """Birth-time trade-capability INHERITANCE (@security-cleared 2026-09-23). Carve HALF the parent's
        REMAINING trade budget for the child and mint a conserved, revocable trade `model` cap through the
        manager (parent-debited — aggregate authority bounded by the initial grant). Mirrors the goods
        gift (parent gives half of each reproduction criterion): deep lineages attenuate geometrically and
        fail-close to the pure rule once a lineage's budget is exhausted. The MODEL owns the manager; the
        child holds only the delegated, attenuated handle (POLA). Returns None (child trades by rule) if
        the parent is somehow unbudgeted — a guard-should-prevent case handled defensively, never raising
        mid-reproduction. This is the SOLE birth-time trade mint (no fresh-budget `grant` for children)."""
        rem = self._trade_manager.remaining_budget(parent.aid)
        if rem is None:
            return None                                   # unbudgeted parent (guard prevents) -> rule tier
        k = rem // 2                                       # half the remaining, like the goods gift (>=0)
        parent_handle = parent.cap("model")                # the parent's own trade ModelAccess handle
        return parent_handle.delegate_child(child_aid, budget=k, token_id=("trade", child_aid))

    def _select_llm(self, llm_agents: object) -> bool:
        """Per-agent LLM selection. `False`/0 → no draw (plain rng stream preserved, byte-identical);
        `True`/1 → all LLM (no draw); a fraction in (0,1) → a Bernoulli draw from the model rng."""
        if llm_agents is False or llm_agents == 0:
            return False
        if llm_agents is True or llm_agents == 1:
            return True
        return self.rng.random() < float(llm_agents)

    def _select_basic(self) -> bool:
        """Per-agent gen-0 breed selection (mirrors `_select_llm`). `breeds="optimizer"`/0 → no draw (byte-
        identical); `"basic"`/1 → all Basic (no draw); a fraction in (0,1) → a model-rng Bernoulli draw;
        `"evolve"` → GA-determined breed, seeded 50/50 per agent (Bernoulli 0.5) so competition + mutation +
        selection can take over from a mixed start."""
        b = self._breeds
        if b == "evolve":
            return self.rng.random() < 0.5
        if b == "optimizer" or b == 0:
            return False
        if b == "basic" or b == 1:
            return True
        return self.rng.random() < float(b)

    def _assign_harness(self, agent, aid) -> None:
        """Set a gen-0 agent's minimal-harness membership from a DEDICATED `("harness", aid)` substream —
        off the main/genome streams, so enabling a minimal harness never perturbs any other draw (parity
        + placebo). A no-op that returns False WITHOUT drawing when the master switch is off."""
        from augment.harness import assign_uses_harness  # lazy: plain path never imports it
        agent.uses_harness = assign_uses_harness(
            self._agentic_harness, self._harness_prob, self.rng_substream(("harness", aid)))

    def _build_landscape(self, width: int, height: int) -> None:
        peaks = ((round(0.70 * width), round(0.30 * height)),
                 (round(0.30 * width), round(0.70 * height)))
        for x in range(width):
            for y in range(height):
                cap = 0
                for px, py in peaks:
                    d = ((x - px) ** 2 + (y - py) ** 2) ** 0.5
                    for radius, ring_cap in self._RINGS:
                        if d <= radius:
                            cap = max(cap, ring_cap)
                            break
                self.field.set_capacity((x, y), cap)

    def _build_two_good_landscape(self, width: int, height: int) -> None:
        """Two OPPOSED pairs of peaks (Epstein & Axtell ch. 4): sugar NE/SW, spice NW/SE — so the two
        goods are spatially anti-correlated and gains from trade are geographically structured."""
        good_peaks = {
            "sugar": ((round(0.70 * width), round(0.30 * height)),
                      (round(0.30 * width), round(0.70 * height))),
            "spice": ((round(0.30 * width), round(0.30 * height)),
                      (round(0.70 * width), round(0.70 * height))),
        }
        for good, peaks in good_peaks.items():
            for x in range(width):
                for y in range(height):
                    cap = 0
                    for px, py in peaks:
                        d = ((x - px) ** 2 + (y - py) ** 2) ** 0.5
                        for radius, ring_cap in self._RINGS:
                            if d <= radius:
                                cap = max(cap, ring_cap)
                                break
                    self.field.set_capacity((x, y), cap, good)

    def _build_split_landscape(self, width: int, height: int) -> None:
        """SUPPLY-CHAIN map: the field is cut along the SW->NE diagonal, but the two mountains sit ON that
        line so it runs through the MIDDLE of each — bisecting them into a sugar face and a spice face.

        The dividing line runs from the SW corner (bottom-left) to the NE corner (top-right) — the
        ANTI-diagonal `sx + sy == 1` on normalized patch centers `sx=(x+0.5)/w`, `sy=(y+0.5)/h` (with the
        viewer's y-DOWN screen convention, this renders bottom-left → top-right). Two mountains sit at the
        SW quadrant (0.3w, 0.7h) and the NE quadrant (0.7w, 0.3h) — both ON the line (sx+sy==1). The line
        bisects each: its NW face (`sx+sy < 1`) yields SUGAR, its SE face (`sx+sy >= 1`, incl. the line
        itself) yields SPICE, so BOTH goods sit within a step or two of every hilltop. An agent living on a
        mountain reaches sugar AND spice locally — no forced long migration, so no UNNECESSARY die-offs —
        yet a patch still yields at most ONE good, preserving the geographically-forced supply chain (cross
        the ridge, or trade across it, to hold both). Each patch's cap is the STRONGER of the two mountains
        (max over both peaks), so both hills feed both goods symmetrically. EVERY patch is assigned to a
        side — there is NO empty seam; the line runs through the peaks, so the border is the richest ground.
        Correct for non-square grids. rng-free and per-patch independent (no draw-order/determinism effect)."""
        hill_sw = (round(0.30 * width), round(0.70 * height))   # SW quadrant, ON the SW->NE line
        hill_ne = (round(0.70 * width), round(0.30 * height))   # NE quadrant, ON the SW->NE line

        def ring_cap(x: int, y: int, peak) -> int:
            px, py = peak
            d = ((x - px) ** 2 + (y - py) ** 2) ** 0.5
            for radius, cap in self._RINGS:
                if d <= radius:
                    return cap
            return 0

        def hill_cap(x: int, y: int) -> int:
            """Elevation at (x,y): the stronger of the two mountains, so each hill feeds the good on
            whichever side of the line the patch falls — both goods peak at both hilltops."""
            return max(ring_cap(x, y, hill_sw), ring_cap(x, y, hill_ne))

        for x in range(width):
            for y in range(height):
                sx, sy = (x + 0.5) / width, (y + 0.5) / height
                r = hill_cap(x, y)
                if sx + sy < 1.0:                             # NW face of the ridge -> sugar
                    self.field.set_capacity((x, y), r, "sugar")
                    self.field.set_capacity((x, y), 0, "spice")
                else:                                         # SE face incl. the line itself -> spice
                    self.field.set_capacity((x, y), 0, "sugar")
                    self.field.set_capacity((x, y), r, "spice")

    def _apply_separation(self, width: int, height: int) -> None:
        """Increase the spatial separation of sugar and spice by pushing every patch toward its
        locally-dominant good. CONSTRUCTION-ONLY (writes capacity, which `set_capacity` also mirrors
        into value — a resource injection if ever called mid-run).

        The dividing line is the per-patch zero contour of ``D = sugar_cap - spice_cap``: ``D>0`` is the
        sugar side, ``D<0`` the spice side, ``D==0`` on the line. For each patch we TRADE up to
        ``self._separation`` units from the minority good into the majority good — a 1:1 swap that
        CONSERVES the patch's total (sugar+spice). The donor is clamped to its own stock, so a patch
        whose minority good is already 0 cannot compensate (the "edge" rule: no negative capacity). On
        the line (``D==0``) there is no preferred direction, so the patch is left mixed — at every
        separation value — which is why full separation is near-total, not total (a thin diagonal seam
        of ``sugar_cap==spice_cap`` persists on the default map).

        rng-free and per-patch independent, so it cannot perturb the agent draw order or determinism;
        ``self._separation == 0`` is guarded upstream (this never runs), so the default map is
        byte-identical (parity firewall)."""
        k = self._separation
        for x in range(width):
            for y in range(height):
                cell = (x, y)
                s = self.field.capacity_at(cell, "sugar")     # read BOTH originals before writing either
                p = self.field.capacity_at(cell, "spice")     # (no recompute aliasing)
                if s > p:                                      # sugar side: donate spice -> sugar
                    move = min(k, p)
                    if move:
                        self.field.set_capacity(cell, s + move, "sugar")
                        self.field.set_capacity(cell, p - move, "spice")
                elif p > s:                                    # spice side: donate sugar -> spice
                    move = min(k, s)
                    if move:
                        self.field.set_capacity(cell, s - move, "sugar")
                        self.field.set_capacity(cell, p + move, "spice")
                # s == p (on the dividing line): no preferred side, left unchanged.

    def _apply_sugar_bias(self, width: int, height: int) -> None:
        """Bias the whole map toward sugar or spice (CONSTRUCTION-ONLY). Scale every patch's sugar
        capacity by ``(1 + sugar_bias)`` and spice capacity by ``(1 - sugar_bias)`` so the global balance
        metric equals ``sugar_bias`` (see `sugar_spice_balance`). rng-free and per-patch independent, so
        it never perturbs the agent draw order; guarded upstream at ``sugar_bias == 0`` so the default
        landscape is byte-identical. Capacities become non-integer — sugar is a real-valued good in the
        exchange tier, and spice already is — so harvest of both goods is float under a non-zero bias."""
        b = self._sugar_bias
        for x in range(width):
            for y in range(height):
                cell = (x, y)
                s = self.field.capacity_at(cell, "sugar")
                p = self.field.capacity_at(cell, "spice")
                self.field.set_capacity(cell, s * (1.0 + b), "sugar")
                self.field.set_capacity(cell, p * (1.0 - b), "spice")

    def sugar_spice_balance(self) -> float:
        """The map's global sugar/spice balance: ``(Σsugar_cap − Σspice_cap)/(Σsugar_cap + Σspice_cap)``
        over all patches — 0.0 balanced, → +1 sugar-only, → −1 spice-only. This is the "slider value":
        it equals the `sugar_bias` constructor argument whenever the base map is symmetric
        (Σsugar_cap == Σspice_cap, true for the default opposed landscape). Returns 0.0 for a single-good
        model (no spice)."""
        if not self._exchange:
            return 0.0
        s = sum(self.field.capacity_at((x, y), "sugar")
                for x in range(self.grid.width) for y in range(self.grid.height))
        p = sum(self.field.capacity_at((x, y), "spice")
                for x in range(self.grid.width) for y in range(self.grid.height))
        total = s + p
        return (s - p) / total if total else 0.0

    def _reap(self) -> None:
        dead = [a for a in self.agents if not a.alive]
        for a in dead:
            # Price-convergence diagnostic (two-good only): tally the goods each dead agent carries out
            # of the world. Under the integer-sugar / float-spice asymmetry + Leontief ("either") death,
            # agents die disproportionately of sugar-starvation while holding positive spice, so this
            # sum runs sugar-negative / spice-positive — the observable signature of the emergent
            # integer-field selection that biases the reproduction-Optimizer price below 1. See the
            # 2026-W38 price-convergence remediation plan; it is a KNOWN, conserved artifact, not a bug.
            if self._exchange and hasattr(a, "good"):
                self.goods_lost_on_death["sugar"] += a.good["sugar"]
                self.goods_lost_on_death["spice"] += a.good["spice"]
            # Config-2 (@security S-2 cond b): withdraw the dead agent's movement authority immediately,
            # fail-closed — a reaped agent id can never reach the backend again, and its per-agent budget
            # is released. Revocation is idempotent + harmless for an agent that never held a movement cap.
            if self._llm_movement_2g and self._manager is not None:
                self._manager.revoke(a.aid)
            self.grid.remove(a)
        if dead:
            self.agents = [a for a in self.agents if a.alive]

    def step(self) -> None:
        self.field.grow()                          # Rule G
        self.scheduler.step(self.agents, self.rng)  # Rule M (per agent: move + harvest)
        if self._agentic_harness:
            # Telemetry only: tally the living harness agents that just acted (one movement decision each,
            # routed through minimal_decide). Pure observation — never affects a decision or the rng.
            # Exact on the RULE path (every living agent's movement `_choose` goes through `_harnessed`).
            # The harness and LLM tiers are not designed to be combined; if `llm_agents` were also set, an
            # `LLMSugarAgent`'s movement bypasses the harness seam, so a harness-flagged LLM agent would be
            # over-counted here — a gate to resolve before ever unifying the two "who decides" axes.
            self.harness_decisions += sum(1 for a in self.agents if a.alive and a.uses_harness)
        if self._exchange:
            # Trade tier: each augmented agent decides its reservation markup ONCE (from own state + the
            # PUBLIC previous-period price), then Rule T (trade), then metabolism/death — trade BEFORE
            # metabolism so agents can trade to survive. The model-owned Market does all matching +
            # settlement (Invariant I); agents only ever quote from their own state.
            if self._trade_manager is not None:
                public_price = self._market.period_price   # previous tick's public gmean (nan on tick 1)
                for a in self.agents:
                    if a.alive:
                        a.decide_markup(public_price)
            self._market.run([a for a in self.agents if a.alive], self.rng)
            if self._trade_manager is not None:
                # H4 telemetry: tally whether the backend actually decided each agent's reservation.
                for a in self.agents:
                    if getattr(a, "decided_by", None) is not None:
                        if a.decided_by == "llm":
                            self.trade_backend_decisions += 1
                        else:
                            self.trade_fallback_decisions += 1
                        a.decided_by = None
            if self._herding:
                self._herd()               # crossover (= herding) — model-mediated, after trade
            if self._has_basic:
                for a in self.agents:      # Basic end-of-period preference adjustment (Δγ via δ)
                    if a.alive and a.breed == "basic":
                        a.reservation_check()
            for a in self.agents:
                if a.alive:
                    a.pay_metabolism()   # fixed Leontief rule: die if EITHER good depletes
        if self._manager is not None:
            # H4 telemetry: tally who decided this tick (once per acting LLM agent), then reset the marker.
            # Single-good LLM movement (LLMSugarAgent) AND Config-2 two-good LLM movement both mark
            # `decided_by` in their `_choose`; the latter's marker can ONLY come from movement here, since
            # trade stays the rule (decisions='rule' ⇒ no trade manager, decide_markup never runs).
            for a in self.agents:
                if a.decided_by is not None and (isinstance(a, LLMSugarAgent) or self._llm_movement_2g):
                    if a.decided_by == "llm":
                        self.llm_decisions += 1
                        if getattr(a, "agreed", None):   # accuracy: pick ∈ Rule-M optimal set (single-good only)
                            self.agree_decisions += 1
                    elif a.decided_by == "none":
                        self.no_decisions += 1        # script mode: no decision (the agent stayed)
                    else:
                        self.fallback_decisions += 1
                    a.decided_by = None
                    if getattr(a, "agreed", None) is not None:
                        a.agreed = None
        if self._operator_controller is not None and self.ticks % self._controller_period == 0:
            self._control_operators()  # S10: population-level mutation-scale meta-controller
        self._reap()                   # remove the starved FIRST, so cells freed by death this tick
        if self._reproduction:         # are available birth cells (a dead-but-unreaped neighbour must
            self._reproduce()          # not block a fertile agent's birth). Children born here are
        self.ticks += 1                # alive and are not reaped until a later tick.
        self._record()

    def _control_operators(self) -> None:
        """S10 — MODEL-MEDIATED adaptive operator-rate control. Once per window, build an ABSTRACT
        population signal (no Sugarscape surface) and ask the model-owned controller backend for a
        bounded adjustment to `_r_scale` (the mutation-intensity scale), fail-closed to unchanged. The
        MODEL owns the capability; no agent holds it (no leakage into the per-agent trade path)."""
        from models.sugarscape_control import encode_population_signal, decide_operator_scale
        pop = len(self.agents)
        cap_series = self.data("capital") if "capital" in self._collectors else self.data("population")
        capital_delta = (cap_series[-1] - cap_series[-2]) if len(cap_series) >= 2 else 0.0
        thetas = [a.theta for a in self.agents]
        diversity = (max(thetas) - min(thetas)) if len(thetas) > 1 else 0.0
        signal = encode_population_signal(pop, capital_delta, diversity, self.births)
        self._r_scale, decided_by, reason = decide_operator_scale(self._controller_cap, signal,
                                                                  self._r_scale,
                                                                  recorder=self._decision_recorder)
        self.controller_reasons[reason] = self.controller_reasons.get(reason, 0) + 1
        if decided_by == "llm":
            self.controller_decisions += 1
        else:
            self.controller_fallbacks += 1

    def _reproduce(self) -> None:
        """Distributed-GA reproduction phase (Stage C1) — MODEL-MEDIATED (Invariant I).

        The paper models market growth as asexual firm reproduction: an agent that has EXCEEDED its
        reproduction criteria in both goods spawns a child, gives it HALF of each criterion (a
        parent-debited transfer — goods are conserved), and passes on its `theta` with mutation. Here
        the MODEL performs every step: it reads each parent's own-state eligibility (`can_reproduce`),
        finds an empty von-Neumann birth cell, computes the child genome from the PARENT's private
        substream, debits the parent, and constructs + places + endows the child. A parent never
        spawns, reads another agent, or mints a capability — its whole role is reporting eligibility
        and holding its own genome.

        Determinism/parity: iterate a SNAPSHOT taken before any birth (children are appended but do not
        act or reproduce until the next tick); a parent that starved this tick does not reproduce; all
        child-creation randomness comes from the parent's substream, so seeded runs are reproducible and
        reproduction=False is byte-identical (this method never runs)."""
        if self._directed_mutation == "elitist":    # S1: cache the elitist target once per tick (O(pop))
            self._elitist_theta = self._fittest_theta()
        for parent in list(self.agents):            # snapshot — never iterate the list we append to
            if not parent.can_reproduce():
                continue
            here = self.grid.position_of(parent)
            empties = [c for c in self.grid.neighbourhood(here, radius=1, moore=False)
                       if self.grid.occupant(c) is None]
            if not empties:
                continue                            # no room to place a child this tick
            rng = parent.cap("rng")                 # ALL child-creation draws from the parent's stream
            birth_cell = empties[0] if len(empties) == 1 else rng.choice(empties)
            crit = parent.reproduction_criteria()
            # FLOAT-SUGAR fix (price-convergence remediation): the child receives the EXACT half of each
            # reproduction criterion, sugar included. The former `int(gift["sugar"])` floored the sugar
            # gift, systematically short-changing the child's sugar (spice was never floored) — a raw
            # integer-sugar asymmetry that biased the reproduction-Optimizer market price below 1. Sugar
            # is now a real-valued good in the exchange tier, symmetric with spice; conservation stays
            # exact (the parent is debited the same float). Only the reproduction path is affected.
            gift = {g: crit[g] / 2.0 for g in parent.good}          # child gets exactly half each criterion
            for g in parent.good:                                   # parent-debited transfer (Invariant I)
                parent.good[g] -= gift[g]
            parent.sugar = parent.good["sugar"]
            child_aid = self._next_aid
            self._next_aid += 1
            # Breed-agnostic child construction: the parent's own `make_child` inherits+mutates the
            # traits its breed carries (Optimizer: theta only, r fresh — byte-identical to Stage C1;
            # Basic: theta/gamma/delta/r). `self._herding` gates the extra Boolean-inheritance draws.
            child = parent.make_child(child_aid, gift, rng, self._herding, self._breed_mutation,
                                      self._r_scale)
            if self._agentic_harness:
                # Heritable minimal-harness membership. CRITICAL (audit): drawn from a DEDICATED
                # `("harness", child_aid)` substream, NOT the parent's `rng` — mutating on the parent
                # stream would shift its birth-cell / future movement draws and break the placebo
                # (minimal-harness-on must equal off). `make_child` itself draws nothing for the harness.
                # Clamped False (no draw) when the switch is off, so it can never be inherited True then.
                from augment.harness import inherit_uses_harness
                child.uses_harness = inherit_uses_harness(
                    self._agentic_harness, parent.uses_harness, child.mut_rate,
                    self.rng_substream(("harness", child_aid)))
            if self._param_controller is not None:
                self._apply_param_controller(child)   # S3: model-owned one-shot, AFTER make_child
            if self._directed_mutation != "off":
                self._apply_directed_mutation(child)   # S1: elitist / llm directed mutation of theta
            if self._policy_controller is not None and child.breed == "policy":
                self._apply_policy_controller(child)   # S2: model-owned birth weight proposal
            self.grid.place(child, birth_cell)
            # POLA: the child reaches the world ONLY through a scoped ResourceView + its own private rng
            # substream (keyed on its unique id) — the same endowment the model mints for gen-0 agents,
            # and no more. It never holds the field, the grid, the model, or a trade capability.
            child_caps = dict(
                resource=ResourceView(self.grid, self.field, child, parent.vision),
                rng=self.rng_substream(child_aid),
            )
            if self._llm_movement_2g and self._manager is not None:
                # Config-2 (@security S-2): the GA evolves the LLM sampling params. The child INHERITS +
                # MUTATES the parent's genome at rate `child.mut_rate`, drawn from a DEDICATED
                # ("llm_params", child_aid) substream — NOT the parent's rng (cond d: parent-stream draws
                # would shift its movement/birth-cell sequence and break parity). Then a fresh, budget-
                # bounded, REVOCABLE movement cap is minted carrying the child's evolved recipe. Market-
                # exit selection (`_reap`) prunes unfit genomes, so the population converges toward the
                # best workflow-following sampling parameters.
                from augment.llm_params import mutate_genome
                child_genome = mutate_genome(
                    self._llm_provider, self._llm_model, parent.llm_params or {},
                    child.mut_rate, self.rng_substream(("llm_params", child_aid)))
                child_caps["model"] = self._mint_movement_cap(child, child_aid, child_genome)
            elif self._trade_manager is not None and self._decisions == "llm":
                # LLM TRADE + reproduction: DELEGATE a parent-DEBITED, conserved, revocable trade `model`
                # cap to the child (@security REVISE->CLEAR 2026-09-23 — capability inheritance). Mirrors
                # the movement mint above, but the child's budget is carved out of the parent's remaining
                # budget, so the population's aggregate LLM-trade authority stays bounded by the initial
                # grant (a birth SPLITS authority, never mints new). The MODEL mints via the manager
                # (Invariant I); this is the SOLE birth-time trade-mint path (@security gap 2).
                child_cap = self._delegate_trade_cap(parent, child_aid)
                if child_cap is not None:
                    child_caps["model"] = child_cap
            child.endowment = Endowment(**child_caps)
            self.add(child)
            parent.n_children += 1
            self.births += 1

    def _apply_param_controller(self, child) -> None:
        """S3 — MODEL-MEDIATED born-child parameter one-shot. Ask the model-owned param backend for a
        bounded integer adjustment (fail-closed to 0 = no change) and apply it multiplicatively to the
        child's inherited `theta` (and `gamma` for a Basic child), clamped to legal ranges. The MODEL
        holds the capability; the child holds none. Runs AFTER `make_child`, so the parent-rng draw order
        is untouched (parity when off). A run-level call budget caps total calls across all births."""
        from models.sugarscape_control import decide_birth_adjustment
        steps, step = 5, 0.1
        ctx = ("Set a firm's reproduction threshold. Reply with an integer in "
               f"[-{steps}, {steps}] (negative lowers it, positive raises it; each step ~{int(step*100)}%). "
               f"Own state: sugar={child.good['sugar']}, spice={child.good['spice']:.3g}, "
               f"theta={child.theta:.3g}.")
        value, decided_by, reason = decide_birth_adjustment(self._param_cap, ctx, -steps, steps,
                                                            recorder=self._decision_recorder)
        self.param_controller_reasons[reason] = self.param_controller_reasons.get(reason, 0) + 1
        if decided_by == "llm":
            self.param_controller_decisions += 1
            child.theta = max(THETA_MIN, min(THETA_MAX, child.theta * (1.0 + step * value)))   # bounded to legal θ
            if child.breed == "basic":
                child.gamma = max(1e-6, child.gamma * (1.0 + step * value))
        else:
            self.param_controller_fallbacks += 1

    def _fittest_theta(self):
        """S1 elitist target: the `theta` of the living agent with the most LIVING CHILDREN (realized
        reproductive success — a causal fitness signal for a reproduction-ratio trait, unlike wealth).
        Deterministic tie-break: lowest `aid`. Returns None when no agent has reproduced yet (degenerate
        → the elitist nudge is a no-op), so early die-off cannot make it a random target."""
        reproducers = [a for a in self.agents if a.alive and a.n_children > 0]
        if not reproducers:
            return None
        best = max(reproducers, key=lambda a: (a.n_children, -a.aid))
        return best.theta

    def _apply_directed_mutation(self, child) -> None:
        """S1 — nudge the child's inherited `theta` at birth (bounded to [1.25, 5]). 'elitist': a
        deterministic step toward `_elitist_theta` (the informed, non-LLM control). 'llm': a model-owned
        one-shot bounded signed step (the treatment arm), fail-closed to no change. MODEL-mediated; the
        child holds no capability."""
        step = 0.2
        if self._directed_mutation == "elitist":
            target = self._elitist_theta
            if target is not None:
                child.theta = max(THETA_MIN, min(THETA_MAX, child.theta + step * (target - child.theta)))
        elif self._directed_mutation == "llm":
            from models.sugarscape_control import decide_birth_adjustment
            steps = 5
            ctx = ("Adjust a firm's reproduction threshold for its offspring. Reply with an integer in "
                   f"[-{steps}, {steps}]. Own state: sugar={child.good['sugar']}, "
                   f"spice={child.good['spice']:.3g}, theta={child.theta:.3g}.")
            value, decided_by, reason = decide_birth_adjustment(self._mut_cap, ctx, -steps, steps,
                                                                recorder=self._decision_recorder)
            self.directed_mut_reasons[reason] = self.directed_mut_reasons.get(reason, 0) + 1
            if decided_by == "llm":
                self.directed_mut_decisions += 1
                child.theta = max(THETA_MIN, min(THETA_MAX, child.theta * (1.0 + (step / steps) * value)))
            else:
                self.directed_mut_fallbacks += 1

    def _apply_policy_controller(self, child) -> None:
        """S2 — MODEL-OWNED birth-time weight proposal for a Policy child. For each weight the model asks
        the policy backend for ONE bounded integer step via the disciplined `request_value` seam (reusing
        the existing single-int parser — no new multi-int parser, per @security I7) and applies it as a
        signed, clamped adjustment (I3). Any refusal/parse-failure → that weight keeps its inherited value
        (fail-closed, I4). The child holds NO capability (I5); this is the only backend touch — per tick
        the move is pure arithmetic over the child's own weights."""
        from models.sugarscape_control import decide_birth_adjustment
        from models.sugarscape_genetics import WEIGHT_BOUND
        steps, step = 5, 0.3
        any_llm = False
        for k, feat in enumerate(POLICY_FEATURES):
            ctx = (f"Set the movement weight for feature '{feat}'. Reply with an integer in "
                   f"[-{steps}, {steps}] (each step ~{step}). Current weights={ [round(w,2) for w in child.weights] }.")
            value, decided_by, reason = decide_birth_adjustment(self._policy_cap, ctx, -steps, steps,
                                                                recorder=self._decision_recorder)
            self.policy_proposal_reasons[reason] = self.policy_proposal_reasons.get(reason, 0) + 1
            if decided_by == "llm":
                any_llm = True
                child.weights[k] = max(-WEIGHT_BOUND, min(WEIGHT_BOUND, child.weights[k] + step * value))
        if any_llm:
            self.policy_proposal_decisions += 1
        else:
            self.policy_proposal_fallbacks += 1

    def _herd(self) -> None:
        """Crossover phase (Stage C2) = HERDING — MODEL-MEDIATED (Invariant I).

        The paper's crossover: a herding agent copies (at `crossover_rate` k) the traits of the fittest
        trade partner it has met, still alive (p.12). Here the MODEL does the touching-of-another-agent:
        it reads each living neighbour's OWN-state fitness/traits, maintains each herder's tracked-best
        as a SNAPSHOT (id + fitness + trait dict — never a live reference), refreshes or drops that
        snapshot by liveness, and then calls the herder's `apply_crossover`, which copies from the
        snapshot into the herder's OWN genome. No agent reads or writes another agent's live genome.

        Determinism/parity: herding OFF ⇒ this never runs ⇒ byte-identical. Each copy draws from a
        per-agent, per-tick substream keyed `("herd", aid, ticks)`, so it is reproducible and advances
        every tick without shared state."""
        id_to_agent = {a.aid: a for a in self.agents if a.alive}
        for h in self.agents:
            if not h.alive or not h.herder:
                continue
            best = h.best_partner
            # Refresh the tracked-best from the live agent if it survives; drop it if it died.
            if best is not None:
                live = id_to_agent.get(best["aid"])
                best = None if live is None or live is h else {
                    "aid": live.aid, "fitness": live.herd_fitness(), "traits": live.trait_snapshot()}
            # Consider current von-Neumann neighbours; adopt a strictly fitter one.
            here = self.grid.position_of(h)
            for cell in self.grid.neighbourhood(here, radius=1, moore=False):
                occ = self.grid.occupant(cell)
                if occ is None or occ is h or not getattr(occ, "alive", False):
                    continue
                f = occ.herd_fitness()
                if best is None or f > best["fitness"]:
                    best = {"aid": occ.aid, "fitness": f, "traits": occ.trait_snapshot()}
            h.best_partner = best
            if best is not None:
                rng = self.rng_substream(("herd", h.aid, self.ticks))
                h.apply_crossover(best["traits"], self._crossover_rate, rng)

    def fallback_rate(self) -> float:
        """Share of LLM-agent decisions that fell back to Rule M (0.0 when no LLM decisions yet)."""
        total = self.llm_decisions + self.fallback_decisions
        return (self.fallback_decisions / total) if total else 0.0

    def assert_llm_ran(self) -> None:
        """H4 detector — if the LLM tier is configured but produced ZERO llm-decided steps, the run
        silently fell back to Rule M. Delegates to the single-source generalized detector
        `augment.validity.assert_tier_ran` (S4), so the H4 logic lives in one place."""
        from augment.validity import assert_tier_ran  # lazy: rule path never pulls augment
        assert_tier_ran(self.llm_decisions, self._manager is not None, tier="LLM-movement")

    def trade_fallback_rate(self) -> float:
        """Share of trade-tier reservation decisions that fell back to the rule MRS (0.0 when none yet)."""
        total = self.trade_backend_decisions + self.trade_fallback_decisions
        return (self.trade_fallback_decisions / total) if total else 0.0

    def assert_trade_backend_ran(self) -> None:
        """H4 detector for the trade tier — delegates to the single-source `augment.validity`
        detector (S4), so all H4 logic lives in one place."""
        from augment.validity import assert_tier_ran  # lazy: rule path never pulls augment
        assert_tier_ran(self.trade_backend_decisions, self._trade_manager is not None,
                        tier="trade-backend")


def mean_welfare(model: "SugarscapeModel") -> float:
    """Mean Cobb-Douglas welfare of the surviving two-good population (0.0 if none / single-good)."""
    ws = [cobb_douglas_welfare(a.good["sugar"], a.good["spice"],
                               a.metabolism2["sugar"], a.metabolism2["spice"])
          for a in model.agents if hasattr(a, "good")]
    return sum(ws) / len(ws) if ws else 0.0


def _price_dispersion(prices: list) -> float:
    """Population standard deviation of one tick's unit prices (arithmetic mean); NaN when no unit traded,
    which the emitters write as null. The reference model's `price_variance` is the same statistic
    (`np.std` of all prices in the period)."""
    if not prices:
        return float("nan")
    mean = sum(prices) / len(prices)
    return math.sqrt(sum((p - mean) ** 2 for p in prices) / len(prices))


def _total_factor_productivity(model: "SugarscapeModel") -> float:
    """The paper's fitness analogue A = Y/K (§"Total Factor Productivity"): each agent is a unit of
    capital (K = population), Y = total wealth across both goods. Returns wealth-per-capital; 0 when the
    population is empty. Used only as distributed-GA telemetry (reproduction=True)."""
    agents = model.agents
    if not agents:
        return 0.0
    y = sum(ag.good["sugar"] + ag.good["spice"] for ag in agents if hasattr(ag, "good"))
    return y / len(agents)


def _mean_gamma(model: "SugarscapeModel") -> float:
    """Mean Basic reservation ratio `gamma` across the living Basic agents (0.0 if none). Distributed-GA
    telemetry for the heuristic breed (Stage C2)."""
    gammas = [a.gamma for a in model.agents if getattr(a, "breed", None) == "basic"]
    return sum(gammas) / len(gammas) if gammas else 0.0


def compare_trade_backend_to_rule(seed: int = 0, decisions: str = "nn", backend: object = None,
                                  n: int = 200, steps: int = 40, **model_kwargs) -> dict:
    """Degradation / mechanism guard (SEPARATE-MARKET A/B, adversarial C3/C7). Run the exchange model
    twice from the SAME seed — once with `decisions='rule'`, once with the `nn`/`llm` backend — in
    ISOLATED markets (so a backend's direct effect is not confounded by shared-price contamination), and
    return the welfare / survival / price deltas. A NEGATIVE `welfare_delta` means the backend is
    *degrading* the outcome versus the deterministic control — surface it, do not ship it silently.

    This is necessary, NOT sufficient (adversarial C7): it measures a scalar outcome, not mechanistic
    validity. Pair it with domain judgement about *why* a delta appears."""
    rule = SugarscapeModel(n=n, seed=seed, exchange=True, decisions="rule", **model_kwargs).run(steps)
    aug = SugarscapeModel(n=n, seed=seed, exchange=True, decisions=decisions, backend=backend,
                          **model_kwargs).run(steps)

    def _last_price(m):
        series = [p for p in m.data("average_price") if not math.isnan(p)]
        return series[-1] if series else float("nan")

    return {
        "rule_population": rule.data("population")[-1],
        "aug_population": aug.data("population")[-1],
        "rule_mean_welfare": mean_welfare(rule),
        "aug_mean_welfare": mean_welfare(aug),
        "welfare_delta": mean_welfare(aug) - mean_welfare(rule),
        "rule_final_price": _last_price(rule),
        "aug_final_price": _last_price(aug),
        "aug_trade_fallback_rate": aug.trade_fallback_rate(),
    }


def gini(values: list[float]) -> float:
    """Gini coefficient of a list of non-negative wealth values (0 = equal, ->1 = concentrated)."""
    xs = sorted(v for v in values)
    n = len(xs)
    total = sum(xs)
    if n == 0 or total == 0:
        return 0.0
    cum = 0.0
    for i, x in enumerate(xs, start=1):
        cum += i * x
    # Standard ordered-sample Gini.
    return (2.0 * cum) / (n * total) - (n + 1.0) / n


if __name__ == "__main__":
    m = SugarscapeModel(n=400, seed=42).run(150)
    pop = m.data("population")
    wealth = [a.sugar for a in m.agents]
    print(f"population: start={pop[0]} peak={max(pop)} final={pop[-1]} "
          f"min_after_dieoff={min(pop)}")
    print(f"carrying capacity (final plateau) ~= {pop[-1]}")
    print(f"final Gini (surviving wealth) = {gini(wealth):.3f}")


__all__ = [
    "SugarscapeModel", "mean_welfare", "gini", "compare_trade_backend_to_rule",
    # re-exported agent/environment/market layer
    "SugarField", "SugarView", "ResourceView", "rule_m_choice", "cobb_douglas_welfare",
    "SugarAgent", "LLMSugarAgent", "TwoGoodSugarAgent", "BasicTwoGoodAgent", "PolicyTwoGoodAgent",
    "Market",
    # re-exported pure operators
    "mutate_continuous", "mutate_boolean", "draw_mut_rate", "draw_theta", "draw_gamma", "draw_delta",
    "inherit_theta", "draw_weights", "mutate_weight", "score_candidate", "POLICY_FEATURES",
    "THETA_MIN", "THETA_MAX", "GAMMA_MIN", "GAMMA_MAX",
]
