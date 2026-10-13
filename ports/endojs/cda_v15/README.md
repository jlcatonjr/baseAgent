# The v15 market in Endo.js / SES (plan items T4-1 and T4-7)

Experiment 1's v15 continuous double auction (`docs/specs/cda-v15.spec.md`), written natively in JavaScript ES modules
on the Endo.js port's core (`../core/harden.mjs`). It reproduces the Python reference
(`baseagent.markets.cda.v15.run`) event for event. It also includes the CPython-semantics random-number generator
(`docs/specs/rng-cpython-mt19937.spec.md`). Node built-ins only; no npm dependency.

## Files

| File | What it does |
|---|---|
| `mt19937.mjs` | T4-1: CPython `random.Random`, covering integer and string (version-2, SHA-512) seeding, `getrandbits`, `random`, `_randbelow`, `randint`, `choice` and `shuffle`. It uses 32-bit arithmetic with `Math.imul` and `>>> 0`, and switches to BigInt above 32 bits. |
| `check_rng_vectors.mjs` | Replays `docs/specs/rng/rng-vectors.json`: every case, plus the Experiment 1 pattern. Floats are compared by hex bits and by `repr`. |
| `pyjson.mjs` | Python's canonical JSON (`sort_keys`, `,`/`:`, `ensure_ascii`). Floats are wrapped explicitly (`pyFloat`) and written as Python's `repr`. |
| `market.mjs` | The book (`zi_traders.Market`), the quote mirror and the public shout feed (`ObservedMarket`). It also defines the `marketHandle` and `shoutFeed` capabilities. |
| `strategies.mjs` | ZI-C, ZI-U, TAKE, ZIP (latent, posted, tuned) and GD (spec §6). |
| `v15.mjs` | The run (spec §3, §5): construction, periods, the event stream, and the canonical and recorded hashes. |
| `batch.mjs` | The batch program for `conformance/PROTOCOL.md`, registered as `endojs` in `conformance/ports.json` (`--no-ses`, or `--ses` with `BASEAGENT_SES`). |

## Running

```bash
node ports/endojs/cda_v15/check_rng_vectors.mjs   # T4-1 (ports.json rng_check): cases 14/14, ops 448/448, patterns 3/3
python3 experiments/harness/cda_v15_port_conformance.py --port endojs --per-cell 3   # fast subset
python3 experiments/harness/cda_v15_port_conformance.py --port endojs                # all 44,000 + 132
```

## Result (2026-10-12, node v23.7.0, 16 shards)

- **Draw level:** 44,000 of 44,000 control runs match the recorded `trace_sha` and event count.
- **Replay:** 132 of 132 saved streams match their canonical hash.
- **Verdict:** PASS, in about 84 s wall time.
- **Evidence:** `experiments/harness/evidence/cda_v15_port_endojs_2026-10-13.json`.

The highest conformance level this port meets is draw level (spec §10, level 2). It was checked against framework 0.2,
spec v15 and configuration v15. LLM arms are not implemented here; they need replay of a recorded decision, or the
T4-9 gateway.

## SES status

SES is explicit and is never searched for. A bare `import("ses")` would walk every parent directory's `node_modules`
and could load an unpinned, unvetted package (CWE-427; `@security` review).

- **`--no-ses`** (the argv in `conformance/ports.json`): plain Node, and `maybeHarden` is the identity.
- **`--ses`**: `BASEAGENT_SES` must give an absolute path to the ses package directory or its entry file, and that
  package's `package.json` must name `ses`. Otherwise the run is refused. The entry is loaded from that path only, and
  `lockdown()` runs before the market modules load. Every capability the run mints is then hardened, and the shared
  intrinsics are frozen.

The mode, and the ses version when used, are written to stderr. The outputs are byte-identical in both modes.

- **Under SES (verified in-session).** `ses` 1.15.0 was already on disk; nothing was installed. The command was
  `BASEAGENT_SES=/Users/jamescaton/githubrepositories/node_modules/ses node ports/endojs/cda_v15/batch.mjs --ses`.
  - All 44,000 runs and 132 streams passed, with 0 mismatches, in 105 s on 16 shards.
  - The market handle and RNG objects are frozen, and assigning a method throws. `Array.prototype` is frozen.
- **Under the harness.** The harness runs `--no-ses`, so plain Node.
- **Honest ceiling.** Plain Node gives POLA by closure capture plus discipline; its intrinsics are not frozen.
  SES-on-StarlingMonkey (the Wasm packaging route) is not attempted here.

## Authority

The run function is the authority root. It holds the market, the model stream and the trader records. Each trader
holds exactly three capabilities:

- `market`: post its own quote, read the best prices and read its own fill;
- `rng`: its own substream `Random(f"{seed}\x00{aid!r}")`;
- `feed`, for ZIP and GD only: public shout events, which carry no identity and no valuation.

The event recorder is model-side observation only.

## Notes on matching the reference

- JavaScript has one number type. Floats in the stream (ZIP's `zip_params`, `st.margin`, `st.prev`) are marked
  explicitly, and every other number is written as an integer. `pyRepr` prints the shortest round-trip digits
  (`toExponential()`) in Python's layout:
  - plain decimal when `-5 < exponent < 16`, always with a fractional part;
  - otherwise `e±XX`;
  - `-0.0` is preserved.

  In a scratch fuzz, `pyRepr` matched CPython on 199,996 doubles.
- Arithmetic follows the reference's operation order. JavaScript never fuses a multiply-add. In ZIP's `up`/`down`, `r₁`
  is drawn before `r₂`.
- The order of effects in a trade follows `ObservedMarket`. The book executes and both fills are recorded. The public
  events then go to listeners in id order: resolve events first, then the shout. The ZIP feed therefore runs while both
  traders of the trade hold a fill, so both are unavailable. The crossing trader books after that.
- Spec ambiguities met: none affected the result. The spec's §5.1 says "the crossing trader is booked … first; then
  the ZIP feed runs". In the reference, the crossing trader's fill already makes it unavailable to the feed, and its
  surplus is set after the feed. Both readings give the same draws.
