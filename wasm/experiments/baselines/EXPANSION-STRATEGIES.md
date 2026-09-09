# Expanding on the Agentic-Harness Baseline — Strategies

**Generated:** 2026-09-08 · **Companion to:** `baselines/REPORT.md` (the results) · **Plan of record:**
`tmp/by-week/2026-W37/baseline-expansion-strategies.{plan.md,steps.csv}` · **Runner:**
`wasm/experiments/baseline-battery.mjs`

The baseline proved one thing precisely: the **agentic harness** — a single *generic actuator*
(`wasm/endojs/guest.mjs`) — reproduces each model's **endogenous** policy, and its output is byte-identical
to the ccpp guest (`baselines/endojs/cross-guest-compare.json`), under two invariants (`rng_draws == 0`,
`asks == steps`). That fixed, deterministic reproduction is a **control**.

**What a strategy can extract from that control depends on which variable it moves — and not every
strategy produces "divergence":**

- **Policy / mediation strategies (1, 2, 4)** change what the harness is *told to do* or *allowed to do*,
  so any emergent shift is **attributable divergence** from the control (the control is deterministic and
  identical, so nothing else can explain the shift). This is the ablation logic — and it holds *only*
  because the baseline is byte-identical and `rng`-free.
- **Invariant-confirming strategies (3, 9, 10)** change the *language*, *time*, or *scale* and confirm an
  **invariant** — identity across guests, drift-freedom, or performance cost. They yield **no behavioural
  divergence** to attribute (correctness is language-invariant by construction); saying otherwise would
  oversell them.
- **Estimate strategies (8)** tighten the *confidence* of the control itself.

Each strategy below names its plug-in **seam** (a real file:line), whether it runs **in-session now** or
needs an **operator/rewire/design** step, its **guardrail**, and the **signal** it produces.

Two standing guardrails shape the split (doc 16 §0, `ports/endojs/run.mjs:8`): **no real LLM in-session**,
and the **wasm build is operator-OOB**.

## What each strategy changes (vs the control)

Detail sections are grouped by readiness (Tier A / B), which **reorders** this list; the `#` column keeps
the mapping. "Signal type" says whether the strategy yields divergence, an invariant check, or an estimate.

| # | Strategy | Changed variable | Signal type | Seam (file:line) | Runnable now? | Guardrail |
|---|---|---|---|---|---|---|
| 1 | Scripted non-endogenous policies | the policy | **divergence** | `model-hosts.mjs` per-model `policy` closure (e.g. :177, :206) | ✅ in-session | deterministic; no LLM |
| 2 | Real agentic / LLM policy | the policy (adversarial) | **divergence** | same seam + a backend | ❌ design + operator | assumed-adversarial tier (doc 01 §4) |
| 3 | Cross-language replay as own anchor | the guest language | **invariant (identity)** | `--compare` / runner factory | ⚠️ needs built guests | wasm build operator-OOB |
| 4 | Budget / revoke attenuation | the mediation | **divergence** | `host.mjs:37-49` — **not on the battery path** | ⚠️ needs mediation rewire | fail-closed = stay |
| 5 | Adversarial escape / containment | the guest (hostile) | invariant (confinement) | `deny-probe.mjs` (realm) + new action suite | ⚠️ partial in-session | node/SES ≠ StarlingMonkey |
| 6 | Mixed plain + augmented populations | population composition | **divergence** (needs #1/#2) | host-side `policy(i)` branch | ⚠️ only with a differential policy | plain trusted / augmented confined |
| 7 | Parameter sweeps / sensitivity | model params | divergence surface | runner params loop | ✅ in-session | none (pure compute) |
| 8 | N-seed statistical rigor | sample size | **estimate** | runner seed set | ✅ in-session | none |
| 9 | Regression / golden-master gate | time (drift) | **invariant (drift)** | stored `series_digest` + CI | ✅ in-session | none |
| 10 | Performance & scaling | agents × ticks × language | **invariant (cost)** | `compute` mode (`wasm/bench/`) | ⚠️ per-guest build | build operator-OOB |
| 11 | New models + viz integration | the model set | enabling | `WORLDS` registry (:111) + viewer | ✅ in-session | fixture must exist (C-4) |

---

## Strategy detail

### Tier A — runnable in-session now

**1 · Scripted non-endogenous policies — the first honest step past the control.**
Replace a model's **`policy(i)` closure** (each builder in `model-hosts.mjs` defines its own — e.g.
Schelling at :177, Sugarscape at :206; the shared `Model.ask` at :157 merely dispatches
`policy(ctx.cur)` and ignores the prompt, so the closure, not the wrapper, is the scriptable seam) with a
*scripted* alternative: a **noise-perturbed** rule (ε-random deviation from the endogenous action), a
**boundedly-rational** rule (act on a truncated view / every k-th tick), or a **myopic vs far-sighted**
variant. Because the control is byte-identical and `rng`-free, any scalar shift is **entirely
attributable to the policy change**. *Signal:* divergence of the emergent bands (does perturbed Schelling
still reach 0.75? at what ε does segregation collapse?). *Guardrail:* deterministic, seeded, no LLM.
**Recommended first expansion** — it validates the "baseline as control" premise before heavier machinery,
and every other divergence strategy (4, 6) is easier once a `--policy` injection point exists.

