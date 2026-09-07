# 02 — Serve Architecture

**Project:** `Projects/ProductionServingPlane/` (baseAgent P2) · **Author:** Claude (Opus 4.8,
ResearchTeam roles) · **Created:** 2026-09-07
**Grounding discipline:** every baseAgent claim is `[INTERNAL]` with a verified `file:line`.

Producing deliverable; emitted in full.

## 1. What the serve plane is — and what it is not

`serve/` is "the application-tier host reference over the `augment/` logic tier"
(`[INTERNAL]` `serve/__init__.py:1`). The single most important fact about it is stated in its own
README: **"Nothing in `serve/` is a runtime boundary"** (`[INTERNAL]` `serve/README.md:18`),
because every control runs in the same address space as the agent
(`[INTERNAL]` `serve/README.md:18-19`). The README leads with the production-readiness verdict:
"Do not deploy the reference implementation as-is as your safety boundary against untrusted
agents" (`[INTERNAL]` `serve/README.md:3-8`), and points at two bypass tests that pass *on
purpose* — `test_egress_is_bypassable_by_reflection` and
`test_tenants_are_co_resident_not_isolated` (`[INTERNAL]` `serve/README.md:20-23`).

Read precisely, then, the serve plane is **app-tier discipline** — authentication, authorization,
default-deny routing, per-tenant rate limiting, token budgeting, secret brokering, egress
mediation, and a durable audit ledger — every module header of which repeats that it is "not a
boundary" and is bypassable in-process by reflection (e.g. `[INTERNAL]` `serve/gateway.py:3-8`,
`serve/tenancy.py:3-10`, `serve/store.py:9-13`, `serve/limits.py:3-6`, `serve/telemetry.py:3-8`,
`serve/host.py:24-39`). The real boundary is the operator-built runtime (WASM per tenant under an
OS sandbox), documented in component 05. This component describes the discipline layer accurately
and marks exactly where it stops.

## 2. The request path, end to end

A request enters at `RequestGateway.handle(credential, tenant, agent_id, prompt) -> Ask`
(`[INTERNAL]` `serve/gateway.py:201`), "the app-tier request front door" that authenticates
against "a **fake identity provider**" and "**isolates no tenant**"
(`[INTERNAL]` `serve/gateway.py:3-8`). The four gateway stages execute in a fixed order, and every
denial is recorded as a `DenialRecord` and returned as `Ask.err(...)`
(`[INTERNAL]` `serve/gateway.py:26`, `195-199`):

1. **Authentication** (`[INTERNAL]` `serve/gateway.py:204-213`). Calls
   `self._authn.authenticate(credential)`. The `Authenticator` protocol must return `None` rather
   than raise into an anonymous grant (`[INTERNAL]` `serve/gateway.py:62-64`); a raising
   authenticator is caught and denied at stage `"authn"` (`[INTERNAL]` `serve/gateway.py:208-210`),
   and `principal is None` is denied "unknown or invalid credential"
   (`[INTERNAL]` `serve/gateway.py:211-213`). `StaticAuthenticator.register` refuses an empty
   credential (`ValueError("refusing to register an empty credential")`,
   `[INTERNAL]` `serve/gateway.py:77-83`).
2. **Authorization** (`[INTERNAL]` `serve/gateway.py:215-219`). The `AuthorizationPolicy` protocol
   is contractually **default-deny** (`[INTERNAL]` `serve/gateway.py:98`);
   `TableAuthorizationPolicy.permits` checks a tenant-wide wildcard grant first, then the exact
   `(principal, tenant, agent_id)` triple (`[INTERNAL]` `serve/gateway.py:121-124`).
3. **Per-tenant rate limit** (`[INTERNAL]` `serve/gateway.py:221-225`), *before the host is
   reached*. `TenantRateLimiter` keeps a per-tenant token bucket (default capacity 60, refill 1/s)
   and one tenant exhausting its quota does not deny another
   (`[INTERNAL]` `serve/gateway.py:131-132`, `138-149`); a trip returns `AskError.RATE_LIMITED`.
