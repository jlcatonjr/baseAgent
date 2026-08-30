# Language Anchor Selection for baseAgent

**Which two languages best capture (1) a low-level programming baseline and (2) secure programming under the Principle of Least Authority (POLA)?**

- **Project:** baseAgent — a generalized, POLA-enforcing agent-based-modeling framework
- **Deliverable:** decision-support report (Track B)
- **Date:** 2026-08-27
- **Status:** UNVERIFIED (source-grounded). Every source below carries a verification flag (PRIMARY / DOCS / BLOG / UNVERIFIED). Per the researchteam anti-fabrication ceiling, a cited source is *navigation for a human to confirm*, not proof; nothing here should be treated as verified truth until the underlying source is read. Two PDFs and several bot-blocked pages are flagged for a second look before direct quotation.

---

## 1. Executive summary

**Recommendation — the two anchors:**

| Aspect | Recommended anchor | Strongest counter-candidate | Verdict |
|---|---|---|---|
| **Low-level baseline** (bare-metal, canonical porting/ABI target) | **C** | Rust | Confirmed |
| **Secure / POLA** (object-capability, least authority by construction) | **Endo.js (SES / Hardened JavaScript)** | Pony; WASI | Confirmed |

**Your intuition (C + Endo.js) is correct, and the evidence is decisive — but for a specific reason worth internalizing:** the two languages are not merely "good at" their aspect; they are the two *endpoints* of the design space baseAgent must span. C is the one language every other language's foreign-function interface routes *through* (`extern "C"`, `#[repr(C)]`, `ctypes`, `ccall`, the WebAssembly Canonical ABI all lower to the C ABI), which is exactly what a "template that ports to many languages" needs its bare-metal anchor to be. Endo.js is the living, standards-track, production continuation of Mark Miller's object-capability lineage (the same lineage the security literature is built on), and it enforces POLA *at the language level, by construction* — Compartments start with **no ambient authority** by default. The other candidates you named — **C++** and **Rust** — are strong generalists but weak *anchors*: their native ABIs are explicitly unstable, and neither enforces object-capabilities by construction.

**Where C++ and Rust land:** not as anchors, but as first-class **port targets** that interpolate between the two anchors. Rust in particular is the natural **third reference** (memory-safe systems performance, `cap-std` for opt-in capability discipline) and the recommended language for *new* native components that do not themselves have to *be* the ABI substrate.

**One orthogonal addition the research surfaced:** **WebAssembly/WASI** is not an authoring anchor but is the best available **confinement substrate** for running an adversarial agent's *code* (unforgeable handles, zero ambient authority, language-agnostic). It complements both anchors and is the cleanest bridge between the managed-ocap world (Endo.js) and the bare-metal world (C).

**A load-bearing security finding:** **Goose does not confine itself.** Its permission modes are in-process approval gates, and its only OS sandbox is optional, off-by-default, and macOS-only (Apple Seatbelt). It has no built-in Linux/Windows confinement. Therefore baseAgent **must** impose "outside-in" confinement around each Goose-enabled agent — which is precisely the job of the C/OS-mechanism anchor (Capsicum / Landlock / seccomp / fd-passing) and what Endo.js does natively in-process. This is not a nice-to-have; it is the reason the POLA anchor and the low-level anchor both exist.

---

## 2. Evaluation criteria

**Low-level baseline** — the bare-metal anchor. Weighted for baseAgent's actual need: a *canonical substrate other languages bind to*.
- **L1. Canonical ABI / porting-target role** (decisive) — is this the ABI other languages already interoperate through?
- **L2. Minimal runtime** — can it run freestanding, with no GC, no mandatory runtime/exception machinery?
- **L3. Performance tier** — top, no-GC tier.
- **L4. Stability & longevity** — is the language and its ABI stable enough to anchor a framework for years?
- **L5. Direct memory/hardware control & portability** across targets.

