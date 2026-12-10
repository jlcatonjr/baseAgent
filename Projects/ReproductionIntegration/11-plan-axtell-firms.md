# Plan — Reproduction with GA/RL for Axtell Firms

**Week:** 2026-W38 · **Author:** Claude (Opus 4.8) · **Model:** `models/axtell_firms.py` + ports
**Readiness:** HIGHEST — real income, a `parent` lineage field, and pre-marked `allow_*` seams already exist.
**Reference:** the DGA template (`00-report-findings.md` §2). Sequence: GA → RL/policy → LLM-params → viz → ports.

Axtell is sequenced **first** across the three models because its economy already supplies a genuine
income variable and the reproduction scaffolding is half-present.

---

## 1. Economic model of the birth

- **Income variable (already present):** `income_i = production(firm_effort, p) / firm_size`
  (`axtell_firms.py:140`, equal output-sharing). This is the budget the birth is constrained by.
- **Wealth accumulator (NEW):** add a persistent `wealth` field to `AgentRecord` (`:179-190`), accruing
  `income_i − reservation_consumption` each period (or simply cumulative `income_i` if consumption is out
  of scope for v1). This is what `can_reproduce` reads — income *stock*, not the per-period *flow*, so the
  gate matches the DGA's "wealth exceeds `theta·init`" semantics.
