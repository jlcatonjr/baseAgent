# What baseAgent contributes to the experiments, and what is new in it

*Prepared with Claude for James Caton, Kevin Vallier and John Schuler · 26 November 2026*

The tables in this report are imported from [features.csv](features.csv) and from the project's term register by [build_tables.py](build_tables.py). The CSV and the register are the sources: edit them, then run `python3 build_tables.py novel-contributions-report.md`. Text between an `import` comment and its closing comment is overwritten.

## Purpose

Kevin asked how baseAgent supports the experiments and what it adds to the social-science literature. This report
sets out the evidence. It lists
13 features of the framework, says which the experiments use, judges each for novelty against
standard agent-based modeling (ABM) frameworks, and names the file where each one lives.

It contains no result of any language-model run.

## Key terms

The terms below are defined in the project's term register, `Projects/AgenticCapital/terminology/terms.json`, and
this section is copied from it. Each definition gives the general meaning of the word
first and then what it means as a part of baseAgent. The register governs: where this report and the register
disagree, the register is right.

"Locked" means three things. Each concept has one preferred label. The forms listed as "not used" fail the
project's term check wherever they appear in this report outside a quotation. The register's hash is recorded in the
term index, so a later edit to a definition is visible there. The check
establishes that the terms are well formed and that this report uses the preferred forms. It does not establish that
each use carries the defined meaning.

<!-- import: ../../terminology/terms.json | view: meaning | ids: benchmark-trader,failure-to-quote,grant,handle,harness,institution,journal,language-model,llm-trader,mediated,menu,novel,pinned,replay,script-card,set-of-grants,simulation,standard-abm-framework,unusable-reply,view -->
| Term | General meaning | In baseAgent |
|---|---|---|
| benchmark trader | a trader whose behaviour follows a fixed, published rule and serves as a standard of comparison. | a trader whose decisions come from a rule in the simulation's own code: ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned or GD. It runs in the same simulation as the LLM traders and calls no language model. |
| failure to quote | a trader not posting a bid or an ask. | the recorded outcome of an unusable reply in the mode both experiments select: the trader posts nothing for that opportunity, the opportunity and its reason are written to the run's record, and no other trader's rule is substituted. The code and the specification call it a no-quote. |
| grant | something given by one party to another, such as a right or a sum of money. | one named handle that the simulation gives an agent when it builds the agent. An agent can name only the handles it was granted; asking for any other raises an error. |
| handle | in programming, a reference through which a program uses some object or resource. | an object that exposes a small, fixed set of methods on one thing and nothing else, such as posting one trader's bid or ask on the market, or drawing from one trader's random stream. The code's base class is named "Capability". |
| harness | in software, the code around a program under test that feeds it inputs and collects its outputs. | baseAgent as set up to run the experiments: the simulation, the mediated access to the language model, and the production layer that journals, checks and replays each run. |
| institution | in experimental economics, the rules of exchange: what messages traders may send and how messages become trades (Smith 1982). | the market rules chosen by name when the simulation is built (Experiment 1 and 2 use the continuous double auction named `kevin_cda`), together with the menu each trader is granted. |
| journal | a dated record of events; in computing, a log written before or as changes are made, so that work can be recovered. | one run's append-only file of records, each written to disk before the run goes on: the run's events, a request record before every call to the language model, and a receipt after it. |
| language model | a program trained on text that produces a reply to a prompt; here always a large one, reached as a remote service. | the remote service an LLM trader's handle reaches. It receives a prompt and returns text; it runs no code inside the simulation and holds no handle of its own. |
| LLM trader | a trading agent whose decisions are made by a large language model. | an ordinary trader in the simulation whose set of grants also holds access to the language model, and whose quote at each opportunity is the language model's choice from its menu. |
| mediated | passing through an intermediary instead of directly. | said of access to the language model: every call goes through the manager, the only holder of the backend, by way of a handle bound to one trader. The manager checks the call before the backend is asked, and the run journals the request before the handle is asked. |
| menu | a list of options to choose from. | the list of prices on the price grid that one trader may quote. A no-loss menu holds only prices at which the trader cannot lose (a buyer's at or below its value, a seller's at or above its cost); an unconstrained menu holds the whole price band. |
| novel | new; not done before. | said of a baseAgent feature that has no counterpart in any standard ABM framework, as far as the framework review found. It claims nothing about software outside that set. |
| pinned | fixed to one exact version. | said of a run's inputs that are named by an exact identity and checked against it: the baseAgent commit and package hash, the configuration's hash, the interpreter version and the approval file, checked before a paid run starts; and the language model's provider and version, checked on each receipt that reports them. |
| replay | playing a recording again. | re-running a recorded run with every recorded reply served in place of a new call to the language model, and comparing every event with the record. It checks the recorded run; it does not show that a new call would return the same reply. |
| script card | none; the term is baseAgent's. | the text handed to an LLM trader in place of a written prompt: the source code of the rule its benchmark twin runs, that rule's inputs, the payoff code, the menu and the reply format, all extracted from the running simulation, with a hash. |
| set of grants | none; the phrase is the project's. | everything one agent is granted at construction, fixed for the agent's life unless the simulation deliberately adds to or swaps it. The code calls it the agent's "Endowment". |
| simulation | a program that imitates a system by stepping simulated actors through time; agent-based modellers call it the "model". | one baseAgent run-time object that holds the market, the schedule and the traders, builds each trader with its set of grants, and steps the traders in turn. |
| standard ABM framework | an established software toolkit for agent-based modelling. | the comparison set for every novelty judgment: the frameworks covered by the project's framework review, namely NetLogo, MASON, Repast, Mesa, Agents.jl, FLAME, GAMA, Cormas, Helipad and Swarm. AnyLogic is held as unknown. |
| unusable reply | none; the phrase is the project's. | a language model's reply that the strict parser cannot read as the number of one entry of the trader's menu, taken from the whole reply or from its first token. The recorded reasons are empty, out of range and unparseable. |
| view | what can be seen from a position; in computing, a read-only presentation of underlying data. | in the market's code, a read-only handle that returns either public data or data about its holder only: for example the holder's own value, its own menu, or the standing bid and ask. A trader's information set is the views it was granted. |
<!-- /import -->

