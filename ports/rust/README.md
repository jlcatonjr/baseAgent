# baseAgent — Rust port (the dual-axis anchor)

A POLA-structured agent-based-modeling core plus the canonical models (**Schelling**, **Sugarscape**,
**ZI traders**, **DGA** — two-good Sugarscape with exchange — and **Axtell firms**), in **std-only,
dependency-free** Rust.

This is the port doc `08` §4.1 calls the **dual-axis maximum**: the one target where POLA fidelity
and low-level performance coincide, because Rust's ownership model maps directly onto the WIT
capability model. It binds to the same two language-neutral spines every port binds to:

- **Interface spine** — `wit/baseagent-abm.wit` (the `plain-agent` world: `locale`, `rng`, `market`,
  and `export step: func() -> bool`).
- **Data spine** — `viz/trace-schema.md` (`baseagent-trace/v1`); each model emits one conforming
  JSON trace that the shared D3 template (`viz/index.html`) renders with no knowledge of Rust.

## Build/run status

The crate builds and runs in-session (`cargo build --release --offline`, rustc/cargo 1.98). Nothing in
this port depends on the network — there are **zero external crates** (the trace JSON is hand-rolled, no
`serde`) — so it builds **fully offline**. The models also compile unchanged to `wasm32-wasip1` command
modules (`wasm/scripts/build-cmd-rust.sh`), certified against these native binaries by
`experiments/battery/compare_cmd_native.mjs`.

## Build & run

Requires a stable Rust toolchain (`rustup`/`cargo`, edition 2021). From this directory:

```bash
cd ports/rust

# Build everything (offline-clean: no dependencies to fetch).
cargo build --release

# Run each model. Each prints a human-readable summary AND writes a baseagent-trace/v1 JSON file.
cargo run --release --bin schelling      # -> ./schelling.trace.json
cargo run --release --bin sugarscape     # -> ./sugarscape.trace.json
cargo run --release --bin zi_traders     # -> ./zi_traders.trace.json

# Optional args per binary:  <out_path> <seed> <steps|periods>
cargo run --release --bin schelling -- schelling.trace.json 42 60
cargo run --release --bin sugarscape -- sugarscape.trace.json 42 150
cargo run --release --bin zi_traders -- zi_traders.trace.json 0 25

# Recommended checks (also OOB):
cargo fmt --check
cargo clippy --all-targets -- -D warnings
```

To visualize a produced trace, hand the emitted `*.trace.json` to the D3 template exactly as any
other port's trace (see `viz/trace-schema.md`, "How a port emits it").

## Expected emergent results (qualitative — the point of each model)

These are the textbook outcomes each run should reproduce. Exact numbers depend on seed/params; the
trace schema requires only **internal determinism** (same seed ⇒ same trace), not cross-language
bit-match — so these Rust runs need not match the Python anchor number-for-number.

- **Schelling — segregation rises.** With a *mild* same-kind threshold (0.55) on a 30×30 torus at
  80% density, the segregation index (mean same-kind fraction of occupied neighbours) climbs from
  ~0.5 (random) to roughly **0.80–0.90**, and the count of unhappy agents falls toward **0**. Mild
  individual preference ⇒ strong global segregation.
- **Sugarscape — carrying capacity + skewed wealth.** 400 agents seeded **above** the landscape's
  carrying capacity suffer a die-off and then **stabilize on a plateau** (population non-increasing
  to a fixed point ≈ the carrying capacity), and surviving wealth is strongly **skewed**
  (**Gini well above 0**) — inequality emerging from agents that differ only in vision/metabolism.
- **ZI traders — efficiency + CE convergence.** Zero-Intelligence-Constrained traders posting
  *random* budget-constrained prices in a continuous double auction reach **allocative efficiency
  ~0.97–1.00**, and mean transaction prices **converge toward the competitive-equilibrium price
  (CE = 105)**. The intelligence is in the institution, not the traders.

## POLA via ownership — where `&mut`/move do the work the other anchors only assert

The whole reason doc `08` §4.1 anchors here: in the Python and C ports "an agent acts only on what it
was handed" is a *discipline* (the process still contains the model/grid/global-RNG, reachable by
reflection or pointer arithmetic). In **safe** Rust it is a *compile-time property*:

| WIT             | Rust                          | POLA meaning                                             |
|-----------------|-------------------------------|---------------------------------------------------------|
| `own<T>`        | move / by-value `T`           | authority is *held*; granting it is a visible transfer  |
| `borrow<T>`     | `&T` / `&mut T`               | authority is *lent* for a bounded scope, then returns   |
| resource        | struct with private fields    | the handle, never the underlying world object           |
| no ambient auth | no globals; owned fields only | unreachable **by construction**, checked by the compiler|

Concretely in this port:

- An agent's **endowment IS its owned fields**. A `SchellingAgent` owns a `Locale` + an `Rng`; a
  `SugarAgent` owns a `SugarView` + an `Rng`; a `ZITrader` owns a `MarketHandle` + `Rng` + its private
  valuation. There is **no `model` back-reference and no global**, so an agent *cannot name* anything
  outside its own fields — the compiler rejects it. (See `src/capability.rs`.)
