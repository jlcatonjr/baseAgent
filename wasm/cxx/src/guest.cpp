// wasm/cxx/src/guest.cpp — the generic CONFINED ACTUATOR agent as a WebAssembly guest (Route-W),
// written in C++17. It is the C++ sibling of wasm/ccpp/src/guest.c: same frozen `world
// augmented-agent`, same `step` export, same action protocol. Because the guest is a PURE actuator —
// it holds no model logic; it reads its own position, asks the mediated model for an action, and
// actuates that action through its capabilities only — a C++ build produces trajectories identical to
// the C build. The point of a separate C++ component is to demonstrate that C++ ALSO compiles to a
// valid Route-W component under the same containment guarantee (the wasm sandbox contains the memory
// unsafety of either native language), symmetric with the separate C and C++ native trace ports.
//
// ACTION PROTOCOL (string the model returns; integer args, stdio-free parsing):
//   "m X Y" move · "b P"/"a P" post bid/ask · "y N" benchmark compute+bid · "d" die · else/"s" stay
//
// Built with wasi-sdk clang++ (-std=c++17 -fno-exceptions -fno-rtti) so the import surface stays the
// four capabilities only — no iostream, no heap, no exceptions/RTTI runtime. Uses the `wit-bindgen c`
// bindings (their header is extern "C"-guarded); the `step` export therefore has C linkage.
#if defined(__has_include) && __has_include("augmented_agent.h")
#  include "augmented_agent.h"
#else
#  include "baseagent-abm.expected.h"
#endif

#include <cstdint>
#include <cstddef>
#include <string_view>

namespace {

// A tiny fixed-capacity, heap-free text buffer — the C++ stand-in for guest.c's append_* helpers.
// Templated on capacity so no allocation and no <string> are pulled in.
template <std::size_t Cap>
class FixedText {
public:
  void put(char c) { if (len_ < Cap) buf_[len_++] = c; }
  void put(std::string_view s) { for (char c : s) put(c); }
  void put_uint(std::uint32_t v) {
    char tmp[10]; std::size_t t = 0;
    do { tmp[t++] = static_cast<char>('0' + (v % 10u)); v /= 10u; } while (v && t < sizeof(tmp));
    while (t > 0) put(tmp[--t]);
  }
  std::uint8_t* data() { return reinterpret_cast<std::uint8_t*>(buf_); }
  std::size_t size() const { return len_; }
private:
  char buf_[Cap] = {};
  std::size_t len_ = 0;
};

// "y N" benchmark cap. N comes from the untrusted reply, so every guest (C, C++, Rust, Endo.js, Python, Julia)
// runs at most Y_MAX_ITERS iterations: 50x the benchmark's W = 20,000 (wasm/bench/bench-compute.mjs), so the
// benchmark is unchanged. A liveness bound; tests/test_guest_y_cap.py checks that the guests agree.
constexpr std::uint32_t Y_MAX_ITERS = 1000000u;

// Scan the next unsigned integer out of a byte span, skipping leading non-digits.
std::uint32_t parse_uint(const std::uint8_t* p, std::size_t len, std::size_t& pos) {
  while (pos < len && (p[pos] < '0' || p[pos] > '9')) ++pos;
  std::uint32_t v = 0;
  while (pos < len && p[pos] >= '0' && p[pos] <= '9') { v = v * 10u + static_cast<std::uint32_t>(p[pos] - '0'); ++pos; }
  return v;
}

// The market capability is grabbed, used once, and dropped — wrap that lifetime in RAII so every
// actuation path releases it (a small demonstration of C++ ownership over the same C ABI handles).
class MarketHandle {
public:
  MarketHandle() : own_(baseagent_abm_market_get_handle()), h_(baseagent_abm_market_borrow_handle(own_)) {}
  ~MarketHandle() { baseagent_abm_market_handle_drop_own(own_); }
  MarketHandle(const MarketHandle&) = delete;
  MarketHandle& operator=(const MarketHandle&) = delete;
  void post_bid(double p) { baseagent_abm_market_method_handle_post_bid(h_, p); }
  void post_ask(double p) { baseagent_abm_market_method_handle_post_ask(h_, p); }
private:
  baseagent_abm_market_own_handle_t own_;
  baseagent_abm_market_borrow_handle_t h_;
};

} // namespace

extern "C" bool exports_augmented_agent_step(void) {
  // 1. LOCALE — a POLA read of our own position (the guest genuinely uses its scoped capability).
  baseagent_abm_locale_own_view_t view_own = baseagent_abm_locale_get_view();
  baseagent_abm_locale_borrow_view_t view = baseagent_abm_locale_borrow_view(view_own);
  baseagent_abm_locale_cell_t here;
  baseagent_abm_locale_method_view_here(view, &here);

  FixedText<48> prompt;
  prompt.put(std::string_view{"act "});
  prompt.put_uint(here.x);
  prompt.put(' ');
  prompt.put_uint(here.y);

  // 2. MODEL — the augmentation: ask for an action. Mediated by the host (revocation/budget).
  baseagent_abm_model_access_own_model_t model_own = baseagent_abm_model_access_get_model();
  baseagent_abm_model_access_borrow_model_t model = baseagent_abm_model_access_borrow_model(model_own);
  augmented_agent_string_t p{ prompt.data(), prompt.size() };
  augmented_agent_string_t ret;
  baseagent_abm_model_access_ask_error_t err;
  bool alive = true;

  if (baseagent_abm_model_access_method_model_ask(model, &p, &ret, &err)) {
    // 3. ACTUATE the model's action through capabilities only.
    char a = 's';
    for (std::size_t i = 0; i < ret.len; ++i) { if (ret.ptr[i] != ' ') { a = static_cast<char>(ret.ptr[i]); break; } }
    if (a == 'm') {
      std::size_t pos = 1;
      std::uint32_t x = parse_uint(ret.ptr, ret.len, pos), y = parse_uint(ret.ptr, ret.len, pos);
      baseagent_abm_locale_cell_t dest{ x, y };
      baseagent_abm_locale_method_view_move_to(view, &dest);
    } else if (a == 'b' || a == 'a') {
      std::size_t pos = 1;
      double price = static_cast<double>(parse_uint(ret.ptr, ret.len, pos));
      MarketHandle mkt;
      if (a == 'b') mkt.post_bid(price); else mkt.post_ask(price);
    } else if (a == 'y') {
      // BENCHMARK "y N": run N iterations of the same 32-bit integer-mix loop as the C/Rust/Endo.js
      // guests, then post the result as a bid — a non-elidable capability sink (bench-compute.mjs).
      std::size_t pos = 1;
      std::uint32_t n = parse_uint(ret.ptr, ret.len, pos);
      if (n > Y_MAX_ITERS) n = Y_MAX_ITERS;   // cap N at Y_MAX_ITERS (see its declaration)
      std::uint32_t h = static_cast<std::uint32_t>(here.x * 73856093u) ^ static_cast<std::uint32_t>(here.y * 19349663u) ^ 0x9e3779b9u;
      for (std::uint32_t i = 0; i < n; ++i) { h ^= h << 13; h ^= h >> 17; h ^= h << 5; h *= 0x9e3779b1u; }
      MarketHandle mkt;
      mkt.post_bid(static_cast<double>(h % 1000u));
    } else if (a == 'd') {
      alive = false;
    } // else 's' / unknown -> stay
    augmented_agent_string_free(&ret);
  } else {
    baseagent_abm_model_access_ask_error_free(&err); // fail-closed: stay
  }

  baseagent_abm_model_access_model_drop_own(model_own);
  baseagent_abm_locale_view_drop_own(view_own);
  return alive;
}
