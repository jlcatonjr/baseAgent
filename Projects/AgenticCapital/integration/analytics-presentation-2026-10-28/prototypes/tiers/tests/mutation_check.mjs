#!/usr/bin/env node
// Mutation check of tests/tiers_e2e.mjs. The clean page must PASS; each broken copy (_mutants/<name>/, gitignored) must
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
  { name: "swap-band-order", file: "js/app.js", find: "for (const band of m.bands) {", repl: "for (const band of [m.bands[1], m.bands[0], ...m.bands.slice(2)]) {", expect: /band order/ },
  { name: "hide-confirmatory", file: "js/app.js", find: "on = !t.optional || shown.has(t.id);", repl: "on = shown.has(t.id);", expect: /confirmatory band not visible/ },
  { name: "t0-label-in-confirmatory", file: "js/app.js", find: "for (const row of band.rows) {", repl: 'for (const row of (band.tier === "confirmatory" ? [...band.rows, m.bands[1].rows[0]] : band.rows)) {', expect: /non-confirmatory string inside the Confirmatory band/ },
  { name: "label-truncated", file: "js/app.js", find: '"data-tier": it.tier }, it.text);', repl: '"data-tier": it.tier }, it.text.split(" ")[0]);', expect: /verbatim .* shows/ },
  { name: "cross-model-mean", file: "js/app.js", find: "function render() {", repl: "function render() { const __m = d3.mean(DATA.models, m => m.bands.length); void __m;", expect: /aggregation primitive/ },
  { name: "aggregate-text", file: "js/app.js", find: 'el("live").textContent = `', repl: 'el("live").textContent = `Average across models. ', expect: /cross-model aggregate/ },
  { name: "banner-not-sticky", file: "css/tiers.css", find: "position:sticky", repl: "position:static", expect: /banner not visible/ },
  { name: "code-text-marker-dropped", file: "js/app.js", find: "if (it.code_text) f.append(", repl: "if (false) f.append(", expect: /code-text marker/ },
  { name: "rule-missing-on-focus", file: "js/app.js", find: 'ruleLines(box, it.rule, "Rule (label_map.json)");', repl: "", expect: /detail lacks the rule/ },
  { name: "arrowdown-broken", file: "js/app.js", find: 'else if (e.key === "ArrowDown" && ri < rows.length - 1) to = covering(rows[ri + 1], col);', repl: "", expect: /ArrowDown did not/ },
  { name: "table-twin-drops-t0", file: "js/app.js", find: "for (const b of m.bands) {\n      if (b.title_item)", repl: 'for (const b of m.bands.filter(b => b.tier !== "t0")) {\n      if (b.title_item)', expect: /table twin lacks/ },
  { name: "denom-line-dropped", file: "js/app.js", find: 'if (c.denom) g.append(h("p", { class: "denom" }, denomText(c.denom)));', repl: "", expect: /lacks its denominator line/ },
  { name: "pooled-number-in-data", file: "data/tiers.json", find: '"schema": "tiers/v1"', repl: '"schema": "tiers/v1", "pooled_n": 160', expect: /number outside a model record/ },
  { name: "stale-index", file: "data/tiers.json", find: '"schema": "tiers/v1"', repl: '"schema": "tiers/v1", "x": "y"', reindex: false, expect: /stale/ },
  { name: "missing-data", remove: "data/tiers.json", expect: /did not load|HTTP 404/ },
  { name: "no-icon", file: "index.html", find: '<link rel="icon"', repl: '<link rel="x-icon"', expect: /no <link rel=icon>/ },
];
const run = a => spawnSync(process.execPath, [path.join(HERE, "tiers_e2e.mjs"), ...a], { cwd: ROOT, env: process.env, encoding: "utf8" });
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
