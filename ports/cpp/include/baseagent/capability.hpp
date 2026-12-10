// baseagent/capability.hpp — the POLA heart of the C++ port.
//
// An agent is an object-capability holder: at construction it receives an *Endowment* — the set of
// capabilities the model chose to grant it — and it can reach *only* what that endowment names.
// There is no global registry and no ambient `Model` back-reference; an agent's authority is exactly
// the closure of its endowment (doc 01 §2, §3; mirrors baseagent/capability.py).
//
// OWN / BORROW via RAII (doc 08 §4.3 — "C++ = like C, with RAII; RAII scoping aids own/borrow
// discipline"). This header expresses the two WIT dispositions (04 §2.3) with C++ ownership:
//   * OWN    — the Endowment *owns* each granted capability as a `std::unique_ptr<Capability>`
//              (move-only, single owner, released deterministically when the endowment dies). This
//              is the WIT `own<resource>`: exactly one holder, handed over by move, destroyed at
//              scope end. `cap<T>(name)` returns a *reference* (a borrow) into that owned slot.
//   * BORROW — a capability that reaches a *model-owned* world object (a Grid, a SugarField, a
//              Market) holds it as a NON-owning raw pointer. That is the WIT `borrow<resource>`:
//              valid only within the lifetime of the owner. RAII makes the obligation concrete —
//              the model must outlive its agents, and each model destructor clears `agents_` before
//              its world members die, so borrowers are destroyed before what they borrow.
//
// HONEST CEILING (doc 01 §2, §8; doc 08 §4.3, §7). In C++ this POLA is *discipline + language
// scoping, not a runtime boundary*. C++ is memory-unsafe: a hostile or buggy agent can forge a
// pointer, cast away const, retain a borrowed raw pointer past its owner's death (use-after-free),
// or reach past its endowment through the flat address space. This is the Route-C forgeability of
// doc 08 §5 / §7: a native handle is a raw reference a memory-unsafe agent could forge. The
// framework does NOT claim to catch that — plain agents are trusted, modeler-authored code, which
// is exactly why the *augmented* (untrusted LLM) tier gets the real runtime boundary and plain
// agents do not. What C++ adds over C here is RAII: deterministic release and scoped ownership that
// *aid* the discipline; they do not enforce it.
#ifndef BASEAGENT_CAPABILITY_HPP
#define BASEAGENT_CAPABILITY_HPP

#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "invariant.hpp"

namespace baseagent {

/// Raised when an agent reaches for a capability it was not endowed with (or of the wrong type).
class CapabilityError : public std::runtime_error {
 public:
  explicit CapabilityError(const std::string& msg) : std::runtime_error(msg) {}
};

/// Marker base for an authority-bearing handle.
///
/// Holding a Capability grants exactly the authority its methods expose and nothing more. Passing a
/// Capability to another holder is the delegation mechanism (confused-deputy-safe: you hand the
/// handle, not the underlying object). Subclasses expose narrow, attenuated authority — a
/// neighbourhood view, an RNG stream, a market handle. Polymorphic so an Endowment can hold any
/// capability behind a base pointer and hand back a typed reference via dynamic_cast.
class Capability {
 public:
  virtual ~Capability() = default;
};

/// The set of capabilities an agent is granted at construction (its "world", the WIT sense).
///
/// POLA: `get` on an un-endowed name THROWS rather than silently returning null, so a capability an
/// agent was not granted is unreachable *by name*, not merely "denied". The endowment OWNS its
/// capabilities (unique_ptr — WIT `own`); `get`/`get_as` return references (WIT `borrow`) into those
/// owned slots. Move-only, so a grant cannot be silently aliased.
class Endowment {
 public:
  Endowment() = default;
  Endowment(Endowment&&) noexcept = default;
  Endowment& operator=(Endowment&&) noexcept = default;
  Endowment(const Endowment&) = delete;             // grants are not silently copyable
  Endowment& operator=(const Endowment&) = delete;

  /// Grant one named capability (transfers ownership — the `own` move).
  Endowment& grant(const std::string& name, std::unique_ptr<Capability> cap) {
    caps_[name] = std::move(cap);
    return *this;
  }

  bool has(const std::string& name) const { return caps_.find(name) != caps_.end(); }

  std::vector<std::string> names() const {
    std::vector<std::string> out;
    out.reserve(caps_.size());
    for (const auto& kv : caps_) out.push_back(kv.first);
    return out;  // std::map iterates in sorted key order
  }

  /// Fetch a granted capability by name (borrow). Throws CapabilityError if not endowed.
  Capability& get(const std::string& name) {
    auto it = caps_.find(name);
    if (it == caps_.end()) {
      std::string have;
      for (const auto& kv : caps_) { have += (have.empty() ? "" : ", "); have += kv.first; }
      BA_INVARIANT_FAIL(CapabilityError, "agent is not endowed with capability '" + name +
                                         "' (has: " + (have.empty() ? "none" : have) + ")");
    }
    return *it->second;
  }

  /// Fetch a granted capability by name and static type (borrow). Throws if absent or wrong type.
  template <class T>
  T& get_as(const std::string& name) {
    T* p = dynamic_cast<T*>(&get(name));
    if (p == nullptr) {
      BA_INVARIANT_FAIL(CapabilityError, "capability '" + name + "' is not of the requested type");
    }
    return *p;
  }

 private:
  std::map<std::string, std::unique_ptr<Capability>> caps_;
};

/// Convenience: build a unique_ptr capability of a concrete type (the mint-and-grant idiom).
template <class T, class... Args>
std::unique_ptr<T> make_capability(Args&&... args) {
  return std::make_unique<T>(std::forward<Args>(args)...);
}

}  // namespace baseagent

#endif  // BASEAGENT_CAPABILITY_HPP
