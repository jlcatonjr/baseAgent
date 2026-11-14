# D3 v7 patterns for exploration apps

## External data (index first)
```html
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js" integrity="sha512-…" crossorigin="anonymous"></script>
<script type="module" src="js/app.js"></script>
```
```js
// js/load.js: fetch index.json, then every dataset and report it lists (JSON.parse only; .jsonl split into lines).
const index = await (await fetch("index.json")).json();
for (const d of index.datasets) { const t = await (await fetch(d.file)).text(); /* … */ }
```
The bundle (`scripts/bundle.py`) inlines each file as `<script type="application/json" data-path="…">`, and
`load.js` reads those first when present, so one loader serves both. Reference: the failure explorer's `js/load.js`.

## Tabs between parts
ARIA tabs (`role=tablist/tab/tabpanel`, roving arrow keys), the tab bar `position: sticky` at the top of the
container, the inactive panel `hidden="until-found"` so find-in-page still reaches it, the selection in the URL hash,
and on switch the same question kept at the same height. Reference: the failure explorer's `js/app.js` (`selectTab`).

## State, slice, render
```js
const state = { filters: {}, time: null, groupBy: 'model' };
function slice(rows) {
  return rows.filter(r => Object.entries(state.filters).every(([k, s]) => !s.size || s.has(r[k]))
                    && (!state.time || (r.t >= state.time[0] && r.t < state.time[1])));
}
function render() { views.forEach(v => v.update(slice(DATA.facts))); }
```
Rows carry counts (`n`, `fail`), never rates, so any grouping sums correctly: `d3.rollup(rows, g => ({n: d3.sum(g, d=>d.n), fail: d3.sum(g, d=>d.fail)}), d => d[state.groupBy])`.

## Wilson 95% interval (rates from counts)
```js
function wilson(k, n, z = 1.96) {
  if (!n) return [0, 1];
  const p = k / n, d = 1 + z*z/n, c = p + z*z/(2*n), h = z*Math.sqrt(p*(1-p)/n + z*z/(4*n*n));
  return [(c - h) / d, (c + h) / d];
}
```
Plot on a log or sqrt x-scale when rates span orders of magnitude (`d3.scaleSymlog().constant(1e-4)`).

## Time brush that filters everything
```js
const brush = d3.brushX().extent([[0,0],[w,h]]).on('end', ({selection}) => {
  state.time = selection ? selection.map(x.invert).map(Number) : null; render();
});
g.append('g').attr('class','brush').call(brush);
```
Draw the brushed timeline from the unfiltered-by-time slice, so the context stays visible.

## Dot-and-interval (rate by category)
One row per group: a hairline from lo to hi, an 8px dot at p, the n as a muted label at the right. Sort by p or
keep the dimension's declared order; never sort colors.

## Heatmap (factor x factor)
`d3.scaleBand` on both axes, a sequential single-hue color on rate, blank (hatched or surface) cells where n=0,
n and k in the tooltip. Use `scaleSequentialSymlog` when rates are skewed.

## Tooltip
One absolutely positioned div; fill with `textContent`; value first (strong), label after (muted).
Show on `pointermove` and `focus`; give marks `tabindex=0`.

## Drill-down table
Below the views, the rows of the current slice, sortable by column header, first 200 rows with a count of the rest.

## Accessibility patterns (from the UX audit of 2026-10-11; reference `.claude/skills/ux-audit/`)

- **One tab stop per chart.** Marks get `tabindex=-1`, `role="img"` and an `aria-label` built from the tooltip lines;
  the first mark of each SVG gets `tabindex=0`; Arrow keys, Home and End move a roving `tabindex`. A `tabindex=0` on
  every mark floods the tab order (740 stops before the fix, 51 after).
- **Chart summaries:** each SVG gets `role="group"`, `aria-roledescription="chart"` and an `aria-label` sentence built
  from the drawn data.
- **Tooltips:** shown on focus as on hover; a document-level Esc handler hides them (WCAG 1.4.13).
- **The brush needs a keyboard twin:** a `<select>` of preset windows; a brushed window shows as a "Brushed: …" option.
- **Live result count:** `role="status" aria-live="polite"` reading "Showing N completed rows of battery cells (filters)", written only when the text changes.
- **Sortable tables:** a `<button>` inside each `<th>` and `aria-sort` on the `<th>`; scroll boxes get `tabindex=0`,
  `role="region"` and a label (axe `scrollable-region-focusable`).
- **Landmarks:** a skip link, `<main id="main">`, `<nav>` table of contents.
- **Text on fills:** choose ink by the fill's luminance; never hard-code `#fff`.
- **Owner separation:** when sources were executed by different people, give the page one part per owner, an owner
  badge on every verdict, panel and cross-source row (badge text, not colour alone), and an `owners` block in the data.
