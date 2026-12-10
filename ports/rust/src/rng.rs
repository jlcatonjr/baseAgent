//! A private, reproducible randomness capability (POLA for stochasticity — WIT `rng`).
//!
//! This is the Rust realization of the WIT `rng` interface (`wit/baseagent-abm.wit`):
//!
//! ```wit
//! interface rng {
//!     resource stream {
//!         next: func() -> f64;              // uniform [0,1)
//!         int-below: func(n: u32) -> u32;
//!     }
//! }
//! ```
//!
//! POLA point (doc 01 §3): an agent draws randomness through a granted, *owned* handle rather than
//! reaching a global RNG. There is no `thread_rng()`-style ambient source anywhere in this crate —
//! the only way to get randomness is to be *handed* an `Rng` (own) or *lent* one (`&mut`). Ownership
//! is what makes the "no ambient authority" claim a compile-time fact, not a convention: an agent
//! that was not endowed with an `Rng` field literally cannot name a source of randomness.
//!
//! std-only: a `SplitMix64` generator (offline-buildable; no `rand` crate). Reproducible: the same
//! seed yields the same stream, and per-agent *substreams* are derived deterministically from
//! `(model_seed, key)` so a run is reproducible across processes and platforms.

/// A private random stream — an authority-bearing capability an agent OWNS.
///
/// Mutating the stream requires `&mut self`: drawing a number is a state change, and the borrow
/// checker therefore serializes draws through the single owner. Two agents cannot share one stream
/// without an explicit, visible move or borrow — the endowment discipline is enforced by the type
/// system, not merely asserted (contrast the Python/C anchors, where a global RNG is reachable and
/// POLA for stochasticity is a convention).
#[derive(Clone, Debug)]
pub struct Rng {
    state: u64,
}

impl Rng {
    /// A stream seeded directly from a 64-bit seed.
    pub fn new(seed: u64) -> Self {
        // Avoid the all-zero fixed point of a bare additive counter by pre-mixing.
        Rng { state: mix(seed) }
    }

    /// A reproducible private substream derived from a model seed + an integer key (an agent id).
    ///
    /// Mirrors `Model.rng_substream` in the Python reference: keying on integers keeps substreams
    /// reproducible across processes (no `PYTHONHASHSEED`-style salting; the mixing here is a fixed
    /// function of its inputs).
    pub fn substream(model_seed: u64, key: u64) -> Self {
        // Combine the two 64-bit inputs with the SplitMix64 finalizer so nearby (seed, key) pairs
        // produce well-separated streams.
        Rng { state: mix(model_seed ^ mix(key.wrapping_add(0x9E37_79B9_7F4A_7C15))) }
    }

    /// One raw 64-bit draw (SplitMix64 step).
    #[inline]
    fn next_u64(&mut self) -> u64 {
        self.state = self.state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.state;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }

    /// Uniform in `[0, 1)` with 53 bits of resolution (WIT `next`).
    #[inline]
    pub fn next_f64(&mut self) -> f64 {
        // Top 53 bits -> a double in [0,1); the standard construction.
        (self.next_u64() >> 11) as f64 / ((1u64 << 53) as f64)
    }

    /// Uniform integer in `[0, n)` (WIT `int-below`). `n` must be > 0.
    #[inline]
    pub fn int_below(&mut self, n: u32) -> u32 {
        debug_assert!(n > 0, "int_below(0) is undefined");
        // Lemire-style rejection would remove modulo bias; for ABM parameter draws the plain modulo
        // is standard and adequate, and keeps the port simple and obviously correct.
        (self.next_u64() % (n as u64)) as u32
    }

    /// Uniform integer in the inclusive range `[a, b]`.
    #[inline]
    pub fn randint(&mut self, a: i64, b: i64) -> i64 {
        debug_assert!(a <= b, "randint requires a <= b");
        let span = (b - a + 1) as u64;
        a + (self.next_u64() % span) as i64
    }

    /// Borrow a uniformly-chosen element of a non-empty slice (returns `None` if empty).
    ///
    /// Returns a `&T` — a *borrow*, not ownership of the element; the caller cannot take the slice's
    /// contents through this capability, only read one.
    pub fn choice<'a, T>(&mut self, slice: &'a [T]) -> Option<&'a T> {
        if slice.is_empty() {
            None
        } else {
            Some(&slice[self.int_below(slice.len() as u32) as usize])
        }
    }

    /// In-place Fisher–Yates shuffle (used by `RandomActivation` and by model setup).
    pub fn shuffle<T>(&mut self, slice: &mut [T]) {
        let n = slice.len();
        if n <= 1 {
            return;
        }
        // i from n-1 down to 1; swap with a uniform index in [0, i].
        for i in (1..n).rev() {
            let j = self.int_below((i + 1) as u32) as usize;
            slice.swap(i, j);
        }
    }
}

/// SplitMix64 finalizer — used both to seed and to combine keys.
#[inline]
fn mix(x: u64) -> u64 {
    let mut z = x.wrapping_add(0x9E37_79B9_7F4A_7C15);
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}
