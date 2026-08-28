//! Capability & endowment model — the POLA heart of baseAgent, expressed in Rust OWNERSHIP.
//!
//! This is the port's central claim (doc 08 §4.1 — Rust is the dual-axis anchor because
//! ownership/`&`/`&mut` map naturally onto WIT `own`/`borrow`). Read it as the Rust counterpart of
//! `baseagent/capability.py`.
//!
//! # Endowment = the agent's owned fields
//!
//! In the Python and C anchors an `Endowment` is a *dictionary* keyed by name, and `cap("name")`
//! raises if a capability is absent. That is POLA-*by-name*: the agent still runs inside a process
//! where the model, the grid, and a global RNG are all reachable by reflection / pointer arithmetic;
//! the endowment is a *discipline* the framework asks the agent to honour (see the "honest ceiling"
//! in `capability.py`).
//!
//! In Rust the endowment is not a dictionary at all — it is **the set of fields the agent struct
//! owns**. A `SchellingAgent` owns a `Locale` and an `Rng`; that is its entire authority, and the
//! compiler enforces it:
//!
//! * There is no `model: &Model` back-reference and no global, so an agent **cannot name** anything
//!   outside its own fields. "No ambient authority" is a property of the *reachability graph the
//!   type system permits*, checked at compile time — not a runtime convention. This is precisely the
//!   gap doc 01 §2 flags for the Python anchor ("discipline + trust, not a runtime boundary"): in
//!   safe Rust there is no `gc.get_referents`, no `__closure__`, no module-globals escape hatch.
//! * Granting a capability is a **move** (`own`): the model constructs the handle and moves it into
//!   the agent. After the move the model no longer holds that exact handle — authority flowed *down*
//!   and did not stay aliased (unless a handle is *deliberately* `Clone`d, which is visible in the
//!   source).
//! * Using a capability that mutates shared world state goes through `&mut` (`borrow`): the borrow
//!   checker serializes those uses, so the endowment discipline the Python/C anchors only *assert*
//!   is *mechanically enforced* here.
//!
//! # Where the boundary still leaks (honest ceiling, doc 01 §8 / doc 08 §4.1)
//!
//! Safe Rust closes the reflection/ambient-authority leak that the Python and C anchors carry. Two
//! residuals remain and are named, not hidden:
//!
//!  1. **Route-C forgeability.** doc 08 §4.1 gives Rust *two* routes: Route W (wit-bindgen, the
//!     memory-safe component path) and Route C (a raw C-ABI / FFI path). The moment a capability is
//!     represented as (or reachable through) a raw pointer across an FFI boundary — `unsafe`,
//!     `*mut T`, `transmute` — a handle becomes **forgeable**, exactly as in the C anchor: nothing
//!     stops fabricating a pointer to a `Market` you were never endowed with. The models in this
//!     crate use **only safe Rust** (no `unsafe`), so they sit on the Route-W side of that line; any
//!     future FFI/raw-pointer path reopens Route-C forgeability and must be treated as untrusted.
//!  2. **Interior sharing is runtime-checked, not compile-time.** The models share the model-owned
//!     world (grid / market / sugar field) between the model and many agent handles via
//!     `Rc<RefCell<_>>` (std-only, offline). `Rc` clones are *visible* aliasing of the world object,
//!     and `RefCell` moves the aliasing-XOR-mutation check from compile time to run time (a wrong
//!     access panics rather than being rejected by the compiler). This is still memory-safe and
//!     data-race-free, and crucially the agent **still only ever holds the attenuated handle** (a
//!     `Locale`, a `MarketHandle`), never the `Grid`/`Market` itself — but the "no aliasing" part of
//!     the guarantee is a runtime invariant here, not a static one. A pure component-model port
//!     (Route W, operator-OOB) would replace it with lent `&mut` world access per activation and
//!     recover the fully-static form.
//!
//! # The augmentation seam (doc 01 §4) — a `move` that enforces monotonicity
//!
//! `Endowment` below is a *thin, generic* record used to demonstrate the augmentation relation from
//! doc 01 §4 (plain agent → LLM-augmented agent = the SAME base + one added capability). Its
//! `augmented` method **consumes `self` by move** and returns a new endowment carrying an extra
//! capability. Move semantics make the doc-01 invariants ("monotonic grant; never mutates the
//! original; never removes authority") into compile-time facts: the pre-augmentation endowment is
//! *gone* after the call, so no code can accidentally keep using a stale, less-authorized copy, and
//! nothing can be dropped from the grant because `augmented` only adds.
//!
//! Concrete agents in this crate do NOT route their fields through `Endowment` — idiomatic Rust puts
//! the capabilities directly in the agent struct (that *is* the endowment). `Endowment` exists to
//! make the augmentation *relation* explicit and testable in the same shape as the Python reference.

/// Marker trait for an authority-bearing handle (parity with Python's `Capability` base).
///
/// Holding a `Capability` grants exactly the authority its methods expose and nothing more. Passing
/// one to another holder (by move) is the delegation mechanism, and it is confused-deputy-safe: you
/// hand the *handle*, never the underlying world object.
pub trait Capability {}

/// A plain agent needs no capabilities: the unit endowment.
#[derive(Clone, Copy, Debug, Default)]
pub struct NoEndowment;

/// A minimal endowment record used to demonstrate the doc-01 §4 augmentation relation.
///
/// `base` is whatever set of capabilities the plain agent holds (often a tuple or a small struct);
/// `augmented` adds one more (e.g. an LLM `model-access` handle) by **moving** the base in and a new,
/// strictly larger endowment out.
#[derive(Clone, Debug)]
pub struct Endowment<Base> {
    pub base: Base,
}

impl<Base> Endowment<Base> {
    pub fn new(base: Base) -> Self {
        Endowment { base }
    }

    /// Return a NEW endowment = this one plus `more` (the augmentation grant, doc 01 §4).
    ///
    /// Consumes `self` by move: the original endowment is dropped, so monotonicity ("never removes
    /// authority", "never mutates the original") is enforced by the type system. The result's type
    /// records the added capability, so the augmentation is visible in the signature — you cannot
    /// pretend a plain agent holds `model-access` without a value of that type existing.
    pub fn augmented<More>(self, more: More) -> Endowment<(Base, More)> {
        Endowment { base: (self.base, more) }
    }
}
