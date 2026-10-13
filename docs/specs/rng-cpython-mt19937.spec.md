# Specification: the shared random-number generator (CPython MT19937)

**Status:** draft for review · 2026-10-12 · integration plan item T1-7 (decision D6) ·
reference implementation `docs/specs/rng/rng_reference.py` · vectors `docs/specs/rng/rng-vectors.json` ·
generator `docs/specs/rng/make_rng_vectors.py` · test `tests/test_rng_vectors.py`

## 1. Purpose and scope

Experiment 1's control runs are reproducible from their seeds because every draw comes from CPython's `random.Random`.
Decision D6 (2026-10-12) requires every language port and the Wasm component to reproduce those draws exactly, so
that a port re-running a control seed produces the same run (draw-level identity, D3). This document specifies the
generator and the operations baseAgent's Python models use, as they behave at `v0.1.0` (commit `281a8de`). The
companion v15 market specification (T1-6) refers to it for every random draw.

The spec covers exactly these operations: seeding from an integer or a string, `getrandbits`, `random`, `randint`
(through `_randbelow`), `choice` and `shuffle`. A conforming implementation must not draw through any other method
(`uniform`, `gauss`, `sample`, `randrange` with a step, NumPy generators and so on), because the spec does not define
them.

## 2. Where the draws come from

Framework lines are at `281a8de` and unchanged on `main` (`git diff 281a8de main -- baseagent/model.py
baseagent/scheduler.py` is empty). `sim/ac_sim.py` lines are Experiment 1's v15 driver as it stands on `main`; at
`281a8de` the file is v14, which differs only in the configuration file name, so each draw site sits one line earlier
there.

`models/zi_traders.py:<n>` citations below are at `281a8de` (`v0.1.0`). On 0.2 that code lives in
`baseagent/markets/zi_traders.py` (plan item T2-8), with its draws unchanged; `models/zi_traders.py` is an alias shim
there, so its 0.1 line numbers do not apply to it.

Experiment 1 draws from two kinds of stream:

| Stream | Seeded with | Created at | Operations Experiment 1 uses |
|---|---|---|---|
| The model stream `Model.rng` | the integer seed | `baseagent/model.py:49`, `random.Random(seed)` | `shuffle`, through `RandomActivation.order` (`baseagent/scheduler.py:30-33`; `sim/ac_sim.py:684`) |
| A trader's substream | the string `f"{seed}\x00{aid!r}"` | `baseagent/model.py:72`; keyed by the integer agent id at `models/zi_traders.py:392` (281a8de) | `random()` (ZIP's parameters and adjustments, `sim/ac_sim.py:300-302, 394-396`); `randint` (the menu choice of the ZI-style arms, `sim/ac_sim.py:354`) |

Experiment 1's traders take their turn through the driver (`sim/ac_sim.py`, `Trader.step` calls the run's
`agent_step`), so the ZI market's own pricing rules never run there. The following draws exist in baseAgent's ZI market
but are not used by Experiment 1. The spec covers them because other models use them:
- `randint` in ZI-C's and ZI-U's rules (`models/zi_traders.py:209, 213`, 281a8de) and their fail-closed default (`:278`, 281a8de);
- a model-stream `random()` that picks LLM traders when `llm_agents` is a fraction (`:378`, 281a8de); Experiment 1 leaves it
  `False`, which draws nothing;
- a harness substream keyed `("harness", aid)` (`:387`, 281a8de), drawn only when the agentic-harness switch is on.

The replay oracle (plan item T0-3) confirms the split. Changing `models/zi_traders.py:209` (281a8de) leaves every Experiment 1
control run unchanged, while changing the menu draw at `sim/ac_sim.py:354`, the ZIP update or the activation order
changes them.

The substream seed string uses Python's `repr` of the key, so the key `3` gives `"42\x003"`, the key `("harness", 3)`
gives `"42\x00('harness', 3)"`, and a string key `"trader-3"` gives `"42\x00'trader-3'"`. `\x00` is the NUL character.
Ports must build these strings byte for byte, including Python's tuple and string `repr`, for the keys they use.

The comment at `models/zi_traders.py:364` (281a8de) still describes an older `hash((seed, aid))` keying; the code at
line 392 (281a8de) calls `rng_substream`, which uses the string above. The code is authoritative.

## 3. The generator

MT19937 (Matsumoto and Nishimura 1998), as implemented in CPython's `Modules/_randommodule.c`: 624 32-bit words of
state, the standard twist (`MATRIX_A = 0x9908B0DF`) and tempering (shifts 11, 7, 15, 18; masks `0x9D2C5680`,
`0xEFC60000`). `genrand_uint32` returns the next tempered 32-bit word. The reference implementation gives the exact
steps.

## 4. Seeding (CPython version 2 seeding)

