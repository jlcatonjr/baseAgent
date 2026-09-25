#ifndef BASEAGENT_AUGMENTED_HPP
#define BASEAGENT_AUGMENTED_HPP
// augmented.hpp — the Route-C AUGMENTED decision seam for the C++ ports (native-LLM mediation over stdio).
// Mirrors ports/c/core/ba_augmented.h and the WASM model-access seam: when `--augmented` is set, each
// discrete choice is mediated by a host (stdout "ASK <n>" / stdin "<idx>"), fail-closed to the rule on any
// error. Inert (zero cost) otherwise. PARITY: the caller draws its rule pick first, then passes it here.
#include <cstdio>
#include <cstdlib>

namespace ba_augmented {
  inline bool& flag() { static bool on = false; return on; }
  inline void set(bool on) { flag() = on; }
  inline bool on() { return flag(); }

  // Chosen index in [0,n): the host's pick when augmented + valid, else `rule_pick` (fail-closed).
  inline int pick(int n, int rule_pick) {
    if (!flag() || n <= 0) return rule_pick;
    std::printf("ASK %d\n", n); std::fflush(stdout);
    char buf[64];
    if (!std::fgets(buf, sizeof buf, stdin)) return rule_pick;      // EOF -> fail closed
    char* end = nullptr; long v = std::strtol(buf, &end, 10);
    if (end == buf || v < 0 || v >= n) return rule_pick;           // -1 / out-of-range / bad -> fail closed
    return static_cast<int>(v);
  }

  // Rich-context variant: emit "ASK <n> <ctx0> <ctx1> ... <ctx_{n-1}>" so the HOST can build a prompt
  // listing each option with its pre-computed value (e.g. schelling same-kind fraction), IDENTICAL to
  // the WASM host's rich prompt. The host still replies a single index; fail-closed to the rule. `ctx`
  // has `n` doubles (one per option). Mirrors ports/c/core/ba_augmented.h::ba_augmented_pick_ctx.
  inline int pick_ctx(int n, int rule_pick, const double* ctx) {
    if (!flag() || n <= 0) return rule_pick;
    std::printf("ASK %d", n);
    for (int i = 0; i < n; ++i) std::printf(" %.4f", ctx[i]);
    std::printf("\n"); std::fflush(stdout);
    char buf[64];
    if (!std::fgets(buf, sizeof buf, stdin)) return rule_pick;      // EOF -> fail closed
    char* end = nullptr; long v = std::strtol(buf, &end, 10);
    if (end == buf || v < 0 || v >= n) return rule_pick;           // -1 / out-of-range / bad -> fail closed
    return static_cast<int>(v);
  }

  // Numeric-decision variant (e.g. a ZI bid/ask PRICE): route a value in [lo,hi] through the index
  // protocol (index = value-lo). `rule_value` = the value the rule drew (parity).
  inline int pick_range(int lo, int hi, int rule_value) {
    if (!flag() || hi < lo) return rule_value;
    int n = hi - lo + 1, rule_idx = rule_value - lo;
    if (rule_idx < 0) rule_idx = 0;
    if (rule_idx >= n) rule_idx = n - 1;
    return lo + pick(n, rule_idx);
  }
}
#endif // BASEAGENT_AUGMENTED_HPP
