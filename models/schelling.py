"""Schelling segregation — the classic ABM, built on the FROZEN baseAgent core (POLA-structured).

Thomas Schelling's segregation model (1971): a population of two kinds occupies a grid; each agent
is content while the fraction of its *same-kind* occupied neighbours meets a happiness threshold,
and relocates to a nearby empty cell otherwise. The famous emergent result is that even a *mild*
individual same-kind preference (a threshold well below a majority) drives the whole population into
strongly segregated clusters — segregation rises far above what any single agent "wants".

This module is a MODEL built ON the frozen public core (`baseagent/`); it edits nothing under
`baseagent/`. Everything Schelling-specific lives here so sibling model builders never conflict.

POLA design (doc 01 §2, §3 — "an agent acts only on what it was handed"):

  A `SchellingAgent` is ENDOWED at construction with exactly two capabilities and nothing else:

    * ``census`` — a narrow, model-minted `NeighbourCensus` (defined below). This is the POLA point
      the task calls out: rather than handing the agent a `LocaleView` whose ``neighbours()`` would
      return full neighbour *objects* (ambient authority to read/poke every neighbour's entire
      state), the agent is handed a capability that answers only the two questions its rule needs —
      "how many of my neighbours are my kind vs. the other kind?" and "where can I move?". The
      neighbour objects themselves never cross into the agent. The census reads only each
      neighbour's *public* ``.kind`` and returns integer counts.
    * ``rng`` — a private `RNGStream` substream (reproducible per-agent randomness for move choice).

  The agent holds NO reference to the model and NO reference to the whole grid. Capabilities flow
  strictly downward from the model (the authority root) to each agent at construction.

Honest POLA ceiling (doc 01 §2 / §8, and demonstrated in the core tests): in Python this remains
**discipline + trust, not a runtime boundary**. The census keeps its `LocaleView` in a private slot,
so the agent cannot reach neighbour objects *by name* — but a hostile agent could still reflect into
`census._locale` (or `gc`) and reach past its endowment. The framework does not claim to catch that;
plain agents are trusted, modeler-authored code. The residual leak is named explicitly in §"POLA
leak ledger" at the bottom of this file. Run: ``python3 tests/test_schelling.py``.
"""
from __future__ import annotations

import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


# A sentinel option meaning "do not relocate this tick" (wire index 0 = STAY). Kept module-level so the
# LLM agent can test identity against the chosen option.
_STAY = object()


def build_schelling_prompt(n: int, fracs, mode: str = "rich") -> str:
    """The SHARED cross-substrate Schelling decision prompt — byte-identical (modulo float formatting) to
    experiments/battery/native_augmented_host.mjs::buildSchellingPrompt and the WASM host, so the LLM sees
    the same prompt regardless of language. `fracs` are the per-option same-kind fractions (option 0 =
    STAY). `mode` "rich" (default) lists each option with its pre-computed fraction; "minimal" gives only
    the count."""
    if mode == "minimal" or not fracs:
        return f"Choose one of {n} legal options; reply ONLY an integer index in [0,{n - 1}]."
    opts = [
        (f"{k}: STAY (fraction {f:.2f})" if k == 0 else f"{k}: move (fraction {f:.2f})")
        for k, f in enumerate(fracs)
    ]
    return (
        "Pick the option with the highest same-kind fraction (pre-computed). "
        "Reply with ONLY the integer index.\n" + "\n".join(opts)
    )

from baseagent import Agent, Capability, Grid, Model, RandomActivation  # noqa: E402
from baseagent.script_mode import ScriptModeMixin, script_options_from


def relocation_target(empties, rng):
    """The relocation rule: an unhappy agent moves to a uniformly random nearby empty cell (`rng.choice`).

    The rule `SchellingAgent.step` runs, and the script a script-mode `LLMSchellingAgent` is shown (seam
    `schelling.relocate`)."""
    return rng.choice(empties)


