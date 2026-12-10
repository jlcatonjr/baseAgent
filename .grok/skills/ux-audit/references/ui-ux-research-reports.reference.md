# UI/UX best practices: interactive research reports (baseAgent)

> **Scope.** Binding UX, writing and accessibility rules for baseAgent pages that present research to readers:
> interactive explorers (D3), dashboards and report pages, local or published as claude.ai Artifacts.
> **Owner:** `@ux-designer` (read-only). **Precedence:** below the Constitutional Core and Rules (`.claude/CLAUDE.md`)
> and any exposure rule; where those touch a page, they win.
> **Created:** 2026-10-11 (plan `tmp/by-week/2026-W41/failure-explorer-ux-audit.plan.md`).

**Adapted, not copied, from:**
- biographies: `.github/agents/references/ui-ux-best-practices.reference.md` (2026-10-10): the five-point test, the
  one-term glossary, severity→role mapping, accessible names with row context, the WCAG 2.2 AA table, UX-NNN findings
  and P1–P3. Its biography-specific parts (evidence badges, privacy-by-build redaction, chronology IA) are replaced
  here by research-honesty and data-viz rules.
- collector-management: `docs/TRACERS_MESSAGE_UX_AUDIT_2026-10-06/README.md`, the source of the five-point test.
- W3C WCAG 2.2 level AA; the WAI-ARIA Authoring Practices Guide.

---

## 1. Design principles

1. **Answer first, then the instrument.** The page opens with the answer to the reader's question, each answer tied to
   the panel that supports it. Exploration follows.
2. **One question per panel.** Every panel's heading states its question or its measure; its unit and denominator are
   visible without hovering.
3. **The reader can check every number.** Every figure in prose is read from the page's data at render time, and
   every chart has a table, drill-down or tooltip route to the counts behind it.
4. **Filters say what they scope.** A reader always knows which panels a control changes and which it does not.
5. **Quiet chrome, meaningful colour.** Colour encodes an entity or a magnitude, never decoration; a colour carries the
   same meaning everywhere on the page.

## 2. Research-honesty UX (unique to this project)

| Risk | Rule |
|---|---|
| Estimate read as measurement | Estimated quantities say "estimated" in the panel heading or unit line, not only in a footnote; give the sensitivity range where one exists. |
| Descriptive test read as confirmatory | p-values from exploratory or anti-conservative tests are labelled descriptive beside the table, and effect sizes lead. |
| Rare events hidden by scale | Zero-event groups are drawn (open mark at the upper bound) and labelled, never dropped. |
| Cross-source comparison | Sources with different units (per call, per attempt, per cell, per run) are never pooled; a combined view names each row's source and unit. |
| Causal overreach | Verdict copy says "consistent with" unless the design rules out alternatives; what is ruled out and what is not are both stated. |
| Confounding by time | Where groups ran at different times, the page shows when each ran. |
| Exposure | Restricted fields never enter the page or its data; the page states what was not read. |

## 3. Information architecture and reading path

- A visible table of contents or section index for pages longer than three screens; section anchors are deep-linkable.
- Section numbers (§) are used only if prose refers to them.
- Verdicts → mechanism (how the data were produced) → instruments → tests → answers to the reader's questions → provenance.
- A filter row sits directly above the panels it scopes. Panels it does not scope say so.
- Long tables scroll inside their own container with a sticky header and a row count.

## 4. Writing standard

### 4.1 The five-point test

Every visible string (headings, labels, legends, tooltips, empty states, notes) must:
1. use **plain words** for the stated reader: no internal codes, variable names or file paths in running prose
   (code names belong in `code` style, and only where the reader needs them to reproduce);
2. say **what it is or what happened**;
3. say **why**, when the reader could not guess;
4. say **what to do next**, or that nothing is needed (e.g. empty states: "No cells match these filters. Reset filters.");
5. use **one term per concept** (§4.2) and real singular and plural forms. Never "(s)".

### 4.2 Glossary (LLM-call reliability pages)

