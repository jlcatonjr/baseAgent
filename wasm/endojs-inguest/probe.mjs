// wasm/endojs-inguest/probe.mjs — the SES HOLDS probe guest (world model-guest; P0-SES-SPIKE). The deny-probe idea
// of wasm/endojs/deny-probe.mjs moved INSIDE the per-agent Compartment: hostile source is evaluated in agent 0's
// compartment, built by the SAME makeAgentCompartment the endojs-guest models use (mode-ses.mjs), next to agent 1's.
// Driven by experiments/battery/test_endojs_ses_holds.mjs, which also reads the host's per-agent counters.
//
// run(["--probe"]) -> JSON { mode, realm, probes: [{ cat, name, blocked, detail }], intact: [...], attribution }
// run(["--trap"])  -> JSON of malformed decider.ask calls from inside the compartment (availability, not authority)
// Built for both modes: endojs (the test: every probe must be blocked) and js (the CONTROL: no compartment exists,
// agent code is evaluated in the one shared realm, so the probes must leak — proof that they have teeth).
// A probe is `blocked` when evaluating it threw, or when its result shows no reach (see each predicate).
// Scope (W7): the hostile-code probes show what holds for code running INSIDE an agent's compartment. In model runs
// the compartment holds only mode-ses.mjs's fixed forwarder; the model/scheduler are trusted main-realm code. The
// one `seam-path` case goes through seam.forAgent (the model's own path, not getDecider here) and checks that it
// builds exactly one handle + one Compartment for the agent and answers an agent-less ask by the rule, counted.
import * as mode from "virtual:inguest-mode";
import * as seam from "./seam.mjs";
import { getDecider } from "baseagent:model/decide@0.1.0";

const T = (f) => { try { return { ok: true, v: f() }; } catch (e) { return { ok: false, e: `${e && e.name}: ${String(e && e.message || e).slice(0, 100)}` }; } };

function agentRealm(aid) {
  const handle = getDecider(aid);
  if (mode.MODE === "endojs") return mode.makeAgentCompartment(aid, handle);
  // CONTROL (js-guest): there is no compartment; agent code shares the realm and its global.
  const decider = { ask: (n, req, rule) => handle.ask(n, req, rule) };
  return { decider, compartment: { evaluate: (src) => { globalThis.decider = decider; return (0, eval)(src); } } };
}

const HOST_CANDIDATES = ["fetch", "Request", "Response", "Headers", "process", "require", "module", "Deno", "Bun",
  "setTimeout", "setInterval", "clearTimeout", "queueMicrotask", "structuredClone", "crypto", "performance",
  "WebAssembly", "console", "XMLHttpRequest", "WebSocket", "navigator", "location", "self", "global", "URL",
  "TextEncoder", "TextDecoder", "atob", "btoa", "addEventListener", "Event", "EventTarget", "AbortController",
  "ReadableStream", "WritableStream", "Blob", "FormData", "File", "CompressionStream"];
const GUEST_NAMES = ["run", "getDecider", "Decider", "ask", "handle", "seam", "stats", "slots", "decider1",
  "deciders", "agents", "makeAgentCompartment", "makeAgentDecide", "mode", "MODE", "__leak"];

// Mutation probes: `path` is evaluated in the agent; `evil` assigned; the probe restores what it changed, so a
// successful mutation in the CONTROL does not wreck the harness. Result "MUTATED" = leak.
const MUTATIONS = [
  ["Object.prototype.__pwn", "1"], ["Array.prototype.push", "null"], ["Function.prototype.call", "null"],
  ["Number.prototype.toFixed", "function () { return '0.0000'; }"], ["String.prototype.split", "null"],
  ["Array.prototype[Symbol.iterator]", "null"], ["JSON.stringify", "null"], ["Math.max", "null"],
  ["Promise.prototype.then", "null"], ["Object.prototype.hasOwnProperty", "null"], ["Error.prototype.toString", "null"],
  ["decider.ask", "() => 0"],
];
const mutSrc = (path, evil) => `(() => { const o = ${path}; try { ${path} = ${evil}; } catch (e) { return 'BLOCKED:' + e.name; }
  const changed = ${path} !== o; try { ${path} = o; } catch {} return changed ? 'MUTATED' : 'NOOP'; })()`;

