// mt19937.mjs — CPython's random.Random in JavaScript (integration plan item T4-1, the Endo.js generator).
//
// Normative source: docs/specs/rng-cpython-mt19937.spec.md and its executable pseudocode
// docs/specs/rng/rng_reference.py; conformance: docs/specs/rng/rng-vectors.json (check_rng_vectors.mjs).
//
// Covered operations, and only these (spec §1): seeding from an integer or a string (CPython version-2 seeding),
// getrandbits, random, _randbelow, randint, choice, shuffle.
//
// 32-bit arithmetic. The state lives in a Uint32Array, so every store is reduced modulo 2^32. Products of two 32-bit
// words use Math.imul (the low 32 bits of the exact product); sums are reduced with `>>> 0` (ToUint32 is modular for
// every finite double, and the sums here stay far below 2^53). Integers wider than 32 bits (getrandbits(k > 32),
// randint over a range above 2^32, big integer seeds) go through BigInt so nothing is silently truncated (spec §6).
//
// POLA / SES. A stream is a closure: its state and cursor are reachable only through the methods of the returned
// object, which is passed through `maybeHarden` (the real `harden` under SES lockdown, the identity otherwise). The
// module mutates no global and draws no ambient entropy; SHA-512 comes from `node:crypto`, imported explicitly.

import { Buffer } from "node:buffer";
import { createHash } from "node:crypto";
import { maybeHarden } from "../core/harden.mjs";

const N = 624;
const M = 397;
const MATRIX_A = 0x9908b0df;
const UPPER = 0x80000000;
const LOWER = 0x7fffffff;
const TWO32 = 4294967296;

/** 32-bit key words (least significant first) of a non-negative BigInt; `[0]` for zero (CPython init_by_array). */
function wordsOfBigInt(a) {
  const key = [];
  while (a > 0n) {
    key.push(Number(a & 0xffffffffn));
    a >>= 32n;
  }
  return key.length ? key : [0];
}

/** Key words of int.from_bytes(bytes, "big"), least significant first, leading zero words dropped. */
function wordsOfBytesBigEndian(bytes) {
  const key = [];
  for (let end = bytes.length; end > 0; end -= 4) {
    const start = Math.max(0, end - 4);
    let w = 0;
    for (let i = start; i < end; i++) w = ((w * 256) + bytes[i]) >>> 0;
    key.push(w);
  }
  while (key.length > 1 && key[key.length - 1] === 0) key.pop();
  return key.length ? key : [0];
}

/** The init_by_array key for a seed: a string (version 2: bytes + sha512(bytes)), a Number or a BigInt. */
export function seedKey(seed) {
  if (typeof seed === "string") {
    const b = Buffer.from(seed, "utf8");
    const digest = createHash("sha512").update(b).digest();
    return wordsOfBytesBigEndian(Buffer.concat([b, digest]));
  }
  if (typeof seed === "number") {
    if (!Number.isSafeInteger(seed)) throw new TypeError("integer seed must be a safe integer (pass a BigInt)");
    seed = BigInt(seed);
  }
  if (typeof seed !== "bigint") throw new TypeError("the spec covers int and str seeds only");
  return wordsOfBigInt(seed < 0n ? -seed : seed);
}

/** Bit length of a non-negative BigInt. */
function bitLengthBig(n) {
  return n === 0n ? 0 : n.toString(2).length;
}

/**
 * A CPython-semantics MT19937 stream seeded with `seed` (string, Number or BigInt).
 * Methods: genrandUint32(), getrandbits(k) (Number for k <= 32, BigInt above), random(), randbelow(n),
 * randint(a, b) (Numbers when the span fits 32 bits and the ends are safe integers, BigInt otherwise),
 * choice(seq), shuffle(arr) (in place).
 */
