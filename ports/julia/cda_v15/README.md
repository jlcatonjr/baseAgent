# The v15 market in Julia (integration plan items T4-1 and T4-6)

A native Julia implementation of Experiment 1's v15 continuous double auction
(`docs/specs/cda-v15.spec.md`), behind the batch interface of `conformance/PROTOCOL.md`. It uses only Julia's
standard library (`SHA` for SHA-512 string seeding, SHA-256 trace hashes and the GD fingerprint's SHA-1). There is no
package and no registry access: the files are plain scripts loaded with `include`.

| File | What it is |
|---|---|
| `mt19937.jl` | CPython-semantics MT19937 (`docs/specs/rng-cpython-mt19937.spec.md`): `init_by_array`, integer and SHA-512 string seeding (version 2), `genrand_uint32`, `getrandbits` (any `k`; a `BigInt` when the value exceeds `Int64`), `random`, `_randbelow` (rejection sampling), `randint`, `choice`, `shuffle`. Julia's `Random` is not used. |
| `pyjson.jl` | `pyrepr(::Float64)`: Python's `repr` (Julia's shortest round-trip digits, re-laid out in Python's notation), and a minimal JSON reader for the RNG vectors. |
| `cda_v15.jl` | The market: 3 worlds, the 7 control arms (ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned, GD), grid step 5 or 1, `Q` none or an integer; the event stream written directly as canonical JSON (sorted keys, no whitespace), and the canonical and recorded-identity hashes. |
| `batch.jl` | The batch program (`conformance/PROTOCOL.md`): many runs per process. |
| `rng_check.jl` | Checks every case of `docs/specs/rng/rng-vectors.json` (the `build` and `rng_check` steps in `conformance/ports.json`). |
| `dump.jl` | Debugging: prints one run's canonical stream, for a byte diff against `baseagent.markets.cda.v15.run`. |

## Run

From the repository root (Julia 1.12 used; any 1.9+ with the `SHA` stdlib should do):

```bash
julia --startup-file=no ports/julia/cda_v15/rng_check.jl   # cases 14/14, ops 550/550, patterns 3/3
python3 experiments/harness/cda_v15_port_conformance.py --port julia --build [--per-cell 3]
julia --startup-file=no ports/julia/cda_v15/dump.jl lopsided GD 5 12 1 > /tmp/j.json   # one stream
```

## Conformance (2026-10-12, this machine)

**PASS.** Draw level (spec §10.2): 44,000 of 44,000 recorded control runs, 0 mismatches. Replay: 132 of 132 saved
streams, 0 mismatches. `rng_check.jl`: 550 of 550 RNG results. Wall time 33 s for the whole check (default shards,
on a heavily loaded machine; about 3-10 ms a run after compilation). Report:
`experiments/harness/evidence/cda_v15_port_julia_2026-10-13.json`. Highest level met: **draw level**, control arms
only. LLM arms (replaying `llm` decisions, §9) are not implemented.

## How it matches the reference

- Arithmetic is plain IEEE-754 binary64 in the reference's order: no `@fastmath`, no `muladd`/`fma` (Julia never
  contracts `a*b + c` on its own). ZIP's `up`/`down` draw `r₁` then `r₂`, as Python evaluates them.
- The ZIP feed runs inside the submission, after both fills are recorded and before the crossing trader books its
  own fill, exactly where `ObservedMarket._observe` publishes it; the crossing trader is unavailable through its fill.
- GD keeps one shared message history: every GD trader's per-trader copy in the reference is built from the same
  public events from the start, so the copies are identical.
- Integers that the reference holds as `None` use the sentinel `typemin(Int)` and print as `null`.

## Honest ceiling (POLA)

A plain-agent port: traders are structs the run owns. The reference's authority split (a `MarketHandle`, a
`ShoutFeed`, a private RNG substream per trader) is kept as code discipline — each trader draws only from its own
substream and learners read only public shout data — not as a runtime boundary. Julia has no native object-capability
enforcement (see `../README.md`).
