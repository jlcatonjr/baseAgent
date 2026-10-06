// experiments/battery/native_augmented_host.mjs — the Route-C AUGMENTED host driver (native-LLM seam).
//
// Spawns a native ABM binary in `--augmented` mode and MEDIATES each per-agent decision: for every
// "ASK <n>" the binary prints on stdout, the host asks an injected backend for an index in [0,n) and
// writes it back on the binary's stdin; an out-of-range / unparseable answer is sent as -1, and the
// binary FAILS CLOSED to its rule. Mediation is entirely host-side (the native binary never reaches a
// provider) — the native counterpart of wasm/demo/model-hosts.mjs's model-access seam. Zero-spend with a
// stub backend; the same driver runs a real ModelBackend for the paid battery.
//
// Protocol (see ports/c/core/ba_augmented.h):
//   binary -> host:  "ASK <n>"                     host -> binary: "<idx>\n"  (0<=idx<n, or -1 => rule)
//   binary -> host:  "END seg0=<f> segF=<f>"       (final metrics; other stdout is idle in this mode; if a port prints
//                                                   several, the LAST one is used and out.endLines counts them)
//   The rich-context and described ASK lines end with " rule <k>" (the rule's own pick). The host strips it
//   before building the prompt (the LLM never sees it) and uses it only to score accuracy
//   (wasm/demo/decision-accuracy.mjs). A binary built before the suffix existed simply scores no accuracy.
//   Every ASK line is validated first (parseAskLine, P0-HOST-HARDEN): a malformed or hostile line is answered
//   -1 with no backend call and no scoring, and counted in out.malformed (also in out.fallbacks).
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { newAccuracy, scoreDecision } from "../../wasm/demo/decision-accuracy.mjs";
import { PYTHON_ASKLINE_AUGMENTED } from "./python_askline_registry.mjs";
import { scrubEnv } from "./env_safety.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");

// A stub backend (ModelBackend: answer(prompt,opts)->string). "first" always picks index 0 (a legal move);
// "bad" is unparseable -> the binary fails closed to the rule (proves the fallback path).
export function makeStub(kind = "first") {
  const rec = { first: null, calls: 0 };
  const answer = (prompt) => {
    rec.calls++; if (rec.first == null) rec.first = prompt;
    if (kind === "bad") return "not-an-int";
    return "0";
  };
  return { backend: { answer }, rec };
}

// Shared prompt builder — IDENTICAL text to wasm/demo/model-hosts.mjs so the LLM sees the same decision
// regardless of substrate. `fracs` are the per-option same-kind fractions (option 0 = STAY). `mode`
// "rich" (default) lists each option with its pre-computed fraction; "minimal" gives only the count.
export function buildSchellingPrompt(n, fracs, mode = "rich") {
  if (mode === "minimal" || !fracs || !fracs.length) {
    return `Choose one of ${n} legal options; reply ONLY an integer index in [0,${n - 1}].`;
  }
  const opts = fracs.map((f, k) => k === 0 ? `0: STAY (fraction ${f.toFixed(2)})` : `${k}: move (fraction ${f.toFixed(2)})`);
  return "Pick the option with the highest same-kind fraction (pre-computed). Reply with ONLY the integer index.\n"
    + opts.join("\n");
}

// v1-strict UNIFIED index parser — identical rule across native/WASM/python hosts.
// Canonical reference + fixtures: experiments/battery/tests/parse_index_ref.mjs (24/24, JS==python).
// Strip a <think>/fence block; trim; accept only if the whole trimmed reply is a whole-token integer
// OR its first whitespace-delimited token is (/^-?\d+$/, NOT parseInt-prefix); range-check [0,n).
// Returns "" on reject (fail-closed — never a string carrying a stray digit) or "<idx>".
export function parseIndexStrict(raw, n) {
  if (raw == null) return "";
  let s = String(raw);
  if (s === "") return "";
  s = s.replace(/<think(?:ing)?>[\s\S]*?<\/think(?:ing)?>/i, "");
  s = s.replace(/```[a-zA-Z]*\n?/g, "").replace(/```/g, "");
  s = s.trim();
  if (s === "") return "";
  const TOK = /^-?\d+$/;
  let tok;
  if (TOK.test(s)) tok = s;
  else { const first = s.split(/\s+/)[0]; if (TOK.test(first)) tok = first; else return ""; }
  const idx = parseInt(tok, 10);
  if (!Number.isInteger(idx) || idx < 0 || idx >= n) return "";
  return String(idx);
}

