//! CPython's `random.Random` (MT19937 with version-2 seeding) for the operations docs/specs/rng-cpython-mt19937.spec.md
//! covers: integer and string seeding, getrandbits, random, _randbelow, randint, choice and shuffle. Integers up to
//! 128 bits (the spec's vectors reach 2**100 and 2**70; Experiment 1's own draws stay small).

use crate::sha::sha512;

const N: usize = 624;
const M: usize = 397;

#[derive(Clone)]
pub struct Mt {
    mt: [u32; N],
    mti: usize,
}

impl Mt {
    fn init_genrand(&mut self, s: u32) {
        self.mt[0] = s;
        for i in 1..N {
            let p = self.mt[i - 1];
            self.mt[i] = 1812433253u32.wrapping_mul(p ^ (p >> 30)).wrapping_add(i as u32);
        }
        self.mti = N;
    }

    fn init_by_array(&mut self, key: &[u32]) {
        self.init_genrand(19650218);
        let (mut i, mut j) = (1usize, 0usize);
        for _ in 0..N.max(key.len()) {
            let p = self.mt[i - 1];
            self.mt[i] = (self.mt[i] ^ (p ^ (p >> 30)).wrapping_mul(1664525))
                .wrapping_add(key[j])
                .wrapping_add(j as u32);
            i += 1;
            j += 1;
            if i >= N {
                self.mt[0] = self.mt[N - 1];
                i = 1;
            }
            if j >= key.len() {
                j = 0;
            }
        }
        for _ in 0..N - 1 {
            let p = self.mt[i - 1];
            self.mt[i] = (self.mt[i] ^ (p ^ (p >> 30)).wrapping_mul(1566083941)).wrapping_sub(i as u32);
            i += 1;
            if i >= N {
                self.mt[0] = self.mt[N - 1];
                i = 1;
            }
        }
        self.mt[0] = 0x8000_0000;
    }

    fn from_key(mut key: Vec<u32>) -> Mt {
        while key.len() > 1 && *key.last().unwrap() == 0 {
            key.pop(); // CPython drops the most significant zero words (`while a: ...`)
        }
        if key.is_empty() {
            key.push(0);
        }
        let mut g = Mt { mt: [0; N], mti: N + 1 };
        g.init_by_array(&key);
        g
    }

    /// `random.Random(a)` for an integer `a` (its absolute value seeds the stream).
    pub fn from_int(a: i128) -> Mt {
        let mut v = a.unsigned_abs();
        let mut key = Vec::new();
        while v != 0 {
            key.push(v as u32);
            v >>= 32;
        }
        Mt::from_key(key)
    }

    /// `random.Random(s)` for a string `s`: the big-endian integer of `utf8(s) + sha512(utf8(s))`.
    pub fn from_str(s: &str) -> Mt {
        let mut b = s.as_bytes().to_vec();
        b.extend_from_slice(&sha512(s.as_bytes()));
        let mut key = Vec::with_capacity(b.len() / 4 + 1);
        let mut end = b.len();
        while end > 0 {
            let start = end.saturating_sub(4);
            let mut w = 0u32;
            for &x in &b[start..end] {
                w = (w << 8) | x as u32;
            }
            key.push(w);
            end = start;
        }
        Mt::from_key(key)
    }

    /// baseAgent's per-trader substream: `Random(f"{seed}\x00{aid!r}")` for an integer agent id.
    pub fn substream(seed: i64, aid: i64) -> Mt {
        Mt::from_str(&format!("{}\u{0}{}", seed, aid))
    }

    pub fn genrand_uint32(&mut self) -> u32 {
        if self.mti >= N {
            for k in 0..N {
                let y = (self.mt[k] & 0x8000_0000) | (self.mt[(k + 1) % N] & 0x7FFF_FFFF);
                self.mt[k] = self.mt[(k + M) % N] ^ (y >> 1) ^ if y & 1 != 0 { 0x9908_B0DF } else { 0 };
            }
            self.mti = 0;
        }
        let mut y = self.mt[self.mti];
        self.mti += 1;
        y ^= y >> 11;
        y ^= (y << 7) & 0x9D2C_5680;
        y ^= (y << 15) & 0xEFC6_0000;
        y ^= y >> 18;
        y
    }

    pub fn getrandbits(&mut self, k: u32) -> u128 {
        assert!(k <= 128, "getrandbits beyond 128 bits is outside this port's integer range");
        if k == 0 {
            return 0;
        }
        if k <= 32 {
            return (self.genrand_uint32() >> (32 - k)) as u128;
        }
        let (mut r, mut shift, mut k) = (0u128, 0u32, k);
        while k > 0 {
            let mut w = self.genrand_uint32();
            if k < 32 {
                w >>= 32 - k;
            }
            r |= (w as u128) << shift;
            shift += 32;
            k = k.saturating_sub(32);
        }
        r
    }

    pub fn random(&mut self) -> f64 {
        let a = (self.genrand_uint32() >> 5) as f64;
        let b = (self.genrand_uint32() >> 6) as f64;
        (a * 67108864.0 + b) * (1.0 / 9007199254740992.0)
    }

    pub fn randbelow(&mut self, n: u128) -> u128 {
        assert!(n >= 1);
        let k = 128 - n.leading_zeros();
        let mut r = self.getrandbits(k);
        while r >= n {
            r = self.getrandbits(k);
        }
        r
    }

    pub fn randint(&mut self, a: i128, b: i128) -> i128 {
        a + self.randbelow((b - a + 1) as u128) as i128
    }

    pub fn choice<'a, T>(&mut self, seq: &'a [T]) -> &'a T {
        &seq[self.randbelow(seq.len() as u128) as usize]
    }

    pub fn shuffle<T>(&mut self, x: &mut [T]) {
        for i in (1..x.len()).rev() {
            let j = self.randbelow((i + 1) as u128) as usize;
            x.swap(i, j);
        }
    }
}