class NeighbourCensus(Capability):
    """A POLA-faithful capability: answer the Schelling agent's two questions, expose no neighbours.

    Minted by the model for ONE agent and bound to that agent's own `LocaleView` and its own kind.
    It is the agent's *entire* social authority. It deliberately does **not** expose the underlying
    `LocaleView` nor any neighbour object — only:

      * ``same_other_counts()`` -> (same_kind, other_kind) integer counts over occupied neighbours;
      * ``empty_cells()``       -> nearby empty cells the agent may relocate to (move candidates);
      * ``move_to(cell)``       -> request a relocation.

    Reading each neighbour's public ``.kind`` happens *inside* this trusted, model-side capability;
    the raw neighbour objects are never handed back to the agent. This is the narrowing the task
    asks for over the core's `LocaleView.neighbours()` (which, without `expose`, returns agent objects; deprecated).
    """

    __slots__ = ("_locale", "_own_kind", "_move_radius", "_grid", "_obs_radius")

    def __init__(self, locale, own_kind: int, move_radius: int,
                 grid=None, obs_radius: int = 1) -> None:
        self._locale = locale          # a LocaleView — stays sealed inside this capability
        self._own_kind = own_kind
        self._move_radius = move_radius
        self._grid = grid              # for candidate_social_counts (counts only, bounded); may be None
        self._obs_radius = obs_radius

    def candidate_social_counts(self) -> list:
        """For each nearby empty cell (a legal move target), the (cell, same_kind, other_kind) counts it
        WOULD have as neighbours. POLA-bounded: only integer counts leave (never neighbour objects), only
        over the move-radius candidates, reading each occupant's public ``.kind``. Enables an INFORMED
        relocation choice (pick a cell by prospective same-kind fit) without widening the agent's reach to
        the whole grid. Returns cells-only (counts 0) if no grid was provided (baseline)."""
        cells = self._locale.empty_cells(self._move_radius)
        if self._grid is None:
            return [(c, 0, 0) for c in cells]
        out = []
        for cell in cells:
            same = other = 0
            for nb in self._grid.neighbourhood(cell, radius=self._obs_radius, moore=True):
                occ = self._grid.occupant(nb)
                if occ is not None:
                    if occ.kind == self._own_kind:
                        same += 1
                    else:
                        other += 1
            out.append((cell, same, other))
        return out

    def same_other_counts(self) -> tuple[int, int]:
        """Count occupied neighbours by kind, returning (same_kind, other_kind).

        Only the integer counts leave this method; the neighbour objects do not. We read a neighbour
        only through its public ``.kind`` — the single field the observation contract exposes."""
        counts = self._locale.tally("kind")         # counts only: no neighbour object or facet reaches here
        same = counts.get(self._own_kind, 0)
        return same, sum(counts.values()) - same

    def empty_cells(self) -> list:
        """Nearby empty cells (within the move radius) this agent may relocate into."""
        return self._locale.empty_cells(self._move_radius)

    def move_to(self, cell) -> None:
        self._locale.move_to(cell)


class SchellingAgent(Agent):
    """A plain (NO-LLM) agent: relocate when too few same-kind neighbours. POLA-endowed only.

    Reaches the world through exactly two granted capabilities: ``census`` (neighbour kind-counts +
    move) and ``rng`` (private randomness). No model back-reference, no whole-grid handle.
    """

    # `uses_harness` (base slot, inherited by the LLM subclass): the per-agent MINIMAL-HARNESS membership
    # flag. False unless the model runs with `agentic_harness=True`; then the model assigns it at
    # construction from a dedicated off-sequence substream. When True the agent picks its relocation
    # TARGET via `augment.harness.minimal_decide` (the SAME random-empty-cell rule) — byte-identical
    # placebo. Not heritable (Schelling has no reproduction). Meaningful on PLAIN agents only.
    __slots__ = ("kind", "threshold", "uses_harness")

    def __init__(self, aid, kind: int, threshold: float, endowment=None) -> None:
        super().__init__(aid=aid, endowment=endowment)
        self.kind = kind            # public: the ONLY field a neighbour census may read
        self.threshold = threshold
        self.uses_harness = False   # model overrides after construction when agentic_harness is on

    def happy(self) -> bool:
        """Content iff the same-kind fraction of occupied neighbours meets the threshold.

        An agent with no occupied neighbours is treated as content (classic Schelling convention:
        an isolated agent has no dissatisfaction), so isolation never triggers a move."""
        same, other = self.cap("census").same_other_counts()
        total = same + other
        if total == 0:
            return True
        return (same / total) >= self.threshold

    #: The relocation rule this class runs: the plain path calls it, and a script card shows it and checks this binding.
    RELOCATION_RULE = staticmethod(relocation_target)

    def relocation_inputs(self):
        """The inputs of this agent's relocation decision, or None when it does not decide (content, or no empty
        cell nearby): {"empties": census.empty_cells()}. Shared by the plain path and the script-mode LLM path, so the
        card shows exactly what `relocation_target` receives."""
        if self.happy():
            return None
        empties = self.cap("census").empty_cells()
        return {"empties": empties} if empties else None

    def step(self) -> None:
        """One activation: if unhappy, move to a random nearby empty cell (if any exists).

        MINIMAL HARNESS (the once-per-step, sole-rng-consumer relocation-target seam): the "unhappy ⇒
        relocate" rule stays model-owned; only the TARGET choice is the agent's decision, routed through
        `minimal_decide` when `uses_harness` (the SAME `rng.choice(empties)` — byte-identical placebo),
        matching the existing LLM target-choice seam."""
        inp = self.relocation_inputs()     # the one input path, shared with the script-mode LLM agent
        if inp is not None:
            census = self.cap("census")
            rng = self.cap("rng")
            target_rule = type(self).RELOCATION_RULE
            rule = lambda: target_rule(inp["empties"], rng)   # noqa: E731 - sole rng consumer of this decision
            if self.uses_harness:
                from augment.harness import minimal_decide   # lazy: plain path never imports it
                census.move_to(minimal_decide(rule))
            else:
                census.move_to(rule())


