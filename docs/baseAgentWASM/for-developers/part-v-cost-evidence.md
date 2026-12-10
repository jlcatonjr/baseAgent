# Part V — Cost & evidence

## What the WASM boundary costs (measured)  ✅ {#W14}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W14 -->
<!-- canonical facts to project:
  1. Measured this session (this machine; **ratios are structural**, absolute ns vary by host, from
  2. With **real compute in the guest**, native wasm runs **~2.45 ns/iter** vs JS-in-wasm **~136 ns/iter**
  3. **The lesson:** you **don't pay for confinement** (in-realm SES is ~free); you **pay for the wasm
  4. The ~12× and ~176× are the **Component-Model boundary tax** (handle acquire/borrow/drop + the `ask`
-->

Every figure comes from running the benchmark battery, **never from memory**
([`../../../wasm/bench/README.md`](../../../wasm/bench/README.md)). Absolute nanoseconds vary by host; **the
ratios are structural.**

**Actuator throughput** (`node wasm/bench/bench.mjs` — a thin per-step actuator, so cost is almost all
boundary tax):

| Framework | ns/step | relative | confinement |
|---|---|---|---|
| Endo.js framework (pure JS, no lockdown) | 2,766 | ×1.00 | discipline only |
| **Endo.js + SES lockdown (no wasm)** | 2,792 | **×1.01** | in-realm ocap (harden) |
| C / Rust wasm component | — | **~×12** | VM sandbox + WIT |
| Endo.js/SES wasm component | 488,100 | **×176.5** | JS engine inside wasm |

**In-guest compute** (`node wasm/bench/bench-compute.mjs` — real work in the guest, so the *language*
shows):

| Engine | ns/iter | relative |
|---|---|---|
| **C wasm** | **2.45** | ×1.00 |
| Endo.js/SES wasm | **136.6** | **×55.9** |

Four things follow:

1. **You don't pay for confinement.** In-realm SES is **~1%** over plain — frozen objects run at
   plain-object speed under V8. The ocap boundary in a single realm is essentially free.
2. **You pay for the *wasm boundary*.** C and Rust are within ~1% of each other and both ~**12×** the
   in-realm baseline — the Component-Model **boundary tax** (handle acquire/borrow/drop + the `ask`
   round-trip), paid **per augmented agent per tick**. Because a thin actuator step is *all* boundary,
   **C ≈ Rust** — the language barely shows.
3. **SES-in-wasm is the highest** at **~176×** — a whole hardened JS engine per step inside the VM, the
   price of the belt-and-suspenders tier (W10).
4. **The language *is* measurable once work leaves the host:** native wasm ~2.45 ns/iter vs JS-in-wasm
   ~136 ns/iter (**~56×**). The actuator benchmark hides this; the compute benchmark reveals it.

**The lesson, quantified:** the tier choice is "how much do I trust this code?", now with a price tag —
~free for in-realm hardening of code you wrote, **~12×** to put OS-grade isolation around untrusted or
native code, **~176×** to stack both around untrusted JavaScript. And **only augmented agents pay any of
it** (W1).

## Seeing it run / reproducing the evidence  ✅ {#W15}
<!-- dial: D=Full — render per audience-profiles.md; do not add facts not in SKELETON W15 -->
<!-- canonical facts to project:
  1. **In-session (no build needed):** `node wasm/harness/run.mjs` (host + mediation + hostile-guest
  2. **On a built artifact (operator, Level 2):** `node wasm/harness/run-component.mjs
  3. **The build is operator-OOB.** No wasm builders in-session (no `cargo`/`rustc`, no clang `wasm32`
-->

**In-session (no build needed) — run these now:**

```bash
node wasm/harness/run.mjs               # host + mediation + hostile-guest confinement — all PASS (mock guest)
node wasm/endojs/run-conformance.mjs    # real framework-backed Endo.js guest — 7/7 PASS
node wasm/endojs/deny-probe.mjs         # 3 escapes BLOCKED under node SES; LEAK on the plain baseline
```

The deny-probe's plain-baseline **LEAK** is the point: it proves the probes are *real* attacks, so the
lockdown "BLOCKED" results are meaningful.

**On a built artifact (operator, Level 2):**

```bash
node wasm/harness/run-component.mjs wasm/wasm-artifacts/ccpp-augmented-transpiled   # real C component
bash wasm/scripts/run-all.sh                                                        # the full battery
```

**The build is operator-OOB.** There are **no wasm builders in-session** — no `cargo`/`rustc`, no clang
`wasm32` target, no `wasm-tools`/`jco`. So every "the guest compiles / runs / is confined" claim on a real
`.wasm` is the **operator's**, produced by each guest's `BUILD.md`
([`../../../wasm/ccpp/BUILD.md`](../../../wasm/ccpp/BUILD.md),
[`../../../wasm/rust/BUILD.md`](../../../wasm/rust/BUILD.md),
[`../../../wasm/endojs/BUILD.md`](../../../wasm/endojs/BUILD.md)) and checked by this harness. What is
validated **in-session** is the **host + harness logic** (against the mock guest) and WIT well-formedness —
**plus the C component**, which the authoring side independently built, validated, and ran end-to-end with
the same result.
