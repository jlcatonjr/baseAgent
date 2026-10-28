# baseAgent Handbook — Researcher Edition (S)

> **Dated companion (banner added 2026-10-28).** Written August–September 2026; stale facts corrected
> 2026-10-28. The documentation site (`docs_src/`) is authoritative for current versions. See the
> [handbook README](../README.md).

For researchers who know their domain but are **new to both agent-based modeling (ABM) and
object-capability security**. This edition teaches both ideas from first principles and treats the
three classic models as the worked scientific examples. Little code; concepts, intuition, and diagrams.
It is a projection of [`../SKELETON.md`](../SKELETON.md); for implementation detail, follow the links
into the [Reference edition](../reference/).

## What you'll get

- **What an ABM is** and why *emergence* is the point (S2, S4).
- **What "least authority" means** and why it makes models more trustworthy — not less expressive (S3).
- **Three canonical models** (of the six baseAgent now ships) as evidence the approach reproduces textbook science (S4).
- **How the security layers work**, at the level of ideas rather than APIs (S6), and **what each
  actually costs** (S7).

## Contents

| § | Title | File |
|---|---|---|
| S1 | Vision & purpose | [Part I](part-i-what-it-is-and-why.md#S1) |
| S2 · S3 | The base agent · capabilities & endowment | [Part II](part-ii-the-base.md#S2) |
| S4 · S5 | Three canonical models · one framework, many languages | [Part II](part-ii-the-base.md#S4) |
| S6.0–S6.6 | The security layers | [Part III](part-iii-security-the-heart.md#S6.0) |
| S7 · S8 · S9 | What it costs · seeing it run · how each layer secures | [Part IV](part-iv-evidence-and-synthesis.md#S7) |
| S12–S15 | Putting it in production — the proposal, threat model, and honest readiness | [Part VI](part-vi-putting-it-in-production.md#S12) |
| S10 · S11 | Glossary · sources | [Part V](part-v-reference-matter.md#S10) |

**One idea to carry throughout:** an agent can act **only through what it was explicitly given**. In
modeling terms, that means every influence in your model is *declared* — which is as much a
methodological virtue (reproducibility, no hidden channels) as a security one.
