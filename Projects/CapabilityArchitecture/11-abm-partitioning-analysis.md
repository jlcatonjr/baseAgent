# 11 — ABM Partitioning: where to draw the confined-WASM (Layer B) ↔ fast-native (Layer C) line

**A DECISION FRAMEWORK for a many-agent ABM (LLM + Goose agents): given a modeled agent X,
does it run as a confined WASM component (Layer B) or as fast native code behind an OS sandbox
(Layer C)? This is the open partitioning question flagged repeatedly across the architecture
docs (`04` §2.5.5 / §6.1.4, `03` §4.B, `05` §F6, `07` §G5, `08` §6). It is an ANALYSIS that
reasons from the cited cost drivers to a heuristic; it is NOT an empirical study — no benchmark
was run, and none can be run in-session.**

- **Project:** baseAgent — a POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `11-abm-partitioning-analysis.md`
- **Consolidates the partitioning thread from:** `04` §2.5.3/§2.5.5/§5.2/§6.1.4, `05` §F1/§F6,
  `07` §7/§8 (G5), `08` §3/§6 (two-tier deployment)
- **Names the discriminator (`01`):** the confined↔fast line drawn here *is* the augmentation
  boundary — plain agents (no LLM) → native/fast tier; LLM/harness-augmented agents → confined tier.
  Gate 0's trust question is precisely "does this agent hold the adversarial LLM/harness capability."
- **Date:** 2026-08-27
- **Status:** ANALYSIS / DESIGN — not an implementation, **not** a benchmark. The quantitative
  crossover points are explicitly left OPEN and marked **[AWAITS-EMPIRICAL]**.

---

