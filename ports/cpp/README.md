# baseAgent — C++17 port (POLA-structured, std-only, no external deps)

The C++ realization of the baseAgent **plain base `Agent`** + the **capability/endowment** model
(docs `01` and `08` §4.3), binding to the language-neutral WIT contract
(`wit/baseagent-abm.wit`) and emitting the language-neutral trace (`viz/trace-schema.md`). It is a
**header-only core** plus four canonical models, each a standalone executable. No LLM, no wasm, no
third-party libraries — C++17 standard library only (guardrail: plain-agent models only).

> **STATUS — BUILT + RUN IN-SESSION (2026-09-06).** All four models were compiled with `clang++
> -std=c++17 -O2 -Wall -I ports/cpp/include` and executed (the earlier xcrun compiler-cache sandbox
> block is avoided by directing the build output to a sandbox-writable path). Emergent results
> reproduced: Schelling segregation rises to ~0.9; Sugarscape dies to a carrying-capacity plateau
> with a skewed wealth distribution; ZI traders reach ~high efficiency with prices near CE 105; and
> **Axtell** goes from 1000 singletons to a right-skewed firm-size distribution (mean effort 0.299,
> free-rider share 0.512). The `axtell_firms` pure primitives (`production`/`utility`/
> `optimal_effort`) match the Python oracle `models/axtell_firms.py` to 6 decimals. The
> `viz/samples/cpp-*.trace.json` samples were emitted by these in-session runs. Exact numeric parity
> with the Python reference is NOT claimed (per-port RNG); the emergent result + exact-primitive
> match are the cross-port bar.

## Layout

```
ports/cpp/
  include/baseagent/           # header-only core (the frozen contract the models bind to)
    capability.hpp             # Capability, Endowment, CapabilityError  (POLA: own via unique_ptr, borrow via ref)
    agent.hpp                  # base Agent — virtual bool step() (still-alive), grant-only endowment
    rng.hpp                    # RNGStream capability (deterministic, std-only)
    scheduler.hpp              # Scheduler, RandomActivation, SimultaneousActivation (capability-blind)
    space.hpp                  # Grid (model-owned) + LocaleView (scoped spatial capability; WIT locale.census)
    model.hpp                  # Model — the authority root: owns the world, endows the agents, run loop
    trace.hpp                  # hand-rolled baseagent-trace/v1 JSON emitter (no deps)
    baseagent.hpp              # umbrella include
  src/
    schelling.cpp              # Schelling segregation (1971)
    sugarscape.cpp             # Sugarscape carrying-capacity model (Epstein & Axtell 1996)
    zi_traders.cpp             # Zero-Intelligence-Constrained traders in a CDA (Gode & Sunder 1993)
    axtell_firms.cpp           # Axtell firm formation (1999/2018; Schuler continuous-effort baseline)
  tests/
    reach_check.cpp            # reach refusal/permitted-path driver (run by tests/test_port_reach_cpp.py)
  CMakeLists.txt
  README.md                    # this file
```

## Build + run (built + run in-session 2026-09-06; reproducible anywhere with clang++)

### Direct clang++ (no CMake needed) — from the repo root

```bash
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/schelling.cpp   -o schelling
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/sugarscape.cpp  -o sugarscape
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/zi_traders.cpp  -o zi_traders
clang++ -std=c++17 -O2 -Wall -Wextra -I ports/cpp/include ports/cpp/src/axtell_firms.cpp -o axtell_firms

./schelling   schelling.trace.json
./sugarscape  sugarscape.trace.json
./zi_traders  zi_traders.trace.json
./axtell_firms axtell_firms.trace.json
```

`g++` works identically (`g++ -std=c++17 -O2 -I ports/cpp/include …`). Each program prints its
emergent summary to stdout and writes a `baseagent-trace/v1` JSON file (path optional; defaults to
`<model>.trace.json` in the cwd). That trace is rendered unchanged by the same D3 template that
renders every other language port's trace (`viz/trace-schema.md`).

> **macOS sandbox note.** If `clang++` fails with `couldn't create cache file … errno=Operation not
> permitted` (the exact in-session failure), point the compiler cache at a writable dir, e.g.
> `TMPDIR=$HOME/.cache/clangtmp mkdir -p "$TMPDIR" && clang++ …`, or run outside the sandbox. This is
> an environment restriction, not a source problem.

### CMake

```bash
cmake -S ports/cpp -B ports/cpp/build -DCMAKE_BUILD_TYPE=Release
cmake --build ports/cpp/build
./ports/cpp/build/schelling schelling.trace.json   # etc.
```

## Expected emergent results (from the model literature / the Python reference)

| Model | Emergent result to look for |
|---|---|
| **Schelling** | With a *mild* 0.55 same-kind threshold, the mean same-kind-neighbour fraction (`segregation`) climbs from ~0.5 at seeding to well above the threshold (~0.8+), and `unhappy` collapses toward 0 — strong clustering from weak individual preference. |
| **Sugarscape** | Population seeded (400) **above** carrying capacity dies off to a **stable plateau** (population non-increasing to a fixed point, ~a few-hundred survivors), and surviving wealth is **strongly skewed** — **Gini well above 0** (≈0.3–0.5). |
| **ZI traders** | **Allocative efficiency ≈ 0.95–1.0** (realized ÷ maximum extractable surplus) and transaction prices **converge toward the CE price (105)** — efficiency from the institution, not the traders. |
| **Axtell firms** | From **1000 singleton firms** a **right-skewed / heavy-tailed firm-size distribution** emerges (a few large firms + many small), with **mean effort well below 1** (~0.30) and a **non-trivial free-rider share** (~0.5) — equal profit-sharing makes a large firm's per-member payoff insensitive to any one member's effort, so effort collapses and agents migrate (firms perpetually churn). A **network** model (ν fixed neighbours); its trace is non-spatial series. |

