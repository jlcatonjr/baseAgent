// baseagent/invariant.hpp — the invariant-failure macro (plan wasm-in-guest-models, decision D13).
//
// The port's few `throw` sites are INVARIANT GUARDS (an un-endowed capability, a wrong-typed
// capability, an occupied cell, more agents than cells) and, since 1.1, the reach refusals of the spatial
// views (space.hpp: std::out_of_range / std::invalid_argument, ABM audit KF-01). The models never catch
// them: an honest model only asks for cells from its candidate set, so a refusal is a programming error;
// a caller MAY catch a reach refusal (ports/cpp/tests/reach_check.cpp does), and state is unchanged when it
// fires. So:
//   * NATIVE (exceptions enabled, not WASI): `BA_INVARIANT_FAIL(E, msg)` expands to exactly
//     `throw E(msg)` — the same token sequence the sites had before, so native behaviour (an uncaught
//     exception -> std::terminate) is unchanged.
//   * wasm32-wasip1 via wasi-sdk (no C++ exception support), any -fno-exceptions build, or a build that
//     defines BA_NO_EXCEPTIONS: it writes the exception type and message to stderr and calls
//     std::abort(), which on WASI is a trap (`unreachable`). The run fails closed either way; only the
//     unwinding mechanism differs.
// The gate is `__wasi__ || BA_NO_EXCEPTIONS || !__cpp_exceptions`. Clang and GCC both define the SD-6
// feature-test macro __cpp_exceptions when exceptions are enabled (their C++ default), so a default native
// build takes the `throw` branch. Checked 2026-10-02: with Apple clang 17 and GCC 15, every port model
// preprocesses (-E -P, whitespace-normalised) to the same token sequence as at 9f8621f, and the clang
// native binaries are byte-identical. wasi-sdk's clang++
// still defines __cpp_exceptions without -fno-exceptions, which is why __wasi__ is tested explicitly.
#ifndef BASEAGENT_INVARIANT_HPP
#define BASEAGENT_INVARIANT_HPP

#if defined(__wasi__) || defined(BA_NO_EXCEPTIONS) || !defined(__cpp_exceptions)
#include <cstdio>
#include <cstdlib>
#include <string>

namespace baseagent {
namespace detail {
[[noreturn]] inline void invariant_abort(const char* type, const std::string& msg) {
  std::fputs("baseagent invariant failed: ", stderr);
  std::fputs(type, stderr);
  std::fputs(": ", stderr);
  std::fputs(msg.c_str(), stderr);
  std::fputs("\n", stderr);
  std::abort();
}
}  // namespace detail
}  // namespace baseagent

#define BA_INVARIANT_FAIL(ExcType, msg) ::baseagent::detail::invariant_abort(#ExcType, std::string(msg))
#else
#define BA_INVARIANT_FAIL(ExcType, msg) throw ExcType(msg)
#endif

#endif  // BASEAGENT_INVARIANT_HPP
