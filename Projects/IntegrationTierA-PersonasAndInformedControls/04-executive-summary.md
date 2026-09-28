# Executive Summary — Persona Heterogeneity & Informed Controls (Tier A)

**Project:** IntegrationTierA-PersonasAndInformedControls
**Date:** 2026-09-28 · **Author:** baseAgent research team (Claude, Opus 4.8)
**Full text:** `01-literature-review.md`, `02-analysis-and-integration.md`.

---

Tier A of the baseAgent × Concordia integration rests on three claims the plan asserts but does not
ground: that zero-intelligence markets need an *adaptive* informed control, that LLM personas can
carry population heterogeneity, and that firm dynamics turn on effort-level free-riding. This
project grounds all three in the literature and converts each into a concrete implementation
constraint. For personas specifically it grounds the *conditions under which* personas may carry
heterogeneity — and the binding risk that they may not — since the affirmative evidence (Argyle et
al. 2023) is possibility-in-principle in a survey setting, while Wu et al. (2025) and Larooij and
Törnberg (2025) show the same conditioning may collapse or worsen validity. Ten sources are cited;
all resolve to the project bibliography.

**A-1 (the keystone).** Gode and Sunder (1993) show that the double-auction *institution* — not
trader rationality — produces near-complete allocative efficiency on symmetric/linear schedules of
the A-1 type (CE=105, q\*=10), so efficiency is saturated (~99%) there and cannot discriminate a
cognitive trader; this ~99% is schedule-dependent (it degrades under asymmetric schedules — the
Cliff and Bruten 1997 critique), a further reason to score the price path, not efficiency. The
discriminating metric is instead Smith's
(1962) coefficient of convergence α: price dispersion around equilibrium, lower-is-better. The S4
WHY gate's informed control must be a non-LLM trader that *adapts* from public market state — either
the belief-learning GD rule (Gjerstad and Dickhaut 1998) or the ZIP margin-adaptation rule (Cliff
and Bruten 1997) — because ZI-C fills only the *random* slot. Implication: build `GDTrader`/
`ZIPTrader` in `models/zi_traders.py`, score with `higher_is_better=False`, and gate it with a
multi-seed hollow-check (must beat ZI-C on α before it is trusted). Until this control exists, no ZI
cognition claim anywhere in the program can clear WHY — so A-1 is a program-wide prerequisite, not
merely a Tier-A item.

**A-2 (the highest-ROI, highest-risk cell).** Argyle et al. (2023) establish that persona
conditioning ("silicon sampling") can reproduce distinct human sub-populations' *survey-attitude*
distributions — evidence of possibility in that domain, not of economic-action divergence; the step
to behavioral heterogeneity in SCH-W3/SUG-W3/AX-W3 is baseAgent's cross-domain inference, to be
established by the variance gate below rather than assumed. March and Olsen's (1989) logic of
appropriateness (situation → identity → appropriate-action) gives the persona a structured,
behavior-generating form. But Wu et al. (2025) identify the binding failure
mode: persona variation can collapse to an "average persona," a single homogenized voice that is
*worse* than no personas because it fabricates the appearance of heterogeneity. Larooij and
Törnberg (2025) generalize this to a standing caution that LLM agents can worsen ABM validity.
Implication: the `persona_regime` plumbing is near-free, but A-2's real deliverable is a
**pre-registered inter-persona-variance gate** that runs *before* any composition-effect claim. If
personas do not diverge beyond same-persona seed noise, the SCH-W3/SUG-W3/AX-W3 cells report a null
on homogeneity rather than a spurious persona effect. This gate is the precondition of the S4 WHY
gate's second control (a composition-matched mover), and baseAgent recommends building it as a
reusable S4 add-on that Tier B/C personas inherit.

**A-3 (independent, self-controlled).** Axtell (1999) locates firm-size dynamics — local increasing
returns, effort collapse, power-law sizes — in agents' *effort* responses to group-induced
free-riding. A firm agent that can only choose which firm to join cannot express this; it must be
able to shade effort. Implication: AX-W1b offers effort as a bounded, discretized grid (e.g.
deciles) via `request_choice`, keeping baseAgent's Invariant I intact (host-enumerated `(firm,
effort)` actions, no continuous escape) while resolving finely enough to express free-riding. A-3
carries its own informed control — the golden-section best-response — so it runs fully parallel to
A-1/A-2. Epstein and Axtell (1996) supply the shared generative stance (macro grown from
heterogeneous local behavior) that makes both persona and effort heterogeneity the right levers.

**The single lesson.** Across all three research questions the literature converges on one
discipline baseAgent already encodes in S4: *recognizability is never validity*. Every Tier A cell
owes both a random control and a strong non-LLM informed control — a GD/ZIP trader, a
composition-matched mover, a golden-section best-response — that it must out-score on the *right*
metric before any cognition claim is made. Tier A's real cost is validation design, not code.

**Status.** Complete and audited. Scoping, bibliography, review, analysis, and this summary are done, and
the audit chain (`05-adversarial-conflict-audit.md`) has run: `@reference-manager` anti-fabrication CLEAN
(10/10 citations resolve), `@technical-validator` repo-facts CONFIRMED, `@adversarial` no HIGH (attribution
fixes applied), `@conflict-auditor` clean. The mechanical + doubled semantic citation audit still applies
before any pandoc compilation to `output/`.
