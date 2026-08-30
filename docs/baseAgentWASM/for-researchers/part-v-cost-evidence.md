# Part V — Cost & evidence

## What the WASM boundary costs (measured)  ✅ {#W14}
<!-- dial: S=Core — render per audience-profiles.md; do not add facts not in SKELETON W14 -->
<!-- canonical facts to project:
  1. Measured this session (this machine; **ratios are structural**, absolute ns vary by host, from
  2. With **real compute in the guest**, native wasm runs **~2.45 ns/iter** vs JS-in-wasm **~136 ns/iter**
  3. **The lesson:** you **don't pay for confinement** (in-realm SES is ~free); you **pay for the wasm
  4. The ~12× and ~176× are the **Component-Model boundary tax** (handle acquire/borrow/drop + the `ask`
-->

Security is never free, and a scientist will rightly ask: *what does this boundary cost per
agent per tick?* The benchmark battery answers with measured numbers (every figure below comes
from running `wasm/bench/`, never from memory; absolute nanoseconds vary by machine, but the
**ratios are structural**).

**Actuator throughput** — a thin per-step action, so the cost is almost entirely boundary tax:

| Tier | ns/step | relative | what it buys |
|---|---|---|---|
| Plain JS framework (no hardening) | 2,766 | ×1.00 | discipline only |
| **SES lockdown, no WASM** | 2,792 | **×1.01** | in-realm hardening |
| **C / Rust WASM component** | — | **~×12** | VM sandbox + WIT |
| **SES-in-wasm component** | 488,100 | **×176.5** | hardened JS engine inside the VM |

**In-guest compute** — real work in the guest, so the *language* shows through:

| Engine | ns/iter | relative |
|---|---|---|
| **C wasm** | **2.45** | ×1.00 |
| **Endo.js/SES wasm** | **136.6** | **×55.9** |

Four lessons follow, and they are the ones worth carrying into a modelling decision:

1. **You don't pay for confinement.** In-realm SES is ~1% over plain — frozen objects run at
   plain-object speed. Hardening code you already trust is essentially free.
2. **You pay for the *WASM boundary*.** C and Rust land within ~1% of each other and both ~12×
   the in-realm baseline — the Component-Model boundary tax (acquire/borrow/drop a handle, plus
   the `ask` round-trip), paid **per augmented agent per tick**. Because a thin actuator step is
   *all* boundary, **C ≈ Rust**: the language barely shows.
3. **SES-in-wasm is the most expensive** at ~176× — a whole hardened JS engine per step inside
   the VM — the price of the belt-and-suspenders tier (W10).
4. **The language *is* measurable once real work leaves the host:** native WASM at ~2.45 ns/iter
   vs JS-in-wasm at ~136 ns/iter (~56×). The actuator benchmark hides this; the compute
   benchmark reveals it.

So the tier choice — "how much do I trust this code?" — now has a price tag: ~free to harden
code you wrote, ~12× to put OS-grade isolation around untrusted or native code, ~176× to stack
both around untrusted JavaScript. **And only augmented agents pay any of it** (W1) — a
population of plain agents costs nothing extra.

## Seeing it run / reproducing the evidence  ✅ {#W15}
<!-- dial: S=Light — render per audience-profiles.md; do not add facts not in SKELETON W15 -->
<!-- canonical facts to project:
  1. **In-session (no build needed):** `node wasm/harness/run.mjs` (host + mediation + hostile-guest
  2. **On a built artifact (operator, Level 2):** `node wasm/harness/run-component.mjs
  3. **The build is operator-OOB.** No wasm builders in-session (no `cargo`/`rustc`, no clang `wasm32`
-->

**Gist.** You can watch much of this run without building anything. `node wasm/harness/run.mjs`
exercises the host, mediation, and hostile-guest confinement against a stand-in guest (all
PASS); `node wasm/endojs/run-conformance.mjs` runs the real framework-backed JavaScript guest
(7/7); and `node wasm/endojs/deny-probe.mjs` shows three escape attempts BLOCKED under SES and
*leaking* on a plain baseline — the leak is the point, because it proves the probes are real
attacks. On a built artifact (the operator's job), `node wasm/harness/run-component.mjs …`
drives a real C component through the same harness, and `bash wasm/scripts/run-all.sh` runs the
full battery. The honest caveat: **the build itself is out-of-band** — there are no WASM
compilers in-session, so every claim about a real `.wasm` is the operator's, produced from each
guest's `BUILD.md` and checked by this harness; what is validated in-session is the host/harness
logic (plus the C component, built independently end-to-end). Reproduction commands and the
honest ceiling in full are in
[the reference edition](../reference/part-v-cost-evidence.md#W15).
