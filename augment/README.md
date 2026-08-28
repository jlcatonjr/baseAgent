# augment — the augmented-agent tier (Track C, logic layer)

The runnable reference for baseAgent's **augmented / confined tier**: a plain OOP agent becomes
*augmented* the moment its endowment includes the `model` (`ask-the-model`) capability, and every
call on that capability is mediated at a single enforcement site. This is Track C of the development
metaplan (`../Projects/CapabilityArchitecture/15-development-metaplan.md`) and doc 01 §4 / doc 03
§4.B.1 made runnable — **built on the frozen `baseagent/` core without editing it**, which is itself
the proof of T-A4 (augmentation adds a capability, it does not change the base class).

## What it is

| Piece | Role |
|---|---|
| `CapabilityManager` (`manager.py`) | the **sole importer** of the model backend; the single site every `ask` is mediated at; holds revocation set + per-agent budget + call accounting |
| `ModelAccess` | the attenuated, unforgeable `ask-the-model` handle an augmented agent holds — one method (`ask`), no backend reference, bound to one `agent_id` |
| `Ask` / `AskError` | mirror the WIT `result<string, ask-error>` (`rate-limited` / `refused` / `backend-unavailable`) so the surface is identical across ports |
| `example.py` | a runnable `AugmentedMover` that delegates its decision to the model and fails safe |

## The five invariants it enforces (all demonstrated in-session)

`python3 augment/example.py` and `pytest tests/test_augment.py` (7 passed) show:

1. **Augmentation without base change** — an augmented agent is the same `Agent`; its endowment is a
   plain agent's plus exactly `{model}`. A plain agent cannot even *name* the model cap.
2. **Complete mediation (verify-before-trust)** — the agent never holds the backend; every `ask`
   routes back through the manager, which checks *before* it calls.
3. **Call-time revocation, fail-closed** — `revoke(id)` is read on the next call; a revoked agent's
   `ask` degrades to its default action.
4. **Budget attenuation** — past the granted call cap, `ask` returns `rate-limited` and never
   reaches the backend.
5. **Confused-deputy safety** — a handle is bound to one `agent_id`; agent B's handle cannot spend
   agent A's budget or borrow A's authority.

## Honest ceiling — what is real here, and what is operator-OOB

**Real and validated in-session:** the enforcement *logic and policy* every confinement layer must
run at the site — mediation ordering, call-time revocation, budget, fail-closed defaults,
per-agent attribution.

**NOT here (operator-OOB):** the *unforgeability* of the boundary. In Python this mediation is
discipline — `test_augment.py` includes a test that *demonstrates* reflection reaching
`handle._manager._backend`. The real boundary is the layer stack that puts the backend out of the
agent's reach entirely:

- **Layer A** — the agent as an SES `Compartment` (no ambient authority). *(Endo.js anchor; SES
  `lockdown` authored in `../ports/endojs/harden.mjs`, `npm i ses` blocked in-session.)*
- **Layer B** — the agent's code as a WASM component; the backend is simply not in its instance.
  *(WASM toolchain blocked in-session.)*
- **Layer C** — the Goose/native process confined outside-in (macOS Seatbelt / Linux
  seccomp-Landlock). *(Sandbox blocks the profile build.)*

Those layers are gated on **Track G** empirical evidence (running the confinement prototypes), which
the live sandbox blocks. This module is the piece that *did not* need them to be real — and the
honest map of the piece that still does.

## Run

```bash
python3 augment/example.py               # the five-invariant demonstration
python3 -m pytest -q tests/test_augment.py   # 7 passed
```
