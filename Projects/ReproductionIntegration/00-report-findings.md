# Reproduction with GA/RL — Cross-Model Findings Report

**Week:** 2026-W38 · **Author:** Claude (Opus 4.8) · **Status:** findings + plan basis
**Scope:** the three ABM models that currently have **no** reproduction — `schelling`, `axtell_firms`,
`zi_traders` — reviewed with intent to integrate income-constrained, toggleable reproduction with a
genetic-algorithm / RL substrate, across the Python reference and the five language ports, surfaced in
the viz application as a checkbox, and extended with per-provider mutatable LLM parameters. All
information transfer local and POLA-conformant **to the discipline ceiling** (Python POLA is
enforcement-by-discipline, not unforgeable; see §7 and `augment/README.md`).

Per-model implementation plans: `10-plan-schelling.md`, `11-plan-axtell-firms.md`, `12-plan-zi-traders.md`.

> **Adversarial-review caveats folded in (2026-W38).** Four `@adversarial` findings are incorporated
> and flagged inline: (1) the parity guarantee is an **OFF-path** guarantee only (§2); (2) Schelling
> cannot carry the paper's income gate — both proposed variants are non-income (§4 + Schelling plan §0);
> (3) the LLM-parameter tier has a **confused-deputy** shape and its registry must whitelist
> sampling-only fields under `@security` review (§7); (4) the RL/valuation tiers for ZI and Axtell are
> **model-identity changes**, not additive tiers (§8a). These gate execution.

---

## 1. Which models already have reproduction, and which do not

| Model | Reproduction today | Evidence |
|---|---|---|
| **sugarscape / DGA** | **Yes** — distributed-GA tiers C1–C3, plus LLM-in-GA tiers S1/S2/S3/S10 | `models/sugarscape.py`, `models/sugarscape_agents.py`, `models/sugarscape_genetics.py` |
| **schelling** | **No** — "Schelling has no reproduction"; fixed population | `models/schelling.py:125,238,297` |
| **axtell_firms** | **No** — "θ fixed; no reproduction"; fixed population | `models/axtell_firms.py:296,404,466` |
| **zi_traders** | **No** — fixed 40-trader population, `surplus` reset each period | `models/zi_traders.py:175,339,402` |

The **DGA is the reference implementation** for everything that follows. It is the source of the reusable
template; the three target models are ports of that template into economies that do not yet reproduce.

---

## 2. The reference machinery (what we are copying from the DGA)

The DGA reproduction path is a clean, six-part template (`models/sugarscape.py` + `_agents` + `_genetics`):

1. **On/off master switch, default OFF.** `reproduction: bool = False` (`sugarscape.py:55`), stored
   `self._reproduction` (:123); the phase runs only `if self._reproduction: self._reproduce()`
   (:669-670). With it off the method **never runs** and the run is **byte-identical** (:709-710).

2. **Parity firewall (three independent guarantees).** With reproduction off: (a) no genome is drawn —
   the genome block is gated (`sugarscape.py:428`) and defaults are inert (`theta=mut_rate=delta=0.0`,
   `gamma=1.0`); (b) genome draws come from a **distinct `("genome", i)` substream drawn *after* every
   existing per-agent draw** (:429), so the RNG draw order — and therefore every existing test — is
   untouched; (c) the phase never fires. This is the pattern every target model must reproduce so the
   "checkbox off" path is provably identical to today's behaviour. **Scope of the guarantee (adversarial
   finding 1):** this is an **OFF-path** guarantee only. It is sound because `rng_substream(key)` seeds
   from `f"{self.seed}\x00{key!r}"` — the **model seed + key alone, independent of `self.rng` state and
   of population size** (`baseagent/model.py:72`), *provided the key is a stable per-agent id (an integer
   `aid`), never a value derived from the live population count*. Any ON-path change that touches the
   shared `self.rng` sequence — notably Axtell's `rng.randint(1, n_max)` activation bound (§4) — is
   **not** covered by this firewall and must be gated entirely behind the reproduction flag so it can
   never perturb the OFF path; `test_*_reproduction_off_byte_identical` is the tripwire that proves it.