**Secure / POLA** — the least-authority anchor. Weighted for confining a potentially-adversarial LLM+Goose agent.
- **S1. No ambient authority by default** (decisive) — does code start with *nothing* and receive only what it is explicitly granted?
- **S2. Unforgeable, attenuable capabilities** — can authority be handed out as narrow, non-amplifiable references?
- **S3. Confused-deputy safety** — can an agent call the model without inheriting the model's authority?
- **S4. Confinement of untrusted code** — can it bound an actively adversarial component?
- **S5. Maturity, tooling & lineage** — maintained, adoptable, and connected to the ocap research canon.

---

## 3. Low-level aspect — C vs C++ vs Rust vs Zig

### The decisive criterion (L1): C is the ABI everyone else routes through

Every other candidate exposes cross-language interop **through the C ABI**, and several explicitly disclaim a stable native ABI of their own:

- **Rust** defaults its `extern` blocks to the `"C"` ABI, and states plainly that *"The Rust ABI offers no stability guarantees"*; FFI is *"the platform's C ABI,"* with `#[repr(C)]` the only layout guaranteed *"compatible with the platform's representation in C"* (Rust Reference; Rustonomicon — **PRIMARY**).
- **C++** has a full binary contract (the Itanium C++ ABI) but it is **version-fragile**: GCC's own libstdc++ policy states you cannot substitute an earlier library binary and *"remain link compatible,"* and *"mixing C++ ABIs is not recommended"*; `extern "C"` exists precisely as the stable interop escape hatch (Itanium C++ ABI; GCC libstdc++ ABI policy; cppreference language linkage — **PRIMARY/DOCS**).
- **Python** (`ctypes`) and **Julia** (`ccall`/`@ccall`) have *no* native cross-language ABI; both call **into C** directly as their FFI (official docs — **DOCS**).
- Even **WebAssembly's Component Model** defines a **Canonical ABI** that C, Rust, and others *lower to* — i.e., the interop story is again a shared lowest-common-denominator, mirroring C's role (bytecodealliance component-model spec — **PRIMARY/DOCS**).

For a framework whose entire premise is "author once, port to C, Rust, C++, Python, Julia, Endo.js," the anchor must be the thing the ports can all bind to. That is C, uniquely.

### The other criteria

- **L2 minimal runtime:** The ISO C standard defines a **freestanding** execution environment that can run *"without an operating system"* with a near-zero required library (cppreference conformance/freestanding; ISO C23 draft N3220 — **DOCS/PRIMARY**). C++ adds exception/RTTI machinery (a larger runtime surface, per the Itanium EH ABI). Rust and Zig are both no-GC and can go low, but see L4.
- **L3 performance:** C, C++, Rust, and Zig share the top no-GC tier; on the Computer Language Benchmarks Game, C/C++ usually edge ahead and Rust is typically within single-digit percent, winning some individual benchmarks (Benchmarks Game — **BENCHMARK**). This criterion does **not** separate the candidates.
- **L4 stability:** **Zig is pre-1.0** (0.16.x in 2026, with an explicit "Roadmap to 1.0") — disqualifying for a multi-year foundational anchor, despite genuinely attractive properties (*"no hidden control flow, no hidden memory allocations,"* `comptime` instead of macros, a bundled C compiler and first-class `@cImport` C interop — Zig Overview, **PRIMARY**). C is the stability extreme: a decades-stable ABI by target convention.
- **L5 control/portability:** all four give direct memory control; C and Zig are the most portable-by-construction to exotic targets; Rust and C++ are close behind.

### Low-level verdict

**C.** It is the only candidate that satisfies the decisive porting-target criterion (L1) *and* the minimal-runtime criterion (L2), and it is maximally stable (L4). Its well-known weaknesses — memory-unsafety and *no native object-capability model* — are acceptable **because C is the low-level anchor, not the security anchor**: its POLA is reconstructed from OS mechanisms (§6). 

**Rust is the right #3 / bridge language**, and the right choice for *new* native components that need memory safety and don't have to *be* the ABI substrate — but as an *anchor* it fails L1 (unstable native ABI) and, as §4 shows, does not enforce ocap by construction either, so it cannot replace *either* endpoint. **C++** offers no advantage over C for the anchor role and carries ABI fragility and a heavier runtime. **Zig** is a language to watch; revisit after it reaches 1.0.