class LLMSchellingAgent(ScriptModeMixin, SchellingAgent):
    """A Schelling agent whose relocation TARGET is chosen by an LLM via the shared choice protocol.

    The rule "unhappy => relocate to a nearby empty cell" is MODEL-owned; the LLM only picks WHICH empty
    cell among the census's legal candidates, fail-closed to the random default on any failure. Its only
    added authority is a mediated `model` capability — it holds no threshold/radius, so it can never
    change the happiness rule or the move radius, only which legal empty cell it relocates into.
    `decided_by`/`decide_reason` feed the shared H4 "did the LLM actually run" telemetry.
    """

    __slots__ = ("decided_by", "decide_reason", "script_options", "last_script")

    #: The methods that consult the script card; a subclass overriding one is refused script mode.
    SCRIPT_ENTRY = ("step", "relocation_inputs", "happy", "prompt_style")

    #: "prose" (default) or "script" (experimental since 1.2: seam ``schelling.relocate``; the legal set is the
    #: census's empty cells, with no STAY and no cap of 8; an unusable reply means the agent stays).

    def __init__(self, aid, kind: int, threshold: float, endowment=None) -> None:
        super().__init__(aid=aid, kind=kind, threshold=threshold, endowment=endowment)
        self.decided_by = None
        self.decide_reason = None
        self._init_script_markers()

    def step(self) -> None:
        self.decided_by = None          # no decision unless we actually invoke the LLM this tick
        inp = self.relocation_inputs()
        if inp is None:
            return
        census = self.cap("census")
        if self.prompt_style == "script":
            from augment.script import ask_card                  # lazy: script mode only
            from models.script_seams import SCHELLING
            target = ask_card(self, SCHELLING, ctx=inp).value
            if target is not None:                               # no decision: the agent stays
                census.move_to(target)
            return
        target = self._choose_move()
        if target is not _STAY:                              # wire index 0 = STAY (no relocation)
            census.move_to(target)

    def _choose_move(self):
        """UNIFORM DECISION (matches the WASM host and the C/C++/Rust/Julia/endojs ports): options =
        {index 0: STAY, index 1..n: move to one of up to 8 nearby empty cells}, each labelled with its
        pre-computed same-kind fraction, presented via the shared cross-substrate prompt. The rule moves
        to a RANDOM empty (never stays); the LLM may override to any option (incl. STAY), fail-closed to
        the rule."""
        from augment.llm_choice import request_choice
        census = self.cap("census")
        rng = self.cap("rng")
        cands = census.candidate_social_counts()             # [(cell, same, other), ...]
        if len(cands) > 8:
            cands = cands[:8]                                # cap 8 to match the WASM host
        move_cells = [c for (c, _s, _o) in cands]
        # Option 0 = STAY: the same-kind fraction the agent sees where it stands now.
        cur_same, cur_other = census.same_other_counts()
        cur_total = cur_same + cur_other
        fracs = [cur_same / cur_total if cur_total else 1.0]
        for (_cell, same, other) in cands:                   # options 1..n = prospective fractions
            total = same + other
            fracs.append(same / total if total else 1.0)
        options = [_STAY] + move_cells                       # index into `options` == wire index
        mode = os.environ.get("BATTERY_PROMPT_MODE", "rich")
        prompt = build_schelling_prompt(len(options), fracs, mode)
        choice = request_choice(
            self.cap("model"),
            options,
            default=lambda: rng.choice(move_cells),          # rule: random empty (never STAY)
            prompt=prompt,
        )
        self.decided_by = choice.decided_by
        self.decide_reason = choice.reason
        return choice.value


