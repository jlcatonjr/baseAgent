# 10 — The Three-Way Handle Equivalence: WIT `resource` ≟ SES hardened facet ≟ OS file descriptor

**A rigorous treatment of the correspondence doc 04 §6.1.5 flagged as "owed": how the three
unforgeable-handle models map onto each other, and — the central contribution — *where the mapping
leaks*. Analysis/design only; no code, build, or reference-implementation (guardrail HARD STOP).**

- **Project:** baseAgent — Capability Architecture / `10-handle-equivalence.md`
- **Discharges:** the owed treatment of open question `04` §6.1.5 (three-way handle equivalence);
  the `04` §4 sketch is here made rigorous.
- **Builds on:** `04` §2.3 (WIT `resource`), §4 (the two-pseudo-template table); `05` §F5
  (Capability-Manager enforcement SITE); `08` §5 (Route-W vs Route-C unforgeability); `03` §4.A
  (SES attenuated facet), §4.C (OS fd / `SCM_RIGHTS` / Capsicum).
- **Date:** 2026-08-27
- **Status:** DESIGN / ANALYSIS — not an implementation. Claims carry verification flags; bib keys
  live in `references/bibliography.bib` (this doc adds none).

---

> ## ⚠ SCOPE & GUARDRAIL BANNER
> This is a **conceptual analysis** of three existing mechanisms. It authors no handle system, no
> WIT world, no reference implementation. Nothing is run, built, compiled, or installed. It edits
> **no `.bib`** and touches no `.claude/**`. Every load-bearing property is either cited to an
> existing grounded bib entry or flagged as this document's own analysis. The word "equivalence"
> is examined, not asserted: the finding is that the three are **analogous at one joint and
> divergent at five others**, and naming the divergences is the deliverable.

---

## 1. Why the equivalence is invoked — and why it is dangerous

Across `03`–`08` the same phrase recurs: a capability is "a handle, not the object" — a WIT
`resource` (`04` §2.3), an Endo/SES attenuated facet (`03` §4.A), a WASI preopen / OS file
descriptor (`03` §4.C). The three are repeatedly set side by side: `04` §4's pseudo-template table
maps "WASI preopen fd ≈ Capsicum fd capability" and "a capability is a handle/facet, not the
object" across all three; `03` §10's P1/P2 mapping aligns "facet in A / handed-in fd/preopen in C";
`08` §5 rests its whole feature matrix on handles being unforgeable.

The convenience of the equivalence is also its hazard. "WIT `resource` ≟ SES facet ≟ OS fd" is
used — implicitly — to argue that adopting WIT resources buys baseAgent SES-grade object-capability
discipline for free, across every language. **It does not.** The three share exactly one structural
idea (§2) and diverge on unforgeability's *kind*, on scope, on delegation semantics, and — most
consequentially for baseAgent — on attenuation and revocation, the "third axis" (`04` §3.5) that is
the entire reason the framework exists. This document makes the shared idea precise, then isolates
each leak so that no later doc can silently borrow a guarantee one of the three mechanisms does not
actually provide.

## 2. The one thing they genuinely share: *index into a table owned by a trusted manager*

All three handles are the same shape, and it is worth stating exactly:

> A **handle** is an opaque token held by a *less-trusted* party that is meaningless on its own; it
> denotes authority only because a *more-trusted manager* holds a table mapping that token to a real
> object, and validates the token against the table on every use. The holder cannot fabricate a
> valid token because it does not own the table.

Instantiated:

| | The token the holder sees | The manager that owns the table | The real object behind it |
|---|---|---|---|
| **WIT `resource`** | opaque handle (an engine-managed index), passed `own`/`borrow` | the **wasm engine** + Canonical ABI (`WasmComponentModelWIT`, `WasmCanonicalABI`) | an entity outside the component (`WasmComponentModelWIT`: "a handle to some entity that exists outside of the component") |
| **SES hardened facet** | an ordinary JS **object reference** | the **JS realm** under `lockdown()` (frozen intrinsics remove the reflective paths to unheld references) (`EndoSESGuide`, `Ses`) | the object/forwarder the reference points at (a `harden()`-frozen facet) |
| **OS file descriptor** | a small integer | the **OS kernel**'s per-process fd table (`UnixScmRights`; Capsicum `Watson2010Capsicum`) | the open file description (file, socket, dir) |

This is Miller's "connectivity begets connectivity" (`Miller2006`): you obtain a capability only by
being handed one, because the manager is the only party that can mint or translate tokens. On this
one axis the equivalence is real and load-bearing. **Everything below is where it stops being real.**

