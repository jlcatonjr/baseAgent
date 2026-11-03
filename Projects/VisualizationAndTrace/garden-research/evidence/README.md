# Evidence for `path-investigation.md` (31 October 2026)

All of it was captured on the review server against synthetic fixtures only.

| File | What it holds |
|---|---|
| `inventory.json` | 102 page states. For each: title, h1, breadcrumb, tabs, status, headings, every visible control (name, region, whether it is in the first screen), errors |
| `journeys-a.json` | Main paths. Every step records the address, h1, breadcrumb, current tab, status, alert, Data line, focus, next-step candidates in the first screen, errors, and its screenshot name |
| `journeys-b.json` | Edge paths, in the same form: server states, bad inputs, keyboard, 390 and 320 px, dark |
| `preliminary.md` | The orchestrator's observations D1–D18, which `@ux-designer` confirmed, re-graded or refuted |
| `scripts/` | The Playwright scripts that produced the files above |

**The screenshots** (about 250) are not committed. To regenerate them:
1. Start the review server with the six fixture folders (commands in `../task-list.md`).
2. Run `PLAYWRIGHT_MODULE=<path> node scripts/inventory.mjs` (and `journeys-a.mjs`, `journeys-b.mjs`) from a scratch
   copy of `scripts/`.

The edge journeys also expect three servers:

| Port | What it serves |
|---|---|
| 8766 | An empty registry |
| 8767 | A registry naming a missing folder |
| 8768 | A plain static server |

They also expect a `bad/` folder of broken inputs next to the scripts. `journeys-b.mjs` names each.
