# `wasm/experiments/` — Agentic-Harness Baseline Battery

A reproducible **battery of baseline experiments** that runs each ABM through the **agentic-harness
pathway** — the confined augmented-agent guest ⇄ mediated `model.ask` seam (doc 01 §4) — with the
**model's own endogenous decision** answering every ask. No LLM. This is the *baseline* ("operating
within the logic of the model"): a faithful-actuation correctness anchor that a future real
agentic/LLM policy, or another language's guest, is compared against.

**WASM-ENDO.js is the anchor:** the Endo.js/SES augmented-agent guest (`../endojs/guest.mjs`) is the
first guest driven; the runner is language-parametric so the follow-up (Rust / C / C++ / Python /
Julia) is a driver swap.

## Run

```bash
node wasm/experiments/baseline-battery.mjs                    # run the battery, write baselines
node wasm/experiments/baseline-battery.mjs --compare wasm/wasm-artifacts/ccpp-augmented-transpiled
```

The first form writes, per model, `baselines/endojs/<model>.baseline.json` (seed set, params, ticks,
per-seed final scalars, series digest, assertions, neutrality invariants) and a representative trace
`baselines/endojs/traces/endojs-<model>.trace.json` (a `baseagent-trace/v1` the D3 viewer renders).
Exit code is non-zero if any assertion or invariant fails.

## Models & emergent bands (8)

| model | horizon | emergent baseline asserted | band source |
|---|---|---|---|
| `schelling` | 40 | segregation rises (seg0<0.6, +>0.2, segN>0.75) | `ports/endojs/run.mjs` |
| `sugarscape` | 150 | die-off, monotone, plateau, wealth Gini>0.25 | `ports/endojs/run.mjs` |
| `zi` | 1500 | mean price converges to CE (\|mean−105\|<15) | `ports/endojs/run.mjs` |
| `axtell` | 40 | right-skew firms (largest≥3×mean), free-riding | observed-derived |
| `dga` | 200 | GA reproduction (pop grows), births, Gini>0.30 | observed-derived |
| `cda` (ZIP) | 1000 | ≥4 periods, mean efficiency>0.75, CE 105 | observed-derived |
| `cda-mix` | 1000 | ≥4 periods, efficiency in (0.2, 0.95) | observed-derived |
| `call` (ZI-C) | 20 | 20 periods, m*≤10, efficiency in (0.2, 0.8) | observed-derived |

`schelling`/`sugarscape`/`zi` bands are the `run.mjs` oracle's own assertions; `axtell`/`dga` have no
`run.mjs` oracle, so their margins were widened from the first fixed-guest run. `cda`/`cda-mix`/`call` (P5) are
the host worlds mirroring `models/cda` (P4); each also asserts the host refused no post (`rejectedPosts 0`).
Bare `cda` is ZIP only; ZI-C (with ZI-U and TAKE) is covered by `cda-mix`. Use `--only cda,cda-mix,call` to rerun
just these without rewriting the other baselines. P5 evidence (all under `experiments/harness/evidence/`):

- **Draw-level parity (primary):** `wasm_cda_draw_parity_2026-09-29.json` — with the JS random streams injected
  into `models/cda` through a test-only subclass (`experiments/harness/wasm_cda_draw_parity.py`), every period's
  transaction prices, efficiency, stop and tick count are EQUAL on both sides for ZI-C, ZIP and the mix
  (`tests/test_wasm_cda_draw_parity.py`).
- **Side by side (secondary, in distribution):** `wasm_cda_side_by_side_2026-09-29.json` — covers the `cda` world run
  with ZI-C and with ZIP only (not `cda-mix`, not `call`), each side with its own random generator; reported, not asserted. The
  intervals overlap; the ZIP mean-price interval is wider on the JS side (half-width 3.4 vs 2.2). Since the
  draw-level parity is exact, that spread comes from the different random streams (sampling over 30 seeds),
  not from the port.
- **Call clearing:** `tests/test_wasm_clear_call_parity.py` checks JS `clearCall` against Python `clear_call` on
  random books (ties, Q < m*, k ∈ {0, 1/2, 1}). Only the default `price_pair="breakeven"` (the Lean pair) is
  ported to JS; `price_pair="cleared"` is not.
- **Cross-guest identity:** `wasm_cda_identity_2026-09-29.json` (with the compared artifacts' sha256).
- **Live LLM cell:** `wasm_cda_live_cell_2026-09-29.json` (one ZI-C cell through the C component).

## How it works (and why the results mean what they do)

The host (`../demo/model-hosts.mjs`) owns the **model policy** and every live parameter; its
`Model.ask()` returns the model's decision for the current agent and **ignores the prompt**. The guest
is a **generic actuator**: it reads its own cell, asks, and executes the returned action
(`m`/`b`/`a`/`y`/`d`/`s`) through its POLA capabilities. The intelligence is in the model; the guest is
the hands.

Because the decision is host-computed, the emergent trajectory is **actuator-neutral** — it depends
only on four guest invariants, two of which the runner asserts directly every run:

1. correct action parse, and 2. right capability + args — proven by the bands matching and by
   `--compare`;
3. **the guest never draws its `rng` capability** (all randomness is host-side) — asserted
   (`rng_draws == 0`);
4. **exactly one `ask` per `step`** — asserted (`asks == steps`).

`--compare` drives a transpiled wasm guest (e.g. ccpp) through the **same** host + seed and diffs the
recorded series. A faithful guest is **byte-identical**; a stale/degenerate artifact yields a
*documented divergence*, never a false pass. Current result: byte-identical on all eight entries — the
original five against ccpp (`baselines/endojs/cross-guest-compare.json`, 2026-09-09) and the three P5 entries
against the rebuilt ccpp, cxx, rust and endojs components (`wasm_cda_identity_2026-09-29.json`). Identity shows
faithful actuation of the host's policy, not language behavior, and the digest is not sensitive to the guest's
version (the P5 report records the compared artifacts' sha256).

## Honest ceilings

- **In-session runs the JS guest source, not the wasm.** The battery drives `makeGuest` under `node`
  (`maybeHarden` = identity), the honest in-session gate while the componentize build is operator-OOB
  (doc 16 §0). `entry.mjs` ships the same `makeGuest`, so the operator's future wasm rebuild inherits
  the same behaviour. This is **not** the SES/wasm confinement boundary — that is `../endojs/deny-probe.mjs`
  plus the operator's in-wasm run (doc 05 §F3).
- **The emergent baseline is language-invariant by construction.** So the cross-language follow-up
  confirms *identity*, not per-language behavioural difference. Language/perf **differentiation** lives
  only in the `compute` benchmark mode (`../bench/`), which this battery excludes.

## Extending to the other guests (follow-up)

Point `--compare` at another transpiled guest directory:

```bash
node wasm/experiments/baseline-battery.mjs --compare wasm/wasm-artifacts/rust-augmented-transpiled
node wasm/experiments/baseline-battery.mjs --compare wasm/wasm-artifacts/python-augmented-transpiled
```

To make another language its *own* baseline anchor (not just a comparison), generalize the runner's
guest factory from `makeGuest` to a transpiled-guest loader (the `--compare` path already has one) and
write `baselines/<engine>/`. The action protocol and host are shared, so a guest that passes `--compare`
here will reproduce these same baselines.
