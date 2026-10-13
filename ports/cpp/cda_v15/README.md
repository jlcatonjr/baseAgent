# The v15 market in C++17 (integration plan items T4-1 and T4-4)

A self-contained C++17 implementation of Experiment 1's v15 continuous double auction
(`docs/specs/cda-v15.spec.md`). It reproduces the Python reference `baseagent.markets.cda.v15.run` event for event.
It uses the standard library only: no third-party code and no network.

## Files

| File | What it is |
|---|---|
| `hashes.hpp` | SHA-1 (GD's window fingerprint), SHA-256 (the stream hash) and SHA-512 (string seeding), written from FIPS 180-4 |
| `mt19937.hpp` | CPython's `random.Random`: MT19937 with `init_by_array`, integer and version-2 string seeding, `getrandbits`, `random`, `_randbelow`, `randint`, `choice`, `shuffle` (`docs/specs/rng-cpython-mt19937.spec.md`) |
| `pyrepr.hpp` | Python's `repr(float)` (from `std::to_chars` shortest round-trip digits) and `float.hex()` |
| `rng_vectors.cpp` | T4-1 (`rng_check` in `conformance/ports.json`): checks the generator and float text against every case of `docs/specs/rng/rng-vectors.json`. Wide integers, such as `getrandbits(100)` and `randint(1, 2**70)`, are compared without truncation. |
| `cda_v15.hpp` | T4-4: the market. It covers 3 worlds, the 7 control arms, ZIP parameters per spec §2, any grid step, and `Q` none or an integer. It also writes the §8 event stream with sorted keys. |
| `cda_v15_batch.cpp` | The batch program of `conformance/PROTOCOL.md`; `--stream world arm Q seed grid_step` prints the canonical stream, one event per line, for diffing against the reference |
| `build.sh` | Builds both programs into `build/` (gitignored) and fails unless the rng vectors pass |

## Build and check

```bash
bash ports/cpp/cda_v15/build.sh        # clang++ -std=c++17 -O2 -ffp-contract=off -fno-fast-math; runs the rng-vector gate
python3 experiments/harness/cda_v15_port_conformance.py --port cpp --build [--per-cell 3]
```

The port is registered in `conformance/ports.json` as `cpp`. `CXX` selects another C++17 compiler.

## Result (2026-10-12, Apple clang 17, arm64 macOS)

- **rng vectors:** 14 cases (448 ops) and 3 Experiment 1 patterns (102 steps): 724 checks, 0 mismatches.
- **Draw level:** 44,000 of 44,000 control runs give the recorded `trace_sha` and event count.
- **Replay:** the canonical hashes of all 132 saved streams match.
- **Verdict:** PASS. The report is `experiments/harness/evidence/cda_v15_port_cpp_2026-10-13.json`.

Draw-level identity implies replay identity for control arms, because a control arm makes no LLM decisions to serve.
This port therefore meets **level 2 (draw level)** of spec §10, for control arms only. It has no LLM seam: the LLM arms
are refused (`ERROR unknown or non-control arm`).

## Design notes

- **Numerics.** ZIP's arithmetic is binary64 in the reference's order. `-ffp-contract=off` stops clang (whose default, `-ffp-contract=on`, may fuse within an expression) from fusing
  `a*b + c` into one FMA on arm64. The two draws of `up`/`down` are taken in source order, `r₁` then `r₂`.
- **GD.** All GD traders receive the same public events, so the port keeps one message history rather than one per
  trader. The reference keeps one per trader, built from the same events.
- **Event order inside a trade.** The reference runs the public feed (GD's statuses and trade count, then ZIP's
  updates in id order) before it books the crossing trader. During the feed, both traders of the trade hold an unbooked
  fill, so neither is available. The port books the crossing trader after the feed, as the reference does.
- **Hashing.** The stream is serialized once. The two hashes (`code` null, and `code` set to the first input line
  verbatim) differ only in the `start` event's text.
- **POLA.** The `Run` object is the authority root. A strategy reads only its own trader's valuation, legal range,
  menu, generator and fill status, the best bid and ask prices, and the public feed. Identities and the quote and trade
  mirrors are read only by the recorder.
