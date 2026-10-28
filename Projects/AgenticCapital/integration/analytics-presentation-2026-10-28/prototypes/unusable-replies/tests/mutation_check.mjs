#!/usr/bin/env node
// Mutation check of tests/page_e2e.mjs. The clean page must PASS; each broken copy (_mutants/<name>/, gitignored) must
// FAIL with exit 1 and its expected failure, never crash (exit 2) or pass. Mutated files are re-hashed into the copy's
// index.json, except where staleness is the point, so the index check cannot mask the intended failure.
// Usage: PLAYWRIGHT_MODULE=… AXE_PATH=… [SCIPY_PYTHON=…] node tests/mutation_check.mjs
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "..");
const COPY = ["index.html", "index.json", "css", "js", "data", "scripts"];
const sha = b => crypto.createHash("sha256").update(b).digest("hex");
const MUTANTS = [
  { name: "pooled-facet", file: "js/app.js", find: "const facetModels = MODELS;", repl: 'const facetModels = [...MODELS, { ...MODELS[0], model: "all models", runs: [].concat(...MODELS.map(m => m.runs)) }];', expect: /not exactly the file's models|model not in the data/ },
  { name: "pooled-cell", file: "js/app.js", find: "const runs = filterRuns(pm, state, win);", repl: "const runs = pm === MODELS[1] ? [].concat(...MODELS.map(x => filterRuns(x, state, win))) : filterRuns(pm, state, win);", expect: /differ from this model's runs|row of .* inside facet/ },
  { name: "missing-n", file: "js/app.js", find: "`(${intFmt(c.k)} of n = ${intFmt(c.n)})`", repl: "`(${intFmt(c.k)})`", expect: /shows no n/ },
  { name: "wilson-not-beta", file: "js/cells.js", find: "c.ci = c.defined && c.n ? betaInterval(c.k, c.n) : null;", repl: "c.ci = c.defined && c.n ? ((p, z, n) => { const d = 1 + z * z / n, ce = p + z * z / (2 * n), hw = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return [Math.max(0, (ce - hw) / d), Math.min(1, (ce + hw) / d)]; })(c.k / c.n, 1.96, c.n) : null;", expect: /differs from scipy beta\.ppf/ },
  { name: "banner-removed-from-facet", file: "js/app.js", find: 'h("span", { class: "facet-banner" }, DATA.banner)', repl: 'h("span", { class: "facet-banner" }, i ? "" : DATA.banner)', expect: /facet title lacks the banner/ },
  { name: "cross-model-sum", file: "js/app.js", find: "const n = table(perModel);", repl: "const n = table(perModel); const __t = d3.sum(MODELS, m => m.runs.length); void __t;", expect: /aggregation primitive/ },
  { name: "brush-leaks-to-other-facets", file: "js/app.js", find: "const win = state.win.get(pm.model) || null;", repl: "const win = state.win.get(pm.model) || [...state.win.values()][0] || null;", expect: /changed facet/ },
  { name: "confound-note-removed", file: "js/app.js", find: 'for (const id of ["confound-facets", "confound-table"])', repl: 'for (const id of ["confound-table"])', expect: /confounding note missing under the facets/ },
  { name: "interval-label-dropped", file: "js/app.js", find: 'nums.append(h("span", { class: "ci-txt" }, `${IV_LABEL}: ${pct3(c.ci[0])}', repl: 'nums.append(h("span", { class: "ci-txt" }, `95%: ${pct3(c.ci[0])}', expect: /interval label missing on a row/ },
  { name: "cross-model-number-in-data", file: "data/runs.json", find: '"schema":"unusable-replies/v1"', repl: '"schema":"unusable-replies/v1","calls_all_models":3612000', expect: /number outside a model record/ },
  { name: "stale-index", file: "data/runs.json", find: '"schema":"unusable-replies/v1"', repl: '"schema":"unusable-replies/v1","x":"y"', reindex: false, expect: /stale/ },
  { name: "missing-data", remove: "data/runs.json", expect: /did not load|HTTP 404/ },
  { name: "no-icon", file: "index.html", find: '<link rel="icon"', repl: '<link rel="x-icon"', expect: /no <link rel=icon>/ },
];
const run = a => spawnSync(process.execPath, [path.join(HERE, "page_e2e.mjs"), ...a], { cwd: ROOT, env: process.env, encoding: "utf8" });
const clean = run(["--report", "tests/_mutants-clean.json"]);
if (clean.status !== 0) { console.log("FAIL: the clean page does not PASS; fix it first\n" + clean.stdout); process.exit(1); }
console.log("clean: " + clean.stdout.split("\n")[0]);
let bad = 0;
for (const mu of MUTANTS) {
  const dir = path.join(ROOT, "_mutants", mu.name);
  fs.rmSync(dir, { recursive: true, force: true });
  for (const c of COPY) fs.cpSync(path.join(ROOT, c), path.join(dir, c), { recursive: true });
  if (mu.remove) fs.rmSync(path.join(dir, mu.remove));
  else {
    const f = path.join(dir, mu.file), s = fs.readFileSync(f, "utf8");
    if (!s.includes(mu.find)) { console.log(`BROKEN MUTANT ${mu.name}: target text not found (it would be a no-op)`); bad++; continue; }
    fs.writeFileSync(f, s.replace(mu.find, mu.repl));
    if (mu.reindex !== false) {
      const ip = path.join(dir, "index.json"), idx = JSON.parse(fs.readFileSync(ip, "utf8"));
      for (const e of [...idx.datasets, ...idx.reports, ...idx.scripts]) if (e.file === mu.file) e.sha256 = sha(fs.readFileSync(f));
      fs.writeFileSync(ip, JSON.stringify(idx, null, 1));
    }
  }
  const rep = `tests/_mutants-${mu.name}.json`, r = run(["--page", `_mutants/${mu.name}/index.html`, "--report", rep]);
  const report = fs.existsSync(path.join(ROOT, rep)) ? JSON.parse(fs.readFileSync(path.join(ROOT, rep), "utf8")) : null;
  const ok = r.status === 1 && report && report.failures.some(f => mu.expect.test(f.msg));
  console.log(`${ok ? "caught " : "MISSED "} ${mu.name} (exit ${r.status}; ${report ? report.failures.length : "no"} failures)`);
  if (!ok) { bad++; if (report) console.log("   " + report.failures.slice(0, 3).map(f => f.msg).join(" | ")); }
}
fs.rmSync(path.join(ROOT, "_mutants"), { recursive: true, force: true });
console.log(bad ? `FAIL: ${bad} mutant(s) not caught` : `PASS: all ${MUTANTS.length} mutants caught`);
process.exit(bad ? 1 : 0);