## 3. The three mechanisms, dimension by dimension

### 3.1 WIT `resource` handle
- **Unforgeable because:** the handle is an index into a table the **wasm engine** maintains
  *outside the guest's linear memory*; the Canonical ABI validates it on lift/lower
  (`WasmComponentModelWIT`, `WasmCanonicalABI`, both VERIFIED). The guest holds an opaque token it
  "cannot fabricate, forge, or dereference" (`04` §2.3). **Route-conditional:** this holds on
  **Route W** (native wasm component). On **Route C** (native + C-ABI FFI) the handle degrades to a
  raw integer/pointer in a flat address space and is **forgeable** (`08` §5; `08` §7).
- **Scope:** the **component instance**. Handle tables are per-instance; instances are
  shared-nothing with separate linear memories (`WasmComponentModelWhy`, VERIFIED). A handle passed
  to a sibling instance is **re-mapped** to a different index there.
- **Passing / delegation:** `own` (transfer ownership; dropping an owned resource **destroys** it)
  or `borrow` (temporary loan for one call, no destroy rights) (`WasmComponentModelWIT`, VERIFIED).
  Delegation = pass the handle in a component call.
- **Attenuation:** **none in the language.** `own`/`borrow` is a lifetime/aliasing discipline, not
  a weaker-authority facet. WIT has no subtyping (`04` §2.5.1, §3.5).
- **Revocation:** **none in the language.** Exists only if a **Capability-Manager exporter**
  reimplements the resource's methods and refuses future calls — **call-time denial**, cannot
  reclaim a `borrow` in flight (`05` §F5; `03` §4.B.1).

### 3.2 SES hardened facet
- **Unforgeable because:** references are not integers; you can hold one only by having been passed
  it. `lockdown()` freezes the shared intrinsics, removing the reflective/ambient escape hatches
  that could manufacture a reference to an unheld object; `harden()` transitively freezes the facet
  so it cannot be tampered (`03` §4.A; `EndoSESGuide`, `Ses`). Unforgeability is a **language-level
  integrity** property, **contingent on `lockdown()` completeness** and on the engine providing "no
  unspecified embedding host behavior" (`Ses`, VERIFIED). On StarlingMonkey, whether `lockdown()`
  tames the added host builtins is **PARTIAL/UNVERIFIED** (`05` §F2).
- **Scope:** **one JS realm / object graph**, inside **one heap, inside one process**. SES
  Compartments *share one realm/heap* (`04` §4 table). A facet reference has **no wire
  representation** — it does not cross to a sibling wasm component or another process at all
  (`08` §4.6: SES membranes "don't cross to sibling components").
- **Passing / delegation:** pass the object reference by call/return within the graph; a **membrane**
  wraps every reference crossing a boundary and can attenuate on crossing (`Miller2006` Fig 9.3).
- **Attenuation:** **first-class.** Expose a narrower **forwarder** (a facet implementing only some
  operations) — the caretaker/attenuated-forwarder pattern (`Miller2006` §9.3, §2.2; `03` §4.A).
- **Revocation:** **first-class and clean.** Drop or trap the forwarder and the holder's reach is
  severed without touching the object; membranes "all revoke together" (`Miller2006` §9.3, Fig 9.3;
  `03` §4.A). This is the **strongest** revocation of the three.

### 3.3 OS file descriptor (`SCM_RIGHTS` / Capsicum)
- **Unforgeable because:** the integer indexes the **kernel's** per-process fd table, in kernel
  address space; the kernel validates it on every syscall (`UnixScmRights`; `Watson2010Capsicum`,
  both PRIMARY). **But** a process retaining an ambient global namespace can **`open()`/`socket()`
  fresh fds to anything it can name** — the fd is unforgeable, yet *authority is freely re-acquired*.
  Unforgeability delivers POLA **only after ambient namespace is dropped**: Capsicum `cap_enter()`
  removes global-namespace access so the only fds are those held or derived (`Watson2010Capsicum`);
  WASI's "no open-any-path-by-name" is the same closure (`WASIDesignPrinciples`; `03` §4.C).
- **Scope:** the **process**. The fd table is per-process; fd 3 in process A ≠ fd 3 in process B.
- **Passing / delegation:** `SCM_RIGHTS` over a unix-domain socket installs a **new** fd in the
  receiver's table pointing at the **same open file description** — "like `dup`" (`UnixScmRights`,
  PRIMARY); also `fork`/`exec` inheritance.
- **Attenuation:** **yes**, via Capsicum `cap_rights_limit()` (restrict an fd's rights — read-only,
  no-seek, …) (`Watson2010Capsicum`); WASI preopen is the analogue.
