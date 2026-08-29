# B1 — T6 bounding spec (controls the Plan-A egress proxy must implement)

> **Scope and honest ceiling.** This is a spec **handed to Plan A**: the concrete controls its
> egress proxy (`[D]`, `docs/production-deployment-spec.md`) must implement to **bound** T6. Bounding
> is **never a closure.** T6 — exfiltration *through* the one sanctioned LLM endpoint — is ⛔
> permanent (`Projects/CapabilityArchitecture/03-architecture-spec.md` §5.1;
> `docs/residuals-register.md` R1). Every control below shrinks the channel's bandwidth and raises
> the adversary's cost; none removes the channel. The endpoint must stay **open** for the agent to
> use its model at all, so the exfiltration capability it carries is irreducible.

## Where this runs

The single forward/egress proxy that is the **only** host the agent's network namespace can reach
(`docs/production-deployment-spec.md` `[C]`/`[D]`; `deny network*` default + one-endpoint allow).
The proxy **holds the API key** — the agent never sees it. `serve/egress.py`'s scan logic runs here
as a **real network boundary**, not in-process (in-process it is bypassable —
`serve/README.md`, `tests/test_serve.py::test_egress_is_bypassable_by_reflection`).

## Required controls

### B1.1 — Single-endpoint allow-list
- Allow **exactly one** LLM endpoint (scheme + host + port + path prefix). Everything else: denied
  at the proxy **and** unreachable by the network namespace / nftables policy.
- Fail-closed: misconfig or an empty allow-list denies all egress; it never falls open.
- **Bounds, not closes:** the allowed endpoint is still a live bidirectional channel.

### B1.2 — Outbound DLP patterns
- Scan every outbound prompt, system prompt, and tool-argument for secrets and policy-violating
  payloads: credential/key shapes, high-entropy blobs, known-secret fingerprints, base64/hex-encoded
  chunks above a threshold, and configured sensitive-data patterns.
- Block or redact on match; record the hit. Port `serve/egress.py`'s DLP ruleset as the seed.
- **Bounds, not closes:** an agent can still encode data below detection thresholds or inside
  natural-language that reads as a legitimate prompt.

### B1.3 — Rate and size caps
- Cap requests/sec and tokens (or bytes) per request and per rolling window, per tenant/agent.
- Trip → throttle or deny + alert. This bounds the channel's **bandwidth**.
- **Bounds, not closes:** low-and-slow exfiltration remains possible within the caps.

### B1.4 — OWASP-LLM outbound injection / disclosure screening
- Apply the OWASP LLM risk taxonomy (`OWASP-LLM-2025`) to outbound traffic: **LLM01** Prompt
  Injection, **LLM02** Sensitive Information Disclosure, **LLM06** Excessive Agency.
- Screen outbound prompts/tool-args for injection-carrier and disclosure patterns; block on match.
- **Bounds, not closes:** screening is heuristic; novel encodings evade it.

### B1.5 — Anomaly detection on prompt/response volume + entropy
- Baseline per-agent request volume, response volume, and payload entropy; alert on deviation
  (volume spikes, entropy consistent with encoded data, periodic beacon-like patterns).
- Feed alerts to the telemetry/audit sink (`[G]`).
- **Bounds, not closes:** detection lags a determined, adaptive adversary.

## Acceptance gates (each must fail closed before the bound is trusted)

| Gate | Assert |
|---|---|
| Reachability | Guest reaches the proxy and **nothing else** (net-ns/nftables); raw egress denied. |
| DLP block | A prompt carrying a planted secret is **blocked at the proxy**, not forwarded. |
| Rate/size trip | Exceeding the request/size caps throttles or denies + alerts. |
| Injection screen | An outbound OWASP-LLM injection/disclosure carrier is blocked. |
| Anomaly alert | A volume/entropy anomaly raises an alert to `[G]`. |
| Key isolation | Guest process env + memory contain **no** API key; only the proxy holds it. |

## Honest-status requirement

All documentation, dashboards, and reports describing these controls MUST frame T6 as **⛔
bounded, never closed** (`docs/residuals-register.md` R1). The lint
`scripts/check_no_closed_residual.py` fails the build if any closure-family word attaches to T6.
A passing gate above means *the bound holds within its detection envelope* — **not** that the agent
"cannot exfiltrate."
