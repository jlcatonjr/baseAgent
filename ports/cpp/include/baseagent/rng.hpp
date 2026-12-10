// baseagent/rng.hpp — a private, reproducible randomness capability (WIT `rng`, doc 01 §3).
//
// An agent draws randomness through a granted `RNGStream` handle rather than reaching a global RNG
// (POLA for stochasticity + reproducibility). Each stream is a Capability, so it lives in an agent's
// Endowment exactly like any other granted authority.
//
// Determinism is std-only and self-contained: we seed `std::mt19937_64` from a SplitMix64 mixing of
// (model-seed, key) and derive uniforms *manually* from the engine's raw 64-bit output rather than
// through `std::uniform_*_distribution` (whose internals are not specified across stdlib
// implementations). This keeps a stream reproducible for a fixed seed within any conforming build —
// which is all the trace schema requires (viz/trace-schema.md rule 5: each port need only be
// internally deterministic, not bit-identical across languages).
#ifndef BASEAGENT_RNG_HPP
#define BASEAGENT_RNG_HPP

#include <cstddef>
#include <cstdint>
#include <random>
#include <utility>
#include <vector>

#include "capability.hpp"

namespace baseagent {

/// SplitMix64 — a stable 64-bit mixing function (used to derive substream seeds deterministically,
/// independent of `std::hash`, which is not stable across runs/implementations).
inline std::uint64_t splitmix64(std::uint64_t x) {
  x += 0x9E3779B97F4A7C15ULL;
  x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL;
  x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL;
  return x ^ (x >> 31);
}

/// Derive a reproducible substream seed from a model seed and an integer key.
inline std::uint64_t derive_seed(std::uint64_t model_seed, std::uint64_t key) {
  return splitmix64(model_seed ^ splitmix64(key + 0x1234567ULL));
}

/// A private RNG stream capability. `next()` is uniform [0,1); the integer/choice/shuffle helpers are
/// built on the same engine so a whole model's stochastic path is fixed by its seed.
class RNGStream : public Capability {
 public:
  explicit RNGStream(std::uint64_t seed) : engine_(seed) {}

  /// Uniform in [0, 1). 53 bits of mantissa from the top of a 64-bit draw.
  double next() {
    return static_cast<double>(engine_() >> 11) * (1.0 / 9007199254740992.0);  // / 2^53
  }

  /// Uniform integer in [0, n) via rejection sampling on the raw 64-bit stream (unbiased).
  std::uint32_t int_below(std::uint32_t n) {
    if (n == 0) return 0;
    const std::uint64_t limit = (0xFFFFFFFFFFFFFFFFULL / n) * n;  // largest multiple of n
    std::uint64_t r;
    do {
      r = engine_();
    } while (r >= limit);
    return static_cast<std::uint32_t>(r % n);
  }

  /// Uniform integer in [a, b] inclusive (mirrors Python's random.randint).
  int randint(int a, int b) {
    if (b < a) std::swap(a, b);
    return a + static_cast<int>(int_below(static_cast<std::uint32_t>(b - a + 1)));
  }

  /// A uniformly chosen element (by reference) from a non-empty vector.
  template <class T>
  const T& choice(const std::vector<T>& v) {
    return v[int_below(static_cast<std::uint32_t>(v.size()))];
  }

  /// In-place Fisher-Yates shuffle (built on int_below so it is engine-deterministic, not reliant on
  /// std::shuffle's unspecified internals).
  template <class T>
  void shuffle(std::vector<T>& v) {
    for (std::size_t i = v.size(); i > 1; --i) {
      std::size_t j = int_below(static_cast<std::uint32_t>(i));
      std::swap(v[i - 1], v[j]);
    }
  }

 private:
  std::mt19937_64 engine_;
};

}  // namespace baseagent

#endif  // BASEAGENT_RNG_HPP
