# The Security Benefits of WebAssembly

> A substantive review of *why* WebAssembly is a strong foundation for security,
> developed from the defensible restatement in
> `01-wasm-sandboxing-and-server-security.md`. Companion note for the learning
> path. It states the benefits fully while marking the conditions under which
> each one actually holds.

## Thesis

The prior note ("WASM Is Sandboxed, So It Naturally Supports Server Security")
concluded with this defensible restatement:

> When executed by a conforming runtime, a WebAssembly module runs in a sandbox:
> it has no access to the host beyond the capabilities explicitly imported (on
> servers, typically via WASI), and its linear memory is isolated and
> bounds-checked so it cannot reach host or runtime memory. This makes WASM a
> strong foundation for running untrusted code server-side with lower overhead
> than containers or VMs. However, the guarantees come from the *runtime*, not
> from the mere fact of compiling to WASM; they isolate the host from the module
> but do **not** make the module's own code memory-safe; and real-world security
> still depends on runtime correctness, least-privilege capability granting, and
> mitigation of side channels.

This report expands the first half — the genuine benefits — into their concrete
mechanisms, and keeps the second half as the boundary conditions on each
benefit. The framing throughout: WASM's value is *containment of untrusted
code*, and each benefit below is a distinct facet of that.

## The problem WASM's security model solves

The recurring hard problem is **running code you do not fully trust** — a
third-party plugin, a multi-tenant customer function, a parsing library exposed
to hostile input — inside a process you *do* trust, without giving it the
privileges of that process. Traditional answers trade off along one axis:

- **OS processes / containers:** decent isolation, but heavyweight startup and
  memory cost, and a large syscall attack surface.
- **VMs:** strong isolation, but the heaviest cost and slowest startup.
- **In-process language sandboxes (e.g. JS isolates):** light, but tied to one
  language and its runtime's safety.

WASM occupies a useful point on this spectrum: **in-process, language-agnostic,
default-deny isolation with near-native speed and sub-millisecond startup.**
The benefits below are what make that point reachable.

## Benefit 1 — Capability-based security: no ambient authority

The single most important property. A WASM module begins with **zero** ability
to affect the outside world. It cannot open a file, make a network call, read
the clock, or invoke a syscall unless the host explicitly passes in a function
(an *import*) that does so. On servers this is mediated by **WASI**, whose
filesystem and socket access is handed out as explicit capabilities (e.g. a
pre-opened directory handle) rather than as ambient global permissions.

Why it matters: least privilege becomes the *default* rather than something you
must retrofit. A module you never grant network access to simply *cannot* make
network calls — the capability does not exist in its world. This is a stronger
posture than allow-lists layered on top of an otherwise-privileged process.

*Condition:* the benefit is exactly as strong as the capabilities you grant.
Handing a module a broad filesystem root or unrestricted sockets re-opens the
surface. Least-privilege granting is the operator's responsibility.

## Benefit 2 — Memory isolation between guest and host

Each module's heap is a single, contiguous **linear memory** that is
bounds-checked; out-of-bounds accesses trap rather than reading or writing
arbitrary addresses. Crucially, the module cannot reference host memory or the
runtime's own memory at all — there are no raw host pointers in the WASM value
space. A compromised or malicious module therefore cannot read secrets from the
host process's heap or corrupt the runtime's state through memory access.

Why it matters: this is the mechanism that makes "run it in-process, but
contained" credible. The blast radius of a memory bug in the guest is confined
to the guest's own linear memory.

*Condition:* this isolates the **host from the guest**. It does **not** make the
code *inside* the guest memory-safe — see "Boundaries" below.

## Benefit 3 — Control-flow integrity by construction

WASM does not expose arbitrary jumps. Control flow is **structured** (blocks,
loops, ifs with explicit labels), and the call stack — return addresses and
local variables — is managed by the runtime *outside* the linear memory the
program can address. Function pointers are not raw addresses; indirect calls go
through a **type-checked table**, so a call can only land on a function of the
matching signature.

Why it matters: entire classes of native exploitation — overwriting a return
address on the stack, return-oriented programming against arbitrary gadgets,
jumping into the middle of a function — are structurally unavailable, not merely
mitigated.

*Condition:* an attacker who controls an indirect-call index can still redirect
a call to *another function of the same type* within the module; CFI narrows the
target set, it does not eliminate all control-flow manipulation inside the
sandbox.

## Benefit 4 — Validation and formal foundations

Before a module runs, the runtime **validates** it: the bytecode is type-checked
against WASM's static type system, rejecting malformed or ill-typed modules up
front. WASM's semantics and type system have a formal specification, and the
soundness of the type system (a validated module respects the abstract machine's
memory and type invariants) has been the subject of mechanized proof work.

Why it matters: safety is a checked, machine-verifiable property of the artifact
rather than a matter of trusting the toolchain that produced it. A module from
an untrusted compiler is still validated by the trusted runtime.