---

## 4. Secure / POLA aspect — Endo.js vs Rust(cap-std) vs Pony vs WASI vs the E lineage

### The decisive criterion (S1): who starts with *nothing*?

- **Endo.js / SES (Hardened JavaScript).** `lockdown()` *"turns a JavaScript system into a hardened system, with enforced OCap (object-capability) security"*; `harden()` transitively freezes a capability; and — decisively — *"By default, Compartments receive no ambient authority. They are created without host-provided APIs (for example no `fetch`)"* and are *"selectively endowed"* only with what they are explicitly given (Endo SES guide — **DOCS**; verbatim POLA statement). Endo extends this across processes via eventual-send and capability-transport (OCapN), and is production-used by Agoric and MetaMask (endojs/endo — **DOCS**). It is on the **TC39 standards track** (`proposal-compartments`, Stage 1 — **PRIMARY**) and authored by Mark Miller, the ocap lineage's principal.
- **WASI/WASM.** *"A Wasm module or component starts with no ambient authority and can only do what the host explicitly grants"*; handles are *"unforgeable"* and filesystem access exists only via **preopened** directories handed in at instantiation (wasi.dev; WASI DesignPrinciples/Capabilities — **PRIMARY/DOCS**). This is genuine S1 — but WASI is a *runtime/confinement layer*, not a language you author the model's logic in.
- **Pony.** Self-describes as *"capabilities-secure"*: object capabilities are *"unforgeable token[s]"* (no pointer arithmetic, type- and memory-safe), and separately, reference capabilities (`iso, trn, ref, val, box, tag`) make programs *"data-race-free ... at compile time"* (Pony tutorial; "Deny Capabilities for Safe, Fast Actors," AGERE! 2015 — **DOCS/PRIMARY**). The most rigorous ocap-*and*-actor design of the set, and its actor model is a natural fit for ABM agents — but a small ecosystem with no LLM/Goose tooling (see S5).
- **Rust + cap-std.** `cap-std` is a *"capability-based version of the Rust standard library,"* but its own README is explicit that **memory safety ≠ capability security**: it *"is not a sandbox for untrusted Rust code,"* and a plain Rust program *"typically ha[s] the ambient authority to request any file ... simply by providing its name"* (`File::open("/anything/you/want.txt")`) (cap-std README; sunfishcode intro — **DOCS/BLOG**). Ocap in Rust is therefore *opt-in and unenforced by the language* — it **fails S1**.
- **E / Joe-E / Caja (the lineage).** Miller's **E** is the language of the 2006 *Robust Composition* thesis (ocap, POLA, revocation via the caretaker pattern — **PRIMARY**); **Joe-E** is a capability-safe subset of Java (NDSS 2010 — **PRIMARY**); **Caja** (Google) was the ocap JavaScript sandbox whose **SES** definition is the direct ancestor of today's Agoric/endojs SES (googlearchive/caja — **DOCS**). Choosing Endo.js *is* choosing this lineage in a maintained, production form.

### The other criteria

- **S2 attenuation / S3 confused-deputy safety:** Endo.js models this directly — expose the model to agents as **narrow hardened facets (attenuated forwarders)**, never the model object itself, so *calling* the model cannot leak its write authority. This is exactly baseAgent's stated requirement ("agents call the model without inheriting its write access"), and it is the caretaker/facet pattern from the Miller lineage. Pony and WASI can express attenuation; Rust-cap-std can too but only for opted-in code.
- **S4 confinement of *untrusted* code:** WASI is strongest here (purpose-built to run untrusted components); Endo.js confines untrusted *JavaScript* well (its Caja/SES heritage is exactly "confine untrusted but cooperative code"); Pony confines by type system, not against a malicious host; Rust does not confine untrusted Rust at all.
- **S5 maturity/tooling/lineage:** Endo.js wins on the combination — mainstream host language (JS), real production users, standards-track, and it *is* the ocap canon's living implementation. Pony is the purest design but niche. WASI is mature as a sandbox but is not where you write the model.