- **Granting is a move** (`own`): the model constructs a handle and moves it into the agent;
  authority flows strictly *down* from the authority root.
- **World-mutating use goes through `&mut`** (`borrow`): `Locale::move_to`, `SugarView::move_to`
  take `&mut self`, so the borrow checker serializes them — the endowment discipline is *mechanically
  enforced*, not asserted.
- The **census returns integer counts by tag**, never neighbour objects (the grid stores occupants as
  `(id, tag)`), so a neighbour's identity/state is unreachable by construction — matching the WIT
  `census: func(tag) -> tuple<u32,u32>` contract more strictly than the Python `neighbours()` object default (deprecated;
  facets with `expose` since 1.1).
- The **augmentation seam** (doc 01 §4): `Endowment::augmented` *consumes `self` by move* and returns
  a strictly larger endowment — so the doc-01 invariants ("monotonic grant; never mutates the
  original; never removes authority") become compile-time facts.

## API change (1.1): moves are bounded and return `Result`

Since 1.1 (ABM audit KF-01, mirroring `LocaleView.move_to` / `SugarView.move_to` in the Python core),
a move is checked against the capability's reach and can be refused. `Locale::move_to`,
`SugarView::move_to`, `Grid::move_agent` and `Grid::place` now return `Result<(), MoveRefused>`, and
`Locale::frac_at` returns `Result<f64, MoveRefused>`, where `MoveRefused` is `OutOfReach`, `Occupied` or
`OffGrid`. A refusal leaves the grid unchanged and never panics.

- `Locale::move_to`: the current cell (no move) or an EMPTY cell within the minted `move_radius`
  (wrapped Chebyshev distance for Moore, wrapped Manhattan otherwise). `frac_at` answers only for cells
  within `move_radius`.
- `Grid::place` / `Grid::move_agent`: the cell is wrapped on a torus and refused off a bounded grid.
- Sugarscape's `SugarView::move_to`: the current site or an unoccupied site on the N/S/E/W rays within
  `vision`. The DGA's `Model::relocate`: the same rays; on the bounded `--split` map an off-map cell is
  refused, not wrapped.

Callers handle the `Result`. The in-crate models call `expect` only where the cell came from the
capability's own candidate set (`empty_cells()`, `look()`, the DGA ray scan), so honest runs are
byte-identical to 1.0 (same RNG draws, same traces).

## Honest ceilings

- **Route-C forgeability still applies to any raw-pointer/FFI path.** doc `08` §4.1 gives Rust two
  routes: Route W (wit-bindgen, memory-safe components) and Route C (a raw C-ABI/FFI path). These
  models use **only safe Rust (no `unsafe`)**, so they sit on the Route-W side. The moment a
  capability is represented as or reached through a raw pointer across FFI (`*mut T`, `transmute`,
  `unsafe`), a handle becomes **forgeable** exactly as in the C anchor — nothing stops fabricating a
  pointer to a world object you were never endowed with. Any future FFI path reopens this and must be
  treated as untrusted.
- **Interior sharing is runtime-checked, not compile-time.** The model-owned world (grid / market /
  sugar field) is shared with per-agent handles via `Rc<RefCell<_>>` (std-only, offline). This is
  memory-safe and data-race-free, and the agent still only ever holds the *attenuated handle* — but
  the "no aliasing" half of the guarantee is a `RefCell` runtime invariant here, not a static one. A
  full component-model port (Route W, operator-OOB) would replace it with lent `&mut` world access
  per activation and recover the fully-static form.
- **The decision seam holds no model access.** `src/augmented.rs`, armed only by `--augmented`, asks a
  host for each discrete choice over a pluggable transport (stdio by default) and fails closed to the
  rule; the host, never this crate, holds the LLM capability.

## Layout

```
ports/rust/
  Cargo.toml               # no dependencies; [lib] + [[bin]] entry points
  README.md                # this file
  src/
    lib.rs                 # crate root + the WIT↔Rust mapping table
    capability.rs          # endowment-as-ownership; the POLA core; honest ceilings; augmentation seam
    agent.rs               # base Agent trait: step(&mut self) -> bool  (WIT plain-agent.step)
    rng.rs                 # private randomness capability (WIT rng); std-only SplitMix64, reproducible
    space.rs               # model-owned Grid + scoped Locale capability (WIT locale)
    scheduler.rs           # capability-blind activation order
    trace.rs               # baseagent-trace/v1 emitter (hand-rolled JSON, no serde)
    augmented.rs           # the decision seam shared by every model (pluggable transport; --no-ask)
    models/
      schelling.rs         # Schelling segregation  (owns Locale + Rng)
      sugarscape.rs        # Sugarscape carrying capacity (defines SugarField + SugarView here)
      zi_traders.rs        # ZI-C continuous double auction (defines Market + MarketHandle here)
      dga.rs               # two-good Sugarscape with exchange (DGA)
    bin/
      {schelling,sugarscape,zi_traders,dga}.rs   # thin entry points: models::<m>::main_with_args
      axtell_firms.rs      # Axtell firms (standalone; no decision seam)
```

Each model module defines its *own* model-specific capability on top of the frozen core — exactly as
the Python `models/` build on `baseagent/` without editing it. The models are library modules so the
native binaries and in-guest WebAssembly builds link the same code.
