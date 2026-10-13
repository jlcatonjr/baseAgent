# `ports/c/cda_v15` — Experiment 1's v15 market, natively in C (plan items T4-1, T4-3)

A self-contained C11 implementation of the v15 continuous double auction (`docs/specs/cda-v15.spec.md`): the three
worlds, the seven control arms (ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned, GD), both grid steps (5 and 1), capacity
`Q` none or 5, and the §8 event stream with its two hashes. It speaks the batch protocol of `conformance/PROTOCOL.md`
and is registered as port `c` in `conformance/ports.json`. Zero third-party dependencies: the generator, SHA-1,
SHA-256, SHA-512 and Python's float `repr` are implemented here.

| File | What it holds |
|---|---|
| `rng.c`, `rng.h` | CPython `random.Random`: MT19937, `init_by_array` integer seeding, version-2 string seeding (bytes + SHA-512), `genrand_uint32`, `getrandbits` (any k), `random()`, `_randbelow` (rejection), `randint`, `shuffle`; the substream seed `f"{seed}\x00{aid!r}"` |
| `hashes.c`, `hashes.h` | SHA-1 (GD's window fingerprint), SHA-256 (trace hash), SHA-512 (string seeding), FIPS 180-4 |
| `pyrepr.c`, `pyrepr.h` | Python's float `repr`: the shortest round-tripping digits, laid out as CPython does |
| `market.c`, `market.h` | the market, the five strategies and the event stream (keys written in sorted order) |
| `main.c` | the batch program and the check modes |
| `check_rng_vectors.py` | the T4-1 checker: every case of `docs/specs/rng/rng-vectors.json`, plus a float-`repr` check |
| `diff_stream.py` | debugging aid, kept, not part of conformance: the first event where the port's stream differs from `baseagent.markets.cda.v15.run` |
| `build.sh` | the build (output in `build/`, gitignored); the RNG-vector check gates it: the binary is installed only if every vector passes |

## Build and run (from the repository root, offline)

```bash
bash ports/c/cda_v15/build.sh        # clang -std=c11 -O2 -ffp-contract=off -fno-fast-math, then the RNG-vector gate
printf '%s\n%s\n' "$CODE_IDENTITY_JSON" "lopsided ZIP-posted 5 100001 5" | ports/c/cda_v15/build/cda_v15
ports/c/cda_v15/build/cda_v15 stream lopsided GD none 100001 1     # one run's canonical stream (code = null)
python3 ports/c/cda_v15/check_rng_vectors.py                       # T4-1 generator vectors
python3 ports/c/cda_v15/diff_stream.py lopsided GD none 100001 1   # compare one stream with the Python reference
python3 experiments/harness/cda_v15_port_conformance.py --port c --build
```

`-ffp-contract=off` and the absence of `-ffast-math` are required: ZIP's arithmetic must be IEEE-754 binary64 in the
order the reference evaluates it (spec §10, draw level). C leaves the evaluation order of function arguments and
operands unspecified, so the two draws of ZIP's `up(q)` / `down(q)` (`r1`, then `r2`) are sequenced explicitly.

## Conformance (2026-10-12, Apple clang 17.0.0, macOS arm64)

| Check | Result |
|---|---|
| RNG vectors (`check_rng_vectors.py`, the `rng_check` of `conformance/ports.json`) | cases 14/14, ops 586/586, patterns 3/3; float `repr` on 199,976 doubles: 0 mismatches |
| `--per-cell 3` | draw level 132/132, replay 132/132: PASS |
| Full run | draw level **44,000 / 44,000** recorded `trace_sha` matched, replay **132 / 132** canonical hashes matched: **PASS** (77 s wall, 16 shards) |

Evidence: `experiments/harness/evidence/cda_v15_port_c_2026-10-13.json`. The port reaches conformance level 2
(draw level) for the control arms, which implies level 1 (replay) for them; LLM arms are out of scope here (spec §9).

## Notes

- **One shared GD history.** Every GD trader receives the same public events from construction on, so the port keeps
  one message history (as Kevin's driver does) where the Python reference keeps an identical copy per trader.
- **Trade effects order.** The reference runs the ZIP feed inside the submission, before the crossing trader books
  (spec §5.1 says it books first). The two orders give the same draws, because ZIP's availability test reads
  "active and no unbooked fill", which is false for both traders of the trade either way. The port follows the
  reference.
- **Float repr.** Digits come from correctly rounded `%.*e` at increasing precision, stopping at the first that
  round-trips through `strtod`; this relies on the C library's correctly rounded conversions (true of macOS libc and
  glibc) and is checked against Python by `check_rng_vectors.py`.
- **Bounds.** The vector checker's arbitrary-size integers are capped at 64 words (2048 bits); every operation that
  could grow past that refuses with an `ERROR` line and exit 2 instead of writing out of bounds. Checked with
  `-fsanitize=undefined,bounds` (vectors, overflow inputs, three full runs); AddressSanitizer itself did not start in
  this session's environment (even for a hello-world), so no ASan result is claimed.
- **Honest ceiling.** C memory safety and POLA are discipline here (as for the other C models in `ports/c/`); the
  confinement story belongs to the Wasm route, not this port.
