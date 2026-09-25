// parse_index_ref.mjs — CANONICAL strict index parser (JS reference / source of truth for D4 inline).
// This is the exact rule to be inlined into native_augmented_host.mjs and wasm/demo/model-hosts.mjs.
// Contract: parseIndex(raw, n) -> "" on reject (NEVER a string containing a stray digit) | "<idx>".
// Rule (plan section 3): strip a leading <think>/fence block; trim; accept only if the whole trimmed
// reply is a whole-token integer OR its first whitespace-delimited token is a whole-token integer
// (/^-?\d+$/ — NOT parseInt prefix); then range-check [0,n). Rejecting prose preambles is the point:
// it prevents harvesting the incidental digit inside "## Step 1:".
export function parseIndex(raw, n) {
  if (raw == null) return "";
  let s = String(raw);
  if (s === "") return "";
  s = s.replace(/<think(?:ing)?>[\s\S]*?<\/think(?:ing)?>/i, "");   // strip one reasoning block
  s = s.replace(/```[a-zA-Z]*\n?/g, "").replace(/```/g, "");        // strip code fences
  s = s.trim();
  if (s === "") return "";
  const TOK = /^-?\d+$/;
  let tok;
  if (TOK.test(s)) tok = s;                                         // whole reply is an integer
  else {
    const first = s.split(/\s+/)[0];                                // else first whitespace token
    if (TOK.test(first)) tok = first; else return "";
  }
  const idx = parseInt(tok, 10);
  if (!Number.isInteger(idx) || idx < 0 || idx >= n) return "";     // range check [0,n)
  return String(idx);
}

// Self-check + emit actual results (for the cross-language conformance runner).
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
if (import.meta.url === `file://${process.argv[1]}`) {
  const HERE = dirname(fileURLToPath(import.meta.url));
  const fx = JSON.parse(readFileSync(resolve(HERE, "parse_index.fixtures.json"), "utf8"));
  const actual = fx.map((c) => parseIndex(c.raw, c.n));
  let fails = 0;
  fx.forEach((c, i) => { if (actual[i] !== c.expect) { fails++;
    console.error(`FAIL [${i}] raw=${JSON.stringify(c.raw)} n=${c.n} expect=${JSON.stringify(c.expect)} got=${JSON.stringify(actual[i])} (${c.why})`); } });
  if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify(actual));   // emit for cross-lang diff
  console.log(`JS parseIndex: ${fx.length - fails}/${fx.length} fixtures pass`);
  process.exit(fails ? 1 : 0);
}
