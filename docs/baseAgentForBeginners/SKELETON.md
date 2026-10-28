# SKELETON — the baseAgent handbook map (single source of structure + facts)

> This is the **core outline**: the shared spine every edition (R/D/S/E) projects. It fixes two things
> the editions may **not** diverge on — the **section structure** (stable IDs) and the **canonical
> facts** each section asserts. How deep and in what voice each edition renders a section is set by
> `audience-profiles.md`; *what is true* is set here.
>
> **Editing rule (enforced by `_meta/check-skeleton.py`):** change the skeleton **first**, then project
> the change into every edition. Never add a fact, drop a section, or reorder the spine in a book alone.

## How to read this map

- **ID** — stable (`S3`, `S6.4`). An edition file marks each section it renders with the ID (heading
  anchor `{#S6.4}` or `<!-- skeleton:S6.4 -->`), so the map and the books cross-check.
- **Canonical facts** — the invariant claims. Every edition that includes the section states these
  (adapted in depth/voice), and states nothing here that contradicts them.
- **Source** — the repo file/doc the facts rest on (also collected in `SOURCES.md`). No fact ships
  without one.
- **Status marker** — ✅ *implemented & validated in-session* · ⚙ *design/proposal, not implemented*.
  Editions must preserve this marker; overclaiming a ⚙ item as ✅ is a fact error.
- **Dial** — per-edition depth `R/D/S/E` (Full/Core/Light/Skip; see `audience-profiles.md`).

---

## Part I — What it is and why

### S1 — Vision & purpose  ✅
**Canonical facts.**
1. baseAgent is a **secure, efficient, flexible, POLA-enforcing agent-based-modeling (ABM) framework**.
2. Its three goals — secure, efficient, flexible — **pull apart if "agent" means "LLM agent"**; the
   resolution is to make the LLM (and any agentic harness) an **optional augmentation**, not the base.
3. The **base `Agent` is a plain OOP ABM object** — state + behaviour, scheduled by the model — exactly
   like NetLogo / MASON / MESA / Repast / Agents.jl.
4. **POLA (Principle of Least Authority):** an agent reaches the world **only** through capabilities it
   was granted; it holds **no ambient authority**.
5. Plain agents are cheap native objects (millions of them); **only augmented agents carry a
   confinement boundary** — which is what keeps the framework both fast and secure.
**Source.** `Projects/CapabilityArchitecture/01-agent-model-and-capability-augmentation.md` §1–2;
`baseagent/README.md`; `.claude/CLAUDE.md`.
**Dial.** R Full · D Core · S Full · E Light.

## Part II — The base

### S2 — The base agent  ✅
**Canonical facts.**
1. An `Agent` is an **identity (`aid`) + an `Endowment` + a `step()`**; the scheduler invokes `step()`
   each tick.
2. It obtains authority **only** via `self.cap(name)`, which **raises if that capability was not
   endowed** — there is no global and no `self.model` back-reference.
3. The **scheduler is capability-blind** (`RandomActivation`, `SimultaneousActivation`): it orders
   activations, it grants nothing.
4. The **space/grid is model-owned** and reaches an agent only as a **scoped `LocaleView`** capability —
   never the whole grid.
**Source.** `baseagent/agent.py`, `baseagent/scheduler.py`, `baseagent/space.py`.
**Dial.** R Full · D Full · S Core · E Light.

### S3 — Capabilities & endowment  ✅
**Canonical facts.**
1. A **capability** is a **scoped, attenuated, unforgeable handle** to one sliver of authority.
2. An **endowment** is the set of capabilities a **Model grants an agent at construction**;
   capabilities flow **down** from the host, never sideways or up.
3. The **Model is the authority root**: it owns the world and **mints each agent's scoped capabilities**
   (a per-agent locale view, a private RNG stream, a market handle …).
4. **Attenuation** is concrete: `census` returns `(same, other)` counts, never neighbour objects;
   `market` posts orders and sees best quotes, never the order book or others' private values.
5. The **augmentation seam:** "ask the model" (`model-access`) is **just one more capability**. A
   *plain* agent's endowment lacks it; an *augmented* agent's endowment includes it — same base class.
**Source.** `baseagent/capability.py`, `baseagent/model.py`, `wit/baseagent-abm.wit`; doc 01 §3–4.
**Dial.** R Full · D Full · S Core · E Light.