### Secure/POLA verdict

**Endo.js (SES / Hardened JavaScript).** It is the only candidate that is simultaneously (a) *ocap-by-construction with no ambient authority by default* (S1), (b) built for exactly the attenuated-facet / confused-deputy-safe pattern baseAgent needs (S2–S3), (c) mature, production-proven, and standards-track (S5), and (d) the maintained continuation of the very research lineage the security literature review rests on. 

**Keep two candidates in reserve, for distinct roles:** **WASI/WASM** as the *confinement substrate* for running an adversarial agent's code (§6), and **Pony** as the *purest ocap + actor-model research alternative* worth a spike, especially since its actor model maps cleanly onto ABM agents. **Rust+cap-std** is useful discipline for the Rust port but is not an ocap anchor.

---

## 5. Could one language serve both? (The two-anchor argument)

The obvious "single compromise anchor" is **Rust**: top-tier performance, memory safety without GC, and `cap-std` for capability discipline. The research shows why it does **not** replace either endpoint:

1. **As the low-level anchor it fails L1:** *"The Rust ABI offers no stability guarantees,"* so it is a worse canonical porting target than C — the ports would still have to meet each other at the C ABI anyway.
2. **As the POLA anchor it fails S1:** ambient authority is the default; `cap-std` is opt-in and, by its own statement, *"not a sandbox for untrusted Rust code."*

So Rust is a strong *generalist* but a weak *anchor for either extreme* — it sits in the middle of the design space, which is exactly why it is the ideal **interpolating port**, not an endpoint. The **two-anchor design is superior because it pins the two endpoints**: **managed-ocap (Endo.js) ⟷ bare-metal (C)**. Every other target baseAgent named — Rust, C++, Python, Julia — then interpolates between them, and they all *bind through the C ABI*. Add **WASM/WASI as an orthogonal confinement layer** that both anchors can hand untrusted agent code to.

Recommended anchor topology:

```
        managed-ocap (POLA by construction)            bare-metal (canonical ABI)
                 Endo.js / SES  ◄───────────────────────────►  C
                      │            interpolating ports:          │
                      │        Rust · C++ · Python · Julia       │
                      └──────────────►  WASM / WASI  ◄───────────┘
                         (orthogonal confinement substrate for
                          running an adversarial agent's code)
```

---

## 6. How the C anchor reconstructs POLA without native ocap