*Condition:* validation certifies properties of the *abstract machine*. The
runtime's own compilation of validated WASM to native code must also be correct
for the guarantees to survive to execution (see Benefit 5's condition).

## Benefit 5 — A uniform, language-agnostic sandbox

Because the isolation lives at the WASM execution layer, one security policy
applies uniformly to modules compiled from C, C++, Rust, AssemblyScript, Go, and
more. You do not need a separate sandboxing story per source language.

Why it matters, with a concrete precedent: Firefox uses this to retrofit
isolation onto risky C/C++ libraries (font shaping, image/media decoders) by
compiling them to WASM and then to native code, so a bug in a decoder cannot
directly corrupt the browser process (the RLBox project). The same mechanism
that sandboxes an untrusted *program* can sandbox an untrusted *library* inside
a trusted application — "software fault isolation" as a reusable tool.

## Benefit 6 — Lightweight isolation enables better security architecture

WASM modules start in well under a millisecond and cost little memory, so
isolation can be applied at a **fine granularity** that would be impractical
with containers or VMs: a fresh sandbox per request, per tenant, or per plugin
instance. This is the basis of the "nanoprocess" idea — many small,
individually-sandboxed, least-privilege components composed together.

Why it matters: cheap isolation changes what is *architecturally feasible*.
Security controls that are expensive tend to be shared or skipped; controls that
are cheap can be applied pervasively, shrinking each component's blast radius.

*Condition:* low overhead is a benefit only if the per-instance isolation is
actually used; running many tenants in one long-lived sandbox forfeits it.

## Boundaries: where the benefits stop (and why naming them strengthens the case)

A credible security report must state what the model does *not* do, because
misplaced confidence is itself a vulnerability.

- **Host-from-guest, not intra-guest safety.** The sandbox contains the module;
  it does not fix the module's own bugs. A buffer overflow in C compiled to WASM
  still corrupts that module's linear memory, and WASM memory often lacks native
  hardening (no ASLR within linear memory, no stack canaries, no inter-allocation
  guard pages), so intra-module corruption can be *more* tractable than in a
  hardened native binary. WASM protects your *host* from a compromised module,
  not the module from itself.
- **The guarantees are the runtime's, not the format's.** Isolation is enforced
  when a conforming runtime executes the module, and that runtime typically
  JIT/AOT-compiles WASM to native code — a complex, security-critical step where
  a codegen or bounds-check bug can become a sandbox escape. Keeping the runtime
  current is part of the security posture.
- **Capabilities define the real perimeter.** Every capability you grant (a
  directory, a socket) is attack surface the sandbox will not second-guess;
  application-level abuse such as SSRF through a granted socket is out of scope
  for WASM isolation.
- **Side channels can cross the boundary.** Memory isolation does not stop
  microarchitectural (Spectre-type) leakage; defending against it needs separate
  measures such as process-level isolation between mutually distrusting modules.
- **Supply chain and logic bugs are unaddressed.** WASM does not vet the module
  you *chose* to run; a malicious-but-well-behaved module operating within its
  granted capabilities is still doing what you permitted.

## Realizing the benefits in practice

The benefits are real but conditional, so the operating guidance is:

1. **Grant the minimum capabilities** a module needs, and no ambient ones.
   Prefer narrow, pre-opened handles over broad roots.
2. **Keep the runtime patched** and pin to versions with a maintained security
   process; treat the runtime as part of your trusted computing base.
3. **Do not treat the sandbox as intra-module safety.** Continue to fuzz,
   memory-check, and harden the guest code itself; the sandbox is defense in
   depth, not a substitute.
4. **Isolate mutually distrusting modules at the process level** when side
   channels are in scope.
5. **Use fine-grained, short-lived instances** (per request/tenant) to actually
   collect the low-overhead-isolation benefit.
6. **Vet the modules you run;** provenance and supply-chain controls still apply.

## Conclusion

WebAssembly's security value is best stated precisely: it provides
**default-deny, capability-based, memory-isolated, control-flow-integral,
language-agnostic containment of untrusted code, cheaply enough to apply
pervasively.** Those are substantive, mechanism-backed benefits, and they make
WASM a strong foundation for running untrusted code — especially server-side and
inside larger trusted applications. They are also *conditional*: they hold to
the extent the runtime is correct, capabilities are granted with discipline,
side channels are separately mitigated, and no one mistakes host-from-guest
isolation for guest-internal memory safety. Naming those conditions does not
weaken the case for WASM; it is what lets the case be relied upon.

## Sources to verify against

Listed for verification; not re-fetched and confirmed in this session. This note
should pass the repository's citation/claim audit before feeding any compiled
deliverable.

- WebAssembly security overview — <https://webassembly.org/docs/security/>
- WebAssembly Core Specification (validation, execution, type soundness) — <https://webassembly.github.io/spec/>
- WASI (capability-based system interface) — <https://github.com/WebAssembly/WASI>
- Wasmtime security documentation — <https://docs.wasmtime.dev/security.html>
- Bytecode Alliance — <https://bytecodealliance.org/>
- L. Clark, "Standardizing WASI / nanoprocesses" (Mozilla Hacks) — the
  lightweight-isolation / nanoprocess model. <https://hacks.mozilla.org/2019/03/standardizing-wasi-a-webassembly-system-interface/>
- S. Narayan et al., "Retrofitting Fine-grained Isolation in the Firefox
  Renderer" (RLBox), USENIX Security 2020 — WASM-based software fault isolation
  of native libraries. <https://www.usenix.org/conference/usenixsecurity20/presentation/narayan>
- D. Lehmann, J. Kinder, M. Pradel, "Everything Old Is New Again: Binary
  Security of WebAssembly," USENIX Security 2020 — intra-module memory
  corruption and missing mitigations inside linear memory.
  <https://www.usenix.org/conference/usenixsecurity20/presentation/lehmann>

## Audit note

Self-audit applied before saving:

- The report is built from the approved restatement: its first half became the
  enumerated benefits (Sections 1–6); its second half became explicit
  *conditions* on each benefit and the "Boundaries" section.
- Every benefit names its enforcement mechanism and is attributed to the
  *runtime*, avoiding the "compilation makes it safe" overstatement corrected in
  the companion note.
- The host-from-guest vs. intra-guest distinction is stated wherever it could be
  misread, so no benefit is inflated into a guarantee WASM does not provide.
- Concrete precedents (RLBox, nanoprocess) are attributed to named sources
  rather than asserted, and flagged for verification.
- No source is presented as verified; all appear under "Sources to verify
  against," consistent with the repository's fail-closed citation policy.
