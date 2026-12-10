# How each baseAgent feature is secured

*Prepared with Claude for James Caton, Kevin Vallier and John Schuler · 26 November 2026*

The tables in this report are imported from [`feature-security.csv`](feature-security.csv) and from the project's
term register by [`build_tables.py`](build_tables.py). The CSV and the register are the sources: edit them, then run
`python3 build_tables.py feature-security-report.md`. Text between an `import` comment and its closing comment is
overwritten.

## Purpose

The companion report, [`novel-contributions-report.md`](novel-contributions-report.md), lists the features of
baseAgent and says which are new. This report takes the same thirteen, in the same order and under the same names, and says how each one is
secured: what mechanism limits what an agent can do, where that mechanism is in the code, how strongly it holds, and
whether Experiment 1 or Experiment 2 relies on it. The main interest is least authority.

It contains no result of any language-model run.

## Summary

- **Ten of the thirteen features have their security built into baseAgent** (features 1 to 9 and 12). Feature 10,
  the operating-system launcher, belongs to agentteams. Feature 13, the Lean formal layer, is checked by the
  mathAgents package. Feature 11, the Goose backend, is built in only in part: it depends on feature 10 for its
  confinement.
- **Least authority rests on five mechanisms**, all in baseAgent's own code: an explicit set of grants per agent,
  handles bound to one trader with a short method list, attenuation that can only narrow, one enforcement site for
  every call to the language model, and a strict parser that turns a reply into one choice from a list.
- **In both experiments these mechanisms are discipline plus checks, inside one Python process.** A check at a call
  refuses or halts, and those refusals are real. The separation between agents is a rule the code follows. Code
  written to break it could; two tests in the repository show how.
- **The audit found one gap in the code itself.** The handle for the language model has a method, `delegate_child`,
  that accepts any trader's id. Through it one trader's handle could cut another trader's call budget, or obtain a
  handle bound to another trader. No experiment code calls it, so no run is affected, but the claim that a handle
  can never act for another trader is not true of the code as it stands. Details are under mechanism 2.
- **That is enough for these experiments, for a stated reason.** The benchmark traders are the project's own code,
  and the language model only returns text, which a strict parser reads as one menu entry. No untrusted code runs
  inside the simulation.
- **It would not be enough for an agent that runs code or uses tools.** The one mechanism here that the operating
  system enforces is feature 10. It is borrowed, it confines a whole process and not one agent, and neither
  experiment uses it.
- **The Lean layer is assurance, not security.** It proves properties of the formalized market and limits no
  agent's authority. It is listed because it states a condition that, in the cells with a no-loss menu, the menu and the parser
  together make true.

## Key terms

Each definition gives the general meaning first and then the meaning as a part of baseAgent. The terms are defined
and locked in the project's term register, `Projects/AgenticCapital/terminology/terms.json`: each has one preferred
label, and the forms listed as "not used" fail the project's term check if they appear in this report outside a
quotation. The check tests which forms appear. It does not test whether each use carries the defined meaning.

### Security terms