// v1-strict integer-in-[lo,hi] parser (the zi PRICE seam) — SAME token rule as parseIndexStrict, range
// [lo,hi] inclusive; mirrors wasm/demo/model-hosts.mjs::parseIntInRangeStrict and python
// augment.llm_choice.parse_int_in_range. Returns the integer or null (caller fails closed).
export function parseIntInRangeStrict(raw, lo, hi) {
  if (raw == null) return null;
  let s = String(raw);
  if (s === "") return null;
  s = s.replace(/<think(?:ing)?>[\s\S]*?<\/think(?:ing)?>/i, "");
  s = s.replace(/```[a-zA-Z]*\n?/g, "").replace(/```/g, "");
  s = s.trim();
  if (s === "") return null;
  const TOK = /^-?\d+$/;
  let tok;
  if (TOK.test(s)) tok = s;
  else { const first = s.split(/\s+/)[0]; if (TOK.test(first)) tok = first; else return null; }
  const v = parseInt(tok, 10);
  if (!Number.isInteger(v) || v < lo || v > hi) return null;
  return v;
}

// The accuracy spec (wasm/demo/decision-accuracy.mjs) for an index-seam ASK line, or null when the line
// carries no rule pick. `parts` is the line with the rule suffix already stripped.
function accuracySpec(tag, isDesc, n, ruleIndex, parts) {
  if (ruleIndex === undefined || !Number.isInteger(ruleIndex)) return null;
  if (isDesc) {
    const nf = tag === "dgadesc" ? 3 : 2, feats = parts.slice(3);
    const features = []; for (let k = 0; k < n; k++) features.push(feats.slice(k * nf, k * nf + nf).join(","));
    return { kind: "described", n, ruleIndex, features };
  }
  return { kind: "schelling", n, ruleIndex };       // rich-context ASK: schelling (option 0 = STAY)
}

// P0-HOST-HARDEN — strict validation of an "ASK ..." line BEFORE any of it reaches a prompt or the scorer.
// The stdio path carries free text from the binary (native ports, and the wasip1 command modules that reuse
// this path), so the host accepts only the four line shapes the ports emit and rejects everything else:
//   plain  "ASK <n>"                                         (no context; minimal prompt)
//   ctx    "ASK <n> <c_0> ... <c_{n-1}> [rule <k>]"          (schelling; n finite decimal context values)
//   desc   "ASK <n> sugdesc|dgadesc <f...> [rule <k>]"       (n*2 | n*3 integer features)
//   zi     "ASK <n> zi buyer|seller <lo> <hi> <bid> <ask> <ceiling>"   (n = hi-lo+1; bid/ask >= -1)
// n is a decimal integer in [1, ASK_MAX_N]; k (when present) an integer in [0,n); the line is at most
// ASK_MAX_LINE chars. Returns { parts, n, tag, ruleIndex, isZi, isDesc } with `parts` exactly as the
// pre-hardening code derived them (rule suffix stripped), so every valid line is mediated byte-for-byte as
// before; or { error } for a malformed/hostile line, which the caller answers -1 (rule) without a backend
// call and counts in out.malformed (and out.fallbacks). Bounds are generous: the ports emit n <= 9
// (schelling), small desc n, and zi n = valuation range (<= ceiling).
export const ASK_MAX_N = 4096;
export const ASK_MAX_LINE = 65536;
const INT_TOK = /^-?\d+$/;
const NUM_TOK = /^-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/;
const ZI_ROLES = new Set(["buyer", "seller"]);
export function parseAskLine(line) {
  if (typeof line !== "string" || line.length > ASK_MAX_LINE) return { error: "line-length" };
  let parts = line.trim().split(/\s+/);
  if (parts[0] !== "ASK" || parts.length < 2) return { error: "shape" };
  if (!/^\d+$/.test(parts[1])) return { error: "n-token" };
  const n = parseInt(parts[1], 10);
  if (!(n >= 1 && n <= ASK_MAX_N)) return { error: "n-range" };
  let ruleIndex;
  if (parts[parts.length - 2] === "rule") {           // parts.length >= 2 is guaranteed above
    const k = parts[parts.length - 1];
    if (!INT_TOK.test(k)) return { error: "rule-token" };
    ruleIndex = parseInt(k, 10);
    if (!(ruleIndex >= 0 && ruleIndex < n)) return { error: "rule-range" };
    parts = parts.slice(0, -2);
  }
  const tag = parts[2];
  const isZi = tag === "zi";
  const isDesc = tag === "dgadesc" || tag === "sugdesc";
  if (isZi) {
    if (ruleIndex !== undefined) return { error: "zi-rule" };
    if (parts.length !== 9) return { error: "zi-arity" };
    if (!ZI_ROLES.has(parts[3])) return { error: "zi-role" };
    if (!parts.slice(4).every((t) => INT_TOK.test(t))) return { error: "zi-int" };
    const [lo, hi, bid, ask, ceiling] = parts.slice(4).map((t) => parseInt(t, 10));
    if (!(hi >= lo) || hi - lo + 1 !== n || bid < -1 || ask < -1 || ceiling < 0) return { error: "zi-range" };
  } else if (isDesc) {
    const nf = tag === "dgadesc" ? 3 : 2;
    if (parts.length - 3 !== n * nf) return { error: "desc-arity" };
    if (!parts.slice(3).every((t) => INT_TOK.test(t))) return { error: "desc-int" };
  } else if (parts.length > 2) {
    if (parts.length - 2 !== n) return { error: "ctx-arity" };
    if (!parts.slice(2).every((t) => NUM_TOK.test(t) && Number.isFinite(Number(t)))) return { error: "ctx-num" };
  }
  return { parts, n, tag, ruleIndex, isZi, isDesc };
}

