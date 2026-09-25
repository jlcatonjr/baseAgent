// augmented.mjs — the Route-C AUGMENTED decision seam for the Endo.js port (native-LLM mediation over
// stdio). Mirrors ports/c/core/ba_augmented.h and the WASM model-access seam: when armed (--augmented),
// each discrete choice is mediated by a host (stdout "ASK <n>" / stdin "<idx>"), fail-closed to the rule
// on any error. Inert otherwise. PARITY: the caller draws its rule pick first, then passes it here; this
// helper draws NO rng, so an all-fallback augmented run is byte-identical to the deterministic run.
import { readSync } from "node:fs";

let ON = false;
export function set(on) { ON = on; }
export function on() { return ON; }

// Synchronous single-line read from fd 0 (the host writes one "<idx>\n" per ASK). Blocking pipe read;
// EAGAIN (non-blocking stdin) is spun on. Returns "" on EOF/error.
function readLineSync() {
  const buf = Buffer.alloc(64);
  let s = "";
  for (;;) {
    let k;
    try { k = readSync(0, buf, 0, buf.length, null); }
    catch (e) { if (e.code === "EAGAIN") continue; return ""; }   // spin until data / give up on real error
    if (k === 0) return s;                                         // EOF
    s += buf.toString("utf8", 0, k);
    if (s.includes("\n")) return s;
  }
}

// Chosen index in [0,n): the host's pick when armed + valid, else `rule` (fail-closed).
export function pick(n, rule) {
  if (!ON || n <= 0) return rule;
  process.stdout.write(`ASK ${n}\n`);
  const line = readLineSync();
  if (!line) return rule;
  const v = parseInt(line.trim(), 10);
  return (Number.isFinite(v) && v >= 0 && v < n) ? v : rule;
}

// Rich-context variant: emit "ASK <n> <ctx0> <ctx1> ... <ctx_{n-1}>" so the HOST can build a prompt
// listing each option with its pre-computed value (e.g. schelling same-kind fraction), IDENTICAL to the
// WASM host's rich prompt. The host still replies a single index; fail-closed to the rule. `ctx` has `n`
// numbers (one per option). Mirrors ports/c/core/ba_augmented.h::ba_augmented_pick_ctx and the C++/Julia
// ports.
export function pickCtx(n, rule, ctx) {
  if (!ON || n <= 0) return rule;
  let line = `ASK ${n}`;
  for (const v of ctx) line += ` ${Number(v).toFixed(4)}`;
  process.stdout.write(line + "\n");
  const resp = readLineSync();
  if (!resp) return rule;
  const v = parseInt(resp.trim(), 10);
  return (Number.isFinite(v) && v >= 0 && v < n) ? v : rule;
}

// Numeric-decision variant (e.g. a ZI bid/ask price): route a value in [lo,hi] via the index protocol.
export function pickRange(lo, hi, ruleValue) {
  if (!ON || hi < lo) return ruleValue;
  const n = hi - lo + 1;
  let idx = ruleValue - lo;
  if (idx < 0) idx = 0; if (idx >= n) idx = n - 1;
  return lo + pick(n, idx);
}