1. **A string seed** `s` becomes an integer: `b = s.encode("utf-8")`; `a = int.from_bytes(b + sha512(b).digest(), "big")`.
2. **An integer seed** `a` becomes `abs(a)`. (So `-7` and `7` seed the same stream.)
3. The integer is split into 32-bit words, least significant first (`[0]` for zero), and the state is set by
   `init_by_array(key)`: `init_genrand(19650218)`, then the two mixing loops with multipliers `1664525` and
   `1566083941`, then `mt[0] = 0x80000000`.

## 5. Operations

- **`getrandbits(k)`**: `0` for `k = 0`; for `k ≤ 32`, `genrand_uint32() >> (32 − k)`; for `k > 32`, ⌈k/32⌉ words,
  least significant first, the last one shifted right by `32 − (k mod 32)` when `k` is not a multiple of 32.
- **`random()`**: `a = genrand_uint32() >> 5`, `b = genrand_uint32() >> 6`; the result is
  `(a × 67108864 + b) / 9007199254740992`, a double in [0, 1) computed exactly (both terms are exact in IEEE-754
  binary64).
- **`_randbelow(n)`**, for `n ≥ 1`: `k = n.bit_length()`; draw `r = getrandbits(k)` until `r < n`. This rejection
  sampling is what makes CPython's integers unbiased, and it consumes a variable number of words: a port must reproduce
  it, never use a modulo.
- **`randint(a, b)`**: `a + _randbelow(b − a + 1)`.
- **`choice(seq)`**: `seq[_randbelow(len(seq))]`.
- **`shuffle(x)`**: for `i` from `len(x) − 1` down to `1`: `j = _randbelow(i + 1)`, swap `x[i]` and `x[j]`.

## 6. Numbers and text

- Integers can exceed 64 bits (`getrandbits(100)`, `randint(1, 2**70)`); the vectors write every integer as a decimal
  string. Experiment 1's own draws stay small, but a port must not silently truncate.
- Floats are IEEE-754 binary64. The vectors give each float as `float.hex` (exact) and as Python's `repr` (the
  shortest text that round-trips). The v15 event stream serializes floats as `repr`, so a port that emits floats must
  produce the same shortest round-trip text; this is checked by the `repr` field.

## 7. Test vectors

`rng-vectors.json` (schema `baseagent-rng-vectors/v1`) has two parts:

- `cases`: for each of 14 seeds (7 integer seeds, including `0`, a negative one, one above 2³², one above 2⁶³; 7 string
  seeds, including substream strings with integer, tuple and string keys, and the empty string), one fresh generator
  runs a fixed script of operations **in order**, so state carries from one operation to the next: six 32-bit words,
  six `random()`, `getrandbits` for k = 1, 7, 31, 32, 33, 53, 64, 100, six `randint` ranges, three `choice`, and three
  `shuffle`s (2, 10, 25 elements).
- `experiment1_pattern`: for model seeds 0, 42 and 101, six traders and four ticks, the draws in Experiment 1's
  pattern: each trader's substream draws three `random()`; then each tick the model stream shuffles the activation
  order and each trader, in that order, draws `randint(1, 200)` from its substream.

**Conformance:** an implementation conforms to this spec when it reproduces every `result` in both parts exactly
(integers as decimal strings; floats by `hex`, and by `repr` wherever it emits float text).

## 8. How the vectors were made and checked

- `make_rng_vectors.py` draws every vector with CPython's `random` and asserts that the self-contained reference
  (`rng_reference.py`, which imports nothing from `random`) produces the same result on every draw. The file names no
  interpreter version.
- It regenerates byte-identically on CPython 3.9.6, 3.12.7, 3.13.12 and 3.14.6 (checked 2026-10-12 with `--check`).
  Experiment 1's README asks for Python 3.9 or later.
- `tests/test_rng_vectors.py` checks the regeneration, replays every vector through the reference, and checks that
  baseAgent's own `Model` (its model stream's `shuffle`, and `rng_substream` for integer, tuple and string keys) draws
  what the reference draws.
- Mutation check (2026-10-12): five deliberate errors in the reference were each caught by the tests: a different
  `_randbelow` bit count, swapped shifts in `random()`, a truncated integer seed, `str` in place of `repr` in the
  substream seed (caught once a string key was added), and a forward `shuffle`.

## 9. Reference

Matsumoto, Makoto, and Takuji Nishimura. 1998. "Mersenne Twister: A 623-Dimensionally Equidistributed Uniform
Pseudo-Random Number Generator." *ACM Transactions on Modeling and Computer Simulation* 8 (1): 3–30.
https://doi.org/10.1145/272991.272995.

CPython's implementation is the normative source for the seeding and the operations in §§4–5: `Modules/_randommodule.c`
and `Lib/random.py`. The vectors, not this prose, decide any disagreement.