// P0-MEDIATE — the per-line mediation body, shared by every driver (this stdio driver, the in-guest driver
// experiments/battery/inguest_cell.mjs, and the command-module comparison through this driver). Given one raw
// "ASK ..." line it: counts the ask; validates the line (parseAskLine, P0-HOST-HARDEN, IN FRONT of everything);
// renders the prompt from the host's own templates; calls the backend (fail-closed: any throw -> -1); parses the
// reply v1-strict; scores accuracy from the stripped " rule <k>" suffix (scoreDecision); and records the capture.
// `out` is the counter object (runNativeAugmented's shape) and is mutated exactly as the pre-refactor inline body
// did. Returns { idx, prompt } — idx is what the binary/guest receives (0 <= idx < n, or -1 = rule); prompt is
// the text sent to the backend, or null when none was built (a malformed line). Byte-preserving by
// construction: this is the old body moved, with `child.stdin.write`/notify left to the caller.
export function mediateAskLine(line, backend, { toolMode = "tool", promptMode = "rich", capture = false, contentless = false } = {}, out) {
  out.asks++;
  // "ASK <n> [f0 f1 ...]"  — n options + optional per-option context (same-kind fractions).
  // "ASK <n> zi <role> <lo> <hi> <bid> <ask> <ceiling>" — NODE-UP zi price seam: the guest emits
  //   the market state so the host builds the SAME role-framed price prompt python does; the LLM
  //   replies a raw price in [lo,hi], parsed strictly and returned to the guest as index = price-lo
  //   (the guest computes price = lo + idx, so its actuation is unchanged).
  // "ASK <n> dgadesc <s0> <sp0> <d0> ..." / "ASK <n> sugdesc <s0> <d0> ..." — NODE-UP described-index
  //   seams: the guest emits each option's DATA features so the host builds the SAME encode_choices
  //   prompt python does (augment.llm_choice.encode_choices), and the LLM replies an index.
  // The " rule <k>" suffix is stripped by parseAskLine BEFORE anything reads the features/fractions.
  const v = parseAskLine(line);
  if (v.error) {
    // P0-HOST-HARDEN: malformed / hostile line -> rule (-1), never a prompt, never the scorer.
    out.malformed++; out.fallbacks++;
    if (capture) out.captures.push({ raw: "", n: 0, malformed: v.error });
    return { idx: -1, prompt: null, error: v.error };
  }
  const { parts, n, tag, ruleIndex, isZi, isDesc } = v;
  let idx = -1;
  let rawAns = "";
  let prompt = null;
  // FAIL-CLOSED: any backend error (per-cell/global cap, curl failure, bad JSON) degrades this
  // decision to the rule (-1) — never crash the mediation loop (mirrors the WASM host's try/catch).
  try {
    let lo = 0, hi = 0;
    if (isZi) {
      const role = parts[3]; lo = +parts[4]; hi = +parts[5];
      const bid = +parts[6], ask = +parts[7], ceiling = +parts[8];
      const q = (x) => (x < 0 ? "None" : String(x));   // guest emits -1 for None (no standing bid/ask)
      prompt = `You are a ${role} in a continuous double auction. Public state: `
        + `best bid=${q(bid)}, best ask=${q(ask)}, ceiling=${ceiling}.\n`
        + `Reply with ONLY a single integer between ${lo} and ${hi} (inclusive).`;
    } else if (isDesc && contentless) {
      // CONTENTLESS regime: ignore the emitted features, emit the bare-count prompt (uniform
      // format-ability reference). The guest still receives an index and actuates unchanged.
      prompt = buildSchellingPrompt(n, [], "minimal");
    } else if (isDesc) {
      const feats = parts.slice(3).map(Number);        // per-option feature values, flat
      const nf = tag === "dgadesc" ? 3 : 2;            // dga: sugar/spice/distance; sugarscape: sugar/distance
      const lines = ["Choose ONE option. Reply with ONLY the integer index of your choice.", "index: description"];
      for (let k = 0; k < n; k++) {
        const b = k * nf;
        lines.push(nf === 3
          ? `${k}: sugar=${feats[b]} spice=${feats[b + 1]} distance=${feats[b + 2]}`
          : `${k}: sugar=${feats[b]} distance=${feats[b + 1]}`);
      }
      prompt = lines.join("\n");
    } else {
      const fracs = parts.slice(2).map(Number).filter((x) => Number.isFinite(x));
      // CONTENTLESS on a ctx (schelling) line = the bare-count prompt, as on the actuator path (ctx.contentless)
      // and byte-identical to --prompt-mode minimal (how report #16's schelling contentless data were made).
      // Before 2026-10-02 the native path ignored `contentless` here (found by baseagent-93).
      prompt = buildSchellingPrompt(n, fracs, contentless ? "minimal" : promptMode);
    }
    rawAns = String(backend.answer(prompt, { toolMode }) ?? "");
    if (isZi) {
      const pv = parseIntInRangeStrict(rawAns, lo, hi);
      if (pv != null) {
        idx = pv - lo; out.accepted++;
        scoreDecision(out, { kind: "take", role: parts[3], lo, hi, bestBid: +parts[6], bestAsk: +parts[7] }, pv);
      } else out.fallbacks++;
    } else {
      const p = parseIndexStrict(rawAns, n);        // v1-strict (index seam: schelling + described)
      if (p !== "") {
        idx = parseInt(p, 10); out.accepted++;
        scoreDecision(out, accuracySpec(tag, isDesc, n, ruleIndex, parts), idx);
      } else out.fallbacks++;                        // -1 => binary uses the rule (fail-closed)
    }
  } catch { idx = -1; out.fallbacks++; }
  if (capture) out.captures.push({ raw: rawAns.slice(0, 512), n });  // text only, never headers/key
  return { idx, prompt };
}

