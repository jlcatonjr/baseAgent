// augmented.mjs — the Route-C AUGMENTED decision seam for the Endo.js port (native-LLM mediation over
// stdio). Mirrors ports/c/core/ba_augmented.h and the WASM model-access seam: when armed (--augmented),
// each discrete choice is mediated by a host (stdout "ASK <n>" / stdin "<idx>"), fail-closed to the rule
// on any error. Inert otherwise. PARITY: the caller draws its rule pick first, then passes it here; this
// helper draws NO rng, so an all-fallback augmented run is byte-identical to the deterministic run.
// No static `import "node:fs"`: the browser viewer (viz/) imports every model, hence this module, and a
// browser cannot resolve node: specifiers. The stdin reader is granted explicitly by the Node entry that
// arms the seam (ports/endojs/augmented.mjs) — the seam holds no fs authority unless handed one.
let ON = false;
let readSync = null;
export function set(on, reader) {
  if (on && typeof reader !== "function") throw new TypeError("augmented.set(true, readSync): a stdin reader is required to arm the seam");
  ON = on;
  if (on) readSync = reader;
}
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
  process.stdout.write(`${line} rule ${rule}\n`);   // rule pick: host accuracy score only, never prompted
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

// NODE-UP zi conformity: numeric PRICE decision WITH market context. Emits
// "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>" so the HOST builds the SAME role-framed price
// prompt python does (models/zi_traders.py::_choose_price); the host replies index = price-lo, so this
// returns the chosen PRICE. bid/ask are -1 when there is no standing order (host renders "None").
// Fail-closed to `ruleValue`. Mirrors ba_augmented_pick_zi in the C/C++/Rust/Julia ports.
export function pickZi(role, lo, hi, bid, ask, ceiling, ruleValue) {
  if (!ON || hi < lo) return ruleValue;
  const n = hi - lo + 1;
  process.stdout.write(`ASK ${n} zi ${role} ${lo} ${hi} ${bid} ${ask} ${ceiling}\n`);
  const line = readLineSync();
  if (!line) return ruleValue;
  const v = parseInt(line.trim(), 10);
  return (Number.isFinite(v) && v >= 0 && v < n) ? lo + v : ruleValue;
}

// NODE-UP described-index seam (dga/sugarscape): emit "ASK <n> <tag> <f...>" with the flat feature list
// so the HOST builds python's encode_choices prompt; replies a 0-based index. Fail-closed to `rule`.
// Mirrors ba_augmented_pick_desc across the C/C++/Rust/Julia ports.
export function pickDesc(n, rule, tag, feats) {
  if (!ON || n <= 0) return rule;
  let line = `ASK ${n} ${tag}`;
  for (const v of feats) line += ` ${v}`;
  process.stdout.write(`${line} rule ${rule}\n`);   // rule pick: host accuracy score only, never prompted
  const resp = readLineSync();
  if (!resp) return rule;
  const v = parseInt(resp.trim(), 10);
  return (Number.isFinite(v) && v >= 0 && v < n) ? v : rule;
}