3. **Income-constrained birth = the `can_reproduce` / `reproduction_criteria` gate.** A birth fires only
   when the agent's wealth **strictly exceeds a per-agent multiple `theta` of its initial endowment in
   every good**: `all(good[g] > theta*init_endow[g])` (`sugarscape_agents.py:517-531`).
   `theta` is drawn `ln(theta) ~ U(ln 5/4, ln 5)`, bounds `THETA_MIN=1.25 … THETA_MAX=5.0`
   (`sugarscape_genetics.py:55-62`). **This is exactly the "income constraint" requirement** — it is
   already present in every DGA port and is the piece we generalize.

4. **Conservation — the parent pays.** The child receives exactly half of each reproduction criterion
   and the parent is debited the same amount (`sugarscape.py:730-733`); the child's `init_endow` is set
   to that gift, so its own future threshold is `theta * gift`. Goods are conserved.

5. **GA operator vocabulary** (`sugarscape_genetics.py`, a pure module taking an injected `rng`):
   - **Selection = market exit** — `pay_metabolism` starves an agent that cannot afford its metabolism;
     `_reap()` removes it (`sugarscape_agents.py:507-514`, `sugarscape.py:601-615`). No explicit fitness
     function — **death is the selection operator**.
   - **Crossover = herding** — `_herd()` finds a strictly-fitter von-Neumann neighbour (a *snapshot*,
     never a live reference) and `apply_crossover` copies each heritable trait w.p. `k`
     (`sugarscape.py:853-888`, `sugarscape_agents.py:566-574`).
   - **Mutation** — `mutate_continuous` (symmetric-in-log multiplicative step), `mutate_boolean` (flip),
     `draw_mut_rate` (`r=1/u`, `u~U(2,50)`), `inherit_theta` (inherit + mutate at the child's rate).
   - Order: **reap → reproduce** (`sugarscape.py:668-670`) so cells freed by death host births.

6. **POLA + local determinism.** Every draw uses a **named private RNGStream substream**
   (`rng_substream(key)`); child-creation draws come from the **parent's own** stream; the child gets a
   **scoped endowment** (`ResourceView` + its own id-keyed substream) and **nothing more** — never the
   grid, the field, the model, or a trade capability (`sugarscape.py:758-764`). This is why DGA
   reproduction requires `decisions="rule"`: a born child cannot be handed a backend capability without
   breaking scoped endowment.

**Reusable template checklist** (drives all three per-model plans):
add the `reproduction: bool=False` switch + `_next_aid`/`births` counters → gate all genome draws behind
it from a dedicated post-order substream → give agents inert genome defaults + own-state
`can_reproduce()`/`reproduction_criteria()` predicates → insert `_reproduce()` after `_reap()` → debit
the parent for the child's endowment (conservation) → mint the child a scoped view + id-keyed substream,
nothing more → keep mutation/crossover in a pure operator module taking an injected rng.

---

## 3. The GA vs RL framing

The codebase's reproduction substrate is the **market-as-distributed-GA** (Johnson, Caton, Miljkovic &
Rayamajhee): selection = market exit, crossover = herding, mutation = the operator library. Two learning
regimes sit on that substrate, and both are in scope for the "GA/RL" requirement:

- **GA regime (default).** Heritable traits are drawn/inherited/mutated; fitness is implicit (survival +
  realized income). This is the C1–C3 path and the natural first target for every model.
- **RL / policy regime (opt-in, on top of GA).** An agent carries a **policy genome** (a weight vector
  over decision features — `draw_weights`/`mutate_weight`/`score_candidate`,
  `sugarscape_genetics.py:109-128`), inherited and mutated at birth; the *reward signal is realized
  income*. Directed mutation can be **elitist** (deterministic step toward the fittest genome) or
  **LLM-proposed** (S1/S2/S10 — an injected backend proposes a bounded integer step through the
  fail-closed `request_value` seam; `sugarscape_control.py`). This is the RL-flavoured arm: a
  policy-gradient-like update where the "gradient" is either elitist imitation or an LLM policy proposal.

