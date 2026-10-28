#!/usr/bin/env node
// Mutation check of tests/panel_e2e.mjs. The clean page must PASS; each broken copy (_mutants/<name>/, gitignored) must
// FAIL with exit 1 and its expected failure, never crash (exit 2) or pass. Mutated files are re-hashed into the copy's
// index.json, except where staleness is the point, so the index check cannot mask the intended failure.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "..");
const COPY = ["index.html", "index.json", "css", "js", "data", "scripts"];
const sha = b => crypto.createHash("sha256").update(b).digest("hex");
const MUTANTS = [
  { name: "drop-directional", file: "js/charts.js", find: 'iv("dir", levels.directional', repl: 'void ("dir", levels.directional', expect: /both interval levels/ },
  { name: "wrong-level-thick", file: "js/charts.js", find: 'reads === "directional" || reads === "both"', repl: 'reads === "equivalence"', expect: /thickened interval/ },
  { name: "cross-model-mean", file: "js/app.js", find: "function render() {", repl: "function render() { const __m = d3.mean(DATA.models, m => m.contrasts.length); void __m;", expect: /aggregation primitive/ },
  { name: "aggregate-text", file: "js/app.js", find: 'el("live").textContent = ', repl: 'el("live").textContent = "Average across models. " + ', expect: /cross-model aggregate/ },
  { name: "banner-scrolls-away", file: "css/panel.css", find: "position:sticky", repl: "position:static", expect: /banner not visible/ },
  { name: "label-truncated", file: "js/app.js", find: "verbatim(m, r.key, r.classification", repl: 'verbatim(m, r.key, r.classification.split(" ")[0]', expect: /verbatim .* shows/ },
  { name: "labels-lost-in-contrast-grouping", file: "js/app.js", find: "for (const m of ms) cards.append(modelCard(m, 3));", repl: "", expect: /label lost/ },
  { name: "decisions-only-mixed-in", file: "js/app.js", find: "(m.decisions_only ? own : chat).append(rw);", repl: "chat.append(rw);", expect: /decisions-only placement/ },
  { name: "pooled-number-in-data", file: "data/contrasts.json", find: '"schema": "contrast-panel/v1"', repl: '"schema": "contrast-panel/v1", "pooled_n": 160', expect: /number outside a model record/ },
  { name: "stale-index", file: "data/contrasts.json", find: '"schema": "contrast-panel/v1"', repl: '"schema": "contrast-panel/v1", "x": "y"', reindex: false, expect: /stale/ },
  { name: "missing-data", remove: "data/contrasts.json", expect: /did not load|HTTP 404/ },
  { name: "no-icon", file: "index.html", find: '<link rel="icon"', repl: '<link rel="x-icon"', expect: /no <link rel=icon>/ },
];
const run = a => spawnSync(process.execPath, [path.join(HERE, "panel_e2e.mjs"), ...a], { cwd: ROOT, env: process.env, encoding: "utf8" });
if (run(["--report", "tests/_mutants-clean.json"]).status !== 0) { console.log("FAIL: the clean page does not PASS; fix it first"); process.exit(1); }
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
  console.log(`${ok ? "caught " : "MISSED "} ${mu.name} (exit ${r.status})`);
  if (!ok) bad++;
}
fs.rmSync(path.join(ROOT, "_mutants"), { recursive: true, force: true });
console.log(bad ? `FAIL: ${bad} mutant(s) not caught` : `PASS: all ${MUTANTS.length} mutants caught`);
process.exit(bad ? 1 : 0);