### Accepted and excluded forms

<!-- import: ../../terminology/terms.json | view: forms | ids: benchmark-trader,failure-to-quote,grant,handle,harness,institution,journal,language-model,llm-trader,mediated,menu,novel,pinned,replay,script-card,set-of-grants,simulation,standard-abm-framework,unusable-reply,view -->
| Term | Also written | Not used | Notes |
|---|---|---|---|
| benchmark trader | benchmark twin |  | The manuscript also calls these controls. |
| failure to quote | no-quote |  | The library's default mode is different: it substitutes the rule's own price. |
| grant |  | `permission`; `privilege` | In the Python code used for Experiments 1 and 2 a grant is a rule the code follows, not a runtime barrier: code that set out to could reach past it (`baseagent/capability.py`). The label is an ordinary English word; review its ordinary uses before widening this register's scope. |
| handle | market handle | `capability` | "Capability" in computer security means an unforgeable token of authority. baseAgent's Python handles are not unforgeable, so the report does not use that word for them. What is narrow is a handle's public methods: a handle may keep a wider object in a private slot, and the handle for the language model has one method, `delegate_child`, that accepts another agent's id. |
| harness |  |  | Elsewhere in the repository "harness" also names the Goose agentic harness and the script harness (`augment.script`). This register's sense is the one the paper uses. |
| institution |  |  | The Smith (1982) attribution is from general knowledge of that paper and has not been checked against its text; Smith 1982 is not in the project's bibliography. |
| journal | run journal; append-only journal |  |  |
| language model | LLM | `model` | The bare word "model" is not used in the report, because in agent-based modelling it means the simulation and here it would also mean the language model. |
| LLM trader | language-model trader; AI trader |  |  |
| mediated |  |  |  |
| menu | menu of actions; price menu |  | For an LLM trader, only a reply that names an entry of its menu is usable. |
| novel |  |  | "Not found in the surveyed sources" is weaker than "does not exist". |
| pinned | pinned release |  |  |
| replay | replayed |  |  |
| script card |  |  | Planned for Experiment 2; not used in Experiment 1 (`augment/script/`). |
| set of grants | list of grants | `endowment` | "Endowment" is avoided in prose for economists, where it means a trader's initial holdings of goods or money. It remains the class name in the code (`baseagent/capability.py`). |
| simulation | simulator; simulation model |  |  |
| standard ABM framework | standard ABM; surveyed framework; reviewed framework; frameworks reviewed; frameworks we surveyed |  | Source of the set: `Projects/ABMFrameworks/01-literature-review.md`. It excludes libraries built for language-model agents and experimental-economics software. |
| unusable reply |  |  |  |
| view | information view |  | Experiment 1's tier A and tier B are two sets of views (`baseagent/markets/cda/information.py`, treatments `exp1:A` and `exp1:B`). The wider framework also has locale views for spatial simulations, which can return neighbouring agents; the experiments do not use them. |
<!-- /import -->

