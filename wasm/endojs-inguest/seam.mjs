// wasm/endojs-inguest/seam.mjs — the IN-GUEST replacement for ports/endojs/core/augmented.mjs (world model-guest,
// wit-model/baseagent-model.wit). The bundle config (bundle.config.mjs) resolves every import of
// ports/endojs/core/augmented.mjs to this file; ports/endojs is not edited.
//
// Reader: whoever maintains the Endo.js in-guest components or experiments/battery/inguest_cell.mjs.
//
// Same API and the same decision semantics as the native stdio seam, transport replaced:
//   native: print the ASK line, read "<idx>\n" from stdin, accept 0 <= idx < n else the rule.
//   here:   build the SAME ASK line text, convert it with askLineToTyped (typed.mjs, a verbatim mirror of the host's),
//           and call that AGENT's decider.ask(n, req, rule) -> s32; accept 0 <= idx < n else the rule.
// Agent id: the native call sites carry none (augmented.pickCtx(n, rule, ctx)). The bundle config rewrites each
// call site in models/{schelling,sugarscape,zi_traders}.mjs from `augmented.pickX(` to
// `augmented.forAgent(this).pickX(` (count-checked at build); `this` is the stepping agent and `this.aid` its
// construction index (0..n-1; none of the three seams adds agents after setup), the stable id passed to
// get-decider. Handles: one per agent id, minted lazily on that agent's first ask and dropped by endRun(); a
// refused mint (handle-cap / revoked) is remembered and that agent's asks use the rule (as the C transport).
// No current agent (uniform rule, operator default; the same in the C, C++, Python, Rust and Endo.js in-guest
// components, wasm/inguest/common/decider_transport.c): an ask through an agent-less call site (forAgent(x) with no
// integer .aid in 0..2^32-1, or an un-rewritten module-level pick*) is answered by the rule WITHOUT a host call,
// never billed to another agent, and counted (stats.noAgentAsks); run() reports a nonzero count on stderr
// (diagnostic only, the END line is unchanged). It is not a run error. None of the three seams asks without an agent.
// Untypeable ask (a line with no typed form: bare "ASK <n>", or a line the host would reject): answered by the rule
// without a host call, counted (stats.untyped), and run() returns err — as the Rust in-guest component
// (wasm/rust-inguest/src/lib.rs UNTYPED), the other line-mirror transport. (The C/C++ transport has no lines: its
// typed calls cannot be malformed, and its one no-typed-form case, a desc tag other than sugdesc/dgadesc, is
// answered by the rule.) Never expected from a port, so a mismatch is loud rather than silently answered.
//
// How a decision reaches the handle is the MODE's business (virtual:inguest-mode):
//   mode-js.mjs   (js-guest)     a plain closure over the handle; no SES.
//   mode-ses.mjs  (endojs-guest) lockdown(); the decision function is evaluated INSIDE that agent's own SES
//                                Compartment whose only endowment is the agent's hardened decider facet. The
//                                SES HOLDS verdict covers code running inside that compartment (the probe); in
//                                model runs it holds only the fixed forwarder, and this file, the model and the
//                                scheduler are trusted main-realm code.
// Enforcement (W1): this file adds no authority; the guest's reach is its import surface (Layer 1/2).
import { getDecider } from "baseagent:model/decide@0.1.0";
import { makeAgentDecide } from "virtual:inguest-mode";
import { askLineToTyped } from "./typed.mjs";

let ON = false;
export function set(on) { ON = on; }
export function on() { return ON; }

export const stats = { noAgentAsks: 0, untyped: 0, refused: 0, minted: 0 };
const slots = new Map();          // aid -> { handle, decide } | null (refused)

// jco/componentize-js presents result<decider, error> as the decider on ok and a throw on err; accept a
// { tag, val } shape as well so a binding change fails closed rather than open.
function mint(aid) {
  let h;
  try { h = getDecider(aid); } catch { return null; }
  if (h && typeof h === "object" && (h.tag === "ok" || h.tag === "err")) h = h.tag === "ok" ? h.val : null;
  return h && typeof h.ask === "function" ? h : null;
}

