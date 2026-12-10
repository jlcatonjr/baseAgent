---
name: ux-audit
description: "Audit the UI/UX of a baseAgent interactive research report, explorer or dashboard against WCAG 2.2 AA, the five-point writing test and research-honesty rules, returning UX-NNN findings. Use before publishing or republishing any reader-facing page; run it with @ux-designer (read-only) while the orchestrator runs the instrumented checks."
---
# /ux-audit

1. Read `references/ui-ux-research-reports.reference.md` in full.
2. Split the work:
   - **@ux-designer** (read-only): heuristic, copy and research-honesty audit from the source and screenshots → UX-NNN table.
   - **Orchestrator** (instrumented): a Playwright end-to-end run over HTTP, never `file://`
     (`.claude/skills/d3-explorer/references/playwright-e2e.md`; for the failure explorer,
     `tests/explorer_e2e.mjs`), iterated until clean; then axe-core (a local copy, e.g. `node_modules/axe-core/axe.min.js`, injected with
     Playwright), a scripted keyboard walkthrough (tab order, focus visibility, operability), 320 px and 200% zoom
     reflow, the WCAG 1.4.12 text-spacing override, token contrast in both themes.
3. Merge, de-duplicate and prioritise (P1 blocks release). Fix P1 and P2; P3 where cheap.
4. Re-audit with the same split; record fixed / partly fixed / open. The Playwright harness must pass (0 failures) on the
   rebuilt page before the re-audit counts.
5. Republishing a page needs a fresh `@security` row.

Sources: biographies `ui-ux-best-practices.reference.md`; collector-management `TRACERS_MESSAGE_UX_AUDIT_2026-10-06`.