## Summary

- **New against standard ABM frameworks:** features 1, 4, 8.
- **New in part:** features 3, 7.
- **Not new:** features 2, 5, 6, 9, 10, 11, 12.
- **Not assessed:** feature 13, the Lean formal layer. The framework review did not look for formal verification in
  other frameworks. How it is checked is in [feature-security-report.md](feature-security-report.md).
- **Used in neither experiment:** features 9, 10, 11, 12. The paper may mention these only as future work.
- **Tied to agentteams:** feature 10 is agentteams' own file; feature 11 has an option that runs an agentteams recipe
  and relies on feature 10; feature 12 only copies agentteams' conventions. None is used in either experiment, so the
  paper owes agentteams no credit for the harness as run.

The paper's novelty claim should rest on feature 1, with features 4 and 8 as its consequences for language-model
agents. Features 3 and 7 are extensions of things the field already does. The rest support the experiments without
being contributions.

## The feature table

"Experiment 2" means the design in registration draft 5 (26 November 2026, not registered) and the driver on the
`dev/main` branch. "Standard ABMs" means the frameworks in the project's framework review: NetLogo, MASON, Repast,
Mesa, Agents.jl, FLAME, GAMA, Cormas, Helipad and Swarm.

<!-- import: features.csv | columns: id,feature,exp1,exp2_planned,novelty,novelty_basis,value_added | headers: #,Feature,Exp. 1,Exp. 2 (planned),Novel?,Why,Value added -->
| # | Feature | Exp. 1 | Exp. 2 (planned) | Novel? | Why | Value added |
|---|---|---|---|---|---|---|
| 1 | Each trader is built from an explicit set of grants (market, random stream, views, access to the language model) | Yes | Yes | Yes | As a design: no surveyed framework has per-agent grants. In the Python code used here it is a rule the code follows, not a runtime barrier. | What each agent was given is declared in one place and fixed by the configuration. |
| 2 | Every trader type runs on the same market code | Yes | Yes | No | Running different agent classes in one simulation is standard in every ABM framework. |  |
| 3 | Institution and information set by the menu and views handed to the trader | Yes | Yes | In part | Switching a rule by parameter is routine. New: the language model's prompt is rendered only from the trader's own views, and only a reply that begins with the number of a menu entry is accepted. | Information and action sets are stated as grants, so a treatment is one named difference. |
| 4 | Access to the language model mediated per trader; the language model picks among computed options | Yes | Yes | Yes | Against ABM frameworks: none in the review has a language-model facility. Offering a language model a menu is common practice in LLM studies and is not new. | Each call is recorded against the trader whose handle it went through; the language model acts on the market only through its chosen option. |
| 5 | Unusable reply recorded as a failure to quote, never substituted (in the mode the experiments select) | Yes | Yes | No | A design choice (intention to treat), not a framework feature; rule-based agents never fail to answer. |  |
| 6 | Pinned identity: sealed backend, provider and version check on each reply, approval before a paid run | Yes | Yes | No | No ABM counterpart. Care specific to remote language models, not a modeling advance. For chat language models a reply that omits the provider or the version is counted, not refused. |  |
| 7 | Append-only journal, hashed event stream, replay from recorded replies | Yes | Yes | In part | Seeded reproducibility is a long-standing ABM strength (MASON, Agents.jl). The extension is to agents whose replies no seed can reproduce. | A language-model run can be re-checked event by event without calling the language model again. |
| 8 | Script cards: the trader is handed its rule's own code, inputs and payoff | No | Yes | Yes | No counterpart in the surveyed frameworks. Not checked against the wider literature. | The language model gets the benchmark trader's exact information; the hand-written prompt stops being a confound. |
| 9 | Tool use by the agent (random-number tool) | No | No | No | Tool calling is standard in LLM systems; only the restriction to the trader's own random stream is ours. |  |
| 10 | Operating-system confinement launcher (from agentteams) | No | No | No | It confines a whole process, which is what NetLogo's own guidance recommends. |  |
| 11 | Goose agentic backend, agentteams option | No | No | No | An integration of existing tools. |  |
| 12 | Check runners in the agentteams style | No | No | No | A convention copied from agentteams, not a modeling feature. |  |
| 13 | Lean formal layer: machine-checked theorems about the market institution | Yes (cited) | Not stated | Not assessed | The framework review did not look for formal verification in other frameworks, so no judgment is made. |  |
<!-- /import -->

