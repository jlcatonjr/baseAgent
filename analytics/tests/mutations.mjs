#!/usr/bin/env node
// Mutation check of the e2e harness: each mutation breaks a copy of analytics/ in one known way, and the harness must
// FAIL on it with the expected finding. A mutation the harness passes means the harness has gone blind there.
// Usage: node analytics/tests/mutations.mjs   (same environment as e2e.mjs; AXE_PATH needed for the axe mutation)
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SRC = path.resolve(HERE, "..");
// A mutation that changes nothing would test nothing (its target text has moved): it stops the run instead.
const edit = (root, rel, fn) => {
  const p = path.join(root, rel), before = fs.readFileSync(p, "utf8"), after = fn(before);
  if (after === before) throw new Error(`mutation left ${rel} unchanged: its target text is gone`);
  fs.writeFileSync(p, after);
};
const editJSON = (root, rel, fn) => edit(root, rel, (s) => JSON.stringify(fn(JSON.parse(s))));

const MUTATIONS = [
  { name: "a table differs from its sha256", only: "ensemble", expect: "status is not an error",
    apply: (r) => edit(r, "fixtures/schelling-sweep/runs/r01/model.table.json", (s) => s.replace('"rows":[[0,', '"rows":[[0, ')) },
  { name: "a manifest run with an unknown status", only: "accounting", expect: "status is not an error",
    apply: (r) => editJSON(r, "fixtures/schelling-sweep/manifest.json", (m) => { m.runs[0].status = "lost"; return m; }) },
  { name: "no icon declared", only: "replay", expect: "declares an icon",
    apply: (r) => edit(r, "replay/index.html", (s) => s.replace(/<link rel="icon"[^>]*>\n/, "")) },
  { name: "marks without a role (axe)", only: "compare", expect: "axe light", needsAxe: true,
    apply: (r) => edit(r, "lib/ui.js", (s) => s.replace('.attr("role", "img")', "")) },
  { name: "a page error", only: "accounting", expect: "no console, page or network errors",
    apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace("function drawReasons() {", "function drawReasons() {\n  null.x;")) },
  { name: "the panel invents a label", only: "compare", expect: "prints no label the file lacks",
    apply: (r) => edit(r, "compare/compare.js", (s) => s.replace('"no label in the file"}; n = ', '"equivalent"}; n = ')) },
  { name: "a missing script (404)", only: "hub", expect: "no console, page or network errors",
    apply: (r) => fs.rmSync(path.join(r, "lib/ui.js")) },
  { name: "a counting bug in run accounting", only: "accounting", expect: "count the right runs",
    apply: (r) => edit(r, "accounting/accounting.js", (s) => s.replace('which === "both" ? r.status !== "completed"', 'which === "both" ? r.status === "failed"')) },
  { name: "file colours used without validation", only: "replay-hostile", expect: "no console, page or network errors",
    apply: (r) => edit(r, "lib/load.js", (s) => s.replace("color: safeColor(v.color)", "color: String(v.color)")) },
  { name: "no Content-Security-Policy and no colour validation", only: "replay-hostile", expect: "no console, page or network errors",
    apply: (r) => { edit(r, "lib/load.js", (s) => s.replace("color: safeColor(v.color)", "color: String(v.color)"));
      edit(r, "replay/index.html", (s) => s.replace(/<meta http-equiv="Content-Security-Policy"[^>]*>\n/, "")); } },
  { name: "the families page pools censored runs into a mean", only: "families", expect: "means use completed runs only",
    apply: (r) => edit(r, "families/families.js", (s) => s.replace('p.s.filter((x) => x.run.status === "completed").map', "p.s.map")) },
  { name: "the chosen results folder is not remembered", only: "results", expect: "remembered for this viewer",
    apply: (r) => edit(r, "results/results.js", (s) => s.replace("  store(ROOT_KEY, id);\n", "")) },
  { name: "family labels hide a parameter that differs across experiments", only: "results", expect: "name every parameter that differs",
    apply: (r) => edit(r, "lib/load.js", (s) => s.replace("const base = (c) => varying.map(", "const base = (c) => varying.slice(0, 1).map(")) },   // labels come from configLabels since round 2 (L4)
  { name: "no notice that families from several experiments may differ in code", only: "results", expect: "can't be confirmed identical",
    apply: (r) => edit(r, "families/families.js", (s) => s.replace("if (manifests.size > 1) notes.push(", "if (false) notes.push(")) },
  { name: "overflow at narrow widths", only: "compare", expect: "no horizontal overflow at 320px",
    apply: (r) => edit(r, "lib/theme.css", (s) => s + "\nmain { min-width: 700px; }\n") },
];

// Mutation modules (metaplan W0): each file in tests/mutations.d/ exports `register({ edit, editJSON, fs, path })`
// returning an array of mutations shaped like the ones above.
const MDIR = path.join(HERE, "mutations.d");
if (fs.existsSync(MDIR)) {
  // --file <part>: only the mutation modules whose file name contains <part> (and none of the built-in list), so a lane
  // can prove its own checks without running every mutation.
  const fi = process.argv.indexOf("--file"), only = fi > 0 ? process.argv[fi + 1] : null;
  if (only) MUTATIONS.length = 0;
  for (const f of fs.readdirSync(MDIR).filter((x) => x.endsWith(".mjs") && (!only || x.includes(only))).sort()) {
    const mod = await import(new URL(`mutations.d/${f}`, import.meta.url));
    MUTATIONS.push(...mod.register({ edit, editJSON, fs, path }));
  }
}

let bad = 0;
for (const m of MUTATIONS) {
  if (m.needsAxe && !process.env.AXE_PATH) { console.log(`SKIP  ${m.name} (AXE_PATH not set)`); continue; }
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "analytics-mut-"));
  fs.cpSync(SRC, root, { recursive: true, filter: (p) => !p.includes(`${path.sep}tests${path.sep}`) || p.endsWith("tests") });
  m.apply(root);
  const r = spawnSync(process.execPath, [path.join(HERE, "e2e.mjs"), "--root", root, "--only", m.only], { encoding: "utf8", env: process.env });
  const caught = r.status === 1 && r.stdout.includes(m.expect);
  console.log(`${caught ? "CAUGHT" : "MISSED"}  ${m.name}`);
  if (!caught) { bad++; console.log(r.stdout.slice(-800)); }
  fs.rmSync(root, { recursive: true, force: true });
}
console.log(bad ? `${bad} mutation(s) missed` : "every mutation caught");
process.exit(bad ? 1 : 0);
