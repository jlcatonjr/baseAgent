# The shared LLM gateway's client protocol, v1 (`baseagent-gateway/v1`)

- **Status:** 0.2, documented API (plan item T2-8; API request `docs/specs/baseagent-api-0.2.request.md`, §2 row 5).
  The gateway itself is plan item T4-9: `serve/llm_gateway.py` (operator guide `docs/operator/gateway-0.2.md`). This
  document fixes what a client sends and receives.
- **Placement:** decision D25, after `@security`'s review
  (`docs/reviews/llm-gateway-placement-2026-10-12.security-review.md`): one Python process on a Unix-domain socket.
- **Python client:** `augment.gateway_client` (`GatewayClient`, and the pure encoders `encode_request`,
  `validate_request`, `encode_reply`, `decode_reply`, `prompt_sha256`).
- **The server conditions** 1–9 of `@security`'s placement review are met by `serve/llm_gateway.py` (T4-9) and tested
  one by one in `tests/test_llm_gateway.py`; condition 10 (the Wasm host holds a session handle, never a key) follows
  from this protocol and still needs the host's forwarding code. The gateway is not a boundary by itself: the review's
  residual risks stand (`serve/README.md`). This document and `augment.gateway_client` fix the wire format and the
  client side.
- **Clients:** the language ports and the Wasm component's host (decisions D5, D8, D10). A Wasm guest never speaks
  this protocol: it calls the `model-access` WIT import, and its host forwards the call (review, "Wasm guest").

## 1. Transport

- An `AF_UNIX`, `SOCK_STREAM` socket. There is no TCP listener (review condition 1). The socket's directory has
  mode 0700 and the socket mode 0600; the gateway checks each connection's peer credentials (condition 2). Both are
  the gateway's duties; a client only connects to the path it was given.
- **One request per connection.** The client connects, writes one request line, may half-close its write side, and
  reads one reply line. The gateway then closes the connection.
- A **line** is compact UTF-8 JSON followed by one `\n` (JSON's own encoding never puts a raw newline inside).
- Limits: a request line is at most 262,144 bytes (`MAX_REQUEST_BYTES`), a reply line at most 1,048,576 bytes
  (`MAX_REPLY_BYTES`). The gateway sets its own request limit (condition 8) and may refuse below this one.

## 2. Request (a closed shape, review condition 3)

Exactly these five keys; any other key, or a missing one, is refused:

| Key | Type | Meaning |
|---|---|---|
| `session` | non-empty string, at most 512 characters | the opaque session handle the gateway issued for this run (condition 4) |
| `aid` | non-negative integer, or non-empty string of at most 128 characters | the agent (trader) id; one attenuated `ModelAccess` per agent within the session |
| `oid` | as `aid` | the opportunity (decision) id, which the gateway journals before the call (condition 5) |
| `ps` | 64 lowercase hex characters | the SHA-256 of `prompt`'s UTF-8 bytes; it must match |
| `prompt` | string | the prompt text |

A client cannot name a backend, a model, an endpoint, a key or a sampling setting: those are fixed by the session's
sealed backend, which the gateway built from a frozen profile (`augment.sealed`). Example (one line on the wire;
`ps` and `prompt` abbreviated here):

```json
{"session":"s-7f3a","aid":3,"oid":41,"ps":"9b74c9897bac770ffc029102a200c5de...","prompt":"You are a buyer..."}
```

## 3. Reply

Mirrors the WIT `result<string, ask-error>` (`wit/baseagent-abm.wit`) and `augment.Ask`:

```json
{"ok":true,"value":"7","meta":{"tokens_in":120,"params_digest":"..."}}
{"ok":false,"error":{"kind":"rate-limited","reason":""}}
```

- `ok: true`: exactly `ok`, `value` (string) and `meta` (an object of call metadata, or `null`). `meta` is data about
  the call and confers no authority; it never carries a key (condition 9).
- `ok: false`: exactly `ok` and `error`, where `error` is exactly `kind` and `reason` (string). `kind` is one of
  `rate-limited` (refused before the provider: budget or call cap; not billed), `refused` (revoked, a caveat, a
  closed-shape violation, an unknown session) and `backend-unavailable` (the provider was reached and failed; possibly
  billed).
- Anything else is a protocol error.

## 4. Client behaviour (`augment.gateway_client.GatewayClient`)

- `GatewayClient(path, session, timeout=120.0).ask(aid, oid, ps, text) -> Ask`: the signature of the production
  layer's model clients (`baseagent.production.decider`), so a run's decider can use the gateway in place of an
  in-process `MediatedClient`.
- **Before connecting**, the client checks that the socket's directory exists, is a real directory (not a symbolic
  link), is owned by the current user and has mode 0700 (`check_socket_directory`; `@security`'s T4-9 follow-up). If
  not, nothing is sent and `ask` returns `Ask.err(backend-unavailable, "gateway: UnsafeSocketDirectory")`.
- A request the client would send malformed (bad `ps`, bad id, extra key) raises `GatewayProtocolError` **before**
  anything is sent.
- A connection failure, a timeout, a reply over the limit, an unterminated or malformed reply each return
  `Ask.err(backend-unavailable, "gateway: <failure class>")`: the outcome of the call is unknown, so it is treated as
  possibly billed. The reason names the failure class only.
- The client holds only the session handle, a bearer credential: it is never in `repr`. It holds no key and no backend.

## 5. What this document does not settle (the gateway's side, T4-9)

The gateway's own behaviour beyond the wire format: issuing and revoking sessions (condition 4), journalling before
every call (5), keeping replay separate from live (6), CI exposure (7), configured limits (8) and key custody (9). They
are the review's conditions; `serve/llm_gateway.py` implements them and `tests/test_llm_gateway.py` checks them
(`docs/operator/gateway-0.2.md` maps each condition to its test).
