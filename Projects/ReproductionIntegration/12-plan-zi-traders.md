# Plan — Reproduction with GA/RL for ZI Traders

**Week:** 2026-W38 · **Author:** Claude (Opus 4.8) · **Model:** `models/zi_traders.py` + ports
**Readiness:** MIDDLE — real profit (`surplus`) exists but is reset each period; needs a persistent wealth store.
**Reference:** the DGA template (`00-report-findings.md` §2). Sequence: GA → RL/policy → LLM-params → viz → ports.

Sequenced **second** (after Axtell). Births belong at **period boundaries**, not mid-tick — a period is a
whole within-period continuous double auction.

---

## 1. Economic model of the birth

- **Profit flow (present):** `surplus` (`zi_traders.py:184`) — buyer `valuation − price`, seller
  `price − valuation`, computed in `_settle` (`:227-229`), **reset every period** by `reset_period`
  (`:186-188`). This is realized profit *this period* only.
- **Wealth accumulator (NEW):** add a persistent per-agent `wealth` field that is **not** reset each
  period — it accrues `surplus` across periods. This is the income stock the birth gate reads (the DGA's
  "wealth exceeds `theta·init`" semantics). Keep `surplus` as-is for period telemetry; add `wealth`
  alongside so existing efficiency metrics (`:454,465`) are unchanged.
- **Birth gate (`can_reproduce`):** `wealth > theta_repro * wealth_ref`, `theta_repro` heritable, drawn
  `ln θ ~ U(ln 5/4, ln 5)` (reuse `draw_theta`). `wealth_ref` = a fixed reference (e.g. one round-trip's
  max surplus, or a model constant).
- **Conservation:** parent debits half the birth threshold from `wealth`; the child starts with that as
  its `wealth`/`wealth_ref` seed.

## 2. GA reproduction (Python) — the core

- **Switch:** add `reproduction: bool = False` to `ZIMarketModel.__init__` (`:329`); store
  `self._reproduction`; add `self._next_aid` and `self.births = 0`. Integer `aid`s are deliberate for
  cross-process reproducibility (`:364-366`) and the `Market._fills` dict is keyed on `aid` (`:76-79`),
  which was **explicitly designed to make future births/deaths safe** — the cleanest forward seam of the
  three models.
- **Parity firewall:** draw the genome (`theta_repro`, `mut_rate`) only when reproduction is on, from a
  dedicated `rng_substream(("genome", aid))` drawn **after** the existing per-agent draws in `_make_trader`
  (`:380-397`). Inert defaults ⇒ `can_reproduce` False when off ⇒ byte-identical.
- **Insertion point — period boundary.** `run_period()` (`:422-443`) runs the CDA to quiescence; insert
  `self._reproduce()` **between periods** — after `run_period` returns and after any `_reap`, before the
  next period's `for a in self.agents: a.reset_period()` (`:424-426`). Do **not** insert mid-tick (the
  scheduler loops `scheduler.step` many times per period).
- **The birth:** mint a fresh integer `aid` from `self._next_aid`; construct via a `_make_trader`-style
  path (`:380`) so the child gets `MarketHandle(self.market, trader)` + `rng_substream(aid)` (scoped —
  POLA) and `self.add(trader)` (`:397`). Because `Market._fills` is reset each period (`:76`) and keyed on
  the new `aid`, the child integrates cleanly next period. Inherit+mutate `valuation` and `role` (§4).

## 3. Selection / death (NEW `_reap`)

ZI has no death today. Add income-driven exit: a trader whose `wealth` stays below a floor for N periods
is removed (drop from `self.agents`; its `aid` is never recycled, so stale fills cannot misattribute —
the `:76-79` design point). Order **reap → reproduce**. Opt-in with reproduction; both off ⇒ parity.
Note: births/deaths **change the demand/supply schedule**, so `make_schedule()`'s fixed 20+20 structure
(`:289-301,367-370`) becomes dynamic — document that theoretical efficiency (`:465`) is now computed
against the *current* schedule, not the static one.

## 4. RL / policy tier (additive)

- **Heritable trait:** `valuation` (`:181`) — the private redemption value (buyer) / cost (seller). A
  child inheriting+mutating its valuation perturbs the curve endogenously (this is the interesting
  economics). `role` (`:180`) is the other heritable. ZI-C's price draw is otherwise pure `rng.randint`
  over the no-loss range (`:209,213`) — there is no strategy parameter beyond valuation, so **valuation is
  the policy**.
