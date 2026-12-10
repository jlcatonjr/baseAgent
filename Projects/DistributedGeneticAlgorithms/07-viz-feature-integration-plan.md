# Plan — Full DGA Feature Integration Across Every Viewer Instance

**Goal:** make the four DGA controls — **crossover rate**, **% basic**, **GA breed**, **split map** —
behave consistently on *every* language instance in the viewer, not just the endojs live column.
Per the operator's guidance: live columns honour the controls by running the parametric model;
trace columns honour them by **swapping the reference fixture** for the selected options.

---

## 1. Review — where each control works today

| Control | endojs (live) | `*-wasm` (live: c/cpp/rust/endojs/julia) | native trace (python/c/cpp/rust/julia) |
|---|---|---|---|
| **split map** | ✅ live rebuild | ✅ live rebuild (just added) | ✅ swaps to `<lang>-dga-split` |
| **crossover rate** | ✅ live | ❌ hardcoded `CROSSOVER=0.5` | ➖ continuous (baked in fixture) |
| **% basic** | ✅ live | ❌ hardcoded all-Basic | ➖ continuous (baked in fixture) |
| **GA breed** | ✅ live | ❌ hardcoded all-Basic | ❌ no basic-vs-evolve fixture pair |
| **panel shown for** | dga+endojs only | **nothing but split** | **nothing but split** |

Root causes found in review:
- **Interface:** the init-knob panel (`#dga-panel`) is gated to `language==='endojs'`, so wasm-live
  and trace columns never show crossover / % basic / GA breed at all. (Only `#dga-split-panel` shows
  for all.)
- **WASM host (`wasm/demo/model-hosts.mjs`):** `dga()` accepts only `{seed, n, split}`. Breed is
  hardcoded `BREED_BASIC` at gen-0 and at reproduction; `CROSSOVER` is a `0.5` constant; the movement
  `policy` is **Basic-only** (the Optimizer Cobb-Douglas branch is never taken). So it cannot express
  % basic, GA breed, or a custom crossover rate yet.
- **Native binaries:** both the canonical and `--split` runs use `breeds="evolve"` (n=250 / n=2000).
  There is **no Basic-breed native trace**, and Python's canonical fixture is Basic — so the GA-breed
  toggle has no coherent fixture pair across languages.

---

## 2. Design approach

- **Live columns (endojs + all `*-wasm`):** run the fully parametric model. Every control maps to a
  constructor argument. No fixtures involved.
- **Trace columns (python/c/cpp/rust/julia native):** a fixture is a *frozen run*, so only the
  **discrete** toggles can be honoured by swapping files — **split (2) × GA breed (2) = 4 variants**
  per language. The **continuous** knobs (crossover, % basic, n, seed) are baked into each fixture;
  the UI disables them (with a note) when a trace column is active.

---

## 3. Phased plan

### Phase A — WASM-live full parity (`wasm/demo/model-hosts.mjs`)
1. `dga({... , crossoverRate=0.5, breeds="basic", evolveBreed=false})`: replace the `CROSSOVER`
   constant with the param.
2. **Gen-0 breed assignment:** draw each agent's breed from the model rng — `evolveBreed` ⇒ Bernoulli(0.5);
   else Bernoulli(`breedsFrac`) for the % basic fraction (1 ⇒ all Basic, 0 ⇒ all Optimizer). Mirror
   `_select_basic`.
3. **Optimizer movement branch:** add a Cobb-Douglas welfare site-score to `policy` for Optimizer
   agents (the `cobbDouglasWelfare` primitive already exists). Trade already handles Optimizers
   (`sugarReservation`/`wouldCrossTarget` branch on breed) — only movement is missing.
4. **Breed mutation at reproduction:** in `modelReproduce`, flip the child's breed with
   `mutateBoolean(parent.breed, mut_rate)` when `evolveBreed`; a Basic child keeps drawing gamma/delta;
   carry latent gamma/delta for Optimizers. Mirror `make_child`.
5. Register `mean_gamma`/`basic_share` correctly for a mixed population (already collected).

*Effort: moderate. Risk: the Optimizer movement branch is the one genuinely new piece of logic; it
must match `TwoGoodSugarAgent`'s welfare move. RNG differs from the ports by design (mulberry32), so
this is validated by behaviour bands via `viz/check_dga.mjs`, not bit-parity.*