C has no object-capabilities, so least authority is imposed **"outside-in"** by the kernel/runtime on an otherwise-ambient process. The mechanisms, and their mapping to the confined-write model baseAgent wants (and to agentteams' shipped P1/P2/P3):

- **FreeBSD Capsicum** — `cap_enter()` drops access to global namespaces so a process *"can only use file descriptors it already holds,"* and `cap_rights_limit()` attenuates an individual fd (e.g., read-only, no `fchmod`). *The file descriptor is the capability.* ("Capsicum: Practical Capabilities for UNIX," USENIX Security 2010; `capsicum(4)` — **PRIMARY**).
- **Linux Landlock (+ seccomp-BPF)** — Landlock lets an *unprivileged* process *"securely restrict [itself]"*, scoping filesystem access to `path_beneath` rules (a directory fd + an access bitmask), inherited by children; seccomp-BPF cuts the *syscall* surface. Landlock's own docs list what it **cannot** restrict (`chmod`, `stat`, etc.) — i.e., it is filesystem/network scoping, **not** a general ocap model (kernel.org Landlock & seccomp docs — **PRIMARY**).
- **fd-passing via `SCM_RIGHTS`** — a UNIX-domain-socket control message that passes *"a reference to an open file description"* (not the integer), semantically like `dup()` into another process. This is an **unforgeable, delegable handle** — the delegation channel by which a confined process is *handed* the few capabilities it legitimately needs without regaining ambient authority (`unix(7)` — **PRIMARY**).
- **WASI preopens** — the same idea at the Wasm boundary: no ambient authority, a directory handed in as a preopened fd capability.

**Mapping to agentteams' shipped model** (which baseAgent should reuse rather than reinvent):
- **P1 write-confinement** ≈ Capsicum/Landlock scoping writes to a *directory capability* — this is the "local, scoped write privilege" you described (the model writes only to its own domain).
- **P2 signed capability grants** ≈ cross-process delegation of an *attenuated* capability — conceptually fd-passing/macaroon-style attenuation, HMAC-signed and expiring. (The agentteams research already notes its P2 grant is *"a macaroon without a macaroon's guarantees"* — attenuation/revocation are the open edges.)
- **P3 read-exclusion** ≈ Capsicum/Landlock denying reads of excluded domains.

### The Goose confinement finding (why this anchor is mandatory, not optional)

- Goose's **permission modes** (`auto` / `approve` / `smart` / `chat`) are **in-process approval gates**: they decide *whether a tool runs*, not what the tool process may touch on the OS (Goose permissions docs — **DOCS/PRIMARY**).
- By default Goose runs with **full user privileges**, and its `SECURITY.md` explicitly warns it *"may follow commands found embedded in content"* (prompt-injection) and recommends running it inside *"a dedicated virtual machine or container"* — i.e., confinement is **the operator's responsibility, supplied externally** (Goose SECURITY.md — **PRIMARY**).
- Goose Desktop ships an **optional** Apple-Seatbelt sandbox (kernel-enforced file-access control + a local egress proxy) but it is **off by default and macOS-only** (`sandbox-exec`); there is **no** built-in Linux/Windows OS sandbox, no seccomp/Landlock/Capsicum integration, and no per-extension isolation (Goose sandbox docs — **DOCS**; corroborated by an independent analysis — **BLOG**).

**Consequence for baseAgent:** an LLM+Goose agent cannot be trusted to confine itself. Each such agent must run inside a baseAgent-imposed capability boundary — container + seccomp/Landlock (Linux) or Capsicum/Seatbelt (BSD/macOS) + network-egress filtering + a non-privileged user, with any legitimately-needed authority handed in as a scoped fd/preopen. This is exactly the C/OS-mechanism anchor's remit, and the in-process analogue of what Endo.js Compartments give for free.

---

## 7. Risks, open questions, and what would change the recommendation

- **Endo.js performance ceiling for large ABMs.** Hardened-JS confinement has overhead; if the model must simulate millions of agents at speed, the *managed-ocap reference* stays Endo.js but the *production hot loop* may need the C/Rust side. Open question: where is the Endo.js↔native boundary drawn? (Does not change the anchor choice; it's a partitioning question.)
- **Pony spike.** Because Pony is *both* ocap-secure *and* actor-model (a near-perfect ABM fit), a small evaluation could either confirm Endo.js or surface Pony as a compelling alternative for the agent-runtime layer. Recommended as a low-cost research probe, not a dependency.
- **Attenuation/revocation gap in P2.** agentteams' own audits flag that its signed grants lack macaroon-style attenuation and third-party caveats; baseAgent's capability model should close this (caretaker-pattern revocation from the Miller lineage; macaroon caveats). 
- **Verification debt in this report.** Several primary sources were bot-blocked from automated fetch (Miller's JHU thesis page, erights.org, the Deny-Capabilities and Joe-E PDFs, some Goose docs). URLs are valid and content was corroborated via multiple search excerpts, but **before any of these is quoted in a published deliverable, the underlying source must be opened and confirmed** (researchteam fail-closed rule).
- **What would flip the low-level anchor:** if baseAgent dropped the multi-language-port goal and targeted a single memory-safe systems language, **Rust** would become the low-level choice. As long as "ports to C, Rust, C++, Python, Julia, Endo.js" is the goal, C is correct.
- **What would flip the POLA anchor:** if the model had to be authored in a memory-safe *native* language with enforced ocap and no JS runtime, **Pony** is the only candidate that is ocap-by-construction; Endo.js remains preferred while the ecosystem/tooling advantage holds.

---

## 8. References

Verification legend: **PRIMARY** = paper/thesis/spec/standard; **DOCS** = official project docs; **BLOG** = expert blog/opinion; **BENCHMARK** = benchmark data. "⚠ fetch-blocked" = URL valid and content corroborated via search, but the page was not read verbatim by the automated fetcher — confirm before direct quotation.

**Low-level / ABI**
1. Rust Reference — External Blocks (default `extern "C"`; *"the Rust ABI offers no stability guarantees"*). https://doc.rust-lang.org/reference/items/external-blocks.html — PRIMARY
2. Rust Reference — Type layout (default layout not guaranteed). https://doc.rust-lang.org/reference/type-layout.html — PRIMARY
3. The Rustonomicon — FFI (`#[repr(C)]`, `extern "C"`, `#[no_mangle]`). https://doc.rust-lang.org/nomicon/ffi.html — PRIMARY
4. Rust — homepage (*"no runtime or garbage collector"*). https://www.rust-lang.org/ — PRIMARY
5. Itanium C++ ABI. https://itanium-cxx-abi.github.io/cxx-abi/abi.html — PRIMARY
6. GCC libstdc++ ABI policy (forward-compat only; *"mixing C++ ABIs is not recommended"*). https://gcc.gnu.org/onlinedocs/libstdc++/manual/abi.html — PRIMARY
7. cppreference — language linkage; freestanding; C conformance. https://en.cppreference.com/w/cpp/language/language_linkage · https://en.cppreference.com/w/cpp/freestanding · https://en.cppreference.com/w/c/language/conformance — DOCS (⚠ fetch-blocked; HTTP 403)
8. ISO C23 working draft N3220. https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3220.pdf — PRIMARY
9. isocpp — zero-overhead principle. https://isocpp.org/wiki/faq/big-picture — DOCS
10. Zig — Language Overview (*"no hidden control flow ..."*; `comptime`; `@cImport`). https://ziglang.org/learn/overview/ — PRIMARY
11. Zig 0.16.0 release notes (pre-1.0). https://ziglang.org/download/0.16.0/release-notes.html — DOCS
12. Python `ctypes`. https://docs.python.org/3/library/ctypes.html — DOCS
13. Julia — Calling C and Fortran Code (`ccall`). https://docs.julialang.org/en/v1/manual/calling-c-and-fortran-code/ — DOCS
14. WebAssembly Component Model — Canonical ABI. https://component-model.bytecodealliance.org/advanced/canonical-abi.html — PRIMARY/DOCS
15. Computer Language Benchmarks Game. https://benchmarksgame-team.pages.debian.net/benchmarksgame/ — BENCHMARK

**Secure / POLA / object-capability**
16. Endo — SES guide (`lockdown`/`harden`/`Compartment`; *"Compartments receive no ambient authority"*). https://github.com/endojs/endo/blob/master/packages/ses/docs/guide.md — DOCS
17. endojs/endo — repo overview (distributed ocap; OCapN; Agoric/MetaMask). https://github.com/endojs/endo — DOCS
18. `ses` on npm ("Secure ECMAScript"). https://www.npmjs.com/package/ses — DOCS
19. TC39 — `proposal-compartments` (Stage 1). https://github.com/tc39/proposal-compartments/blob/master/4-compartment.md — PRIMARY
20. Mark S. Miller, "Robust Composition: Towards a Unified Approach to Access Control and Concurrency Control," PhD thesis, Johns Hopkins Univ., 2006. http://erights.org/talks/thesis/markm-thesis.pdf · https://jscholarship.library.jhu.edu/handle/1774.2/873 — PRIMARY (⚠ fetch-blocked; corroborated)
21. Clebsch et al., "Deny Capabilities for Safe, Fast Actors," AGERE! 2015. https://www.ponylang.io/media/papers/fast-cheap.pdf · https://2015.splashcon.org/details/agere2015/2/Deny-Capabilities-for-Safe-Fast-Actors — PRIMARY (⚠ PDF not text-extracted)
22. Pony tutorial — object capabilities & reference capabilities. https://tutorial.ponylang.io/object-capabilities/object-capabilities.html · https://tutorial.ponylang.io/reference-capabilities/reference-capabilities.html — DOCS
23. Pony — homepage (*"capabilities-secure"*) & papers. https://www.ponylang.io/ · https://www.ponylang.io/learn/papers/ — DOCS
24. WASI — DesignPrinciples & Capabilities (no ambient authority; unforgeable handles). https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md · https://github.com/WebAssembly/WASI/blob/main/docs/Capabilities.md — PRIMARY/DOCS
25. wasi.dev — intro & security. https://wasi.dev/ · https://wasi.dev/security — DOCS
26. cap-std — README (*"Capability-based version of the Rust standard library"*; *"not a sandbox for untrusted Rust code"*). https://github.com/bytecodealliance/cap-std/blob/main/README.md — DOCS
27. sunfishcode, "Introducing cap-std." https://blog.sunfishcode.online/introducing-cap-std/ — BLOG
28. Mettler, Wagner, Close, "Joe-E: A Security-Oriented Subset of Java," NDSS 2010. https://www.ndss-symposium.org/ndss2010/joe-e-security-oriented-subset-java/ — PRIMARY (⚠ PDF not text-extracted)
29. Caja (Google archive) & its SES definition. https://github.com/googlearchive/caja · https://github.com/googlearchive/caja/wiki/SES — DOCS
30. erights.org — E language / Miller. http://www.erights.org/ — DOCS (⚠ fetch-blocked; socket error)

**OS capability mechanisms & Goose confinement**
31. Watson et al., "Capsicum: Practical Capabilities for UNIX," USENIX Security 2010. https://www.usenix.org/conference/usenixsecurity10/capsicum-practical-capabilities-unix — PRIMARY (⚠ PDF fetch 403)
32. FreeBSD `capsicum(4)`; Cambridge Capsicum project. https://man.freebsd.org/cgi/man.cgi?capsicum(4) · https://www.cl.cam.ac.uk/research/security/capsicum/ — PRIMARY
33. Linux — Landlock; seccomp-BPF. https://docs.kernel.org/userspace-api/landlock.html · https://docs.kernel.org/userspace-api/seccomp_filter.html — PRIMARY
34. `unix(7)` — `SCM_RIGHTS` fd-passing. https://www.man7.org/linux/man-pages/man7/unix.7.html — PRIMARY
35. Wasmtime — WASI tutorial & security (preopens; untrusted code). https://github.com/bytecodealliance/wasmtime/blob/main/docs/WASI-tutorial.md · https://docs.wasmtime.dev/security.html — DOCS
36. Goose — repo; SECURITY.md; permission modes; macOS sandbox. https://github.com/block/goose · https://github.com/block/goose/blob/main/SECURITY.md · https://docs.goose.dev/docs/guides/managing-tools/goose-permissions · https://block.github.io/goose/docs/guides/sandbox/ — PRIMARY/DOCS (⚠ some pages fetch-blocked; corroborated)
37. Agent Safehouse — Goose sandbox analysis. https://agent-safehouse.dev/docs/agent-investigations/goose — BLOG

**Internal (baseAgent / agentteams)**
38. agentteams agent-privilege research — literature review & analysis (P1/P2/P3; *"a macaroon without a macaroon's guarantees"*). `/Users/jamescaton/githubrepositories/agentteams/agentteams-research/agent-privilege/Projects/GoverningAgentPrivilege/01-literature-review.md` · `02-analysis.md` — INTERNAL
39. agentteams — workspace privilege scoping (shipped P1/P2/P3). `/Users/jamescaton/githubrepositories/agentteams/references/plans/workspace-privilege-scoping.report.md` · `/Users/jamescaton/githubrepositories/agentteams/docs_src/api-reference/workspace-privilege-scoping.md` — INTERNAL