4. **Route** (`[INTERNAL]` `serve/gateway.py:227-233`). `return self._host.serve(tenant, agent_id,
   prompt)`; a `TenantDenied` is caught and denied at stage `"route"`.

Routing lands in `MultiTenantHost.serve(tenant, agent_id, prompt)`, which is simply
`self.host_for(tenant).serve(agent_id, prompt)` (`[INTERNAL]` `serve/tenancy.py:47-48`), raising
`TenantDenied(f"unknown tenant {tenant!r}")` for an unregistered tenant — fail-closed routing
(`[INTERNAL]` `serve/tenancy.py:42-45`, `15-16`).

Inside a tenant, `AppTierHost.serve(agent_id, prompt) -> Ask`
(`[INTERNAL]` `serve/host.py:89-100`) is the per-tenant entry point:

1. **Grant check** — an agent with no minted capability handle is denied
   `AskError.REFUSED, "agent not granted a model capability"` and audited `why="not-granted"`
   (`[INTERNAL]` `serve/host.py:92-95`).
2. **Token budget** — if a `TokenBudget` is configured and `charge` fails, the request is denied
   `AskError.RATE_LIMITED, "token budget exhausted"` and audited `why="token-budget"`
   (`[INTERNAL]` `serve/host.py:96-98`).
3. **Ask** — `return handle.ask(prompt)`; the capability manager records the ask outcome to the
   ledger itself (`[INTERNAL]` `serve/host.py:99-100`).

The gateway itself never touches secrets, telemetry, or the store; those live inside the
per-tenant host reached via `serve` (`[INTERNAL]` `serve/gateway.py:227-233`, and the host wiring
in §4–§6 below). Ordering matters: **gateway-level rate limiting precedes the host**
(`serve/gateway.py:222`), while **token budgeting and secret injection are inside the host**
(`serve/host.py:96`, `host.py:57-65`), and **telemetry export is decoupled** from the synchronous
path (§6).

## 3. The backend pipeline (nesting order)

`AppTierHost.__init__` composes the backend chain so that the mediation scan is outermost and the
credential injection is innermost (`[INTERNAL]` `serve/host.py:57-70`):

```
MediatedBackend( TimeoutBackend( BrokeredBackend( real_backend ) ) )
```

- `BrokeredBackend` is placed **innermost**, downstream of the egress DLP scan, so that a brokered
  credential injected per call is not itself echoed back out through the outbound filter
  (`[INTERNAL]` `serve/host.py:57-61`, `serve/secrets.py:141-143`).
- `TimeoutBackend` bounds the *backend call* latency (default 30 s), not agent compute
  (`[INTERNAL]` `serve/host.py:66-68`, `serve/limits.py:26-31`).
- `MediatedBackend` is outermost so the DLP/size/rate scan sees the prompt first
  (`[INTERNAL]` `serve/host.py:66-68`); its internals are component 03.

The capability manager wrapping this chain is a
`PersistentCapabilityManager(wrapped, self.store, tenant=...)`
(`[INTERNAL]` `serve/host.py:69-70`), and an `AuditSink(self.store, tenant=...)` records grant,
revoke, and ask events (`[INTERNAL]` `serve/host.py:71`; component 04).

## 4. The tenancy / isolation model — honestly scoped

`serve/tenancy.py` is titled, in its own header, **"ISOLATION-BY-STRUCTURE, NOT ISOLATION"**
(`[INTERNAL]` `serve/tenancy.py:3-10`). Each tenant gets its own `CapabilityManager`, backend,
durable state, and quotas, but "reflection crosses tenants" and real isolation would require "one
OS process / WASM instance per tenant" (`[INTERNAL]` `serve/tenancy.py:3-7`).

The structural mechanism is: `MultiTenantHost` holds a `dict` of per-tenant host objects
(`self._hosts`), "holds no shared mutable authority state"
(`[INTERNAL]` `serve/tenancy.py:24-29`), and dispatches by tenant key
(`[INTERNAL]` `serve/tenancy.py:31-48`). `deregister` is idempotent and used by the OP4
`TenantSupervisor` teardown (`[INTERNAL]` `serve/tenancy.py:34-37`) — the seam where the
operator-built per-tenant WASM instances (component 05) attach.