<!-- import: ../../terminology/terms.json | view: meaning | ids: least-authority,authority,grant,set-of-grants,handle,view,bound-to,attenuation,manager,backend,enforcement-site,mediated,call-budget,revocation,caveat,fail-closed,refusal,halt,confused-deputy,sealed-backend,decision-seam,approval-file,discipline,runtime-boundary,authority-root -->
| Term | General meaning | In baseAgent |
|---|---|---|
| least authority | the security principle that each part of a system should be able to do only what its task needs, and nothing more. | the design rule that an agent's authority is exactly its set of grants, that the default set is empty, and that each handle exposes only the methods its purpose needs. |
| authority | the power to cause an effect or to read something. | what an agent can do or read through the handles it holds. A piece of data confers no authority; only a handle does. |
| grant | something given by one party to another, such as a right or a sum of money. | one named handle that the simulation gives an agent when it builds the agent. An agent can name only the handles it was granted; asking for any other raises an error. |
| set of grants | none; the phrase is the project's. | everything one agent is granted at construction, fixed for the agent's life unless the simulation deliberately adds to or swaps it. The code calls it the agent's "Endowment". |
| handle | in programming, a reference through which a program uses some object or resource. | an object that exposes a small, fixed set of methods on one thing and nothing else, such as posting one trader's bid or ask on the market, or drawing from one trader's random stream. The code's base class is named "Capability". |
| view | what can be seen from a position; in computing, a read-only presentation of underlying data. | in the market's code, a read-only handle that returns either public data or data about its holder only: for example the holder's own value, its own menu, or the standing bid and ask. A trader's information set is the views it was granted. |
| bound to | tied to one thing. | said of a handle that carries the identity of one trader, fixed when the handle is made, so that an ask or a post made through it is done as that trader and counted against that trader. |
| attenuation | a weakening or narrowing. | making a handle that can do strictly less than the handle it was made from, for example a view narrowed from named values to aggregate ones, or access to the language model with an added caveat. A narrowed handle cannot be widened again. |
| manager | a person or program that controls a resource on behalf of others. | the one object that holds the backend. Every call to the language model passes through it, and it keeps each trader's call budget, the list of revoked traders and the count of calls. The code names it `CapabilityManager`. |
| backend | the part of a system that does the work behind an interface. | the object that sends a prompt to the language model's service and returns the reply. Only the manager holds it. |
| enforcement site | the place in a system where a rule is checked. | the manager's one method through which every call to the language model passes. It checks revocation, the call budget and the caveats, in that order, before the backend is called. |
| mediated | passing through an intermediary instead of directly. | said of access to the language model: every call goes through the manager, the only holder of the backend, by way of a handle bound to one trader. The manager checks the call before the backend is asked, and the run journals the request before the handle is asked. |
| call budget | an allowance that limits spending. | the number of successful calls to the language model one trader may make in a run. When it is spent, the manager refuses the next call without calling the backend. |
| revocation | the withdrawal of something previously given. | marking a trader, or one delegated handle, as withdrawn in the manager. The mark is read on every later call, so the next call is refused before the backend is reached. |
| caveat | a warning or condition attached to something. | a condition, stored as data on a handle, that every call through that handle must satisfy. Caveats can only be added. An unknown condition is refused. |
| fail closed | to refuse, not allow, when a check cannot be completed. | the rule that any error, missing value or unknown case at a check produces a refusal or a halt, never a default that lets the action go ahead. |
| refusal | declining to do something. | an ordinary return value or error that says an action was not carried out. A call to the language model refused for revocation, call budget or a caveat never reaches the backend. |
| halt | a stop. | the run, or all runs of one language model, stopping with an error until a person records a resolution. A halt is never recorded as a trader's decision. |
| confused deputy | a program that holds authority and is tricked into using it for a caller that should not have it. | the case the per-trader handle is meant to rule out: each handle is bound to one trader, so an ask through it is counted against that trader and no other. |
| sealed backend | none; the term is baseAgent's. | a backend built from a frozen profile of settings, with the provider pinned and fallbacks off, that carries digests of exactly what it sends on every reply. |
| decision seam | in software, a seam is a place where one piece of behaviour can be swapped for another without changing the code around it. | the single handle through which one LLM trader's decision is requested. It has one operation and is bound to that trader. |
| approval file | a record that named people have agreed to something. | a committed file that names the approvers of a paid run and the exact configuration hash, commit, package hash and code identity they approved. It must be on the main branch or carry the operator's signature. |
| discipline | following a rule by choice or habit. | a rule the code follows but no mechanism enforces against code that sets out to break it. Every grant, handle and view in the Python code is discipline in this sense. |
| runtime boundary | a separation enforced while a program runs, such as a separate process or memory space. | a mechanism that makes an object unreachable to an agent's code, not merely unnamed. Neither experiment's Python code has one between agents; the operating-system launcher is one around a whole process. |
| authority root | the party from which all authority in a system is handed down. | the code that builds the simulation and its traders: it makes every handle, decides every set of grants, and keeps the manager. |
<!-- /import -->

### Other terms this report uses