Each per-model plan sequences **GA first, RL/policy second** — the policy genome is an additive tier on a
working GA reproduction path, never a prerequisite.

---

## 4. Per-model economic readiness (where reproduction attaches)

| | Schelling | Axtell firms | ZI traders |
|---|---|---|---|
| Income/wealth field today | **none** (only `happy()` bool) | `income = firm_output / firm_size` (`axtell_firms.py:140`) | `surplus` (`zi_traders.py:184`), reset each period |
| Heritable-trait candidates | `threshold`, `kind` | `theta` (Cobb-Douglas exponent); `parent` lineage field already present (:188) | `valuation`, `role` |
| Reproduction-ready? | **least** — must *invent* a wealth quantity | **most** — real income + `parent` field + inert `allow_spawn`/`allow_agent_mutation`/`allow_compute_inheritance` flags (:99-120) already scaffolded | middle — needs a **cross-period wealth accumulator** (surplus is reset); stable integer `aid`s already designed for future exit (:76-79) |
| `_reproduce()` insertion point | `SchellingModel.step()` after `super().step()` (:334) | `run_period()` after `_apply_extensions` / the `allow_spawn` hook (:500,523) | `run_period()` at a **period boundary** (:424,443) |
| Add/remove today | `Model.add` append-only; **birth needs a free grid cell** | dual-tracked state (`records` + `agents` + `_by_id`) + `n_max` activation-draw bound must be updated | `Model.add`; stable `aid` keys pre-designed for births/deaths |

**Key nuances that shape the plans:**
- **Schelling has no economy.** Income-constrained reproduction there requires *inventing* a resource —
  the honest options are (a) a synthetic per-agent **"satisfaction capital"** that accrues while an agent
  is happy and is spent on a birth, or (b) declaring Schelling **out of scope** for income-constrained
  reproduction and shipping only the toggle + a non-income (satisfaction-threshold) variant clearly
  labelled as *not* the paper's income gate. The plan recommends (a) behind a clearly-named parameter, so
  the income constraint is real, with (b) documented as the fallback.
- **Axtell is the cleanest fit.** `income = output/firm_size` is a genuine budget; the `parent` field and
  the three inert `allow_*` flags are pre-marked seams. The complication is purely mechanical: births
  must update `records`, `agents`, `_by_id`, **and** the `rng.randint(1, n_max)` activation bound.
- **ZI needs a wealth store.** `surplus` is realized profit but is reset every period; an income-
  constrained birth needs a **persistent `wealth` accumulator** (sum of surpluses across periods) and a
  `theta`-style multiple of a reference endowment as the birth threshold. Births belong at **period
  boundaries**, not mid-tick.

There is **no agent-removal primitive** anywhere in `baseagent/` core (`Model.add` appends only) — every
port that adds death/birth must add its own compaction, which is where the language nuances bite (§6).

---

## 5. The viz checkbox contract (and what must be built)

`viz/index.html` is a single static file, no framework. Findings:

- Controls are **hand-written `<input>` elements** read via `$("id").value` / `.checked`, funnelled into
  one flat `params` object built in `reset()` (`viz/index.html:924`) and passed to an engine factory.
- Per-model extra controls live in `<span … hidden>` panels toggled by `sync*Panel()` functions keyed on
  the exact `(model, language)` pair (`:1017-1024`). The **only** checkbox pattern in the file is the
  three execution-mode toggles, read by `.checked` (`:1111`).
- **The DGA already honours a `reproduction` kwarg end-to-end** in the endo.js model
  (`sugarscape_exchange.mjs:454,461,607`) — but the viz **hardwires it `true`** at `index.html:340`. That
  literal is the seam a checkbox replaces, and the DGA is the natural template.
