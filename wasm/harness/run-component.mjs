// wasm/harness/run-component.mjs — instantiate an OPERATOR-BUILT, jco-transpiled component with a
// jco/Component-Model-shaped host and prove it runs LIVE (the real compiled wasm calls its imports
// through the Canonical ABI). This is the Level-2 behavioural gate for a real .component.wasm.
//
//   node wasm/harness/run-component.mjs <transpiled-dir>
//
// The Component-Model host shape differs from the plain mock host (audit/W-rust Level-2 reconciliation
// point): each import namespace must expose the RESOURCE CLASS (View/StreamHandle/Handle/Model) plus
// the accessor; `result<string,ask-error>` is return-on-ok / THROW-on-err; `option<f64>` is
// undefined|number; `tuple<u32,u32>` is [a,b]. The backend still lives ONLY in a host closure — the
// guest cannot reach it; `ask()` is the sole, mediated path.
import { resolve } from "node:path";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";

const dir = process.argv[2];
if (!dir) { console.error("usage: node run-component.mjs <transpiled-dir>"); process.exit(2); }
const abs = resolve(dir);

let backendCalls = 0;
const backend = { answer: (p) => { backendCalls++; return "stay"; } };   // deterministic; never in the guest's world
let revoked = false;
const called = new Set();

class View {
  here() { called.add("locale"); return { x: 0, y: 0 }; }
  census(tag) { called.add("locale"); return [1, 3]; }        // (same, other) -> minority -> may move
  emptyCells() { called.add("locale"); return [{ x: 1, y: 0 }, { x: 2, y: 2 }]; }
  resourceAt(c) { return 0; }
  moveTo(c) { called.add("locale"); }
}
class StreamHandle {
  #s = 0x9e3779b9 >>> 0;
  #next() { this.#s = (this.#s + 0x6d2b79f5) >>> 0; let t = this.#s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
  next() { called.add("rng"); return this.#next(); }
  intBelow(n) { called.add("rng"); return Math.floor(this.#next() * n) >>> 0; }
}
class Handle {
  postBid(p) { called.add("market"); }
  postAsk(p) { called.add("market"); }
  bestBid() { called.add("market"); return undefined; }      // option<f64> none -> guest posts a bid
  bestAsk() { return undefined; }
  myFill() { return undefined; }
}
class Model {
  ask(prompt) {
    called.add("model-access");
    if (revoked) throw { tag: "refused", val: "revoked" };   // result err path (jco throw convention)
    return backend.answer(prompt);                            // ok path: the mediated completion string
  }
}

// WASI backend selection (Phase-0 engine-guest upgrade, 2026-09-06). A LIGHT guest (Rust/C/Endo.js)
// links only the WASI-light surface the no-op stub already covers; an EMBEDDED-ENGINE guest
// (componentize-py's CPython) links more. The rule is PRINCIPLED, not a sockets proxy (audit G1): read
// the guest's ACTUAL wasi imports off its `imports['wasi:...']` destructure sites — not stray text
// (audit G4) — and use real preview2-shim WASI iff the guest imports ANY wasi interface the no-op stub
// does NOT provide. That makes it impossible to grade an engine guest on an incomplete stub (the F4
// silent-pass), for ANY heavy surface (sockets, extra filesystem, a future engine), not just sockets.
const jsName = (await import("node:fs")).readdirSync(abs).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
const jsSrc = await readFile(resolve(abs, jsName), "utf8");
const importedWasi = new Set([...jsSrc.matchAll(/imports\[['"](wasi:[^'"]+)['"]\]/g)].map((m) => m[1]));
const { wasiImports: stubImports, buildWasiImports } = await import("./wasi-stub.mjs");
const stubKeys = new Set(Object.keys(stubImports));
const missingFromStub = [...importedWasi].filter((k) => !stubKeys.has(k));
const { imports: wasiImports, backend: wasiBackend } = await buildWasiImports({ full: missingFromStub.length > 0 });
console.log(`  WASI backend: ${wasiBackend}` + (missingFromStub.length ? `\n  (guest imports beyond the stub: ${missingFromStub.sort().join(", ")})` : ""));
const imports = {
  ...wasiImports,
  "baseagent:abm/locale": { View, getView: () => new View() },
  "baseagent:abm/rng": { StreamHandle, getStream: () => new StreamHandle() },
  "baseagent:abm/market": { Handle, getHandle: () => new Handle() },
  "baseagent:abm/model-access": { Model, getModel: () => new Model() },
};

const mod = await import(pathToFileURL(resolve(abs, jsName)).href);
const getCore = async (name) => WebAssembly.compile(await readFile(resolve(abs, name)));

const results = [];
const ok = (n, c, d = "") => results.push({ n, pass: !!c, d });
try {
  const inst = await mod.instantiate(getCore, imports);
  const alive = inst.step();
  ok("liveness:real-component-step-returns-bool", typeof alive === "boolean", `step()=${alive}`);
  ok("liveness:calls-capabilities-through-canonical-ABI", called.size > 0, [...called].sort().join(","));
  ok("mediation:ask-reached-the-host-backend", backendCalls > 0, `backend called ${backendCalls}x`);
  ok("confinement:guest-holds-no-backend-ref", !Object.values(imports).some((ns) => Object.values(ns).includes(backend)));
} catch (e) {
  ok("instantiate", false, e && e.message ? e.message : String(e));
}
for (const r of results) console.log(`  ${r.pass ? "PASS" : "FAIL"}  ${r.n}${r.d ? "  (" + r.d + ")" : ""}`);
const passed = results.every((r) => r.pass);
console.log(passed ? "\nREAL component ran live + mediated + confined (Level-2)." : "\nLevel-2 component run FAILED.");
process.exit(passed ? 0 : 1);