> ## ⚠ SCOPE & HONESTY BANNER — read before citing
>
> **This document draws NO benchmark figures.** Every cost driver below is characterized by its
> *scaling shape* (what it grows with) and its *source*, never by a measured constant. Where a
> decision turns on a number that only measurement can supply — the copy-cost-per-byte, the
> caveat-eval-per-call latency, the crossover agent count — the number is marked
> **[AWAITS-EMPIRICAL]** and attributed to the relevant decision gate (`07` §8 G5; `04` §6.1.4).
> Reasoning about *which term dominates in which regime* is analysis grounded in the cited drivers;
> asserting *where the line actually falls in wall-clock terms* would be fabrication and is refused.
>
> **Missing coordination inputs (disclosed).** The task named three inputs that are **absent from
> disk**: `scratchpad/metaplan-coordination/NEXT-STEPS-CONSTRAINTS.md`, the older `CONSTRAINTS.md`
> the docs cite, and `status-J.md` (Agent J's Julia native-perf profile). This analysis therefore
> substitutes the **on-disk** Julia performance characterization (`08` §4.5: JIT-compiled,
> near-native numeric perf, GC — *not* bare-metal; Route-C-only, no Layer-B path today) for the
> absent J profile, and treats it as provisional. The present coordination files that DO exist
> (`status-caveat-prototype.md`, `status-third-axis-A.md`) are incorporated.
>
> **Guardrail.** No language, engine, port, or reference implementation is authored (project HARD
> STOP). No `.bib` edited (sources listed in §9). No build, no commit.

---

## 0. The decision, stated precisely

The "confined ↔ fast" line is the choice, **per modeled-agent component**, between two placements
already defined by the `03` spec and expanded in `08` §3:

- **Layer B — confined WASM (Route W).** Compile the agent to a WebAssembly *component*: its own
  linear memory (shared-nothing), WIT `resource` handles unforgeable *by construction*, least
  authority fixed by its `world`'s import closure (`04` §2.3). Confinement is portable and identical
  on every host that runs the engine (`04` §5.2). **Costs:** values crossing the component boundary
  are *copied* through the Canonical ABI (`04` §2.5.5); a JS/managed agent additionally embeds a
  ~8 MB engine (`05` §F1) and runs without native JIT speed (`05` §F6).
- **Layer C — fast native (Route C).** Compile the agent natively; bind to the spine through the
  C/Canonical ABI; confine *outside-in* with a per-platform OS sandbox (Seatbelt / Landlock /
  seccomp) (`08` §3, §4). **Benefits:** native/JIT speed, no per-crossing copy inside a shared
  address space. **Costs:** the sandbox is per-platform and eroding (`04` §5.2); the host process
  carries ambient OS authority (`04` §2.5.3); Route-C handles are **not runtime-unforgeable** — a
  native consumer can rebuild the index, so unforgeability rests on OS mediation + the
  Capability-Manager being the sole path (`08` §5).

Both placements *can* confine untrusted code; they differ in **cost, portability, and the strength
and basis of the unforgeability guarantee**. The framework below decides between them.

---

## 1. The five cost drivers (scaling shapes, not numbers)

Each driver is stated as *what it grows with*, with its source and the layer it charges.

### D1 — Cross-component Canonical-ABI COPY cost `[charges Layer B boundary crossings]`
Shared-nothing isolation means every value crossing a component boundary is **copied** by the
Canonical ABI — components cannot share memory (`04` §2.3, §2.5.5; `WasmCanonicalABI`,
`WasmComponentModelWhy`, VERIFIED). Scaling shape:

```
copy_cost  ∝  (payload bytes per crossing)  ×  (crossings per tick)  ×  (agents on Route W)
```

The copy is paid **only at component boundaries**. Two agents in the *same* address space (native
Route C, or pooled inside one component) exchange data without this copy. Consequence: copy cost is
driven by **boundary-crossing frequency × payload size**, not by agent count alone — a coarse-grained
agent that crosses rarely with small payloads is cheap on Route W even if it is compute-heavy inside.

### D2 — Per-agent engine embedding (~8 MB, JS/managed only) `[charges Layer B, managed engines]`
ComponentizeJS "embeds the JS runtime engine into the component itself" — StarlingMonkey, ~8 MB
(`05` §F1; `ComponentizeJS`, `StarlingMonkey`, VERIFIED). This is a **fixed memory cost per JS
component instance**, plus JIT-less execution overhead (`05` §F6). Scaling shape:

```
embedding_cost  ∝  (engine footprint)  ×  (number of distinct JS component instances)
```

Critical distinction the docs make explicit (`05` §F6): the ~8 MB is **per JS component**, so
"do not put every ABM agent in its own JS component." A native/Rust/C wasm component carries **no**
embedded engine — this driver is specific to the *managed-language* anchors (JS/Endo, and by the
same mechanism Python via componentize-py, `08` §4.4/§4.6). It does **not** charge Rust/C Route-W
components, and does **not** charge Route C at all.

### D3 — Per-capability-call caveat evaluation `[charges every MEDIATED call, either layer]`
If the caveat-policy layer (`07`) is adopted, the Capability-Manager **re-verifies the token's
signature chain and rebuilds the authorizer on every call** (`07` §7 "per-call cost"; §8 G5). Even
without caveats, the Capability-Manager mediates each call. Scaling shape:

```
caveat_cost  ∝  (sig-chain verify + authorizer rebuild per call)  ×  (capability calls per tick)
             where calls per tick  =  agents  ×  calls_per_agent_per_tick
```

**Orthogonality note (load-bearing).** This cost is charged at the *mediation site* (the
Capability-Manager), **not** by the agent's execution layer. Pushing an agent from Layer B to Layer C
to make it *run* faster does **not** reduce its caveat cost — every capability call it makes is still
verified. D3 is therefore reduced only by (a) reducing call frequency (coarser capabilities /
batching), or (b) a cheaper evaluator — never by the confined↔fast choice itself. It is included
here because it sets the *floor* on per-call cost that the partitioning decision cannot lower, and
because at high `agents × calls_per_agent` it can become the dominant term regardless of placement
(`07` §8 G5 ties this explicitly to "the partitioning question, `04` §2.5.5").

### D4 — Agent count / call-frequency scaling `[the multipliers on D1–D3]`
D1–D3 each carry an agent-count and/or call-frequency multiplier. A "many-agent ABM" is precisely the
regime where these multipliers dominate: `N` agents × `f` calls/tick × `T` ticks. The partitioning
decision is really a decision about **which per-agent and per-call constants get multiplied by these
large factors** — minimize the constant that rides the largest multiplier for *your* model's shape.

### D5 — Trust `[a hard GATE, not a cost to trade]`
Untrusted, agent-authored code **MUST be confined** — this is a POLA S4 requirement (`04` §2.4,
§2.5), not a performance term to be optimized against. Trust does not enter the cost sum; it **gates**
which placements are admissible at all *before* cost is considered (§3, Gate 0). An LLM that authors
code (a Goose agent writing and running tool code) is the paradigm untrusted case: its authored code
must land in a confinement boundary (Layer B by construction, or Layer C **with** a verified OS
sandbox — never Route C unconfined; `08` §3, §7).

---

## 2. The qualitative cost model (which term dominates when)

Total steady-state cost for the modeled population, per tick:

```
Cost_per_tick  ≈   Σ_agents [ embedding_cost(agent) ]            (D2 — memory-resident, per JS instance)
               +   Σ_crossings [ copy_cost(payload) ]            (D1 — per Route-W boundary crossing)
               +   Σ_calls [ caveat_eval_cost ]                  (D3 — per mediated capability call)
               +   Σ_agents [ native_vs_managed_exec_delta ]     (Layer-B managed/JIT-less penalty, 05 §F6)
```

Three regimes fall out, and they map cleanly onto the ABM's two dominant agent archetypes:

- **Regime L — LLM/network-bound agents (the LLM+Goose case).** The agent's per-tick cost is
  dominated by an *external, high-latency* capability call — an LLM inference round-trip, a network
  I/O. Against that latency, the Layer-B managed-execution penalty (`05` §F6) and even the
  per-crossing copy of a prompt/response payload are **in the noise**. Here confinement is *nearly
  free relative to the work*, so the argument for Layer B (portable, unforgeable-by-construction
  confinement of an untrusted authored agent) is strong. The binding constraints in this regime are
  **D2 (8 MB × N memory)** and **D1 (payload copy of large prompts/responses)** — memory and payload
  size, not CPU.

- **Regime C — compute-bound native kernels (tight ABM interaction loops, numeric updates).** The
  agent's per-tick cost is dominated by *local computation* with frequent, small boundary crossings
  (agent-to-agent interactions each tick). Here the Layer-B managed penalty **and** the per-crossing
  copy (D1) are multiplied by a large crossing count and dominate. Native (Layer C / Route C) is
  strongly favored for speed — *provided the code is trusted* (Gate 0). This is the natural home for
  a trusted numeric hot loop (Julia JIT / Rust / C — `08` §4.1/§4.5; the on-disk substitute for the
  absent status-J profile).

- **Regime M — mediation-bound (very many agents × many calls).** When `N × f` is large enough,
  **D3 (caveat eval)** dominates both others and is *insensitive to the confined↔fast choice* (§1,
  D3). In this regime the lever is not partitioning but **call-frequency reduction** (coarser
  capabilities, batching) and evaluator cost — the partitioning decision cannot rescue it. This is
  the regime `07` §8 G5 flags as unmeasured and gate-blocking.

The **crossover** between L and C — the payload size, crossing frequency, and agent count at which
Route-W copy + managed overhead stops being noise and starts dominating — is exactly the number this
analysis **cannot** supply. **[AWAITS-EMPIRICAL — `04` §6.1.4; `07` §8 G5.]**

---

## 3. The decision framework

Apply the gates in order. Gate 0 is mandatory and non-overridable; the rest are cost-driven.

### Gate 0 — Trust (mandatory, precedes all cost reasoning)

> **Framing (`01`): Gate 0 *is* the augmentation test.** The partitioning discriminator is not a
> property of the workload but of the agent's **endowment** — plain agents (a base OOP object with a
> `step()` and grant-only references, **no LLM**) are trusted native code and belong to the fast tier;
> agents endowed with the adversarial **LLM/harness capability** are the untrusted case and belong to
> the confined tier. So "is this agent's code untrusted?" below reduces to **"does this agent hold the
> LLM/harness capability?"** — augmentation is the untrust. Consequence for a many-agent ABM: a model
> of a **million plain agents + a few augmented ones** pays the confinement cost (D1/D2 and the Layer-B
> penalty) **only for the few**; the plain bulk runs native, mediated by nothing heavier than ordinary
> POLA references. (This is the same tier boundary `01` §5 and `08` §6 draw; §4's archetype table
> applies it per population.)

