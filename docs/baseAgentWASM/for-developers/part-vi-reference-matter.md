# Part VI — Reference matter

## Glossary  ✅ {#W16}
<!-- dial: D=Core — render per audience-profiles.md; do not add facts not in SKELETON W16 -->
<!-- canonical facts to project:

-->

Load-bearing terms for working in the tier (the full glossary is in Edition R):

- **Core WASM** — typed stack VM over linear memory; no I/O, no capability concept. A compilation target.
- **WASI** — standard host-import interfaces (fs, clocks, sockets…); authority the host grants (W11).
- **Component Model** — composes typed components across a **shared-nothing** boundary via the Canonical
  ABI; components cannot read each other's memory.
- **WIT** — the IDL declaring imports/exports as interfaces, resources, and worlds
  (`wit/baseagent-abm.wit`).
- **Canonical ABI / `cabi_realloc`** — the lowering to core wasm: flattened params, `cabi_realloc`
  allocation, linear-memory string lifting. A `wit-bindgen` core module speaks this, not a plain-JS shape.
- **world** — the exact set of imports a component may link to (+ exports): `plain-agent`,
  `augmented-agent`.
- **interface / resource** — an interface groups functions/types; a **resource** is an opaque, host-owned,
  unforgeable handle usable only through its methods.
- **`own` / `borrow`** — WIT handle modes: `own` = move, `borrow` = lend.
- **accessor** — a `get-*` function through which the **host mints** this agent's scoped handle; without it
  an imported interface yields no handle and the world is not instantiable (audit B4).
- **plain vs augmented agent** — plain imports only non-adversarial caps; augmented adds `model-access`,
  which pulls it into the confined tier.
- **host / guest** — host = trusted TCB that mints and mediates; guest = the untrusted component running
  `step()`.
- **POLA / ambient authority / attenuation** — hold no more than the minimum; no authority nameable without
  an explicit grant; narrow each cap to the smallest surface (counts, not neighbours).
- **mediation / revocation** — the host interposing on every use (`ask` → revoke → budget → caveats →
  backend, fail-closed); revocation makes a live handle refuse.
- **model-access seam** — the one added import; backend lives only behind a host-owned `model` resource,
  reachable only via mediated `ask()`; reply is data, not authority.
- **SES / `lockdown` / `harden` / StarlingMonkey / Wizer pre-init** — Secure ECMAScript; `lockdown()`
  freezes a realm's intrinsics, `harden()` freezes an object into a tamper-proof handle; StarlingMonkey is
  the JS engine componentize-js embeds; Wizer pre-init is its ahead-of-time instantiation (imported
  functions may not be called during it — hence lazy guest construction).
- **componentize / `jco` / `wasm-tools`** — `jco componentize` turns JS into a component; `jco transpile`
  turns a component into a node-runnable bundle; `wasm-tools validate` checks world-binding.
- **deny-probe** — a guest that *attempts* escapes to show the boundary **denies**; RB1 ran it in-component
  and it PASSED.
- **blast radius** — a compromised guest's max reach: its own linear memory.
- **Route-C / Route-W** — Route-W = the WASM-component path (baseline); Route-C = native + OS sandbox
  (unblocked only after the Rust + C Route-W baselines).
- **Layer A / B / C** — SES in-realm / the WASM sandbox (+ wasmtime limits) / the OS sandbox (netns / bwrap
  / cgroup / NoNewPrivs), mandatory in production.
- **fuel / `StoreLimits`** — wasmtime's CPU (fuel) and memory bounds; the resource confinement the import
  surface does not provide.
- **T6 / host-as-TCB** — the two permanent residuals ⛔: exfiltration through the one LLM endpoint
  (bounded, never closed); and the host as trust root (mis-wiring is a named failure mode).

## Sources & further reading  ✅ {#W17}
<!-- dial: D=Core — render per audience-profiles.md; do not add facts not in SKELETON W17 -->
<!-- canonical facts to project:

-->

**The contract and the tree — start here.**
[`../../../wit/baseagent-abm.wit`](../../../wit/baseagent-abm.wit); the [`../../../wasm/`](../../../wasm/)
tree — [`README.md`](../../../wasm/README.md),
[`boundary-evidence.md`](../../../wasm/boundary-evidence.md), `host/`, `harness/`, `ccpp/`, `rust/`,
`endojs/`, `bench/`, `scripts/`, `wasm-artifacts/`. Each guest's build steps live in its `BUILD.md`.

**The design spine** ([`../../../Projects/CapabilityArchitecture/`](../../../Projects/CapabilityArchitecture/)):
doc **04** WASM metalanguage (W1–W2, W4, W9); **05** SES–WASM composition (W10); **08** language ports
(W3, W6); **10** handle equivalence (W6); **12** XS/wasm-SES engine (W10); **16** wasm-baseline metaplan
(W7, W15); **03** architecture spec / threat model (W1, W12, W13).

**Evidence records.**
[`../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md`](../../../Projects/CapabilityArchitecture/development/G-validation-evidence.md)
(Route-W validation; §F3 AFFIRMED; **RB1 PASS**); [`../../../serve/deploy/`](../../../serve/deploy/) —
`component-host/`, `wt-limits/`, `linux-e2e/`, `denyprobe/` (`denyprobe-verdict.json`); the residual specs
[`../../../docs/specs/t6-bounding.spec.md`](../../../docs/specs/t6-bounding.spec.md),
[`../../../docs/specs/host-tcb-hardening.spec.md`](../../../docs/specs/host-tcb-hardening.spec.md);
[`../../../docs/residuals-register.md`](../../../docs/residuals-register.md) +
[`../../../scripts/check_no_closed_residual.py`](../../../scripts/check_no_closed_residual.py).

**The complete picture** is Edition R ([`../reference/`](../reference/)) — every section at Full depth with
ABI detail this edition abbreviates. **The companion handbook**
[`../../baseAgentForBeginners/`](../../baseAgentForBeginners/) covers the non-WASM foundations (ABM, the
base agent, endowment, the three models). This handbook is the authority for WASM-specific facts.