- **Revocation:** **weak.** There is no general "revoke this fd from that process once passed"
  primitive; you close the underlying object or kill the holder. Materially weaker than the SES
  caretaker and even than the Capability-Manager's call-time denial.

## 4. Comparison table

`native` = the mechanism provides it directly · `boundary/exporter` = only via a wrapping
Capability-Manager · `—` = not provided.

| Dimension | WIT `resource` | SES hardened facet | OS file descriptor |
|---|---|---|---|
| **Token the holder sees** | opaque engine-managed index | JS object reference | small integer |
| **Trusted manager (TCB tier)** | wasm engine + Canonical ABI | JS realm under `lockdown()` | OS kernel |
| **Where the table lives vs. the confined code** | host-side, **outside** guest linear memory | **same heap** as confined code (protected by *freeze*, not isolation) | **kernel** address space (hardware-isolated) |
| **Unforgeability basis** | runtime/ABI construction | language integrity + `lockdown()` completeness | kernel table + **ambient-namespace closure** |
| **Unforgeability is conditional on** | **Route W** (forgeable on Route C) | `lockdown()` taming all host builtins (PARTIAL on StarlingMonkey) | `cap_enter()` / no open-by-name |
| **Scope** | component **instance** | JS **realm / object graph** | **process** |
| **Crosses to a sibling by** | ABI re-map (new index) | **does not cross** (no wire form) | `SCM_RIGHTS` re-map (new fd) |
| **Delegation primitive** | `own` / `borrow` | pass reference / membrane-wrap | `SCM_RIGHTS`, `fork`/`exec` |
| **Sharing semantics on delegation** | `own` transfers (no share); `borrow` loans | share, or wrap in a caretaker | **shares one open file description** (aliased offset) |
| **Attenuation** | — (exporter only) | **native** (forwarder) | **native** (`cap_rights_limit`) |
| **Revocation** | — (exporter: call-time denial) | **native, clean** (drop forwarder) | **weak** (close object / kill holder) |
| **Ambient re-acquisition closed by** | import-only `world` surface | Compartment "no ambient authority by default" | `cap_enter()` / WASI preopen |
| **Grounding** | `WasmComponentModelWIT`, `WasmCanonicalABI`, `WasmComponentModelWhy` (VERIFIED); `08` §5 | `EndoSESGuide`, `Ses`, `Miller2006`; `03` §4.A | `UnixScmRights`, `Watson2010Capsicum`, `WASIDesignPrinciples`; `03` §4.C |

## 5. Where the mapping leaks (the central contribution)

The equivalence holds at §2's joint and leaks at six others. Each leak is a place where borrowing
the analogy would import a guarantee the target mechanism does not have.

### Leak 1 — Unforgeability is three *different kinds* of guarantee, not one
The trio spans a **spectrum of decreasing structural strength**:

- **OS fd** — the table is in **kernel space**, hardware-isolated from the holder. Strongest.
- **WIT `resource`** — the table is **host/engine-side, outside the guest's linear memory**. A
  memory-unsafe guest corrupting its *own* linear memory therefore **cannot forge a handle** (the
  boundary holds even though internal integrity does not — `04` §2.5.4). Strong, but only on
  **Route W**; on **Route C** the handle is a raw integer in a flat address space and is
  **forgeable** (`08` §5, §7).
- **SES facet** — the "table" is the **object graph living in the same heap as the confined code**,
  protected only by *freezing*, not by address-space separation. A single memory-safety break in the
  JS engine, or an incomplete `lockdown()` (StarlingMonkey host builtins — `05` §F2), collapses it.
  Softest.

**The leak:** treating the three as one "unforgeable handle" hides that their unforgeability rests
on three different and differently-sized trust bases (kernel / engine / language-freeze) and, for
WIT, on *which route the port took*. "WIT resource is unforgeable" is true only with the silent
qualifier "on Route W"; `08` §5 already carries this, and this doc makes it a first-class property
of the equivalence itself.

### Leak 2 — The three scopes are **nested, not equal** — so there is no direct handle-to-handle map
A SES facet lives inside one JS heap ⊂ one wasm component instance ⊂ one OS process:

```
  OS process           ── fd table (kernel)
   └ wasm instance      ── resource handle table (engine)
      └ JS realm/heap    ── facet object graph (lockdown)
```

