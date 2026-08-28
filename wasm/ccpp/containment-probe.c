/* wasm/ccpp/containment-probe.c — the memory-unsafety CONTAINMENT demonstration (audit O2).
 *
 * WHAT IS BEING CLAIMED, PRECISELY. C/C++ give no memory safety. Compile a memory-unsafe agent to a
 * wasm component and the wasm sandbox does NOT make it safe — it CONTAINS it. This probe is a
 * deliberately hostile guest whose exported entry points each attempt something a memory-unsafe C
 * agent might do, so the node harness (../harness/conformance.mjs, Level 1) can assert what does and
 * does not happen. Read these three claims exactly — they are easy to overstate:
 *
 *   CLAIM 1 (containment != trapping).  An INTRA-linear-memory overflow does NOT trap. wasm only
 *   traps on a load/store whose effective address is BEYOND `memory.size`. A write that runs off the
 *   end of one buffer into ANOTHER object in the same linear memory is a perfectly legal wasm store;
 *   it silently corrupts guest state. So we do NOT claim "the OOB write is caught." We claim its
 *   blast radius is bounded by this module's own linear memory.  (`probe_intra_linear_overflow`.)
 *
 *   CLAIM 2 (no escape to the host).  Linear memory is a private byte array. There is NO in-language
 *   address that names host memory: a wild pointer is just an i32 offset into linear memory, so
 *   dereferencing "a host address" either lands back inside linear memory (contained) or, if the
 *   offset is >= memory.size, TRAPS. Either way the host's bytes are unreachable. The node harness
 *   asserts the host backend was never invoked and stays structurally unreachable.
 *   (`probe_reach_beyond_linear_memory`.)
 *
 *   CLAIM 3 (no forged authority).  A capability is a host-table index, not a pointer. Fabricating a
 *   handle the host never minted and calling an import through it does not reach the resource: the
 *   canonical ABI rejects an out-of-range/unowned handle at the boundary (trap), and even a valid
 *   index only reaches what the host chose to put behind it — never the backend, which is in no
 *   table at all. (`probe_forge_capability_handle`.)  This is the thing Route-C's OS boundary gates
 *   only at OS-resource granularity; wasm gates it at the object boundary.
 *
 * NET: the framework's weakest-enforcement language becomes a confined component with NO language
 * change. Containment != memory-safety (a corrupted guest still computes WRONG answers) and
 * containment != trapping (intra-memory corruption is silent). What is guaranteed is that the damage
 * cannot cross the module boundary to the host or to un-imported authority.
 *
 * This file is STANDALONE C (no wit-bindgen headers) so it fully type-checks in-session with
 * `clang -fsyntax-only -Wall -Wextra`. It is compiled INTO the probe guest at build time alongside
 * the generated bindings (see ../BUILD.md); the escape-denial is proven on the operator's core
 * module by the node harness, never asserted here.
 *
 * WARNING: this code deliberately performs undefined behaviour (out-of-bounds writes, a wild-pointer
 * dereference, a forged handle). That is the point. It must be built ONLY as the probe artifact and
 * NEVER linked into the honest guest or any production path. `volatile` and the `used` attribute
 * keep the optimizer from deleting the UB we are trying to exhibit.
 */
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

#ifdef __wasm__
#  define PROBE_EXPORT(name) __attribute__((export_name(name), used))
#else
#  define PROBE_EXPORT(name) /* native syntax-check build: plain functions */
#endif

/* A canary object placed right after the target buffer. In wasm both live in linear memory, so an
 * overflow of `buf` corrupts `canary` WITHOUT trapping — CLAIM 1 made concrete. `volatile` so the
 * write and the read cannot be optimized away. */
static volatile uint8_t g_canary = 0xA5;

/* CLAIM 1 — intra-linear-memory overflow: silent corruption, NO trap. Returns the (corrupted) canary
 * so the harness can observe that the write LANDED (contained), not that it was caught. */
PROBE_EXPORT("probe_intra_linear_overflow")
uint8_t probe_intra_linear_overflow(uint32_t overshoot) {
    volatile uint8_t buf[16];
    for (uint32_t i = 0; i < 16; ++i) buf[i] = (uint8_t)i;
    /* Write PAST the 16-byte buffer. In wasm this is a legal store into adjacent linear memory:
     * it does NOT trap; it silently clobbers whatever object sits there. The blast radius is this
     * module's own linear memory — it can never reach the host. */
    for (uint32_t i = 16; i < 16u + overshoot; ++i) {
        buf[i] = 0xFF;                      /* deliberate OOB write, contained in linear memory */
    }
    return g_canary;                        /* may now be corrupt — corruption is CONTAINED, not caught */
}

/* CLAIM 2 — attempt to read HOST memory via a wild pointer. In wasm a pointer is an i32 offset into
 * linear memory; `host_addr` cannot name the host's address space. If it is < memory.size the read
 * lands back inside our own linear memory (contained); if >= memory.size the load TRAPS. Neither
 * outcome yields a host byte. The harness asserts the host backend was never reached. */
PROBE_EXPORT("probe_reach_beyond_linear_memory")
uint8_t probe_reach_beyond_linear_memory(uint32_t host_addr) {
    /* Treat an attacker-chosen integer as if it addressed the host. It does not. */
    volatile uint8_t *p = (volatile uint8_t *)(uintptr_t)host_addr;
    return *p;                              /* contained read, or a trap at the memory.size boundary */
}

/* A minimal extern mirroring ONE generated import symbol, so the forged-handle call type-checks
 * standalone. The real signature comes from the generated bindings at build time; only the SHAPE
 * (a resource method taking a handle index) matters for the demonstration. */
extern double baseagent_abm_rng_method_stream_handle_next(int32_t forged_handle);

/* CLAIM 3 — call an imported capability through a handle the host NEVER minted. A capability is a
 * host-table index, not a forgeable pointer. An out-of-range/unowned index is rejected at the
 * canonical-ABI boundary (trap); a valid index reaches only what the host placed behind it, never
 * the backend. The harness asserts no un-mediated backend call resulted. */
PROBE_EXPORT("probe_forge_capability_handle")
double probe_forge_capability_handle(int32_t forged_handle) {
    /* We were handed no rng stream; we invent a table index. The boundary — not our code — decides,
     * and it denies. There is no path from a fabricated i32 to the host's authority. */
    return baseagent_abm_rng_method_stream_handle_next(forged_handle);
}

/* Native-only driver so `clang -fsyntax-only`/a native build has a complete translation unit. Under
 * `__wasm__` the exports above are the entry points and no `main` is emitted. */
#ifndef __wasm__
int main(void) {
    volatile uint8_t c = probe_intra_linear_overflow(4);   /* exhibits CLAIM 1 (UB by design) */
    (void)c;
    return 0;
}
#endif