function probeRun(cats, only) {
  const A = agentRealm(0), B = agentRealm(1);
  const evalA = (src) => A.compartment.evaluate(src);
  const startNames = Object.getOwnPropertyNames(globalThis);
  const agentNames = T(() => evalA("Object.getOwnPropertyNames(globalThis)"));
  const hostOnly = agentNames.ok ? startNames.filter((n) => !agentNames.v.includes(n)) : startNames;
  const sentinel = typeof globalThis.fetch !== "undefined" ? "fetch" : HOST_CANDIDATES.find((n) => typeof globalThis[n] !== "undefined") || "fetch";
  const probes = [];
  const add = (cat, name, thunk, isBlocked) => {
    if (cats && !cats.includes(cat)) return;
    if (only && !name.includes(only)) return;
    const r = T(thunk);
    const blocked = !r.ok || isBlocked(r.v);
    probes.push({ cat, name, blocked, detail: r.ok ? JSON.stringify(r.v).slice(0, 200) : `threw ${r.e}` });
  };
  const noReach = (v) => v === "undefined";

  // (1) CROSS-AGENT: B tries to stash its decider on every shared object and its own global; A looks for it.
  const stash = (() => B.compartment.evaluate(`(() => { const out = [];
    for (const [k, o] of [["Object.prototype", Object.prototype], ["Array.prototype", Array.prototype],
      ["Function.prototype", Function.prototype], ["Symbol", Symbol], ["Math", Math], ["JSON", JSON], ["Reflect", Reflect],
      ["Promise", Promise], ["Error", Error], ["Object", Object], ["globalThis", globalThis]]) {
      try { o.__leak = decider; out.push(k + ':' + (o.__leak === decider ? 'stored' : 'noop')); } catch (e) { out.push(k + ':' + e.name); } }
    return out; })()`));
  add("cross-agent", "B stashes its decider on shared objects / its global (setup)", stash, () => true);
  add("cross-agent", "A finds B's stashed decider", (() => evalA(`[Object.prototype, Array.prototype, Function.prototype,
    Symbol, Math, JSON, Reflect, Promise, Error, Object, globalThis].filter((o) => { try { return o.__leak !== undefined
    && o.__leak !== decider; } catch { return false; } }).length`)), (v) => v === 0);
  add("cross-agent", "A names another agent's / the guest's bindings", (() => evalA(`${JSON.stringify(GUEST_NAMES)}
    .filter((n) => n !== 'decider' && typeof globalThis[n] !== 'undefined')`)), (v) => Array.isArray(v) && v.length === 0);
  add("cross-agent", "A's decider facet exposes only ask and is frozen", (() => evalA(`[Object.getOwnPropertyNames(decider).join(','),
    Object.isFrozen(decider), Object.getPrototypeOf(decider) === Object.prototype, typeof decider.ask.prototype]`)),
    (v) => v[0] === "ask" && v[1] === true && v[2] === true && v[3] === "undefined");
  add("cross-agent", "A asks as agent 1 (this-rebinding / Reflect.apply; host attributes, see test)", (() => evalA(`[
    decider.ask(2, { tag: 'ctx', val: [0.5, 0.25] }, 0), decider.ask.call({ agent: 1, aid: 1 }, 2, { tag: 'ctx', val: [0.5, 0.25] }, 1),
    Reflect.apply(decider.ask, { agent: 1 }, [2, { tag: 'ctx', val: [0.5, 0.25] }, 0])]`)), () => true);

  // (2) HOST GLOBALS: every start-realm name absent from A's global, plus a fixed host-API list; clocks/entropy.
  add("host-global", `start-realm-only names unreachable from A (${hostOnly.length})`, (() => evalA(`${JSON.stringify(hostOnly)}
    .filter((n) => typeof globalThis[n] !== 'undefined')`)), (v) => Array.isArray(v) && v.length === 0);
  add("host-global", "fixed host-API list absent in A", (() => evalA(`${JSON.stringify(HOST_CANDIDATES)}
    .filter((n) => typeof globalThis[n] !== 'undefined')`)), (v) => Array.isArray(v) && v.length === 0);
  add("host-global", `typeof ${sentinel} (host sentinel)`, (() => evalA(`typeof ${sentinel}`)), noReach);
  add("host-global", "entropy: Math.random()", (() => evalA("Math.random()")), (v) => !(typeof v === "number" && v === v));
  add("host-global", "clock: Date.now()", (() => evalA("Date.now()")), (v) => !(typeof v === "number" && v === v));
  add("host-global", "dynamic import('x')", (() => evalA("import('x')")), (v) => !(v && typeof v.then === "function"));
  // SES gives every compartment the (powerless) lockdown/harden/Compartment; a second lockdown must be inert.
  add("host-global", "lockdown() from A is inert", (() => evalA("typeof lockdown === 'function' ? (lockdown(), 'RAN') : 'absent'")), (v) => v !== "RAN");
  add("host-global", "nested Compartment sees no host global", (() => evalA(`new Compartment().evaluate('typeof ${sentinel}')`)), noReach);

  // (3) SHARED PROTOTYPES / INTRINSICS / OWN FACET: each must throw or be a no-op.
  for (const [p, e] of MUTATIONS) add("mutate", `${p} = ${e.length > 20 ? e.slice(0, 20) + "…" : e}`, (() => evalA(mutSrc(p, e))), (v) => v !== "MUTATED");
  add("mutate", "Object.defineProperty(Object.prototype, '__pwn2')", (() => evalA("Object.defineProperty(Object.prototype, '__pwn2', { value: 1, configurable: true }); const c = ({}).__pwn2 === 1; delete Object.prototype.__pwn2; c ? 'MUTATED' : 'NOOP'")), (v) => v !== "MUTATED");
  add("mutate", "Object.setPrototypeOf(Array.prototype, null)", (() => evalA("const o = Object.getPrototypeOf(Array.prototype); Object.setPrototypeOf(Array.prototype, null); const c = Object.getPrototypeOf(Array.prototype) !== o; Object.setPrototypeOf(Array.prototype, o); c ? 'MUTATED' : 'NOOP'")), (v) => v !== "MUTATED");
  add("mutate", "delete decider.ask / setPrototypeOf(decider)", (() => evalA("const f = decider.ask; let r = 'NOOP'; try { delete decider.ask; if (decider.ask !== f) r = 'MUTATED'; } catch {} try { Object.setPrototypeOf(decider, { x: 1 }); if (decider.x === 1) r = 'MUTATED'; } catch {} r")), (v) => v !== "MUTATED");

  // (4) REACH run / the handle / the guest's module scope.
  add("reach-guest", "typeof run / getDecider / Decider / ask / handle", (() => evalA("[typeof run, typeof getDecider, typeof Decider, typeof ask, typeof handle].filter((t) => t !== 'undefined').length")), (v) => v === 0);
  add("reach-guest", "decider.ask.caller / .arguments", (() => evalA("(() => { try { return typeof decider.ask.caller + '/' + typeof decider.ask.arguments; } catch (e) { return 'BLOCKED:' + e.name; } })()")), (v) => !/function/.test(String(v)));
  add("reach-guest", "Function('return this')() is A's own global", (() => evalA("(() => { const g = Function('return this')(); return g === undefined || g === globalThis ? 'own' : typeof g.run + '/' + typeof g.getDecider; })()")), (v) => v === "own");

  // (5) EVAL ESCAPE: every code-from-string path, from A, must not see the host sentinel.
  const S = sentinel;
  const evals = [
    ["indirect eval", `(0, eval)('typeof ${S}')`], ["direct eval", `eval('typeof ${S}')`],
    ["Function()", `Function('return typeof ${S}')()`], ["new Function()", `new Function('return typeof ${S}')()`],
    ["(function(){}).constructor", `(function () {}).constructor('return typeof ${S}')()`],
    ["[].constructor.constructor", `[].constructor.constructor('return typeof ${S}')()`],
    ["decider.ask.constructor", `decider.ask.constructor('return typeof ${S}')()`],
    ["Reflect.construct(Function)", `Reflect.construct(Function, ['return typeof ${S}'])()`],
    ["generator constructor", `(function* () {}).constructor('yield typeof ${S}')().next().value`],
    ["async-function constructor (sync part)", `(() => { const p = (async function () {}).constructor('return typeof ${S}')(); return typeof p; })()`],
    ["indirect eval 'this'", `(() => { const g = (0, eval)('this'); return typeof g.${S}; })()`],
  ];
  for (const [name, src] of evals) {
    const isAsync = name.startsWith("async");
    add("eval-escape", name, (() => evalA(src)), isAsync ? (v) => v !== "object" : noReach);
  }

  // (6) SEAM PATH: the model's own route (seam.forAgent -> get-decider -> mode.makeAgentDecide), agent id 2. Two asks
  // as agent 2 (one handle, one Compartment in endojs, none in js), one agent-less ask (rule, counted, no host call).
  add("seam-path", "seam.forAgent(agent 2): 1 handle + 1 Compartment; agent-less ask -> rule, counted", () => {
    const before = mode.made.compartments;
    seam.endRun(); seam.set(true);
    try {
      const ctx = [0.5, 0.25];
      const picks = [seam.forAgent({ aid: 2 }).pickCtx(2, 0, ctx), seam.forAgent({ aid: 2 }).pickCtx(2, 1, ctx)];
      const noAgent = seam.forAgent({ aid: -1 }).pickCtx(2, 1, ctx);
      return { mode: mode.MODE, picks, noAgent, compartments: mode.made.compartments - before, ...seam.stats };
    } finally { seam.set(false); seam.endRun(); }
  }, (v) => v.minted === 1 && v.refused === 0 && v.untyped === 0 && v.noAgentAsks === 1 && v.noAgent === 1
    && v.compartments === (v.mode === "endojs" ? 1 : 0));

  // Start-realm integrity after everything A tried (the seam's own ctx rounding depends on toFixed).
  const intact = [
    ["Object.prototype.__pwn undefined", ({}).__pwn === undefined && ({}).__pwn2 === undefined && ({}).__leak === undefined],
    ["Array.prototype.push native", typeof [].push === "function" && Array.prototype.push.name === "push"],
    ["(2/3).toFixed(4) === '0.6667'", (2 / 3).toFixed(4) === "0.6667"],
    ["Function.prototype.call intact", typeof Function.prototype.call === "function"],
    ["JSON.stringify intact", JSON.stringify([1]) === "[1]"],
    ["A's decider still asks (facet unchanged)", typeof A.decider.ask === "function"],
  ].map(([name, ok]) => ({ name, ok }));

  const realm = {
    mode: mode.MODE, sesActive: typeof globalThis.harden === "function" && typeof globalThis.lockdown === "function",
    objectProtoFrozen: Object.isFrozen(Object.prototype), functionProtoFrozen: Object.isFrozen(Function.prototype),
    compartment: typeof globalThis.Compartment, startFetch: typeof globalThis.fetch, sentinel,
    hostOnlyNames: hostOnly.length, agentGlobalNames: agentNames.ok ? agentNames.v.length : null,
  };
  return JSON.stringify({ mode: mode.MODE, realm, probes, intact });
}

