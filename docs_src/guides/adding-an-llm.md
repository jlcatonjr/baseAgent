# Adding an LLM

An LLM is one more capability in an agent's endowment, `model`, minted by a `CapabilityManager`.
[The augmented tier](../augmented-tier.md) introduces the pieces and what the manager guarantees; this guide shows how
to use them in a model, and how to test it with no network.

## Grant, budget and revoke

The model creates one `CapabilityManager(backend)`, which is the only object holding the backend. For each augmented
agent it calls `manager.grant(agent_id, budget=..., caveats=...)` and puts the returned `ModelAccess` in the agent's
endowment under `model`. The handle has `ask(prompt)`, which returns an `Ask`: a value, or an `AskError` value. It
never raises into the agent.

Each `ask` is checked in this order before the backend is called: revocation, then the budget, then the caveats.

| Outcome | Error kind | Counted by `denials_by_kind` as |
|---|---|---|
| `manager.revoke(agent_id)` was called | `refused` ("capability revoked") | `revoked` |
| the budget is spent | `rate-limited` | `rate-limited` |
| a caveat fails | `refused` (the caveat named) | `refused` |
| the backend raised | `backend-unavailable` | `backend-unavailable` |

A successful call decrements the budget and is counted by `calls_by(agent_id)`; a denied one does neither.
`remaining_budget(agent_id)` reads what is left. Without a budget, a grant is unlimited unless the manager was given a
`default_budget`.

## Caveats

A caveat is data from a fixed vocabulary in `augment/caveat.py`: `max_prompt_len(n)`, `prompt_prefix(s)`,
`deny_substring(s)`, `expires_after_tick(t)` and `max_calls(n)`. All caveats in a set must pass, and an operation outside
the vocabulary is denied. `handle.attenuate(*caveats)` returns a new handle with the extra caveats; nothing removes one.
`expires_after_tick` compares with the tick the model last passed to `manager.set_tick(tick)`.

## Asking for a decision

Do not parse replies yourself. The decision protocol in `augment/llm_choice.py` hands the model a legal, finite set and
parses the reply strictly: the whole reply, or its first whitespace-separated token, must be an integer.

- `request_choice(model_cap, options, describe=..., default=...)` asks for an index into `options`.
- `request_value(model_cap, lo, hi, default=...)` asks for an integer in `[lo, hi]`. An out-of-range reply falls back
  unless you pass `clamp=True`, which marks the result with reason `"clamped"`.

Both return a `Choice(value, index, decided_by, reason)`. What happens to an unusable reply depends on `on_unusable`,
which `request_choice` offers:

| Mode | Unusable reply or refused call | Use when |
|---|---|---|
| `SUBSTITUTE` (the default) | `value` is `default()`, `decided_by` is `"default"` | the agent must always act |
| `NO_QUOTE` | `value` is `None`, `decided_by` is `"none"`, `reason` says why | the failure rate is part of what you measure |

With `NO_QUOTE`, `reason` is `"empty"`, `"out_of_range"` or `"unparseable"`, or the mediated error kind, or
`"exception"`. Substituting a rule-based default there would mix the rule's behaviour into the LLM treatment.

## Testing with `ScriptedBackend`

`augment.sealed.ScriptedBackend(script)` answers from a list of replies, in order, or from a function of the prompt. It
makes no network call and needs no key. An `Exception` in the list is raised for that call, an exhausted script raises
`RuntimeError`, and `backend.prompts` records every prompt it received.

```python
--8<-- "docs_src/snippets/guides/llm_capability.py"
```

Output:

```text
Choice(value='east', index=1, decided_by='llm', reason='ok')
Choice(value='south', index=None, decided_by='default', reason='unparseable-or-refused')
Choice(value=None, index=None, decided_by='none', reason='unparseable')
AskError(refused: caveat-failed:deny_substring['password'])
Choice(value=10, index=None, decided_by='default', reason='out-of-range')
Choice(value=7, index=None, decided_by='llm', reason='ok')
AskError(rate-limited)
calls: 5 denials: {'refused': 1, 'rate-limited': 1}
Choice(value=None, index=None, decided_by='none', reason='refused')
prompts the backend saw: 5
ValueError: an endowment holding an augmentation cannot hold a LocaleView that returns neighbour objects ('locale'); mint it with expose=(...)
Endowment(locale, model)
```

The backend saw five prompts: the caveat refusal, the budget refusal and the revoked agent's call never reached it.

## An augmented agent sees neighbours only as facets

`ModelAccess` is an `Augmentation`. An `Endowment` that holds one refuses, with `ValueError`, any `LocaleView` minted
without `expose`, because that view returns neighbour objects whose capabilities the agent could then reach. The last
two lines of the output show the refusal and the accepted facet view. Give augmented agents a census or a facet view
from the start.

## Calling a real model reproducibly

`augment.sealed` documents the recipe a study follows, in order:

1. Freeze the model profile with `freeze_profile(profile)` and record `profile_sha256(profile)` with the study.
2. Build the backend with `sealed_backend(profile, kind="chat")`. It raises `ProfileMismatch` before any call if the
   profile, the request it would send and the pinned endpoint disagree.
3. Check the uniformity manifest once at setup with `check_manifest(manifest, approved_policy_sha256=...)`, which
   returns `{"ok", "failures", "entries"}`.
4. Assert each session with `assert_session(backend, manifest, model, condition, run_seed=...)`, which raises
   `UniformityError` when the backend's digests differ.
5. Hand the backend to one `CapabilityManager` and grant each augmented agent its own handle.

The module reads and stores no key. In a CI run (`CI` set to a value other than empty, `0`, `false` or `no`),
`sealed_backend` refuses to build a backend on the network transport. The manifest can also be checked from the shell
with `python -m baseagent.checks.manifest`; see [Reproducibility](reproducibility.md#check-runners).

## The gateway client

The shared LLM gateway is one Python process on a Unix-domain socket; its clients are the language ports and the
WebAssembly component's host. `augment.gateway_client.GatewayClient(path, session).ask(aid, oid, ps, text)` sends one
request per connection and returns an `Ask`. The request has exactly five keys (`session`, `aid`, `oid`, `ps`,
`prompt`), so a client cannot name a backend, model, endpoint, key or sampling setting. Before connecting, the client
checks that the socket's directory is owned by the current user with mode 0700. The client holds only the session
handle, which never appears in its `repr`. The wire format is in `docs/specs/gateway-client-protocol.md`.
