# probe-host-shims — import stubs for the in-wasm deny-probe (RB1)

These four modules satisfy the deny-probe component's WIT imports (`baseagent:abm/{locale,rng,market,
model-access}`) so `jco transpile --map` can wire them and the component's `step()` can run under node.

**They are NOT a host and carry NO authority.** The deny-probe never *calls* these accessors — probe
P3 only walks the `imports` object graph looking for a backend-shaped `.answer` (and finds none, which
is the DENY). Each shim therefore exports its resource class + accessor as trivial empty stubs. Do not
mistake them for `wasm/host/host.mjs` (the real mediating host) — a real deployment provides authority
through the host, never through these.

Used by `serve/deploy/denyprobe/run-denyprobe.sh` (transpile `--map` targets). Validated 2026-08-30:
the probe ran in-component and returned **PASS** (see `serve/deploy/denyprobe/README.md`).
