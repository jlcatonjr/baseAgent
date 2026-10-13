# The v15 port conformance protocol (integration plan items T4-1 to T4-8)

Every implementation of the v15 market (`docs/specs/cda-v15.spec.md`) — the five native ports and the Wasm component —
provides one **batch program**, listed in `conformance/ports.json`, that speaks this protocol on stdin/stdout.
(The Wasm build is a WASI command module, not a Component-Model component.) Each entry in `ports.json` also
declares `rng_check`: a command that exits 0 when every case of `docs/specs/rng/rng-vectors.json` passes and prints
`cases N/N, ops N/N, patterns N/N` as its last line; `--rng` runs it.

## Input
- The first line is the recorded code identity: the canonical JSON text of `recorded_code_identity` from
  `docs/specs/cda-v15-vectors/vectors.json` (sorted keys, separators `,` and `:`, `ensure_ascii`), exactly as given.
- Every further line is one run: `world arm Q seed grid_step`, separated by single spaces; `Q` is `none` or an integer.
  Example: `lopsided ZIP-posted 5 100001 5`.

## Output
One line per run, in input order: `<canonical_sha> <recorded_sha> <n_events>`, where
- `canonical_sha` is the SHA-256 (lowercase hex) of the run's event stream (spec §8) encoded canonically, with the
  `start` event's `code` set to JSON `null`;
- `recorded_sha` is the same with `code` set to the recorded code identity — the first input line's text, inserted
  verbatim as the value of `code` (it is already canonical);
- `n_events` is the number of events.

Flush after each line. Exit 0 at end of input. Any error: a line starting `ERROR ` and a non-zero exit.

## Canonical encoding (spec §8, Python `json` with `sort_keys=True, separators=(",", ":")`, `ensure_ascii=True`)
- Object keys sorted by code point; no whitespace; `null`, `true`, `false`.
- Integers as integers. Floats as Python's `repr`: the shortest text that round-trips. Use plain decimal notation when
  `1e-4 <= |x| < 1e16`, always with a fractional part (`1.0`, `-0.25`). Otherwise use exponent notation with at least
  two exponent digits and an explicit sign (`1e-05`, `1.2345e-07`, `1e+16`, `2.5e+20`). `-0.0` stays `-0.0`.
- Strings: ASCII only here; escape `"` and `\` (none occur in v15 streams).

## Random numbers
Every draw follows `docs/specs/rng-cpython-mt19937.spec.md`, and each port must pass `docs/specs/rng/rng-vectors.json`.
String seeds need SHA-512 (CPython's version-2 seeding) and the hashes need SHA-256: implement or use a vetted library
available offline.

## Checking a port
`python3 experiments/harness/cda_v15_port_conformance.py --port <name>`. It checks draw level over all 44,000 recorded
control runs and canonical hashes for the 132 saved streams. Use `--per-cell N` for a fast subset, `--rng` to run the
generator vectors, and `--timeout S` to bound each port process. The verdict is PASS, MISMATCH or ERROR (a port that
fails to run, times out or prints a malformed line).
