// arena.c — the static state arena for the in-guest Julia-subset models (wasm/julia-inguest/).
//
// The Julia-subset model cannot allocate (there is no Julia runtime or GC in the guest), so every piece of
// model state lives in this one zero-initialised array in the module's linear memory. The Julia code reaches it
// only through `arena_base()` and raw Int64 slot offsets (see zi_subset.jl, "Arena layout"). It is linked
// statically into the same core module; it is not a host import.
#include <stdint.h>

static int64_t ARENA[16384];

/* Exported from the scalar core (run-inguest.mjs reads results and option values through it). The component build
 * (-DBA_NO_ARENA_EXPORT) keeps it internal: a component exports only its world's `run`. */
#ifndef BA_NO_ARENA_EXPORT
__attribute__((export_name("arena_base")))
#endif
int32_t arena_base(void) { return (int32_t)(intptr_t)ARENA; }
