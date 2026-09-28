# Critical Analysis: "WASM Is Sandboxed, So It Naturally Supports Server Security"

> Companion note for the chapter 2 exercises. Reviews a common claim about
> WebAssembly's security properties, separates what is true from what is
> overstated, and proposes a defensible restatement.

## The statement under review

> "A program compiled via WASM, rather than through the native compiler, is
> essentially sandboxed. Thus WASM naturally supports server security where
> script is compiled and executed."

The statement contains two linked claims and several loaded word choices. It is
**directionally correct but overstated**, and the reasoning conflates three
different things: (1) *compiling* to WASM, (2) the *runtime* that executes it,
and (3) *isolation of the host from the guest* versus *safety of the code
inside the guest*. Each is analyzed below.

## Verdict at a glance

| Claim / phrase | Assessment |
|---|---|
| "compiled via WASM ... is essentially sandboxed" | **Partly true.** Sandboxing is real, but it is a property of the *runtime*, not of compilation, and it isolates the host from the module — it does not make code inside the module memory-safe. |
| "rather than through the native compiler" | **Misleading.** The compiler frontend is largely shared (e.g. LLVM). The security difference comes from the *execution model of the target*, not from which compiler produced it. |
| "naturally supports server security" | **Partly true, needs qualification.** WASM's isolation and capability model are genuinely useful server-side, but security depends on runtime correctness, capability granting, and side-channel exposure. |
| "where script is compiled and executed" | **Loose terminology.** WASM is compiled bytecode, not a script; and the runtime itself compiles it to native code, which is a security-critical step. |

## Claim 1 — "A program compiled via WASM is essentially sandboxed"

### What is true

WebAssembly's design does provide strong isolation, and these guarantees are
real:

- **No ambient authority.** A module can do *nothing* to the outside world
  except call the functions the host explicitly provides as imports. It has no
  built-in access to the filesystem, network, clock, or syscalls. This
  capability-based model is the core of the sandbox.
- **Linear-memory isolation.** A module's heap is a single contiguous, bounds-
  checked "linear memory." The module cannot read or write host memory or the
  runtime's memory; out-of-bounds accesses trap.
- **Protected control flow.** Control flow is structured, and the call stack
  (return addresses, locals) is managed by the runtime *outside* linear memory,
  so classic return-address-overwrite / return-oriented-programming techniques
  do not apply. Indirect calls go through type-checked function tables.
- **Validation before execution.** Modules are type-checked and validated up
  front; the WASM type system has formal foundations, and a validated module
  cannot violate the memory/type invariants of the abstract machine.

### What is overstated or wrong

1. **The sandbox is a property of the runtime, not of compilation.** Compiling
   to WASM produces a module that *can be* sandboxed by a conforming runtime.
   The isolation is enforced when Wasmtime, V8, WasmEdge, etc. execute it — not
   by the act of compiling. A `.wasm` file sitting on disk has no magic safety;
   an incorrect or misconfigured runtime can fail to enforce the guarantees.

2. **"rather than through the native compiler" misattributes the cause.** For
   C/C++/Rust, the *same* compiler infrastructure (LLVM) is typically used; only
   the target changes (`wasm32` instead of `x86_64`). The security difference is
   the **execution model of the WASM target** (bounds-checked linear memory, no
   ambient authority), not the choice of compiler. A native binary can also be
   sandboxed (seccomp, containers, gVisor, VMs); WASM just makes a portable,
   fine-grained sandbox the default.

