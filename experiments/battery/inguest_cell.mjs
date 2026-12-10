// experiments/battery/inguest_cell.mjs — P0-HOST: drive ONE in-guest model component (world model-guest,
// wit-model/baseagent-model.wit) with an injected ModelBackend, returning runNativeAugmented's result shape.
//
// Reader: the operator and the agents building the language x seam in-guest components; plan
// tmp/by-week/2026-W40/wasm-in-guest-models.plan.md (v2) §1, §6 and the P0-HOST row.
//
// What the host provides: the `baseagent:model/decide` import only (plus the WASI shim, see below).
//   get-decider(agent) mints one handle per call, up to `maxHandles` (the configured agent count plus a birth
//     allowance; the caller sets it). Past the cap, or after revocation, it returns err (handle-cap | revoked).
//   decider.ask(n, req, rule) -> rebuildAskLine (typed -> the canonical native ASK line) -> mediateAskLine (the
//     SAME per-line body the native stdio driver uses: parseAskLine hardening, host templates, v1-strict parse,
//     scoring). So prompts are rendered only from host templates and equal the native leg's bytes.
//   Budget: every ask counts toward its agent's counter AND the per-guest `budget`. The per-guest budget is the
//     BINDING ceiling: agent ids are chosen by the guest, so per-agent counters are attribution, not a bound.
//     The budget counts CHARGED asks (valid requests handed to mediateAskLine, out.charged). An ask past the budget,
//     on a revoked guest or on a revoked agent is answered -1 WITHOUT a backend call (out.budgetDenied /
//     out.revokedDenied; also counted in asks and fallbacks, as a capped backend's "" would be).
//   ask is TOTAL: a jco import that throws traps the guest, so every path returns an s32.
// What the host gives up (report 17 §6.2): it no longer owns the world, so the options, the rule pick and the
// features are the guest's own reports. Accuracy from this driver is labelled accuracyProvenance =
// "guest-reported" (the native stdio driver's is the binary's report too, but there the line is the port's own
// stdout; here it is a typed call from a guest that holds every agent).
//
// Enforcement (W1): the guest's reach is its import surface (decide + WASI; Layer 1/2, read with `wasm-tools
// component wit`); the engine is V8 (Layer 3); no CPU/memory bounds on node (Layer 4 absent); caps, budget and
// revocation are host policy (Layer 5). One instance holds every agent: NO per-agent confinement (plan §6).
// WASI: the no-op stub (wasm/harness/wasi-stub.mjs; no preopens, no sockets) by default; `wasi: "full"` uses
// preview2-shim. The allow-list itself is P0-WASI-ALLOWLIST (separate work).
//
// Result: { code, endLine, guestError, charged, asks, accepted, fallbacks, malformed, observerErrors, metrics, captures,
//           accN, agree, chanceSum, accuracyProvenance, minted, refusedMints, budgetDenied, revokedDenied,
//           rebuildErrors, perAgent: { [agent]: { handles, asks, accepted, fallbacks } } }
//   code: 0 when run() returned ok with exactly one "END ..." line, else 1 (guest err, trap, or a bad END).
import { readFile } from "node:fs/promises";
import { readdirSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { newAccuracy } from "../../wasm/demo/decision-accuracy.mjs";
import { mediateAskLine, rebuildAskLine, parseEndMetrics } from "./native_augmented_host.mjs";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
export const DECIDE_IFACE = "baseagent:model/decide";

// The decide import + its accounting, without a component (so a JS mock guest can drive it in tests).
// opts: toolMode, promptMode, capture, contentless (as runNativeAugmented); observe { ask(line, prompt, idx, meta),
// end(line) }; maxHandles (default 1024); budget (default Infinity; the binding per-guest ceiling).
// Returns { imports, out, control: { revoke(), revokeAgent(id) }, finish(runResult) }.
export function makeDecideHost(backend, { toolMode = "tool", promptMode = "rich", capture = false, contentless = false,
  observe = null, maxHandles = 1024, budget = Infinity } = {}) {
  const out = { code: null, endLine: null, guestError: null, asks: 0, accepted: 0, fallbacks: 0, malformed: 0,
    observerErrors: 0, metrics: {}, captures: [], ...newAccuracy(), accuracyProvenance: "guest-reported",
    charged: 0, minted: 0, refusedMints: 0, budgetDenied: 0, revokedDenied: 0, rebuildErrors: {}, perAgent: {} };
  const notify = (name, ...a) => { const fn = observe && observe[name]; if (typeof fn !== "function") return; try { fn.apply(observe, a); } catch { out.observerErrors++; } };
  const mopts = { toolMode, promptMode, capture, contentless };
  let revoked = false;
  const revokedAgents = new Set();
  const agentRec = (id) => (out.perAgent[id] ??= { handles: 0, asks: 0, accepted: 0, fallbacks: 0 });

  // One mediated decision for `agent`; always returns an integer (total).
  function decideOne(agent, n, req, rule) {
    const rec = agentRec(agent);
    rec.asks++;
    const deny = (kind) => {
      out.asks++; out.fallbacks++; rec.fallbacks++; out[kind]++;
      if (capture) out.captures.push({ raw: "", n: 0, denied: kind });
      notify("ask", null, null, -1, { agent, denied: kind });
      return -1;
    };
    if (revoked || revokedAgents.has(agent)) return deny("revokedDenied");
    const rb = rebuildAskLine({ n, req, rule });
    if (rb.error) {
      // Same accounting as a malformed stdio line (P0-HOST-HARDEN): rule (-1), no prompt, no backend, no score.
      out.asks++; out.malformed++; out.fallbacks++; rec.fallbacks++;
      out.rebuildErrors[rb.error] = (out.rebuildErrors[rb.error] || 0) + 1;
      if (capture) out.captures.push({ raw: "", n: 0, malformed: rb.error });
      notify("ask", null, null, -1, { agent, malformed: rb.error });
      return -1;
    }
    if (out.charged >= budget) return deny("budgetDenied");   // checked after validation: a rejected request costs nothing
    out.charged++;
    const before = { accepted: out.accepted, fallbacks: out.fallbacks };
    const { idx, prompt } = mediateAskLine(rb.line, backend, mopts, out);
    rec.accepted += out.accepted - before.accepted; rec.fallbacks += out.fallbacks - before.fallbacks;
    notify("ask", rb.line, prompt, idx, { agent });
    return idx;
  }

  class Decider {
    #agent;
    constructor(agent) { this.#agent = agent; }
    ask(n, req, rule) {
      try { return decideOne(this.#agent, n, req, rule); }
      catch { out.fallbacks++; return -1; }            // defence in depth: an import throw would trap the guest
    }
  }
  function getDecider(agent) {
    if (revoked) { out.refusedMints++; throw "revoked"; }           // jco: a thrown non-Error = the err payload
    if (out.minted >= maxHandles) { out.refusedMints++; throw "handle-cap"; }
    out.minted++; agentRec(agent).handles++;
    return new Decider(agent);
  }

  function finish(res) {
    if (res && res.ok !== undefined) {
      const line = res.ok;
      if (typeof line === "string" && line.startsWith("END ") && !line.includes("\n")) {
        out.endLine = line; notify("end", line); parseEndMetrics(line, out.metrics); out.code = 0;
      } else { out.guestError = "bad END line: " + String(line).slice(0, 120); out.code = 1; }
    } else { out.guestError = String(res && res.err !== undefined ? res.err : "no result").slice(0, 500); out.code = 1; }
    return out;
  }

  return {
    imports: { [DECIDE_IFACE]: { Decider, getDecider } },
    out,
    control: { revoke: () => { revoked = true; }, revokeAgent: (id) => { revokedAgents.add(id); } },
    finish,
  };
}

// Load a jco-transpiled component dir (`jco transpile --instantiation async`) as `(imports) => instance`.
export async function loadModelGuest(dir) {
  const d = resolve(ROOT, dir);
  const js = readdirSync(d).find((f) => f.endsWith(".js") && !f.endsWith(".d.ts"));
  if (!js) throw new Error(`no transpiled component .js in ${d}`);
  const mod = await import(pathToFileURL(resolve(d, js)).href);
  const getCore = (n) => readFile(resolve(d, n)).then((b) => WebAssembly.compile(b));
  return (imports) => mod.instantiate(getCore, imports);
}

// Run one in-guest cell. `dir` = transpiled component dir, or pass `instantiate` ((imports) => instance with
// run(args)), e.g. a JS mock guest. `args` are the native CLI args (no "--augmented": the seam is armed unless
// the guest is given "--no-ask"). Returns the result shape documented above. Never throws for a guest failure.
// One fresh instance per call: the C/C++ model components and the test component are SINGLE-USE (a second run() on
// one instance returns err "single-use instance"; wasm/inguest/common/decider_transport.c).
export async function runInGuestCell({ dir, instantiate, args = [], backend, wasi = "stub", ...opts }) {
  const host = makeDecideHost(backend, opts);
  const w = await import(pathToFileURL(resolve(ROOT, "wasm/harness/wasi-stub.mjs")).href);
  const WASI = wasi === "full" ? (await w.buildWasiImports({ full: true })).imports : w.wasiImports;
  let res;
  try {
    const make = instantiate || (await loadModelGuest(dir));
    const inst = await make({ ...WASI, ...host.imports });
    // jco: result<string,string> export returns the ok value and THROWS a ComponentError (payload = err) on err.
    try { res = { ok: inst.run(args) }; }
    catch (e) { res = { err: e && e.payload !== undefined ? e.payload : `trap: ${e && e.message ? e.message : e}` }; }
  } catch (e) { res = { err: `instantiate: ${e && e.message ? e.message : e}` }; }
  return host.finish(res);
}
