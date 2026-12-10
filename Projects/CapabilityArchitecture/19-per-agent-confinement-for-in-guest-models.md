# 19 — Per-agent confinement when the model runs inside the guest

**When does an LLM-augmented agent need to be confined from the other agents of its own model, and how can that
be built now that baseAgent's WebAssembly builds run the whole model inside one guest?**

- **Project:** baseAgent — a generalized, POLA-enforcing agent-based-modeling framework
- **Component:** Capability Architecture / `19-per-agent-confinement-for-in-guest-models.md`
- **Written for:** whoever decides how baseAgent confines LLM-augmented agents in the in-guest builds, and whoever
  implements that decision.
- **Companions:**
  - `01` (plain vs augmented agents);
  - `03` §1 (the augmented agent is assumed adversarial);
  - `05` F5–F6 (wiring, revocation, cost);
  - `11` (where to draw the confined↔fast line);
  - `16` (Route-W, the `augmented-agent` world);
  - report #17 of LLMWorkflowReliabilityABM, §6 and §11 (the in-guest builds and their confinement statement).
- **Date:** 2026-10-02
- **Status:** DESIGN NOTE. Nothing here is built. The only new evidence is one measurement (§5:
  `wasm/bench/instance-cost.mjs`, results in `wasm/bench/instance-cost.results.json`). Every other statement
  points at a file or a commit. Plan: `tmp/by-week/2026-W40/per-agent-confinement.plan.md` (v2, after an
  adversarial audit).

---

## 1. The finding this note answers