function deciderFor(aid) {
  if (!(Number.isInteger(aid) && aid >= 0 && aid <= 0xffffffff)) return null;
  let s = slots.get(aid);
  if (s === undefined) {
    const handle = mint(aid);
    s = handle ? { handle, decide: makeAgentDecide(aid, handle) } : null;
    if (s) stats.minted++; else stats.refused++;
    slots.set(aid, s);
  }
  return s;
}

// Drop every handle (resource drop) and reset the counters; called by run() before and after the model (single-use).
export function endRun() {
  for (const s of slots.values()) {
    const d = s && s.handle && s.handle[Symbol.dispose];
    if (typeof d === "function") { try { d.call(s.handle); } catch { /* already dropped */ } }
  }
  slots.clear(); agentApis.clear();
  stats.noAgentAsks = stats.untyped = stats.refused = stats.minted = 0;
}

// One mediated decision for agent `aid`: the native line -> typed -> decide; anything off-range -> fallback.
function via(aid, line, n, fallback) {
  const t = askLineToTyped(line);
  if (!t) { stats.untyped++; return fallback; }
  const s = deciderFor(aid);
  if (!s) return fallback;
  let v;
  try { v = s.decide(t.n, t.req, t.rule); } catch { v = -1; }
  return (Number.isInteger(v) && v >= 0 && v < n) ? v : fallback;
}

// The per-agent API: the native functions with the agent bound. Line text mirrors core/augmented.mjs exactly.
function makeApi(aid) {
  const pick = (n, rule) => {
    if (!ON || n <= 0) return rule;
    return via(aid, `ASK ${n}`, n, rule);
  };
  return {
    pick,
    pickCtx(n, rule, ctx) {
      if (!ON || n <= 0) return rule;
      let line = `ASK ${n}`;
      for (const v of ctx) line += ` ${Number(v).toFixed(4)}`;
      return via(aid, `${line} rule ${rule}`, n, rule);
    },
    pickRange(lo, hi, ruleValue) {
      if (!ON || hi < lo) return ruleValue;
      const n = hi - lo + 1;
      let idx = ruleValue - lo;
      if (idx < 0) idx = 0; if (idx >= n) idx = n - 1;
      return lo + pick(n, idx);
    },
    pickZi(role, lo, hi, bid, ask, ceiling, ruleValue) {
      if (!ON || hi < lo) return ruleValue;
      const n = hi - lo + 1;
      const v = via(aid, `ASK ${n} zi ${role} ${lo} ${hi} ${bid} ${ask} ${ceiling}`, n, -1);
      return v >= 0 ? lo + v : ruleValue;
    },
    pickDesc(n, rule, tag, feats) {
      if (!ON || n <= 0) return rule;
      let line = `ASK ${n} ${tag}`;
      for (const v of feats) line += ` ${v}`;
      return via(aid, `${line} rule ${rule}`, n, rule);
    },
  };
}
const agentApis = new Map();
// The no-current-agent API (header: uniform rule): the rule, no host call, counted in stats.noAgentAsks.
const NO_AGENT = Object.freeze({
  pick: (n, rule) => (ON && n > 0 && stats.noAgentAsks++, rule),
  pickCtx: (n, rule) => (ON && n > 0 && stats.noAgentAsks++, rule),
  pickRange: (lo, hi, rv) => (ON && hi >= lo && stats.noAgentAsks++, rv),
  pickZi: (r, lo, hi, b, a, c, rv) => (ON && hi >= lo && stats.noAgentAsks++, rv),
  pickDesc: (n, rule) => (ON && n > 0 && stats.noAgentAsks++, rule),
});
/** The seam bound to `agent` (an Agent with an integer .aid); an agent-less call answers the rule (counted). */
export function forAgent(agent) {
  const aid = agent && agent.aid;
  if (!(Number.isInteger(aid) && aid >= 0 && aid <= 0xffffffff)) return NO_AGENT;
  let api = agentApis.get(aid);
  if (!api) { api = makeApi(aid); agentApis.set(aid, api); }
  return api;
}

// The native module's agent-less exports, kept so any un-rewritten call site still links: rule, no host call, counted.
export const { pick, pickCtx, pickRange, pickZi, pickDesc } = NO_AGENT;