3. **Isolation of the host ≠ safety of the guest.** This is the most important
   nuance. The sandbox protects the *host* from a malicious or buggy module. It
   does **not** make the code *inside* the module memory-safe. A C program with
   a buffer overflow, compiled to WASM, still has that overflow — it just cannot
   escape the linear memory. Worse, WASM linear memory typically lacks the
   hardening that modern native platforms provide: no ASLR within linear memory,
   no stack canaries, no guard pages between allocations. As a result, classic
   intra-module memory corruption (overwriting adjacent buffers or heap
   metadata, redirecting an indirect call to another same-typed function) can be
   *more* tractable inside a WASM module than in a hardened native binary. This
   is documented in the security-research literature (see "Everything Old Is New
   Again: Binary Security of WebAssembly," listed in Sources). So "essentially
   sandboxed" describes *containment*, not *inner safety*, and the two are often
   conflated.

## Claim 2 — "Thus WASM naturally supports server security where script is compiled and executed"

### What is true

There is a genuine, active reason WASM is used server-side for security:

- **Untrusted-code isolation with low overhead.** WASM gives per-module
  isolation with faster startup and lower memory cost than containers or VMs,
  which is why edge/FaaS platforms and plugin systems adopt it to run untrusted
  or multi-tenant code (Wasmtime, and platforms in the Bytecode Alliance
  ecosystem, are built around this).
- **Deny-by-default capabilities via WASI.** On the server, system access is
  granted through WASI (the WebAssembly System Interface), which is
  capability-oriented: a module gets a filesystem handle or socket only if the
  host explicitly hands it one. This is a strong foundation for least-privilege
  execution.

### Why "naturally" and "server security" need heavy qualification

- **Security depends on runtime correctness.** The sandbox is only as strong as
  its implementation. Runtimes are complex (they JIT/AOT-compile WASM to native
  code), and sandbox-escape bugs have been found and patched in real runtimes.
  "Naturally" understates how much rests on the runtime.
- **The runtime *compiles* the module — that step is security-critical.**
  "where script is compiled and executed" glosses over the fact that the runtime
  itself translates WASM to native machine code. A codegen bug there can break
  isolation. Security is not a free consequence of the format.
- **Granting capabilities re-opens the surface.** The moment you grant a module
  filesystem or network access through WASI, the guarantees narrow to whatever
  those capabilities permit. Over-broad grants (e.g. full network access) enable
  application-level attacks such as SSRF that the sandbox does nothing to
  prevent. Security = sandbox + disciplined capability granting.
- **Side channels cross the boundary.** WASM's memory isolation does not
  inherently stop microarchitectural side-channel attacks (Spectre-type). These
  can leak data across the sandbox boundary and require separate mitigations.
- **The sandbox addresses containment, not application security.** Logic bugs,
  the module's own vulnerabilities, and supply-chain risk in the `.wasm` you
  chose to run are all outside what WASM isolation covers.
- **"Script" is the wrong word.** WASM is a compiled binary bytecode with a
  defined type system, not a script. The phrasing suggests interpreted
  scripting, which mischaracterizes both the artifact and its threat model.

## Is additional nuance justified? Yes — and it changes the conclusion

The original statement is best read as a compressed intuition that is *pointing
at* something real: WASM's default-deny, capability-based, memory-isolated
execution model makes it a strong building block for running untrusted code on
servers. But as written it (a) credits compilation rather than the runtime,
(b) implies inner memory safety that WASM does not provide, and (c) treats
"security" as automatic rather than as the outcome of a correctly implemented
runtime plus careful capability configuration. Each of those is a substantive
correction, so the nuance is not pedantic — it changes what a reader should
conclude and how they should deploy WASM.

## A defensible restatement

> When executed by a conforming runtime, a WebAssembly module runs in a
> sandbox: it has no access to the host beyond the capabilities explicitly
> imported (on servers, typically via WASI), and its linear memory is isolated
> and bounds-checked so it cannot reach host or runtime memory. This makes WASM
> a strong foundation for running untrusted code server-side with lower overhead
> than containers or VMs. However, the guarantees come from the *runtime*, not
> from the mere fact of compiling to WASM; they isolate the host from the module
> but do **not** make the module's own code memory-safe; and real-world security
> still depends on runtime correctness, least-privilege capability granting, and
> mitigation of side channels.

## Sources to verify against

Primary/authoritative sources for the claims above. These are listed for
verification; they have not been re-fetched and confirmed in this session, so
this note should pass the repository's citation/claim audit before it feeds any
compiled deliverable.

- WebAssembly security overview — <https://webassembly.org/docs/security/>
- WebAssembly Core Specification (validation, execution, soundness) — <https://webassembly.github.io/spec/>
- WASI (capability-based system interface) — <https://github.com/WebAssembly/WASI>
- Wasmtime security documentation — <https://docs.wasmtime.dev/security.html>
- Bytecode Alliance — <https://bytecodealliance.org/>
- D. Lehmann, J. Kinder, M. Pradel, "Everything Old Is New Again: Binary
  Security of WebAssembly," USENIX Security 2020 — intra-module memory
  corruption and absence of common mitigations inside linear memory.
  <https://www.usenix.org/conference/usenixsecurity20/presentation/lehmann>

## Audit note

Self-audit applied before saving:

- Each claim in the original statement is graded explicitly rather than accepted
  or rejected wholesale.
- Every security guarantee is attributed to its actual enforcement point (the
  runtime), and the host-vs-guest distinction is stated explicitly to avoid the
  most common overstatement.
- Empirical claims about intra-module memory unsafety are attributed to named
  research rather than asserted from memory, and flagged for verification.
- No source is presented as verified; all appear under "Sources to verify
  against," consistent with this repository's fail-closed citation policy.
