# Design note — mapping Schuler's Axtell model onto the baseAgent contracts

**Scope:** how John Schuler's `firmsAgents` (Julia reference + Lean 4 spec, snapshot commit in
`schuler-source/SOURCE_COMMIT.txt`) is realized on the two baseAgent language-neutral contracts.
Produced for Plan B (M-des); consumed by the Lean semantic-contract map and the conflict-auditor close.

## 1. Two representations, one semantics

Schuler models the system as a **global deterministic transition** `T(state, draw)` over a flat
state record (agents carry `(θ, e, firm)`; firms are implicit). baseAgent's idiom is
**agents-as-objects reaching the world only through an endowment** (POLA). We preserve Schuler's
*economics exactly* while re-expressing the *control flow* in the object-capability idiom, so the
result is a genuine baseAgent model, not a transliteration.

| Schuler (Julia) | baseAgent realization | Fidelity |
|---|---|---|
| `ModelState` (flat record) | model-owned `FirmRegistry` (authority root) | membership canonical in agent records, as upstream |
| `AgentState (θ,e,firm,neighbors,compute,parent,spec)` | `AgentRecord` (same fields) | 1:1 |
| `T(state, draw)` global transition | per-agent `step()` driven by the model's event loop | same event semantics |
| `sample_draw` (uniform agent + tie_break) | model picks a uniform agent per event; tie-break from the agent's private `rng` | reproducible; stream differs per language |
| `production` / `utility` / `optimal_effort` | pure module functions, verbatim-equivalent | line-for-line |
| `candidate_firms` / `candidate_conditions` | `FirmView.candidate_firms` / `conditions_at` | 1:1 (own ∪ neighbours' ∪ startup; startup⇒(0,1)) |
| `choose_alternative` (max welfare, tie mod n) | `AxtellAgent.step` | 1:1 |
| `apply_extension` × 9 (inert) | `_apply_extensions` (inert) | identity; exact-pathwise recovery |

## 2. Interface spine — the `firm` capability (`wit/baseagent-abm.wit`)

Axtell needs authority the existing wit (locale / rng / market) does not express, so a new
**`interface firm`** was added: an attenuated window on firm formation — `candidate-firms()`,
`conditions-at(c)` (aggregates: others' effort + size, **counts not objects**), and `commit(c, effort)`
— plus a `firm-agent` world (`firm` + `rng`, plain tier; no `locale`/`market`, no `model-access`).
This mirrors `locale`/`market`: the host owns the registry and mints one bound `firm-view` per agent;
the guest holds no registry handle, no other agent object, and no neighbour's private θ.

**Security note (M2b, C-3 privileged widening).** Adding a capability to the wit widens the declared
authority surface, so it is reviewed as a privileged change. The `firm` capability is **attenuated by
construction** and introduces *no ambient authority*: every method is bound to a single `owner`, reads
return only scalar aggregates (never member objects or θ), and the one write (`commit`) can only move
the owner. It preserves the framework invariant ("an agent reaches the world only through its
endowment"). Verdict: **within POLA**; consistent with the locale/market precedent. Design-only —
not compiled to wasm bindings in-session (matches the repo's OOB status for the wit toolchain).

## 3. Data spine — the trace schema (`viz/trace-schema.md`)

Axtell is **non-spatial** (a fixed friendship network, not a grid or an exchange). Each port emits a
`baseagent-trace/v1` document with **`series` only** (no `grid`/`cells`): `n_firms`,
`largest_firm_size`, `mean_effort`, `free_rider_share`, `total_output` per reporting period. The D3
template (`viz/index.html`) renders the series panel unchanged. Samples:
`viz/samples/{python,endojs,c,rust}-axtell.trace.json`.

## 4. POLA strength per port (the honest map, mirroring `ports/README.md`)

| Port | endowment mechanism | POLA strength | in-session |
|---|---|---|---|
| Python (`models/axtell_firms.py`) | `Endowment` object; `cap("firm")` | discipline + trust (reference oracle) | ✅ pytest 13/13 |
| Endo.js (`ports/endojs/models/axtell_firms.mjs`) | **hardened closure** (`maybeHarden`); registry captured, unreachable by reflection | **strongest** (runtime boundary under SES; SES layer OOB) | ✅ node logic-validated |
| C (`ports/c/axtell_firms.c`) | opaque `void* endowment` → `FirmView` | discipline; raw pointer **forgeable** (Route-C ceiling) | ✅ clang -Wall clean; runs |
| Rust (`ports/rust/src/bin/axtell_firms.rs`) | **owned fields** (`FirmView` moved in); `Rc<RefCell<_>>` shared registry | **compile-time** (own = move, borrow = `&mut`) | ✅ rustc 1.98 builds; runs |

## 5. What "including the agentic extension" means here

Schuler's nine feature flags dispatch nine extension operators that are **inert identities even when
enabled** (`Extensions.jl`). We port the *scaffolding* — flags, the extension state fields
(`compute`, `parent`, `specialization`), the operator-dispatch chain, and the **exact-pathwise-
recovery invariant** (flags-any ≡ baseline, tested). The economic *content* of the extension is
unspecified upstream; any ON-path economics added later would be **author extrapolation, unverified,
not Schuler-specified**, and must be labelled as such. This is the faithful, honest reading of the
operator's "baseline + agentic extension" instruction.
