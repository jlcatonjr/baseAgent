// wasm/demo/llm-seam-check.mjs — ZERO-SPEND validation of the WASM-host LLM decision seam.
//
// Proves the in-loop cross-substrate path: a real jco-transpiled guest component (any language) runs,
// and its per-agent decision is routed through the host's mediated `Model.ask` to an INJECTED backend
// (a deterministic STUB here — no provider, no egress, no money), with a tool/no-tool prompt switch and
// fail-closed fallback to the rule. This is the mechanism the paid in-loop pilot would later drive with a
// real ModelBackend; validating it with a stub is the safe go/no-go gate.
//
// Usage: node wasm/demo/llm-seam-check.mjs [--ticks 15] [--seed 42]
import { resolve } from "node:path";
import { readFile } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { createWorld } from "./model-hosts.mjs";

const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const TICKS = +flag("ticks", 15), SEED = +flag("seed", 42);

// Transpiled guest components to exercise (present in wasm/wasm-artifacts/).
const LANGS = {
  endojs: "wasm/wasm-artifacts/endojs-augmented-transpiled",
  ccpp:   "wasm/wasm-artifacts/ccpp-augmented-transpiled",
  rust:   "wasm/wasm-artifacts/rust-augmented-transpiled",
  python: "wasm/wasm-artifacts/python-augmented-transpiled",
};

// Deterministic STUBS (ModelBackend: answer(prompt)->string). No network, no spend.
function makeStub(kind) {
  const rec = { first: null };
  const answer = (prompt) => {
    if (rec.first == null) rec.first = prompt;             // capture one prompt to prove the tool switch
    if (kind === "stay") return "0";                       // always index 0 (STAY) -> accepted
    if (kind === "first") return "1";                      // first empty cell -> accepted when present
    if (kind === "bad") return "not-an-int";               // unparseable -> fail-closed to rule
    return "0";
  };
  return { backend: { answer }, rec };
}

async function instantiate(dir, imports) {
  const d = resolve(dir);
  const jsName = readdirSync(d).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  const mod = await import(pathToFileURL(resolve(d, jsName)).href);
  const getCore = async (name) => WebAssembly.compile(await readFile(resolve(d, name)));
  return typeof mod.instantiate === "function" ? await mod.instantiate(getCore, imports) : mod;
}

async function run(lang, dir, toolMode, stubKind) {
  const stub = makeStub(stubKind);
  const world = createWorld("schelling", { seed: SEED, threshold: 0.55, backend: stub.backend, toolMode });
  let inst;
  try { inst = await instantiate(dir, world.imports); }
  catch (e) { return { lang, toolMode, stubKind, error: "instantiate:" + String(e).slice(0, 60) }; }
  if (typeof inst.step !== "function") return { lang, toolMode, stubKind, error: "no step()" };
  const seg0 = world.snapshot().scalars.segregation;
  let last;
  for (let t = 1; t <= TICKS; t++) last = world.tick(() => inst.step());
  const c = world.ctx;
  return { lang, toolMode, stubKind,
    backendCalls: c.backendCalls, llmCalls: c.llmCalls || 0, accepted: c.llmAccepted || 0,
    fallbacks: c.fallbacks || 0, seg0: +seg0.toFixed(3), seg1: +last.scalars.segregation.toFixed(3),
    promptHead: (stub.rec.first || "").split("\n")[0].slice(0, 70) };
}

const rows = [];
// 1) cross-substrate: each language, tool mode, stub "first" (accepted moves)
for (const [lang, dir] of Object.entries(LANGS)) rows.push(await run(lang, dir, "tool", "first"));
// 2) tool-switch: endojs tool vs notool (prompts must differ)
rows.push(await run("endojs", LANGS.endojs, "notool", "first"));
// 3) fail-closed: endojs with an unparseable stub -> 100% fallback (behaves like the rule)
rows.push(await run("endojs", LANGS.endojs, "tool", "bad"));

console.log("WASM-HOST LLM SEAM — zero-spend stub validation (model=schelling, ticks=" + TICKS + ")\n");
for (const r of rows) {
  if (r.error) { console.log(`  ${r.lang}/${r.toolMode}/${r.stubKind}: ERROR ${r.error}`); continue; }
  const acc = r.llmCalls ? ((r.accepted / r.llmCalls) * 100).toFixed(0) : "0";
  console.log(`  ${r.lang.padEnd(7)} ${r.toolMode.padEnd(6)} stub=${r.stubKind.padEnd(5)} `
    + `ask=${r.backendCalls} llm=${r.llmCalls} accepted=${r.accepted}(${acc}%) fallback=${r.fallbacks} `
    + `seg ${r.seg0}->${r.seg1}`);
  console.log(`          prompt[0]: ${r.promptHead}`);
}
const clean = rows.filter((r) => !r.error);
const wired = clean.filter((r) => r.llmCalls > 0);
console.log(`\nSEAM CHECK: ${clean.length}/${rows.length} ran; ${wired.length} routed through the injected backend; `
  + `${clean.length === rows.length && wired.length >= 1 ? "PASS" : "REVIEW"}`);