The scopes do not coincide; they **stack**. Consequently a SES facet **cannot *be*** a WIT resource
to a C sibling, and a WIT resource **cannot *be*** an fd to the host process — each is meaningless
one tier out. The only way "across" is **re-minting at each boundary**: the JS component must
*export a WIT resource* whose method internally consults the facet (`08` §4.6); the host must
*hand in an fd/preopen* that the engine re-presents as a WASI handle. **The leak:** the equivalence
is not a correspondence between three interchangeable handles but a **translation stack**, and every
mapping fault, amplification, or mis-wire happens **at the re-minting step** — exactly the
complete-mediation obligation `05` §F5 and `03` §4.B.1 flag ("looks confined, enforces nothing").

### Leak 3 — "Pass a handle, not the object" hides three different **sharing** models
- `own` **transfers** (donor loses it; drop destroys); `borrow` **loans** for one call.
- `SCM_RIGHTS` **duplicates into a shared open file description** — both processes now alias one
  object, **including a shared seek offset** (`UnixScmRights`: "like `dup`"). Delegation is not a
  clean copy.
- SES passes a reference (shared) *unless* wrapped in a caretaker/membrane, which the delegator
  chooses.

**The leak:** the slogan "pass the handle, not the object" reads as one uniform act, but the three
differ on whether the delegator *keeps* authority, whether the two ends *alias mutable state*, and
whether the object is *destroyed* on drop. A design that delegates "a handle" without specifying
which of these it means is under-specified.

### Leak 4 — Attenuation/revocation is the axis on which they are **least** equivalent (load-bearing)
This is the leak that matters most for baseAgent, and it is `04` §3.5's "third axis" seen through
the handle lens:

| | Attenuation | Revocation |
|---|---|---|
| **SES facet** | native (narrower forwarder) | **native, clean** (drop forwarder severs reach) |
| **OS fd** | native (`cap_rights_limit`) | **weak** (no post-pass revoke; close object / kill holder) |
| **WIT `resource`** | **none in-language** (only via exporter reimplementing methods) | **none in-language** (exporter call-time denial; cannot reclaim a `borrow` in flight) |

**The leak:** invoking "WIT `resource` ≟ SES facet" smuggles in an attenuation/revocation capability
that WIT **does not have**. SES has it natively; WIT has *neither* without a Capability-Manager
exporter, and even there revocation is only **call-time denial** (`05` §F5), strictly weaker than the
SES caretaker. The fd sits in between (attenuable, barely revocable). So the very property baseAgent
exists to enforce is the one the equivalence most misrepresents. The correct reading, consistent
with `05`/`08`: **WIT gives you the unforgeable *handle* (S2) and confused-deputy-safe *passing*
(S3); it gives you the *third axis* only by relocating it to the exporter site, not by equivalence
to SES.**