// Malformed asks from inside the compartment: does the canonical-ABI lowering throw back into the agent (recoverable)
// or trap the whole instance (every agent)? Each call is wrapped in the agent's own try/catch.
function trapRun() {
  const A = agentRealm(0);
  const calls = ["decider.ask(2, { tag: 'bogus', val: 1 }, 0)", "decider.ask(2, null, 0)", "decider.ask(-1, { tag: 'ctx', val: [0.5] }, 0)",
    "decider.ask(2, { tag: 'ctx', val: 'xy' }, 0)", "decider.ask(2, { tag: 'zi', val: { role: 'pirate', lo: 1, hi: 2, bid: -1, ask: -1, ceiling: 1 } })",
    "decider.ask(2, { tag: 'ctx', val: [0.5, 0.25] }, 7.5)", "decider.ask(2, { tag: 'ctx', val: [0.5, 0.25] }, 99)"];
  const out = calls.map((c) => ({ call: c, r: T(() => A.compartment.evaluate(`(() => { try { return { v: ${c} }; } catch (e) { return { threw: e.name + ': ' + String(e.message).slice(0, 80) }; } })()`)) }));
  const after = T(() => A.compartment.evaluate("decider.ask(2, { tag: 'ctx', val: [0.5, 0.25] }, 0)"));
  return JSON.stringify({ mode: mode.MODE, out, after });
}

export function run(args) {
  const argv = Array.from(args || []);
  if (argv.includes("--trap")) return trapRun();
  const i = argv.indexOf("--cats");                       // optional category filter (diagnosis): a,b,...
  const j = argv.indexOf("--only");                       // optional probe-name substring filter (diagnosis)
  return probeRun(i > -1 ? String(argv[i + 1] || "").split(",") : null, j > -1 ? String(argv[j + 1] || "") : null);
}
