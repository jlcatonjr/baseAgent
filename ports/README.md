# ports — baseAgent in every target language, on two shared contracts

Every language here realizes the **same two language-neutral contracts**, which is what makes them
one framework rather than six lookalikes:

- **`wit/baseagent-abm.wit`** — the *interface* spine: the base agent's `step`, and the à-la-carte
  capabilities a model endows (locale / rng / market), plus the `model-access` import that is the
  LLM *augmentation* (`plain-agent` vs `augmented-agent` worlds).
- **`viz/trace-schema.md`** — the *data* spine (`baseagent-trace/v1`): every port emits it, and the
  single D3 template (`viz/index.html`) renders any of them **unchanged**. That is visualization
  "integrated regardless of language" — proven, not asserted: 9 traces (3 models × {Python, C,
  Endo.js}) render in the same viewer.

## The two canonical core anchors (operator directive 2026-08-27)

The framework is anchored on **two** reference cores; the rest are ports of the same spine.

| Anchor | Tier it defines | Why it is canonical | POLA strength |
|---|---|---|---|
| **`endojs/` — Endo.js / SES** | *augmented / confined* tier | a JS subset that compiles to WASM with native object-capability enforcement (`lockdown`/`harden`) — where POLA is a **runtime boundary** | **strongest**: hardened-closure capture is unreachable by any reflection (`census._locale` is `undefined` from outside) |
| **`c/` — bare-metal C** | *plain / efficiency* tier + the C-ABI/FFI seam (Route-C) | opaque handles, no runtime, maximal speed; the seam every native language crosses | discipline + OS/compiler + trust; raw `void*` handles are **forgeable** (the exact ceiling Layer-C OS confinement backstops) |

The runnable **Python reference lives in `../baseagent/`** (not here): it is the pedagogical port and
the in-session test oracle (`pytest tests/`). `rust/`, `cpp/`, `julia/` are additional
ports authored against the same two contracts.

## Status of each port

| Port | Build/run in-session | Emergent results | Notable POLA property |
|---|---|---|---|
| **`../baseagent/` (Python)** | ✅ validated (`pytest`) | Schelling 0.50→0.91 · Sugar 400→235, Gini 0.363 · ZI eff 0.95, mean price 102.1 vs CE 105 | reference semantics; honest ceiling: discipline not boundary |
| **`c/` (canonical)** | ✅ validated (clang, clean) | Schelling 0.52→0.85 · Sugar 400→249, Gini 0.35 · ZI eff 0.96, mean price 106.5 (last period 108.8) vs CE 105 | opaque `void*` endowment; forgeable → Route-C ceiling stated |
| **`endojs/` (canonical)** | ✅ logic validated (node); SES layer **OOB** | Schelling 0.50→0.93 · Sugar 400→241, Gini 0.38 · ZI eff 0.95, mean price 106.0 vs CE 105 | hardened closures (strongest); `lockdown()` authored, `npm i ses` blocked in-session |
| **`rust/`** | ⚙ **OOB** (rustc absent) | expected (literature/Python-mirrored) | endowment = *owned fields*; `own`=move, `borrow`=`&mut` → POLA is **compile-time**, not asserted |
| **`cpp/`** | ⚙ **OOB** (xcrun blocked); `-fsyntax-only` clean on all 3 | expected | RAII: `own`=`unique_ptr`, `borrow`=ref; memory-unsafe → Route-C ceiling |
| **`julia/`** | ⚙ **OOB** (julia absent) | expected | **Route-C-only** (no native wasm component); no native ocap → discipline+trust; numeric hot-loop anchor |

Figures re-measured 2026-10-22 on `fix/api-remediation-2026-10-22` (stacked on `56cbbce2`). Settings: Schelling 30×30,
density 0.8, seed 42, 40 ticks, threshold 0.55 (C's `run.sh` trace path: 0.50, `ports/c/schelling.c`); Sugarscape n=400 on 50×50, seed 42 (Python and Endo.js 150 ticks, C
120); ZI seed 0, 25 periods. Commands: Python in memory (`SchellingModel(width=30, height=30, seed=42).run(40)`,
`SugarscapeModel(n=400, width=50, height=50, seed=42).run(150)`, `baseagent.markets.zi_traders.run_simulation(0, 25)`);
`node ports/endojs/run.mjs` (node v24.22.1); `bash ports/c/run.sh` (Apple clang 17.0.0). Each is internally
deterministic; ports are not expected to match bit for bit (trace-schema rule 5).