The in-guest builds (report #17 §6–§11) moved each model into one WebAssembly component of world `model-guest`
(`wit-model/baseagent-model.wit`). The component imports one interface, `decide`. Its function
`get-decider(agent: u32)` mints a `decider` handle for **any agent id the guest names**.

**What the probe showed.** In-component probe D11 (`experiments/battery/test_inguest_deny_probe.mjs`, commit
`5cd6114`; report #17 §11.2):
- code acting for agent 0 minted deciders for agents 0 and 1 and asked through agent 1's;
- the host accepted the ask and billed agent 1 (agent 0: 0 asks; agent 1: 1 ask);
- this held in C, C++, Rust and Python.

Attribution follows the handle, not the code that holds it. One instance holds every agent, so nothing inside it
separates them.

**This was already true before the in-guest builds.**
- The Route-W actuator builds also run one guest instance for every agent; the host switches the current agent
  between calls (report #17 §6.3, citing `wasm_cell.mjs:40-42`).
- Today the only per-agent confinement in any build is endojs-guest's SES compartments: 69/69 checks hold, for
  code placed inside an agent's compartment (report #17 §11.1).

**The requirement it falls short of.** Docs `01` and `03` require each LLM-augmented agent to be confined as a
first-class matter: the augmented agent "or the code it authored is deliberately malicious" (`03` §1).

## 2. When per-agent confinement is needed: three threat models

What has to be confined depends on what is untrusted.

| | untrusted | trusted | is D11 reachable by the adversary? | what is needed |
|---|---|---|---|---|
| **T0** (the battery today) | the LLM's **reply** | all model and agent code (the ports' own rule code) | **no** (see below) | attribution, per-guest budget; what exists |
| **T1** | an agent's **policy code** (LLM-authored code, a Goose harness, third-party agent code) | the model, scheduler and world | **yes**: it is exactly the D11 attack | per-agent confinement (§3–§4) |
| **T2** | the **whole model** | the host only | yes, and more | model-level confinement (report #17 §11) **plus** a host-owned schedule (§4.3) |

### 2.1 Why D11 is not reachable under T0, and what remains

Under T0 the adversary only produces replies. Two facts keep it from choosing which handle an ask uses.
1. **The reply is an index into options the guest offered** (or a price inside the guest's range for zi). It is
   parsed by the host, and nothing in it names a handle (report #17 §11.2).
2. **Each ask uses the handle of the agent the scheduler is stepping.** This is a property of the ports' call
   sites, stated in each transport:
   - **C and C++:** the scheduler calls `ba_decider_set_agent(aid)` before each step and
     `ba_decider_clear_agent()` after it (`wasm/inguest/common/decider_transport.c:9-10`).
   - **Julia:** each seam call is bracketed by set/clear (`wasm/julia-inguest/julia_glue.c:50-72`).
   - **Rust:** `augmented::set_agent(id)` precedes every `pick*` call site (ports/rust `2da77e5`). There is no
     clear hook, so a stale id is excluded by the call sites, not by structure (`wasm/rust-inguest/src/lib.rs`
     header).
   - **Python and the JS guests:** the same uniform rule (`wasm/inguest/python/guest_model.py:20-23`;
     `wasm/endojs-inguest/seam.mjs`).

   It is checked by code reading, not by a runtime test. The host cannot see which agent the scheduler is
   stepping.

**The residue: budget starvation, not authority.** A reply changes the world: an agent moves, or a trade
happens. That changes which agents are unhappy or active next, and so who asks. The binding budget is **per
guest** (report #17 §11.2), so the replies for some agents can use up asks that other agents would have made.
That is a fairness and accounting effect on a shared budget, not one agent using another's authority. Per-agent
budgets would bound it; the current design states it.

## 3. Options for T1

The enforcing layer is named for each option, as in report #17 §11.

| option | what it is | enforcing layer | closes D11 under T1? | cost driver |
|---|---|---|---|---|
| **(A) one instance per augmented agent** | the model in its own instance; each augmented agent's policy code in its own component instance, holding only its own decider; the host routes each decision | Layer 1/2 + 3: shared-nothing instances; each instance's handle table holds only what the host gave it | **yes**, if the decider is granted, not passed (§4.2) | one instantiation and one linear memory per augmented agent (§5), plus a boundary crossing per decision |
| **(B) static composition** (`wasm-tools compose` / wac) | agents linked into the model as separate component instances at build time | as (A) | yes, as (A) | fixed agent count at build time; does not fit models where agents are created and die (sugarscape, dga) |
| **(C) language compartments** (SES) | one instance; each agent's code in its own compartment with only its own forwarder | Layer 5 inside the guest: SES `Compartment` + `harden` | yes, **for compartment code only** (69/69, report #17 §11.1) | JS only; isolation is cooperative within one heap (`11` :225-226) |
| **(D) host-scoped capabilities, shared instance** | the Route-W actuator route: the host owns the world and switches the current agent | Layer 5 on the host | **no**, while agent code shares an instance: the code can call for any agent the instance can reach | none extra |

**Prior art for (A).** The frozen `augmented-agent` world (`wit/baseagent-abm.wit:119-125`) already describes an
augmented agent as its own component. It imports `model-access` with the no-argument accessor `get-model()`
(:96), so a component reaches only the model handle its host gave it. (A) applies that shape to the in-guest
builds. (D) is how that world has been **deployed** so far: one instance serving every agent. That is why it has
not given per-agent confinement.

## 4. A design for (A)

### 4.1 Shape

```
host (trusted)
 ├── model instance (world model-guest', plain agents + scheduler + world state)
 │     imports: policy        // "decide for the agent being stepped": the host routes it
 └── agent instance k, one per augmented agent (world agent-guest)
       imports: decide-own     // only agent k's decider, granted at instantiation
       exports: choose(view) -> s32
```

A WIT sketch. It is not part of `wit-model/` and is not built; names are illustrative.

```wit
interface decide-own {
  // Same request/reply types as baseagent:model/decide (request variant, s32 reply, -1 = use the rule).
  resource decider { ask: func(n: u32, req: request, rule: option<u32>) -> s32; }
  // NO agent argument: the host's per-instance closure returns THIS instance's decider (cf. get-model(),
  // wit/baseagent-abm.wit:96). An agent instance cannot name another agent.
  own-decider: func() -> result<decider, error>;
}

interface agent-view {
  // Typed, numeric, host-checkable: the same numeric descriptors as `request` (report #17 §6.2), never free text.
  record view { n: u32, req: request, rule: option<u32> }
}

world agent-guest {
  import decide-own;
  export choose: func(v: agent-view.view) -> s32;
}
```

### 4.2 Grant, not borrow

The decider must reach the agent instance as an **instantiation-time grant**: a per-instance host closure, as
above. It must **not** be a `borrow<decider>` parameter of `choose`, for two reasons.
- **A borrow re-centralises the handles.** The caller would have to hold every agent's decider to pass it, which
  is D11 again, one level up.
- **jco 1.32 does not validate borrowed import handles.** A forged index becomes an object with
  `Decider.prototype` and no private state. The defence today is the host `Decider`'s private-field brand check
  (probes D9 and D10; report #17 §11.2-§11.3), so the host, not the component runtime, enforces it.

With a grant, the agent instance's handle table holds one decider. An index it forges resolves, at most, inside
its own table, and the host's brand check still rejects anything it did not issue.

### 4.3 What (A) does and does not close

- **Under T1 (trusted model, untrusted agent code), (A) closes D11.** Agent k's code can reach only agent k's
  decider. Every refusal the in-component probe tests (fs, env, sockets, mint cap, revocation, malformed, forged)
  then holds per agent rather than per model.
- **Under T2 it moves the problem, not removes it.** If the model instance decides **which** agent to call and
  **builds the view**, an untrusted model can misroute (call agent 1's policy while stepping agent 0) or send a
  false view, and the host bills the agent it was told. Closing that needs:
  - **the host to own the schedule**: the host steps agents and asks the model for agent k's view, so the model
    cannot name the agent;
  - **the host to check the view where it can**: option counts, rounding and ranges, as `rebuildAskLine` already
    does.
  Without both, a T2 deployment must state this residue.

### 4.4 Residues and parity that (A) must address

1. **Resource bounds.** On node there is no Layer-4 bound (report #17 §11.3 gap 2). One agent instance can grow
   its memory and starve the process, which the other agents share. Per-agent confinement needs per-instance
   memory and fuel limits, which means a real engine (wasmtime option A/C, `wasm/inguest-wasmtime-feasibility.md`).
2. **Revocation is call-time only.** The exporter refuses future calls; a call in flight completes (`05` :95).
3. **Handle lifetime.** An agent's decider is dropped when its instance is dropped. An agent that dies (sugarscape,
   dga) must have its instance torn down, or its decider revoked, so a dead agent's handle cannot be used.
4. **Parity with the native ports.** Moving an agent's policy out of the model must keep:
   - the D14 draw-first rule: the rule pick is drawn before the ask, whatever the reply;
   - the order of plain and augmented agents within a tick.

   Otherwise the in-guest build stops matching its native port, and certification (G-STD v2) breaks. The policy
   call must sit exactly where the port's `pick*` call sits today.
5. **Accuracy becomes agent-reported.** The rule index and the scoring features come from the agent instance
   (report #17 §11.2 already notes they are guest-reported). The host can re-check what the view lets it re-check.
6. **Budget.** (A) makes per-agent budgets natural: one decider per instance. That removes the starvation residue
   of §2.1, if the per-guest cap becomes per-agent.

## 5. What an instance costs (measured)

**The question.** (A) adds one component instance per **augmented** agent. Plain agents stay in the model
instance and pay nothing (`01`: a model of many plain agents and a few augmented ones pays the confinement cost
only for the few). How much is one more instance?

**The measurement.** `wasm/bench/instance-cost.mjs`, run 2026-10-02:
- node v23.7.0 / V8, through jco transpile, with `--expose-gc --no-maglev`;
- each core module is compiled once, then N instances are created and held alive together;
- each instance gets its own real decide host (`makeDecideHost`) with a stub backend;
- zero spend.

| component | declared initial linear memory | instantiate time per instance (median, p95) | held memory per instance (external + arrayBuffers) | RSS per instance |
|---|---|---|---|---|
| C (schelling) | 2 pages = 0.125 MiB | 3.36–3.51 ms (p95 ≤ 4.4 ms) | 0.113–0.125 MiB | 0.19–0.28 MiB |
| Rust (schelling) | 17 pages = 1.063 MiB | 3.50–3.72 ms (p95 ≤ 4.84 ms) | 0.956–1.060 MiB | 0.19–0.29 MiB |

The ranges cover N = 10, 100 and 500. N = 1 is below measurement resolution for memory. Raw rows:
`wasm/bench/instance-cost.results.json`.

**Reading it.**
- **Instantiation is a few milliseconds, and flat in N.** For 100 augmented agents that is about 0.35 s of setup
  per run. It is a per-run cost, not a per-tick one, if agent instances live for the run.
- **Held memory is the declared initial linear memory.** That is 0.125 MiB for C and 1.06 MiB for Rust, set by
  each toolchain's defaults, not by the model. RSS is lower because untouched pages are not resident. For 100
  agents: about 12.5 MiB (C) or 106 MiB (Rust) of reserved linear memory.
- **This is a proxy, and an upper bound for C and Rust agents.** These are **model-guest** builds: whole-model
  components, single-use. A per-agent `agent-guest` would hold one agent's policy and should be no larger.
- **It gives doc 11's statement a baseline, nothing more.** Doc 11 says C and Rust agents do not pay the
  per-component engine cost (D2), so "agent-per-component is the cheap default for them" (`11` :228). These
  numbers support that for C and Rust under node.

**What it does not answer.**
- **`11` D2 itself** (`11` :88). D2 is the ~8 MB per-component **JS engine** embedding, and JS components were not
  measured. That matters, because realistic **T1** policy code (LLM-authored code, a Goose harness) is likely JS,
  where (C) compartments are the cheaper fit (`05` F6: do not put every agent in its own JS component).
- **The per-decision cost.** (A) adds a boundary crossing per decision (model → host → agent instance → host).
  That was not measured (`11` D1).
- **Python components,** which embed CPython.
- **wasmtime.** None of these numbers apply to it.

## 6. How (A) would be verified

A probe variant of `test_inguest_deny_probe.mjs` against an `agent-guest` build would need these checks:
- **D11 must flip to DENIED.** Agent instance k has no way to name agent j. There is no agent argument, and an
  index it forges for agent j's handle resolves nothing the host issued.
- **New cases:**
  - a **stale borrow**: agent k keeps a handle index after its decider is dropped or revoked, then asks;
  - a **cross-instance forged index**: agent k uses the numeric handle index that agent j's instance holds.
  Both must return -1, be counted and be uncharged.
- **Unchanged:** D1–D10, now per agent instance.
- **Under T2:** a check that the model instance cannot direct an ask to an agent the host is not stepping (§4.3).

## 7. Recommendation

1. **Keep the current single-instance builds for T0, with D11 stated.** That is the battery's case. Attribution
   and the index-only reply are what T0 needs. Name the budget-starvation residue (§2.1) wherever per-agent
   accounting is reported.
2. **For T1, choose by language.**
   - **C/Rust policy code:** use (A) with an instantiation-time grant (§4.2). Per agent it costs a few
     milliseconds of setup and its toolchain's initial memory (§5).
   - **JS policy code:** use (C) compartments, unless per-agent shared-nothing is required. Then use (A),
     accepting D2's engine cost, which is unmeasured here.
3. **Do not claim per-agent confinement for (A) until:**
   - it runs under an engine with per-instance resource limits (§4.4 item 1);
   - the §6 probe passes.
4. **For T2, the host must own the schedule** (§4.3) before any per-agent claim is made.

## 8. What this note does not claim

- **Nothing in §3–§4 is built.** The WIT in §4.1 is a sketch.
- **The T0 argument rests on code reading** of each transport's set/clear-agent discipline (§2.1). It is not a
  runtime check.
- **The §5 figures are node/V8 only,** for two C/Rust model-guest components. They are not wasmtime, not JS, not
  Python, and not a per-decision cost.
