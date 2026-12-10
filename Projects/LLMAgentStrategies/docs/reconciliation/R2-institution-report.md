# R2 — Institution decision report (auction microstructure × evolutionary layer)

**Item:** R2 of `Projects/RECONCILIATION-AgenticCapital-LLMAgentStrategies.md`.
**Date:** 2026-09-03 · **Author:** Claude (Opus 4.8). **Status:** report → (audit) → plan.

## 1. Domain reviewed
- `models/zi_traders.py` — the built market: a **continuous double auction (CDA)** (`Market`, single
  outstanding bid/ask, `_execute`, integer prices), `MarketHandle` capability (`post_bid/post_ask`,
  `best_bid/best_ask`, `ceiling`, `my_fill`), `ZITrader` (random no-loss draw), `LLMTrader` (price via
  `request_value` over the no-loss range, fail-closed to the ZI draw). **No entry/exit, rent, or capacity;**
  `reset_period()` each period, fixed population.
- `Projects/AgenticCapital/HARNESS_ALIGNMENT.md` §§1–5 and `lean/README.md` — the *concrete* wave-4 call
  auction (uniform price, breakeven prefix, capacity `Q`) and the *abstract* population theorems
  (`carrying_capacity`, `extinction`, Alchian `L3_survival_floor`/`L0_early_death_witness`), proved
  "independently of the entry rule and of agent cognition."

## 2. Findings
- **F-R2.1 — Two independent axes, and only one is built.** *Axis 1* (microstructure): CDA is built; the
  call auction is not. *Axis 2* (evolutionary layer: entry/exit/rent/capacity): **neither** model has it.
  The reconciliation report's recommendation ("add the evolutionary layer on the CDA next") is therefore an
  Axis-2 build on the existing Axis-1 substrate — no call auction required for the headline population
  predictions.
- **F-R2.2 — The population theorems are Axis-2, not Axis-1.** `carrying_capacity`/`extinction`/Alchian
  hold at the abstract interface (any profit vector with realized-surplus cap `Smax`). They fail on today's
  `zi_traders.py` *only* because it lacks Axis 2 — so adding entry/exit/rent/capacity to the CDA makes the
  *aggregate* population bound testable. Only `round_cap`, the fidelity tables, and welfare-vs-volume
  clearing need the **call-auction pole** of Axis 1 specifically (not the built-CDA pole) — sharpened from
  an earlier "need Axis 1," which blurred the two poles.
- **F-R2.3 — CDA + Axis-2 avoids the call auction's *specific* fence but introduces TWO new selection-grain
  items (corrected, per adversarial).** AgenticCapital's concrete call-auction profit vector is
  aggregate-faithful only (the 2m-position simplification). A CDA fills *named* agents
  (`_execute(buyer, seller)`), so it never had that particular fence — but the Axis-2 build on the CDA is
  **not** attribution-clean for free:
  - **(a) `id(agent)`-keyed fills break under exit.** `Market._fills` is keyed by `id(agent)`
    (`zi_traders.py:87,113`); once exit lets agents be GC'd, CPython recycles `id()`, so a spawned agent can
    collide with a dead one's fill → misattributed surplus → wrong bankroll → wrong spawn. This corrupts the
    exact who-gets-rich→who-spawns grain the fence protects. The Axis-2 build **must** replace `id(agent)`
    with a stable agent key. (New item, not a discharged fence.)
  - **(b) Capacity `Q` on a sequential CDA creates a selection grain the theorems do not cover.** The
    ceiling needs `Q` (finite per-round absorption); capping trades on a CDA that matches in
    random-activation order makes *which* `Q` agents clear (and get rich, and spawn) activation-order
    dependent. The *aggregate* carrying-capacity still holds (any `Smax`-bounded IR profit vector), but the
    *selection-grain* ordering the call auction settles via its welfare-ordered breakeven prefix is **not**
    theorem-covered on the CDA. The build must specify a deterministic tie-break for which trades clear under
    `Q`, and selection-grain claims on CDA+`Q` must be marked theorem-uncovered.
- **F-R2.4 — The ZI-C efficiency bar and the ceiling bar are different experiments (and the *efficiency*
  bar's metric is itself corrected by R3).** LLMAgentStrategies §2.3's "beat ZI-C efficiency" is an
  Axis-1/CDA claim about the double-auction outcome (no population dynamics); AgenticCapital's "track the
  ceiling" is an Axis-2 population claim — a run must state which it tests. **But note (R3 F-R3.6):** as a
  *discriminator* between LLM/ZIP and ZI-C, allocative efficiency has no headroom (ZI-C is already ~99%); the
  discriminating metric must be **price convergence (Smith's α)**, not efficiency. So "which experiment" (this
  finding) and "which discriminator" (R3) are two separate corrections; both apply.
- **F-R2.5 — The LLM arm is separately gated.** Shipping the ZI-C control is free (`main()` runs it).
  Running an LLM arm is doc-02 §5 Stage 2/3 (harness seam), behind macOS-unverified confinement, with a
  base-rate expectation of non-improvement. R2 is a *decision + a native build*, not an LLM run.

## 3. Recommended decision (feeds the R2 plan)
- **Now:** keep the LLM-trader work on the **CDA**; record the decision in the glossary.
- **Next (native, no LLM):** build the **Axis-2 evolutionary layer on the CDA** — entry (spawn on
  `σ < bankroll`, wealth-conserving), exit (bankruptcy), rent `c`, capacity `Q` — behind a default-off
  parity firewall, exposing population/wealth telemetry. This unlocks R4's aggregate ceiling/extinction/
  conservation drills and R3's ceiling-null on real dynamics. **Build-spec musts (from F-R2.3):** (i) replace
  `id(agent)`-keyed fills with a stable agent key before exit is added; (ii) a deterministic tie-break for
  which trades clear under capacity `Q`; (iii) mark any *selection-grain* claim on CDA+`Q` as
  theorem-uncovered (only the aggregate bound is proved for the abstract interface). This avoids the call
  auction's 2m-position fence but explicitly owns the two new grains rather than claiming attribution-clean.
- **Later, only if wave-4 predictions are the target:** build the concrete call auction (Axis 1) + discharge
  the attribution fence for its aggregate→identity profit map.
- **Deferred/OOB:** any LLM arm on the ZI market (staging + confinement gates).