- **The three target models have no `reproduction` kwarg at all** — not in Python and not in the endo.js
  ports. **The viz cannot pass a kwarg a constructor does not accept**, so the model-layer feature must
  land first; the checkbox is the last wiring step.
- **There is no LLM/provider UI and no parameter manifest.** Adding any control today is a four-point
  manual edit (HTML input → `params` key → engine constructor wiring → `sync*Panel()` gating). Surfacing
  "mutatable LLM parameters" requires **introducing the per-model parameter manifest that does not yet
  exist** — a list of `{name, type, default, min, max}` records and a small generator loop.

**Checkbox contract for each target model** (repeated in each plan): (1) add the model kwarg + behaviour;
(2) add `<label><input type="checkbox" id="<m>-reproduce"> reproduction</label>` in a per-model panel;
(3) read `reproduce: $("<m>-reproduce").checked` into `params`; (4) forward `reproduction:!!p.reproduce`
in the engine `reset()` (init-only ⇒ `onchange = reset`); (5) add a `sync*Panel()` gate. Because
reproduction reshapes the population it is **init-only** — its `onchange` must call `reset()`, not
`setParam()`.

---

## 6. Language-port nuances (the "each language" dimension)

The DGA reproduction template exists in **all five ports** (C is the declared source-of-record;
cpp/rust/julia translate it; endo.js splits it into `genetics.mjs` + `sugarscape_exchange.mjs`). The
**income constraint is already the `can_reproduce` wealth-vs-`theta·init` gate in every port.** Two facts
dominate the porting work:

- **Only endo.js exposes a runtime reproduction toggle** (`this._reproduction`,
  `sugarscape_exchange.mjs:461,607`). The four native ports **hardcode reproduction ON** in their step
  loop (`dga.c:549`, `dga.cpp:575`, `dga.rs:918`, `dga.jl:603`) — each needs the flag added to reach
  parity with the Python/endo.js switch.
- **Parity is internal determinism, NOT cross-language bit-match** (`viz/trace-schema.md:62-64`;
  every DGA header: "FIDELITY, NOT bit-exactness"). Same seed ⇒ same trace *within* a language; the
  RNG-free `--selftest` primitives are the cross-language anchor.

Per-language memory / capability nuances for a **dynamic (add/remove) population**:

| Port | Capability/POLA mechanism | Add-agent | Remove-agent | Sharpest nuance |
|---|---|---|---|---|
| **C** (`ports/c`) | opaque `void* endowment`; discipline + OS (`ba_core.h:14-23`) | `pop_push` realloc-doubling (`dga.c:324`) | `model_reap` compacts + **`free`**s agent *and* its `ba_rng` (`dga.c:483-485`) | manual per-agent lifetime; realloc may move `pop` — birth code already flags the heap-ptr hazard (`dga.c:531`) |
| **C++** (`ports/cpp`) | `Endowment` owns `unique_ptr<Capability>`, move-only; `get_as` throws (`capability.hpp:100-108`) | `vector<DgaAgent*>::push_back` (`dga.cpp:557`) | `reap` compacts + `delete` (`dga.cpp:504-515`) | vector-of-**pointers** ⇒ push_back never invalidates agents; but the DGA uses raw `new/delete`, weaker RAII than the header-core models |
| **Rust** (`ports/rust`) | endowment = the struct's **owned fields**; compile-time confinement (`capability.rs:15-30`) | `Vec<DgaAgent>::push`, occupancy = **stable indices** | `reap` **cannot compact** — dead agents become **tombstones** (`alive=false`); grid stores `Vec` indices (`dga.rs:22-30,768-777`) | **the outlier** — no free-and-compact; add/remove must be index+tombstone; trades run on copied `Side` values (no two `&mut` into one `Vec`) |
| **Julia** (`ports/julia`) | `Endowment` wraps `Dict{Symbol,Any}`; `capof` throws; Route-C only (`BaseAgent.jl:69-85`) | `push!(m.pop, c)` (`dga.jl:580`) | `reap!` **rebuilds** a survivor vector; **GC** reclaims (`dga.jl:523-533`) | no manual free; **1-based** flat `occ` indexing (off-by-one vs 0-based native ports) |
| **endo.js** (`ports/endojs`) | capability = **hardened closure**; no reflection reaches closure state; SES `lockdown` under OOB (`capability.mjs:3-8`, `harden.mjs`) | `Model.add` push; **child endowment minted fresh per birth** (`sugarscape_exchange.mjs:631`) | `_reap` filters + `grid.remove`; GC (`:586`) | **strongest POLA**; the toggle already exists — this port is the reference for the *other* four |

