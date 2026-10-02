// Classify the addendum-1 replies (calls.jsonl -> classified.jsonl) with arms.mjs's classifier against the battery's
// stated range. Usage: node classify_addendum1.mjs <dir>   (dryrun/addendum1 or sealed/addendum1)
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { classify } from "./arms.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const DIR = resolve(HERE, process.argv[2] || "dryrun/addendum1");
const states = Object.fromEntries(JSON.parse(readFileSync(resolve(HERE, "panel_J.json"), "utf8")).states.map((s) => [s.id, s]));
const out = readFileSync(resolve(DIR, "calls.jsonl"), "utf8").split("\n").filter(Boolean).map((l) => {
  const r = JSON.parse(l), s = states[r.state];
  const c = r.error ? { cls: "infrastructure", price: null, flags: [], lenient: null } : classify(r.text, r.finish_reason, "free", s.lo, s.hi);
  return { arm: r.arm, state: r.state, ...c, finish_reason: r.finish_reason ?? null, provider: r.provider ?? null,
           model: r.model ?? null, prompt_tokens: r.prompt_tokens ?? null, cost: r.cost ?? null, role: s.role, book: null };
});
writeFileSync(resolve(DIR, "classified.jsonl"), out.map((o) => JSON.stringify(o)).join("\n") + "\n");
console.error(`${out.length} replies classified -> ${DIR}/classified.jsonl`);