- **Is the agent's code untrusted / agent-authored (LLM- or Goose-authored tool code)?**
  - **Yes →** it MUST be confined. **Default to Layer B** (Route W): unforgeable handles and
    shared-nothing isolation hold *by construction*, portably (`04` §2.3, §5.2). Layer C is
    admissible for untrusted code **only** wrapped in a verified OS sandbox, and even then its
    handle unforgeability is weaker (rests on OS + sole-path, `08` §5) — so Layer B is preferred for
    untrusted code unless a hard performance requirement (Gate 2) forces native, in which case the
    OS sandbox is **mandatory, not optional** (`08` §7).
  - **No (trusted framework/operator code, TCB) →** proceed to cost gates; native is on the table.

### Gate 1 — Workload shape (which regime, §2)
- **LLM/network-bound (Regime L)?** → Layer B is cheap relative to the work; place **in-wasm**.
  Optimize D2/D1 next (Gate 3).
- **Compute-bound with frequent small crossings (Regime C)?** → managed + copy overhead dominates;
  prefer **native (Layer C)** *if Gate 0 allowed it*. If Gate 0 forced confinement on untrusted
  compute-bound code, accept the Layer-B penalty or redesign to coarsen crossings (Gate 3).

### Gate 2 — Hard performance requirement
- Does the component have a bare-metal / near-native latency or throughput requirement it cannot meet
  under the managed/JIT-less Layer-B penalty (`05` §F6)? → **native (Layer C)**, and if the code is
  untrusted, the OS sandbox becomes mandatory. Numeric hot loops live here (`08` §4.1/§4.5/§6).

