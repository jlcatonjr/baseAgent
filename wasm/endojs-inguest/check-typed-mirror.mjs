// wasm/endojs-inguest/check-typed-mirror.mjs — drift guard: the guest's typed.mjs must carry parseAskLine,
// askLineToTyped and their constants TEXTUALLY identical to experiments/battery/native_augmented_host.mjs, and the
// guest's conversion must agree with the host's on a line corpus (incl. hostile lines). Exit 1 on any difference.
// Run by wasm/scripts/build-inguest-endojs.sh before componentizing. Node only; no network.
import { readFileSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const hostSrc = readFileSync(resolve(ROOT, "experiments/battery/native_augmented_host.mjs"), "utf8");
const guestSrc = readFileSync(resolve(HERE, "typed.mjs"), "utf8");
const block = (src, start, end) => {
  const i = src.indexOf(start);
  if (i < 0) return null;
  const j = src.indexOf(end, i);
  return j < 0 ? null : src.slice(i, j + end.length);
};
const pieces = [
  ["constants", "export const ASK_MAX_N", "const ZI_ROLES = new Set([\"buyer\", \"seller\"]);"],
  ["parseAskLine", "export function parseAskLine", "\n}\n"],
  ["askLineToTyped", "export function askLineToTyped", "\n}\n"],
];
let bad = 0;
for (const [name, s, e] of pieces) {
  const h = block(hostSrc, s, e), g = block(guestSrc, s, e);
  if (!h || !g || h !== g) { bad++; console.error(`DRIFT ${name}: guest typed.mjs differs from native_augmented_host.mjs`); }
}
const host = await import(resolve(ROOT, "experiments/battery/native_augmented_host.mjs"));
const guest = await import(resolve(HERE, "typed.mjs"));
const corpus = [
  "ASK 3 0.5000 1.0000 0.0000 rule 2", "ASK 2 -0.0000 0.3333 rule 0", "ASK 9 0.6667 0.5000 0.5000 0.5000 0.5000 0.5000 0.5000 0.5000 0.5000 rule 4",
  "ASK 2 sugdesc 4 1 3 0 rule 1", "ASK 1 dgadesc 1 2 3 rule 0", "ASK 11 zi buyer 1 11 -1 -1 200", "ASK 5 zi seller 10 14 7 12 200",
  "ASK 3", "ASK 0 rule 0", "ASK 2 1 2 rule 5", "ASK 2 zi buyer 1 2 -1 -1 200 rule 0", "ASK 2 sugdesc 1 2 3 rule 0", "ASK x", "BOGUS 1",
  "ASK 2 1e400 0.5", "ASK 2 NaN 0.5 rule 0", "ASK 4097 rule 0", " ASK  2  0.1  0.2 ", "ASK 3 zi trader 1 3 -1 -1 200",
];
for (const l of corpus) {
  const a = JSON.stringify(host.askLineToTyped(l)), b = JSON.stringify(guest.askLineToTyped(l));
  if (a !== b) { bad++; console.error(`DIFF askLineToTyped(${JSON.stringify(l)}): host ${a} guest ${b}`); }
}
console.log(bad ? `typed mirror: ${bad} difference(s)` : `typed mirror: identical (3 blocks, ${corpus.length} lines)`);
process.exit(bad ? 1 : 0);
