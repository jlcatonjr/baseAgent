// check_render.mjs — validate the D3 template's render computations against the real sample traces.
//
// The browser render itself is operator-OOB (no browser in the build sandbox), but the *data path*
// — every d3 computation index.html performs (scales, the scalar ramp, the line generator, the
// bisector hover, the events/CE scatter) — is validated here against all sample traces, with the
// SAME vendored d3 the page ships, loaded the SAME way a browser <script> loads it (global attach,
// not CommonJS). This catches wrong-API / bad-data-shape / NaN bugs that a syntax check cannot.
//
// Run:  node viz/check_render.mjs        (exit 0 = all traces render clean)
import { readFileSync, readdirSync } from "fs";
import { fileURLToPath } from "url";
import { dirname, join } from "path";
import vm from "vm";

const HERE = dirname(fileURLToPath(import.meta.url));

// Load d3 like a browser <script>: a context with no CJS exports/module, so the UMD attaches `d3`
// to the (sandbox) global — exactly the global index.html's inline code reads.
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(readFileSync(join(HERE, "vendor", "d3.v7.min.js"), "utf8"), sandbox);
const d3 = sandbox.d3;
if (!d3 || typeof d3.scaleLinear !== "function") {
  console.error("FATAL: d3 did not load"); process.exit(2);
}

const fmt = (v) => (typeof v !== "number" ? v : Number.isInteger(v) ? v : v.toFixed(3));

function checkTrace(trace) {
  const out = { cells: 0, series: 0, events: 0, agents: 0 };
  // grid path (categorical legend OR scalar ramp) — a mid frame
  if (trace.grid && trace.frames && trace.frames.length) {
    const frame = trace.frames[Math.floor(trace.frames.length / 2)];
    const scalar = trace.cell_kind === "scalar";
    // agent overlay (markers on top of cells; used by sugarscape over the sugar heatmap)
    for (const a of frame.agents || []) {
      if (!Array.isArray(a) || a.length < 2 || typeof a[0] !== "number" || typeof a[1] !== "number")
        throw new Error(`agent overlay entry not [x,y]: ${JSON.stringify(a)}`);
      out.agents++;
    }
    if (scalar) {
      const vmax = (trace.legend && trace.legend.max && +trace.legend.max.color) ||
                   d3.max(frame.cells || [], (c) => c[2]) || 1;
      const ramp = d3.scaleSequential(d3.interpolateYlOrRd).domain([0, vmax]);
      for (const c of frame.cells || []) {
        const col = ramp(c[2]);
        if (typeof col !== "string" || !col.length) throw new Error(`scalar ramp bad color: ${col}`);
        out.cells++;
      }
    } else {
      const L = trace.legend || {};
      for (const c of frame.cells || []) {
        const col = (L[c[2]] && L[c[2]].color) || d3.schemeCategory10[(+c[2]) % 10] || "#888";
        if (typeof col !== "string") throw new Error(`categorical color bad: ${col}`);
        out.cells++;
      }
    }
  }
  // series line charts
  for (const [sname, values] of Object.entries(trace.series || {})) {
    const clean = values.map((v, i) => [i, v]).filter((d) => d[1] != null && !Number.isNaN(d[1]));
    if (!clean.length) continue;
    const x = d3.scaleLinear().domain(d3.extent(clean, (d) => d[0])).range([40, 360]);
    const y = d3.scaleLinear().domain(d3.extent(clean, (d) => d[1])).nice().range([100, 20]);
    const path = d3.line().x((d) => x(d[0])).y((d) => y(d[1]))(clean);
    if (!path || path.includes("NaN")) throw new Error(`series ${sname}: NaN in path`);
    const idx = d3.bisector((d) => d[0]).center(clean, x.invert(200));
    if (idx == null || !clean[idx]) throw new Error(`series ${sname}: bad bisector index ${idx}`);
    out.series++;
  }
  // events scatter (ZI trades) + CE reference line
  if (trace.events && trace.events.length) {
    const pts = trace.events.filter((e) => e.price != null).map((e) => [e.t, +e.price]);
    const x = d3.scaleLinear().domain(d3.extent(pts, (d) => d[0])).range([40, 360]);
    const y = d3.scaleLinear().domain(d3.extent(pts, (d) => d[1])).nice().range([120, 20]);
    const ce = trace.series && trace.series.ce_price && trace.series.ce_price[0];
    for (const p of pts) {
      if (Number.isNaN(x(p[0])) || Number.isNaN(y(p[1]))) throw new Error("event NaN coord");
    }
    if (ce != null && Number.isNaN(y(ce))) throw new Error("CE line NaN");
    out.events = pts.length;
  }
  return out;
}

const dir = join(HERE, "samples");
const files = readdirSync(dir).filter((f) => f.endsWith(".trace.json")).sort();
let fails = 0;
for (const f of files) {
  const trace = JSON.parse(readFileSync(join(dir, f), "utf8"));
  if (trace.schema !== "baseagent-trace/v1") { console.log(`  SKIP ${f} (not a trace)`); continue; }
  try {
    const o = checkTrace(trace);
    console.log(`  OK   ${f.padEnd(30)} cells=${o.cells} series=${o.series} events=${o.events}`);
  } catch (e) {
    console.log(`  FAIL ${f}: ${e.message}`); fails++;
  }
}
console.log(fails ? `\n${fails} FAILED` : `\nall ${files.length} traces render clean (browser-style d3)`);
process.exit(fails ? 1 : 0);
