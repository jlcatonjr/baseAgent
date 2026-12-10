# baseAgent Handbook — Reference Edition (R)

> **Dated companion (banner added 2026-10-28).** Written August–September 2026; stale facts corrected
> 2026-10-28. The documentation site (`docs_src/`) is authoritative for current versions. See the
> [handbook README](../README.md).

The complete, precise account of the system, at full depth — the edition the other three
([developers](../for-developers/), [researchers](../for-researchers/), [everyone](../for-everyone/))
simplify from. It is a projection of [`../SKELETON.md`](../SKELETON.md); every section here carries its
skeleton ID, and every claim carries a source. Facts are tagged **✅ implemented & validated** or
**⚙ design/proposal, not implemented** — the distinction is load-bearing, and this edition never blurs
it.

## Contents

| Section | Title | File |
|---|---|---|
| S1 | Vision & purpose | [Part I](part-i-what-it-is-and-why.md#S1) |
| S2 | The base agent | [Part II](part-ii-the-base.md#S2) |
| S3 | Capabilities & endowment | [Part II](part-ii-the-base.md#S3) |
| S4 | Three canonical models | [Part II](part-ii-the-base.md#S4) |
| S5 | One framework, many languages | [Part II](part-ii-the-base.md#S5) |
| S6.0 | The security tiers — the spine | [Part III](part-iii-security-the-heart.md#S6.0) |
| S6.1 | Plain native — discipline / compiler | [Part III](part-iii-security-the-heart.md#S6.1) |
| S6.2 | SES in-realm | [Part III](part-iii-security-the-heart.md#S6.2) |
| S6.3 | The WASM sandbox + Component Model + WIT | [Part III](part-iii-security-the-heart.md#S6.3) |
| S6.4 | Endo.js/SES inside wasm | [Part III](part-iii-security-the-heart.md#S6.4) |
| S6.5 | The policy / caveat layer | [Part III](part-iii-security-the-heart.md#S6.5) |
| S6.6 | The model-access seam | [Part III](part-iii-security-the-heart.md#S6.6) |
| S7 | What confinement costs | [Part IV](part-iv-evidence-and-synthesis.md#S7) |
| S8 | Seeing it run | [Part IV](part-iv-evidence-and-synthesis.md#S8) |
| S9 | How each layer promotes security | [Part IV](part-iv-evidence-and-synthesis.md#S9) |
| S12 | The deployment proposal & why it fits | [Part VI](part-vi-putting-it-in-production.md#S12) |
| S13 | The server threat model | [Part VI](part-vi-putting-it-in-production.md#S13) |
| S14 | Production readiness: built vs build-out; residuals | [Part VI](part-vi-putting-it-in-production.md#S14) |
| S15 | Reference deployment architecture & roadmap | [Part VI](part-vi-putting-it-in-production.md#S15) |
| S10 | Glossary | [Part V](part-v-reference-matter.md#S10) |
| S11 | Sources & further reading | [Part V](part-v-reference-matter.md#S11) |

**The one invariant, up front:** an agent reaches the world **only through its endowment** — the
capabilities the model granted it. Everything else in this book is a consequence of that sentence.
