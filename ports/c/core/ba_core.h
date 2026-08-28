/* ba_core.h — the baseAgent bare-metal C11 core (the CANONICAL Track-E anchor, doc 08 §5).
 *
 * This is the C realization of the language-neutral capability spine (wit/baseagent-abm.wit) and the
 * plain-OOP agent model (Projects/CapabilityArchitecture/01). It provides the same four pieces the
 * Python anchor does — an `agent` (state + a step function pointer + an OPAQUE endowment), a
 * capability model, a scheduler, and a model/authority-root — with NO external dependencies (C11,
 * libc only).
 *
 * POLA (doc 01 §2/§3): an agent reaches the world ONLY through the capability handles it was endowed
 * with at construction. The core hands the agent a single opaque `endowment` pointer; there is no
 * global registry and no model back-reference reachable from an agent. Each model casts `endowment`
 * to its own bundle of scoped capability handles (a locale, a sugar-view, a market handle, an rng).
 *
 * HONEST CEILING (doc 01 §8, made concrete for C). In C this POLA is DISCIPLINE + the OS/compiler,
 * NOT a runtime-unforgeable boundary. `endowment` is a raw `void*`; the Route-C handles it points to
 * are raw pointers a memory-unsafe or hostile agent could forge, cast, or reach past (pointer
 * arithmetic, out-of-bounds writes, casting an unrelated pointer to a capability type). C gives no
 * memory safety and no capability unforgeability. So "a C plain agent obeys POLA" is design intent
 * enforced by trust + language discipline + (at deploy time) OS process confinement — exactly why
 * the runtime boundary in the architecture is reserved for the AUGMENTED (untrusted LLM) tier, which
 * this bare-metal anchor deliberately does not build. Plain agents are trusted, modeler-authored
 * code; a buggy plain agent is a correctness problem, not a caught confinement breach.
 */
#ifndef BA_CORE_H
#define BA_CORE_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* ---------------------------------------------------------------------------------------------
 * RNG capability — a private, reproducible randomness stream (wit `rng`, doc 01 §3).
 *
 * OPAQUE: the struct is defined only in ba_core.c. An agent endowed with a `ba_rng*` can draw
 * randomness through the two functions below and reach NOTHING else — it cannot inspect or reseed
 * the stream, cannot enumerate other streams, and holds no path back to the model. This is the one
 * capability the core owns; model-specific capabilities (locale / sugar-view / market) are defined
 * in each model file the same way (opaque struct + a narrow function surface).
 * ------------------------------------------------------------------------------------------------ */
typedef struct ba_rng ba_rng;

/* Mint a stream. `seed` fully determines the sequence (reproducibility, trace-schema §5). */
ba_rng *ba_rng_new(uint64_t seed);
/* Derive a private per-agent substream from a model seed + an integer key (POLA per agent). */
ba_rng *ba_rng_substream(uint64_t model_seed, uint64_t key);
double   ba_rng_next(ba_rng *r);              /* uniform [0,1)                */
uint32_t ba_rng_int_below(ba_rng *r, uint32_t n); /* uniform int in [0, n)   */
int32_t  ba_rng_int_in(ba_rng *r, int32_t lo, int32_t hi); /* inclusive [lo,hi] */
void     ba_rng_free(ba_rng *r);

/* ---------------------------------------------------------------------------------------------
 * The base agent — a standard OOP ABM object (doc 01 §2). State + a step function pointer + an
 * OPAQUE endowment. Models embed `ba_agent` as the first member of their own agent struct (the C
 * "subclass" idiom), so a `ba_agent*` can be cast to the concrete agent for its private state, while
 * the world is reachable only through `endowment`.
 * ------------------------------------------------------------------------------------------------ */
typedef struct ba_agent ba_agent;

struct ba_agent {
    uint64_t aid;                 /* identity                                                    */
    bool     alive;               /* the model reaps !alive agents (Sugarscape starvation)       */
    void    *endowment;           /* OPAQUE capability bundle: the agent's ENTIRE authority       */
    /* One activation. Returns still-alive (wit `export step: func() -> bool`). The core never
     * inspects `endowment`; only the model's step function knows its shape. */
    bool   (*step)(ba_agent *self);
};

/* ---------------------------------------------------------------------------------------------
 * Scheduler — capability-blind activation (doc 01 §6). Treats every agent identically as an object
 * with a `step`; it never inspects endowments. Random activation = one activation per agent per
 * tick, in a fresh random order (MESA's default regime).
 * ------------------------------------------------------------------------------------------------ */
void ba_sched_random_step(ba_agent **agents, size_t n, ba_rng *order_rng);

/* Fisher-Yates shuffle of a pointer array using a stream (used by the scheduler and by models to
 * shuffle their cell lists at setup — the same primitive the Python core uses). */
void ba_shuffle(void **items, size_t n, ba_rng *r);

#endif /* BA_CORE_H */
