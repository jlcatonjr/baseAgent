// pyjson.mjs — Python's canonical JSON text, as the v15 event stream needs it (spec §8; conformance/PROTOCOL.md).
//
// Python `json` with sort_keys=True, separators=(",", ":"), ensure_ascii=True. JavaScript has one number type, so
// the int/float distinction Python's text depends on is carried explicitly: a float is wrapped as `pyFloat(x)`;
// every bare Number must be an integer and is written as one. Floats are written as Python's `repr`.

import { maybeHarden } from "../core/harden.mjs";

const FLOAT = Symbol("pyFloat");

/** Mark `x` as a Python float (its text is `repr(x)`). */
export function pyFloat(x) {
  return maybeHarden({ [FLOAT]: x });
}

/**
 * Python's repr of a finite double. JavaScript's toExponential() (no argument) gives the shortest digit string that
 * round-trips, nearest to the value — the same digits as CPython's repr (David Gay, mode 0). Only the layout
 * differs: Python writes plain decimal for exponents -5 < e < 16 (always with a fractional part) and otherwise
 * `d[.ddd]e±XX` with at least two exponent digits.
 */
export function pyRepr(x) {
  if (!Number.isFinite(x)) throw new RangeError(`non-finite float ${x} has no JSON text`);
  if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
  const sign = x < 0 ? "-" : "";
  const [mant, expText] = Math.abs(x).toExponential().split("e");
  const digits = mant.replace(".", "");
  const e = Number(expText);
  if (e >= -5 + 1 && e < 16) {
    // plain decimal: digits d1 d2 ... with the point after position e + 1
    const pt = e + 1;
    let s;
    if (pt <= 0) s = "0." + "0".repeat(-pt) + digits;
    else if (pt >= digits.length) s = digits + "0".repeat(pt - digits.length) + ".0";
    else s = digits.slice(0, pt) + "." + digits.slice(pt);
    return sign + s;
  }
  const m = digits.length > 1 ? digits[0] + "." + digits.slice(1) : digits;
  const ae = Math.abs(e);
  return sign + m + "e" + (e < 0 ? "-" : "+") + (ae < 10 ? "0" + ae : String(ae));
}

function encodeString(s) {
  let out = '"';
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c === 0x22) out += '\\"';
    else if (c === 0x5c) out += "\\\\";
    else if (c === 0x0a) out += "\\n";
    else if (c === 0x0d) out += "\\r";
    else if (c === 0x09) out += "\\t";
    else if (c === 0x08) out += "\\b";
    else if (c === 0x0c) out += "\\f";
    else if (c < 0x20 || c >= 0x7f) out += "\\u" + c.toString(16).padStart(4, "0");
    else out += s[i];
  }
  return out + '"';
}

/** Raw JSON text inserted verbatim (e.g. the recorded code identity, already canonical). */
const RAW = Symbol("rawJSON");
export function rawJSON(text) {
  return maybeHarden({ [RAW]: text });
}

/** Encode a value as Python's canonical JSON text. */
export function encode(v) {
  if (v === null || v === undefined) return "null";
  if (v === true) return "true";
  if (v === false) return "false";
  if (typeof v === "number") {
    if (!Number.isSafeInteger(v)) throw new TypeError(`bare number ${v} is not an integer; wrap floats with pyFloat`);
    return String(v);
  }
  if (typeof v === "bigint") return v.toString();
  if (typeof v === "string") return encodeString(v);
  if (Array.isArray(v)) {
    let out = "[";
    for (let i = 0; i < v.length; i++) out += (i ? "," : "") + encode(v[i]);
    return out + "]";
  }
  if (FLOAT in v) return pyRepr(v[FLOAT]);
  if (RAW in v) return v[RAW];
  const keys = Object.keys(v).sort(); // ASCII keys: UTF-16 order equals code-point order
  let out = "{";
  for (let i = 0; i < keys.length; i++) out += (i ? "," : "") + encodeString(keys[i]) + ":" + encode(v[keys[i]]);
  return out + "}";
}
