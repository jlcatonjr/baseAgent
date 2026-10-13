# Running the shared LLM gateway (0.2)

Plan item T4-9; decision D25. The gateway is one Python process on a Unix-domain socket. It speaks the client protocol
v1 (`docs/specs/gateway-client-protocol.md`) to the language ports and to the Wasm component's host. It is the only
process that loads a provider key. The code is `serve/llm_gateway.py`, run from a checkout; it is not packaged.

Read the placement review first: `docs/reviews/llm-gateway-placement-2026-10-12.security-review.md`. Its residual risks
still apply. A socket separates users, not processes of one user. T6 (exfiltration through the prompt) is bounded,
never closed. The journal is unsigned.

**Clearance.** Provisioning a real key and pointing a live session at a provider are operator steps outside this
document. Each needs its own `@security` clearance (C-5). Everything below can be run offline with `scripted`
sessions.

## 1. Configuration

The gateway takes one JSON file and nothing else (`serve/gateway_config.py` checks it). Its shape is closed: an
unknown key is refused, and **every limit must be set** (no limit has a default). Relative paths are resolved against
the file's directory. The file must be owned by the gateway's uid and not writable by group or others, or the gateway
does not start: whoever can write it chooses the sessions, the limits and the secret ids.

```json
{
  "socket_dir": "run/gw",
  "socket_name": "gateway.sock",
  "state_db": "state/gateway.sqlite",
  "journal": "state/gateway.journal.jsonl",
  "allowed_uid": 501,
  "limits": {
    "run_call_cap": 2000,
    "spend_ceiling_microusd": 5000000,
    "call_cost_microusd": 2000,
    "concurrency": 8,
    "max_request_bytes": 65536,
    "timeout_s": 60
  },
  "secrets": {"provider": "systemd-creds", "directory": "/run/credentials/baseagent-gateway.service"},
  "sessions": [
    {"name": "cohort-a", "handle_sha256": "<64 hex>", "mode": "live",
     "budget": 1000, "agent_budget": 40, "caveats": {"max_prompt_len": 20000},
     "backend": {"kind": "sealed", "profile": "profiles/cohort-a.json", "backend_kind": "chat",
                 "secret_id": "openrouter"}},
    {"name": "cohort-a-replay", "handle_sha256": "<64 hex>", "mode": "replay",
     "recording": {"journal": "state/gateway.journal.jsonl", "session": "cohort-a"}}
  ]
}
```

