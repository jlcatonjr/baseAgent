# FAQ

Links marked *(repository)* point to files on GitHub, which work only for collaborators while the repository is private.

## What is baseAgent?

An agent-based-modelling framework in which every agent can reach only what its model granted it. Every agent is first
an ordinary ABM agent; an LLM or a Goose harness is an optional capability a model may grant to some agents. See
[Home](index.md).

## How do I install it?

baseAgent needs Python 3.11 or later and has no runtime dependencies. It is not on PyPI. Install from a checkout with
`pip install -e .`, or install the signed release tag `v1.0.1`. Both need collaborator access while the repository is
private. The first model in [Install and first model](getting-started.md) uses `expose`, which is new in 1.1 and on
`main` only, so install from `main` or a checkout of it to run that page until 1.1 is released.
<!-- source: docs_src/getting-started.md:5-22, :33-35 (expose=()); CHANGELOG.md [Unreleased] (expose; absent from [1.0.1]) -->

## Which version should I use?

`1.0.1` is the latest release, on `release/1.0`; `main` is `1.1.0.dev0`. Install a signed tag, never the `release/1.0`
branch. From 1.0.0 baseAgent follows Semantic Versioning for its public surface. The two differ on neighbours: in
1.0.1, `LocaleView.neighbours()` returns agent objects and an augmented agent may hold such a view; from 1.1 (on
`main`), `expose` returns read-only facets and an endowment refuses an augmentation together with a raw view. See
[Stability](stability.md) and the [Changelog](changelog.md).
<!-- source: STABILITY.md:3-5, :11-14, :26-32; baseagent/_version.py:5; CHANGELOG.md [Unreleased] (expose, Endowment refusal; absent from [1.0.1]) -->

## Does it need an LLM or an API key?

No. The core and the models run without one, and the examples on the model pages use plain agents only. The LLM tier
is the optional `augment` package. For tests, `ScriptedBackend` stands in for a model, with no network and no key. If
you ask a model for LLM agents and give it no backend, it refuses to run rather than run plain agents in their place.
The exception is the CDA market's `llm_access="external"` mode, where the [authority root](reference/glossary.md) that built the model grants
the handles. See [The augmented tier](augmented-tier.md).
<!-- source: docs_src/getting-started.md:24-25; docs_src/models/index.md:28-33; docs_src/augmented-tier.md:16 -->

## Do plain agents pay for the security machinery?

Plain agents pay no LLM-mediation or confinement cost, provided their interactions stay off the mediated boundary,
because they hold no LLM capability. They still go through endowment lookups and capability checks, which have not
been benchmarked. The same capability-blind scheduler runs plain and augmented agents. Its limit is its
endowment, not a sandbox. Mediation, budgets and caveats (restrictions added to a handle) apply only to agents that hold
the `model` capability. See [Security model](security-model.md).
<!-- source: CLAUDE.md Project Purpose ("given their interactions stay off the mediated boundary"); docs_src/security-model.md:47, :55-56; docs_src/index.md "Three properties" table -->

## Which languages does it run in?

Python is the reference. Ports exist in Endo.js (SES), C, Rust, C++ and Julia. They share two contracts, the WIT
interface `wit/baseagent-abm.wit` and the trace format `baseagent-trace/v1`, and each enforces least authority in its
own idiom. LLM-augmented agents can also be compiled to WebAssembly components: their guest sources are in `wasm/`,
and the operator builds the components, which are not in the repository. Runs agree within a port, not across ports.
See [Ports](ports.md) and [Known limitations](known-limitations.md).
<!-- source: docs_src/ports.md:3-29; docs_src/known-limitations.md:28-29, :46-47 -->

## Which models ship with it?

Six reference models, listed under [ABM modellers](who-is-it-for.md#abm-modellers) and described on
[Models](models/index.md).
<!-- source: docs_src/models/index.md:3-14 -->

## Can I try it without installing anything?

Yes. The [API explorer](interactive-explorer.md) runs the Endo.js port in your browser under SES `lockdown()`: you can
search the API, inspect endowments and run five models. If SES fails to load, the page says so and runs unhardened.
The Python reference is documented there, not run.
<!-- source: docs_src/index.md card "API explorer"; docs_src/ports.md:38-39; docs_src/known-limitations.md:36-37 -->

## How does it relate to Mesa, NetLogo, MASON, Repast and Agents.jl?

Its agents are modelled on theirs: an object with state and a `step()` the model schedules. The project's comparative
review of ABM frameworks covers these and others on six axes, one of them agent privilege and isolation, with sources
for each claim: the ABM frameworks literature review (`ABMFrameworks`, doc 01) in the
[repository](https://github.com/jlcatonjr/baseAgent).
<!-- source: https://github.com/jlcatonjr/baseAgent/blob/main/Projects/ABMFrameworks/01-literature-review.md -->
<!-- source: Projects/ABMFrameworks/01-literature-review.md:111-134 -->

## Is it safe to run untrusted LLM agents in production with it?

Not as it is. In Python, least authority is discipline plus trust, not a runtime boundary, and the production-readiness
report says not to deploy the reference implementation as-is as the safety boundary against untrusted agents. See
[When not to use baseAgent](who-is-it-for.md#when-not) and [Security model](security-model.md).
<!-- source: STABILITY.md:144-145; docs/baseAgentForBeginners/production-readiness-report.md:196-197 -->

## Where is Experiment 1?

In the Agentic Capital project's `experiment1/` folder in the repository. Its design, its control arms and the baseAgent versions its runs pin are
described under [Economists running LLM-trader experiments](who-is-it-for.md#llm-experiments). In short: its v15
control record was made at baseAgent v0.1.0 (`281a8de`); its final runs pin the 0.2.x wheel their configuration
names, by SHA-256: v16 on 0.2.3, v17 to v20 on 0.2.4 to 0.2.7 (the four analysed models ran under v16, v19 and v20);
new releases don't move those pins, and this site documents 1.x. Route A of the
[tutorial](tutorial.md) reproduces its control runs. Its results are not reported here.
<!-- source: docs_src/who-is-it-for.md "Experiment 1 as a case study" (and the sources cited there); docs/tutorials/zi-vs-llm-on-baseagent.md:6-13 (version note); STABILITY.md:6-7, :17-18 -->

## How do I contribute?

See [Contributing](project/contributing.md) for branches, releases and pull requests, and [Porting](guides/porting.md)
for adding a language port. If you come from z-Tree, start at [Who is it for → z-Tree](who-is-it-for.md#ztree).
