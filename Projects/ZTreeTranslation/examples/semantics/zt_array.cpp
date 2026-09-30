// zt_array.cpp: z-Tree array index round-to-nearest + clamp [ZT §3.12.5], the C++17 port of `ZtArray`
// and `test_array_clamp` from examples/zt_semantics.py. Standalone semantics self-test; no baseAgent
// core needed. Built and run by the "semantics kernel" section of run_all.sh.
//
// Build (repo root):
//   c++ -std=c++17 -O2 -Wall -Wextra -Werror -ffp-contract=off \
//       Projects/ZTreeTranslation/examples/semantics/zt_array.cpp -o /tmp/zt_array_cpp
// Run:  /tmp/zt_array_cpp
#include <cmath>
#include <cstdio>
#include <vector>

namespace {
// z-Tree round(x,y): std::round is ties-away-from-zero [ZT §9.1.11].
double zt_round(double x, double y) { return std::round(x / y) * y; }

// z-Tree `array v[lo, hi, step]`: indices round to the nearest slot and clamp [ZT §3.12.5].
class ZtArray {
 public:
  ZtArray(double lo, double hi, double step)
      : lo_(lo), step_(step), n_(static_cast<int>(zt_round((hi - lo) / step, 1)) + 1),
        v_(static_cast<std::size_t>(n_), 0.0) {}   // zero-initialized
  double get(double idx) const { return v_[slot(idx)]; }
  void set(double idx, double val) { v_[slot(idx)] = val; }

 private:
  // index tie rule is [UNSPECIFIED] (01 U5); current default: zt_round ties-away-from-zero (pending P4b).
  std::size_t slot(double idx) const {
    int k = static_cast<int>(zt_round((idx - lo_) / step_, 1));
    if (k < 0) k = 0;
    if (k > n_ - 1) k = n_ - 1;
    return static_cast<std::size_t>(k);
  }
  double lo_, step_;
  int n_;
  std::vector<double> v_;
};
}  // namespace

int main() {
  // [ZT §3.12.5, 01 §5.2-5.3, 02 §4.4]: array p[10,20,5]; p[30]=3 lands in p[20]; p[10]+p[20] == 4.
  ZtArray p(10, 20, 5);
  p.set(10, 1); p.set(15, 5); p.set(20, 2);
  p.set(30, 3);   // write above hi clamps to the top slot p[20]
  bool ok = (p.get(20) == 3.0) && (p.get(10) + p.get(20) == 4.0);
  if (!ok) { std::puts("zt_array cpp     FAIL test_array_clamp"); return 1; }
  std::puts("zt_array cpp     PASS test_array_clamp");
  return 0;
}