(Exact numbers depend on the RNG; this port is internally deterministic for a fixed seed, but is
**not** bit-for-bit identical to the Python reference — a cross-language conformance point the trace
schema explicitly allows, rule 5. The *qualitative* emergent result is the invariant.)

## How POLA is structured here (doc 01 + doc 08 §4.3)

- **Grant-only authority.** An `Agent` reaches the world **only** through its `Endowment` — a
  name→capability map set at construction. There is no `model_` back-reference and no global
  registry; `cap<T>(name)` **throws** on an un-endowed name, so unheld authority is unreachable *by
  name*, not merely "denied". Capabilities flow strictly downward from the `Model` (the authority
  root) to each agent.
- **Scoped handles + RAII = own/borrow (doc 08 §4.3: "C++ = like C, with RAII").**
  - **own** — the `Endowment` holds each granted capability as a `std::unique_ptr<Capability>`:
    move-only, single owner, released deterministically when the endowment (and its agent) dies.
    That is the WIT `own<resource>` (04 §2.3) expressed in C++ ownership.
  - **borrow** — a capability that reaches a *model-owned* world object (`Grid`, `SugarField`,
    `Market`) holds it as a **non-owning raw pointer**: the WIT `borrow<resource>`, valid only within
    the owner's lifetime. RAII makes the obligation concrete — the model outlives its agents, and each
    model destructor calls `clear_agents()` first so **borrowers are destroyed before what they
    borrow**. Member declaration order + that call are the lifetime discipline made mechanical.
- **Counts, not objects.** `LocaleView::census(tag)` returns `(same, other)` integer counts over
  occupied neighbours — the WIT `locale.census` pattern. Neighbour *objects* never cross to the
  agent. The market handle exposes best-quote *prices* and the trader's *own* fill, never the order
  book or another trader's private valuation. This is authority attenuation by construction.
- **Reach fixed at mint (since 1.1, KF-01).** `Grid::place`/`move` validate every cell (wrapped on
  a torus, refused off a bounded grid). `locale_for(agent, radius, moore, move_radius)` fixes both
  radii (`move_radius` defaults to `radius`): `neighbour_cells` is capped at `radius`, `empty_cells`
  at max(radius, move_radius), `frac_at` and `move_to` at `move_radius` (wrapped Chebyshev for Moore,
  Manhattan for von Neumann; `move_to` only to the current cell or an empty one). Sugarscape's
  `SugarView::move_to` and DGA's `view_move` accept only the current site or an unoccupied site on
  the N/S/E/W rays within vision (DGA: no wrap on the bounded `--split` map). A refusal throws
  `std::out_of_range` (reach, off-grid) or `std::invalid_argument` (occupied) before any state
  changes (via `BA_INVARIANT_FAIL`, so a no-exceptions/WASI build aborts instead). DGA agents still
  hold the grid pointer, so its guard is API discipline, not confinement. Honest runs are
  byte-identical to 7da089dc.
- **Per-model WIT mapping.** Schelling realizes the `plain-agent` world's `locale` + `rng` imports;
  ZI traders realize `market` + `rng`; Sugarscape realizes the `locale.resource-at` / `move-to`
  spatial pattern via its own scoped `SugarView` (+ `rng`, for the rule-M random tie-break). None
  import `model-access` — that is the
  *augmentation* (doc 01 §4) this port deliberately omits.

## Honest ceilings (doc 01 §2/§8, doc 08 §4.3/§7 — no overclaiming)

- **Built + run in-session (2026-09-06).** All four models compile clean under `clang++ -std=c++17
  -Wall` and reproduce their emergent results; `axtell_firms` primitives match the Python oracle
  exactly. (Numeric parity across ports is not claimed — per-port RNG.)
- **C++ has no memory safety.** POLA here is **discipline + RAII scoping, not a runtime boundary**. A
  hostile or buggy agent could forge a pointer, cast away `const`, retain a borrowed raw pointer past
  its owner's death (use-after-free), or reach past its endowment through the flat address space.
- **Route-C handle forgeability applies** (doc 08 §5/§7). A native capability is a raw reference; a
  memory-unsafe consumer can forge or rebuild it, so unforgeability would rest on OS mediation +
  sole-path (Layer C), which a plain native port does not provide. What C++ adds over C is RAII —
  deterministic release and scoped ownership that *aid* the discipline; they do not *enforce* it.
- **Plain agents are POLA but TRUSTED.** This is by design (doc 01 §2): plain agents are
  modeler-authored code on the efficiency path; a buggy one is a *correctness* fault, not a caught
  confinement breach. The runtime boundary is reserved for the **augmented (LLM) tier**, which this
  port does not build (guardrail: no LLM, no wasm).
