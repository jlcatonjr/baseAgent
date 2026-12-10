# Plan — Reproduction with GA/RL for Schelling

**Week:** 2026-W38 · **Author:** Claude (Opus 4.8) · **Model:** `models/schelling.py` + ports
**Readiness:** LOWEST — Schelling has **no economy**. Income-constrained reproduction requires *inventing* a resource.
**Reference:** the DGA template (`00-report-findings.md` §2). Sequence: GA → RL/policy → LLM-params → viz → ports.

> **OPERATOR DECISION (2026-W38): Schelling is SCOPED OUT of the income-constrained-reproduction effort.**
> Because Schelling has no income variable and a satisfaction integral is not substantively an income
> constraint (adversarial finding 2), the operator elected to ship only `sugarscape`/`axtell`/`zi` — the
> models with a real income gate. **This plan is retained as a design record, not an active work item.**
> If Schelling reproduction is ever revisited, it must be as an explicitly non-income, satisfaction-gated
> variant (S1/S2 below), never presented as the paper's income constraint.

Sequenced **last** — and now deferred/out of scope per the decision above.

---

## 0. The core problem: Schelling has no income variable

Schelling agents have only `happy()` — a boolean over the same-kind neighbour fraction vs `threshold`
(`schelling.py:134-143`). There is **no wealth, budget, output, or profit** to gate an income-constrained
birth (report §4).

**Adversarial finding 2 (escalated to operator): Schelling structurally cannot carry the paper's income
gate.** Schelling "happiness" is a *positional externality* — a non-rival, non-conserved, costless
function of who your neighbours are. It is not a produced or traded good, and there is no opportunity
cost to a neighbour who confers it. Any scalar we accumulate from it and call "capital" satisfies an
income constraint **nominally** (a number exceeds a threshold) but **not substantively** (no income, no
scarcity, no conservation). So the earlier "Option A meets the requirement / Option B does not" framing
was a false dichotomy: **both options are non-income.** They differ only in label.

Given that, the honest choices are:

- **Variant S1 — satisfaction-integral gate (the shipped default).** Add a per-agent `wealth` that accrues
  while happy (`+1` per happy step, `−c` per move/unhappy step) and is spent to reproduce; birth gate
  `wealth > theta_repro * wealth_ref`. Label it **explicitly as a satisfaction integral, NOT income**; the
  "conservation" debit is a bookkeeping device, not a budget constraint. Gives Schelling a novel
  "prosperity breeds" dynamic worth studying on its own terms.
- **Variant S2 — consecutive-happy gate.** Birth fires after N consecutive happy steps; no scalar at all.
  Simpler; identical honesty (also non-income).

**Operator decision required:** accept that Schelling ships a *satisfaction-gated* reproduction (S1 or S2)
and is documented as **not** implementing the paper's income constraint, OR scope Schelling **out** of the
income-constrained-reproduction effort entirely (ship only sugarscape/axtell/zi with real income gates).
The rest of this plan assumes **S1**; under S2, delete §1's `wealth` and use the consecutive-happy
predicate — everything else is unchanged.

**Interpretive caveat (finding 2 cascade):** the RL tier's "reward = wealth = time spent happy" (§4)
optimizes `threshold` toward *segregation-maximizing* happiness, which can **invert Schelling's canonical
point** (that mild individual preferences produce segregation as an unintended aggregate). Report this
prominently in any output — evolved tolerance under a happiness reward is a different, possibly opposite,
claim from the original model.

---

## 1. Economic model of the birth (Variant S1 — satisfaction-integral)

- **Wealth accumulator (NEW):** `wealth`, accruing on happy steps, decremented on moves/unhappy steps
  (constants exposed as model params so the dynamic is tunable and can be zeroed for parity).
- **Birth gate (`can_reproduce`):** `wealth > theta_repro * wealth_ref`, `theta_repro` heritable (reuse
  `draw_theta`). A newly-placed or unhappy agent cannot yet afford a birth.