### Where each feature lives

Paths are as at commit `317c9602` (`main` on 18 November 2026), except where marked. In the Exp. 1 column, "Yes (cited)"
means the manuscript cites the feature; nothing in it runs during a market run.

<!-- import: features.csv | columns: id,files,evidence | headers: #,Files,Evidence for the row | code: files -->
| # | Files | Evidence for the row |
|---|---|---|
| 1 | `baseagent/capability.py`; `baseagent/markets/cda/model.py` | framework review; code read |
| 2 | `baseagent/markets/cda/model.py`; `baseagent/markets/cda/strategies.py` | code read; comparator records share the driver hash |
| 3 | `baseagent/markets/cda/information.py`; `baseagent/markets/cda/exp1_prompt.py` | framework review; code read |
| 4 | `augment/manager.py`; `baseagent/production/decider.py`; `Projects/AgenticCapital/experiment1/sim/ac_sim02.py` | framework review; code read; author's judgment on LLM studies |
| 5 | `augment/llm_choice.py`; `augment/script/decide.py` | code read; author's judgment |
| 6 | `baseagent/production/service.py` | code read; author's judgment |
| 7 | `baseagent/production/journal.py`; `Projects/AgenticCapital/experiment1/sim/ac_sim02.py` | framework review; code read |
| 8 | `augment/script/`; `baseagent/markets/script_seams.py`; `baseagent/markets/cda/script_trader.py`; `Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py` (dev/main only) | code read; registration draft 5; no literature search |
| 9 | `augment/script/tools.py` | code read; registration draft 5 (tools off) |
| 10 | `sandbox/confine-run.sh` | framework review; code read |
| 11 | `augment/backends/goose_adapter.py`; `augment/backends/augmented_goose_backend.py` | code read |
| 12 | `baseagent/checks/` | code read |
| 13 | `Projects/AgenticCapital/lean/`; `Projects/AgenticCapital/STATUS.md`; `Projects/AgenticCapital/HARNESS_ALIGNMENT.md` | manuscript section 3.10; STATUS.md; no build run |
<!-- /import -->

## The novel contributions

### Feature 1: every agent is built from an explicit set of grants

Each trader, rule-based or AI, is constructed with a named set of handles: one to the market, one to its own random
stream, its information views and, for an LLM trader, its access to the language model. In the frameworks reviewed, an
agent is a program object that can reach the whole simulation, and nothing in the framework states what a given agent was allowed
to see or do. The value for an experiment is that the set of grants becomes a declared variable, fixed by the
configuration and bound to the run by its hash.