### S4 — Three canonical models  ✅
**Canonical facts.** (Corrected 2026-10-28: baseAgent now ships **six** models: Schelling segregation,
Sugarscape, Sugarscape with exchange (DGA), zero-intelligence traders, the CDA market and Axtell firms;
`docs_src/models/index.md`. This handbook covers the original three below; the site's Models page is
authoritative for the full set.)
1. **Schelling segregation** — two kinds on a grid; an agent is content while its same-kind neighbour
   fraction ≥ a tolerance threshold; even a *mild* preference drives global segregation
   (mean same-kind fraction ~0.50 → ~0.91).
2. **Sugarscape (rules G+M)** — agents harvest sugar, pay metabolism, and die if starved; population
   falls to the landscape's **carrying capacity** and wealth **Gini** rises (~0.36; seed 42: 400 → 235).
3. **Zero-intelligence traders (Gode–Sunder ZI-C)** — agents post random *budget-bounded* bids/asks;
   prices converge to the **competitive equilibrium (~105)** at high allocative efficiency (~0.95).
4. The three **validate the core in-session** and each reproduces its **textbook emergent result** —
   evidence the POLA structure does not distort the science. (The full suite — core + the three models
   + the augmentation and caveat layers — is the **46-test modeling-core subset, all passing** (a bare `pytest tests/` now collects the whole ~600+ repo suite, not just these 46), run this session.
   Seed-42 reference figures: Schelling 0.50 → 0.91 (unhappy 407 → 0); Sugarscape 400 → 235, Gini 0.363;
   ZI efficiency 0.95, price → CE 105. A stale "21 passed" was corrected to 46 across `baseagent/README.md`,
   `ports/README.md`, and doc 15 this session.)
5. Each model uses a **POLA endowment** (census / locale / sugar-view / market-handle + an RNG stream),
   never the whole world.
**Source.** `baseagent/README.md`; the `baseagent/` model modules; `tests/` (46 tests, run 2026-08-28);
`ports/*/` model results.
**Dial.** R Full · D Core · S Full · E Light.

### S5 — One framework, many languages  ✅
**Canonical facts.**
1. Two **language-neutral contracts** make many ports **one framework, not lookalikes**:
   `wit/baseagent-abm.wit` (the *interface* spine) and `viz/trace-schema.md` (the *data* spine,
   `baseagent-trace/v1`).
2. The **WIT** declares the base agent's `step`, five interfaces — the à-la-carte capabilities
   (`locale`, `rng`, `market`, `firm`) and the `model-access` augmentation — and three **worlds**:
   `plain-agent` (no `model-access`), `firm-agent` (the Axtell firms world: `firm` + `rng`, no
   `model-access`) and `augmented-agent` (adds `model-access`). (Corrected 2026-10-28.)
3. **Ports:** Python is the **runnable reference and test oracle**; C is the **efficiency anchor and
   C-ABI seam**; Endo.js is the **confined/augmented anchor** (SES); Rust, C++, Julia are further ports.
4. **Every port emits the same trace**, and the single D3 viewer renders any of them **unchanged** —
   "visualization integrated regardless of language," proven with 9 traces (3 models × 3 languages).
**Source.** `ports/README.md`; `wit/baseagent-abm.wit`; `viz/trace-schema.md`.
**Dial.** R Full · D Core · S Core · E Light.

## Part III — Security (the heart)

### S6 — The security tiers
**S6.0 The spine (canonical facts).** ✅
1. The **same WIT capability contract** expresses **every** tier — whether a capability is a hardened
   SES closure, an owned Rust field, an opaque C handle, or a wasm resource across the ABI.
2. You **choose a tier by how much you trust the code**, not by what the model needs. Each tier adds a
   **boundary**, confines **something specific**, and has an **honest ceiling**.
3. **Three things are realized to different degrees — keep them distinct.** (a) The capability /
   mediation / caveat **logic tier** is **implemented & tested** in Python (`augment/`, S6.5/S6.6);
   (b) the runtime **boundary** that enforces it — **SES in-realm ✅** and the **WASM component ✅**
   (with the in-wasm SES deny-probe now shown in-component — PASS, 2026-08-30, S6.4) — is built; (c) the **portable policy-token
   engine** (Biscuit/Datalog) is **⚙ design-only**. An edition must not blur "the logic exists" with
   "the strongest boundary is fully proven."
