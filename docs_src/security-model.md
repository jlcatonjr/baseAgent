# Security model

baseAgent's one rule is that an agent can reach only what its model granted it. This page says what that rule
protects against, which layer enforces each part, what tests show it, and what it does not protect against.

## Where the ideas come from

The *capability* comes from Dennis and Van Horn (1966)<!-- cite:DennisVanHorn1966 -->: in later object-capability
terms, a reference that both designates a resource and carries the right to use it. Saltzer and Schroeder
(1975)<!-- cite:SaltzerSchroeder1975 --> stated the principle of *least privilege*: every program and every user
should operate with the least set of privileges necessary to complete the job. Miller
(2006)<!-- cite:Miller2006 --> develops the object-capability model and the principle of least *authority* (POLA),
which also counts what a holder can bring about through the objects it can reach, not only its own permissions.
Hardy (1988)<!-- cite:Hardy1988 --> describes the *confused deputy*: a program that holds authority from two sources
and cannot tell which one it is exercising when it acts for a client.

In baseAgent an agent's capabilities are its endowment, minted by the model (the authority root) and passed to the
agent at construction. Nothing global gives an agent more. See [Architecture](architecture.md) and
[Concepts](concepts.md).

## What each layer enforces

| Property | Enforced by | Strength | Shown by |
|---|---|---|---|
| An agent reaches only its granted capabilities | `Endowment.get` / `agent.cap(name)` raise `CapabilityError` for anything else | Python: the object graph, which code can reach around by reflection; and one exception in the graph itself: a `LocaleView` minted without `expose` returns neighbour objects whose endowments are reachable (deprecated; facets in 2.0; see [Stability](stability.md)). Endo.js: closures, `harden()`ed after SES `lockdown()`; the explorer falls back, unhardened, if SES fails to load, and says so | `tests/test_core.py`; the explorer's Endowments view (frozen under SES, checked by `tests/e2e/api_site_e2e.mjs`) |
| A locale's reach is fixed when it is minted | `LocaleView` (Python, Endo.js); the C, C++, Rust and Julia ports in their own idiom | Python and Endo.js: the view's code. Rust: `Result` types. C: return codes, an API contract only. C++ and Julia: exceptions | `tests/test_space_reach.py`, `tests/test_port_reach_{c,cpp,rust,julia}.py` |
| Neighbours are seen as values, not objects | `expose=` facets (opt-in in 1.1, the default in 2.0) | The facet copies values at the call | `tests/test_neighbour_facets.py` |
| A grant only grows by an explicit act | `Endowment.augmented()` refuses a name already held; `replaced()` is the explicit swap | Logic in the core | `tests/test_core.py` (`test_augmentation_refuses_an_existing_name`, `test_replaced_swaps_only_held_names`) |
| An LLM-augmented agent never holds the backend | `augment.CapabilityManager`, the only holder; the agent holds a `ModelAccess` handle | Logic in the manager: complete mediation, call-time revocation, budgets, caveats | `tests/test_augment.py`, `tests/test_augment_edge.py`, `tests/test_caveat.py` |
| A handle acts only on its own agent's grant (attribution: one defence against a confused deputy) | Each handle is bound to one agent id and its budget | Logic in the manager | `tests/test_augment.py` (`test_confused_deputy_one_handle_cannot_spend_anothers_budget`) |
| Revocation takes effect on the next call and fails closed; caveats only narrow a handle | `CapabilityManager.revoke`; `ModelAccess.attenuate` | Logic in the manager | `tests/test_augment.py` (`test_call_time_revocation_is_immediate_and_fail_closed`), `tests/test_augment_edge.py` (`test_shared_delegated_token_revokes_all_holders`), `tests/test_caveat.py` (`test_attenuation_is_monotonic_narrowing`) |
| An augmented agent never sees neighbour objects | An endowment refuses an augmentation together with a `LocaleView` minted without `expose`. Python: an `Augmentation` instance. Endo.js: a capability marked with `markAugmentation()` before it is hardened (a mark can only add a refusal; a wrapper must be marked again) | Logic in each core | `tests/test_neighbour_facets.py` (`test_endowment_refuses_augmentation_with_object_view`), `tests/test_endojs_augmentation_view.py` |
| A WebAssembly guest's requests are checked | The host checks every move, read and market post before it reaches the world, and counts refusals | Host-side validation in JavaScript. The guest's isolation is the WebAssembly sandbox's (V8 in-session; shown under wasmtime 48 in `serve/deploy/component-host/`), not this test's | `tests/test_wasm_host_boundary.py`; the harness's backend-unreachable check (`wasm/boundary-evidence.md`), which shows the host is wired correctly, not that a sandbox enforces it |

Confused-deputy safety is a design property, shown by the named tests, not proven. The revocable handle follows the
caretaker pattern Miller (2006) describes (§9.3).

## The confinement layers

The library's checks are logic; what makes them unforgeable is a layer around the agent, named as in the capability
architecture (`augment/README.md`, "Honest ceiling"):

- **Layer A**: the agent as an SES `Compartment` (Endo.js), with no ambient authority.
- **Layer B**: the agent's code as a WebAssembly component; the backend is not in its instance.
- **Layer C**: the agent's process confined by the operating system (`serve/deploy/confine-run.sh`).

A plain agent needs none of them; an augmented agent whose model may be adversarial needs at least one.

## What it does not protect against

- **Code in the same Python process.** In Python, least authority is discipline plus trust: a test shows reflection
  reaching a handle's backend (`tests/test_augment.py`, `test_honest_ceiling_reflection_can_reach_backend_in_python`).
  The boundary that makes the backend unreachable is outside the library: an SES compartment, a WebAssembly component,
  or an OS sandbox around the process (`augment/README.md`, "Honest ceiling"; [Stability](stability.md)).
- **Plain agents are not confined.** A plain agent holds no LLM capability, so nothing mediates it: that is what
  keeps it fast. Its limit is its endowment, not a sandbox.
- **Side channels and resources.** Timing, memory and CPU exhaustion are not part of the capability rules.
- **The C port's bounds are a contract.** A C caller that ignores a refusal's return code is not stopped by the
  library.
- **Confinement strength is measured where it is built.** The WebAssembly components and the OS sandbox are built and
  run on the operator's machine; what has been measured is in `wasm/boundary-evidence.md`, and the OS launcher
  `serve/deploy/confine-run.sh` (kept byte-identical to agentteams', `tests/test_confine_run_parity.py`) is recorded
  as enforcement-verified on Linux, with seccomp and Landlock not yet added (`augment/README.md`, Layer C). This page
  claims no more than those show.
- **Exfiltration through the model, and the host.** Whatever an agent puts in a prompt reaches the LLM endpoint
  and whoever runs it, and the host that runs a guest is trusted; `wasm/boundary-evidence.md` records both as permanent limits, and the
  boundary as not making baseAgent production-ready on its own.

[Known limitations](known-limitations.md) lists the rest of what is not done.

## References

--8<-- "docs_src/reference/_generated/security-model-references.md"