**LLM/provider surface across ports: NONE.** A precise search returns only a field-less `augmented()`
grant (Rust `capability.rs:101`, endo.js `capability.mjs:55`, Julia `BaseAgent.jl:89`) — deliberately no
provider/temperature/api-key plumbing. **All LLM-parameter mutation is Python-only.** The ports get GA/RL
reproduction; the LLM-parameter-mutation tier (§7) is specified for Python and left as a field-less seam
in the ports.

---

## 7. The LLM-parameter mutation requirement — a NEW seam to design

**Critical finding.** In the current codebase, the "mutatable parameters" the LLM touches are **domain /
genome** parameters (`theta`, `gamma`, movement `weights`, the population `r_scale`), applied as a
bounded-integer step through `request_value`. **There is no provider-keyed sampling-parameter registry**
(no `temperature`, `top_p`, `top_k`, …) anywhere — not in the models, not in `augment/`. The requirement
"include an option to mutate mutatable parameters for the selected LLM (specific to the LLM and to the
provider); the available parameters should be mutatable" therefore describes a **new tier to be built**,
not an existing one to copy.

**How provider/model is selected today (the POLA baseline to preserve).** The augmented tier drives Goose
behind a `ModelBackend` seam (`augment/`). Provider + model are set via `GOOSE_PROVIDER` / `GOOSE_MODEL`
in a **frozen `base_env`** (`augment/live_goose.py:55-56` pins `ollama` / `qwen3:8b` on **loopback, no
credential** — the smallest-egress, POLA-preferred path; a keyed provider such as OpenRouter injects its
key into the child env **for one call only** and never retains it, `goose_adapter.py:31-34,169`). Sampling
parameters are **not** first-class fields today — they come from the Goose recipe/config.

**Proposed design (specified in each plan, Python-first):**

1. **A provider→mutatable-parameter registry.** A new pure module (e.g. `augment/llm_params.py`) exposing
   `MUTATABLE_LLM_PARAMS`, keyed by `(provider, model)` → an ordered list of parameter descriptors
   `{name, kind: "continuous"|"integer"|"bool", min, max, log: bool, default, egress_safe: bool}`.
   **`egress_safe` is mandatory and defaults to `False` (adversarial finding 3):** only fields that are
   pure *sampling* controls (temperature, top_p, top_k, penalties) may be marked `True`; any field that
   can carry free text or steer routing — `stop`, `system`, `logit_bias`, provider routing keys — is
   `False` and is **structurally forbidden** from the mutatable set. Bounds-clamping guards numeric
   *ranges*; `egress_safe` guards field *identity*, which clamping cannot. Examples:
   - `ollama / qwen3:8b` → `temperature [0,2]`, `top_p [0,1]`, `top_k [1,100] int`, `repeat_penalty
     [0.8,1.5]`, `min_p [0,1]` (Ollama exposes these as options).
   - `openrouter / qwen/qwen3.8-flash` → `temperature [0,2]`, `top_p [0,1]`, `frequency_penalty [-2,2]`,
     `presence_penalty [-2,2]` (subset the provider reliably accepts). **`top_k` is deliberately omitted
     here** (implemented registry, adversarial finding 4): OpenRouter treats `top_k=0` as "disabled", so
     0↔1 is a semantic cliff the smooth integer mutation would cross as if they were neighbours.
   Only parameters the selected provider/model **actually accepts** appear — "the available parameters
   should be mutatable" ⇒ the registry is the source of truth for *which* params are exposed; an
   unsupported param is **absent** (fail-closed), never a silent no-op that would corrupt parity.

