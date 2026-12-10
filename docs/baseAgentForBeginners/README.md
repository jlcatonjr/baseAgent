# baseAgent for Beginners

> **Dated companion (banner added 2026-10-28).** This handbook is a long-form companion written in
> August–September 2026. Its stale facts (model count, WIT interface and world counts) were corrected on
> 2026-10-28; other figures (test counts, versions, benchmark results) are as of writing. For current
> versions and behaviour, the documentation site (`docs_src/`) is authoritative.

A handbook that explains **(1) what the baseAgent system is for** and **(2) how its layers work and
promote security** — written as **four editions of one book**, each for a different reader, all
projected from a single shared outline so they never disagree on the facts.

> **Status:** the outline (skeleton) is set and **all four editions are written from it** and pass the
> conformance check. If you are reviewing the structure, start with [`SKELETON.md`](SKELETON.md) — the
> map everything else follows; otherwise jump straight to your edition below.

## The four editions

| Edition | For | How it reads |
|---|---|---|
| [`reference/`](reference/) | the complete picture / maintainers | full depth, precise, every section |
| [`for-developers/`](for-developers/) | new to the system, can code | task-oriented, runnable, a tier-choice guide |
| [`for-researchers/`](for-researchers/) | new to ABM *and* object-capabilities | concept-first, teaches both from scratch |
| [`for-everyone/`](for-everyone/) | non-technical | plain-language narrative, diagrams, no code |

Pick the one that fits you; each links into `reference/` where you want more depth.

## How this handbook is built (and why the editions agree)

This is a **single-source, multi-projection** handbook:

```
SKELETON.md  ──▶  reference/   for-developers/   for-researchers/   for-everyone/
(the map:            (same section IDs, same facts, rendered at each edition's depth + voice)
 structure + facts)
```

- **[`SKELETON.md`](SKELETON.md)** — the map. Every section has a stable ID (`S1`, `S6.4`), the
  **canonical facts** it asserts, the **source** each fact rests on, and a per-edition **depth dial**.
  This is the single place a fact or the structure may change.
- **[`audience-profiles.md`](audience-profiles.md)** — *how* each edition projects a section (depth +
  Diátaxis mode), grounded in established technical-writing method.
- **[`SOURCES.md`](SOURCES.md)** — provenance: each canonical claim → the repo file it comes from.
- **[`_meta/`](_meta/)** — the machinery that keeps the editions honest:
  - [`projection-guide.md`](_meta/projection-guide.md) — the **skeleton-first edit workflow**
    (change the map first, then re-project into each edition).
  - [`scaffold.py`](_meta/scaffold.py) — projects the skeleton into an edition's heading tree (the
    mechanical "import").
  - [`check-skeleton.py`](_meta/check-skeleton.py) — a conformance gate: fails if any edition drifts
    from the map (missing/extra/reordered sections). Run it before committing edits.

The upshot: a fact is stated **once**, in the skeleton, and every edition renders that same fact at its
own depth. You cannot fix a claim in one book and forget the others — the workflow and the checker make
the skeleton the thing you edit.

## What the handbook covers (the section map at a glance)

Vision & purpose · the base agent · capabilities & endowment · three canonical models · one framework across
languages · **the security tiers** (native → SES-in-realm → wasm sandbox+WIT → SES-in-wasm → the
policy/caveat layer → the model-access seam) · what confinement costs (measured) · seeing it run · a
synthesis of *how each layer promotes security* · glossary · sources. Full detail in
[`SKELETON.md`](SKELETON.md).

## For maintainers

Every claim is marked ✅ *implemented & validated in-session* or ⚙ *design/proposal, not implemented*,
and carries a source — no fabricated facts or numbers (benchmark figures come from `wasm/bench/` runs).
Edit via the skeleton; keep `check-skeleton.py` green.
