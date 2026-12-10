// wasm/endojs-inguest/typed.mjs — ASK line -> typed request, INSIDE the guest. A VERBATIM copy of parseAskLine and
// askLineToTyped (and their constants) from experiments/battery/native_augmented_host.mjs, which cannot be bundled
// (it imports node:child_process / node:readline). build-inguest-endojs.sh fails if the copy drifts from the host's
// text (check-typed-mirror.mjs). The guest builds the native line byte-for-byte as ports/endojs/core/augmented.mjs
// prints it, then converts it here, so ctx values are Number(x.toFixed(4)) = the double nearest their %.4f text
// (the WIT ctx contract) and every request the host rebuilds equals the native line.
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
