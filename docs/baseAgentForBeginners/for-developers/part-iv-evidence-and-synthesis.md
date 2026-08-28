# Part IV — Evidence and synthesis

## What confinement costs {#S7}

Run it yourself — `node wasm/bench/bench.mjs` (all figures measured, never guessed):

| engine | ns/agent-step | rel |
|---|---:|---:|
| Endo.js framework (pure JS, no lockdown) | 2,766 | ×1.00 |
| Endo.js framework + **SES lockdown** | 2,792 | **×1.01** |
| C wasm component | 34,171 | ×12.4 |
| Rust wasm component | 34,979 | ×12.7 |
| Endo.js/SES wasm component | 488,100 | ×176.5 |

And `node wasm/bench/bench-compute.mjs` (work moved *into* the guest): C/Rust wasm **~2.45 ns/iter** vs
JS-in-wasm **~136.6 ns/iter** (~56×).

Takeaways for your architecture decisions:

1. **SES lockdown ≈ free (~1%)** — hardening JS you author costs nothing measurable.
2. **The wasm boundary is the ~12× line** — pay it to contain untrusted/native code. A thin actuator
   step is all boundary, so **C ≈ Rust**; the language only shows up once real compute is in the guest.
3. **Don't pay for confinement you don't need.** Match the tier to the code's trust level (S6.0 guide).

Absolute ns vary by machine; the **ratios are structural**. See
[`wasm/bench/README.md`](../../../wasm/bench/README.md).

## Seeing it run {#S8}

```bash
python3 -m http.server        # repo root
# open http://localhost:8000/viz/  → pick a model → play
```

The viewer builds a model with the Endo.js port, steps it **under SES `lockdown()`**, and renders each
tick. Note the confinement in action: **the model never touches the DOM** — it computes, the trusted
host renders — so a sandboxed model has zero DOM authority. It also records a downloadable
`baseagent-trace/v1`. Detail: [`viz/README.md`](../../../viz/README.md).

## How each layer promotes security {#S9}

| Layer | Adds | Defends against | Ceiling |
|---|---|---|---|
| Endowment / no ambient authority | grant-only authority | reaching un-granted authority | as strong as the tier |
| Attenuation | minimal handles | over-broad authority | your capability design |
| Native (S6.1) | cheap least-authority; Rust compile-time | over-reach in trusted code | not a runtime boundary (Py/C) |
| SES in-realm (S6.2) | tamper-proof caps, ~free | JS tampering with its caps | JS in one realm only |
| WASM + WIT (S6.3) | OS-grade isolation + typed authority | untrusted/native code | ~12× tax |
| SES-in-wasm (S6.4) | both stacked | hostile guest + in-guest code | ~176×; deny-probe ⏳ |
| Caveat layer (S6.5) | attenuation/revocation of delegated authority — **enforcement ✅ built** | over-broad/stale delegation | portable token engine ⚙ |
| model-access mediation (S6.6) | complete mediation; output is data | untrusted LLM overreach | host policy is trust root |

**The engineering summary:** endowment + attenuation make least authority the default in *every* tier;
the tiers then buy stronger enforcement (free → ~1% → ~12×). Choose per the code's trust level, not the
model's imagination. Fuller synthesis: [Reference S9](../reference/part-iv-evidence-and-synthesis.md#S9).
