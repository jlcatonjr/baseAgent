# Basic-Breed Movement — CES Remediation of the Patch-Margin Stranding

**Change:** the Basic breed's site-valuation for MOVEMENT is changed from the paper's linear Eq. 8
(`(s+cs)/g + (t+ct)·g`) to a calibrated gamma-weighted **CES**, `MOVE_RHO = 0.6`. Applied to all six
implementations (Python source of record, endo.js, C, C++, Rust, Julia) and the wasm demo host.

## Symptom

On the split supply-chain map, Basic agents gathered at the **far margin of the minable patches**
(the resource↔empty boundary, off the divide) and stayed there until they died. Under the fixed
**Leontief** survival rule (die if either good depletes), those stranded agents — rich in their
local good, starved of the other, and unable to reach the divide to trade — died, and an all-Basic
split run **collapsed to zero**. The Optimizer breed never showed this, because its Cobb-Douglas
movement is already deficiency-seeking.

## Root cause

The Basic movement valuation was **linear** (perfect substitutes): more of either good always adds
the same value, with no diminishing returns. A spice-preferring Basic therefore keeps chasing spice
even when already spice-rich, **plowing off the divide into single-good territory**. Crowding then
traps it on the sparse patch margin (inward cells occupied, outward cells empty). This plow is
simultaneously the visible margin-stranding *and* the reason the split map collapses under Leontief.

## Fix — a gamma-weighted CES with calibrated curvature

Rank each visible site by

```
V = ( a·(s+cs)^ρ + b·(t+ct)^ρ )^(1/ρ),   a = 1/(1+g),  b = g/(1+g),  g = gamma,  ρ = MOVE_RHO
```

- Weights `a, b` track the target ratio: `V` peaks when `spice/sugar == gamma` (same preference the
  linear form encoded).
- `ρ` is the CES substitution parameter, elasticity `σ = 1/(1-ρ)`:
  - `ρ = 1` → linear / perfect substitutes (the old Eq. 8) — strands, collapses the split map.
  - `ρ → 0` → Cobb-Douglas / fully deficiency-seeking — fixes stranding, but the resulting low death
    rate removes the selection pressure that drove **mean_r self-regulation** (the Hayekian
    mutation-rate signature), so that documented result weakened.
  - **`ρ = 0.6` (σ = 2.5, strong-but-imperfect substitutes)** is the calibrated middle.

The Optimizer branch is unchanged (already Cobb-Douglas over metabolism-weighted holdings), so both
breeds are now deficiency-seeking.

## Why ρ = 0.6 — the calibration

A sweep over ρ, measuring split-map viability, margin-stranding, and mean_r self-regulation
(peaks map, seeds 1–5), located the point that satisfies **all three**:

| ρ | split/basic (per seed) | margin-stranded | mean_r self-regulates down |
|---|---|---|---|
| 1.0 (linear) | 0,0,0,36,0 — collapses | — | 4–5/5 |
| **0.6** | **41,131,194,180,72 — viable** | **0** | **5/5** |
| 0.0 (Cobb-Douglas) | viable | 0 | 3/5 |

ρ = 0.6 eliminates the stranding, keeps the split map viable, **and** preserves the mean_r
self-regulation that ρ→0 would erode.

## Validation

- **endo.js** `viz/check_dga.mjs`: PASS (all deterministic cross-checks + emergent bands, including
  mean_r self-regulation on every tested seed).
- **C / C++ / Rust / Julia** `viz/check_dga_native.mjs`: PASS. Every split variant now sustains a
  population instead of collapsing (final populations: C 220/158, C++ 220/158, Rust 273/240,
  Julia 190/143 for `--split` / `--split --basic`).
- Economy health preserved on the canonical peaks map (populations and prices in band).
- All 20 native + 4 Python fixtures regenerated and valid `baseagent-trace/v1`.

## Note on scope

This is a **deliberate deviation from the paper's linear Eq. 8**, in the same spirit as the
project's other evidence-driven deviations (GA-determined gamma, the `reservation_check` no-op, the
single Leontief survival rule). It changes the emitted traces for every configuration, so the
parity firewall's byte-identical baseline was intentionally reset and all fixtures regenerated; the
deterministic `--selftest` primitives (trade/reservation) are untouched and still match Python.

---

## Follow-up — the NW/SE directional bias was the TORUS

After the CES fix, a **small proportion** of agents still showed an up-left (NW) / down-right (SE)
bias, building up along the mineable margins. Instrumentation found the cause: the grid was a
**torus**, and ~**1.0% of moves** (67 of 6831 over 60 ticks, **every one an edge agent**) were
wrap-arounds across the map.

A torus is topologically incompatible with a **diagonal** SW→NE divide: the divide cannot close on
a torus, so the sugar (NW) and spice (SE) regions acquire a *second, unintended seam* along the map
edges, and edge agents teleport across it — the NW/SE bias.

**Fix:** the split supply-chain map is now **bounded** (non-toroidal) — a supply chain is crossed at
the divide, not wrapped around the edge. Neighbour/candidate cells whose raw coordinate falls outside
the grid are skipped (not wrapped) in movement, market matching, herding, and reproduction. The
**peaks map stays toroidal** (classic Sugarscape, torus-symmetric). Applied to all six
implementations + the wasm host.

**Result:** wrap moves → **0**; the NW/SE bias is eliminated and the margin buildup roughly halves
(7%→3%, the remainder being ordinary foraging). Parity: the peaks (canonical + `--basic`) fixtures
are **byte-identical** (only the `--split` path changed); only the split fixtures were regenerated.
`check_dga` and all four `check_dga_native` still PASS.