| Key | Meaning |
|---|---|
| `socket_dir` | Created with mode 0700 if it is missing. If it exists, it must be a real directory (not a symbolic link) owned by the gateway's uid with mode 0700, or the gateway does not start. |
| `allowed_uid` | The only peer uid accepted. Run the clients under this uid. |
| `limits.run_call_cap` | Calls across all sessions of this gateway's state. |
| `limits.spend_ceiling_microusd` | Global spend ceiling. Each call reserves `call_cost_microusd` before it is made. After the call, the provider's reported `cost` (in USD, from the reply's metadata) replaces the reservation. |
| `limits.call_cost_microusd` | **Set it to at least the worst-case cost of one call** under the session profile's `max_tokens`: (prompt tokens at `max_request_bytes`) × input price + `max_tokens` × output price. The reservation is the ceiling's only guard before a call. A reply that reports no cost is counted at this value, and the gateway logs it as a `spend undercount` warning and audits it (`spend-undercount`). |
| `limits.concurrency` | Connections served at once. Any connection beyond it gets `rate-limited`. |
| `limits.max_request_bytes` | The request line limit, at most the protocol's 262,144. |
| `limits.timeout_s` | The backend timeout (`serve/limits.py` `TimeoutBackend`). It is also one total deadline for reading a request, so a client that sends a byte at a time cannot hold a concurrency slot. |
| `state_db`, `journal` | Their directories are created with mode 0700 if missing. `serve` and `revoke` run under umask 077, so the database, its `-wal`/`-shm`/`-journal` files and the journal are private to the gateway's uid. |
| `sessions[].handle_sha256` | The SHA-256 of the session handle, never the handle itself. |
| `sessions[].budget` | The session's total calls. |
| `sessions[].agent_budget` | Each agent's own `ModelAccess` budget. |
| `sessions[].caveats` | `max_prompt_len` (required), and optionally `deny_substring` (a list) and `prompt_prefix`. |
| `backend.kind` | `sealed` (the frozen-profile backend of `augment.sealed`; the key is named by `secret_id`, loaded through `serve/secrets_providers.py`'s `SystemdCredsProvider`) or `scripted` (`replies`, optional `meta`: offline dry runs and tests only). |
| `mode: replay` | A session with no backend at all. It answers only from a recorded gateway journal, keyed by (aid, oid, prompt hash). A request with no recording is refused. |

The configuration names secret ids only. A key is never a configuration value or a command-line argument.

## 2. Commands

```bash
python -m serve.llm_gateway new-handle                       # prints {"handle": ..., "handle_sha256": ...}
python -m serve.llm_gateway serve  --config gateway.json     # serves until SIGTERM / Ctrl-C
python -m serve.llm_gateway revoke --config gateway.json --session cohort-a [--aid 7]
```

- **`new-handle`:** put `handle_sha256` in the configuration. Give `handle` to the run's driver or Wasm host only, by
  a file of mode 0600. The handle is a bearer credential: it works for whoever holds it until it is revoked or its
  budget is spent.
- **`revoke`:** writes the revocation to the state database. A running gateway reads it on its next request, and it
  survives a restart. `--aid` revokes one agent; digits are read as an integer id.
- **A client:** `augment.gateway_client.GatewayClient(socket_path, handle).ask(aid, oid, ps, prompt)`. Before it
  connects, the client checks the socket directory's owner and mode.

## 3. The review's conditions, and their tests

All tests are in `tests/test_llm_gateway.py`. They are offline and use scripted backends only. The sealed OpenRouter
backend is never constructed, and no real key is read.

| # | Condition | How the gateway meets it | Test(s) |
|---|---|---|---|
| 1 | No TCP listener; 0700 directory, 0600 socket | binds only `AF_UNIX` with umask 0177, then `chmod 0600`; refuses an unsafe directory | `test_c1_socket_dir_0700_socket_0600_unix_only`, `test_c1_refuses_an_unsafe_socket_dir`, `test_c1_the_module_never_opens_an_inet_socket`, `lsof` in `test_entry_point_serves_revokes_offline_and_restarts_without_tcp` |
| 2 | Peer credentials; other uids refused; uid and pid audited | `LOCAL_PEERCRED`/`LOCAL_PEERPID` (macOS), `SO_PEERCRED` (Linux); unreadable means refused | `test_c2_peer_credentials_are_read_and_audited`, `test_c2_a_non_matching_uid_is_refused_and_audited` |
| 3 | Closed request shape | `augment.gateway_client.validate_request` on every request | `test_c3_the_closed_shape_is_served`, `test_c3_anything_else_is_refused` |
| 4 | Attenuated handles; finite budget and caveats; durable revocation | a `PersistentCapabilityManager` per session; one `ModelAccess` per agent | `test_c4_one_attenuated_handle_per_agent_with_finite_budget_and_caveats`, `test_c4_budgets_and_caveats_are_required`, `test_c4_budgets_are_finite_and_a_length_caveat_is_required`, `test_c4_revocation_is_durable_across_a_restart` |
| 5 | Journal before every call; refuse if the write fails | a request record is written and `fsync`ed before the call; the receipt follows | `test_c5_the_request_is_on_disk_before_the_backend_is_called`, `test_c5_a_failed_journal_write_refuses_the_call` |
| 6 | Replay never falls through to live | a replay session has no manager and no backend | `test_c6_a_replay_session_never_falls_through_to_live`, `test_c6_a_replay_session_cannot_carry_a_backend` |
| 7 | CI exposure | no sealed backend in a CI run, refused before the key is read | `test_c7_a_ci_run_refuses_the_sealed_backend_before_any_key` |
| 8 | Configured LLM10 limits, each refusing when exhausted | all required in the configuration; counters persist; one total read deadline | `test_c8_every_limit_must_be_set`, `test_c8_one_total_read_deadline_frees_a_trickling_clients_slot`, `test_c8_a_reply_without_a_cost_is_logged_as_an_undercount`, `test_c8_per_session_budget`, `test_c8_run_call_cap_across_sessions`, `test_c8_global_spend_ceiling_uses_the_reported_cost`, `test_c8_counters_survive_a_restart`, `test_c8_concurrency_cap`, `test_c8_request_size_limit`, `test_c8_backend_timeout` |
| 9 | Key custody | the provider is read by secret id; a reply carrying a loaded key is withheld; handles and keys stay out of logs, the journal and the audit ledger | `test_c9_keys_load_only_through_the_provider_and_never_leave`, `test_c9_the_config_cannot_carry_a_key` |
| – | The configuration file and state are private | owner and mode checked on the opened file; umask 077 | `test_a_config_writable_by_group_or_others_is_refused`, `test_a_private_config_is_accepted`, `test_a_config_owned_by_another_uid_is_refused`; modes in `test_entry_point_serves_revokes_offline_and_restarts_without_tcp` |
| 10 | The Wasm host holds a session handle, never a key | the protocol carries no key; the client holds only the handle | `test_c10_a_client_holds_only_a_session_handle`. The Rust host's forwarding is a follow-up (§5). |

## 4. Operating notes

- **Error kinds:**
  - `rate-limited`: session budget, agent budget, run call cap, spend ceiling or concurrency cap. Refused before the
    provider; not billed.
  - `refused`: unknown session, revoked, a caveat, a malformed or oversize request, a peer not allowed, a failed
    journal write, a replay miss.
  - `backend-unavailable`: the provider failed or timed out, a reply was withheld, a receipt could not be written, or
    an internal error occurred. Possibly billed; the reservation stays charged.
- **Journal:** `{"j":"req",...}` before each call, `{"j":"recv",...}` after it, and `gateway-start` records. A torn
  final record is set aside at start (`baseagent.production.journal.recover_journal`). A request without a receipt is
  an attempt of unknown outcome.
- **Audit:** the state database's ledger (tenant `__gateway__`), exported with `AuditSink.export_jsonl()`. Before
  shipping the journal or the audit export anywhere, run `agentteams.scan` over them (review, condition 9).
- **CI:** CI never receives the socket path, a key or network egress. In a CI run the gateway refuses to build a
  `sealed` session.
- **Overshoot:** spend is reserved per call at `call_cost_microusd`. A call whose reported cost is higher can overshoot
  the ceiling by the difference, once per in-flight call; set `call_cost_microusd` to the worst case (§1) to close
  this. A reply with no reported cost is an undercount whenever the true cost exceeds the reservation: watch for the
  `spend undercount` warnings.

## 5. Follow-ups (not in T4-9)

- Port clients for C, Rust, Julia and JS (the protocol is fixed; each port needs its own client and its own conformance
  test against this gateway).
- The Wasm component host (`serve/deploy/component-host`): forward `model-access.ask` over the socket with a session
  handle (condition 10 on the host side).
- A dedicated uid for the gateway (the review's first residual risk), and a systemd unit with `LoadCredential=`.
- A signed journal (accountability beyond host integrity).
