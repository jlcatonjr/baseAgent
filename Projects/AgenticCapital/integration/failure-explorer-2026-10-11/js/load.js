// load.js: fetch index.json, then every dataset and report it lists (relative to the page). In the single-file bundle
// (failure-explorer.bundle.html) the same files are inlined as <script type="application/json" data-path="…">, and are
// read from there instead. JSON.parse only; nothing is evaluated. Returns { index, data, reports }.
// sha256 values in the index are a staleness check run by the tests and the bundler, not here.
import { parseReport } from "./report.js";

function inlined(path) {
  const el = document.querySelector(`script[type="application/json"][data-path="${CSS.escape(path)}"]`);
  return el ? el.textContent : null;
}
async function getText(path) {
  const t = inlined(path); if (t !== null) return t;
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.text();
}
export async function loadAll() {
  const index = JSON.parse(await getText("index.json"));
  const data = {}, reports = {};
  await Promise.all(index.datasets.map(async d => {
    const t = await getText(d.file);
    data[d.id] = d.file.endsWith(".jsonl") ? t.split("\n").filter(Boolean).map(l => JSON.parse(l)) : JSON.parse(t);
  }));
  await Promise.all(index.reports.map(async r => {
    const t = await getText(r.file);
    reports[r.id] = r.file.endsWith(".json") ? JSON.parse(t) : parseReport(t);
  }));
  return { index, data, reports };
}