**Source.** `ports/README.md`; docs 03, 04, 08; `augment/`. **Dial.** R Full · D Full · S Core · E Light.

**S6.1 Plain native — discipline / compiler.** ✅
1. **Python** — POLA by **discipline** (closure capture + convention); honest ceiling: *not a runtime
   boundary*. It is the reference/oracle, not the security anchor.
2. **C** — endowment as **opaque handles**; maximal speed, but raw handles are **forgeable** → the
   ceiling backstopped by OS/compiler confinement (Route-C).
3. **Rust** — endowment as **owned fields**; `own` = move, `borrow` = `&mut` → POLA checked at
   **compile time**.
4. **Julia** — discipline + trust; the numeric-hot-loop port (Route-C only, no native wasm component).
**Source.** `ports/README.md`; doc 08. **Dial.** R Full · D Full · S Core · E Light.

**S6.2 SES in-realm — Endo.js `lockdown()` + `harden()`.** ✅
1. `lockdown()` **freezes the realm's shared intrinsics**; `harden()` **transitively freezes** a
   capability → an **unforgeable, tamper-proof ocap handle** — a **real security boundary inside a
   single JS realm**, no VM required.
2. Measured cost: **~1%** per step (frozen objects run at plain-object speed under V8) → in-realm
   confinement is **nearly free**.
**Source.** `ports/endojs/core/harden.mjs`; `wasm/bench/README.md`. **Dial.** R Full · D Full · S Core · E Light.

