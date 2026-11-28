# The Rust host for Experiment 3: specification (no code yet)

**Written for:** whoever writes the host once gate G1 opens, and its reviewers (`@code-hygiene`, `@security`).
**Date:** 2026-11-28. **Status:** specification only. No crate has been fetched or built. Gate G1 (Rule S-10) opens no
earlier than 2026-12-04, when `wasmtime` and `wasmtime-wasi` 51.0.0 clear the cooldown. `@security` must then run
`cargo audit`, check every transitive crate's release age, and record a row before anything is fetched.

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
- Bind the imports with `bindgen!` from `wit/exp3/exp3.wit`, worlds `trader-plain` and `trader-admin`:
  - `host.draw` and `host.probe` relay to Python;
  - `admin.call` relays to Python, in the admin world only.

## Limits per decision

| Limit | Mechanism | On breach |
|---|---|---|
| CPU | fuel (`Config::consume_fuel`), a fixed budget per decision, set in `schema.CAPS` when written | trap; reply `{"err":"trap: fuel"}`; Python logs `failure` code `trap` |
| Wall time | epoch interruption (`Config::epoch_interruption`), a ticker thread, deadline per decision | trap; code `trap` (Python's own `RECV_TIMEOUT` stays as the outer bound) |
| Memory | `StoreLimits` (`ResourceLimiter`): linear-memory and table maximums | the grow fails; the guest traps; code `trap` |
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

## Dependencies (to be cleared at G1)

| Crate | Version at G1 | Why |
|---|---|---|
| `wasmtime` | latest stable past the cooldown (51.0.0 expected) | engine, component model, fuel, epochs, limits |
| `wasmtime-wasi` | same as `wasmtime` | the restricted WASI context |
| `serde_json` | latest stable past the cooldown | the RPC |
| `anyhow` | latest stable past the cooldown | errors |

Each needs its OSV check, `cargo audit` over the full lock file, the age of every transitive crate, and identity checks
(the crates' owners). `wasmtime` and `wasmtime-wasi` stay on the same release line as the operator's CLI (the
`@security` row of 2026-11-28): if the CLI is held on the 36 LTS line, the host uses 36.x too, with the hold reason
recorded. The lock file is committed.