2. **The genome carries the mutatable subset.** When an agent is LLM-augmented and reproduction is on, its
   genome includes a `llm_params` sub-vector over the *enabled* registry params. Mutation reuses the
   existing operators — `mutate_continuous` for continuous params (symmetric-in-log for positive ranges),
   a bounded integer step for integer params, `mutate_boolean` for booleans — each **clamped to the
   registry descriptor's bounds**. Inherited at birth like any other heritable trait; optionally
   LLM-directed via the S1/S2/S10 `request_value` seam (an LLM proposing the mutation step for another
   LLM's parameters — the RL-flavoured arm).

3. **POLA application at the mediated seam.** The **model** (never the child) holds the
   `CapabilityManager` cap; at each mediated call it writes the child's mutated `llm_params` into the
   **per-call** recipe/env (a copy — the pinned `base_env` is never mutated), fail-closed to provider
   defaults on any refusal/parse failure, budget-capped, with `decided_by`/`reason` telemetry. The child
   never holds the backend. Local-only: default provider stays Ollama-on-loopback (no credential); a keyed
   provider's secret remains per-call-only and non-retainable. This satisfies "all interactions and
   information transfer occur locally and follow POLA."

4. **Viz surface.** Behind the reproduction checkbox and an "LLM-augmented" toggle: a **provider dropdown
   + model dropdown** (populated from the registry), and one **"mutate" checkbox per registry parameter**
   (plus optional min/max sliders). The set of checkboxes is generated from the manifest introduced in §5
   — this is the first genuine use of the not-yet-existing per-model parameter manifest.

**Honest ceiling + confused-deputy note (adversarial finding 3).** In Python the POLA boundary is
discipline (as `augment/README.md` states); true unforgeability is the SES/WASM/OS-confinement layer
stack, gated on Track G. The LLM-parameter tier inherits that ceiling — no stronger than the existing
S1/S2/S10 tiers. Two risks the design must not underplay: (a) **confused deputy** — the model holds the
privileged egress cap and writes *agent-influenced, mutation-driven* `llm_params` into the provider
call; "the child never holds the backend" does not by itself neutralise this, which is why `egress_safe`
restricts what those values *are*. (b) **secret co-location** — a keyed provider's per-call key lands in
the same child env as agent-mutated params; "non-retainable" is a discipline claim. **`@security` must
review the registry schema itself** (not only the act of wiring a keyed provider), and the default path
stays Ollama-on-loopback with no credential. The top-line "POLA-conformant" claim means *to the
discipline ceiling*, not unforgeable.

---

## 8a. ON-path economic validity — the RL tiers change model identity (adversarial finding 4)

The parity firewall protects the OFF path; it says **nothing** about whether the ON path is
*economically meaningful*. The DGA's "death = selection" and "wealth-gated birth" transfer as *labels*,
but the underlying pressure is fabricated and uncalibrated per model, and in two cases the RL tier is a
**model-identity change, not an additive tier**:

- **ZI traders — endogenizing `valuation` deletes the premise.** Gode & Sunder's result is that
  *zero-intelligence* traders reach near-allocative-efficiency; selecting valuations "toward profitable
  niches" (ZI plan §4) removes the zero-intelligence premise and mechanically inflates measured surplus.
  Births/deaths also make `make_schedule()`'s fixed 20+20 supply/demand curve **dynamic**, so the
  efficiency denominator moves. This is not a wrinkle — it changes what the model *is*. Ship it only as a
  clearly separate model variant, with a static-schedule efficiency metric retained for comparability.
- **Axtell — income is a shared residual, so birth-fitness rewards free-riding.** `income = output /
  firm_size` is a *collectively produced, equally shared* payoff; gating (and debiting) reproduction on
  an individual `wealth` stock couples fitness to firm-size luck and rewards free-riders in large firms —
  the opposite of the effort/migration dynamic the model studies. The wealth accumulator's economic
  interpretation needs explicit sign-off.
- **All three — the selection floor is invented and uncalibrated.** None of the targets has metabolism;
  each fabricates a bankruptcy / zero-wealth exit. GA convergence behaviour is undefined until each floor
  is calibrated, and parity tests do **not** cover ON-path validity.

These do not block the OFF-path toggle or the GA reproduction scaffolding; they gate the **RL/valuation
tiers**, which require economic sign-off before implementation.

## 8. Constraints, risks, and open decisions

- **Parity is the hard gate.** Every model's "reproduction off" path must be **byte-identical** to
  today's behaviour (dedicated post-order genome substream; phase never fires). This is testable and is a
  fail-closed gate in each plan.
- **Schelling's invented resource is a modelling decision**, not a mechanical port. It needs sign-off:
  ship "satisfaction capital" as the income variable, or scope Schelling to the toggle + a non-income
  variant. **This is the one genuine open decision** (see the Schelling plan).
- **Rust's tombstone/index model** is the sharpest port constraint — any dynamic-population design must be
  index-based, diverging from C/C++/Julia free-and-compact.
- **The LLM-parameter tier is new surface** with real (if bounded) egress implications; it stays
  Python-first, Ollama-loopback-default, and fail-closed, and must pass `@security` review before wiring
  any keyed provider.
- **No agent-removal primitive in core** — each language adds its own; parity rests on internal
  determinism, not cross-language bit-match.

---

## 9. Recommended sequencing (all three models)

1. **Python GA reproduction** (switch + parity firewall + `can_reproduce` income gate + `_reproduce`
   after `_reap` + conservation + scoped child endowment), model by model, Axtell → ZI → Schelling
   (readiness order).
2. **Python RL/policy tier** (policy genome + income-reward directed mutation; elitist first, LLM-directed
   second) — additive on (1).
3. **LLM-parameter mutation tier** (`augment/llm_params.py` registry + genome sub-vector + per-call POLA
   application) — Python only.
4. **Viz** — reproduction checkbox per model (convert the DGA hardwire to a checkbox as the template),
   then the provider/param manifest + mutatable-parameter checkboxes.
5. **Ports** — add the reproduction toggle flag to the four native DGA ports; port the GA reproduction
   template into each language's schelling/axtell/zi with the memory/capability nuances of §6; leave the
   LLM-parameter tier as a field-less seam.
6. **Close** — `@adversarial` + `@conflict-auditor` after each model; `@work-summarizer` on completion
   (Rule 10).

Each numbered per-model plan expands steps 1–5 with the exact seams, gates, and tests for that model.

---

## 10. Operator decisions (2026-W38)

Following the `@adversarial` pass, the operator resolved the open items:

1. **Schelling — SCOPED OUT.** Schelling has no income variable and a satisfaction integral is not
   substantively an income constraint (finding 2), so it is dropped from the income-constrained effort;
   only `sugarscape`/`axtell`/`zi` proceed. `10-plan-schelling.md` is retained as a design record.
2. **RL tiers — separate named variants.** The ZI valuation-evolution and Axtell policy tiers ship as
   **clearly separate, separately-named model variants** with static-schedule / non-endogenized metrics
   retained for comparability (finding 4). They do not replace the base ZI/Axtell models.
3. **Implementation order — LLM-parameter registry first.** Build `augment/llm_params.py` (the
   provider-keyed, `egress_safe` mutatable-parameter registry) and route its **schema** through
   `@security` (finding 3) **before** any model/viz/port wiring. The GA reproduction scaffolding follows,
   Axtell-first.