- **Reward = accumulated `wealth`.** Directed mutation at birth: elitist (step child valuation toward the
  highest-wealth same-role trader) or LLM-proposed (bounded step via `decide_birth_adjustment`). This
  turns ZI-C into a ZI-with-selection model where valuations evolve toward profitable niches — the RL arm.
- Model-owned cap; child holds none (POLA).

> **Economic-validity caveat (adversarial finding 4 — model-identity change, NOT additive).** Gode &
> Sunder's result is precisely that *zero-intelligence* traders reach near-allocative-efficiency;
> endogenizing `valuation` toward profit **deletes the zero-intelligence premise** and mechanically
> inflates measured surplus. Combined with §3 (births/deaths make the 20+20 schedule dynamic, so the
> theoretical-efficiency denominator moves), the RL/valuation tier does not extend the ZI model — it
> **replaces** it with a different model. Ship it only as a clearly separate, separately-named variant,
> keep a static-schedule efficiency metric for comparability, and never present its efficiency numbers as
> "the ZI result." This tier requires economic sign-off before implementation; the GA reproduction
> scaffolding and the OFF-path toggle do not.

## 5. LLM-parameter mutation tier (Python only)

Per `00-report-findings.md` §7: the augmented `LLMTrader` (`:232`) carries an `llm_params` genome
sub-vector over the enabled `MUTATABLE_LLM_PARAMS[(provider, model)]` subset; mutate at birth (clamped to
registry bounds); apply model-side into the per-call recipe/env at the mediated `request_value` seam,
fail-closed to provider defaults, budgeted, Ollama-loopback default. Child never holds the backend.

## 6. Viz

- ZI currently has **no `#param` widget** (`param: null`, viz `MODELS`), so it gains its first control:
  `<label><input type="checkbox" id="zi-reproduce"> reproduction</label>` in a new `#zi-panel`
  `<span hidden>`; read `reproduce: $("zi-reproduce").checked` into `params` (`index.html:924`); forward
  `reproduction:!!p.reproduce` in `ziEngine.reset()` (`:354`); add `syncZiPanel()` gated on
  `(model==="zi")`, `onchange = reset` (init-only).
- Requires the endo.js `ZIMarketModel` (`ports/endojs/models/zi_traders.mjs:142`) to accept the
  `reproduction` kwarg first (§7).

## 7. Ports (per-language nuances)

Income gate already the DGA pattern per port; port ZI's period-boundary birth + toggle. Parity = internal
determinism per seed.

- **C (`ports/c/zi_traders.c`):** growable `pop` via `pop_push` realloc (`dga.c:324`); `_reap` compaction
  with `free` + `ba_rng_free`. Because ZI keys fills on integer `aid`, C must ensure the new `aid` is
  unique and never recycled (mirror the Python `:76-79` invariant). Add the reproduction flag (native
  ports hardcode ON).
- **C++ (`ports/cpp/src/zi_traders.cpp`):** `vector<ZITrader*>` + `new/delete`; period-boundary birth is
  simpler than the DGA's per-tick one. Add the toggle.
- **Rust (`ports/rust/src/bin/zi_traders.rs`):** tombstone+index model (`dga.rs:22-30`) — dead traders
  `active=false`/tombstoned; the market's fills indexed by stable index, not pointer. The CDA's paired
  matching must not hold two `&mut` into the trader `Vec` (copy-then-write-back, `dga.rs:637-647`). Add
  the flag; gate the reproduce call.
- **Julia (`ports/julia/models/zi_traders.jl`):** `push!` + `reap!` survivor rebuild + GC; 1-based
  indexing. Add the flag.
- **endo.js (`ports/endojs/models/zi_traders.mjs`):** hardened per-birth endowment; `Model.add` push;
  `_reap` filter + GC. Runtime-toggle reference is `sugarscape_exchange.mjs`.
- **LLM-parameter tier: NOT ported.**

## 8. Tests & gates (fail-closed)

- **Parity (hard gate):** `test_zi_reproduction_off_byte_identical` — reproduction=False reproduces
  today's trace exactly (efficiency, price series, fills unchanged).
- New: `wealth` accumulates across periods and is NOT reset (`surplus` still is); `can_reproduce` income
  gate; conservation; period-boundary-only births (no mid-tick population change); `aid` uniqueness /
  no-recycle (fills never misattributed); scoped-endowment POLA.
- Efficiency metric documented against the dynamic schedule.
- Per-port `--selftest` matches Python.
- Close: `@adversarial` + `@conflict-auditor`.

## 9. Open decisions

- `wealth_ref` definition (round-trip max surplus vs model constant) — sets birth-rate scale.
- Whether death changes the reported theoretical-efficiency denominator or a second "static-schedule"
  metric is kept for comparability.
