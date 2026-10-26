# The augmented tier

An agent becomes **augmented** when its endowment includes a `model` capability: in Python an `Augmentation` such as
`ModelAccess`, in Endo.js a capability marked with `markAugmentation()`. Everything about the LLM lives in the
[`augment`](api-reference/augment.md) package, which is built on the core without modifying it.

## The pieces

| Piece | Role |
|---|---|
| [`CapabilityManager`](api-reference/augment.md#capabilitymanager) | The **sole holder** of the model backend and the single site where every call is mediated: revocation, per-agent budget, caveats, call accounting. |
| [`ModelAccess`](api-reference/augment.md#modelaccess) | The handle an augmented agent holds: `ask(prompt)`, bound to one agent id and its budget. It holds no backend reference. |
| [`Ask`](api-reference/augment.md#ask) / [`AskError`](api-reference/augment.md#askerror) | The result of a call: a value, or an error of kind `rate-limited`, `refused` or `backend-unavailable`. An error is a value, not an exception. |
| [`Caveat`](api-reference/augment.md#caveat), [`CaveatSet`](api-reference/augment.md#caveatset) | Attenuation as data, over a pinned, finite vocabulary (`max_calls`, `max_prompt_len`, `prompt_prefix`, `deny_substring`, `expires_after_tick`). Unknown operations are denied. |
| [The decision protocol](api-reference/augment-llm-choice.md) | `request_choice` and `request_value` ask for a choice or a bounded value. By default an unusable reply or a refused call falls back to the caller's deterministic default; with `on_unusable=NO_QUOTE`, nothing is substituted and the decision is recorded as none. |
| [`augment.sealed`](api-reference/augment-sealed.md) | The recipe for calling a model reproducibly: freeze the profile, build a sealed backend, check the uniformity manifest. `ScriptedBackend` is the test backend: no network and no key. |
| [`augment.gateway_client`](api-reference/augment-gateway-client.md) | The client side of the shared LLM gateway protocol, v1. |

## An augmented agent

```python
--8<-- "docs_src/snippets/augmented_agent.py"
```

Output:

```text
[('cheese', 'llm'), ('bread', 'default'), ('bread', 'default')]
calls: 2 remaining budget: 0
```

The model chose index 2 on the first tick. On the second, its reply could not be parsed, so the agent's default rule
decided. On the third, the budget of two calls was spent, so the manager refused the call before it reached the
backend, and the default decided again. In every case, the agent kept running.

## What the manager guarantees

- **Complete mediation.** Every `ask` goes through the manager, which checks before it calls.
- **Call-time revocation.** `revoke(agent_id)` takes effect on that agent's next call, which then fails closed.
- **Budgets.** Past its granted call cap, an agent's `ask` returns `rate-limited` and never reaches the backend.
- **Confused-deputy safety.** A handle is bound to one agent id, so one agent's handle cannot spend another's budget.
  This is one defence, a design property shown by tests, not a proof ([Security model](security-model.md)).
- **Monotonic attenuation.** `handle.attenuate(*caveats)` returns a strictly narrower handle; nothing widens it.

In Python these are enforced by the manager's logic, and a hostile agent could reach past its handle by reflection.
The boundary that makes the backend unreachable is the operator's confinement layer: an SES compartment, a WebAssembly
component, or an OS sandbox around a Goose process.

## Not covered by the API promise

The backends themselves (`augment.backends.*`), `augmented_goose_backend`, and live model calls are outside the public
surface. See [Stability](stability.md).