### Leak 5 — Different trust bases (TCBs) fail independently (a facet of Leak 1, not an independent leak)
Each tier's unforgeability trusts a different component: the **kernel** (fd), the **wasm engine +
Canonical ABI implementation** (resource), `lockdown()`'s completeness **+ the JS engine's
spec-conformance** (facet). These are not interchangeable assumptions and do not co-fail. A bug in
one collapses only that tier — but because the scopes are nested (Leak 2), collapsing an *outer*
tier (kernel, then engine) subsumes the inner ones, while collapsing the innermost (SES) leaves the
wasm and OS boundaries standing. **The leak:** "unforgeable handle" flattens a three-tier defense
whose tiers have very different blast radii; the SES tier is both the softest (Leak 1) and the
innermost, so it is defense-in-depth, never the sole boundary (`03` §4.A: "the *first*, not the
*only*, boundary"; `05` §2.2).

### Leak 6 — Unforgeability confers POLA only after **ambient re-acquisition** is closed — differently in each
An unforgeable handle is worthless for least-authority if the holder can mint fresh authority
out-of-band. Each mechanism closes this, but by a **different and separately-verifiable**
mechanism: WIT/wasm by the **import-only `world`** (an un-imported capability is unreachable —
`04` §2.1); SES by the **Compartment's "no ambient authority by default"** (`EndoSESGuide`); the OS
fd **only** once `cap_enter()` / a Seatbelt-or-Landlock deny-by-default removes the global namespace
(`Watson2010Capsicum`; `03` §4.C — and note the network-egress default-deny that `03` §4.C.1 flags
as the common omission). **The leak:** the equivalence quietly assumes ambient closure, but an OS fd
in an *un-sandboxed* process, or a wasm host below the boundary (`05` §3 residual: "host authority
below the boundary"), still carries ambient authority the handle model says nothing about. The
handle is unforgeable; the *surroundings* are where authority re-enters.

## 6. Net reading — what the equivalence licenses, and what it does not

**Licensed (safe to rely on):** all three are "index into a table owned by a trusted manager"
(§2); all three realize **S2 (unforgeable capability)** and **S3 (pass a handle, not the object /
confused-deputy safety)** *within their own tier and once ambient authority is closed*; the WASI
preopen ≈ Capsicum fd correspondence (`03` §4.C; `04` §4) and the "facet in A / handed-in fd in C"
delegation mapping (`03` §10 P2) are sound **at the delegation-of-least-authority level**.

**Not licensed (must not be borrowed):**
1. That WIT resources are unforgeable unconditionally — they are **Route-W-only** (Leak 1).
2. That the three are interchangeable handles — they are a **nested translation stack** whose
   re-minting steps are the mis-wire surface (Leak 2).
3. That "delegating a handle" is one act — three sharing models (Leak 3).
4. **That WIT resources carry SES-grade attenuation/revocation — they carry none in-language; the
   third axis is relocated to the Capability-Manager exporter, not supplied by the equivalence**
   (Leak 4). This is the load-bearing correction.
5. That "unforgeable handle" is one guarantee — it spans kernel-isolation → engine-isolation →
   same-heap-freeze, three TCBs of decreasing strength (Leaks 1, 5).
6. That an unforgeable handle implies POLA — only after ambient closure, verified per mechanism
   (Leak 6).

The equivalence is therefore best stated as: **three handle systems that agree on the
*capability-passing* idea (S2/S3) and diverge on *unforgeability's kind*, *scope*, *delegation
semantics*, and — decisively — *attenuation/revocation* (the third axis). WIT is where baseAgent's
cross-language spine lives *because* of the agreement; the Capability-Manager (`05` §F5, `03`
§4.B.1) exists *because* of the divergence.**

## 7. Honest ceilings & flags
- **The Capability-Manager inference is unchanged and un-upgraded here.** This doc uses `05` §F5's
  enforcement-site finding as a *premise*; it remains a **design inference from a verified premise**,
  not a verified fact, and complete mediation is still verify-before-trust per composition.
- **StarlingMonkey `lockdown()` completeness is PARTIAL/UNVERIFIED** (`05` §F2) — Leak 1's "softest"
  ranking of the SES tier assumes the worst-case until that prototype settles.
- **Route-C forgeability** (`08` §5) is taken as given from doc 08; not independently re-derived.
- **`SCM_RIGHTS` shared-offset and Capsicum `cap_rights_limit` semantics** (Leak 3, §3.3) are from
  the man-page / paper metadata already in the bib (`UnixScmRights`, `Watson2010Capsicum`); the
  Capsicum PDF remains 403/unread-verbatim (bib note) — treat the attenuation detail as
  documentation-grounded, not read-verbatim.
- **No new sources.** This is a synthesis of already-grounded entries; it introduces **no citation
  the bib does not already carry** and edits no `.bib`.
- **Analysis vs. spec:** the six-leak taxonomy, the "translation stack," and the
  structural-strength spectrum are **this document's own analysis**, not claims in any cited spec.
- **Repo note (not part of the analysis):** the coordination file `NEXT-STEPS-CONSTRAINTS.md` named
  in the task brief is **absent** from `scratchpad/metaplan-coordination/`; evident guardrails were
  taken from the sibling status files (SOURCE-ONLY, no build/commit, no `.bib`/`.claude` edits).
  (Doc `09` was authored concurrently by a sibling agent and now exists; the earlier "absent" note
  reflected a mid-run snapshot.)

## 8. References
Existing grounded entries only (no additions): `WasmComponentModelWIT`, `WasmCanonicalABI`,
`WasmComponentModelWhy`, `WASIDesignPrinciples`, `ComponentizeJS`/`StarlingMonkey`/`Ses` (SES
engine facts), `EndoSESGuide`, `Miller2006` (caretaker/attenuation/revocation, READ-VERBATIM),
`UnixScmRights`, `Watson2010Capsicum` (⚠ PDF 403), `Landlock`. Internal: `03` §4.A/§4.C/§4.B.1/§10,
`04` §2.3/§3.5/§4/§6.1.5, `05` §F5, `08` §5/§7.

---

*End of the three-way handle-equivalence treatment. Discharges the "owed" rigorous analysis of
`04` §6.1.5: establishes the single shared structural idea, tabulates the three mechanisms across
eleven dimensions, and isolates six leak points (five structurally distinct — Leak 5 is the
trust-basis *facet* of Leak 1's unforgeability-strength spectrum, not an independent leak) — with attenuation/revocation (Leak 4) as the
load-bearing correction. Authors no handle system, no WIT, no reference implementation, and edits
no bibliography (guardrail HARD STOP).*
