# Part V — Reference matter

## Glossary {#S10}

Quick definitions; the fuller glossary is [Reference S10](../reference/part-v-reference-matter.md#S10).

- **POLA** — Principle of Least Authority: grant exactly the authority needed, no more.
- **Capability** — a scoped, unforgeable handle to one sliver of authority (`cap("census")`).
- **Endowment** — the set of capabilities a `Model` grants an agent at construction; the agent's whole
  reachable world. `endow(**caps)`, `augmented(**more)`.
- **Attenuation** — exposing only the minimum on a handle (counts not neighbours). Monotonic.
- **Authority root** — the `Model`; it mints and hands down every capability.
- **Augmentation** — adding `model-access` to an endowment; makes an agent LLM-augmented (confined tier).
- **Plain vs augmented agent** — plain = trusted, no `model-access`, fast; augmented = holds it,
  assumed adversarial.
- **SES / `lockdown()` / `harden()`** — hardened JS; freezes intrinsics + a capability into a
  tamper-proof ocap handle.
- **WIT / Component Model / world / resource / accessor** — the WASM interface layer: typed
  imports/exports, host-owned handles (`resource`), host-minted accessors, and `plain-agent` vs
  `augmented-agent` worlds.
- **Caveat** — a typed predicate carried as data with a capability, checked per call (enforcement ✅
  built; portable token engine ⚙).
- **Mediation** — routing every use of an adversarial capability through a trusted checkpoint
  (`CapabilityManager`).
- **Route-C / Route-W** — a native language enters via the C-ABI seam (Route-C) or compiled to a WASM
  component (Route-W).

## Sources & further reading {#S11}

- **Code you'll read first:** `baseagent/agent.py`, `capability.py`, `model.py`; the models under
  `baseagent/`; `tests/` (46 tests).
- **The confined/augmented tier:** `augment/manager.py` (mediation), `augment/caveat.py` (caveats);
  `ports/endojs/` (SES); `wasm/` + `wasm/scripts/build-*.sh` (components); `wasm/bench/` (the S7 battery).
- **Contracts:** `wit/baseagent-abm.wit`; `viz/trace-schema.md`. **Live:** `viz/`.
- **Design docs:** `Projects/CapabilityArchitecture/` — 01 (agent model), 03 (architecture), 04 (wasm),
  05 (SES-in-wasm), 06/07/13 (policy/caveat, ⚙), 08 (ports); `development/G-validation-evidence.md`.
- **Complete account:** the [Reference edition](../reference/). Consolidated provenance:
  [`../SOURCES.md`](../SOURCES.md).
