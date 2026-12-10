# Part IV — Evidence and synthesis

## What confinement costs {#S7}

The tiers of Part III are not just a taxonomy — their costs are **measured**, so the choice of tier is a
quantified trade, not a guess. The battery lives in [`wasm/bench/`](../../../wasm/bench/) and runs the
real jco-transpiled components through the shared host; every figure below comes from a run, **never
from memory**.

**Throughput — the same Schelling step across the tiers** (`node wasm/bench/bench.mjs`):

| engine | ns/agent-step | relative | boundary |
|---|---:|---:|---|
| Endo.js framework (pure JS, no lockdown) | 2,766 | ×1.00 | none (discipline) |
| **Endo.js framework + SES lockdown** | **2,792** | **×1.01** | in-realm ocap (harden) |
| C wasm component | 34,171 | ×12.4 | wasm Component-Model |
| Rust wasm component | 34,979 | ×12.7 | wasm Component-Model |
| Endo.js/SES wasm component | 488,100 | ×176.5 | JS engine inside wasm |

**In-guest compute — raw work moved *into* the guest** (`node wasm/bench/bench-compute.mjs`): a 32-bit
integer-mix loop runs at **~2.45 ns/iter** in C wasm and Rust wasm (within ~2% of each other) versus
**~136.6 ns/iter** for the JS-in-wasm engine (~56× slower).

Three conclusions the numbers force:

1. **SES confinement is nearly free (~1%).** A real ocap boundary *within a JS realm* costs almost
   nothing — frozen/hardened objects run at plain-object speed.
2. **The wasm boundary is the expensive one (~12×).** That is the Component-Model tax paid per agent per
   tick. Since a thin actuator step is *all* boundary, **C ≈ Rust** — the language is invisible until
   real work moves into the guest (then native wasm beats JS-in-wasm ~56×).
3. **You don't pay for confinement — you pay for the wasm boundary.** In-realm SES is ~free; wasm buys
   OS-grade isolation of untrusted/native code, at ~12× per crossing.

> **Honest note on the numbers.** These were measured on one machine; absolute nanoseconds vary by host.
> The **ratios are structural** and reproduce: run `node wasm/bench/bench.mjs` yourself. See
> [`wasm/bench/README.md`](../../../wasm/bench/README.md).

## Seeing it run {#S8}

The system is not a slide deck; it runs, live, in a browser. The viewer
([`viz/README.md`](../../../viz/README.md)) builds a model with the **Endo.js port**, steps it **under
SES `lockdown()`**, draws each tick to a canvas + live charts, and records a downloadable
`baseagent-trace/v1`.

The security claim is visible here too: **the model never touches the DOM.** It computes; the trusted
host renders. So the confined tier holds even in the browser — the sandboxed model has *zero* DOM
authority, which is stronger than handing it scoped DOM functions.

**Hands-on:** serve the repo root and open the viewer.

```bash
python3 -m http.server        # from the repo root
# open http://localhost:8000/viz/  → pick a model → play
```

You can also feel Part III's cost trade directly: `node wasm/bench/bench.mjs` prints the table in S7 on
your own machine; the modeling-core subset — `pytest tests/test_core.py tests/test_schelling.py tests/test_sugarscape.py tests/test_zi_traders.py tests/test_augment.py tests/test_augment_edge.py tests/test_caveat.py` (46 tests) — runs in ~2 seconds. (A bare `pytest tests/` now collects the whole repo suite, ~600+ tests across app/production tiers, not just these 46.)

## How each layer promotes security {#S9}

Pulling Parts II–III together — for each layer, *the property it adds*, *what it defends against*, and
its *honest ceiling*:

| Layer | Security property it adds | Defends against | Honest ceiling |
|---|---|---|---|
| **Endowment / no ambient authority** (all tiers) | authority is grant-only and by-name | an agent reaching authority it was never given | only as strong as the tier enforcing it |
| **Attenuation** (capability design) | each handle exposes the *minimum* operations | over-broad authority (e.g. seeing the whole grid / order book) | correctness of the capability's design |
| **Discipline / compiler** (S6.1 native) | cheap least-authority; on Rust, a compile-time guarantee | accidental over-reach in *trusted* code | not a runtime boundary (Python); forgeable handles (C) |
| **SES in-realm** (S6.2) | unforgeable, tamper-proof ocap handles, ~free | JS you author tampering with its own capabilities | confines JS in one realm, not native/hostile code |
| **WASM sandbox + WIT** (S6.3) | OS-grade isolation + typed least authority | untrusted/native guest code reaching the host | ~12× boundary tax |
| **SES inside wasm** (S6.4) | both boundaries stacked | a hostile guest *and* hostile in-guest code | ~176× cost; in-wasm deny-probe ✅ shown in-component (PASS, 2026-08-30) — well-formed evidence, not total-containment proof |
| **Policy / caveat layer** (S6.5) | attenuation + revocation of *delegated* authority — **enforcement logic ✅ implemented & tested** (`augment/`) | over-broad or stale delegated authority | portable Biscuit/Datalog token engine + termination proof ⚙ design-only |
| **model-access mediation** (S6.6) | complete mediation of the LLM — output is data; every `ask` checked | an untrusted LLM reaching anything beyond its endowment | the host policy is the trust root; strongest boundary's deny-probe ✅ shown in-component (PASS, 2026-08-30) |

The shape of the whole: **put the guarantee in the structure, and choose the enforcement strength by
trust.** Endowment + attenuation make least authority the *default* in every tier; the tiers then buy
progressively stronger enforcement — from free (discipline) to nearly free (SES) to ~12× (wasm) — and
you pay only for what the *code's* trust level requires, never for what the *model* imagines it needs.

**Sources.** consolidates S2–S7: `wasm/bench/README.md`; `viz/README.md`; `augment/`;
`development/G-validation-evidence.md`; docs 01/03/04/05/06/07/08.
