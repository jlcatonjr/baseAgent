# baseAgent Handbook — Developer Edition (D)

> **Dated companion (banner added 2026-10-28).** Written August–September 2026; stale facts corrected
> 2026-10-28. The documentation site (`docs_src/`) is authoritative for current versions. See the
> [handbook README](../README.md).

For programmers new to baseAgent who want to **run it, read it, and build on it**. Task-oriented and
code-forward; where you want the complete account, each section links to the
[Reference edition](../reference/). Projection of [`../SKELETON.md`](../SKELETON.md).

## 60-second quickstart

```bash
# 1. run the reference core + the three models (46 tests, ~2s)
pytest tests/

# 2. watch a model run live under SES lockdown, in the browser
python3 -m http.server            # from the repo root
# open http://localhost:8000/viz/  → pick a model → play

# 3. feel the confinement cost trade (measured, on your machine)
node wasm/bench/bench.mjs          # actuator throughput across the tiers
node wasm/bench/bench-compute.mjs  # raw in-guest compute
```

## Contents

| § | Title | File |
|---|---|---|
| S1 | Vision & purpose | [Part I](part-i-what-it-is-and-why.md#S1) |
| S2 · S3 | The base agent · capabilities & endowment | [Part II](part-ii-the-base.md#S2) |
| S4 · S5 | Three canonical models · one framework, many languages | [Part II](part-ii-the-base.md#S4) |
| S6.0–S6.6 | The security tiers (+ a tier-choice guide) | [Part III](part-iii-security-the-heart.md#S6.0) |
| S7 · S8 · S9 | What it costs · running it · how each layer secures | [Part IV](part-iv-evidence-and-synthesis.md#S7) |
| S12–S15 | **Putting it in production** — proposal, threat model, readiness, deployment | [Part VI](part-vi-putting-it-in-production.md#S12) |
| S10 · S11 | Glossary · sources | [Part V](part-v-reference-matter.md#S10) |

**The one rule to hold onto:** an agent reaches the world **only through its endowment**. If you
internalize that, the API and the security model are both obvious.