**7 · Parameter sweeps / sensitivity — baselines as a surface, not a point.**
The runner already takes params; wrap it in a sweep (Schelling threshold ∈ [0.3, 0.8]; Sugarscape n and
vision; ZI schedule; DGA crossover/mutation). Store a **grid of manifests** and emit the tipping points
(e.g. the Schelling threshold at which segregation stops rising). *Seam:* a params loop around `runOne`.
*Signal:* a divergence *surface* over the parameter space — sensitivity/robustness of each emergent
result. *Guardrail:* none (pure compute).

**8 · N-seed statistical rigor — replace the 3-seed band with a distribution.**
Lift seeds from 3 to N (e.g. 30) and report mean ± CI per metric instead of a min/max band. *Seam:* the
`seeds` array + a stats reducer in the manifest. *Signal:* confidence intervals and effect sizes — this
tightens the *estimate* of the control, enabling honest significance claims when policies (Strategy 1/2)
are later compared. *Guardrail:* none.

**9 · Regression / golden-master gate — freeze the baseline as a test.**
The manifests already carry a `series_digest`, and the cross-guest run is now persisted
(`cross-guest-compare.json`). Add a `--check` mode that recomputes and asserts against the stored digests,
and wire it into CI as a **fail-closed** gate. *Seam:* the existing digests + a compare branch. *Signal:*
an *invariant* — drift-freedom of the guest, host, and models over time. *Guardrail:* none.

**11 · New models + viz integration.**
Adding a model is one entry in the `WORLDS` registry (`model-hosts.mjs:111`); the battery, `--compare`,
and manifest schema then apply unchanged. Separately, wire the baseline traces
(`baselines/endojs/traces/*.trace.json`) into the viewer's model matrix (the `viz/docs/dga-integration.md`
pattern) so baselines are inspectable, not just asserted. This is an **enabling** strategy — it widens the
surface the others act on. *Guardrail:* the viewer's "only cells that exist are offered" rule — a column
appears only when a real fixture exists (no fabrication, C-4).

### Tier B — needs a rewire, an operator build, or is design-only

**4 · Budget / revoke attenuation — exercise the mediation, not the actuator.**
**Correction (adversarial audit):** the battery drives `model-hosts.mjs`, whose `Model.ask` (:157) has
**no revoke, no budget, no fail-closed** — it always returns a policy string. The revoke/budget mediation
lives in a **different, currently-unused host**, `host.mjs`/`makeHost` (:37-49), which only
`conformance.mjs` and `deny-probe.mjs` instantiate. So this strategy is **not wired in**: it needs a
**rewire** — port `host.mjs`'s revoke/budget into `model-hosts.mjs`'s `Model`, or route the battery's
`model-access` through `makeHost`. Once rewired: run each model **budget-limited** or **revoked at tick T**
and record the effect — past budget the guest gets `rate-limited` → its fail-closed `stay` path
(`guest.mjs:50/53`, presently **never exercised on the battery path**) freezes the population.
*Granularity:* `control.revoke()` between ticks is possible (the tick loop is external); there is **no
mid-tick / per-agent hook**, so "revoked at tick T" is the finest reachable. *Budget scope:* `host.mjs`
uses a **single global counter** over one shared `Model`, so it is **N asks/world, not N asks/agent** —
per-agent budgets need per-agent `Model` handles. *Honest scope of "caveat policy":* `host.mjs` is the
**imperative A2 prototype** (budget + revoke only); the **data-caveat / scope-token** layer of docs 06/07
is a **PROPOSAL, not built** — so "scope" attenuation is design, not runnable. *Signal:* how gracefully
each model degrades under attenuation — a security property the control cannot show.

