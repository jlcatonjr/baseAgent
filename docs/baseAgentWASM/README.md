# baseAgent — the WASM Architecture

An **exhaustive** handbook on baseAgent's WebAssembly confinement architecture — **(1) why the
framework uses WASM, (2) how each language interfaces with the WIT capability contract, (3) how far
POLA is carried by the WASM boundary, and (4) exactly how far — and no farther — ENDO.js/SES is
necessary to that security**. It is written as **four editions of one book**, each for a different
reader, all projected from a single shared outline so they never disagree on the facts.

> **Companion.** For the non-WASM foundations (ABM, the base agent, endowment, the three canonical
> models, the general security-tier story) see [`../baseAgentForBeginners/`](../baseAgentForBeginners/).
> This handbook is the **authority for WASM-specific facts** and cross-links there rather than
> restating them. Start with [`SKELETON.md`](SKELETON.md) if you are reviewing structure; otherwise
> jump to your edition below.

## The four editions

| Edition | For | How it reads |
|---|---|---|
| [`reference/`](reference/) | the complete picture / maintainers | full depth, precise, every section, all graphs |
| [`for-developers/`](for-developers/) | new to the WASM tier, can code | task-oriented, runnable harness, a guest-authoring / tier-choice guide |
| [`for-researchers/`](for-researchers/) | new to ocap *and* the Component Model | concept-first, teaches sandbox + capability from scratch |
| [`for-everyone/`](for-everyone/) | non-technical | plain-language narrative, the sealed-room analogy, diagrams, no code |

## The central questions this handbook answers

- **Why WASM at all?** A portable, deny-by-default confinement substrate for safely running untrusted,
  LLM-driven agents (W1–W2).
- **How do languages plug in?** Every guest binds the same `wit/baseagent-abm.wit` world through the
  Canonical ABI; C, Rust, and Endo.js/SES are all validated (W3–W8).
- **How much of POLA is WASM?** POLA is a **link-time property of the WIT world + the sandbox** — the
  host mints every capability, the guest can name no un-granted authority (W4, W9).
- **Is ENDO.js irreducibly necessary?** **No** — the WASI-free **C component** delivers POLA via the
  boundary alone; SES/ENDO.js is the **evidence-backed anchor of the strongest *stacked* tier**, now
  with an in-component deny-probe PASS (2026-08-30), but **not a prerequisite for POLA** (W10, W13).

## How this handbook is built (and why the editions agree)

A **single-source, multi-projection** handbook:

```
SKELETON.md  ──▶  reference/   for-developers/   for-researchers/   for-everyone/
(the map:            (same section IDs, same facts, rendered at each edition's depth + voice)
 structure + facts)
```

- **[`SKELETON.md`](SKELETON.md)** — the map. Every section has a stable ID (`W1`…`W17`), its canonical
  facts, the source each rests on, ✅/⚙/🔨/⛔ status, and per-edition depth dials. The single place a
  fact or the structure may change.
- **[`audience-profiles.md`](audience-profiles.md)** — how each edition projects a section (depth +
  Diátaxis mode) and which of the six directed graphs (G1–G6) it renders.
- **[`SOURCES.md`](SOURCES.md)** — provenance: each canonical claim → the repo file it comes from.
- **[`_meta/`](_meta/)** — the machinery that keeps the editions honest:
  [`projection-guide.md`](_meta/projection-guide.md) (the skeleton-first workflow),
  [`scaffold.py`](_meta/scaffold.py) (projects the skeleton into an edition's heading tree),
  [`check-skeleton.py`](_meta/check-skeleton.py) (a conformance gate — fails on drift).

## For maintainers

Every claim is marked ✅/⚙/🔨/⛔ and carries a source — no fabricated facts or numbers (benchmark figures
come from `wasm/bench/` runs; the SES-in-wasm claims from `Projects/CapabilityArchitecture/development/G-validation-evidence.md` and
`serve/deploy/denyprobe/`). The two permanent residuals — **T6** (LLM-endpoint exfiltration, bounded)
and **host-as-TCB** — must never be called "closed"; `scripts/check_no_closed_residual.py` enforces
that. Edit via the skeleton; keep `check-skeleton.py` green.
