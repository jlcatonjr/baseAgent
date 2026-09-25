# SKELETON — the baseAgent WASM Architecture map (single source of structure + facts)

> This is the **core outline** for the WASM-architecture handbook: the shared spine every edition
> (R/D/S/E) projects. It fixes two things the editions may **not** diverge on — the **section
> structure** (stable `W…` IDs) and the **canonical facts** each section asserts. How deep and in what
> voice each edition renders a section is set by `audience-profiles.md`; *what is true* is set here.
>
> **Editing rule (enforced by `_meta/check-skeleton.py`):** change the skeleton **first**, then project
> the change into every edition. Never add a fact, drop a section, or reorder the spine in a book alone.

## How to read this map

- **ID** — stable (`W3`, `W10`). An edition file marks each section it renders with the ID (heading
  anchor `{#W10}` or `<!-- skeleton:W10 -->`), so the map and the books cross-check.
- **Canonical facts** — the invariant claims. Every edition that includes the section states these
  (adapted in depth/voice), and states nothing here that contradicts them.
- **Authority** — this handbook is the **authority for WASM-specific facts** (operator decision D2). A
  section marked **[inherits …]** does not re-assert a general-framework fact; it **cross-links** the
  companion handbook `../baseAgentForBeginners/` (ABM, the base agent, endowment, the three models) and
  states only the WASM-specific delta. This prevents fact-drift between the two single sources.
- **Source** — the repo file/doc the facts rest on (also collected in `SOURCES.md`). No fact ships
  without one. **No benchmark number is quoted from memory — figures come from `wasm/bench/` runs.**
- **Status marker** — ✅ *implemented & validated (in-session or by the operator, as noted)* · ⚙
  *design/proposal, not implemented* · 🔨 *build-required for production* · ⛔ *architectural residual,
  cannot be closed*. Editions must preserve these markers; overclaiming a ⚙/⛔ item as ✅ is a fact error.
- **Dial** — per-edition depth `R/D/S/E` (Full/Core/Light/Skip; see `audience-profiles.md`).

## Directed-graph inventory (mermaid; rendered in editions per their dial)

The editions elaborate the architecture with six recurring directed graphs (operator decision D3):
**G1** WASM layering (core ⊂ +WASI ⊂ +Component-Model/WIT); **G2** the `augmented-agent` world —
guest imports → host accessors → mediated backend (the POLA data-flow); **G3** where WASM sits among
baseAgent components (`baseagent/`, `ports/`, `augment/`, `serve/`, `viz/`); **G4** the two-level
validation pipeline (source → core/component → `wasm-tools`/`jco`/`node`/`wasmtime` gates); **G5** the
security-tier stack (discipline → SES-in-realm → wasm+WIT → SES-in-wasm → +Layer-C OS sandbox); **G6**
the trust boundary / TCB graph (adversary, guest, host, backend, egress, residuals T6 + host-TCB).

---

## Part I — Why WASM

### W1 — The problem WASM solves for baseAgent  ✅
**Canonical facts.**
1. baseAgent's stated hard problem is to **safely run untrusted, possibly LLM-driven agents** as a
   server-side service. That is exactly the **object-capability + sandbox** problem: an explicit
   adversary, an explicit TCB, POLA / no ambient authority, complete mediation, deny-by-default egress.