### Phase B — Native-trace fixture matrix (2×2 per language)
1. **Native binaries (c/cpp/rust/julia):** add a `--basic` flag (alongside `--split`) selecting
   `breeds="basic"` vs the current `evolve`, so each binary can emit all four combos. **Keep the
   existing default (`no flags`) byte-identical** — the parity firewall is preserved because the flag
   is opt-in and does not change the default draw order.
2. Emit the 4 fixtures per native language: `{peaks,split} × {basic,evolve}` →
   `<lang>-dga.trace.json` (peaks/evolve, existing), `<lang>-dga-split.trace.json` (split/evolve,
   existing), **new** `<lang>-dga-basic.trace.json` (peaks/basic) and
   `<lang>-dga-split-basic.trace.json` (split/basic).
3. **Python (`make_samples.py`):** `make_dga` is already parametrized (`landscape`, `breeds`, `n`);
   add the 2 missing combos, and align the naming with the native scheme.
4. **Naming convention** (final): `<lang>-dga[-split][-basic].trace.json`; absence of `-basic` ⇒ the
   GA-breed (evolve) run — this makes the trace helper a pure string build.

*Effort: native flag + regeneration. Risk: parity — verified by the existing `check_dga_native`
gate (default trace must stay byte-identical).*

### Phase C — Interface unification (`viz/index.html`)
1. **Panel visibility:** show crossover / % basic / GA breed for **all live columns** (endojs **and**
   `*-wasm`), not just endojs. For **trace** columns, show GA breed + split (they map to fixtures) and
   render crossover / % basic / n disabled with a "baked into trace" hint.
2. **Param threading:** extend `PARAM_BUILDERS.dga` (already receives `p`) to pass `crossoverRate`,
   `breedsFrac`, `evolveBreed` into the wasm host.
3. **Trace helper:** generalize `trcDga` to build the filename from *both* toggles:
   `samples/<lang>-dga${split?'-split':''}${evolveBreed?'':'-basic'}.trace.json`.
4. Re-`reset()` on any of these toggles (already wired for split/GA-breed; add crossover/% basic to
   the live-only rebuild path they already have).

### Phase D — Validation & parity
- `viz/check_dga.mjs` (endojs behaviour bands) and `viz/check_dga_native.mjs` (native determinism +
  **byte-identical default trace**) must both still pass.
- WASM host: deterministic per seed; split ⇒ 0 mixed cells; a mixed/evolve population produces a
  finite clearing price and a varied `mean_gamma`.
- All 4×5 = 20 native + 4 python fixtures parse as `baseagent-trace/v1` DGA traces.

---

## 4. Cost / footprint

- **Repo size:** 2 new fixtures/language × 5 languages ≈ **10 new trace files, ~25 MB** added
  (each ~2–3 MB). Existing 2/language stay. Total DGA fixtures: 4 × 5 = 20 native + 4 python.
- **Code:** ~1 wasm-host function reworked (Optimizer movement + breed params), a native-binary flag
  in 4 languages, ~30 lines of interface wiring, `make_samples.py` additions.

---

## 5. Decisions for the operator

1. **Fixture-matrix scope.** Full 2×2 per language (**+~25 MB** of trace JSON in the repo), or a
   lighter set (e.g. keep GA-breed live-only and only fixture the `split` axis — the current state)?
   *Recommendation: full 2×2 — it is the only way trace columns show the GA-breed change, which is the
   point of the request.*
2. **WASM Optimizer movement.** Implement the Optimizer move branch so `*-wasm` honours % basic /
   GA breed (recommended), or restrict `*-wasm` to crossover + split for now?
   *Recommendation: implement it — otherwise wasm-live still can't show % basic / GA breed.*
3. **Native `--basic` flag.** OK to add an opt-in flag to the four native binaries (default trace stays
   byte-identical)? *Recommendation: yes.*

---

## 6. Suggested execution order

A (wasm-live) → C (interface, so the live columns light up immediately and are verifiable) →
B (native fixtures, the largest but most mechanical step) → D (validation), committing after each
phase and keeping the parity firewall green throughout.
