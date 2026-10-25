// rng.mjs — a private, reproducible randomness capability (binds baseagent-abm.wit `interface rng`).
//
// POLA for stochasticity (doc 01 §3): an agent draws randomness through a GRANTED stream handle, not
// a global (Math.random is ambient authority + non-reproducible). Each stream is a hardened closure
// over a pure-JS PRNG cursor — the cursor is unreachable except through the published methods.
//
// Determinism is cross-process by construction: the PRNG is seeded from an INTEGER (mulberry32), and
// per-agent substreams are derived by hashing a STABLE STRING key (xmur3) rather than from any object
// identity or the salted host hash — so the same seed+key yields the same stream in any process
// (mirrors the Python anchor's SHA-512 string-seeded substream fix, models/model.py rng_substream).

import { maybeHarden } from "./harden.mjs";

/** xmur3 string-hash → a 32-bit seed generator (deterministic, no host entropy). */
function xmur3(str) {
  let h = 1779033703 ^ str.length;
  for (let i = 0; i < str.length; i++) {
    h = Math.imul(h ^ str.charCodeAt(i), 3432918353);
    h = (h << 13) | (h >>> 19);
  }
  return function () {
    h = Math.imul(h ^ (h >>> 16), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    return (h ^= h >>> 16) >>> 0;
  };
}

/** mulberry32 PRNG: a 32-bit-seeded uniform [0,1) generator (fast, deterministic). */
function mulberry32(a) {
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Derive a stable 32-bit integer seed from a model seed + an arbitrary key (string/number). */
export function deriveSeed(modelSeed, key) {
  return xmur3(`${modelSeed}\x00${String(key)}`)();
}

/**
 * Mint an RNG stream capability from a 32-bit integer seed.
 * Exposes: next()/random() uniform [0,1); intBelow(n); randint(a,b) INCLUSIVE (Python-parity);
 * choice(arr); shuffle(arr) in place (Fisher–Yates). The cursor stays captured in the closure.
 */
export function makeRNGStream(seedInt) {
  const rand = mulberry32(seedInt >>> 0);
  return maybeHarden({
    next: () => rand(),
    random: () => rand(),
    intBelow: (n) => Math.floor(rand() * n),
    randint: (a, b) => a + Math.floor(rand() * (b - a + 1)),
    choice: (arr) => arr[Math.floor(rand() * arr.length)],
    shuffle: (arr) => {
      for (let i = arr.length - 1; i > 0; i--) {
        const j = Math.floor(rand() * (i + 1));
        const tmp = arr[i];
        arr[i] = arr[j];
        arr[j] = tmp;
      }
      return arr;
    },
  });
}
