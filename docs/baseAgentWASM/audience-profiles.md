# Audience Profiles — how each edition projects the WASM skeleton

> This file defines **how to project** a skeleton section into each edition. `SKELETON.md` fixes *what*
> a section asserts (the canonical facts) and *where* it sits (the stable `W…` ID). This file fixes
> *how deep* and *in what voice* each edition renders it. Together they guarantee: the same fact, in
> the same section, adapted — never a different fact. (Method mirrors the companion handbook
> `../baseAgentForBeginners/audience-profiles.md`; content is WASM-specific.)

## The projection principle

```
SKELETON.md  ─────────────▶  Edition R / D / S / E
(facts + structure,          (same facts, same section IDs,
 one source of truth)         rendered at this edition's depth + mode)
```

An edition may render a section at a shallower depth, in a different Diátaxis mode, with or without
code — but it may **not** assert a fact the skeleton does not carry, drop a section the skeleton
defines, or reorder the spine. `_meta/check-skeleton.py` enforces the structural half of that rule.

## Method

1. **Diátaxis** — four documentation modes: **Tutorial** (learning), **How-to** (task), **Reference**
   (information), **Explanation** (understanding). Each edition has a dominant mode-mix.
2. **Progressive disclosure** — novices get the minimum that is true and useful first, depth deferred
   behind a link; experts get completeness up front. This sets the *depth dial*.

## Directed graphs (operator decision D3)

Because this handbook's subject is an architecture, editions **lean on directed graphs** (mermaid). The
six recurring graphs are G1–G6 (see `SKELETON.md` front matter). Rendering by edition:

| Graph | R | D | S | E |
|---|---|---|---|---|
| G1 WASM layering (core ⊂ +WASI ⊂ +Component-Model/WIT) | ✓ | ✓ | ✓ | ✓ (simplified) |
| G2 `augmented-agent` world data-flow (imports → accessors → mediated backend) | ✓ | ✓ | ✓ | ✓ (as "keys/rooms") |
| G3 WASM among baseAgent components | ✓ | ✓ | ✓ | ✓ |
| G4 two-level validation pipeline | ✓ | ✓ | — | — |
| G5 security-tier stack | ✓ | ✓ | ✓ | ✓ |
| G6 trust boundary / TCB (adversary, guest, host, backend, egress, residuals) | ✓ | ✓ | ✓ (light) | ✓ (light) |

Graphs restate skeleton facts visually; they must not introduce a fact the skeleton lacks.

## The depth dial

| Dial | Meaning |
|---|---|
| **Full** | every canonical fact in the section, elaborated, with mechanism |
| **Core** | the load-bearing facts only; secondary detail linked to Edition R |
| **Light** | one-paragraph gist + analogy/diagram; no mechanism |
| **Skip** | omitted in this edition (a cross-reference line may remain) |

## The four editions

### Edition R — `reference/` — "the complete WASM picture"
- **Reader:** a maintainer / thorough reader who wants the whole WASM architecture, precisely.
- **Diátaxis mix:** Reference + Explanation; some tutorial where hands-on.
- **Default depth:** **Full** on every section.
- **Format:** precise prose, code/WIT excerpts with `file:line` refs, all six graphs, tables, honest
  ceilings on every claim (✅/⚙/🔨/⛔). The projection closest to the skeleton; the other three link into it.

### Edition D — `for-developers/` — "new to the WASM tier, can code"
- **Reader:** a programmer who will read the WIT, run the harness, and possibly build a guest.
- **Assumes:** general programming literacy; not Component-Model or ocap background.
- **Diátaxis mix:** How-to + Reference + Tutorial.
- **Default depth:** **Core→Full** on mechanism; **Light** on motivation. **Skip** W5/W7/W8/W15's
  deepest ABI detail only where the skeleton dials it (see matrix).
- **Format:** runnable commands (`node wasm/harness/run.mjs`, `run-component.mjs`, `wasm/scripts/run-all.sh`),
  `file:line` pointers, a **guest-authoring / tier-choice guide** ("which language guest, what does its
  import surface cost me"), G1–G6.

### Edition S — `for-researchers/` — "new to ocap *and* the Component Model"
- **Reader:** a modeler/scientist who knows their domain but neither systems security nor wasm.
- **Diátaxis mix:** Explanation + Tutorial.
- **Default depth:** **Core**, concept-first — teach "sandbox", "capability", "no ambient authority",
  "the LLM as one adversarial capability" before leaning on the terms.
- **Format:** worked intuition, minimal code (results/behaviour over ABI), the graphs, the security
  story as reasoning. Hands-on: reading the deny-probe verdict, not building components.

### Edition E — `for-everyone/` — "non-technical"
- **Reader:** a stakeholder/manager with no coding background.
- **Diátaxis mix:** Explanation only.
- **Default depth:** **Light**; the ABI-heavy sections (W5, W7, W8, W15) are **Skip**.
- **Format:** plain language, a consistent running analogy (**sealed room + a typed keyhole slot + a
  spoken message passed through a slot, never a key handed over**), graphs leaned on heavily, zero code,
  zero commands. The SES-in-wasm result told as "we tried to break out from inside the sealed room and
  couldn't," with the honest caveat that the one allowed message slot can still leak.

## Depth-by-edition matrix (per-section overrides live in SKELETON.md)

| Section | R | D | S | E |
|---|---|---|---|---|
| W1 Why WASM | Full | Core | Full | Light |
| W2 Metalanguage vs facilitator | Full | Core | Core | Light |
| W3 The WIT contract | Full | Full | Core | Light |
| W4 POLA in WASM | Full | Full | Full | Light |
| W5 Binding model (Canonical ABI) | Full | Full | Light | Skip |
| W6 The language guests | Full | Full | Core | Light |
| W7 Two-level validation | Full | Full | Light | Skip |
| W8 Host + harness | Full | Full | Light | Skip |
| W9 The wasm sandbox boundary | Full | Full | Core | Light |
| W10 SES/ENDO.js + irreducibly-necessary | Full | Full | Core | Light |
| W11 Import surface, accurately | Full | Full | Core | Light |
| W12 Resource vs authority confinement | Full | Full | Core | Light |
| W13 Runtime-boundary evidence + ceilings | Full | Full | Core | Light |
| W14 What it costs (measured) | Full | Full | Core | Light |
| W15 Seeing it run / reproduce | Full | Full | Light | Skip |
| W16 Glossary | Full | Core | Full | Light |
| W17 Sources | Full | Core | Light | Skip |

## Sources

- Diátaxis framework: <https://diataxis.fr/>.
- Progressive disclosure / cognitive-load management — applied here as the depth dial.
