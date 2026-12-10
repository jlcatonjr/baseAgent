# Audience Profiles — how each edition projects the skeleton

> This file defines **how to project** a skeleton section into each edition. `SKELETON.md` fixes
> *what* a section asserts (the canonical facts) and *where* it sits (the stable ID). This file fixes
> *how deep* and *in what voice* each edition renders it. Together they guarantee: the same fact,
> in the same section, adapted — never a different fact.

## The projection principle

```
SKELETON.md  ─────────────▶  Edition R / D / S / E
(facts + structure,          (same facts, same section IDs,
 one source of truth)         rendered at this edition's depth + mode)
```

An edition may render a section at a shallower depth, in a different Diátaxis mode, with or without
code — but it may **not** assert a fact the skeleton does not carry, drop a section the skeleton
defines, or reorder the spine. `_meta/check-skeleton.py` enforces the structural half of that rule.

## The method we adapt on

We use two established technical-communication ideas so the differences between editions are
principled, not arbitrary:

1. **Diátaxis** — four documentation modes, each serving a different reader need:
   - **Tutorial** (learning-oriented): a guided first experience; the reader *does*, hand-held.
   - **How-to** (task-oriented): a recipe to reach a goal the reader already has.
   - **Reference** (information-oriented): complete, precise, look-up-able; describes the machinery.
   - **Explanation** (understanding-oriented): narrative and reasoning; *why* it is built this way.
   A section can be written in any mode; the *same fact* reads very differently as a tutorial step vs
   a reference entry vs an explanation. Each edition below has a dominant mode-mix.

2. **Progressive disclosure / cognitive-load management** — novices get the minimum that is true and
   useful first, with depth deferred behind a link; experts get completeness up front. This sets the
   *depth dial* (below), not just the mode.

## The depth dial (used in SKELETON.md per-section overrides)

Each edition treats each section at one of four depths. Defaults come from the edition profile;
`SKELETON.md` may override per section (e.g. a deeply technical section is `Skip` for **E**).

| Dial | Meaning |
|---|---|
| **Full** | every canonical fact in the section, elaborated, with mechanism |
| **Core** | the load-bearing facts only; secondary detail linked to Edition R |
| **Light** | one-paragraph gist + analogy/diagram; no mechanism |
| **Skip** | omitted in this edition (a cross-reference line may remain) |

## The four editions

### Edition R — `reference/` — "the complete picture"
- **Reader:** a maintainer or a thorough reader who wants the whole system, precisely.
- **Assumes:** comfort with software concepts; willingness to read.
- **Diátaxis mix:** **Reference + Explanation** (complete + reasoned). Some tutorial where hands-on.
- **Default depth:** **Full** on every section.
- **Format:** precise prose, code excerpts with `file:line` refs, tables, all diagrams, honest ceilings
  stated for every claim (implemented vs design-only).
- **Role:** the projection closest to the skeleton; the other three link *into* it for depth.

### Edition D — `for-developers/` — "new to the system, can code"
- **Reader:** a programmer who will read code, run commands, and possibly build on the framework.
- **Assumes:** general programming literacy; not ABM or object-capability background.
- **Diátaxis mix:** **How-to + Reference + Tutorial** (goals, recipes, a guided first run).
- **Default depth:** **Core→Full** on mechanism; **Light** on motivation/history.
- **Format:** runnable snippets (`pytest`, `node wasm/bench/bench.mjs`, open `/viz/`), `file:line`
  pointers, a **tier-choice guide** ("which confinement do I want, and what does it cost"), some
  diagrams. Hands-on: all three moments.

### Edition S — `for-researchers/` — "new to ABM *and* object-capabilities"
- **Reader:** a modeler/scientist who knows their domain but neither ABM engineering nor ocap security.
- **Assumes:** research literacy; little/no systems-security or component-model background.
- **Diátaxis mix:** **Explanation + Tutorial** (build understanding, then a guided model run).
- **Default depth:** **Core**, concept-first — teach ABM (agents/step/scheduler/emergence) and ocap
  (capability/POLA/attenuation) from scratch before using the terms.
- **Format:** worked intuition, the three models as scientific examples, minimal code (results over
  implementation), diagrams. Hands-on: the viz (watch emergence + capabilities), not the build tools.

### Edition E — `for-everyone/` — "non-technical"
- **Reader:** a stakeholder, manager, or curious reader with no coding background.
- **Assumes:** nothing technical.
- **Diátaxis mix:** **Explanation only** (narrative + analogy).
- **Default depth:** **Light**; several deeply technical sections are **Skip** (see skeleton dials).
- **Format:** plain language, a consistent running analogy (keys / rooms / sealed sandboxes), diagrams
  leaned on heavily, zero code, zero commands. The security story told as a narrative, not a spec.

## Depth-by-edition default matrix (per-section overrides live in SKELETON.md)

| Section theme | R | D | S | E |
|---|---|---|---|---|
| Vision & purpose (S1) | Full | Core | Full | Light |
| Base agent & endowment (S2–S3) | Full | Full | Core | Light |
| The three models (S4) | Full | Core | Full | Light |
| Contracts & ports (S5) | Full | Core | Core | Light |
| Security tiers (S6) | Full | Full | Core | Light (Skip the deepest sub-parts) |
| What confinement costs (S7) | Full | Full | Core | Light |
| Seeing it run (S8) | Full | Full | Core | Skip |
| How each layer secures (S9) | Full | Core | Core | Light |
| Glossary (S10) | Full | Core | Full | Light |
| Sources (S11) | Full | Core | Light | Skip |

## Sources

- Diátaxis framework — the four documentation modes and the acquisition/application ×
  action/cognition axes: <https://diataxis.fr/> (see also the "in five minutes" start page).
- Progressive disclosure / managing novice cognitive load is a long-standing technical-communication
  and UX principle; applied here as the depth dial rather than cited to one source.