<!-- import: ../../terminology/terms.json | view: meaning | ids: language-model,simulation,llm-trader,benchmark-trader,menu,unusable-reply,failure-to-quote,journal,replay,script-card,pinned -->
| Term | General meaning | In baseAgent |
|---|---|---|
| language model | a program trained on text that produces a reply to a prompt; here always a large one, reached as a remote service. | the remote service an LLM trader's handle reaches. It receives a prompt and returns text; it runs no code inside the simulation and holds no handle of its own. |
| simulation | a program that imitates a system by stepping simulated actors through time; agent-based modellers call it the "model". | one baseAgent run-time object that holds the market, the schedule and the traders, builds each trader with its set of grants, and steps the traders in turn. |
| LLM trader | a trading agent whose decisions are made by a large language model. | an ordinary trader in the simulation whose set of grants also holds access to the language model, and whose quote at each opportunity is the language model's choice from its menu. |
| benchmark trader | a trader whose behaviour follows a fixed, published rule and serves as a standard of comparison. | a trader whose decisions come from a rule in the simulation's own code: ZI-C, ZI-U, TAKE, ZIP, ZIP-posted, ZIP-tuned or GD. It runs in the same simulation as the LLM traders and calls no language model. |
| menu | a list of options to choose from. | the list of prices on the price grid that one trader may quote. A no-loss menu holds only prices at which the trader cannot lose (a buyer's at or below its value, a seller's at or above its cost); an unconstrained menu holds the whole price band. |
| unusable reply | none; the phrase is the project's. | a language model's reply that the strict parser cannot read as the number of one entry of the trader's menu, taken from the whole reply or from its first token. The recorded reasons are empty, out of range and unparseable. |
| failure to quote | a trader not posting a bid or an ask. | the recorded outcome of an unusable reply in the mode both experiments select: the trader posts nothing for that opportunity, the opportunity and its reason are written to the run's record, and no other trader's rule is substituted. The code and the specification call it a no-quote. |
| journal | a dated record of events; in computing, a log written before or as changes are made, so that work can be recovered. | one run's append-only file of records, each written to disk before the run goes on: the run's events, a request record before every call to the language model, and a receipt after it. |
| replay | playing a recording again. | re-running a recorded run with every recorded reply served in place of a new call to the language model, and comparing every event with the record. It checks the recorded run; it does not show that a new call would return the same reply. |
| script card | none; the term is baseAgent's. | the text handed to an LLM trader in place of a written prompt: the source code of the rule its benchmark twin runs, that rule's inputs, the payoff code, the menu and the reply format, all extracted from the running simulation, with a hash. |
| pinned | fixed to one exact version. | said of a run's inputs that are named by an exact identity and checked against it: the baseAgent commit and package hash, the configuration's hash, the interpreter version and the approval file, checked before a paid run starts; and the language model's provider and version, checked on each receipt that reports them. |
<!-- /import -->

### Accepted and excluded forms

<!-- import: ../../terminology/terms.json | view: forms | ids: least-authority,grant,set-of-grants,handle,attenuation,revocation,caveat,call-budget,fail-closed,sealed-backend,decision-seam,approval-file,discipline,runtime-boundary,manager,language-model -->
| Term | Also written | Not used | Notes |
|---|---|---|---|
| least authority | POLA; principle of least authority | `least privilege` | The rule is a property of the design. How strongly it is enforced depends on the mechanism; see "discipline" and "runtime boundary". |
| grant |  | `permission`; `privilege` | In the Python code used for Experiments 1 and 2 a grant is a rule the code follows, not a runtime barrier: code that set out to could reach past it (`baseagent/capability.py`). The label is an ordinary English word; review its ordinary uses before widening this register's scope. |
| set of grants | list of grants | `endowment` | "Endowment" is avoided in prose for economists, where it means a trader's initial holdings of goods or money. It remains the class name in the code (`baseagent/capability.py`). |
| handle | market handle | `capability` | "Capability" in computer security means an unforgeable token of authority. baseAgent's Python handles are not unforgeable, so the report does not use that word for them. What is narrow is a handle's public methods: a handle may keep a wider object in a private slot, and the handle for the language model has one method, `delegate_child`, that accepts another agent's id. |
| attenuation | attenuated; narrowed |  | Narrowing of a schedule view and caveats exist in the code; neither experiment uses them. |
| revocation | revoked |  | Available in both experiments' code; Experiment 1 did not use it. |
| caveat |  |  | Available in the code; neither experiment uses caveats. |
| call budget | budget |  | Experiment 1's market runs set 100 per trader, the most opportunities a trader can have, so it is a backstop that never binds. |
| fail closed | fails closed |  |  |
| sealed backend | seal |  |  |
| decision seam | seam |  |  |
| approval file | approval |  |  |
| discipline |  |  |  |
| runtime boundary | runtime barrier |  |  |
| manager |  |  |  |
| language model | LLM | `model` | The bare word "model" is not used in the report, because in agent-based modelling it means the simulation and here it would also mean the language model. |
<!-- /import -->

## The mechanisms that carry least authority

Least authority here means three things together: an agent starts with nothing, it is given only named handles, and
each handle does only what its purpose needs. Five mechanisms carry it.