**Parity tier of the ZI market's 1.2 options: Python-only.** `period_rules="booked"` (the quiet stop by tradeless
ticks, whatever the book, plus end-of-period booking of late fills) and `llm_membership="substream"` exist only in
`baseagent.markets.zi_traders` and `baseagent.markets.cda.model`. The ports (`c/`, `cpp/`, `rust/`, `julia/`,
`endojs/`), the Wasm demo host (`../wasm/demo/model-hosts.mjs`, `zi` and `cdaWorld`) and
`../experiments/harness/wasm_cda_draw_parity.py` implement the default rules only (stop after `quiescence` tradeless
ticks with an empty book; a fill is booked on its owner's next step). Compare them with Python at the defaults only.
The v15 ports (`*/cda_v15`) run `kevin_cda`, which already books late fills.

"OOB" = operator-out-of-band: the in-session sandbox blocks that toolchain (network / `$HOME` /
xcrun writes), so the source is authored for correctness against the spine + the Python reference,
and the operator's first build is the real check. Each port's `README.md` carries its exact build
command and honest ceilings.

> **Route-W (WASM component) guests are separate, in `../wasm/`** — these are the `augmented-agent`
> world bound to a real `.component.wasm`, not the native ports above. Four exist: Rust, C/C++,
> Endo.js, and now **Python** (`../wasm/python/`, added 2026-09-06). Python's Route-W guest is the
> one **built AND validated in a baseAgent session** (`wasm/scripts/build-python.sh`: componentize-py
> binds the frozen resource imports, `wasm-tools validate` passes, and the Level-2 harness shows
> live/mediated/confined, 4/4). See `../wasm/README.md` and `../wasm/python/BUILD.md`.

## The one invariant every port keeps

An agent is a plain OOP object that reaches the world **only through its endowment** — the
capabilities the model granted at construction. No ambient authority, no model back-reference. An LLM
is not special: it would be **one more capability** (`model-access`), which is the whole point of the
`plain-agent` vs `augmented-agent` split. Every port omits `model-access` (plain agents only, the
build guardrail); the augmented/confined tier (Tracks C/D) is deliberately not built here.

**The `locale` reach bound** (WIT: "can move within it"): from baseAgent 1.1 every port enforces it in the capability
itself: perception and movement radii fixed at mint, a move only to the current cell or an empty candidate cell
(Schelling: within the move radius; Sugarscape and DGA: on the N/S/E/W rays within vision, unwrapped on DGA's bounded
split map), cells validated (ABM audit KF-01).

| Where | Refusal |
|---|---|
| Python `baseagent/space.py`, models | `ValueError` |
| Endo.js `endojs/core/space.mjs`, models | `RangeError` / `TypeError` |
| C `c/schelling.c`, `sugarscape.c`, `dga.c` | return code 0 / -1 out of reach / -2 occupied / -3 off grid or malformed; an API contract only (raw handles are forgeable; Layer-C backstop) |
| C++ `cpp/include/baseagent/space.hpp`, models | `std::out_of_range` / `std::invalid_argument` (abort under `-fno-exceptions`) |
| Rust `rust/src/space.rs`, models | `Result<(), MoveRefused>` (`move_to` changed signature in 1.1; never panics) |
| Julia `julia/src/BaseAgent.jl`, models | `ArgumentError` |
| WASM hosts `../wasm/demo/model-hosts.mjs`, `../wasm/host/host.mjs` | no move, counted host-side (a guest import never throws) |

Each was shown regression-identical under stated arguments (every model, seeds 1, 7, 42, trace and stream modes) and
mutation-tested. In C, C++ and Julia the DGA agent still holds the whole grid, so there the bound is discipline on the
view's API. The WASM in-guest artifacts (`../wasm/wasm-artifacts/inguest/*`, gitignored) embed the pre-1.1 cores
until they are rebuilt; for Route-W guests the host is the enforcer. Python, Endo.js and Julia also offer opt-in
neighbour facets (`expose`); Rust, C and C++ never return neighbour objects. Record:
`Projects/ABMBestPracticesAudit/remediation/2026-10-22-kf01.md`.

Where a language *enforces* that invariant differs, and the table's last column is the honest map of
it: Rust makes it compile-time, Endo.js/SES makes it a runtime boundary, and C/C++/Julia/Python make
it discipline the OS layer (Route-C / Layer-C) has to backstop.
