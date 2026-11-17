# Who baseAgent is for

baseAgent is an agent-based-modelling framework in which every agent can reach only what its model granted it; an LLM
is one optional capability among others ([Home](index.md)). Four kinds of user come to it with different questions.
Each section below gives the question, what baseAgent offers for it, and a path through these pages. The last two
sections cover contributing and when not to use baseAgent.

Links marked *(repository)* point to files on GitHub, which work only for collaborators while the repository is private.

## ABM modellers { #abm-modellers }

**You come from** NetLogo, Mesa, MASON, Repast or Agents.jl.

**Your question:** can I write the models I already write, and what does least authority change?

**Why baseAgent.** An agent is an ordinary object with state and a `step()` that the model schedules. baseAgent has
schedulers, grids, seeded random streams, per-tick metrics (`Model.collect`) and traces, and ships six reference models:
Schelling segregation, Sugarscape, Sugarscape with exchange, zero-intelligence traders, a CDA market and Axtell firms.
What changes is the Principle of Least Authority (POLA): each agent reaches the world only through the capabilities the
model granted it, its endowment. That makes an agent's influence on the model explicit in its endowment, with two
exceptions in 1.x. First, a `LocaleView` can hand an agent its neighbours' objects, and so their endowments: in the
1.0.1 release `LocaleView.neighbours()` returns agent objects and an augmented agent may hold such a view; from 1.1
(now on `main`, not yet released) a view minted with `expose` returns read-only
[facets](security-model.md#what-each-layer-enforces) and an endowment refuses an augmentation together with a raw view
(facets become the default in 2.0). Second, in Python, code can reach around the object graph by reflection. Plain
agents hold no LLM capability, so there is no LLM mediation on them.
<!-- source: docs_src/concepts.md:40 (collect), "Agent", "Schedulers", "Space"; docs_src/models/index.md:3-14; docs/modeling-vs-production.md:24-26; docs_src/security-model.md:25, :27, :32, :55-56; STABILITY.md:26-32, :146-150; CHANGELOG.md [Unreleased] (expose and the Endowment refusal; absent from [1.0.1]) -->

**Choose your path:**

1. [Install and first model](getting-started.md)
2. [Concepts](concepts.md): agents, endowments, the model as *authority root* (the owner of the world, which mints
   every capability), schedulers, space
3. [Models](models/index.md): the six reference models and what each agent is granted
4. [Writing a model](guides/writing-a-model.md)
5. [Reproducibility](guides/reproducibility.md): seeds, substreams, traces and parity tiers (how closely runs must
   match within a port and across ports)

## Economists running LLM-trader experiments { #llm-experiments }

**You are** running, or re-running, market experiments in which some traders are LLMs.

**Your question:** how do I give some traders an LLM and keep the run auditable and reproducible?

**Why baseAgent.** `baseagent.markets.cda` is a reusable double auction with three institutions (`harness`,
`kevin_cda` and `call`), the strategies ZI-C, ZI-U, TAKE, ZIP and GD, information treatments granted as capabilities,
and an opt-in LLM tier. An LLM trader holds a `ModelAccess` handle from a `CapabilityManager`, which enforces budgets,
revocation and caveats (restrictions added to a handle); in Python that is enforced by the manager's logic, not the
language. The decision protocol falls back to the trader's deterministic default when a reply is unusable, or records
no decision if you ask it to. `ScriptedBackend` lets you test without a network or an API key.
<!-- source: docs/tutorials/zi-vs-llm-on-baseagent.md:106-109 (the CDA market); docs_src/augmented-tier.md:11-16, :45 -->

**Experiment 1 as a case study.** AgenticCapital's Experiment 1 compares zero-intelligence (ZI) traders with LLM
traders in a continuous double auction. Its control arms are non-LLM traders: ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, tuned
ZIP and GD. Each control run is identified by its world, arm, capacity `Q`, seed and grid step, and recorded with a
trace hash, the SHA-256 of its whole event stream. The control runs reproduce exactly from their seeds (the tutorial's
Route A); the LLM arms can be re-run under Experiment 1's runbook, not reproduced to a trace hash. Its v15 control
record was made at baseAgent v0.1.0 (commit `281a8de`). Its final runs pin the 0.2.x wheel their configuration names,
by SHA-256: v16 on 0.2.3; v17 to v20 on 0.2.4 to 0.2.7 (the four analysed models ran under v16, v19 and v20). New
baseAgent releases don't move those pins; this site documents 1.x. These pages describe the experiment's design only;
they do not report its results.
<!-- source: Projects/AgenticCapital/experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md v3.7 :740; config/experiment1_v15.json "control_arms" and harness.commit; config/experiment1_v16.json … experiment1_v20.json:337 (tags v0.2.3 … v0.2.7); results/t51/README.md:15-18 (v16, 0.2.3, wheel SHA-256), :36-41 (the four analysed models: v16, v19, v20); docs/tutorials/zi-vs-llm-on-baseagent.md:6-13 (version note), :28-32, :58-60, :95-103 ("What Route A does not cover"); STABILITY.md:6-7, :17-18 -->

**Choose your path:**

1. [Tutorial: ZI vs LLM traders](tutorial.md): Route A reproduces Experiment 1's control runs; Route B starts a new
   study on `baseagent.markets.cda`
2. [CDA market](models/cda-market.md)
3. [The augmented tier](augmented-tier.md)
4. [Adding an LLM](guides/adding-an-llm.md): mediated access, budgets, caveats, the decision protocol, test backends
5. [Reproducibility](guides/reproducibility.md)

## Experimental economists coming from z-Tree { #ztree }

**You come from** z-Tree treatments run with human subjects.

**Your question:** can I turn a z-Tree treatment into an agent-based model, with subjects as agents?

**Why baseAgent.** The ZTreeTranslation project translates z-Tree treatments into baseAgent models in C, C++, Rust,
Python, Julia, JS and Endo.js/SES. Human subjects become agents endowed with least authority, whose policies can be
scripted, rule-based or LLM-augmented. ZTreeTranslation pins its semantic claims to the z-Tree 4.1 manual. Its worked
examples are a public-goods game in seven targets and a contracts-table double auction. ZTreeTranslation is written for
contributors, and its handoff plan records that the check against a real z-Tree installation has not been run.
<!-- source: Projects/ZTreeTranslation/00-README.md:3-13, :21, :23 -->

**Choose your path.** ZTreeTranslation's pages are in the repository, so the first two links are readable by
collaborators until the repository is made public.

1. The ZTreeTranslation overview (`00-README.md`) in the [repository](https://github.com/jlcatonjr/baseAgent)
2. The translation guide (`02-translation-guide.md`) in the [repository](https://github.com/jlcatonjr/baseAgent)
   <!-- source: Projects/ZTreeTranslation/00-README.md; Projects/ZTreeTranslation/02-translation-guide.md -->
3. [Concepts](concepts.md): how an endowment bounds what an agent can see and do
4. [Designing capabilities](guides/designing-capabilities.md)
5. [Adding an LLM](guides/adding-an-llm.md), for LLM-augmented subjects

## Security and object-capability researchers { #security }

**You work on** least authority, object capabilities or confinement of LLM agents.

**Your question:** what does least authority actually enforce here, at which layer, and what does it not cover?

**Why baseAgent.** The security model lists each property with the layer that enforces it, its strength and the tests
that show it. An augmented agent never holds the backend, which is how baseAgent avoids a *confused deputy*: an agent
cannot borrow the model's authority to do what it could not do itself. Its handle is bound to one agent id, and
revocation and caveats are mediated at one site, by logic in Python. In the WIT interface, the `augmented-agent` world
imports `model-access` and the `plain-agent` world does not. The runtime boundary for an augmented agent is a
confinement layer the operator builds: an SES compartment, a WebAssembly component or an OS sandbox.
<!-- source: docs_src/security-model.md:14-15, :21-36, :38-47, :49-67; docs_src/ports.md:5-7; docs_src/augmented-tier.md:45-47 -->

**Choose your path:**

1. [Security model](security-model.md)
2. [Architecture](architecture.md)
3. [The augmented tier](augmented-tier.md)
4. [Ports](ports.md): where each language enforces least authority
5. [Stability → Honest ceiling](stability.md#honest-ceiling) and [Known limitations](known-limitations.md)

## Contributing { #contributing }

- **Porters** adding or maintaining a language port: [Porting](guides/porting.md), [Ports](ports.md),
  [Trace format](trace-format.md), [WIT interface](reference/wit.md).
- **Collaborators** working on the repository: [Contributing](project/contributing.md) (branches, releases, pull
  requests), [Stability](stability.md) (the public surface and version policy), [Changelog](changelog.md).

## When not to use baseAgent { #when-not }

baseAgent has two uses, and the safety properties of one do not carry over to the other.
<!-- source: docs/modeling-vs-production.md:3-15 -->

| Aspect | Modelling with trusted agents | Secure production with adversarial agents |
|---|---|---|
| Purpose | Build agent-based models; study emergence | Run untrusted, LLM-driven agents as a service |
| The agents are | Trusted: you wrote them | Untrusted, and assumed adversarial |
| What least authority gives you | Clean structure, explicit influence (within the 1.x exceptions above), reproducibility | Containment of an adversarial agent |
| Enforcement needed | None beyond the code's own discipline | A runtime boundary (SES, WebAssembly or the OS) |
| Status | Built and tested | Built: the logic tier (`augment/`: mediation, caveats) and the application tier (`serve/`: persistence, egress mediation, budgets, an audit ledger; from a checkout only, not covered by the public surface). The enforcing runtime is the operator's build |
<!-- source: docs/modeling-vs-production.md:14, :41-45; STABILITY.md:100 (serve/ not packaged, not covered) -->

**For modelling with trusted agents,** use it as it is. The honest ceiling does not matter there: "in Python, POLA here
is **discipline plus trust, not a runtime boundary**", and that is acceptable when you wrote the agents.
<!-- source: STABILITY.md:144-145; docs/modeling-vs-production.md:26-29 -->

**Do not use it as-is as the safety boundary for untrusted agents in production.** The production-readiness report
(investigated 2026-08-28) concludes: "Do not deploy the reference implementation as-is as your safety boundary against
untrusted agents." The parts that make the boundary unforgeable at runtime and operable as a service are still to be
built, and two limits are permanent: whatever an agent puts in a prompt reaches the LLM endpoint, and the host is the
trust root. The WebAssembly boundary evidence is recorded as not making baseAgent production-ready on its own.
<!-- source: docs/baseAgentForBeginners/production-readiness-report.md:193-199; docs/modeling-vs-production.md:64-75; docs_src/security-model.md:65-67 -->

Read the full account in the
[production-readiness report](https://github.com/jlcatonjr/baseAgent/blob/main/docs/baseAgentForBeginners/production-readiness-report.md)
*(repository)* and [Modelling vs production](https://github.com/jlcatonjr/baseAgent/blob/main/docs/modeling-vs-production.md)
*(repository)*.

Also consider something else if you need:

- **a package from PyPI.** baseAgent is private and never published; you install it from a checkout or a signed tag
  ([Install](getting-started.md)). <!-- source: STABILITY.md:3-5 -->
- **identical results across languages.** Each port uses its own random generator, so runs agree within a port, not
  across ports ([Known limitations](known-limitations.md)). <!-- source: docs_src/known-limitations.md:28-29 -->
- **protection against timing, memory or CPU exhaustion.** These side channels are not part of the capability rules
  ([Security model](security-model.md)). <!-- source: docs_src/security-model.md:57 -->