**S6.3 The WASM sandbox + Component Model + WIT.** ✅
1. The **wasm VM** isolates a guest: **deny-by-default**, no ambient host access (no syscalls / FS /
   network / host memory) unless explicitly imported — it **contains even memory-unsafe or hostile
   guest code** (blast radius = the guest's own linear memory).
2. The **Component Model + WIT** add **capability typing** on top: the guest imports **exactly** the
   declared capabilities and **cannot name** any it wasn't granted → "no ambient authority" is a
   **link-time property**, and the host **mints** each scoped handle via an accessor.
3. Measured cost: **~12×** vs in-realm — the Component-Model **boundary tax** (handle
   acquire/borrow/drop + the `ask` round-trip), paid per agent per tick. Because a thin actuator step
   is all boundary, **C ≈ Rust**.
**Source.** doc 04; `wasm/`; `wasm/bench/README.md`. **Dial.** R Full · D Full · S Core · E Light.

**S6.4 Endo.js/SES *inside* wasm — both boundaries stacked.** ✅
1. Endo.js **compiles to a wasm component** that runs `lockdown()`/`harden()` **inside** the sandbox →
   **VM isolation *and* in-realm hardening** at once (belt and suspenders).
2. §F3 **shown in-component (2026-08-30):** `lockdown()` **runs inside StarlingMonkey**, the SES-in-wasm
   component **validates and runs live**, AND the in-wasm **deny-probe PASSED** — all three escapes
   (ambient-authority, frozen-intrinsic, backend-reach) were **DENIED from inside the component**, not
   merely under node/V8 (evidence: `development/G-validation-evidence.md`, verdict
   `serve/deploy/denyprobe/denyprobe-verdict.json`). The deny-side is now independently shown
   in-component — WELL-FORMED evidence, not total-containment proof (T6 / host-as-TCB stay ⛔).
3. Cost: the highest (**~176×**) — a whole hardened JS engine per step inside the VM.
**Source.** doc 05; `Projects/CapabilityArchitecture/development/G-validation-evidence.md`; bench.
**Dial.** R Full · D Full · S Light · E Skip.

**S6.5 The policy / caveat layer.**  ✅ *enforcement logic implemented & tested* / ⚙ *portable token engine design-only*
1. Authority is narrowed by **caveats** — small typed predicates carried as **data** alongside a
   capability (macaroon / Biscuit lineage) — which the **Capability-Manager evaluates on every call**.
   Attenuation is **monotonic**: you only ever *add* caveats (delegation can only narrow), never remove.
2. **Built ✅ (tested in-session):** the caveat **enforcement logic** — `augment/caveat.py`
   (`Caveat = (op, args)`; a `CaveatSet` is an immutable conjunction over a **pinned, finite
   vocabulary** — the decidable fragment; `evaluate()` is **fail-closed / unknown-op-reject**;
   `attenuate()` is monotonic), enforced by `augment/manager.py` (the `CapabilityManager`, see S6.6),
   covered by `tests/test_caveat.py` (10) + `tests/test_augment_edge.py` (8).
3. **Not built ⚙ (design-only):** the **portable Biscuit/Datalog token engine** and the **G2
   termination proof**. Docs 06/07/13 carry an explicit "hard stop before building a policy
   language/engine" guardrail — scoped to *that* engine, **not** to the enforcement logic that ships.
   Editions must present the token engine as a direction, and the enforcement logic as real.
4. **The hard stop is now documented, not just asserted ⚙.** The engine has a formal **design dossier**
   (`docs/specs/policy-engine-dossier.md`) and an **UNSIGNED, operator-confirmed sanction request**
   (`docs/specs/policy-engine-sanction-request.md`) — the guardrail was *honored*, so **no engine code
   was written**; the design is captured, the build gated.
**Source.** `augment/caveat.py`; `augment/manager.py`; `tests/test_caveat.py`;
`tests/test_augment_edge.py`; docs 06, 07, 13; `docs/specs/policy-engine-dossier.md`;
`docs/specs/policy-engine-sanction-request.md`. **Dial.** R Full · D Core · S Light · E Skip.

**S6.6 The model-access seam — confining the LLM.** ✅ *(mediation logic implemented & tested; a real LLM backend is host-pluggable)*
1. The **LLM backend lives host-side**, behind a **host-owned `model` resource**; the guest holds only
   a **mediated `ask(prompt) -> result<string>`** handle and **cannot reach the backend at all**.
2. The model's reply is **data, not authority (C-4):** the agent **actuates** it only through its
   **other** capabilities (move / bid / …). The host **mediates** every `ask` (revocation, budget).
3. This is POLA-for-LLM: an augmented agent is the same base agent whose endowment adds *one*
   adversarial capability, which pulls it into the confined tier.
4. The runnable enforcement site is the **`CapabilityManager`** (`augment/manager.py`, Track-C logic
   tier): the **sole importer** of the model backend (a `ModelBackend` Protocol — pluggable), **complete
   mediation** (every `ask()` routes through `_ask()` — verify-before-trust, caveat check, budget,
   revocation), validated by `tests/test_augment.py` (7). Only augmented agents pay this cost.
**Source.** `wit/baseagent-abm.wit` (interface `model-access`); `augment/manager.py`;
`tests/test_augment.py`; doc 01 §4; doc 03 §4.B.1; `wasm/demo/`.
**Dial.** R Full · D Full · S Core · E Light.

## Part IV — Evidence and synthesis

### S7 — What confinement costs  ✅
**Canonical facts.**
1. Measured this session (this machine; **ratios are structural**, absolute ns vary by host):
   SES lockdown **~1%** over plain; C/Rust wasm **~12×**; SES-in-wasm **~176×**; **C ≈ Rust**.
2. With real compute **in the guest**, native wasm runs **~2.45 ns/iter** vs JS-in-wasm **~136 ns/iter**
   (~56×) — the language *is* measurable once the work leaves the host.
3. **Lesson:** you don't pay for confinement (in-realm SES is ~free); you pay for the **wasm boundary**
   (OS-grade isolation of untrusted/native guest code). The tier trade is now **quantified**.
4. **All numbers come from `wasm/bench/` runs — never from memory.**
**Source.** `wasm/bench/README.md`; `wasm/bench/bench.mjs`; `wasm/bench/bench-compute.mjs`.
**Dial.** R Full · D Full · S Core · E Light.

### S8 — Seeing it run  ✅
**Canonical facts.**
1. The **live viewer** builds a model with the Endo.js port, steps it **under SES `lockdown()`**, draws
   each tick, and records a downloadable `baseagent-trace/v1`.
2. The **model never touches the DOM** (it computes; the trusted host renders) — the confined tier holds
   even in the browser.
3. **Hands-on:** serve the repo root (`python3 -m http.server`) → open `/viz/`.
**Source.** `viz/README.md`; `viz/index.html`. **Dial.** R Full · D Full · S Core · E Skip.

### S9 — How each layer promotes security (synthesis)  ✅/⚙
**Canonical facts.** A single table maps **each layer → the security property it adds → what it defends
against → its honest ceiling**, consolidating S2–S6:
1. **Endowment / no ambient authority** (all tiers) — defends against an agent reaching un-granted
   authority; ceiling: only as strong as the tier enforcing it.
2. **Attenuation** (capability design) — defends against over-broad authority (see the census/market
   examples); ceiling: correctness of the capability's design.
3. **Discipline / compiler** (native) — cheap; ceiling: not a runtime boundary (Python), forgeable
   handles (C) / compile-time only (Rust).
4. **SES in-realm** — real ocap boundary, ~free; ceiling: confines JS you author, not native/hostile
   code; shared realm.
5. **WASM sandbox + WIT** — OS-grade isolation of untrusted/native guests + typed least authority;
   ceiling: ~12× boundary tax.
6. **Policy/caveat layer** — the **caveat enforcement logic** (monotonic attenuation-as-data,
   fail-closed, pinned finite vocabulary) is **implemented & tested** (`augment/`); it defends against
   over-broad and stale *delegated* authority. Ceiling: the **portable Biscuit/Datalog token engine +
   termination proof** remain ⚙ design-only.
7. **model-access mediation** — the `CapabilityManager` (`augment/manager.py`) is the sole importer of
   the backend and completely mediates every `ask` (output is data; caveat/budget/revocation checked);
   confines the LLM. Ceiling: the host policy is the trust root; the strongest *runtime* boundary
   (SES-in-wasm) now has its in-wasm deny-probe shown in-component (PASS, 2026-08-30; S6.4) — WELL-FORMED
   evidence, not total-containment proof; T6 + host-TCB stay ⛔.
**Source.** consolidates S2–S7 sources. **Dial.** R Full · D Core · S Core · E Light.

## Part V — Reference matter

### S10 — Glossary  ✅
**Canonical facts.** Define, consistently across editions: POLA, object-capability (ocap), capability,
endowment, attenuation, ambient authority, authority root, mediation, revocation, augmentation,
plain vs augmented agent, SES, `lockdown`/`harden`, WIT, Component Model, WASI, world, resource,
accessor, caveat, confinement, blast radius, Route-C / Route-W.
**Source.** all prior sections. **Dial.** R Full · D Core · S Full · E Light.

### S11 — Sources & further reading  ✅
**Canonical facts.** Point to the authoritative material: `Projects/CapabilityArchitecture/` docs
01 (agent model), 03 (architecture spec), 04 (wasm metalanguage), 05 (SES-wasm composition),
06/07/13 (policy/caveat), 08 (language ports), 14 (architecture graphs), 15/16 (metaplans),
`development/G-validation-evidence.md`; the code (`baseagent/`, `ports/`, `wit/`); the benchmark
(`wasm/bench/`); the viewer (`viz/`).
**Source.** repo. **Dial.** R Full · D Core · S Light · E Skip.

## Part VI — Putting it in production

> Full investigation: [`production-readiness-report.md`](production-readiness-report.md). Status marks
> here add **🔨 build-required** (not in the repo) and **⛔ architectural residual** (cannot be closed)
> to the usual ✅/⚙.

### S12 — The deployment proposal & why the architecture fits  ✅ *(proposal + fit)*
**Canonical facts.**
1. A stated purpose of the confinement architecture is to **safely run untrusted, LLM-driven agents as
   a server-side service**. The plain/augmented split makes this affordable: **only augmented agents are
   confined**, so the server pays the boundary cost only where it is needed.
2. "Safely running untrusted agents" **is** the object-capability + sandbox problem, and baseAgent is a
   faithful instance of it — explicit adversary + TCB, POLA / no ambient authority, **complete mediation
   as an obligation** (not assumed), deny-by-default egress, and output-is-data.
3. **Verdict:** the proposal is **reasonable**; baseAgent is a **sound foundation**, but the running repo
   is a design + logic-tier *reference* — production is an **engineering build-out**, not a config change.
**Source.** doc 01 §4; doc 03 §2; `production-readiness-report.md`.
**Dial.** R Full · D Full · S Core · E Light.

### S13 — The server threat model  ✅ *(design)*
**Canonical facts.**
1. **Explicit adversary** (doc 03 §2.1): a compromised / jailbroken / prompt-injected LLM agent that
   authors malicious code and tries to read peers or credentials and exfiltrate.
2. **Explicit TCB** (doc 03 §2.2): the host kernel + sandbox primitives, SES `lockdown()` integrity, the
   WASM runtime (`wasmtime`), and **baseAgent's own wiring** — *not* the LLM, the code it writes, or any
   in-process gate.
3. **Defense in depth** (doc 03 §4): Layer A = SES in-realm, Layer B = the WASM sandbox, Layer C = the
   OS/kernel sandbox (**mandatory**, incl. `deny network*` by default), plus the Capability-Manager
   enforcement site.
4. **Threat table** (doc 03 §5): each abusable capability is bound to a fail-closed mechanism — T1
   fs-write escape, T2 confused deputy, T3 ambient authority, T4 lateral sibling read, T5 open egress.
**Source.** doc 03 §2, §4, §5.
**Dial.** R Full · D Full · S Core · E Light.

### S14 — Production readiness: built vs build-out, and the residuals you can't close  ✅/🔨/⛔
**Canonical facts.**
1. **Built ✅ (tested):** the enforcement-site **logic** — `CapabilityManager._ask` (complete mediation:
   revoke → budget → caveats → backend, fail-closed) in `augment/manager.py`; the Route-W WASM
   components are validated by the operator (S6.3/S6.4).
2. **Build-out 🔨 (not in the running repo):** the **unforgeable runtime boundary** wrapping the manager
   at deploy time; **resource quotas** (CPU/memory/wall-clock — only a per-agent *call* budget exists);
   **multi-tenancy**; **persistence** of revocation/budget state (currently in-memory — a restart loses
   it); a **secrets broker**; **audit/telemetry export**; an actual **server process** (today it is an
   in-process library).
3. **Architectural residuals ⛔ (cannot be built away):** **T6** — exfiltration *through* the one
   sanctioned LLM endpoint is **bounded** (DLP / rate / size / injection screening), **never closed**;
   and the **host is the trust root** (mis-wiring is a named failure mode, doc 03 §6.4). A "confined"
   agent means fs-confined + sibling-read-excluded + network-default-denied-to-one-endpoint — **not**
   "cannot exfiltrate."
4. **The residuals are now on a standing register with a mechanical guard.**
   `docs/residuals-register.md` records **R1 (T6)** and **R2 (host-as-TCB)** — each with its bound,
   monitoring, owner, and review cadence — and a CI lint, `scripts/check_no_closed_residual.py`
   (+ `tests/test_no_closed_residual.py`, 7 tests), **fails the build if any prose attaches
   "closed / eliminated / resolved" to T6 or host-TCB.** The discipline "never call these closed" is
   thus enforced, not merely intended. (The lint correctly still permits the honest "T1/T4/T5/DoS *are*
   closed on Linux" claims — it is scoped to the two permanent residuals.)
5. **Honest ceiling of the shipped tier:** the Python manager is **"discipline, not a runtime boundary"**
   until Layers A/B/C wrap it — its own docstring says so, and `test_augment.py` *demonstrates*
   reflection reaching the backend rather than hiding it.
**Source.** `augment/manager.py`, `augment/README.md`; doc 03 §5.1, §6; `docs/residuals-register.md`;
`scripts/check_no_closed_residual.py`; `docs/specs/t6-bounding.spec.md`;
`docs/specs/host-tcb-hardening.spec.md`; `docs/operator-oob-runbook.md`;
`docs/runbooks/os-enforced-confinement-macos.md`.
**Dial.** R Full · D Full · S Core · E Light.

### S15 — A reference deployment architecture & roadmap  🔨 *(build-out plan)*
**Canonical facts.**
1. **Reference deployment:** a request gateway (authN/Z, per-tenant limits) → the **trusted host**
   (CapabilityManager as sole backend importer + a persistent policy store + a secrets broker + an audit
   sink) → **per-tenant WASM instances** (`wasmtime`, with fuel/epoch/memory limits) + an **egress proxy**
   (deny-network default, one LLM endpoint, DLP). The security-model pieces are ✅ present; the boxes to
   build are 🔨.
2. **Roadmap (most safety per unit effort):** (a) host Route-W under `wasmtime` so mediation runs behind
   the **unforgeable boundary** + close the SES-in-wasm deny-probe; (b) wire **resource limits**; (c)
   stand up the **egress plane**; (d) **persist** governance state + export audit; (e) **multi-tenancy**;
   (f) optional **portable policy engine** (Biscuit/Datalog + G2 termination proof, ⚙).
3. **App-tier reference now built (`serve/`, `AppTierHost`; tested):** items (b)–(e) have a Python
   reference — durable persistence (closes the "restart forgets revocations" residual), egress
   DLP/rate/size, budgets + backend-timeout, multi-tenant structuring, an audit ledger. It is **app-tier
   discipline + durability, bypassable in-process** (its tests demonstrate the bypass on purpose) and
   does **not** move any item to "done": (b)–(e) stay **🔨 for production** until (a) the runtime boundary
   wraps them; (f) stays ⚙; T6 + host-TCB stay ⛔.
4. **Runtime-boundary tier — authority-confinement *demonstrated* (item 1, partially):** on the real C
   component the conformance harness proves the backend is **unreachable from the guest's imports** and
   mediation **fails closed** (`wasm/boundary-evidence.md`) — closing the reflection bypass `serve/`
   cannot. Read precisely: `jco`→`node` is a **conformance gate, not the runtime boundary** (the guest's
   isolation is the wasm sandbox's — V8 in-session, **wasmtime in production** — which the harness
   *trusts*, not tests); it **confines authority, not resources** (no CPU/memory/time bound); and
   "no egress but model-access" holds for the **C component only** (Rust imports `wasi:filesystem`,
   Endo.js imports `wasi:http/outgoing-handler`, both closed in-session only by host inert WASI stubs).
5. **Item 1's enforcing runtime is now DEMONSTRATED** (`serve/deploy/component-host/`): the real C
   component runs under **wasmtime 48** with model-access **mediated** (revoke → backend not reached),
   the backend a host closure with no guest path, under fuel + memory limits — the real runtime, not the
   node behaviour gate. **Item 2 (resource limits / DoS)** likewise enforced by wasmtime (fuel kills a
   runaway, `StoreLimits` contains a memory-bomb). And **Layer C (OS sandbox) is 4/4 on a real Linux VM**
   (netns egress-deny, `bwrap` fs confinement, cgroup mem-cap OOM-kill, `NoNewPrivs`). And the
   **end-to-end composition is ✅ demonstrated on Linux** (`serve/deploy/linux-e2e/`): the wasmtime
   component-host runs *inside* the Layer-C gates (netns + cgroup) on the real kernel — runtime boundary
   and OS sandbox composed. Remaining is the **operational plane** (egress proxy, secrets, gateway,
   telemetry, orchestration) — deployment engineering, not capability; T6 and host-TCB stay ⛔.
6. **The operational plane now has an in-session blueprint 🔨 (reference, not a deployment).** An A1–A7
   index (`serve/deploy/operational-plane.md`) separates what exists in-session from what stays
   operator-OOB; the egress control point has a tested **reference**, `serve/deploy/egress_reference.py`
   (`EgressGuard`: allowlist one endpoint + DLP + rate + size, 5 gates) — explicitly **reference logic,
   not a network boundary** (it bounds T6 only once the OS layer forces sole egress through it); and the
   two residuals have handoff **specs** (`docs/specs/t6-bounding.spec.md`,
   `docs/specs/host-tcb-hardening.spec.md`). The enforcing proxy/secrets/gateway/telemetry themselves
   stay 🔨 operator-OOB — **no production is stood up in-session.** The handbook-scoped suite is
   **71 `pytest` passing** (46 modeling core + 25 app-tier/production reference: 13 `serve/` + 5 egress
   + 7 never-closed guard); a bare `pytest tests/` now collects the whole repo (~600+ tests across all
   tiers), of which these 71 are the handbook subset.
**Source.** `production-readiness-report.md` §5–6.2; `serve/`; `serve/deploy/operational-plane.md`;
`serve/deploy/egress_reference.py`; `docs/specs/`; `wasm/boundary-evidence.md`; doc 16; doc 03 §4.C.
**Dial.** R Full · D Full · S Light · E Skip.

---

## Section index (the ID set `check-skeleton.py` enforces)

`S1, S2, S3, S4, S5, S6.0, S6.1, S6.2, S6.3, S6.4, S6.5, S6.6, S7, S8, S9, S10, S11, S12, S13, S14, S15`
