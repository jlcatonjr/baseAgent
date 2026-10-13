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
| `caveat.py` (Track D logic) | **attenuation as data** — `Caveat`/`CaveatSet` over a pinned, finite, decidable check vocabulary; evaluated fail-closed at the manager; `handle.attenuate(...)` delegates a strictly narrower handle |
| `example.py` | a runnable `AugmentedMover` that delegates its decision to the model and fails safe |
| `llm_choice.py` | the **model-agnostic choice protocol** every ABM model uses to request a decision from an LLM: `request_choice` (discrete option set), `request_value` (bounded scalar, e.g. a ZI price), strict length-bounded integer parsers, and `tally_decisions` — all **fail-closed** to a caller-supplied deterministic default |
| `backends/augmented_goose_backend.py` | the **blessed default backend** for a model-augmented agent (`augmented_goose_backend`, re-exported from `augment`): Goose behind the `ModelBackend` seam, with the `goose_infra` (blank/agentteams) harness axis and the `confine` OS-sandbox axis; provider is OpenRouter (`qwen/qwen3.8-flash`). NOT an ambient default — plain agents never touch it |
| `backends/goose_adapter.py` | the `GooseBackendTransport` that drives a headless `goose run` behind `ModelBackend`, fail-closed |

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
6. **Caveat attenuation as data (Track D logic)** — authority narrows by *appending* caveats
   (`handle.attenuate(...)`), evaluated fail-closed over a pinned finite vocabulary (unknown op ⇒
   deny); delegated tokens revoke at call time. `pytest tests/test_caveat.py` (10 passed).

### Track D — what is real here vs. operator-OOB

Real and tested: the **site-side enforcement of caveats-as-data** — conjunction, fail-closed,
unknown-op-reject (the decidability guard), monotonic attenuation, call-time token revocation.

NOT here (operator-OOB): this authors **no Datalog engine and no policy language** — it is a pinned
*finite* check-set, not a general evaluator. The real system pins a decidable fragment of Datalog
inside the existing `biscuit-auth` evaluator (a network install the sandbox blocks), and **G2
(termination) is not discharged** — this vocabulary terminates trivially because it is finite and
rule-free, which is *not* the termination proof over the pinned Datalog fragment with rules
(doc 13 §6.1), the actual open obligation.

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
- **Layer C** — the Goose/native process confined outside-in by `serve/deploy/confine-run.sh`
  (Linux: bwrap read-only-root + `--unshare-net` + NoNewPrivs + credential read-exclusion,
  enforcement-verified; macOS: `sandbox-exec` with a path-agnostic Seatbelt profile). The launcher is
  emitted from agentteams and kept byte-identical (`tests/test_confine_run_parity.py`). **seccomp-bpf +
  Landlock are a further hardening layer, not yet added** (`docs/residuals-register.md` R2).

Those layers are gated on **Track G** empirical evidence (running the confinement prototypes), which
the live sandbox blocks. This module is the piece that *did not* need them to be real — and the
honest map of the piece that still does.

## Two patterns AgenticCapital's Experiment 1 uses

Experiment 1 (`Projects/AgenticCapital/experiment1/`) uses this tier in two ways that the sections above do not
describe. Both are supported patterns. The integration review of 2026-10-12 lists them as gaps G-05 and G-09.

### Model access held by the run's client, not by the trader

- **The framework's default is endowment custody.** `ZIMarketModel._make_trader` grants each LLM trader a
  `ModelAccess` from the model's `CapabilityManager` and puts it in the trader's `Endowment`, beside its market handle
  and its random stream (`baseagent/markets/zi_traders.py:385-393`). The trader calls the model itself.
- **Experiment 1 uses client custody.** Its production layer's `MediatedClient` holds the handles, one `ModelAccess`
  per trader. It grants each one from the same `CapabilityManager`, on that trader's first decision
  (`baseagent/production/decider.py:443-455, 466-470` on 0.2; `361-375, 422-427` at v0.1.0). The traders hold no model handle; the decider
  asks on their behalf.
