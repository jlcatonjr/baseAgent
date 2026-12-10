# Agentic-Harness Baseline — Results Report (WASM-ENDO.js anchor)

**Generated:** 2026-09-08 · **Engine:** `endojs` (Endo.js/SES augmented-agent guest) · **Plan of record:**
`tmp/by-week/2026-W37/agentic-harness-baseline-battery.{plan.md,steps.csv}` · **Runner:**
`wasm/experiments/baseline-battery.mjs` · **Manifests:** `wasm/experiments/baselines/endojs/*.baseline.json`

Each model is run through the **agentic-harness pathway** — the confined augmented-agent guest reads its
own cell, calls the **mediated `model.ask()`**, and actuates the returned action (`m`/`b`/`a`/`y`/`d`/`s`)
through its POLA capabilities. The host owns the **model policy** and answers every ask with the model's
**own endogenous decision** (no LLM). This is the *baseline*: does the harness faithfully reproduce the
model? Every result below is in-session evidence from `node`, not a claim about a rebuilt wasm component
(see **Honest ceilings**).

## Where the harnesses live

"Harness" is overloaded here. The **agentic harness** is the per-language *augmented-agent guest* — the
confined actuator that reads its cell, calls the mediated `model.ask()`, and executes the action. This
battery exercises only the **Endo.js** guest; the others are the `--compare`/follow-up targets. All bind
the one WIT world and one host.

| Role | Endo.js (anchor, used here) | Sibling guests (follow-up) |
|---|---|---|
| **Agentic-harness guest** (the actuator) | `wasm/endojs/guest.mjs` (`makeGuest` + `AugmentedAgent.step`) | Rust `wasm/rust/src/lib.rs` · C `wasm/ccpp/src/guest.c` · C++ `wasm/cxx/src/guest.cpp` · Python `wasm/python/guest.py` · Julia `wasm/julia/component/guest.jl` (WasmGC fallback `wasm/julia/guest.jl`) |
| **Componentize entry** (source → wasm) | `wasm/endojs/entry.mjs` | each language's build (operator-OOB) |
| **SES / confinement probes** | `wasm/endojs/deny-probe.mjs`, `run-conformance.mjs` | — |

**Shared across all guests (not per-language):**