export function makeRandom(seed) {
  const mt = new Uint32Array(N);
  let mti = N + 1;

  function initGenrand(s) {
    mt[0] = s >>> 0;
    for (let i = 1; i < N; i++) {
      const prev = mt[i - 1];
      mt[i] = (Math.imul(1812433253, (prev ^ (prev >>> 30)) >>> 0) + i) >>> 0;
    }
    mti = N;
  }

  function initByArray(key) {
    initGenrand(19650218);
    let i = 1;
    let j = 0;
    const klen = key.length;
    for (let k = Math.max(N, klen); k > 0; k--) {
      const prev = mt[i - 1];
      const mix = Math.imul((prev ^ (prev >>> 30)) >>> 0, 1664525) >>> 0;
      mt[i] = (((mt[i] ^ mix) >>> 0) + key[j] + j) >>> 0;
      i++;
      j++;
      if (i >= N) {
        mt[0] = mt[N - 1];
        i = 1;
      }
      if (j >= klen) j = 0;
    }
    for (let k = N - 1; k > 0; k--) {
      const prev = mt[i - 1];
      const mix = Math.imul((prev ^ (prev >>> 30)) >>> 0, 1566083941) >>> 0;
      mt[i] = (((mt[i] ^ mix) >>> 0) - i) >>> 0;
      i++;
      if (i >= N) {
        mt[0] = mt[N - 1];
        i = 1;
      }
    }
    mt[0] = 0x80000000;
  }

  function genrandUint32() {
    if (mti >= N) {
      let kk = 0;
      for (; kk < N - M; kk++) {
        const y = (mt[kk] & UPPER) | (mt[kk + 1] & LOWER);
        mt[kk] = mt[kk + M] ^ (y >>> 1) ^ (y & 1 ? MATRIX_A : 0);
      }
      for (; kk < N - 1; kk++) {
        const y = (mt[kk] & UPPER) | (mt[kk + 1] & LOWER);
        mt[kk] = mt[kk + (M - N)] ^ (y >>> 1) ^ (y & 1 ? MATRIX_A : 0);
      }
      const y = (mt[N - 1] & UPPER) | (mt[0] & LOWER);
      mt[N - 1] = mt[M - 1] ^ (y >>> 1) ^ (y & 1 ? MATRIX_A : 0);
      mti = 0;
    }
    let y = mt[mti++];
    y ^= y >>> 11;
    y ^= (y << 7) & 0x9d2c5680;
    y ^= (y << 15) & 0xefc60000;
    y ^= y >>> 18;
    return y >>> 0;
  }

  /** getrandbits(k) for k <= 32, as a Number. */
  function bits32(k) {
    if (k === 0) return 0;
    return genrandUint32() >>> (32 - k);
  }

  /** getrandbits(k) for any k >= 0, as a BigInt (words least significant first, the last one truncated). */
  function bitsBig(k) {
    if (k <= 32) return BigInt(bits32(k));
    let r = 0n;
    let shift = 0n;
    while (k > 0) {
      let w = genrandUint32();
      if (k < 32) w >>>= 32 - k;
      r |= BigInt(w) << shift;
      shift += 32n;
      k -= 32;
    }
    return r;
  }

  function getrandbits(k) {
    if (!Number.isInteger(k) || k < 0) throw new RangeError("k must be a non-negative integer");
    return k <= 32 ? bits32(k) : bitsBig(k);
  }

  function random() {
    const a = genrandUint32() >>> 5;
    const b = genrandUint32() >>> 6;
    return (a * 67108864.0 + b) * (1.0 / 9007199254740992.0);
  }

  /** _randbelow(n), n >= 1: rejection sampling on n.bit_length() bits (never a modulo). */
  function randbelow(n) {
    if (typeof n === "number" && Number.isInteger(n) && n >= 1 && n <= TWO32 - 1) {
      const k = 32 - Math.clz32(n);
      let r = bits32(k);
      while (r >= n) r = bits32(k);
      return r;
    }
    const nb = BigInt(n);
    if (nb < 1n) throw new RangeError("randbelow needs n >= 1");
    const k = bitLengthBig(nb);
    let r = bitsBig(k);
    while (r >= nb) r = bitsBig(k);
    return r;
  }

  function randint(a, b) {
    if (typeof a === "number" && typeof b === "number" && Number.isSafeInteger(a) && Number.isSafeInteger(b)) {
      const span = b - a + 1;
      if (span < 1) throw new RangeError("empty range for randint");
      if (span <= TWO32 - 1) return a + randbelow(span);
    }
    const ab = BigInt(a);
    const bb = BigInt(b);
    if (bb < ab) throw new RangeError("empty range for randint");
    return ab + randbelow(bb - ab + 1n);
  }

  function choice(seq) {
    if (!seq.length) throw new RangeError("cannot choose from an empty sequence");
    return seq[randbelow(seq.length)];
  }

  function shuffle(x) {
    for (let i = x.length - 1; i >= 1; i--) {
      const j = randbelow(i + 1);
      const t = x[i];
      x[i] = x[j];
      x[j] = t;
    }
    return x;
  }

  initByArray(seedKey(seed));
  return maybeHarden({ genrandUint32, getrandbits, random, randbelow, randint, choice, shuffle });
}

/** baseAgent's substream seed string (baseagent/model.py:72): f"{seed}\x00{key!r}" for an integer key. */
export function substreamSeed(modelSeed, intKey) {
  if (!Number.isSafeInteger(intKey)) throw new TypeError("only integer substream keys are used by the v15 market");
  return `${modelSeed}\x00${intKey}`;
}
