// Part 2 of pre-registration addendum 1: every in-guest zi build must reproduce its native counterpart's prompt
// sequence byte for byte at Panel N's settings (seeds 0..24, --steps 40, the first 400 prompts per cell), on a
// recording stub that answers "" (no LLM call). Writes confirm_inguest_prompts.json; exits 1 on any mismatch.
// Not sealed: it involves no model reply.
//
// Run: node experiments/battery/framing_substudy/confirm_inguest_prompts.mjs
import { createHash } from "node:crypto";
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { NATIVE_AUGMENTED, runNativeAugmented } from "../native_augmented_host.mjs";
import { loadModelGuest, runInGuestCell } from "../inguest_cell.mjs";
import { SUBSTRATES } from "../substrate_keys.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..", "..");
const SEEDS = 25, STEPS = 40, PERCELL = 400;
const BUILDS = ["c-wasm-inguest", "cpp-wasm-inguest", "rust-wasm-inguest", "julia-wasm-inguest", "python-wasm-inguest",
                "js-guest", "endojs-guest"];
const sha = (a) => createHash("sha256").update(a.join("\u0000")).digest("hex");
const recorder = () => { const kept = []; return { kept, backend: { answer: (p) => { if (kept.length < PERCELL) kept.push(p); return ""; } } }; };
const abs = (p) => (p.includes("/") ? resolve(ROOT, p) : p);

const nativeCache = {};
async function nativeSeq(sub, seed) {
  const k = `${sub}:${seed}`;
  if (nativeCache[k]) return nativeCache[k];
  const reg = NATIVE_AUGMENTED[sub].zi, r = recorder();
  await runNativeAugmented(abs(reg.cmd), [...reg.pre.map(abs), ...(reg.args || []), "--steps", String(STEPS), "--seed", String(seed)],
                           r.backend, { promptMode: "rich" });
  return (nativeCache[k] = r.kept);
}

const out = { settings: { seeds: [0, SEEDS - 1], steps: STEPS, percell: PERCELL }, builds: {}, verdict: "PASS" };
for (const key of BUILDS) {
  const spec = SUBSTRATES[key];
  let inst = await loadModelGuest(resolve(ROOT, spec.dir, "transpiled", spec.singleComponent ? "model" : "zi"));
  if (spec.socketsDeny) {
    const { makeSocketsDeny } = await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-sockets-deny.mjs")).href);
    const deny = makeSocketsDeny(), base = inst;
    inst = (imports) => base({ ...deny, ...imports });
  }
  const reg = NATIVE_AUGMENTED[spec.argsFrom].zi, res = { native: spec.argsFrom, cells: 0, match: 0, first_mismatch: null };
  for (let seed = 0; seed < SEEDS; seed++) {
    const nat = await nativeSeq(spec.argsFrom, seed), r = recorder();
    const g = await runInGuestCell({ instantiate: inst, args: [...(reg.args || []), "--steps", String(STEPS), "--seed", String(seed)],
                                     backend: r.backend, promptMode: "rich" });
    res.cells++;
    const i = nat.findIndex((p, j) => p !== r.kept[j]);
    if (g.code === 0 && nat.length === PERCELL && r.kept.length === nat.length && i === -1) res.match++;
    else if (!res.first_mismatch) res.first_mismatch = { seed, guest_code: g.code, native_len: nat.length, guest_len: r.kept.length,
                                                         index: i, native: nat[i] ?? null, guest: r.kept[i] ?? null };
  }
  res.verdict = res.match === res.cells ? "PASS" : "FAIL";
  if (res.verdict === "FAIL") out.verdict = "FAIL";
  out.builds[key] = res;
  console.error(`${key} vs ${spec.argsFrom}: ${res.match}/${res.cells}`);
}
out.native_sequence_sha256 = Object.fromEntries(Object.entries(nativeCache).map(([k, v]) => [k, sha(v)]));
writeFileSync(resolve(HERE, "confirm_inguest_prompts.json"), JSON.stringify(out, null, 1) + "\n");
console.log(`verdict ${out.verdict}`);
process.exit(out.verdict === "PASS" ? 0 : 1);