- **Model-policy host** the battery drives (owns each model's rule + live params; answers `ask`): `wasm/demo/model-hosts.mjs`
- **Phase-0 mediation host** (revoke / budget / fail-closed; conformance): `wasm/host/host.mjs`
- **Grading harness** (liveness / mediation / confinement rig): `wasm/harness/conformance.mjs`
- **Contract** — the `world augmented-agent` WIT the guests bind: `wasm/wit/`

Rust is the **reference actuator contract** (`lib.rs` step) the Endo.js guest mirrors action-for-action;
the cross-guest identity actually demonstrated below is endojs vs **ccpp** (Rust is a follow-up
`--compare` target, not yet persisted). The digests backing the matrix's "IDENTICAL" column are committed
in `baselines/endojs/cross-guest-compare.json`.

## Summary matrix

| Model | Horizon | Seeds | Emergent baseline (asserted) | Band source | Verdict | Cross-guest (`--compare` ccpp) |
|---|---|---|---|---|---|---|
| **schelling** | 40 | 1·7·42 | segregation 0.50 → **0.91–0.92** (rise > 0.20; final > 0.75) | `run.mjs` | ✅ 3/3 × 3 | **IDENTICAL** |
| **sugarscape** | 150 | 1·7·42 | pop 400 → **235–261** die-off; wealth Gini **0.36–0.38** (> 0.25) | `run.mjs` | ✅ 4/4 × 3 | **IDENTICAL** |
| **zi** | 1500 | 0·1·7 | mean price → **103.6–104.2** vs CE **105** (\|Δ\| < 15) | `run.mjs` | ✅ 2/2 × 3 | **IDENTICAL** |
| **axtell** | 40 | 1·7·42 | right-skew firms: largest **14–58** vs mean **2.4–2.8**; free-riding **0.46–0.53** | observed | ✅ 3/3 × 3 | **IDENTICAL** |
| **dga** | 200 | 1·7·42 | GA reproduction: pop 250 → **1808–1831**; births **6.6k–13.7k**; Gini **0.47–0.52** | observed | ✅ 3/3 × 3 | **IDENTICAL** |

**Every model passes every band on every seed. Both neutrality invariants hold for all 15 runs
(`rng_draws == 0`, `asks == steps`). The Endo.js guest (its `makeGuest` source, run under node) is
byte-identical to the ccpp wasm guest on all
five models** — the actuator is language-neutral, which is what makes this a valid baseline for
comparison.

---

## Per-model results

> **Reusable block** — this is the presentation template for *every* engine (endojs today; rust/c/cpp/
> python/julia on follow-up). Fill the same six fields from that engine's `baselines/<engine>/<model>.baseline.json`.

### Schelling segregation — *a mild same-kind preference drives strong segregation*

- **Harness / policy:** guest actuator ⇄ mediated `model.ask`; policy = Schelling rule M (relocate if the
  same-kind neighbour fraction is below `threshold=0.55`). Baseline, no LLM.
- **Config:** 30×30, density 0.80 (720 agents), threshold 0.55, 40 ticks; seeds 1 · 7 · 42.
- **Emergent baseline:**

  | assertion | band | seed 1 | seed 7 | seed 42 |
  |---|---|---|---|---|
  | near-random start | seg₀ < 0.60 | ✅ | ✅ | ✅ |
  | segregation rises | segₙ − seg₀ > 0.20 | ✅ | ✅ | ✅ |
  | strongly segregated | segₙ > 0.75 | **0.9230** | **0.9197** | **0.9115** |

- **Neutrality:** rng draws 0 · asks 28 800 == steps 28 800 (all seeds).
- **Cross-guest:** IDENTICAL (endojs `bf48fc3b…` = ccpp `bf48fc3b…`, seed 42).
- **Reading:** the population self-sorts to ~0.92 same-kind neighbours from a ~0.50 random mix — the
  classic Schelling result, reproduced through the confined harness.
- **Artifacts:** `endojs/schelling.baseline.json` · `endojs/traces/endojs-schelling.trace.json`.

### Sugarscape — *carrying-capacity die-off and emergent wealth inequality*

- **Harness / policy:** policy = Epstein–Axtell rule M (move to the max-sugar, nearest, random-tie-break
  visible cell); host owns growback / harvest / metabolism / reap.
- **Config:** 50×50, n=400, two sugar peaks, growback 1, 150 ticks; seeds 1 · 7 · 42.
- **Emergent baseline:**

  | assertion | band | seed 1 | seed 7 | seed 42 |
  |---|---|---|---|---|
  | monotone non-increasing pop | — | ✅ | ✅ | ✅ |
  | die-off | final < 400 | **261** | **254** | **235** |
  | plateau | last-quarter flat | ✅ | ✅ | ✅ |
  | inequality | wealth Gini > 0.25 | **0.377** | **0.360** | **0.370** |

- **Neutrality:** rng draws 0 · asks == steps (41 228 / 40 583 / 38 126 — fewer than 400×150 because dead
  agents are not stepped).
- **Cross-guest:** IDENTICAL (`b4e15639…`, seed 42).
- **Reading:** seeded above carrying capacity, the population falls monotonically to a stable plateau and
  the survivors' wealth is skewed (Gini ≈ 0.37) — inequality no single agent intends.
- **Artifacts:** `endojs/sugarscape.baseline.json` · `traces/endojs-sugarscape.trace.json`.

### Zero-Intelligence Traders — *the institution, not the trader, produces efficiency*

- **Harness / policy:** policy = ZI-C (random price within the no-loss bound) in a continuous double
  auction; the parsed integer **is load-bearing** (it is the posted bid/ask price).
- **Config:** symmetric linear schedule (CE price 105, q* 10), 1500 ticks; seeds 0 · 1 · 7.
- **Emergent baseline:**

  | assertion | band | seed 0 | seed 1 | seed 7 |
  |---|---|---|---|---|
  | price converges to CE | \|mean − 105\| < 15 | **104.20** | **103.58** | **103.88** |
  | CE is the schedule constant | ce_price == 105 | ✅ | ✅ | ✅ |

- **Neutrality:** rng draws 0 · asks 60 000 == steps 60 000 (all seeds).
- **Cross-guest:** IDENTICAL (`269e5d92…`, seed 0). Confirms the zi price parse is faithful — the one
  model where a mis-parsed integer would have diverged.
- **Reading:** random-but-budget-constrained traders converge within ~1 of the competitive-equilibrium
  price; the intelligence lives in the double-auction institution.
- **Artifacts:** `endojs/zi.baseline.json` · `traces/endojs-zi.trace.json`.

### Axtell firm formation — *equal sharing → free-riding → right-skewed firm sizes*

- **Harness / policy:** policy = welfare-maximising (firm, effort) choice with golden-section best
  response; the guest posts the chosen effort as a bid, the host commits the transition.
- **Config:** n=400, 2 neighbours/agent, 40 reporting periods; seeds 1 · 7 · 42.
- **Emergent baseline:**

  | assertion | band | seed 1 | seed 7 | seed 42 |
  |---|---|---|---|---|
  | right-skew | largest ≥ 3× mean firm size | **27** vs 2.80 | **14** vs 2.38 | **58** vs 2.72 |
  | free-riding emerges | share > 0 | **0.522** | **0.463** | **0.530** |
  | consolidation | n_firms < 400 | **143** | **168** | **147** |

- **Neutrality:** rng draws 0 · asks 16 000 == steps 16 000 (all seeds).
- **Cross-guest:** IDENTICAL (`c5921510…`, seed 42).
- **Reading:** equal profit-sharing makes a large firm's per-member payoff insensitive to any one
  member's effort, so effort collapses (~half free-ride), agents churn, and firm sizes end
  heavy-tailed (largest ≫ mean) — perpetual micro-churn, not equilibrium.
- **Artifacts:** `endojs/axtell.baseline.json` · `traces/endojs-axtell.trace.json`.

### DGA (two-good Sugarscape-with-exchange) — *a market as a distributed genetic algorithm*

- **Harness / policy:** policy = gamma-weighted Rule-M move; host owns the bilateral market, herding/
  crossover, Basic reservation nudge, metabolism, reap, **and reproduction**.
- **Config:** 50×50, n=250 (Basic breed), 200 ticks; seeds 1 · 7 · 42.
- **Emergent baseline:**

  | assertion | band | seed 1 | seed 7 | seed 42 |
  |---|---|---|---|---|
  | reproduction grows pop | final > 250 | **1808** | **1824** | **1831** |
  | births occurred | > 0 | **9 775** | **6 634** | **13 728** |
  | inequality emerges | Gini > 0.30 | **0.522** | **0.519** | **0.465** |

- **Neutrality:** rng draws 0 · asks == steps (318 558 / 322 837 / 302 032 — grows with population).
- **Cross-guest:** IDENTICAL (`a036045a…`, seed 42).
- **Reading:** unlike plain Sugarscape, the DGA reproduces and recombines genomes, so the population
  expands ~7× while wealth concentrates (Gini ≈ 0.47–0.52) — selection and exchange acting as a
  distributed GA.  ⚠️ **This is the band that moved from the draft plan's "die-off" assumption to the
  observed "growth" once the fixed guest was run** — the reason `axtell`/`dga` bands are observed-derived,
  not `run.mjs` oracle values.
- **Artifacts:** `endojs/dga.baseline.json` · `traces/endojs-dga.trace.json`.

---

## What the invariants mean

The emergent trajectory is **host-computed**, so it is actuator-neutral *iff* the guest (a) parses the
action correctly, (b) calls the right capability, (c) never draws its `rng` capability (all randomness is
host-side), and (d) issues exactly one `ask` per `step`. (c) and (d) are asserted directly every run;
(a)/(b) are proven by the bands matching **and** by the `--compare` digests persisted in
`baselines/endojs/cross-guest-compare.json`. That identity — same host, same seed, same `mulberry32`
streams — is why "IDENTICAL" in the matrix is a real cross-guest equivalence, not a coincidence.

Caveat: given this guest's structure, (c)/(d) are close to **tautological** — `step()` calls `ask`
exactly once unconditionally and never references the `rng` capability. The assertions verify the guest
*has not drifted* from that shape (e.g. after an edit), not that host-side neutrality was independently at
risk. The load-bearing evidence for faithful actuation is the cross-guest digest identity, not the
invariants alone.

A note on the persisted digests: `cross-guest-compare.json` flags zi as `wasm_degenerate: true` because
zi's lead series (`ce_price`) is a design constant (105); the degeneracy heuristic is only consulted to
explain a *divergence*, and zi is `identical: true`, so the flag is a harmless false positive there.

## Honest ceilings

- **In-session runs the guest _source_ (`makeGuest`) under `node`, not the SES/wasm boundary.** The
  transpiled Endo.js component is stale and rebuilding it is operator-OOB (no `jco`/`componentize-js`
  in-session, doc 16 §0). `entry.mjs` ships the same `makeGuest`, so the operator's next rebuild inherits
  this behaviour. The SES boundary itself is `wasm/endojs/deny-probe.mjs` + the operator's in-wasm run.
  (The componentized SES guest *has* since been operator-validated — doc 16 §0 records §F3 **AFFIRMED**;
  the older doc 05 body still lists it open, a doc-vs-doc lag — but *this battery* still runs the source
  under node, where `maybeHarden` is identity, so the ceiling stands for these results.)
- **The baseline is language-invariant by construction.** So the follow-up cross-language replay will
  confirm *identity*, not reveal behavioural differences; language/perf differentiation lives only in the
  excluded `compute` benchmark mode (`wasm/bench/`).
- **Do not read these numbers against doc 16's 2026-08-28 capstone** (wasm C 0.50→0.86 vs Rust 0.50→0.92):
  that used a different Schelling config and predates this guest fix. Here identity is asserted
  guest-vs-guest at one fixed config + seed, where it holds exactly.

## Reproduce / extend

```bash
node wasm/experiments/baseline-battery.mjs                                          # this report's data
node wasm/experiments/baseline-battery.mjs --compare wasm/wasm-artifacts/ccpp-augmented-transpiled
node wasm/experiments/baseline-battery.mjs --compare wasm/wasm-artifacts/rust-augmented-transpiled   # follow-up
```