Downstream, separation is carried by a `tenant` **column value**, not separate databases: every
table in `PersistentPolicyStore` has a `tenant` column and every read and write is scoped
`WHERE tenant=?` (`[INTERNAL]` `serve/store.py:40-84`), and a `PersistentCapabilityManager` binds
one `tenant` value at construction (`[INTERNAL]` `serve/store.py:100`, `106-109`). This is
sufficient discipline to prevent *accidental* cross-tenant reads; it is explicitly **not** a
barrier against an in-process adversary using reflection, which is the property
`test_tenants_are_co_resident_not_isolated` demonstrates (`[INTERNAL]` `serve/README.md:21-23`).

Where real isolation lives is stated in the host's `BOUNDARY_NOTE`
(`[INTERNAL]` `serve/host.py:24-39`): each agent in its own WASM instance (Layer B) under an OS
sandbox that denies network by default (Layer C), so the backend is not in the agent's address
space and the only egress is the mediated proxy. That is the operator's build (component 05), and
it is where the WASI principle that a component "starts with no ambient authority and can only do
what the host explicitly grants" (WebAssembly WASI Subgroup 2019) becomes load-bearing rather than
aspirational.

## 5. Durable state — closing the fail-open restart residual

`PersistentPolicyStore` is a SQLite store (`PRAGMA journal_mode=WAL`,
`[INTERNAL]` `serve/store.py:35-37`) whose durability is "genuinely real at the app tier" because
it closes the "restart forgets who was revoked" fail-open residual
(`[INTERNAL]` `serve/store.py:3-8`). It carries four tables — `revoked_agents`, `revoked_tokens`,
`budgets`, and `audit(ts REAL, tenant, agent_id, event, detail)`
(`[INTERNAL]` `serve/store.py:38-45`) — with revocations inserted `INSERT OR IGNORE` and budgets
UPSERTed `ON CONFLICT(tenant, agent_id)` (`[INTERNAL]` `serve/store.py:49-51`, `64-69`).

The key behaviour is **re-hydration on construction**: `PersistentCapabilityManager.__init__`
folds the durable revocation sets and budgets back into memory
(`self._revoked |= store.revoked_agents(tenant)`, etc.)
(`[INTERNAL]` `serve/store.py:106-109`), so a restart does not silently re-grant a revoked agent.
Revoke and grant are write-through (`[INTERNAL]` `serve/store.py:112-124`). Durability is still
"not a boundary for the authority persisted" (`[INTERNAL]` `serve/store.py:9-13`); it makes the
discipline survive a process restart, nothing more.

## 6. Secrets — brokered, redacted, fetched per call

`serve/secrets.py` is the "app-tier secrets-broker reference"
(`[INTERNAL]` `serve/secrets.py:1`). Its design choices are load-bearing for the custody story
(component 04): secrets are read **per call** (`[INTERNAL]` `serve/secrets.py:18-19`), fail-closed
on missing/empty/revoked (`[INTERNAL]` `serve/secrets.py:20-21`), and the value is **never** in a
`repr`/`str`/exception/prompt and is deliberately **not** registered as an egress-DLP fingerprint
(`[INTERNAL]` `serve/secrets.py:22-25`) — the exception message "names the secret_id only, never
the value" (`[INTERNAL]` `serve/secrets.py:34-37`).

`SecretsBroker._resolve` reads the provider on every call, refusing a revoked secret, and appends
only `(secret_id, ts)` — never the value — to an access log
(`[INTERNAL]` `serve/secrets.py:113-124`). `RedactedSecret` wraps a value so a stray log line
prints `<RedactedSecret 'id' [redacted]>` rather than the secret
(`[INTERNAL]` `serve/secrets.py:80-97`), explicitly a guard against accidental logging, "not an
adversary" (`[INTERNAL]` `serve/secrets.py:82-83`). `BrokeredBackend` resolves the secret per call
and injects it, placed innermost in the pipeline
(`[INTERNAL]` `serve/secrets.py:139-187`, and §3 above); with `require_auth=True` it refuses the
single-threaded credential-setter fallback that carries a TOCTOU credential-bleed warning
(`[INTERNAL]` `serve/secrets.py:154-158`, `178-181`).