class SchellingModel(Model):
    """Owns the grid + population; endows each agent with its scoped census + private RNG.

    Parameters mirror the classic setup: a fraction of cells left empty (mobility headroom), two
    equal kinds, a same-kind happiness ``threshold``, a small observation ``radius`` (Moore) and a
    larger ``move_radius`` so an unhappy agent can find a nearby empty cell to relocate into.
    """

    def __init__(
        self,
        width: int = 30,
        height: int = 30,
        density: float = 0.80,
        minority_share: float = 0.5,
        threshold: float = 0.55,
        num_types: int = 2,
        radius: int = 1,
        move_radius: int = 6,
        seed: int = 0,
        llm_agents: object = False,
        backend: object = None,
        llm_budget=None,
        llm_agent_cls: object = None,
        agentic_harness: bool = False,
        harness_prob: float = 0.0,
        llm_prompt: str = "prose",
        llm_script: object = None,
    ) -> None:
        super().__init__(seed=seed, scheduler=RandomActivation())
        self.grid = Grid(width, height, torus=True)
        # Script mode (experimental since 1.2; `augment.script`): `llm_prompt="script"` hands each LLM agent its
        # script card; `llm_script` = {"tools", "draws", "extras"}. Prose (the default) is unchanged.
        self._llm_script = script_options_from(llm_prompt, llm_script, llm_agents)
        self.threshold = threshold
        # MINIMAL AGENT HARNESS (opt-in, default OFF) — see augment/harness.py + SchellingAgent.step.
        # Master switch off ⇒ prob must be 0, every uses_harness False (no draw). Membership is drawn
        # from a dedicated ("harness", i) substream so a minimal harness never perturbs the main rng
        # (parity + placebo). Not heritable (no reproduction); meaningful on plain agents only.
        from augment.harness import validate_harness  # lazy
        validate_harness(agentic_harness, harness_prob)
        self._agentic_harness = bool(agentic_harness)
        self._harness_prob = float(harness_prob)

        # LLM tier — OPT-IN, default OFF (see SugarscapeModel for the rationale). Fail-closed: a set
        # `llm_agents` with no injected backend refuses rather than silently running plain (H4).
        self._llm_agents = llm_agents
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
        self.llm_decisions = 0
        self.fallback_decisions = 0
        self.no_decisions = 0   # script mode / no-substitution: decisions that chose nothing

        cells = [(x, y) for x in range(width) for y in range(height)]
        self.rng.shuffle(cells)
        n_agents = int(round(width * height * density))
        n_minority = int(round(n_agents * minority_share))
        # num_types generalizes the classic 2-kind model to N kinds (viz "Round 2" spec). The N-kind
        # branch assigns kinds evenly over the shuffled cells (i % num_types); the 2-kind branch keeps
        # the exact minority/majority split, so num_types=2 (the default) is bit-identical to before
        # and the canonical python-schelling.trace.json is unchanged. Mirrors ports/endojs/models/schelling.mjs.
        self.num_types = max(2, min(10, int(num_types)))

        for i in range(n_agents):
            kind = (0 if i < n_minority else 1) if self.num_types == 2 else (i % self.num_types)
            is_llm = self._select_llm(llm_agents)
            cls = (llm_agent_cls or LLMSchellingAgent) if is_llm else SchellingAgent
            agent = cls(aid=i, kind=kind, threshold=threshold)
            if self._agentic_harness:                        # off-sequence draw (no-op when switch off)
                from augment.harness import assign_uses_harness
                agent.uses_harness = assign_uses_harness(
                    self._agentic_harness, self._harness_prob, self.rng_substream(("harness", i)))
            self.grid.place(agent, cells[i])                 # place first — census binds to position
            locale = self.grid.locale_for(agent, radius=radius, moore=True, move_radius=move_radius,
                                          expose=("kind",))   # neighbours() -> read-only facets (aid, kind)
            # POLA endowment: a narrow neighbour census (NOT the raw locale) + a private RNG stream
            # (+ a mediated model handle for LLM agents — their ONLY added authority). The census also
            # carries a counts-only, move-radius-bounded grid read for candidate_social_counts (informed
            # relocation) — never neighbour objects nor the whole grid.
            caps = dict(
                census=NeighbourCensus(locale, own_kind=kind, move_radius=move_radius,
                                       grid=self.grid, obs_radius=radius),
                rng=self.rng_substream(i),
            )
            if is_llm:
                caps["model"] = self._manager.grant(i, budget=llm_budget)
                if self._llm_script is not None:
                    from augment.script import configure_agent
                    configure_agent(agent, self._llm_script)
            agent.endowment = self.endow(**caps)
            self.add(agent)

        # Model-side metric (uses the grid it owns — NOT an agent capability): mean same-kind
        # fraction of occupied neighbours across the population (the segregation index).
        self.collect("segregation", lambda m: m.mean_same_kind_fraction())
        self.collect("unhappy", lambda m: m.count_unhappy())
        if self._agentic_harness:
            # Membership share over the fixed population (Schelling removes no agents) — the slider's
            # observable. No per-decision counter: the relocation seam is conditional (happy agents skip
            # it), so a firing count would need a marker; harness_share is the exact, primary telemetry.
            self.collect("harness_share", lambda m: (
                sum(1 for a in m.agents if a.uses_harness) / len(m.agents)) if m.agents else 0.0)

    # -- model-owned observation (authority root; not exposed to agents) -------------------------
    def mean_same_kind_fraction(self) -> float:
        """Mean over agents of (same-kind occupied neighbours / all occupied neighbours).

        Agents with no occupied neighbours are omitted from the mean (their fraction is undefined),
        matching the ``happy()`` isolation convention."""
        fracs = []
        for agent in self.agents:
            cell = self.grid.position_of(agent)
            same = total = 0
            for nb_cell in self.grid.neighbourhood(cell, radius=1, moore=True):
                occ = self.grid.occupant(nb_cell)
                if occ is not None:
                    total += 1
                    if occ.kind == agent.kind:
                        same += 1
            if total:
                fracs.append(same / total)
        return sum(fracs) / len(fracs) if fracs else 0.0

    def count_unhappy(self) -> int:
        return sum(1 for a in self.agents if not a.happy())

    # -- LLM tier plumbing (shared shape with SugarscapeModel / ZIMarketModel) --------------------
    def _select_llm(self, llm_agents: object) -> bool:
        """False/0 -> no draw (plain rng stream preserved); True/1 -> all LLM; a fraction -> Bernoulli."""
        if llm_agents is False or llm_agents == 0:
            return False
        if llm_agents is True or llm_agents == 1:
            return True
        return self.rng.random() < float(llm_agents)

    def step(self) -> None:
        super().step()
        if self._manager is not None:
            from augment.llm_choice import tally_outcomes
            l, f, n_none = tally_outcomes(self.agents)
            self.no_decisions += n_none
            self.llm_decisions += l
            self.fallback_decisions += f

    def fallback_rate(self) -> float:
        total = self.llm_decisions + self.fallback_decisions
        return (self.fallback_decisions / total) if total else 0.0

    def assert_llm_ran(self) -> None:
        """H4 detector: raise if the LLM tier is configured but produced zero llm-decided relocations."""
        if self._manager is not None and self.llm_decisions == 0:
            raise AssertionError(
                "no LLM decisions occurred though llm_agents is set — the LLM tier silently fell back "
                "to the random Schelling move (check the injected backend). See adversarial H4."
            )