**5 · Adversarial escape / containment — make the "assumed-adversarial" tier earn its name.**
Two **distinct** test families that the first draft conflated:
- **Realm-escape (exists, SES-gated):** `deny-probe.mjs` already runs three escapes from inside the
  SES-hardened guest — (a) ambient-global, (b) frozen-intrinsic, (c) backend-reach. Probes (a)/(b) depend
  on SES; (c) holds without it. **Honest ceiling:** a node/V8+SES pass is **not** a StarlingMonkey pass
  (doc 05 §F3; and note the componentized-SES guest *has* since been operator-validated per doc 16 §0 —
  but the in-wasm verdict for a *new* probe suite is still the operator's). The **battery path has no SES
  at all** (`maybeHarden` = identity), so a per-model realm-escape suite must adopt the deny-probe
  Compartment scaffold, not the battery.
- **Action-containment (new; needs scaffolding first):** a hostile *policy* that returns escape-seeking
  actions. **Corrections:** (i) "move outside the endowed locale" is **not currently a boundary** —
  `View.moveTo` **wraps** coordinates onto the torus (`model-hosts.mjs:147`), so any move normalises to a
  valid cell (accepted-after-normalisation, not rejected); real sub-locale scoping must be added first to
  make this a test. (ii) "un-granted caps throw `CapabilityError`" has **no triggering path today** —
  every model endows all four caps (`guest.mjs:135`), and posting to a market in a market-less world
  **silently no-ops** (`world.market && …`, :151) rather than throwing; demonstrating the throw requires a
  model variant that deliberately withholds a cap. *Signal (once scaffolded):* a confinement baseline
  alongside the correctness baseline. *Guardrail:* the assumed-adversarial tier; state the SES ceiling
  every time.

**6 · Mixed plain + augmented populations — but only with a differential policy.**
Doc 01 §5/§6: one scheduler drives plain and augmented agents together. **Scope-honest correction:** in
this harness `makeGuest` builds **one** `AugmentedAgent` reused for every agent via `ctx.cur` — a pure
pass-through of the host's `policy(ctx.cur)`. So per-agent augmentation needs **no second agent class**;
it is a host-side branch (`policy(i)` acts differently when `i ∈ augmented-set`). **But** with the *pure
baseline* policy, plain == augmented, so sweeping the augmented fraction f from 0→1 yields **zero
divergence** — Strategy 6 is **parasitic on Strategy 1 (scripted) or 2 (LLM)**: it only produces a signal
when the augmented agents run a *different* policy. Marked "✅" only in combination with Strategy 1; with an
LLM differential it inherits Strategy 2's operator gate. *Note:* the doc 01 §1 "plain agents stay on the
fast path; only the augmented fraction pays mediation cost" property describes the **real framework's
two-code-path architecture**, which this single-actuator battery does **not** implement (every agent goes
through the identical `guest.step()→ask` path) — so that efficiency claim is not demonstrable here.

**3 · Cross-language replay — confirm identity across the whole matrix.**
Today `--compare <dir>` diffs one wasm guest against the endojs series and persists the result
(`cross-guest-compare.json`). Generalise the runner's guest factory (the `--compare` path already loads a
transpiled component) so Rust/C/C++/Python/Julia each write `baselines/<engine>/`, then assert
byte-identity across all engines. *Runnable* only for guests the operator has built + transpiled (build is
OOB, doc 16 §0). *Signal:* an **invariant** — neutrality across the matrix; it **confirms identity**, it
does not produce behavioural divergence to attribute. *Guardrail:* a missing/stale artifact → documented
divergence, never a false pass (the runner's freshness heuristic already does this).

**10 · Performance & scaling — where languages actually differ.**
Correctness is language-invariant, so differentiation lives only in the `compute` benchmark
(`wasm/bench/`), where per-guest compute dominates. Turn it into a **scaling study**: sweep agents ×
ticks × work and chart each language's slope (SES/JS vs AOT Rust/C vs Julia). *Signal:* an **invariant of
cost** — the real overhead of the harness (mediation + engine) per language. *Guardrail:* cross-language
numbers need the operator's builds; the JS slope is in-session.

**2 · Real agentic / LLM policy — the destination the baseline exists for.**
Replace the endogenous policy's answer with a **mediated LLM / Goose harness** (doc 01 §4): the agent
holds only the attenuated `ask` handle, the backend stays host-side (confused-deputy-safe), and the caveat
layer (docs 06/07) bounds it. The **baseline is the control** against which the LLM policy's emergent
behaviour — and its confinement under adversarial prompts (Strategy 5) — is measured. *Runnable:* design +
operator only (no LLM in-session). *Signal:* **divergence** — does an agentic policy reproduce, amplify, or
break each emergent result, and does confinement hold when it misbehaves. *Guardrail:* the
assumed-adversarial tier; it must not ship on the plain path.

## Recommended sequence

1. **9 (golden-master gate)** — cheapest; locks the baseline (and the persisted cross-guest digests) in before anything perturbs it.
2. **1 (scripted policies)** + **8 (N-seed)** — the first real ablation + the confidence to read it; builds the `--policy` injection point.
3. **4 (mediation rewire) + 5 (adversarial scaffolding) + 6 (mixed, on top of #1)** — the security/composition properties the control can't show; each needs the small enabling change noted above.
4. **7 (sweeps)** — turn the point baselines into surfaces.
5. **3 (cross-language) + 10 (scaling)** — gated on operator builds; the identity + cost matrix.
6. **2 (real agentic/LLM)** — the destination, once 1/4/5 have de-risked policy-swap + confinement.
- **11 (new models + viz)** is an *anytime* enabling task — do it whenever a new model or an inspectable trace is wanted.

## Honest ceilings (inherited from the baseline)

- **In-session validates the guest _source_ (`makeGuest`) under node, not the SES/wasm boundary.** Even
  though the componentized SES guest has been operator-validated (doc 16 §0 records §F3 **AFFIRMED**; the
  older doc 05 body still lists it open — a doc-vs-doc lag), *this battery* runs the source under node with
  `maybeHarden` = identity. Any SES/confinement claim (Strategy 5) is node/V8+SES until re-run in
  StarlingMonkey.
- **Correctness is language-invariant by construction**, so cross-language work (3, 10) confirms identity
  and cost, not behavioural difference — the strategy table marks these "invariant", not "divergence".
- **No strategy here ships a real LLM or a wasm build in-session** — those are explicitly design + operator.