Production-shaped providers slot into the same `SecretProvider` protocol unchanged
(`[INTERNAL]` `serve/secrets_providers.py:22-24`): `VaultSecretProvider` unwraps a Vault KV-v2
`data.data` envelope and wraps any transport failure as a fail-closed `SecretUnavailable`
(`[INTERNAL]` `serve/secrets_providers.py:50-101`), and `SystemdCredsProvider` resolves
`$CREDENTIALS_DIRECTORY/<secret_id>` per call
(`[INTERNAL]` `serve/secrets_providers.py:104-126`) — the mechanism the custody runbook uses to
mount a TPM-sealed credential (component 04–05). This brokered, per-call, redaction-first model is
the operational analogue of a contextually-caveated credential (Birgisson et al. 2014): authority
is handed in narrowly and never re-emitted.

## 7. Telemetry and limits — accounting, not enforcement

`serve/telemetry.py` is an "APP-TIER OBSERVABILITY REFERENCE, NOT A BOUNDARY, NOT A LIVE
COLLECTOR" (`[INTERNAL]` `serve/telemetry.py:3`) that "records only what flows through the host";
a reflection bypass "leaves NO trace here" (`[INTERNAL]` `serve/telemetry.py:5-8`). Its
`LedgerExporter` ships the store's audit rows once each, in `ts` order, at-least-once, advancing a
cursor only over acknowledged events and re-shipping the tail on a partial ack
(`[INTERNAL]` `serve/telemetry.py:63-122`) — a cursor-based decoupling from the synchronous
request path. The exported event has the store's audit-row shape
`{"ts","tenant","agent_id","event","detail"}` (`[INTERNAL]` `serve/store.py:79-84`); no secret
value is ever a field (`[INTERNAL]` `serve/secrets.py:114`). The module also ships an OTel-shaped
no-op `MetricsRecorder`/`TracerHook` and a fail-closed alert-rule schema with five default rules
(`dlp-block-rate`, `rate-limit-trip`, `injection-hit`, `volume-anomaly`, `entropy-anomaly`)
(`[INTERNAL]` `serve/telemetry.py:128-183`, `279-295`).

`serve/limits.py` is "app-tier resource accounting … NOT preemptive resource control"
(`[INTERNAL]` `serve/limits.py:3-6`). `TimeoutBackend` bounds the host's *wait* on a backend call,
but "the worker thread may keep running after a timeout (Python can't kill it)"
(`[INTERNAL]` `serve/limits.py:29-31`); `TokenBudget` is a per-agent bytes-as-tokens counter that
returns `False` over cap (`[INTERNAL]` `serve/limits.py:46-64`). Real CPU/memory/wall-clock
isolation "needs the runtime boundary — `wasmtime` fuel/epoch + memory limits"
(`[INTERNAL]` `serve/limits.py:4-5`), which is operator-built and absent in-session (component 05).

## 8. Summary

The serve plane is a carefully-built, fail-closed, default-deny **discipline** layer with a real
durable state store and a redaction-first secrets broker. Its authors are unusually candid that it
is not a boundary: the request path, the tenancy model, and the resource limits are all bypassable
in-process by reflection, and the code says so in every header. Its correctness claim is precise —
the controls compose in the right order and fail closed — and its security claim is deferred to
the operator-built runtime that wraps a per-tenant WASM instance in an OS sandbox (component 05).
This is the design→ops handoff the CapabilityArchitecture spec anticipated
(`[INTERNAL]` `Projects/CapabilityArchitecture/`).

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Birgisson, Arnar, Joe Gibbs Politz, Úlfar Erlingsson, Ankur Taly, Michael Vrable, and Mark Lentczner. 2014. "Macaroons: Cookies with Contextual Caveats for Decentralized Authorization in the Cloud." *NDSS 2014.* https://www.ndss-symposium.org/ndss2014/ndss-2014-programme/macaroons-cookies-contextual-caveats-decentralized-authorization-cloud/

WebAssembly WASI Subgroup. 2019. "WASI Design Principles." https://github.com/WebAssembly/WASI/blob/main/docs/DesignPrinciples.md