// P0-MEDIATE / P0-WIT — render a TYPED request (wit-model/baseagent-model.wit, as jco presents it) into the
// canonical native ASK line, exactly the bytes ports/c/core/ba_augmented.h prints, so an in-guest decision is
// mediated by the same mediateAskLine as a native one (same prompt bytes, same scoring).
//   typed = { n, req: { tag: "ctx"|"sugdesc"|"dgadesc"|"zi", val }, rule }   rule: integer | undefined/null
//   ctx      val: number[n]          each printed %.4f. The guest must send the double nearest its own %.4f text;
//                                     a value that is not (Number(x.toFixed(4)) !== x) is REJECTED, not rounded,
//                                     so host and guest never disagree on a rounding tie. -0 prints "-0.0000",
//                                     as C does. Why this is byte-exact: for |x| < 1e9 the ulp is < 2^-23, so a
//                                     double that round-trips its own 4-decimal text t lies within half an ulp
//                                     of t, far from any 5th-decimal tie, and C's correctly rounded %.4f prints
//                                     t too. Above ~2^39 a double can sit exactly ON a tie (JS rounds it up, C
//                                     half-even), so |x| >= 1e9 is rejected; ctx values are fractions.
//   sugdesc  val: number[2n] integral, printed %d ("-0" never arises: String(-0) === "0", as %d of int 0)
//   dgadesc  val: number[3n] integral
//   zi       val: { role: "buyer"|"seller", lo, hi, bid, ask, ceiling } integers; n must equal hi-lo+1
// Returns { line } or { error }. The line is then re-validated by parseAskLine inside mediateAskLine, so a
// typed request can never reach a prompt that a native line could not.
const S32 = (x) => Number.isInteger(x) && x >= -2147483648 && x <= 2147483647;
const fmt4 = (x) => (Object.is(x, -0) ? "-0.0000" : x.toFixed(4));
export function rebuildAskLine(typed) {
  if (!typed || typeof typed !== "object") return { error: "typed-shape" };
  const { n, req, rule } = typed;
  if (!(Number.isInteger(n) && n >= 1 && n <= ASK_MAX_N)) return { error: "n-range" };
  if (!req || typeof req !== "object") return { error: "req-shape" };
  const hasRule = rule !== undefined && rule !== null;
  if (hasRule && !(Number.isInteger(rule) && rule >= 0 && rule < n)) return { error: "rule-range" };
  const suffix = hasRule ? ` rule ${rule}` : "";
  const val = req.val;
  switch (req.tag) {
    case "ctx": {
      if (!(Array.isArray(val) || ArrayBuffer.isView(val)) || val.length !== n) return { error: "ctx-arity" };
      const toks = [];
      for (const x of val) {
        if (typeof x !== "number" || !Number.isFinite(x) || Math.abs(x) >= 1e9) return { error: "ctx-num" };
        const t = fmt4(x);
        if (Number(t) !== x) return { error: "ctx-unrounded" };
        toks.push(t);
      }
      return { line: `ASK ${n} ${toks.join(" ")}${suffix}` };
    }
    case "sugdesc":
    case "dgadesc": {
      const nf = req.tag === "dgadesc" ? 3 : 2;
      if (!(Array.isArray(val) || ArrayBuffer.isView(val)) || val.length !== n * nf) return { error: "desc-arity" };
      for (const x of val) if (!S32(x)) return { error: "desc-int" };
      return { line: `ASK ${n} ${req.tag} ${Array.from(val, (x) => String(x)).join(" ")}${suffix}` };
    }
    case "zi": {
      if (hasRule) return { error: "zi-rule" };          // the native zi line carries no rule suffix
      if (!val || typeof val !== "object") return { error: "zi-shape" };
      const { role, lo, hi, bid, ask, ceiling } = val;
      if (!ZI_ROLES.has(role)) return { error: "zi-role" };
      if (![lo, hi, bid, ask, ceiling].every(S32)) return { error: "zi-int" };
      if (hi - lo + 1 !== n) return { error: "zi-range" };
      return { line: `ASK ${n} zi ${role} ${lo} ${hi} ${bid} ${ask} ${ceiling}` };
    }
    default:
      return { error: "req-tag" };
  }
}