- **What stays the same.** Every call still goes through a per-trader `ModelAccess` and the sealed backend, so the
  attribution of each call to one trader is unchanged.
- **What changes:**
  - The run, not the trader, owns the call. That is what the production layer needs: it journals every call before
    sending it, and on a restart it charges each trader's past calls back to its handle (`restore_usage`).
  - The per-trader budget is optional, and paid runs set none: the run's call cap, which counts every attempt, is the
    cost control.
  - Per-trader caveats and revocation are available on the handles but unused.
- **When to use which.** Use endowment custody when an agent's own code decides when to ask. Use client custody when
  the run must account for every call, as a pre-registered experiment with paid calls does.
- **In the paper,** describe this as "mediated and sealed", with handles held by the run's client.
- **In 0.2,** endowment custody is available beside client custody (plan item T2-5): `endowment_custody(...)` and
  `EndowedClient` (`baseagent/production/decider.py:542, 619`) put each trader's handle in its
  endowment, with journal-before-call kept and a finite per-trader budget required. Experiment 1's 0.2 driver uses it
  (T3-1).

### The decision protocol's no-substitution mode

- **The default mode substitutes.** `llm_choice`'s contract replaces a failed or unusable answer with a caller-supplied
  deterministic default (`augment/llm_choice.py:13-16`). In the ZI traders, that default is the ZI-C random price.
- **Experiment 1 does not substitute.** It uses the protocol's strict parsers (`parse_index`, `_strict_int`) through its
  own `classify_reply` (`Projects/AgenticCapital/experiment1/sim/ac_sim.py:148-167`). An unusable reply is recorded
  as a **no-quote**, with one of three reasons: `empty`, `out_of_range` or `unparseable`.
- **Why.** Substituting the ZI default would mix zero-intelligence behaviour into the LLM treatment and hide how often
  the model failed. The no-quote outcome and its reason both go into the run's event stream.
- **Descriptive labels.** `baseagent/production/failure_labels.py` (before 0.2: `experiments/agenticcapital_production/`) adds labels to the unusable replies.
  It never decides usability: the base reason is always `classify_reply`'s.
- **Choosing a mode.** A new study that compares LLM agents with a baseline should decide the mode explicitly. Choose
  substitution when every opportunity must produce a legal action, and no-substitution when the failure rate is part of
  what is measured.
- **In 0.2,** the mode is part of `llm_choice` (plan item T2-6): `request_choice(..., on_unusable=NO_QUOTE)` and the
  public `classify_reply`.
  `augment/llm_choice.py` is in Experiment 1's pinned set, so its docstring changes only on 0.2.

## The 0.2 public surface of this package (plan item T2-8)

`STABILITY.md` lists the names; each module's docstring is its contract.

- **The decision protocol** is in `augment.__all__`: `request_choice` (with `on_unusable=SUBSTITUTE`, the default, or
  `NO_QUOTE`), `request_value`, `classify_reply`, the strict parsers and `Choice`.
- **The sealed-backend recipe**, `augment.sealed`: freeze the profile (`freeze_profile`, `profile_sha256`), build the
  sealed backend (`sealed_backend`), check the uniformity manifest once (`check_manifest`), assert each session
  (`assert_session`), then hand the backend to one `CapabilityManager` and grant each LLM agent its `ModelAccess`.
  `ScriptedBackend` is the test backend (no network, no key). The backends themselves stay not covered.
- **The gateway client**, `augment.gateway_client`: the client side of the shared gateway's protocol v1
  (`docs/specs/gateway-client-protocol.md`; a Unix-domain socket, decision D25). It holds a session handle only. The
  gateway itself (plan item T4-9) is `serve/llm_gateway.py`; operator guide `docs/operator/gateway-0.2.md`.

## Run

```bash
python3 augment/example.py               # the five-invariant demonstration
python3 -m pytest -q tests/test_augment.py   # 7 passed
```