- **Spatial constraint (Schelling-specific):** a birth **needs a free grid cell** in the neighbourhood
  (the model is spatial and cells are exclusive). If no empty neighbour cell exists, the birth is skipped
  this step (mirror the DGA's empty-cell requirement). This couples reproduction to vacancy density.
- **Conservation:** the parent spends half the birth threshold from `wealth`; the child starts with that.
- **Child inherits `kind`** (offspring share the parent's type — the natural Schelling heritable) and
  `threshold` (§4).

## 2. GA reproduction (Python) — the core

- **Switch:** add `reproduction: bool = False` to `SchellingModel.__init__` (`:~260`); store
  `self._reproduction`; add `self._next_aid` and `self.births = 0`.
- **Parity firewall:** draw the genome (`theta_repro`, `mut_rate`, initial `wealth=0`) only when
  reproduction is on, from a dedicated `rng_substream(("genome", i))` drawn **after** the existing
  construction draws (`:265-288`) and after the off-sequence `("harness", i)` substream (`:273`). Inert
  defaults (`theta_repro=0.0`, wealth accrual constants=0) ⇒ `can_reproduce` False, `wealth` never moves
  ⇒ byte-identical to today. This is the strict gate.
- **Insertion point:** `SchellingModel.step()` (`:333-339`), after `super().step()` (`:334`, the scheduler
  relocation pass) and after a new `_reap()` (§3), before the LLM tally. Accrue/decrement `wealth` inside
  the agent step or in a wealth pass right after `super().step()`.
- **The birth:** mint a fresh `aid`; find an empty neighbour cell via the grid (mirror the init
  `grid.place`, `:274`); construct a `SchellingAgent` of the parent's `kind`; build its `NeighbourCensus`
  + `rng_substream(aid)` caps (scoped — POLA); `self.endow(**caps)`; `self.add(agent)`. Inherit+mutate
  `threshold` (§4). New agents are picked up next tick (the scheduler snapshots the list — `:30-33`).

## 3. Selection / death (NEW `_reap`)

Schelling has no death today ("removes no agents", `:297`). Add resource-driven exit: an agent whose
`wealth` hits zero (persistently unhappy, always moving) is removed (drop from `self.agents`; clear its
grid cell). Order **reap → reproduce** so freed cells host births. Opt-in with reproduction; both off ⇒
parity. Under Variant S2, death is "unhappy for N steps" instead.

## 4. RL / policy tier (additive)

- **Heritable trait:** `threshold` (`:132`) — the same-kind tolerance. Today every agent shares the model
  `threshold=0.55` (`:269`); reproduction introduces **per-agent variation** as `threshold` is
  inherited+mutated (`mutate_continuous`, clamped to `[0,1]`). Reward = `wealth` (time spent happy).
  Selection + mutation on `threshold` yields an evolving tolerance distribution — the RL/GA payoff of the
  whole exercise for Schelling.
- Directed mutation at birth: elitist (toward the happiest agents' threshold) or LLM-proposed
  (`decide_birth_adjustment`). Model-owned cap; child holds none (POLA).

## 5. LLM-parameter mutation tier (Python only)

Per report §7: the augmented `LLMSchellingAgent` (`:166`) carries an `llm_params` genome sub-vector over
the enabled `MUTATABLE_LLM_PARAMS[(provider, model)]` subset; mutate at birth (clamped to registry
bounds); apply model-side into the per-call recipe/env at the mediated seam; fail-closed; Ollama-loopback
default; child never holds the backend.

## 6. Viz

- Schelling already has an endojs-only `#schelling-panel` (`index.html:135-139`) — **add the checkbox
  there**: `<label><input type="checkbox" id="sch-reproduce"> reproduction</label>`; read
  `reproduce: $("sch-reproduce").checked` into `params` (`:924`); forward `reproduction:!!p.reproduce` in
  `schellingEngine.reset()` (`:273`); extend `syncSchellingPanel()` (`:1017`) to show the checkbox and set
  its `onchange = reset` (init-only — reproduction reshapes the population).
- Requires the endo.js `SchellingModel` (`ports/endojs/models/schelling.mjs:66`) to accept the
  `reproduction` kwarg first (§7). Optional: expose the `wealth` accrual constants as sliders so the
  dynamic is tunable in the viewer.

## 7. Ports (per-language nuances)

The DGA income gate exists per port; Schelling's *spatial* birth (needs a free cell) is the porting
wrinkle. Parity = internal determinism per seed.

- **C (`ports/c/schelling.c`):** growable `pop` via `pop_push` realloc (`dga.c:324`); `_reap` compaction
  with `free` + `ba_rng_free`. Birth must query the occupancy grid for a free neighbour cell before
  `pop_push`. Add the reproduction flag (native ports hardcode ON — `dga.c:549`).
- **C++ (`ports/cpp/src/schelling.cpp`):** `vector<SchellingAgent*>` + `new/delete`; grid free-cell query
  before `push_back`. Add the toggle.
- **Rust (`ports/rust/src/bin/schelling.rs`):** tombstone+index model (`dga.rs:22-30`) — the occupancy
  grid already stores stable `Vec` indices (`-1`=empty), which is a **natural fit** for Schelling's
  cell-exclusive births: a birth writes the child's index into the empty cell; dead agents tombstone.
  This is the one place Rust's model is *easier* than the others. Add the flag; gate the reproduce call.
- **Julia (`ports/julia/models/schelling.jl`):** `push!` + `reap!` survivor rebuild + GC; the base core
  `Grid` offers `place!`/`remove_agent!` with double-occupy guards (`BaseAgent.jl:184-222`) — use it for
  the spatial birth. 1-based indexing. Add the flag.
- **endo.js (`ports/endojs/models/schelling.mjs`):** hardened per-birth endowment; `Model.add` push;
  grid free-cell query. Runtime-toggle reference is `sugarscape_exchange.mjs:461,607`.
- **LLM-parameter tier: NOT ported.**

## 8. Tests & gates (fail-closed)

- **Parity (hard gate):** `test_schelling_reproduction_off_byte_identical` — reproduction=False reproduces
  today's trace exactly (segregation curve, moves, RNG sequence unchanged; `wealth` never allocated).
- Existing gates to preserve: `test_deterministic_for_fixed_seed`, `test_llm_off_is_plain`, the
  POLA-endowment test (birth adds no capability beyond the scoped view + rng).
- New: `wealth` accrual/decrement math; satisfaction-integral gate (S1) / consecutive-happy gate (S2)
  (NOT an income gate — see §0); spatial birth skipped when no empty neighbour cell; conservation; `_reap` clears grid cell;
  per-agent `threshold` variation appears only with reproduction on.
- Per-port `--selftest` matches Python.
- Close: `@adversarial` + `@conflict-auditor`.

## 9. Open decisions (BLOCKING for the income tier)

- **Satisfaction-gated (S1/S2) vs scope-out (§0)** — Schelling structurally cannot carry the paper's
  income gate; both S1 and S2 are non-income. Decide: ship a satisfaction-gated variant (documented as
  not-income) or drop Schelling from this effort. Original wording (now corrected): invent "capital" vs a
  satisfaction-gated birth (does not). **Needs operator sign-off before §1 is built.** The toggle, GA
  mechanics, RL/threshold tier, viz, and ports are all buildable regardless; only the birth *gate*
  depends on this choice.
