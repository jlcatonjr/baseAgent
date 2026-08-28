# Part IV — Evidence and synthesis

## What confinement costs {#S7}

The layers are not just conceptual — their costs are measured, so "which layer" is a quantified choice.
Relative to an unconfined run of the same model:

| Layer | Relative cost per agent-step |
|---|---|
| Plain (discipline) | ×1.0 (baseline) |
| **SES hardening (in-realm)** | **×1.01 — ~1%, essentially free** |
| WASM sandbox (C or Rust) | ~×12 |
| Hardened JS inside WASM | ~×176 |

Two findings a modeler should take away:

1. **A genuine security boundary can be nearly free** (SES, ~1%) — you are not forced to choose between
   rigor and speed for JavaScript agents.
2. **The expensive part is the sandbox boundary** (~12×), not "confinement" in the abstract. You pay it
   only for agents whose code you don't trust — and, because that boundary dominates, C and Rust agents
   run at essentially the same speed there.

These come from a reproducible benchmark; absolute times vary by machine but the *ratios* are stable.
Detail: [Reference S7](../reference/part-iv-evidence-and-synthesis.md#S7).

## Seeing it run {#S8}

The framework runs live in a browser: a model is built, stepped **under SES hardening**, and drawn tick
by tick, so you can watch segregation form, a population settle at carrying capacity, or trade prices
converge. Tellingly, the model code **never touches the display** — it only computes; a trusted host
draws it — so the confinement holds even on screen. You can open it locally (`python3 -m http.server`,
then `/viz/`) and download the run as data. Detail:
[Reference S8](../reference/part-iv-evidence-and-synthesis.md#S8).

## How each layer promotes security {#S9}

| Layer | What it adds | What it prevents |
|---|---|---|
| Declared endowment (all layers) | every influence is an explicit, granted channel | hidden couplings; reaching un-granted authority |
| Attenuation | each channel exposes the minimum | a decision secretly depending on more than declared |
| Native discipline / compiler | cheap; Rust makes it a compile-time guarantee | accidental over-reach in trusted code |
| SES hardening | tamper-proof channels, ~free | JavaScript prying open or forging a capability |
| WASM sandbox | a sealed room + typed least authority | untrusted/native code reaching the host |
| Hardened JS in WASM | both at once | a hostile agent *and* hostile code inside it |
| Conditions/expiry on grants | narrow + revoke delegated authority | over-broad or stale delegation |
| LLM mediation | model output is data; every request checked | an untrusted model reaching past the endowment |

The unifying point for a researcher: **the model's structure carries the guarantees.** Declaring
narrow, explicit channels makes least authority the default — which is simultaneously a security
property and a reproducibility property — and the layers simply enforce it at whatever strength the
agent's trust level requires. Fuller synthesis:
[Reference S9](../reference/part-iv-evidence-and-synthesis.md#S9).