1. **An explicit set of grants, empty by default.** An agent is built with a set of named handles and can ask for
   a handle only by a name in that set; any other name raises an error
   ([`capability.py:66-73`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/capability.py#L66-L73)). There is no global registry to look
   things up in, and a trader's own slots hold no reference to the simulation
   ([`agent.py:22`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/agent.py#L22)). A later grant can only add a new name, and a swap can only
   replace a name already held; each makes a new set and leaves the old one as it was
   ([`capability.py:82-106`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/capability.py#L82-L106)). Used by every trader in both experiments.
2. **Handles bound to one trader, with a short method list.** The market handle carries its owner and offers six
   methods, all about that owner or about public prices
   ([`zi_traders.py:141-171`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/markets/zi_traders.py#L141-L171)). The handle for the language
   model carries its trader and offers five: two that ask, one that adds caveats, one that hands part of its call
   budget to a new agent, and one that charges calls already made
   ([`manager.py:128-163`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/augment/manager.py#L128-L163)). Because the identity is fixed in the handle,
   an ask through it is counted against that trader. This is meant to rule out the confused deputy, and for asking
   it does. Used in both experiments.

   **The gap.** The budget hand-down, `delegate_child`, takes the id of the agent to receive the budget and does
   not check that the id is new. The manager then sets that id's call budget to the amount handed down
   ([`manager.py:209-236`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/augment/manager.py#L209-L236)). A handle could therefore name an existing
   trader, overwrite that trader's call budget, and receive a handle bound to that trader. It was written for
   agents that reproduce, which neither experiment has, and no experiment code calls it. It should be fixed before
   any design relies on one trader being unable to act for another.
3. **Attenuation that only narrows.** A view of the value schedule can be narrowed from named values to aggregate
   ones, and widening raises an error
   ([`information.py:222-227`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/markets/cda/information.py#L222-L227)). A handle for the
   language model can take added caveats and can never drop one
   ([`manager.py:140-145`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/augment/manager.py#L140-L145)). Neither experiment uses either form. What the
   experiments use is the simpler thing: each tier's views are narrow as built, and nothing wider is granted.
4. **One enforcement site for the language model.** The manager is the only holder of the backend. Every ask
   re-enters one method, which checks revocation, then the call budget, then the caveats, and only then calls the
   backend; a backend error comes back as an error value
   ([`manager.py:261-318`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/augment/manager.py#L261-L318)). The run's own client holds only a view of the
   seal, which has no method that calls the language model
   ([`decider.py:496-500`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/production/decider.py#L496-L500)); it asks through the handle of
   whichever trader the run names, and the ask is counted against that trader. Experiment 1's market runs set a
   call budget of 100 per trader. That is the most opportunities a trader can have in a run, so the budget is a
   backstop that never binds; the screens set none. Experiment 1 uses neither revocation nor caveats.
5. **A strict parser between the reply and the market.** The reply is text. Nothing in it is executed. The parser
   accepts a reply whose whole text, or whose first token, is an integer that indexes the trader's menu, and it
   cannot raise ([`llm_choice.py:59-78`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/augment/llm_choice.py#L59-L78)). In the mode both experiments
   select, anything else is a failure to quote. So the language model's authority over the market is one choice
   from a list that the simulation made. The parser, not the market handle, is what keeps an LLM trader on its
   menu: the market handle accepts any integer.

Three further mechanisms protect the run and its record. They are not authority controls on agents.

6. **Identity checks that halt.** A sealed backend with the provider pinned and fallbacks off, a comparison of
   every receipt's provider and version with the pinned ones, and a refusal to start a paid run unless the
   configuration, the code and the approval file all match
   ([`identity.py:554`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/production/identity.py#L554)).
7. **Fail closed.** At each check, an error or an unknown case refuses or halts. A call refused for revocation,
   call budget or a caveat never reaches the backend, and a halt is never recorded as a trader's decision.
8. **A journal written before the call.** Every request is on disk before it is sent, so what each handle was used
   for can be reconstructed and replayed ([`journal.py:39`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/production/journal.py#L39)).

## Features whose security is built into baseAgent

### What secures each feature, and its part in least authority

<!-- import: feature-security.csv | columns: id,feature,mechanism,pola_role | headers: #,Feature,Mechanism,Part in least authority | where: integrated=Yes -->
| # | Feature | Mechanism | Part in least authority |
|---|---|---|---|
| 1 | Each trader is built from an explicit set of grants | `Endowment` copies its handles when it is built. Asking for a name that was not granted raises `CapabilityError`. There is no global registry, and a trader's own slots hold no reference to the simulation. `augmented` only adds (a name already held is refused) and `replaced` only swaps names already held; each returns a new set and leaves the old one unchanged. | The base of least authority: an agent's authority is exactly its set of grants, and the default is none. |
| 2 | Every trader type runs on the same market code | `MarketHandle` is bound to one trader and has six methods: post that trader's bid, post its ask, read the best bid price, read the best ask price, read the ceiling, and read that trader's own fill. Each trader draws from its own random stream, derived from the run's seed and the trader's key. A learning trader also holds `ShoutFeed`: one listener and the public event log, which carries no identities and no values. | No trader can post for another, read the book, or read another trader's value through what it holds. |
| 3 | Institution and information set by the menu and views handed to the trader | Each view is read-only and returns public data or data about its holder only. Experiment 1's views are narrow as built: own value, own menu and rules, and in tier B the standing bid and ask, whether each is the holder's, and the trade count. Views are minted once, when the trader is built, and use no random draws. An LLM trader's prompt is rendered from that trader's own views. The menu lies inside the no-loss range unless the cell is unconstrained. | The information set and the action set are each the least the treatment names. |
| 4 | Access to the language model mediated per trader | The manager is the only holder of the backend. `ModelAccess` is bound to one trader and has five methods: two that ask (`ask`, `ask_tool`), `attenuate`, `delegate_child` and `charge`. Every ask re-enters the manager, which checks revocation, then the call budget, then caveats, and only then calls the backend; a backend error comes back as an error value, never as an exception in the trader's code. The run's client holds a `SealView`, which has no method that calls the language model; the client asks through the handle of whichever trader the run names. A trader with no handle is refused before any request is written. | The language model is reachable only through a trader's handle, and each ask is counted against the trader the handle is bound to. This narrows the confused deputy but does not close it: see the limit. |
| 5 | Unusable reply recorded as a failure to quote, never substituted (in the mode the experiments select) | The reply is plain text and nothing in it is run. A strict, length-bounded parser accepts a reply whose whole text, or whose first whitespace-separated token, is an integer that indexes the trader's menu; the rest of the reply is ignored, and the parser cannot raise. In the mode both experiments use, any other reply is a failure to quote: nothing is posted, and the reason is recorded. | The language model's authority over the market is one choice from a list the simulation made. |
| 6 | Pinned identity: sealed backend, provider and version check on each reply, approval before a paid run | The sealed backend is built from a frozen profile with the provider pinned and fallbacks off, and two digests of what is sent travel with every reply. The key never appears in a representation, in reply metadata or in an error text, and reaches `curl` on standard input. A continuous-integration run refuses to build a network backend. Each receipt's provider and version are compared with the pinned ones; a conflict halts that language model's runs. A paid run starts only if the configuration's hash, the commit, the package hash, the interpreter version and the approval file all match. | Authority to spend money and to produce study data belongs to a named, approved configuration, not to whoever starts the script. |
| 7 | Append-only journal, hashed event stream, replay from recorded replies | Each record is flushed and synced to disk before the run goes on. A request record is written before every call and a receipt after it. A resumed run applies a reply that was already received without asking again; a request with no receipt is asked again and counted as a further attempt. A replay that differs from the record at any event raises `ReplayMismatch` and stops. The SHA-256 of the event stream is stored with the result. | Not an authority control. It is the audit trail that shows what each trader's handle was used for. |
| 8 | Script cards: the trader is handed its rule's own code, inputs and payoff | The rule's source is read from its file and must compile to the code object that is running, or the card is refused (`StaleSourceError`). A rule with a default, a closure or a non-builtin global is refused. Each card carries its hashes and a pinned template hash. In Experiment 2 each trader holds one `ScriptDecision` with one operation, bound to that trader, which checks the card's text against its hash before asking. `check_single_path` refuses a run in which a trader lacks that seam, or holds a handle to the language model other than the one the run's custody asks through. | The trader is told exactly what its rule reads, and its request for a decision goes through its decision seam only. |
| 9 | Tool use by the agent (random-number tool) | A tool is one method of the trader's own random stream. A call is accepted only with exactly the arguments the rule itself would use, and only once per decision. A refused call makes the decision unusable; no other draw is substituted. Every call is logged on the card. | The arguments carry no power: the language model cannot read the stream, draw twice or reach another handle. |
| 12 | Check runners in the agentteams style | Offline commands that check the uniformity manifest, traces, event streams and run folders against their schemas and exit non-zero on a failure. None makes a network call except the opt-in drift check, which uses no key. | Verification, not an authority control. |
<!-- /import -->

### How it is enforced, where it is used, and its limit

<!-- import: feature-security.csv | columns: id,enforced_by,exp1,exp2_planned,limit | headers: #,Enforced by,Exp. 1,Exp. 2 (planned),Limit | where: integrated=Yes -->
| # | Enforced by | Exp. 1 | Exp. 2 (planned) | Limit |
|---|---|---|---|---|
| 1 | construction rule; refusal by name | Yes | Yes | Discipline in Python. `tests/test_core.py` shows code reading the set's private dictionary directly. A handle can itself hold a wider object in a private slot: Experiment 1's decision seam holds the run. |
| 2 | handle bound to one trader; narrow method list | Yes | Yes | Discipline in Python: the handle keeps the market in a private slot. The handle does not check the price or the side: it accepts any integer as a bid or an ask from any trader. |
| 3 | construction rule; the parser for the menu | Yes | Yes | Discipline in Python: the market and the schedule stay reachable through private attributes. The menu is kept by the trader's own code and by the parser, not by the market handle. Narrowing of a schedule view exists in the code and is used by neither experiment. |
| 4 | refusal at the enforcement site, before the call | Yes | Yes | Discipline in Python: `tests/test_augment.py` shows reflection reaching the backend. `delegate_child` accepts any trader's id and overwrites that trader's call budget, so one handle could cut another trader's budget or obtain a handle bound to another trader; no experiment code calls it. Experiment 1's market runs set a call budget of 100 per trader, which equals the most opportunities a trader can have, so it never binds; its screens set none. Neither revocation nor caveats are used. The remote service is not confined; it only returns text. |
| 5 | refusal at the parser | Yes | Yes | It limits what a reply can do. It does not judge what the reply says. The library's default mode does substitute the rule's own price; only the mode the experiments select substitutes nothing. |
| 6 | check that halts the run; refusal to start | Yes | Yes | For chat language models a reply that omits the provider or the version is counted, not refused. These checks establish identity, not behaviour. Experiment 2 adds a spend ledger on `dev/main`. |
| 7 | record; check that halts the run | Yes | Yes | A hash reveals a difference; it does not prevent an edit. |
| 8 | refusal to render; refusal to start | No | Yes | Discipline in Python: a closure's cells can be inspected. The custody code is on `dev/main` only. |
| 9 | refusal at the call | No | No | Not used in either experiment. |
| 12 | check with a failing exit status | No | No | Not on either experiment's run path. |
<!-- /import -->

### Where it lives

Paths are as at commit `317c9602` (`main` on 18 November 2026), except where marked. These are the files that hold the
securing code, so the lists differ from the companion report's.

<!-- import: feature-security.csv | columns: id,files | headers: #,Files | where: integrated=Yes | code: files -->
| # | Files |
|---|---|
| 1 | `baseagent/capability.py`; `baseagent/agent.py`; `baseagent/markets/cda/model.py` |
| 2 | `baseagent/markets/zi_traders.py`; `baseagent/markets/cda/capabilities.py`; `baseagent/model.py` |
| 3 | `baseagent/markets/cda/information.py`; `baseagent/markets/cda/exp1_prompt.py`; `baseagent/markets/cda/strategies.py` |
| 4 | `augment/manager.py`; `augment/caveat.py`; `baseagent/production/decider.py`; `baseagent/production/llm_runner.py`; `Projects/AgenticCapital/experiment1/sim/ac_sim02.py` |
| 5 | `augment/llm_choice.py`; `Projects/AgenticCapital/experiment1/sim/ac_sim02.py`; `augment/script/decide.py` |
| 6 | `augment/sealed.py`; `augment/backends/openrouter.py`; `baseagent/production/service.py`; `baseagent/production/llm_runner.py`; `baseagent/production/identity.py` |
| 7 | `baseagent/production/journal.py`; `Projects/AgenticCapital/experiment1/sim/ac_sim02.py` |
| 8 | `augment/script/extract.py`; `augment/script/card.py`; `baseagent/markets/script_seams.py`; `baseagent/production/script_custody.py` (dev/main only) |
| 9 | `augment/script/tools.py` |
| 12 | `baseagent/checks/` |
<!-- /import -->

## Features whose security is not, or not fully, built in

<!-- import: feature-security.csv | columns: id,feature,integrated,mechanism,pola_role,limit | headers: #,Feature,Built in?,Mechanism,Part in least authority,Limit | where: integrated=No (agentteams) -->
| # | Feature | Built in? | Mechanism | Part in least authority | Limit |
|---|---|---|---|---|---|
| 10 | Operating-system confinement launcher (from agentteams) | No (agentteams) | Wraps one process. On Linux: a read-only root, `NoNewPrivs`, and a separate network namespace unless it is started with `--egress host`. On macOS: a `sandbox-exec` profile whose enforcement is not verified. On any other system it refuses to run the command. | The only mechanism in this table that the operating system enforces. It limits a whole process, not one agent. | Not used in either experiment. The launcher is agentteams' file. |
<!-- /import -->

<!-- import: feature-security.csv | columns: id,feature,integrated,mechanism,pola_role,limit | headers: #,Feature,Built in?,Mechanism,Part in least authority,Limit | where: integrated=No (mathAgents) -->
| # | Feature | Built in? | Mechanism | Part in least authority | Limit |
|---|---|---|---|---|---|
| 13 | Lean formal layer: machine-checked theorems about the market institution | No (mathAgents) | Theorems about the formalized institution are checked by the Lean kernel. The accepted proofs use no `sorry`, no declared axiom, no `native_decide` and no `unsafe`, and stay within three standard axioms. The gates that run the kernel check and the name check come from the mathAgents package; a result is called proved only if the kernel report says so, and the proving agents cannot write files. | Assurance, not an authority control. The theorems assume each bid is at or below the trader's value and each ask at or above its cost. In the cells with a no-loss menu, that menu and the parser together are what make an LLM trader meet the assumption. | It proves properties of the formalized institution, not of the simulation code, and nothing in it runs during a market run. Two items are declared open in `STATUS.md`. This report did not run the build. Experiment 2's draft does not mention it. |
<!-- /import -->

<!-- import: feature-security.csv | columns: id,feature,integrated,mechanism,pola_role,limit | headers: #,Feature,Built in?,Mechanism,Part in least authority,Limit | where: integrated=Partly -->
| # | Feature | Built in? | Mechanism | Part in least authority | Limit |
|---|---|---|---|---|---|
| 11 | Goose agentic backend, agentteams option | Partly | The transport only builds the command and its environment. It has no slot that keeps a credential. A failed, timed-out or missing `goose` raises, and the manager returns an error value. The file documents that it must run under the launcher of feature 10; its default setting does not confine. | It weakens mediation: the agentic tool acts beneath the manager, so least authority then rests on feature 10 being switched on. | Not used in either experiment. |
<!-- /import -->

## Feature by feature

**Feature 1, the set of grants.** This is the base everything else stands on. Security here is a construction
rule: the authority root decides each trader's set when it builds the trader
([`cda/model.py:298-307`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/markets/cda/model.py#L298-L307)), and after that the trader can name
only what is in it. One further rule applies to any set that holds access to the language model: it may not also
hold a locale view made without a list of what it may expose, because such a view returns neighbouring agents as
objects, and those objects would bring their own handles with them
([`capability.py:59-64`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/baseagent/capability.py#L59-L64)).

**Feature 2, one market.** The benchmark traders and the LLM traders hold the same kind of market handle, so
neither kind can do more on the market than the other. A trader posts only as itself. The handle does not check
the price or the side, so staying on the menu is the job of the trader's code and, for an LLM trader, of the parser. Learning benchmark traders
also hold a feed of public events; the feed carries no identities and no values
([`cda/capabilities.py`](../../../../baseagent/markets/cda/capabilities.py)).

**Feature 3, the menu and the views.** A trader's information is the views it was granted and its actions are the
entries of its menu. Tier A and tier B of Experiment 1 are two sets of views. The security point is that the prompt
is built from the trader's own views and from nothing else, so a prompt cannot show one trader another's value.

**Feature 4, mediated access to the language model.** This is where the strongest checks are, because every one of
them runs before the backend is called. In Experiment 1's market runs each LLM trader holds two handles for this:
its handle for the language model, with a call budget of 100, and a decision seam bound to it. The run's client
asks through the handle of the trader the run names, and the request is journaled before the handle is asked.
Experiment 2 keeps the same shape, with a decision seam made for script cards. The gap described under mechanism 2
is in this feature.

**Feature 5, no substitution.** The parser is the whole of what a reply can do. In the mode the experiments use, a
reply that does not begin with a menu index changes nothing in the market. The library's default mode is different:
it substitutes the rule's own price, which is why a study has to choose the mode on purpose.

**Feature 6, pinned identity.** These checks protect the study, not the agents. They stop a run from quietly using
another provider, another version, other settings, other code or an unapproved configuration. The key is kept out
of every place a record or an error message could carry it.

**Feature 7, the journal and replay.** Not a limit on authority. It is the record that lets anyone check, after the
fact, that each handle was used as the rules say.

**Feature 8, script cards.** The card is refused unless the source it shows is the code that is running, so a
trader cannot be shown a rule that differs from the one its benchmark twin runs. Experiment 2's custody code also
refuses to start a run in which a trader lacks its decision seam, or holds a handle to the language model other
than the one the run's custody asks through. That code is on the `dev/main`
branch only.

**Feature 9, the random-number tool.** Designed so that offering a tool gives the language model no new authority:
the only accepted call is the one the rule would make, once. Neither experiment turns it on.

**Feature 10, the operating-system launcher.** The only runtime boundary among the thirteen, and it is around a
whole process. It is agentteams' file, and neither experiment uses it.

**Feature 11, the Goose backend.** An agentic tool placed behind the backend acts beneath the manager, where the
manager cannot see it. The file says so itself and says it must run under the launcher of feature 10, but its
default setting does not confine. Neither experiment uses it.

**Feature 12, the check runners.** Offline verification with a failing exit status. Neither experiment's run path
uses them.

**Feature 13, the Lean formal layer.** Assurance, not security. The Lean kernel checks theorems about the market
institution as formalized; the manuscript cites them and says they do not verify the simulation code. Its link to
least authority is one of specification: the theorems hold for any trader whose bid is at or below its value and
whose ask is at or above its cost. In the cells with a no-loss menu, that menu and the parser of feature 5
together are what make an LLM trader meet the condition; in the unconstrained cells nothing does, by design.
"Yes (cited)" in the tables means the manuscript cites the theorems. The gates that run the kernel come from the mathAgents package, not from baseAgent. This report did not
run the build.

## How strongly each mechanism holds

Three kinds of enforcement appear in the table, from weakest to strongest.

- **Discipline.** The grants, the handles and the views. The code follows the rule, and nothing stops code that
  reaches around it. The repository tests this limit on purpose:
  [`test_core.py:87`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/tests/test_core.py#L87) reads a set of grants' private dictionary, and
  [`test_augment.py:93`](https://github.com/jlcatonjr/baseAgent/blob/317c96021aa2c5fdc25167ce184afac696d1c4a6/tests/test_augment.py#L93) reaches the backend by reflection.
- **A check that refuses or halts.** The manager's checks, the parser, the identity checks, the replay comparison
  and the card's source check. These run every time and fail closed. They hold against mistakes and against
  anything a reply can contain. They sit in the same process as the code they check.
- **The operating system.** Feature 10 only.

The repository also holds other ways of running agents, under `wasm/` and `ports/`, that are meant to supply a
runtime boundary per agent. Neither experiment uses them, and this report did not examine them.

## Limits of this report

- It describes the mechanisms as the code states them, read at commit `317c9602`, which was `main` on 18 November 2026
  (the working copy was behind the remote), and on `dev/main` for Experiment 2's custody and spend code. The links to
  line numbers point at that commit. Since then four of the cited files have gained documentation only on `dev/main`
  (`capability.py`, `zi_traders.py`, `information.py`, `journal.py`); `manager.py`, which holds the gap, is unchanged
  there; later changes to `cda/model.py`, `decider.py` and `identity.py` were not reviewed. It did not run the test suite, and it is not a security review or a penetration test.
- An independent read-only audit checked the report against that same code on 26 November 2026 and found
  fourteen errors, which are corrected here. A second read-only pass compared the two reports and found fifteen inconsistencies,
  also corrected. That audit could not read `dev/main`, so the Experiment 2 claims rest
  on one reading, and it read the tool rules of feature 9 from the file's own description only.
- Each Experiment 1 cohort ran a pinned release (0.2.3 to 0.2.9). Those releases were not opened one by one.
- "Used in Experiment 2" means the registration draft of 26 November 2026 and the driver on `dev/main`. Neither is
  final.
- The remote language model service is outside every mechanism here. The simulation controls what is sent to it and
  what its reply can do, not the service itself.
- The repository's citation and claim audit has not been run on this report.

## Sources

- The code files named in the tables and the links above.
- `Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md`, draft 5, on `dev/main`.
- `augment/README.md`, for the two custody patterns and the stated limits.