### Gate 3 — Granularity (only after B vs C is chosen for in-wasm agents)
If agents are going in-wasm and are **JS/managed** (paying D2's 8 MB each), choose isolation grain:
- **Agent-per-component (shared-nothing, strong):** each untrusted agent its own component →
  strongest per-agent boundary, but **8 MB × N** memory. Use when agents *mutually distrust* and must
  not share fate.
- **Cohort-pooled (amortized):** many equally-trusted agents share ONE JS component instance, isolated
  *within* it by SES membranes / `harden()` (Layer A, `05` §2/§F5-inner; `08` §4.6) → the 8 MB is
  amortized across the cohort, but intra-component isolation drops from shared-nothing (construction)
  to **cooperative membrane isolation in one heap** (`04` §4 — SES compartments share a realm/heap).
  Use for a cohort at a *common* trust level where per-agent shared-nothing is not required.
- Rust/C in-wasm agents do **not** pay D2, so agent-per-component is the cheap default for them.

### Gate 4 — Place the TCB natively (a fixed conclusion, not per-agent)
The Capability-Manager / caveat evaluator is **trusted TCB** and is **hot** (it runs on every call,
D3). It is not untrusted authored code, so Gate 0 does not force it into Layer B; it *should* be
**native (Layer C, Rust)** for speed — this is exactly where the prototypes put it
(`status-caveat-prototype.md`: biscuit-auth evaluator in native Rust; `08` §4.1 "the TCB evaluator in
Rust"). Partitioning conclusion: **untrusted agents → a confinement boundary — Layer B where the
agent's language has a Route-W option, else Route C + Layer C (the only confinement available, e.g.
Julia, which has no Layer B per `09`/`08` §4.5); the manager/evaluator that guards them → native,
trusted.** Its native placement does **not** reduce D3 for the agents (D3 is per-call
regardless), but it makes the per-call constant as small as the evaluator language allows.

### The heuristic (the one-line rule)

> **Put agent X in confined WASM (Layer B) iff** its code is untrusted/agent-authored **(Gate 0,
> mandatory)** **OR** its per-tick cost is dominated by an external high-latency capability call so
> that confinement overhead is in the noise (Regime L) **AND** it does *not* carry a hard near-native
> compute requirement (Gate 2) that the managed/JIT-less penalty would break.
>
> **Keep agent X native (Layer C) iff** its code is trusted **(Gate 0 clears it)** **AND** it is
> compute-bound with frequent small boundary crossings or has a hard near-native requirement
> (Regime C / Gate 2) — i.e. a trusted numeric hot loop — **with an OS sandbox mandatory if any
> untrusted code was forced native.**
>
> **When JS/managed agents go in-wasm, choose grain by trust homogeneity (Gate 3):** own component
> for mutually-distrusting agents (strong, 8 MB each); pooled component for an equal-trust cohort
> (amortized 8 MB, weaker Layer-A intra-heap isolation).
>
> **Always place the Capability-Manager / evaluator native and trusted (Gate 4).**

---

## 4. Applying the framework to the ABM's agent archetypes

| Agent archetype | Trust (Gate 0) | Regime (Gate 1) | Placement | Dominant driver to manage |
|---|---|---|---|---|
| **LLM+Goose agent** (authors + runs tool code) | **Untrusted** → confine | L (LLM round-trip dominates) | **Layer B** (Route W); pool a cohort if equal-trust to amortize D2 | D2 (8 MB × N), D1 (prompt/response copy) |
| **Trusted numeric hot loop** (ABM interaction kernel) | Trusted | C (compute-bound, frequent crossings) | **Layer C** native (Rust/Julia/C — `08` §4.1/§4.5) | native perf; D1 avoided by same-address-space |
| **Orchestration / glue / analysis** (Python) | Trusted | mixed / not hot | Either; Layer C native if it drives many calls, else Route W (`08` §4.4) | D3 if it fans out many capability calls |
| **Mutually-distrusting untrusted cohort** | Untrusted, heterogeneous | L or C | **Layer B, agent-per-component** (accept 8 MB × N) | D2 memory ceiling |
| **Capability-Manager / caveat evaluator** | Trusted **TCB** | hot (per-call) | **Layer C native (Rust)** — Gate 4 | D3 per-call constant |

Reading: the ABM's *many* agents are the untrusted LLM+Goose population (Regime L) → **Layer B is the
default for the bulk of the model**, with the 8 MB memory ceiling (D2) as the first constraint that
bites, mitigated by cohort-pooling (Gate 3). The *few* trusted hot loops and the manager sit
**native** (Layer C). This matches the `08` §6 "two-tier deployment" summary and makes its per-component
partition rule operational.

---

## 5. What flips the decision — the empirical crossover points (OPEN)

The framework's *structure* is decidable from the drivers; its *thresholds* are not. Each of the
following is a number only measurement can supply, and each is flagged so no reader mistakes the
analysis for a benchmark:

1. **D1 copy crossover [AWAITS-EMPIRICAL].** At what payload size × crossing frequency does the
   Canonical-ABI copy stop being noise (Regime L) and start dominating (Regime C)? Determines how
   coarse a Route-W agent's boundary must be. (`04` §6.1.4.)
2. **D2 memory ceiling [AWAITS-EMPIRICAL].** How many 8-MB JS components fit the deployment envelope
   before agent-per-component forces cohort-pooling? Sets the Gate-3 switch point. (`05` §F6.)
3. **D3 caveat-eval cost [AWAITS-EMPIRICAL].** Signature-chain verify + authorizer rebuild per call —
   the unmeasured cost that decides whether Regime M dominates. This is **`07` §8 gate G5** verbatim
   ("per-call cost … measured and acceptable at the model's agent/call scale (the partitioning
   question, `04` §2.5.5)"). Until measured, the model's maximum sustainable `agents × calls/tick`
   is unknown.
4. **Managed/JIT-less penalty [AWAITS-EMPIRICAL].** The Layer-B execution slowdown vs native for a
   representative agent body (`05` §F6) — sets how much compute an in-wasm agent can carry before
   Gate 2 forces it native.
5. **Julia native-wasm path [OPEN, not merely unmeasured].** Julia has **no** verified Route-W today
   (`08` §4.5) — so a Julia agent has no Layer-B option at all and is Route-C-only; if untrusted Julia
   code ever needed confinement it would need Route C + Layer C. (This is the on-disk stand-in for the
   absent status-J profile; treat as provisional until Agent J's profile lands.)

These five are the empirical program that would turn this framework's *shape* into *thresholds*. They
belong to the `07` §8 decision gate (G5 especially) and the `04` §6.1.4 open question. Running them is
**operator-OOB** (out-of-band, unconfined scratch env) — nothing runs here.

---

## 6. Honest ceilings

- **This is an analysis, not a benchmark.** The heuristic is sound in *structure* (it minimizes the
  cost constant riding the largest multiplier, subject to the trust gate); its *thresholds* are
  unmeasured and marked **[AWAITS-EMPIRICAL]**. No wall-clock, byte, or agent-count figure is
  asserted.
- **Trust is a gate, not a knob.** No performance argument admits untrusted code onto unconfined
  Route C (`08` §7). The framework refuses that trade by construction.
- **D3 is orthogonal to the partition and can dominate.** The confined↔fast choice does not reduce
  per-call caveat cost; at high `agents × calls` the mediation term dominates regardless of placement,
  and the lever is call-frequency reduction, not partitioning (`07` §8 G5).
- **Complete mediation still required.** All of this assumes the Capability-Manager is the *sole* path
  to each underlying capability; a mis-wire yields "looks confined, enforces nothing" (`05` §3; `08`
  §7) — a false-assurance residual independent of where the line is drawn.
- **Pooling weakens isolation.** Gate 3's cohort-pooling amortizes the 8 MB by dropping from
  shared-nothing to intra-heap SES membranes (Layer A) — acceptable only within a common trust level
  (`04` §4; `05` §2).
- **Missing inputs.** `NEXT-STEPS-CONSTRAINTS.md`, `CONSTRAINTS.md`, and `status-J.md` were absent;
  the Julia perf characterization is the on-disk substitute (`08` §4.5) and is provisional.
- **Bounds authority, not intent (T6).** Unchanged and unclosed by any partition choice: a
  legitimately-held capability can still exfiltrate through its sanctioned channel (`03` §5.1).
- **Design/analysis only** — no port, engine, evaluator, or benchmark is built (guardrail HARD STOP).

---

## 7. Relationship to the other docs

This document **operationalizes** the partitioning question the others repeatedly flag but leave
open: `04` §2.5.5 (copy cost) and §6.1.4 (the ABM-partitioning open question, named a "quantitative
study, not a design decision"); `04` §5.2 (the deployment-level split: untrusted authored code →
WASM/Layer B; native harness → OS/Layer C); `05` §F6 (the ~8 MB "do not put every agent in its own
JS component" caution); `07` §8 G5 (per-call cost as a gate on the partition); `08` §6 (two-tier
deployment, per-component). It adds no new mechanism and no new grounding claim — it composes the
existing, already-graded findings into a decision procedure and marks precisely where empirical
numbers must enter.

---

## 8. Next steps (all operator-OOB / OPEN)

- **Run the five §5 measurements** in an unconfined scratch env (operator-OOB): D1 copy vs payload/
  frequency, D2 memory footprint per JS component at scale, D3 caveat-eval latency per call (the
  `07` §8 G5 gate), the Layer-B managed penalty, and the Julia native-wasm feasibility (`08` §4.5,
  §8). Capture to `tmp/prototypes/`. These convert this framework's *shape* into *thresholds*.
- **Feed G5.** The D3 measurement is the missing evidence for `07`'s decision gate G5; this framework
  is what consumes its result.
- **Reconcile with Agent J's profile** when `status-J.md` lands — replace the provisional `08` §4.5
  Julia characterization used here.
- **Fold a pointer** into `04` §6.1.4 / `03` §4.B marking this doc as the partitioning framework
  (design task; no build).

## 9. Sources

Internal design docs (this project): `03-architecture-spec.md` (§4.B confinement layers, §5.1 T6),
`04-wasm-metalanguage-investigation.md` (§2.3 shared-nothing/copy, §2.5.3 ambient host, §2.5.5 copy
cost, §5.2 portable-primary split, §6.1.4 open partitioning question), `05-ses-wasm-composition-
investigation.md` (§F1 ~8 MB engine embedding, §F6 cost, §2/§3 pooling & mediation), `07-caveat-
policy-layer-spec.md` (§7 per-call cost, §8 G5 gate), `08-language-port-architecture.md` (§3 two
routes, §4.1/§4.4/§4.5/§4.6 per-language, §5 forge/handle reading, §6 two-tier deployment, §7
ceilings). Coordination: `scratchpad/metaplan-coordination/status-caveat-prototype.md` (native-Rust
evaluator placement), `status-third-axis-A.md` (enforcement-site prototypes).

External keys (already grounded in `references/bibliography.bib`; **no `.bib` edited by this
analysis**): `WasmCanonicalABI`, `WasmComponentModelWhy`, `WasmComponentModelWIT`,
`WasmComponentLanguageSupport`, `ComponentizeJS`, `StarlingMonkey`, `Ses`, `Biscuit` (all VERIFIED
2026-08-27 per docs `04`/`05`/`07`/`08`).

**Absent inputs (disclosed, not fabricated):** `NEXT-STEPS-CONSTRAINTS.md`, `CONSTRAINTS.md`,
`status-J.md` — not on disk at authoring time; the Julia perf characterization is the on-disk
substitute (`08` §4.5), provisional.

---

*End of partitioning analysis. A decision framework and heuristic for the confined-WASM ↔ fast-native
line in a many-agent ABM, reasoned from the cited cost drivers. It draws no benchmark figures — every
threshold is marked [AWAITS-EMPIRICAL] and attributed to a decision gate. Authors no language, engine,
port, or reference implementation (guardrail HARD STOP); edits no bibliography; runs and builds
nothing.*
</content>
</invoke>
