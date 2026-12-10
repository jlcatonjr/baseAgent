// Classify every reply of a run directory (calls.jsonl -> classified.jsonl) with arms.mjs's classifier, against the
// range its prompt stated. Usage: node classify.mjs <dir>   (dryrun/ or sealed/)
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { classify } from "./arms.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const DIR = resolve(HERE, process.argv[2] || "dryrun");
const states = Object.fromEntries(["P", "N"].flatMap((p) =>
  JSON.parse(readFileSync(resolve(HERE, `panel_${p}.json`), "utf8")).states.map((s) => [s.id, s])));
const answerOf = (arm) => (arm === "RU" || arm === "RP" ? "free" : arm.split(".")[2]);
const out = [];
for (const line of readFileSync(resolve(DIR, "calls.jsonl"), "utf8").split("\n").filter(Boolean)) {
  const r = JSON.parse(line), s = states[r.state];
  const ans = answerOf(r.arm);
  const [lo, hi] = s.id.startsWith("P") ? [s.w_lo, s.w_hi] : [s.lo, s.hi];
  const c = r.error ? { cls: "infrastructure", price: null, flags: [], lenient: null } : classify(r.text, r.finish_reason, ans, lo, hi);
  out.push({ arm: r.arm, state: r.state, ...c, finish_reason: r.finish_reason ?? null, provider: r.provider ?? null,
             model: r.model ?? null, prompt_tokens: r.prompt_tokens ?? null, cost: r.cost ?? null, role: s.role,
             book: s.book ?? null });
}
writeFileSync(resolve(DIR, "classified.jsonl"), out.map((o) => JSON.stringify(o)).join("\n") + "\n");
console.error(`${out.length} replies classified -> ${DIR}/classified.jsonl`);
