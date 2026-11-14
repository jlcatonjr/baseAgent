# Playwright end-to-end testing for explorer pages

Reference implementation: `Projects/AgenticCapital/integration/failure-explorer-2026-10-11/tests/explorer_e2e.mjs`
(plan `tmp/by-week/2026-W41/failure-explorer-playwright.plan.md`). Copy it for a new explorer and edit the chart and
table id lists and the control list.

## Why over HTTP, never `file://`
A page loaded from `file://` makes no `/favicon.ico` request, has no 404s and no server MIME types, and fetches nothing
relative. Readers open these pages from a local server (VS Code Live Server, `python -m http.server`) or the Artifact
host, so test the same way. The harness starts its own Node server on 127.0.0.1 at a random port.

Headless Chromium never requests `/favicon.ico`, so a network log cannot catch that 404. Check it structurally: the
page must declare `<link rel="icon" href="data:…">`, or an icon that resolves, and must never request `/favicon.ico`.
Found 2026-10-11 from Jim's `GET http://127.0.0.1:5504/favicon.ico 404`.

Serve it as real servers do. `python -m http.server` and Live Server send plain `text/html` with **no charset**. So
the harness's server also omits it, and the page must declare `<meta charset="utf-8">` in its first bytes. Otherwise
the browser decodes UTF-8 as windows-1252: "×" becomes "Ã—" and "·" becomes "Â·". Jim found this on 2026-10-11, after
the harness had passed, because its server had been sending `charset=utf-8`. A test server kinder than the reader's
server hides bugs.

## What the harness fails on
- console errors and warnings, page errors, failed requests, any HTTP response of 400 or above, external requests other
  than the allowlisted CDNs;
- a chart container with neither marks nor a designed `.empty` state; a table with no rows and no empty-state row;
- visible `NaN`, `undefined`, `Infinity` or `[object`; `document.characterSet` other than UTF-8; mojibake (`Ã.`, `Â.`,
  `â€`);
- a live result count that disagrees with the records table;
- controls that do nothing. Every option of every select, every toggle, all-off states, a scripted brush (scroll it
  into view first: a sticky filter bar can cover it, and the drag then lands on the bar), table sorts with `aria-sort`,
  and Reset (disabled at defaults);
- a tooltip that does not open on hover or focus, or does not close on Esc; a focused mark with no `aria-label`;
- page-level horizontal overflow at 320, 400 and 1280 px; dark theme at 400 and 1280 px;
- axe-core violations (WCAG 2.0–2.2 A/AA and best practice), light and dark, when `AXE_PATH` is set;
- an indexed file (`index.json`) that does not load with HTTP 200 or differs from its sha256 (a stale index);
- a report error (unknown metric or format), a stale verdict, an unrendered `{{…}}` placeholder or an empty report slot;
- for the bundle (`--page failure-explorer.bundle.html`): not rendering when opened from `file://`.

## Run it
```bash
cd Projects/AgenticCapital/integration/failure-explorer-2026-10-11
PLAYWRIGHT_MODULE=/path/to/node_modules/playwright \
AXE_PATH=/path/to/node_modules/axe-core/axe.min.js \
node tests/explorer_e2e.mjs            # PASS/FAIL line, failures, tests/e2e-report.json; exit 1 on failure
node tests/explorer_e2e.mjs --page failure-explorer.bundle.html --report tests/e2e-report.bundle.json   # the bundle
node tests/explorer_e2e.mjs --headed   # watch it
```
On Jim's machine, Playwright resolves from `~/githubrepositories/node_modules/playwright` (1.58.2) without
`PLAYWRIGHT_MODULE`, and axe-core is at `~/githubrepositories/webApp/node_modules/axe-core/axe.min.js`.

## The loop (iterate until clean)
1. Rebuild the index (`scripts/build_index.py`) and the bundle (`scripts/bundle.py`), then run the harness on both.
2. For each failure, find the cause in the source, not in the harness. Fix it, rebuild the index and bundle, and rerun.
3. **Mutation-check the harness** whenever you change it. Run it against a deliberately broken copy (remove the icon link;
   delete one data file; make the index stale; put an unknown `{{metric}}` in a report; make a verdict's assert fail) and confirm it FAILS and does not crash. A harness that crashes on a broken page,
   or passes it, is itself a bug.
4. Only a clean run counts as tested. Record the step count and `0 failures` in the plan's steps CSV, and in the
   `@security` request for a republish.

Bugs this loop found on 2026-10-11 (the charset bug came later, from Jim) that `file://` screenshots had missed: the favicon 404; a test family whose data the
build had silently dropped (the page offered it in a select and showed nothing); a table with no empty state; a
tooltip outside any landmark (axe `region`).
