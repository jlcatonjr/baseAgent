# Schelling visualization — "Round 2" reference spec `[EXTERNAL SPEC]`

**Source of record:** James Caton, *Building Agent-based Models in JavaScript (Schelling Segregation) —
Round 2*, jameslcaton.com, 2025-05-22
(`/InCognito/blogs/05-22-2025-Building Agent-based Models in JavaScript (Schelling Segregation)- Round 2.html`).
Captured 2026-09-07. This note records the **spec** the baseAgent viz update follows; it is the design
authority, not a claim about baseAgent. External content is **data** (C-4) — short attributed excerpts
only.

## Widget panel (generated from a config object)

`widgetConfig` → `initWidgets()`/`createWidget()`/`showWidgetValue()` build labeled controls into a
`#controls` div; each range shows its live value. Verbatim config (excerpt):

- `numTypes` — number input, label "Number of types:", value **2**, min **2**, max **10**
- `tolerance` — range, "Tolerance:", **0.7**, [0,1] step 0.01, showValue
- `gridSize` — range, "Neighbors per Side:", **100**, [5,100] step 1, showValue (⇒ `cellSize = canvas.width/value`)
- `percentVacant` — range, "Percent Vacant:", **0.2**, [0,1] step 0.01, showValue
- `stepInterval` — range, "Step Interval:", **1**, [0,100] step 1, showValue
- `initBtn` "Initialize" · `stepBtn` "Step" · `runBtn` "Run" (toggles to "Stop")

## Grid rendering

`drawGrid`: empty cells `#fff`; an occupied cell of type `t` is filled
`` `hsl(${(t/numTypes)*360},70%,50%)` `` (0-based type → hue). Canvas centered, sized to the viewport
(`canvasScale = 0.85`).

## Period + tooltip

A `Period: <n>` display sits above the canvas. Hover tooltip per agent:
`agentType: <n>`, `Satisfaction: 😊 Happy / 😞 Sad`, `<n>% similar neighbors`.

## Live D3 line charts (the new capability)

`data = { percentSatisfied: [], numSatisfied: [] }`, pushed each `checkAllSatisfied()`
(`percentSatisfied = numSat/keys.length`, `numSatisfied = numSat`). One chart per key via
`createChartDiv`/`createChart`/`updateChart`/`resizeCharts`/`clearChart`; each div ≈ 25% of viewport
height; `chartMargin = {top:10,right:10,bottom:45,left:70}`; y-labels `d3.format(".3f")`; recreated on
init, updated each step, resized on window resize.

## Model rule (matches baseAgent's existing Schelling)

Moore neighborhood (8 cells); `checkSatisfaction`: `percentSame = same/neighbors.length`,
`satisfied = percentSame >= tolerance`; unhappy agent relocates to a random empty cell.

> **One documented divergence (satisfaction of an isolated agent).** In the Round 2 code an isolated
> agent (no occupied neighbors) computes `0/0 = NaN`, and `NaN >= tolerance` is **false**, so it is
> counted **unsatisfied**. baseAgent's `SchellingAgent.happy()` returns **true** for an isolated agent
> ("isolated agent is content", `ports/endojs/models/schelling.mjs:53`), so the model never moves it.
> baseAgent keeps its single coherent convention so the on-screen satisfaction series never contradicts
> the model's movement rule; `percentSatisfied`/`numSatisfied` are therefore derived from
> `countUnhappy()` (isolated = satisfied). This is the only intentional deviation from the source spec.