# --------------------------------------------------------------------------------------------------
# POLA leak ledger (doc 01 §8 style — honest about residuals):
#
#   1. Discipline, not a boundary (INHERITED from the core, doc 01 §2). `NeighbourCensus` seals the
#      `LocaleView` in a private slot, so a SchellingAgent cannot reach neighbour *objects* by name —
#      but `object.__getattribute__(census, "_locale")` (or `gc`) still reaches it. Plain agents are
#      trusted modeler code; the runtime boundary is reserved for the augmented (LLM) tier.
#
#   2. Public `.kind` coupling (NARROW, intentional). The census reads `neighbour.kind`. That single
#      field is the deliberate observation contract; no other neighbour state is touched. This is
#      strictly narrower than the core `LocaleView.neighbours()`, which returns whole agent objects.
#      `candidate_social_counts()` extends this contract to the move-radius empty cells: for each legal
#      relocation target it returns only integer (same, other) counts — never a neighbour object — so an
#      INFORMED agent can pick a cell by prospective same-kind fit. It reads occupancy via the grid
#      (already transitively reachable through `_locale`, so no NEW capability), bounded to those
#      candidates and to public `.kind`; the public API still hands back only counts + cells.
#
#   3. Move candidates are *nearby* only (POLA-positive). `empty_cells()` is bounded by the locale's
#      move radius — an agent never enumerates the whole grid, so relocation carries no global-view
#      authority. (A global "any empty cell" move would segregate slightly faster but would hand the
#      agent whole-grid knowledge it must not have.)
# --------------------------------------------------------------------------------------------------