**The limit.** In the Python code both experiments use, this is a rule the code follows, not a barrier against
hostile code; the framework's own source says so. A language model that only returns text cannot test the
difference, so the experiments do not depend on it. The paper should not say the grants are enforced.

### Feature 4: access to the language model is mediated per trader

Every call to the language model goes through one trader's own handle, is recorded against that trader before it is sent (see the security report for one gap in the handle), and
comes back as a choice among the options computed for that turn. No reviewed framework has any language-model
facility, so this is new against them. Offering a language model a menu of options is common practice in studies of
language models and is not claimed as new.

### Feature 8: script cards (Experiment 2 only)

The trader is handed the code of the zero-intelligence rule its benchmark twin runs, that rule's inputs and the
payoff code, all extracted from the running simulation, in place of a written prompt. The language model then has exactly the
benchmark trader's information, and the wording of a hand-written prompt stops being a confound. Experiment 1 does
not use it. Its novelty has not been checked against the wider literature and needs a search before the paper
claims it.

## Contributions that are new in part

### Feature 3: the institution and the information are grants

Switching a market rule on or off by a parameter is routine in any framework. What is added here follows from
feature 1: the language model's prompt is rendered only from the trader's own views, and only a reply that begins with the number of a menu entry counts as a
reply. A treatment is therefore one named difference in what a trader is given. In Experiment 1 that is the no-loss
menu against the unconstrained one, and the two information tiers. In Experiment 2 it is the two menus, and cards
with and without the market's rules stated.

### Feature 7: replay for agents no seed can reproduce

Reproducibility from a seed is a long-standing strength of ABM frameworks. A remote language model's reply cannot be
reproduced that way. The journal records every request before it is sent and every reply, the run's event stream is
hashed, and a run can be replayed from the recorded replies and compared event by event. This checks the recorded
run. It does not show that a new query would return the same reply.

## Features that support the experiments without being new

- **Feature 2, one market for every trader type.** This is what every ABM framework does. It matters for the
  design, since the trader is the only thing that varies, but it is not a contribution.
- **Feature 5, no substitution.** In the mode the experiments select, an unusable reply is a failure to quote. It is a design choice that makes the
  failure rate measurable.
- **Feature 6, the provider and version check.** It guards against a silently changed language model. For the chat language models a
  reply that omits either field is tolerated and counted, not refused.

## Features not used in the experiments

- **Feature 9, tool use.** Experiment 2's draft sets tools off and leaves the tool arm out of the registration.
- **Feature 10, operating-system confinement.** The launcher comes from agentteams and confines a whole process.
- **Feature 11, the Goose agentic backend.** Both experiments call the language models through the sealed chat backend.
- **Feature 12, the check runners.** A convention copied from agentteams.

No plan in the repository commits features 9 or 10 to any later experiment.

## How far the evidence goes

- The novelty judgments for features 1, 3 and 10 rest on the project's framework review
  (`Projects/ABMFrameworks/01-literature-review.md`, section 3.3). That review reports what was not found in the
  sources it surveyed. It holds AnyLogic as unknown, and it does not prove that no such framework exists.
- The review covers ABM frameworks only. It does not cover simulation libraries built for language-model agents, or
  experimental-economics software. "Novel" here means novel against standard ABMs and no wider.
- The judgments for features 4 to 6 are partly the author's own, as the evidence column of the second table marks.
- File locations were read at commit `317c9602`, which was `main` on 18 November 2026; the working copy was behind
  the remote. The cited files have changed since on `dev/main`. Each Experiment 1 cohort ran a pinned release (0.2.3 to 0.2.9); those releases
  were not opened one by one.
- The repository's citation and claim audit has not been run on this report.

## Sources

- Caton, James. 2026. *baseAgent*. https://github.com/jlcatonjr/baseAgent. As cited in the manuscript.
- Smith, Vernon L. 1982. "Microeconomic Systems as an Experimental Science." As cited in the manuscript.
- The framework comparison and its citations: `Projects/ABMFrameworks/01-literature-review.md`.
- Experiment 2's design: `Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md`, draft 5, on
  `dev/main`.