// The inverse used by tests and the mock-guest replay: a VALID native ASK line -> the typed request a guest
// would send (ctx values parsed with Number, i.e. strtod of the %.4f text). Returns null for a line
// parseAskLine rejects or for a bare "ASK <n>" (no typed form: no battery call site emits it).
export function askLineToTyped(line) {
  const v = parseAskLine(line);
  if (v.error) return null;
  const { parts, n, tag, ruleIndex, isZi, isDesc } = v;
  if (isZi) {
    const [lo, hi, bid, ask, ceiling] = parts.slice(4).map((t) => parseInt(t, 10));
    return { n, req: { tag: "zi", val: { role: parts[3], lo, hi, bid, ask, ceiling } }, rule: undefined };
  }
  if (isDesc) return { n, req: { tag, val: parts.slice(3).map(Number) }, rule: ruleIndex };
  if (parts.length === 2) return null;
  return { n, req: { tag: "ctx", val: parts.slice(2).map(Number) }, rule: ruleIndex };
}

// Generic metrics: "END k1=v1 k2=v2 ..." -> metrics{} (mutated; also returned). (schelling: seg0/segF;
// sugarscape: population/gini; zi: ce_price/mean_price/trades; dga: population.) Shared with inguest_cell.mjs.
export function parseEndMetrics(line, metrics = {}) {
  for (const tok of line.slice(4).trim().split(/\s+/)) {
    const eq = tok.indexOf("="); if (eq < 0) continue;
    metrics[tok.slice(0, eq)] = +tok.slice(eq + 1);
  }
  return metrics;
}