- **Birth gate (`can_reproduce`):** `wealth > theta_repro * init_wealth_ref` where `init_wealth_ref` is a
  fixed per-agent reference (e.g. the agent's first-period income or a model constant), and `theta_repro`
  is a heritable reproduction ratio drawn `ln θ ~ U(ln 5/4, ln 5)` (reuse `draw_theta`,
  `sugarscape_genetics.py:59`). Note this is a **new θ distinct from the existing Cobb-Douglas `theta`**
  (:301) — name it `theta_repro` to avoid collision.
- **Conservation:** the parent pays the child's endowment — debit half the birth threshold from the
  parent's `wealth` and seed the child's `init_wealth_ref` with it (mirror `sugarscape.py:730-733`).
- **Economic-validity caveat (adversarial finding 4 — needs sign-off).** `income = output/firm_size` is a
  *collectively produced, equally shared* residual, not an individual budget. Gating (and debiting)
  reproduction on an individual `wealth` stock therefore couples birth-fitness to **firm-size luck** and
  rewards **free-riders** in large firms — the opposite of the effort/migration dynamic Axtell studies.
  This is an ON-path validity issue (parity tests do not catch it). Decide before building: is the
  reproduction fitness meant to reward individual effort (then gate on `theta·effort`-linked *produced*
  surplus, not shared income) or is firm-size-coupled fitness the intended experiment?

## 2. GA reproduction (Python) — the core

- **Switch:** add `reproduction: bool = False` to `AxtellModel.__init__` (`:~420`); store
  `self._reproduction`; add `self._next_aid` (seed from `n_max+1`) and `self.births = 0`.
- **Parity firewall:** draw the genome (`theta_repro`, `mut_rate` via `draw_mut_rate`) only when
  `reproduction` (or a later tier) is on, from a dedicated `rng_substream(("genome", aid))` drawn **after**
  the existing per-agent init draws (θ, effort, neighbours at `:438-443`), so the `self.rng` activation
  sequence is untouched. Inert defaults (`theta_repro=0.0`) ⇒ `can_reproduce` always False when off.
- **Insertion point:** `run_period()` (`:505-524`). Insert `self._reproduce()` **after** the activation
  loop and after `_reap()` (add a `_reap` that removes bankrupt firms/agents — see §3), before
  `self.ticks += 1`. The pre-marked `allow_spawn` hook in `_apply_extensions` (`:495-503,500`) is the
  intended seam; wire the real spawn there or call `_reproduce()` once per period.
- **The birth (dual-tracked state — the Axtell-specific complication):** a birth must
  (a) mint a fresh `aid` from `self._next_aid`; (b) add an `AgentRecord` to `registry._records` with
  `parent=<parent aid>` (the `:188` field, finally used), inheriting+mutating `theta`/`theta_repro`, a
  fresh `mut_rate`, and a starting `effort`/`firm_id` (join parent's firm or a startup firm via
  `commit(startup=…)`); (c) construct the `AxtellAgent`, endow `FirmView(registry, aid)` +
  `rng_substream(aid)` (scoped — POLA), `self.add(agent)`, and update `self._by_id[aid]` (`:462`) so
  `run_period`'s `self._by_id[aid]` lookup (`:510`) resolves; (d) **update the activation draw bound** —
  `run_period` draws `aid = rng.randint(1, n_max)` (`:509`); with a growing population this must become
  `randint(1, current_max_aid)` **or** switch to sampling from `list(self._by_id)` so births are actually
  activated.

  **Named sub-gate `AX-NMAX` (adversarial finding 1).** This draw-bound change is the single most
  error-prone step and — unlike the genome draws — it is on the **shared `self.rng`** activation stream,
  NOT a private substream, so the report's post-order-substream firewall does **not** cover it. It must be
  its own explicitly-gated branch (`if self._reproduction: bound = current_max_aid else: bound = n_max`)
  with its own OFF-path assertion (`test_axtell_activation_bound_off_unchanged`), because if the ON branch
  ever executes with reproduction off, `rng.randint`'s argument changes and the whole activation sequence
  diverges silently. The genome substreams are safe by construction — `rng_substream(("genome", aid))`
  seeds from `f"{seed}\x00{key!r}"` (`baseagent/model.py:72`), independent of `self.rng` and of population
  size — **provided the key stays the stable integer `aid`**, never a population-count-derived value.

## 3. Selection / death (NEW `_reap`)

Axtell has no death today (fixed population). Add income-driven exit as the GA selection operator: an
agent whose `wealth` falls below a bankruptcy floor (or a firm whose output collapses) is removed —
delete from `registry._records`, `self.agents`, and `self._by_id`. Order **reap → reproduce** so freed
`aid`s / firm slots host births. Keep death **opt-in with reproduction** (both off by default ⇒ parity).

## 4. RL / policy tier (additive)

- **Heritable trait already ideal:** `theta` (income-vs-leisure Cobb-Douglas exponent, `:301,441`) is a
  1-D policy. Reward = realized `income_i`. GA already selects on it; the RL arm adds **directed
  mutation** at birth: elitist (step child's `theta` toward the `theta` of the highest-income agent) or
  LLM-proposed (bounded integer step via `decide_birth_adjustment`, `sugarscape_control.py:39`).
- **Optional richer policy:** a weight vector over `{own_effort, others_effort, firm_size}` scoring
  candidate firms in `step()` (`:305-329`), inherited + `mutate_weight`-mutated — the S2 analogue.
- Reuse the model-owned `CapabilityManager` cap pattern; the child holds no cap (POLA).

## 5. LLM-parameter mutation tier (Python only)

Per `00-report-findings.md` §7: add the child's `llm_params` genome sub-vector (over the enabled
`MUTATABLE_LLM_PARAMS[(provider, model)]` subset), mutate at birth (clamped to registry bounds), and apply
model-side into the per-call recipe/env at the mediated seam. Axtell's `LLMFirmAgent` (`:332`) is the
augmented agent; only its births carry mutated LLM params. Ollama-loopback default, fail-closed, budgeted.

## 6. Viz

- Model support first (above), then: `<label><input type="checkbox" id="axtell-reproduce"> reproduction</label>`
  in a new `#axtell-panel` `<span hidden>`; read `reproduce: $("axtell-reproduce").checked` into `params`
  (`index.html:924`); forward `reproduction:!!p.reproduce` in `axtellEngine.reset()` (`:391`); add
  `syncAxtellPanel()` gated on `(model==="axtell")` and wire `onchange = reset` (init-only).
- Requires the endo.js `AxtellModel` (`ports/endojs/models/axtell_firms.mjs:161`) to accept the
  `reproduction` kwarg first (§7).

## 7. Ports (per-language nuances)

The income gate (`can_reproduce`) is already the DGA pattern in every port; the work is porting Axtell's
*birth mechanics* and adding the toggle. Parity = internal determinism per seed (not bit-match).

- **C (`ports/c/axtell_firms.c`):** mirror `dga.c`'s `pop_push` realloc-doubling (`dga.c:324`) and
  `model_reap` compaction with per-agent `free` + `ba_rng_free` (`:483-485`). The dual-tracked
  record/agent split must be replicated in C's struct layout; watch the realloc-invalidation hazard flagged
  at `dga.c:531`. Add a `reproduction` flag to the model struct (native ports hardcode it ON — see
  `dga.c:549`).
- **C++ (`ports/cpp/src/axtell_firms.cpp`):** `vector<AxtellAgent*>` (pointers ⇒ push_back safe);
  `new/delete` per agent as in `dga.cpp:557,504-515`. Add the toggle flag.
- **Rust (`ports/rust/src/bin/axtell_firms.rs`):** **the outlier.** No free-and-compact — use the DGA's
  tombstone+index model (`dga.rs:22-30`): dead agents `alive=false`, firm/occupancy references are stable
  `Vec` indices. Firm membership currently by id; ensure births push to the `Vec` and record indices.
  Trades/firm-writes cannot hold two `&mut` — follow the copy-then-write-back pattern (`dga.rs:637-647`).
  Add the flag; gate the reproduce call (currently unconditional, `dga.rs:918`).
- **Julia (`ports/julia/models/axtell_firms.jl`):** `push!(m.pop, child)`; `reap!` rebuilds a survivor
  vector; GC reclaims — no manual free (`dga.jl:523-533,580`). Mind 1-based indexing. Add the flag.
- **endo.js (`ports/endojs/models/axtell_firms.mjs`):** strongest POLA — mint the child endowment fresh
  and hardened per birth (mirror `sugarscape_exchange.mjs:631`); `Model.add` push; `_reap` filter + GC.
  This is where the runtime toggle already has a working reference (`sugarscape_exchange.mjs:461,607`).
- **LLM-parameter tier: NOT ported** — leave the field-less `augmented()` seam as-is in every port.

## 8. Tests & gates (fail-closed)

- **Parity (the hard gate):** `test_axtell_reproduction_off_byte_identical` — reproduction=False produces
  the exact trace of today's model (same RNG sequence, no new draws). Blocks merge if it fails.
- **`AX-NMAX` sub-gate (finding 1):** `test_axtell_activation_bound_off_unchanged` — with reproduction
  off, `run_period` still draws `rng.randint(1, n_max)` byte-for-byte; the `current_max_aid` branch is
  never taken. This is separate from the whole-trace parity test because the failure mode (a silent
  divergence of the shared activation stream) is specific and high-value.
- Existing gate to preserve: `test_exact_pathwise_recovery_all_flags_on` (activation-draw determinism) —
  the `n_max` draw-bound change (§2d) must not break it when reproduction is off.
- New: birth conservation (parent debited = child endowed); `can_reproduce` income gate; `_reap` bankruptcy
  removal updates all three structures; scoped-endowment POLA test (child holds no model/registry ref).
- Per-port `--selftest` RNG-free primitives must still match Python.
- Close: `@adversarial` + `@conflict-auditor`.

## 9. Open decisions

- Consumption model for the `wealth` accumulator (cumulative income vs income−consumption) — affects the
  birth-rate calibration.
- Whether death (`_reap`) ships with reproduction v1 or as a separate toggle.
