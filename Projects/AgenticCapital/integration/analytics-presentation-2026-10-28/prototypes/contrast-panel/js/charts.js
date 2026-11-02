// One contrast row: the margin band, both interval levels and the point estimate, in units of the row's own margin δ.
const d3 = window.d3;
const SVG = "http://www.w3.org/2000/svg";
export const fmt = v => (v === null || v === undefined || Number.isNaN(v)) ? "—" : d3.format(".4~g")(v);
export const pct = v => d3.format(".5~g")(v * 100) + "%";

// The span of ONE model's drawn rows, in δ units. It reads only this model's rows, never another model's.
export function domainFor(model) {
  let D = 3;
  for (const r of model.contrasts) if (r.drawable)
    for (const v of [r.eq[0], r.eq[1], r.dir[0], r.dir[1], r.diff]) D = Math.max(D, Math.ceil(Math.abs(v) / r.delta));
  return D;
}

export function drawRow(svgNode, m, r, D, width, levels, hooks) {
  const H = 44, svg = d3.select(svgNode);
  svg.selectAll("*").remove();
  svg.attr("viewBox", `0 0 ${width} ${H}`).attr("width", width).attr("height", H);
  const x = d3.scaleLinear().domain([-D, D]).range([10, width - 10]);
  const u = v => x(v / r.delta);
  svg.append("rect").attr("class", "margin").attr("x", x(-1)).attr("y", 14).attr("width", x(1) - x(-1)).attr("height", H - 16).attr("data-delta", r.delta);
  svg.append("line").attr("class", "zero").attr("x1", x(0)).attr("x2", x(0)).attr("y1", 14).attr("y2", H - 2);
  for (const [t, v] of [["−δ", -1], ["0", 0], ["+δ", 1]]) svg.append("text").attr("class", "tick").attr("x", x(v)).attr("y", 10).attr("text-anchor", "middle").text(t);
  svg.append("text").attr("class", "tick").attr("x", width - 2).attr("y", 10).attr("text-anchor", "end").text(`±${D}δ`);
  const g = svg.append("g").attr("class", "mark").attr("data-model", m.model).attr("data-contrast", r.id).attr("role", "img")
    .attr("aria-label", `${m.model}, ${r.id}: ${r.classification}. ${pct(levels.equivalence)} equivalence interval ${fmt(r.eq[0])} to ${fmt(r.eq[1])}; ${pct(levels.directional)} directional interval ${fmt(r.dir[0])} to ${fmt(r.dir[1])}; margin plus or minus ${fmt(r.delta)}; estimated difference (LLM minus comparator) ${fmt(r.diff)}.`);
  g.append("rect").attr("class", "focus-ring").attr("x", 2).attr("y", 13).attr("width", width - 4).attr("height", H - 14).attr("rx", 3);
  const reads = r.reads;
  const iv = (cls, lvl, [lo, hi], y, thick) => {
    g.append("line").attr("class", `ci ci-${cls}${thick ? " reads" : ""}`).attr("data-level", lvl).attr("data-lo", lo).attr("data-hi", hi)
      .attr("x1", u(lo)).attr("x2", u(hi)).attr("y1", y).attr("y2", y);
    for (const v of [lo, hi]) g.append("line").attr("class", `cap cap-${cls}`).attr("x1", u(v)).attr("x2", u(v)).attr("y1", y - 4).attr("y2", y + 4);
  };
  iv("eq", levels.equivalence, r.eq, 22, reads === "equivalence" || reads === "both");
  iv("dir", levels.directional, r.dir, 36, reads === "directional" || reads === "both");
  g.append("circle").attr("class", "pt").attr("cx", u(r.diff)).attr("cy", 29).attr("r", 3.5);
  if (hooks) g.on("mouseenter focus", () => hooks.show(g.node(), m, r)).on("mouseleave blur", () => hooks.hide());
}

export function glyph(kind) {
  const s = document.createElementNS(SVG, "svg");
  for (const [k, v] of Object.entries({ width: 34, height: 14, "aria-hidden": "true", class: "glyph" })) s.setAttribute(k, v);
  const add = (tag, a) => { const n = document.createElementNS(SVG, tag); for (const [k, v] of Object.entries(a)) n.setAttribute(k, v); s.append(n); };
  if (kind === "eq") add("line", { x1: 3, x2: 31, y1: 7, y2: 7, class: "ci" });
  else if (kind === "dir") add("line", { x1: 3, x2: 31, y1: 7, y2: 7, class: "ci ci-dir" });
  else if (kind === "reads") add("line", { x1: 3, x2: 31, y1: 7, y2: 7, class: "ci reads" });
  else if (kind === "band") add("rect", { x: 6, y: 1, width: 22, height: 12, class: "margin" });
  else add("circle", { cx: 17, cy: 7, r: 3.5, class: "pt" });
  return s;
}
