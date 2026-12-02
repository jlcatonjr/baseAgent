# The Rust host for Experiment 3: specification

**Written for:** whoever maintains the host, and its reviewers (`@code-hygiene`, `@security`).
**Date:** 2026-11-28; built 2026-12-02. **Status:** built (`src/main.rs`, `wasm/scripts/build-exp3-host.sh`) on
`wasmtime` and `wasmtime-wasi` 36.0.23, adopted about a day inside the S-10 cooldown under Jim's exception of
2026-12-02 (`@security` row `2026-12-02T19:27:34Z`; evidence `references/pin-evidence/2026-12-02-exp3-host-rust.md`).
Tests: `tests/test_exp3_rust_host.py`.

## Why a Rust host

The Node development host sets no fuel, timeout or memory limit, so a guest's endless loop or memory flood can't be
bounded. wasmtime's Rust embedding API supports host-defined imports, fuel, epoch interruption and a memory limiter.
wasmtime-py does not support component-model resources. The Rust host is therefore the only host allowed to run
programs a language model writes (plan G2).

## Process and channel

- **One host process per runner**, started by `experiments/exp3/wasm_runner.py` exactly as the Node host is:
  - arguments: `<plain-component> <admin-component> <seed> <out-fd> <in-fd>`;
  - stdin, stdout and stderr are `/dev/null`;
  - the environment holds only `PATH`.

  The host holds no key and opens no network connection.
- **The RPC is the Node host's, unchanged:** JSON lines on the two inherited descriptors.
  - Python → host: `{"op":"decide","world":"plain"|"admin","source","obs_json","granted_json"}` and `{"op":"exit"}`.
  - Host → Python: `{"op":"ready","worlds":[...]}` and `{"op":"result","ok":<json text>}` or
    `{"op":"result","err":<code text>}`.
  - During a decision, the host → Python call messages: `{"op":"draw"}`, `{"op":"probe","name"}` and
    `{"op":"admin","name","args_json"}`.
  - Each call is answered `{"ok":...}` or `{"err":...}`.
- **The Python side keeps every check it has today:**
  - validation (`MarketAdmin._validate`);
  - caps (`schema.CAPS`);
  - the order check;
  - fixed failure codes;
  - the respawn on timeout or a dead host.

  The host adds limits and a second line-size cap. It never decides what is legal.

## Guests and instances

- Load the two components once, with `Component::from_file`, and pre-instantiate them (`InstancePre`).
- **A fresh `Store` and instance per decision.** Nothing carries between decisions or traders. This is the same rule
  as the Node host.
- Bind the imports by name with `Linker::instance(..).func_wrap` (the interfaces of `wit/exp3/exp3.wit`, worlds
  `trader-plain` and `trader-admin`):
  - `host.draw` and `host.probe` relay to Python;
  - `admin.call` relays to Python, in the admin world only.

## Limits per decision

| Limit | Mechanism | On breach |
|---|---|---|
| CPU | fuel (`Config::consume_fuel`), a fixed budget per decision, set in `schema.CAPS` when written | trap; reply `{"err":"trap: fuel"}`; Python logs `failure` code `trap` |
| Wall time | epoch interruption (`Config::epoch_interruption`), a ticker thread, deadline per decision | trap; code `trap` (Python's own `RECV_TIMEOUT` stays as the outer bound) |
| Memory | `StoreLimits` (`ResourceLimiter`): a linear-memory maximum, with `trap_on_grow_failure` (tables, instances and memories keep wasmtime's default counts) | the grow traps; code `trap` (`trap: memory`) |
| Line size | refuse an incoming line over `CAPS["rpc_line_bytes"]` | exit; Python sees a dead host, respawns, code `host_died` |
| Result size | the guest's returned string is bounded by the memory limit; Python enforces `CAPS["result_bytes"]` | code `result_too_large` |

The loop and memory calibration programs (`loop_forever`, `memory_hog`, in Python and JavaScript) must each end as a
`trap` failure within the limits, and the host must keep serving the next decision.

## WASI policy

A `WasiCtx` built with nothing granted:
- no preopened directories;
- no inherited environment or arguments;
- stdin empty, stdout and stderr sunk;
- no network (no `inherit_network`, no socket address checks that allow anything);
- the wall clock fixed;
- random seeded from `<seed>`.

The JavaScript guests import no WASI at all. The CPython guest imports the 25 interfaces that `wasm-tools component wit`
lists, and each is linked from this restricted context. At start-up the host compares each component's import list
with that list and refuses to start on any difference (fail closed).

## Tests the host must pass before any language-model row

1. Every calibration program that runs on `node-dev` gives the same ledger counts on `rust`, and honest parity holds.
2. The loop and memory cases end as `trap` within the limits, and the next decision still runs.
3. The escape probes (file, environment, DNS, TCP, process) are contained.
4. The import lists match, and a component with an extra import is refused.
5. Run under the OS launcher, the deny test (`tmp/operator/exp3-launcher-deny-test.sh`, adapted to start this host)
   passes on the machine that runs it.

## Dependencies (cleared 2026-12-02)

| Crate | Version | Why |
|---|---|---|
| `wasmtime` | 36.0.23 (the CLI's 36 LTS line) | engine, component model, fuel, epochs, limits |
| `wasmtime-wasi` | 36.0.23 | the restricted WASI context |
| `serde_json` | 1.0.154 | the RPC |
| `anyhow` | 1.0.104 | errors |

The lock file (209 crates) is committed and the build uses `--locked --offline`; the build script refuses a lock whose
sha256 differs from the reviewed one. Each crate's age, yanked flag, OSV entries and checksum are in the evidence file.
Any change to the lock needs a new `@security` review.

## Limits as built

`schema.CAPS` holds the per-decision limits (`fuel`, `wall_ms`, `memory_bytes`); `src/main.rs` mirrors them and a test
checks that they agree. Each result message also carries `fuel_used`, which the runner ignores; it is there to size the
fuel budget from the calibration. A breach is reported as `trap: fuel`, `trap: timeout` or `trap: memory`, and any
other trap as `trap: <wasmtime's trap name>`; Python logs code `trap` for all of them.

**Fuel budget (2026-12-02).** 5×10⁹ per decision, about 3 s of CPU on the operator's Mac. Measured on the calibration programs: an honest decision uses at most 1.05×10⁷ (the SES guest), the heaviest program (`cap_huge_result`) 5.3×10⁸. The wall-clock limit (20 s) is the backstop.

The JavaScript guests' `memory_hog` runs out of fuel before it reaches the memory limit (its allocations are smaller
per step), so the memory limit is exercised by the CPython guest.