| Concept | Use | Retire |
|---|---|---|
| A request sent to a model that came back with an answer | **call** (successful call) | request, query |
| Any try at a call, successful or not | **attempt** | try, request |
| An attempt that got no answer (network, provider, timeout) | **failed attempt**; the category is **infrastructure failure** | error, outage (unless an outage is meant), network failure (unless shown) |
| An answer the parser could not use | **unusable reply** | invalid output, bad response, error |
| An answer cut off at the token limit | **truncated reply** | length error, cut |
| Who served the call | **provider** (the company) / **endpoint** (provider + model variant) | host, route (except "qwen's route" where the provider is inferred) |
| One simulation configuration × seed in the battery | **battery cell** (or **cell** inside a battery-only panel) | run (in battery context), job |
| One simulation in Experiment 1 | **run** | — |
| An Experiment 1 model × condition holding many runs (the Experiment 1 specification's term) | **design cell (Experiment 1)** | bare "cell" in Experiment 1 copy (Jim, 2026-10-11) |
| The battery's ZI prompt block | **the battery's zi block** | "ZI" alone (it collides with Kevin's ZI simulations) |
| Who executed the calls | **jlcatonjr's runs** / **Kevin's ZI simulations** (Experiment 1) | unlabelled mixes of the two |

### 4.3 Cross-cutting rules
1. **Severity maps to one role:** load errors `role="alert"`; persistent caveats `role="note"`; filter results and
   counts `role="status"` in a polite live region.
2. **Filter feedback is announced:** "Showing 1,600 cells (qwen-2.5-7b, sugarscape-informed)."
3. **Accessible names carry context:** repeated controls and marks name their row (e.g. "qwen-2.5-7b, 5 Oct 15:10:
   3,664 failed attempts").
4. **Position-free directions:** name the section, never "above"/"below".
5. **Sentence case** for headings, labels and buttons. CSS uppercase only on short decorative eyebrows and column
   labels that are not the sole name of anything.
6. **Dates:** `5 Oct 15:10 UTC` short form; always name the time zone; never raw ISO in visible text except provenance.
7. **Numbers:** thousands separators; percentages with precision matched to the magnitude; never "0.00%" for a
   non-zero rate.

## 5. Accessibility (WCAG 2.2 AA minimum)

| Area | Requirement | WCAG |
|---|---|---|
| Contrast | Body text ≥ 4.5:1; large text, chart marks that carry meaning and UI borders ≥ 3:1, in both themes | 1.4.3, 1.4.11 |
| Colour | Never the only carrier of meaning: series have legends and labels; heatmaps have values in tooltip and table | 1.4.1 |
| Keyboard | Every control and every interactive mark reachable and operable; the time brush has a keyboard alternative | 2.1.1, 2.1.2 |
| Focus | Visible ≥ 2px indicator; not obscured by sticky bars | 2.4.7, 2.4.11 |
| Focus order | Marks with `tabindex` do not flood the tab order (use one focusable group with arrow keys, or limit) | 2.4.3 |
| Structure | One `<h1>`, no skipped levels; landmarks `header`/`main`/`footer`/`nav` | 1.3.1, 2.4.6 |
| Skip link | "Skip to content" first focusable | 2.4.1 |
| Charts | Each SVG has `role="img"` with an `aria-label` summary, or a described table equivalent | 1.1.1 |
| Form controls | Every control has a visible label tied by `for`/`aria-labelledby`; toggle groups use `aria-pressed` or radio semantics | 1.3.1, 4.1.2 |
| Targets | ≥ 24×24 CSS px | 2.5.8 |
| Hover content | Tooltips dismissible (Esc), hoverable or non-obscuring, persistent while focused | 1.4.13 |
| Motion | Respect `prefers-reduced-motion` | 2.3.3 |
| Reflow | Usable at 320 CSS px and 200% zoom without page-level horizontal scroll (tables and charts may scroll in their own box) | 1.4.10, 1.4.4 |
| Text spacing | Layout survives line-height 1.5, letter 0.12em, word 0.16em, paragraph 2em | 1.4.12 |
| Language | `lang="en"` on the document | 3.1.1 |

**Before every release:** a Playwright end-to-end run over HTTP with 0 failures
(`.claude/skills/d3-explorer/references/playwright-e2e.md`). It covers console, page and network errors (including a
`/favicon.ico` 404), every control, empty states, the tooltip and Esc, the roving keyboard, 320, 400 and 1280 px reflow, both
themes, and axe-core. Add a manual screen-reader pass where possible.

## 6. Data-viz legibility

- Every chart states unit and denominator; log scales are labelled "log scale" next to the axis.
- Interval marks state their method (Wilson 95%, etc.).
- Small multiples share or explicitly do not share a y-scale, said on the chart.
- Categorical colours follow the entity and stay fixed under filtering; never cycle past 8.
- Axis tick labels never overlap; long category labels truncate with the full text in the tooltip and table.
- A chart that does not respond to the filters says so.

## 7. Interaction patterns

| Pattern | Rule |
|---|---|
| Filter row | Native controls with visible labels; a result count in a live region; a Reset that is disabled when nothing is filtered. |
| Time brush | Pointer drag plus a keyboard/select alternative (preset windows); the chosen window is shown as text with a clear button. |
| Group-by selectors | The current grouping appears in the panel heading. |
| Tables | Sortable headers are `<button>`s inside `<th>` with `aria-sort`. |
| Tooltips | Value first, then label; Esc dismisses; appear on focus as on hover. |
| Deep links | Section anchors work; filter state in the hash only if the host allows it. |

## 8. Visual system

- Tokens on `:root` with dark redefinitions under both `prefers-color-scheme` and `[data-theme]`; body background set.
- Prose ≤ 75 characters per line; data in a monospace or tabular-figure face.
- Card styling only where an element is a separate object; consistent padding and baselines across sibling cards.

## 9. Audit procedure and finding format

| Rec | Pri | Location | Current | Proposed | Rule / WCAG | Rationale |
|---|---|---|---|---|---|---|
| UX-001 | P1 | `js/app.js:123` | … | … | §2 / 1.4.1 | … |

- **P1** blocks release: an accessibility failure at level A/AA, a research-honesty failure, an exposure leak.
- **P2** before the next release. **P3** polish.

Every audit ends with **Deliberately not changed, and why** and **Open questions for the operator**.

### Release checklist
- [ ] Five-point test and glossary pass for every visible string.
- [ ] §2 research-honesty rules pass for every verdict and panel.
- [ ] Playwright end-to-end over HTTP: PASS, 0 failures (it includes axe-core, keyboard, 320, 400 and 1280 px, and both themes); 200% zoom checked.
- [ ] The page declares an icon; no `/favicon.ico` 404 when served locally.
- [ ] Every chart has unit, denominator, interval method and a table or drill-down route.
- [ ] The page's data files (and the bundle) carry no restricted field.
