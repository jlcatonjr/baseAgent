// augmented_seam_fuzz.cpp — the C++ twin of ports/c/tests/augmented_seam_fuzz.c: drive the native augmented
// decision seam (include/baseagent/augmented.hpp) with whatever the test feeds on stdin.
//
// Built by tests/test_augmented_seam_fuzz.py with -fsanitize=address,undefined (falling back to undefined alone
// where AddressSanitizer is unavailable). Same call sequence and the same stderr report as the C driver, so one
// Python model checks both: "<n> <rule> <result>" per pick, pick_zi reported as an index (price - lo).
//
// Usage: augmented_seam_fuzz <calls>   (stdin: the reply stream)
#include <cstdio>
#include <cstdlib>
#include "baseagent/augmented.hpp"

int main(int argc, char** argv) {
  const int calls = argc > 1 ? std::atoi(argv[1]) : 0;
  double ctx[9];
  int feats[9 * 3];
  for (int i = 0; i < 9; ++i) {
    ctx[i] = i * 0.125;
    for (int k = 0; k < 3; ++k) feats[i * 3 + k] = i + k;
  }
  ba_augmented::set(true);
  for (int i = 0; i < calls; ++i) {
    const int n = 1 + i % 9, rule = i % n;
    int r;
    switch (i % 4) {
      case 0: r = ba_augmented::pick(n, rule); break;
      case 1: r = ba_augmented::pick_ctx(n, rule, ctx); break;
      case 2: r = ba_augmented::pick_desc(n, rule, "t", feats, 3); break;
      default: r = ba_augmented::pick_zi("buyer", 10, 10 + n - 1, -1, -1, 99, 10 + rule) - 10; break;
    }
    std::fprintf(stderr, "%d %d %d\n", n, rule, r);
  }
  return 0;
}