2. WASM is adopted as the **portable confinement substrate** for that problem: a **deny-by-default**
   virtual machine with **no ambient host access** (no syscalls / filesystem / network / host memory)
   unless an authority is **explicitly imported** — so it contains even **memory-unsafe or hostile**
   guest code (blast radius = the guest's own linear memory).
3. WASM is chosen as the **portable primary** over OS-specific sandboxes (seccomp/Landlock, Seatbelt,
   job objects) because one artifact + one contract runs identically across hosts; OS sandboxing
   (Layer C) then **backstops** it rather than being the primary boundary. **Scope this honestly
   (adversarial-audit refinement):** what is portable is the **artifact and the capability contract**,
   **not** the isolation *guarantee* (only as portable as the specific `wasmtime`/Cranelift build on each
   host — per-host codegen — and in-session the sandbox is *V8 core-wasm*, in prod *wasmtime*: two
   different sandboxes) and **not** the deployable secure *system* (Layer C is **mandatory-in-prod and
   Linux-specific**, demonstrated only on the Linux VM, W12). Portable artifact ≠ portable guarantee.
4. **[inherits](../baseAgentForBeginners/)** the base-agent / endowment / plain-vs-augmented split
   (beginners S1–S3): only **augmented** agents (those holding the adversarial `model-access`
   capability) are pulled into the confined WASM tier; plain agents stay cheap native objects. WASM
   pays its cost **only where the LLM makes it necessary** — with two honest caveats
   (adversarial-audit refinement): the confinement trigger is **holding `model-access`**, which equals
   "only the adversarial agents" **only if** adversariality is fully captured by that capability
   (a plain agent can still be adversarial for other reasons) **and** classification is correct at
   authorship; and the economics assume augmented agents are the **rare** case.
**Source.** doc 03 §2 (adversary/TCB); doc 04 §1, §5.2; `.claude/CLAUDE.md`.
**Dial.** R Full · D Core · S Full · E Light.

### W2 — What WASM is, and is not, for us (metalanguage vs facilitator)  ✅
**Canonical facts.**
1. Four distinct layers are kept separate: **core WASM** (a typed stack VM over linear memory; no I/O),
   **WASI** (a standard set of *host-import* interfaces for system access), the **Component Model** (typed
   components composed across a shared-nothing boundary via the **Canonical ABI**), and **WIT** (the IDL
   that declares a component's imports/exports as typed interfaces, resources, and *worlds*).
2. The **"WASM is baseAgent's metalanguage" strong claim is rejected as stated** (doc 04 §3.1): core
   WASM is a *compilation target / behavioural substrate*, not a language in which the ocap model is
   *expressed*. It does not natively carry `own`/`borrow`, resources, or interface types.
3. **Two surviving, accepted claims** (doc 04 §3.2–3.4): (a) **WIT is an *interface* metalanguage** — it
   *does* express the capability spine (resources = unforgeable handles, `own`/`borrow` = move/lend,
   worlds = the exact authority set); and (b) **WASM is the confinement *facilitator*** — the substrate
   that *enforces* least authority at run time. Interface-expression and behaviour-enforcement are two
   different axes; WASM/WIT wins the second and half of the first.
4. Where WASM falls short of the full ocap model (doc 04 §2.5) is a **design boundary, not a defect**:
   capability *delegation/attenuation policy* (caveats) lives **above** WIT, in the host — the WIT
   surface names authority; the host mints and mediates it.
**Source.** doc 04 §0–3 (esp. §2.1–2.5, §3.1–3.5); `wit/baseagent-abm.wit` header.
**Dial.** R Full · D Core · S Core · E Light.

## Part II — The contract

### W3 — The WIT capability contract  ✅
**Canonical facts.**
1. `wit/baseagent-abm.wit` (`package baseagent:abm@0.1.0`) is the **language-neutral contract** every
   Route-W guest binds. It declares five capability **interfaces** — `locale`, `rng`, `market`,
   `firm`, `model-access` — and three **worlds** (`plain-agent`, `firm-agent`, `augmented-agent`); the
   `firm`/`firm-agent` pair is declared but not built for WASM. The two WASM-relevant worlds are
   `plain-agent` (imports `locale`+`rng`+`market`) and `augmented-agent` (**the same base + one added
   import**, `model-access`). Both export `step: func() -> bool` (returns still-alive).
2. Each capability is a **`resource`** — an **unforgeable, host-owned handle** the guest can name only
   through the interface: `locale.view` (`here`/`census`/`empty-cells`/`resource-at`/`move-to`),
   `rng.stream-handle` (`next`/`int-below`), `market.handle` (`post-bid`/`post-ask`/`best-*`/`my-fill`),
   `model-access.model` (`ask(prompt) -> result<string, ask-error>`).
3. **Accessors are load-bearing (audit B4).** Each interface exposes a `get-*` accessor
   (`get-view`/`get-stream`/`get-handle`/`get-model`); **the host mints THIS agent's scoped handle**
   through it. Without an accessor or constructor, a guest importing the interface has **no way to
   obtain a handle** — the world would not be instantiable. This is the seam where the host, not the
   guest, decides scope.
4. **Attenuation is in the type.** `census` returns `(same, other)` **counts, not neighbour objects**;
   `market` posts orders and sees best quotes, **never the order book** or others' private values. The
   contract hands back the minimum sliver, by construction.
5. **A real toolchain constraint shaped the contract:** `stream` is a **reserved WIT keyword** (WASI 0.3
   async built-in), so the rng resource is named **`stream-handle`** — a parse-error fix that unblocked
   all three guests. **[inherits](../baseAgentForBeginners/)** the capability/endowment concept
   (beginners S3); W3 states its WIT realization.
**Source.** `wit/baseagent-abm.wit` (full); `wasm/README.md` ("What Phase 0 froze"); doc 08 §2.
**Dial.** R Full · D Full · S Core · E Light.

### W4 — How POLA is expressed in the WASM architecture  ✅
**Canonical facts.**
1. **No ambient authority becomes a link-time property — but that is only *half* of POLA
   (adversarial-audit refinement).** A component can import **only** the interfaces named in its world and
   **cannot name** any authority it was not granted; there is no global, no syscall, no host reference to
   reach. This **no-ambient-authority** half is enforced by *what the component is allowed to link to*,
   checked when the world binds — not by discipline. The **least-authority / attenuation** half (the
   *scoped* handle minted per-agent by `get-view`, the "minimum sliver") is a **runtime host-minting**
   property that lives above WIT (W2, W4.2), and it presupposes the runtime honours the link-time check
   (no confused-deputy accessor handing back a broader handle). **POLA is the conjunction:
   link-time-plus-runtime-mediated, not link-time alone.**
2. **The host mints and owns every capability.** Authority flows **down** from the host through the
   accessors (W3.3); the guest never constructs a capability, never holds the world/grid/backend, and
   cannot forge a handle across the shared-nothing boundary.
3. **The `model-access` seam is where POLA meets the LLM.** The augmentation is **one added import**.
   The **backend lives ONLY behind the host-owned `model` resource**; the guest holds a **mediated
   `ask()`** and **cannot reach the backend at all**. The reply is **data, not authority** — the agent
   actuates it only through its *other* capabilities (move/bid/…). This is POLA-for-LLM: the same base
   agent, plus one adversarial capability, pulled into the confined tier.
4. **Degrees of realization must stay distinct** (mirrors beginners S6.0): the **capability/mediation
   logic** is implemented & tested in Python (`augment/`); the **WASM boundary** that makes the
   mediation *unbypassable* is built and validated (W9–W13); the **portable policy-token engine**
   (Biscuit/Datalog) is ⚙ design-only. "The logic exists" ≠ "the strongest boundary is fully proven."
**Source.** doc 04 §2.3–2.5; `wit/baseagent-abm.wit` (`model-access`, accessors); doc 01 §4;
`augment/manager.py`; doc 03 §4.
**Dial.** R Full · D Full · S Full · E Light.

## Part III — How languages interface with the architecture

### W5 — The binding model (how a guest speaks the contract)  ✅
**Canonical facts.**
1. A guest **binds `world augmented-agent`** (or `plain-agent`) from the WIT and, in `step()`, acquires
   each capability via its accessor, then calls the resource methods. The **host mints** the scoped
   handle; the guest never fabricates one.
2. A compiled component does **not** speak a plain-JS import ABI — it speaks the **Canonical ABI**:
   flattened scalar params, **`cabi_realloc`** for allocation, and **linear-memory string lifting**.
   This is why a host that satisfies imports for a hand-written module cannot directly satisfy a
   `wit-bindgen`/`cargo-component` core module (see W7's two levels).
3. **Two componentize-js binding rules the Endo.js guest surfaced (both fixed):** (a) **versioned import
   specifiers** — the import module string must carry the package version, `import { getView } from
   "baseagent:abm/locale@0.1.0"`; unversioned fails with a misleading `No such file or directory`; (b)
   **lazy guest construction** — imported functions may **not** be called during Wizer pre-init, so the
   guest is built on the **first `step()`** (runtime), not at module top level.
**Source.** `wasm/README.md` ("two-level validation model", "How a guest binds");
`Projects/CapabilityArchitecture/development/G-validation-evidence.md` (the two fixes); doc 04 §2.3 (Canonical ABI).
**Dial.** R Full · D Full · S Light · E Skip.

### W6 — The language guests (C, Rust, Endo.js/SES; + Julia/Route-C)  ✅
**Canonical facts.**
1. **All three canonical Route-W augmented-agent components are VALIDATED — C, Rust, and Endo.js/SES**
   (operator toolchain: rustc 1.98, cargo-component 0.21.1, wasm-tools 1.220, wit-bindgen 0.61.1,
   wasi-sdk 24, jco 1.32). Each **world-binds** and passes **live conformance** (`step()→bool`; caps
   called via the Canonical ABI; `ask()` mediated; backend unreachable).
2. **C** — endowment as **opaque handles**; the guest imports **only the four caps, no `wasi:*` at all**
   (a WASI-free guest). This gives the **cleanest import surface** — egress is closed **by the import
   surface itself**. C is the efficiency anchor and the reference for a clean boundary claim.
3. **Rust** — endowment as **owned fields** (`own`=move, `borrow`=`&mut`); POLA checked at compile time.
   The component imports the four caps **plus `wasi:*` from std** (filesystem/io/cli/clocks), closed
   in-session only by host inert stubs / a Layer-C WASI grant (see W11).
4. **Endo.js/SES** — the **managed-ocap / confined** anchor: a JS guest that runs `lockdown()`/`harden()`
   **inside** the component (StarlingMonkey). It binds the world, and additionally imports `wasi:*`
   **including `wasi:http/outgoing-handler` (network)** — present, closed only by host WASI policy (W11).
   It is validated **both** under Node/browser SES **and** as a wasm component (W10, W13).
5. **Julia / Route-C** — Julia is the numeric-hot-loop port (discipline + trust), **Route-C only, no
   native wasm component**. Route-C (native + OS sandbox) is now **unblocked as a future option** —
   *earned* by the Rust + C Route-W baselines per operator directive, not before.
**Source.** `Projects/CapabilityArchitecture/development/G-validation-evidence.md` (Route-W table; §F3); `wasm/boundary-evidence.md`
(import-surface table); `wasm/rust/`, `wasm/ccpp/`, `wasm/endojs/`; doc 08.
**Dial.** R Full · D Full · S Core · E Light.

### W7 — The two-level validation model  ✅
**Canonical facts.**
1. `node`/V8 runs **core** wasm modules only and has **no Component-Model support**, so a
   `.component.wasm` must be **`jco transpile`-d first**. Validation therefore splits by **how a guest's
   imports are shaped**, not one-size-fits-all.
2. **Level 1 — plain-import node gate (in-session, no `.wasm` needed).** For a guest whose imports are
   the plain-JS namespace (the **mock guest**, and the **Endo.js guest run as plain JS**),
   `wasm/host/host.mjs` satisfies imports directly and `wasm/harness/conformance.mjs` asserts confinement
   **behaviour**. This validates the **host + harness contract surface**; it does **not** cover a
   Canonical-ABI (`wit-bindgen`) core module.
3. **Level 2 — Canonical-ABI component conformance (the real Rust/C/Endo path).** The operator builds
   the `.component.wasm`, runs **`wasm-tools validate`** (this — **not** `node` — checks **world-binding**),
   then **`jco transpile`** → a JS bundle the harness drives with `node` for runtime **behaviour**.
4. **`node` validates runtime *behaviour*, never world-binding and never a raw `.component.wasm`.** Read
   the split precisely: `wasm-tools` proves the component satisfies the world; `jco`→`node` proves it
   runs, mediates, and confines *behaviourally*; the guest's *isolation* is the **sandbox's** job (V8
   in-session, **wasmtime in production**), which the harness **trusts**, not tests.
**Source.** `wasm/README.md` ("two-level validation model"); doc 16 §0; `Projects/CapabilityArchitecture/development/G-validation-evidence.md`.
**Dial.** R Full · D Full · S Light · E Skip.

### W8 — The host and the conformance harness  ✅
**Canonical facts.**
1. `wasm/host/host.mjs` is the **one, main-owned JS host**: it provides **all four imports**
   (locale/rng/market/model-access), **mediates `model-access`** per `augment/manager.py` semantics
   (revoke → budget → caveats → backend), and keeps the **backend ONLY in a host closure** — never in
   the guest's world.
2. `wasm/harness/conformance.mjs` runs **liveness + mediation + a structural confinement check**: it
   BFS-searches the object graph reachable from the guest's `imports` and asserts the **backend is
   absent** (O1: confinement *proven, not asserted*).
3. `wasm/harness/mock-guest.mjs` + `run.mjs` are JS stand-ins so the **host + harness validate in-session
   before any `.wasm` exists**; `run-component.mjs` drives a real jco-transpiled component through the
   *same* harness.
4. **Honest ceiling:** the import-surface BFS is **host-wiring hygiene** — it holds even in plain node
   with **no sandbox at all**, so it is evidence the **host is wired correctly**, *not* evidence a
   sandbox is enforcing anything. The sandbox's enforcement is W9/W12/W13.
**Source.** `wasm/README.md`; `wasm/host/host.mjs`; `wasm/harness/{conformance,run,run-component,mock-guest}.mjs`;
`wasm/boundary-evidence.md`.
**Dial.** R Full · D Full · S Light · E Skip.

## Part IV — Security depth

### W9 — The WASM sandbox boundary  ✅
**Canonical facts.**
1. The wasm VM **isolates the guest**: deny-by-default, no ambient host access unless imported; it
   **contains even memory-unsafe or hostile guest code**, whose **blast radius is its own linear
   memory**. The C `containment-probe.c` shows a memory-unsafe guest's forged-handle / wild-pointer
   escapes **cannot name host memory or un-imported authority**.
2. The **Component Model + WIT add capability typing** on top: the guest imports **exactly** the
   declared capabilities and cannot name any it wasn't granted → "no ambient authority" is a
   **link-time property**, and the host **mints** each scoped handle via an accessor (W3–W4).
3. **The sandbox is what enforces isolation; the harness only trusts it.** In-session that sandbox is
   **V8 core-wasm**; **in production it is `wasmtime`** (W12). A wasm guest **cannot run reflection over
   host objects** the way the Python `serve/` tier can — a property of the guest execution model,
   enforced at runtime by the sandbox.
**Source.** doc 04 §2.1–2.2, §5; `wasm/ccpp/containment-probe.c`; `wasm/boundary-evidence.md`; `wasm/`.
**Dial.** R Full · D Full · S Core · E Light.

### W10 — SES / ENDO.js in the WASM architecture, and the "irreducibly necessary?" question  ✅
**Canonical facts.**
1. **Two distinct SES tiers.** (a) **SES in-realm** — `lockdown()` freezes the realm's shared
   intrinsics and `harden()` transitively freezes a capability into a tamper-proof ocap handle: a real
   boundary **inside a single JS realm, no VM required**, at ~1% cost (W14). (b) **SES-in-wasm** — the
   SES-hardened Endo.js guest **compiles to a wasm component** and runs `lockdown()`/`harden()` **inside**
   the sandbox → **VM isolation *and* in-realm hardening stacked** (belt-and-suspenders).
2. **§F3 AFFIRMED — SES-in-wasm works** (supersedes an earlier REFUTED note, which was wrong). The
   SES-hardened Endo.js agent **componentizes into a ~14 MB StarlingMonkey wasm component**,
   **world-binding-VALIDATES** (four caps + `step`), and **runs live** through the Component-Model host
   (`step()=true`, caps via Canonical ABI, `ask()` mediated, backend unreachable). **`lockdown()` ran
   inside StarlingMonkey's Wizer pre-init without trapping** — SES's realm-freezing machinery works
   there. The earlier blocker was **two fixable issues** (W5.3: versioned specifier + lazy
   construction), not a resource limit.
3. **RB1 — the in-wasm deny-probe PASSED (2026-08-30).** The deny-*side* is now shown **in-component**,
   not merely under node/V8: **P1 ambient-authority (`process`/`fetch` absent) → DENY; P2 frozen-intrinsic
   (`Object.prototype.__x__=1` throws) → DENY; P3 backend-reach (BFS the imports) → DENY.** Verdict
   **PASS**. This **closes the B2.1 confinement *evidence gap*.** Honest ceiling: **WELL-FORMED evidence,
   NOT total-containment proof**; the run was on an operator-provisioned macOS build host
   (`ran_in_session:false`, **not** the Linux VM); it closes **only** B2.1 — **T6 and host-as-TCB stay
   ⛔ bounded, never closed.** And it is a **non-exhaustive, cooperatively-authored positive control run
   once**: it *supplies the requested evidence* against three enumerated escapes, not red-team coverage
   of unenumerated classes (JIT/Cranelift bugs, side-channels, WASI confusion) or an adaptive adversary.
   "Closes the gap" means the evidence was supplied, not that containment is proven.
4. **Is ENDO.js irreducibly necessary for security via POLA? — No, with a sharpened qualification
   (evidence-led, D4; adversarial-audit refinement).** Distinguish **two POLAs.**
   (a) **Component-boundary POLA** — which authority a guest can *name* across the shared-nothing seam —
   is delivered by the **wasm+WIT boundary + host mediation**, realized **without any JS/SES** by the
   **C component**. (b) **Intra-realm POLA** — one piece of guest JS cannot poison shared intrinsics and
   reach a sibling module's capability (the P2 property) — is **not** provided by wasm+WIT and **is**
   what SES adds; for a **JavaScript guest composing untrusted sub-code (npm deps)**, SES *is* necessary
   for that property. So ENDO.js/SES is **not a prerequisite for component-boundary POLA**, but **is** the
   anchor for intra-realm POLA and for the strongest *stacked* (defense-in-depth) tier — now with
   in-component deny evidence. What is irreducible for the *component boundary* is the **wasm+WIT boundary
   + host mediation**; SES is an additive layer whose necessity is scoped to JS-guest intra-realm
   confinement.
5. **The C component's clean egress is a property of that cooperative artifact, not of C-as-a-language
   (adversarial-audit refinement).** Under the hostile-*code* model (W1/W9), an adversarial author could
   write C that imports `wasi:sockets` exactly as the Endo.js guest imports `wasi:http` (W11) — a
   component's real imports are a *superset* of its world, so world-binding does not forbid extra
   imports. "Closes egress by its import surface alone" therefore holds for the **WASI-free *reference* C
   artifact** (trusted-authored); for an adversarially-authored guest in **any** language, egress is
   closed by **Layer-C host policy** (refusing to satisfy the extra import), not by the language. State
   the C boundary as clean *for that artifact*, never as a language guarantee.
**Source.** doc 05 (§F1–F6, esp. §F3); `Projects/CapabilityArchitecture/development/G-validation-evidence.md` (§F3 AFFIRMED; RB1 PASS);
`serve/deploy/denyprobe/` (README, `denyprobe-verdict.json`, `run-denyprobe.sh`);
`wasm/endojs/{entry,probe-entry,deny-probe}.mjs`; `wasm/boundary-evidence.md` (C = cleanest surface);
`ports/endojs/core/harden.mjs`.
**Dial.** R Full · D Full · S Core · E Light.

### W11 — The import surface, accurately (per-component egress)  ✅
**Canonical facts.**
1. From `wasm-tools component wit` (not memory), the three components differ in what they import beyond
   `locale`/`market`/`model-access`: **C/C++** — **none** (no `rng`, no `wasi:*`); **Rust** —
   `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`, `wasi:clocks`; **Endo.js** —
   **`wasi:http/outgoing-handler` (network!)**, `wasi:filesystem/*`, `wasi:io`, `wasi:cli/*`,
   `wasi:random`, `wasi:clocks`.
2. **"The import surface closes egress" is true for the C component only.** For Rust and Endo.js the
   egress is closed **in-session only because the host wires inert/throwing WASI stubs**
   (`wasm/harness/wasi-stub.mjs`); under wasmtime it is open or closed **per the operator's WASI grant**
   — a **Layer-C policy decision**, not a property of the component.
3. **Practical rule:** use the **C component for a clean boundary claim**; for Rust/Endo.js, state the
   **contingency** (egress bounded by host WASI policy / Layer C), never imply the component itself
   closes it.
4. **The clean C claim is about *this artifact*, not the language (adversarial-audit refinement).** The
   *reference* C guest happens to import no `wasi:*`, so its egress is closed by the import surface. But a
   component's real imports are a **superset** of its world, so under the hostile-*code* model an
   adversarial author could write C importing `wasi:sockets` just as the Endo.js guest imports
   `wasi:http`. For any adversarially-authored guest, egress is closed by **Layer-C host policy**, not by
   the language — so the clean boundary is a property of the **trusted-authored WASI-free artifact**, not
   a guarantee about C guests in general (see W10.5).
**Source.** `wasm/boundary-evidence.md` ("The import surface, accurately"); `wasm/harness/wasi-stub.mjs`.
**Dial.** R Full · D Full · S Core · E Light.

### W12 — Resource confinement vs authority confinement  ✅
**Canonical facts.**
1. The import-surface / mediation controls confine **authority**, **not resources**: in the node
   conformance path there is **no CPU / wall-clock / memory bound** — a runaway or memory-bomb guest is
   not stopped there. **Resource confinement is the *runtime's* job.**
2. **`wasmtime` demonstrates resource confinement:** `wasmtime` **48** enforces **fuel (CPU)** and
   **`StoreLimits` (memory)**, killing a runaway guest and containing a memory-bomb while the host
   survives (`serve/deploy/wt-limits/`, roadmap item 2). The real runtime boundary is demonstrated:
   `serve/deploy/component-host/` runs the real C component under wasmtime 48 with model-access mediated
   (revoke → backend-calls=0) under fuel + memory limits.
3. **Layer C (OS sandbox) composes underneath** and is **4/4 on a real Linux VM**: netns egress-deny,
   `bwrap` fs confinement, cgroup mem-cap OOM-kill, `NoNewPrivs`. The **end-to-end composition is
   demonstrated on Linux** (`serve/deploy/linux-e2e/`): the wasmtime component-host runs *inside* the
   Layer-C gates (netns + cgroup) on the real kernel — runtime boundary and OS sandbox composed.
**Source.** `wasm/boundary-evidence.md` ("confines authority, not resources"); `serve/deploy/`
(`component-host/`, `wt-limits/`, `linux-e2e/`); production-readiness report §5–6.
**Dial.** R Full · D Full · S Core · E Light.

### W13 — Runtime-boundary evidence and honest ceilings  ✅/⛔
**Canonical facts.**
1. **What `jco`→`node` proves vs what it does not.** The harness proves two *separate* properties:
   **(a) host import-surface confinement** (structural, sandbox-independent — holds even with no sandbox)
   and **(b) fail-closed mediation** (`revoke()`→refused, past budget→rate-limited, hostile-guest direct
   backend calls = 0). It is a **behaviour / conformance gate, NOT the runtime boundary itself** — it
   *trusts* the sandbox, does not test world-binding.
2. **The real runtime boundary is now demonstrated** under **wasmtime 48** (W12.2): the property the node
   harness could only *trust* is *shown* under a genuine Component-Model runtime; the Python reflection
   bypass that `serve/` cannot stop is **closed for a wasm-hosted guest** because a wasm guest cannot
   execute reflection over host objects.
3. **SES deny-side shown in-component** (RB1, W10.3): the strongest stacked tier's boundary **denies**
   from inside StarlingMonkey — closing the last confinement *evidence* gap (B2.1).
4. **Permanent residuals ⛔ — never closed.** **T6**: exfiltration *through* the one sanctioned LLM
   endpoint is **bounded** (DLP / rate / size / injection screening), never eliminated. **Host-as-TCB**:
   the host is the trust root; mis-wiring is a named failure mode. A "confined" agent means fs-confined +
   sibling-read-excluded + network-default-denied-to-one-endpoint — **not** "cannot exfiltrate." A CI
   lint (`scripts/check_no_closed_residual.py`) fails the build if any prose calls T6 or host-TCB
   "closed/eliminated/resolved."
**Source.** `wasm/boundary-evidence.md` (whole); `Projects/CapabilityArchitecture/development/G-validation-evidence.md` (RB1);
`serve/deploy/component-host/`; `docs/specs/{t6-bounding,host-tcb-hardening}.spec.md`;
`docs/residuals-register.md`; `scripts/check_no_closed_residual.py`.
**Dial.** R Full · D Full · S Core · E Light.

## Part V — Cost & evidence

### W14 — What the WASM boundary costs (measured)  ✅
**Canonical facts.**
1. Measured this session (this machine; **ratios are structural**, absolute ns vary by host, from
   `wasm/bench/` runs — never memory): **SES in-realm ~1%** over plain; **C/Rust wasm ~12×**;
   **SES-in-wasm ~176×**; and **C ≈ Rust** (a thin actuator step is all boundary tax, so the language
   barely shows).
2. With **real compute in the guest**, native wasm runs **~2.45 ns/iter** vs JS-in-wasm **~136 ns/iter**
   (~56×) — the language *is* measurable once the work leaves the host.
3. **The lesson:** you **don't pay for confinement** (in-realm SES is ~free); you **pay for the wasm
   boundary** — OS-grade isolation of untrusted/native guest code. The tier trade is **quantified**, so
   the choice ("how much do I trust this code?") has a price attached (mirrors beginners S7).
4. The ~12× and ~176× are the **Component-Model boundary tax** (handle acquire/borrow/drop + the `ask`
   round-trip), paid **per augmented agent per tick** — and only augmented agents pay it.
**Source.** `wasm/bench/README.md`; `wasm/bench/bench.mjs`; `wasm/bench/bench-compute.mjs`.
**Dial.** R Full · D Full · S Core · E Light.

### W15 — Seeing it run / reproducing the evidence  ✅
**Canonical facts.**
1. **In-session (no build needed):** `node wasm/harness/run.mjs` (host + mediation + hostile-guest
   confinement, all PASS against the mock guest); `node wasm/endojs/run-conformance.mjs` (real
   framework-backed Endo.js guest, 7/7); `node wasm/endojs/deny-probe.mjs` (three escapes BLOCKED under
   node SES, LEAK on the plain baseline — proving the probes are real).
2. **On a built artifact (operator, Level 2):** `node wasm/harness/run-component.mjs
   wasm/wasm-artifacts/ccpp-augmented-transpiled` (real C component: live + mediated + confined). The
   full battery is `bash wasm/scripts/run-all.sh`.
3. **The build is operator-OOB.** No wasm builders in-session (no `cargo`/`rustc`, no clang `wasm32`
   target, no `wasm-tools`/`jco`); every "the guest compiles / runs / is confined" claim on a real
   `.wasm` is the **operator's**, produced by each guest's `BUILD.md` and checked by this harness. What
   is validated in-session is the **host + harness logic** and WIT well-formedness (plus the C component,
   built end-to-end in-session independently).
**Source.** `wasm/README.md` ("Validate Phase 0 now", "Honest ceiling"); `wasm/scripts/run-all.sh`;
`wasm/{ccpp,rust,endojs}/BUILD.md`; `wasm/bench/README.md`.
**Dial.** R Full · D Full · S Light · E Skip.

## Part VI — Reference matter

### W16 — Glossary  ✅
**Canonical facts.** Define, consistently across editions: core WASM, WASI, Component Model, WIT,
Canonical ABI, `cabi_realloc`, world, interface, resource, `own`/`borrow`, accessor, plain vs augmented
agent, host / guest, endowment, capability, POLA, ambient authority, attenuation, mediation, revocation,
model-access seam, SES, `lockdown`/`harden`, StarlingMonkey, Wizer pre-init, componentize / `jco` /
`wasm-tools`, deny-probe, blast radius, Route-C / Route-W, Layer A/B/C, fuel / `StoreLimits`, T6,
host-as-TCB.
**Source.** all prior sections; `wit/baseagent-abm.wit`; doc 04; doc 05. **Dial.** R Full · D Core · S Full · E Light.

### W17 — Sources & further reading  ✅
**Canonical facts.** Point to the authoritative WASM material: `wit/baseagent-abm.wit`; the `wasm/`
tree (`README.md`, `boundary-evidence.md`, `host/`, `harness/`, `ccpp/`, `rust/`, `endojs/`, `bench/`,
`scripts/`, `wasm-artifacts/`); `Projects/CapabilityArchitecture/` docs 04 (metalanguage), 05 (SES–wasm),
08 (language ports), 10 (handle equivalence), 12 (XS/wasm-SES), 16 (wasm-baseline metaplan), 03
(architecture spec / threat model); `Projects/CapabilityArchitecture/development/G-validation-evidence.md`; `serve/deploy/`
(`component-host/`, `wt-limits/`, `linux-e2e/`, `denyprobe/`); `docs/specs/`
(`t6-bounding`, `host-tcb-hardening`); and the companion handbook `../baseAgentForBeginners/` for
non-WASM foundations.
**Source.** repo. **Dial.** R Full · D Core · S Light · E Skip.

---

## Section index (the ID set `check-skeleton.py` enforces)

`W1, W2, W3, W4, W5, W6, W7, W8, W9, W10, W11, W12, W13, W14, W15, W16, W17`