// opts.observe (opt-in, default off; used by compare_cmd_native.mjs): { ask(line, prompt, idx), end(line) },
// called with the raw ASK line, the prompt sent to the backend (null when none was built), and the index
// written back; and with the raw END line. It only observes — mediation is unchanged with or without it.
// An observer that throws is caught and counted in out.observerErrors; it can never break the fail-closed
// mediation loop (the reply is still written).
export function runNativeAugmented(bin, args, backend, { toolMode = "tool", promptMode = "rich", capture = false, contentless = false, observe = null } = {}) {
  return new Promise((res, rej) => {
    // P0-SEC condition 4 (F1): a native port needs no credentials. Never hand it OpenRouter or other key/secret
    // variables from the host environment (the native binary runs outside any WASM sandbox).
    const env = scrubEnv(process.env);   // env_safety.mjs SECRET_NAME_RE (the same regex as before)
    const child = spawn(bin, [...args, "--augmented"], { stdio: ["pipe", "pipe", "inherit"], env });
    const rl = createInterface({ input: child.stdout });
    const out = { code: null, asks: 0, accepted: 0, fallbacks: 0, malformed: 0, observerErrors: 0, metrics: {}, captures: [], endLines: 0, ...newAccuracy() };
    const notify = (name, ...a) => { const fn = observe && observe[name]; if (typeof fn !== "function") return; try { fn.apply(observe, a); } catch { out.observerErrors++; } };
    // EPIPE hardening: the child can exit while the host awaits the backend (a crash, or wasmtime killing the guest on
    // timeout/fuel/trap), so the next reply write fails asynchronously (EPIPE, or ERR_STREAM_DESTROYED after close).
    // Unlistened, that 'error' event is uncaught and kills the whole cell process with no result row. Record the first
    // error code instead (out.stdinError, set only when one occurs, so the result shape is otherwise unchanged); the
    // run still ends on 'close' with the child's exit code. Values: a Node error code ("EPIPE", "ERR_STREAM_DESTROYED")
    // or "stdin-closed" (the write was skipped because stdin was no longer writable). EVERY caller must treat a set
    // stdinError as a failed run: paid_cell.mjs (row `error`, never "done"), compare_cmd_native.mjs and
    // compare_common.mjs nativeLeg (the G2 gates: not ranOk), compare_inguest_wasmtime.mjs (mediated check),
    // substrate_matrix.mjs (not GREEN).
    child.stdin.on("error", (e) => { if (out.stdinError === undefined) out.stdinError = (e && e.code) || String(e); });
    rl.on("line", (line) => {
      if (line.startsWith("ASK ")) {
        // P0-MEDIATE: the whole per-line body (hardening, prompt, backend, parse, scoring, capture) is shared.
        const { idx, prompt } = mediateAskLine(line, backend, { toolMode, promptMode, capture, contentless }, out);
        notify("ask", line, prompt, idx);
        if (child.stdin.writable) child.stdin.write(idx + "\n");   // a closed stdin is reported via 'error' above
        else if (out.stdinError === undefined) out.stdinError = "stdin-closed";
      } else if (line.startsWith("END ")) {
        // stdout is the ASK channel, so a port can print more than one END line (under T0 the ports are trusted).
        // The metrics are the LAST END line's alone; out.endLines counts them (paid_cell.mjs flags > 1 as an anomaly).
        notify("end", line);
        out.endLines++;
        out.metrics = parseEndMetrics(line, {});
      }
    });
    child.on("error", rej);
    child.on("close", (code) => { out.code = code; try { child.stdin.end(); } catch {} res(out); });
  });
}

