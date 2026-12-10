# baseAgent: modeling medium vs secure-production medium

baseAgent has **two distinct uses**, and conflating them is the single most dangerous mistake you can
make with it. This document draws the line so no reader assumes the safety properties of one when using
the other.

| | **Modeling medium** | **Secure-production medium** |
|---|---|---|
| **Purpose** | build agent-based models; study emergence | run untrusted, LLM-driven agents as a service |
| **The agents are** | **trusted** — you (the modeler) wrote them | **untrusted** — driven by a language model you can't vouch for; **assumed adversarial** |
| **What POLA buys you** | clean structure, explicit couplings (apart from raw `LocaleView`s; see `STABILITY.md`, "Honest ceiling"), reproducibility | actual containment of an adversarial agent |
| **Enforcement needed** | **none** — discipline/compiler is enough for trusted code | the **runtime boundary** (SES / WASM / OS) — nothing less |
| **The pieces** | `baseagent/` · `models/` · `ports/` · `viz/` | `augment/` · `serve/` · `wasm/` · **+ the OS/runtime boundary** |
| **Status** | ✅ built, validated (`pytest tests/`) | ✅ logic tier + app tier built; 🔨 **runtime boundary operator-OOB**; ⛔ two permanent residuals |
| **Safe to deploy against a hostile agent?** | n/a (agents are trusted) | **not as-is** — see below |

## Modeling medium — the safe, finished use

This is what the framework **is, today, in full**: a POLA-structured ABM engine. An agent is a plain
object that reaches the world only through its endowment (`baseagent/`), six models ship
on the core (`docs_src/models/index.md`), the original three of which (Schelling, Sugarscape, ZI traders)
reproduce their textbook results (`models/`), Python and five ports share one contract (`ports/`,
`wit/`; `docs_src/ports.md`), and a live viewer renders any run (`viz/`).

Here, "least authority" is a **modeling virtue, not a security boundary**: it makes every influence in
the model explicit (no hidden global couplings; the one exception is a raw `LocaleView`, minted without `expose`,
which hands an agent its neighbours' objects), which aids reasoning and reproducibility. The honest
ceiling is stated in the code itself — in Python this POLA is *discipline + trust, not a runtime
boundary* (`baseagent/capability.py`). **That is completely fine here, because the agents are trusted
code you wrote.** You do not need — and should not pay for — a confinement boundary to run a Schelling
model. Use this freely: it is built and tested, and mint views with `expose` where neighbours should be seen as
values only.

## Secure-production medium — the powerful, unfinished use

This is what the framework is *designed to become*: a substrate for **safely running untrusted,
LLM-driven agents on a server**. The moment an agent holds the `model-access` capability it is
**assumed adversarial** (doc 01 §4; doc 03 §2.1: a jailbroken/prompt-injected agent that writes
malicious code and tries to exfiltrate). Now least authority must be *enforced*, not merely observed.

What exists:

- **The logic tier — ✅ built & tested** (`augment/`): complete mediation (`CapabilityManager._ask` —
  revoke → budget → caveats → backend, fail-closed) and caveat enforcement.
- **The application tier — ✅ built & tested** (`serve/`): durable persistence, egress mediation,
  budgets, multi-tenant structuring, an audit ledger, and a reference host (`AppTierHost`). See
  [`../serve/README.md`](../serve/README.md).

What is **required but not built here**:

- **The runtime boundary — authority-confinement ✅ demonstrated (Layer B, behaviour harness);
  enforcing runtime 🔨 operator-OOB.** Every control in `augment/` and `serve/` runs in the *Python*
  agent's own address space, so there it is *discipline, not enforcement* — bypassable in-process by
  reflection (the test suites demonstrate this on purpose). Run the agent **inside the WASM component**
  and that changes: the conformance harness shows, on the real C component, that the backend is
  unreachable from the guest's imports and that mediation fails closed (revoke→refused,
  budget→rate-limited) — see [`../wasm/boundary-evidence.md`](../wasm/boundary-evidence.md). **But read
  that evidence precisely:** the harness shows the host is wired correctly, that the *host's import surface* doesn't leak the backend
  (ocap hygiene, holds independent of any sandbox) and that mediation works; the guest's isolation
  itself is provided by the **wasm sandbox — V8 in-session, `wasmtime` in production** — which the
  harness *trusts*, not tests. `jco`→`node` is a **conformance gate, not the runtime boundary**, and it
  **confines authority, not resources** (no CPU/memory/time bound — a runaway guest is not stopped). The
  enforcing runtime (`wasmtime` fuel/epoch/memory), the **Layer C OS sandbox** (`deny network*`), and
  the egress proxy remain **operator-OOB (absent in-session)**. So: *the boundary tier's confinement
  property is demonstrated; the enforcing runtime and the operational plane are the operator's build.*

Two limits are **⛔ permanent** (design around them; never claim closed): **T6** — an agent must reach
its model, and that one endpoint is a bidirectional channel that can be *bounded* (DLP/rate/injection
screening) but **never closed**; and the **host is the trust root** (mis-wiring is a first-class
failure mode).

## The rule

> **Use the modeling medium as-is — it is finished and safe for trusted agents.**
> **Do not use the reference as your safety boundary for untrusted agents** — `augment/` + `serve/`
> are the *logic and application tiers* of the secure-production medium; they are safe against a hostile
> agent only once wrapped in the operator-built runtime boundary (WASM/OS), and even then T6 and the
> host-TCB remain.

Full account: the handbook's **Part VI — Putting it in production** (each edition under
[`baseAgentForBeginners/`](baseAgentForBeginners/)) and the
[production-readiness report](baseAgentForBeginners/production-readiness-report.md).