// The native-augmented registry: NATIVE_AUGMENTED[cell][seam] = { cmd, pre, args }. `cmd` is the
// executable (a repo-relative binary, or an interpreter on PATH like "julia"); `pre` are leading args
// (e.g. the Julia script path, resolved repo-relative); `args` are per-seam extras (e.g. dga --split).
// A cell/seam absent here has no native-augmented seam yet.
export const NATIVE_AUGMENTED = {
  "c-native": {
    schelling:  { cmd: "ports/c/build/schelling",  pre: [], args: [] },
    sugarscape: { cmd: "ports/c/build/sugarscape", pre: [], args: [] },
    zi:         { cmd: "ports/c/build/zi_traders", pre: [], args: [] },
    dga:        { cmd: "ports/c/build/dga",         pre: [], args: ["--split"] },
  },
  "cpp-native": {
    schelling:  { cmd: "ports/cpp/build/schelling",  pre: [], args: [] },
    sugarscape: { cmd: "ports/cpp/build/sugarscape", pre: [], args: [] },
    zi:         { cmd: "ports/cpp/build/zi_traders", pre: [], args: [] },
    dga:        { cmd: "ports/cpp/build/dga",         pre: [], args: ["--split"] },
  },
  "rust-native": {
    schelling:  { cmd: "ports/rust/target/release/schelling",  pre: [], args: [] },
    sugarscape: { cmd: "ports/rust/target/release/sugarscape", pre: [], args: [] },
    zi:         { cmd: "ports/rust/target/release/zi_traders", pre: [], args: [] },
    dga:        { cmd: "ports/rust/target/release/dga",         pre: [], args: ["--split"] },
  },
  "julia-native": {
    schelling:  { cmd: "julia", pre: ["ports/julia/models/schelling.jl"],  args: [] },
    sugarscape: { cmd: "julia", pre: ["ports/julia/models/sugarscape.jl"], args: [] },
    zi:         { cmd: "julia", pre: ["ports/julia/models/zi_traders.jl"], args: [] },
    dga:        { cmd: "julia", pre: ["ports/julia/models/dga.jl"],         args: ["--split"] },
  },
  "endojs-native": {
    // JS in-process under node — the same stdio seam, no WASM. All 4 seams via one augmented.mjs entry
    // (dga = the sugarscape_exchange two-good model).
    schelling:  { cmd: "node", pre: ["ports/endojs/augmented.mjs"], args: ["--seam", "schelling"] },
    sugarscape: { cmd: "node", pre: ["ports/endojs/augmented.mjs"], args: ["--seam", "sugarscape"] },
    zi:         { cmd: "node", pre: ["ports/endojs/augmented.mjs"], args: ["--seam", "zi"] },
    dga:        { cmd: "node", pre: ["ports/endojs/augmented.mjs"], args: ["--seam", "dga"] },
  },
  // python-askline (P0-PY-ASK / P0-NAMES): CPython models/ask_entry.py over the same stdio seam. Merged from the
  // staging registry python_askline_registry.mjs (single source; dga absent: deferred). Iterators that must stay on
  // the five compiled/JS native hosts (framing_substudy/build_panel_N.mjs) pin their own key list.
  ...PYTHON_ASKLINE_AUGMENTED,
};

// CLI: node native_augmented_host.mjs [--bin ports/c/build/schelling] [--steps 20] [--seed 42] [--stub first|bad]
if (import.meta.url === `file://${process.argv[1]}`) {
  const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
  const bin = resolve(ROOT, flag("bin", "ports/c/build/schelling"));
  const steps = flag("steps", "20"), seed = flag("seed", "42"), stubKind = flag("stub", "first");
  if (!existsSync(bin)) { console.error("binary absent (build it first):", bin); process.exit(2); }
  const stub = makeStub(stubKind);
  const r = await runNativeAugmented(bin, ["--steps", steps, "--seed", seed], stub.backend);
  console.log(`\nROUTE-C AUGMENTED (native-LLM) — ${bin.split("/").slice(-3).join("/")}  stub=${stubKind}`);
  console.log(`  mediated decisions: asks=${r.asks}  accepted=${r.accepted}  fallback=${r.fallbacks}`);
  console.log(`  metrics: ${JSON.stringify(r.metrics)}   exit=${r.code}`);
  console.log(`  prompt[0]: ${(stub.rec.first || "").slice(0, 64)}`);
  console.log(`\n  ${r.asks > 0 && r.code === 0 ? "GREEN — native binary routed every decision through the injected backend" : "REVIEW"}\n`);
}
