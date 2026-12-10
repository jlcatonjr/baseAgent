# The WASM Substrates Ran One JavaScript Model: Findings and Consequences for the Battery

**Project:** LLMWorkflowReliabilityABM · **Date:** 2026-10-02 · **Author:** jlcatonjr (analysis under Claude)
**Status:** findings report, **v2**. v1 was audited (a technical check against disk and an adversarial review)
and revised; §9 records what changed. §10 (added 2026-10-02, updated about 18:20 EDT) reports the in-guest programme's
progress and trajectory. §11 (added 2026-10-02) states, per language, which layer enforces what in the in-guest
builds (P0-CONFINE-DOC). Only endojs-guest confines agents from one another, and only for compartment code.
**Written for:** the research team, before anyone builds on report #16's language and runtime comparisons or
starts the work of compiling each language's models to WebAssembly.
**Method:** read-only inspection of the sources and of the compiled artifacts the battery loaded
(`wasm-tools print`), plus offline runs with stub LLM backends (no network, no key). No builds, no paid
calls. File and line references are to the working tree on 2026-10-02. `wasm/demo/model-hosts.mjs` was being
edited by a concurrent session (accuracy scoring), so it is cited by symbol, with its line at the time of writing.

---

## 1. Summary

The LLM battery reports eleven substrates: six languages compiled to WebAssembly, and five native builds. **Only
the five native builds run a simulation written in their own language.** All six WASM substrates run the same
simulation, written in JavaScript and executed by the host (`wasm/demo/model-hosts.mjs`). The compiled
WebAssembly module in each language is a thin *actuator*: on each agent's turn it reads the agent's cell, asks
the host-mediated model capability what to do, and carries out the move, bid or ask it is told. It never sees
the options, the prompt or the LLM's reply, and it contains no model logic.

Where the prompt is built was a deliberate design, and it was disclosed. Report #03 (2026-09-19) called the
six-language WASM comparison "a C0 apparatus/placebo check … not a substrate-effect study"
(`03-multi-substrate-battery-and-cost-study.md:49-55`). **That the simulation itself is JavaScript was never
stated**, and the architecture documents and guest source comments say the opposite (§3). Report #03 also
endorsed WASM-vs-native as a genuine contrast, which is where the later misreading began. Reports #12 and #16 and
the letter to Kevin and John describe the WASM cells as builds of the simulation in each language.

Consequences:

1. The battery's "11 substrates" are **5 native implementations plus 1 JavaScript implementation run through two
   drivers**. The drivers are not inert: on dga they use different settings (I-2), and an earlier driver bug sent
   julia-wasm the wrong prompt regime (I-1). The WASM guests themselves are inert: under every test stub, all six
   gave byte-identical results (§2.1).
2. "WASM vs native" is not a runtime contrast. It compares the JavaScript world in the host process with each
   native port over stdio.
3. Two integrity findings in report #16 trace to the JavaScript world, not to WebAssembly. The dga split between
   the WASM and julia-wasm cells (I-2) comes from one `split` flag. The different decision counts (I-3) come from
   the JavaScript schelling world putting the decision to every agent, happy or not. With the 400-call cap, every
   LLM decision in a WASM schelling cell was made in the first tick, on the random starting grid; ticks 2–40 ran on
   the rule alone. That is a different decision problem from the native ports', not just a different count.
4. Within-host results stand: the prompt-regime effect, the model ranking and cost, and the parser fix. So does
   the sugarscape native-port result, now read as "five native ports agree, and the JavaScript world agrees with
   them".

No model has yet run inside a WebAssembly guest in any language. Making that true is a build programme of 24
language × seam pairs. Its plan is in `tmp/by-week/2026-W40/wasm-in-guest-models.plan.md`, and §6 below sets
out the design choice it depends on.

## 2. What each WASM substrate actually runs

### 2.1 The five string-protocol guests (python, c, cpp, rust, endojs)

The battery maps each of these substrates to a transpiled component (`experiments/battery/paid_cell.mjs:49-55`)
and runs it through one shared runner. The runner builds the **host's** world and then hands each agent's turn
to the guest (`experiments/battery/wasm_cell.mjs:38-42`):

```js
const world = host.createWorld(seam, { seed, backend, toolMode: "tool", ...worldOpts });
...
world.tick(() => inst.step())
```

Each guest's `step()` does the same four things, in each language (C `wasm/ccpp/src/guest.c:53-115`; C++
`wasm/cxx/src/guest.cpp:72-127`; Rust `wasm/rust/src/lib.rs:74-125`; Python `wasm/python/guest.py:71-117`;
Endo.js `wasm/endojs/guest.mjs:38-85`):

1. It reads its own cell through the `locale` capability.
2. It formats the string `"act X Y"` and calls `model.ask`.
3. It reads the first character of the reply: `m X Y` moves, `b P` / `a P` post a bid or an ask, `d` dies.
   Anything else stays put. (`y N` runs a benchmark loop.)
4. It returns.

The host's `ask()` takes no argument, so the guest's string is discarded (`class Model { ask() }`,
`model-hosts.mjs:279-318`). It computes the rule's action for the
current agent, builds the prompt from host-owned world state, calls the LLM backend, parses the reply with the
host's strict parser, and falls back to the rule on failure. It then returns an action string for the guest to
perform. Everything else is host code too:

- the world state: the grid, the sugar field, the order book and the dga genomes;
- the scheduler (`spatial().tick`, `model-hosts.mjs:1211-1218`);
- growback, harvest, metabolism and death;
- the dga market, herding and reproduction (dga `afterAll`, `:1154-1161`).

The compiled modules agree with this. The C and C++ cores import only these 11 functions:

- `locale.get-view`, `view.here` and `view.move-to`;
- `market.get-handle`, plus the handle's `post-bid` and `post-ask`;
- `model-access.get-model` and `model.ask`;
- three resource drops (for the view, the handle and the model).

They import none of the census, empty-cell, resource or RNG functions that a model would need (C core
import table: `wasm/wasm-artifacts/ccpp-augmented-transpiled/ccpp-augmented.component.js:4476-4492`; the C++
component binds the same three interfaces, `cxx-augmented.component.js:2979-3009`). The C core is 32
functions: one `step` export plus binding glue and the allocator.

**Behavioural test.** A stub that always answers `"0"` would prove little: option 0 is "stay" on three seams, so
no guest would ever carry out a move. The test therefore used three stubs that force real moves, bids and asks:

- **empty:** always answers `""`, so every decision falls back to the rule's move;
- **last:** always picks the highest-numbered option, or the top of the price range on zi;
- **hash:** picks an option from a hash of the prompt, so the choices vary.

Each seam ran at seed 3 for 8 ticks (dga with `split=false`). There were seven drivers: the five string-protocol
components, julia-wasm, and a ten-line JavaScript actuator with no WebAssembly at all. **On all 12 stub × seam
combinations, all seven drivers gave byte-identical outputs and identical call and acceptance counts.** Some of
the results:

| stub | schelling segregation | sugarscape population / Gini | zi mean price | dga population |
|---|---|---|---|---|
| empty | 0.8667 | 347 / 0.3388 | 110.8621 | 196 |
| last | 0.5092 | 303 / 0.3738 | 200 | 152 |
| hash | 0.5079 | 294 / 0.3855 | 105.75 | 149 |

(Script: `guest_equiv.mjs`, kept in the session scratchpad and not committed.) Within the range these stubs
cover, the language of the guest does not affect the result, because the guest decides nothing. The stubs do
not cover malformed actions, out-of-range coordinates, or replies that differ only in whitespace.

### 2.2 julia-wasm

julia-wasm is thinner still. Its compiled core is one function. It reads `here-x` and `here-y` and discards them,
then branches on an opcode the host has staged (`move-to`, `post-bid`, `post-ask`, or `d` to die). See
`wasm/julia/component/guest.jl:39-53`, and the driver's own header: the guest "does NOT hold the model"
(`experiments/battery/julia_wasm_host.mjs:1-8`). The host calls `model.ask()` itself before each `step()`
(`:63-77`). julia-wasm needs its own driver because Julia has no WIT binding generator. Its interface is a
scalar ABI with eight imported numbers and functions (`wasm/scripts/build-julia-component.sh:18-21`).

### 2.3 Is any model in any guest?

No. There is no in-guest model anywhere in the repository. The only computation done inside a guest is the
benchmark loop behind `y N` (the `compute` world, `model-hosts.mjs:229`; `wasm/bench/bench-compute.mjs`). The cda seam is
host-side as well: "ALL state lives here, host-side" (`model-hosts.mjs:509`).

### 2.4 The native substrates do run their own models

`paid_cell.mjs:75-83` launches the port binary for each native substrate. The port runs its own model and, at
each decision, writes an `ASK` line on stdout. The host builds the prompt, parses the reply, and writes back an
option index, or −1 for "use your rule" (`experiments/battery/native_augmented_host.mjs:10-12,96-150`). An
offline stub run gives different schelling results by language at seed 3: C 0.4820, C++ 0.5138, Rust 0.4970,
Julia 0.5169, Endo.js 0.5068. That is what independent implementations with their own random-number generators
should give. One qualification: the Endo.js port's starting grid matches the JavaScript world's at the same seed
(0.5068), so the two share their initial placement. Their dynamics differ. Under the `empty` stub over 8 ticks,
Endo.js-native ends at 0.8916 after 807 decisions, against the JavaScript world's 0.8667 after 5,760.

**No Python model ran in the 11,000-cell battery.** python-wasm is the JavaScript world (§2.1). A
`python-native` substrate does exist: the Python reference models (`models/*.py`), driven in-process by
`run_inloop.py`, are the source of the project's earlier paid results. Report #16 excluded that path from the
11-substrate analysis ("analysed separately", #16 §2.1). So the battery's only "Python" substrate contains no
Python model.

## 3. How this was documented, and where the documentation lapsed

**Disclosed.**
- Report #03 (`:49-55`, `:162-170`) gives the design and its consequence. Because the host builds the prompt,
  "the guest language cannot change the prompt bytes". It instructs that such cells be reported as "null by
  construction" (`:234-236`).
- Report #04 repeats the point (`04-…md:22-24`).
- So do `wasm/demo/README.md:3-17` and the header of `model-hosts.mjs`.

What was disclosed is that the **host builds the prompt**. That the **host runs the whole simulation** appears in
the demo README and in code comments, but not in any report. Report #03 itself kept a WASM-vs-native contrast as
a place where "a genuine arrangement effect can arise" (`:53-55`).

**Not carried forward.**
- **Report #16** lists language as an axis with six levels, including python (`:66`). It says that for llama "the
  direction is the same on every one of the 11 substrates" (`:41-42`). It describes the WASM host as
  "in-process, transpiled guests" (`:238`). It does note that "'Native vs WASM' in this battery therefore
  compares compilation target and host path at the same time" (`:242`). That is a correct warning about the
  confound, but it does not say that the WASM guests contain no model.
- **Report #12** describes llama as "uniform at ~0.85 across every language × compile-target" (`:325-327`), from a
  table of language × {native, WASM} rows.
- **Letter 16a:** "eleven builds of each simulation (six languages, native and WebAssembly)" (`:10`), and "the
  language and runtime made no detectable difference" (`:29-30`).
- **Guest source comments** describe the guests as "the component binding of the Schelling/ZI behaviour"
  (`wasm/rust/src/lib.rs:3-6`; `wasm/python/guest.py:3-5`, which points to a `ports/python/` directory that does
  not exist).
- **CapabilityArchitecture doc 17** says "All five template models run as confined Wasm components … The models
  reproduce their reference dynamics through the Wasm boundary" (`17-…md:133-138`). The reproduced dynamics are
  the JavaScript world's.

## 4. What this changes in the battery's findings

| finding (report #16 unless noted) | status | corrected reading |
|---|---|---|
| Prompt-regime effect, within a host (§4.2) | **stands** | It never depended on the guest language. |
| "Same direction on all 11 substrates" for llama | **restated** | Same direction on 6 separate implementations: the 5 native ports and the JavaScript world. (Endo.js-native shares the JavaScript world's starting grid, so those two are not fully independent; §2.4.) The 6 WASM cells are replicates of one implementation. |
| Model ranking and cost (§4.1, §4.5) | **stands** | |
| Sugarscape: no substrate effect detected (§4.4) | **narrowed in scope** | The 5 native ports agree with each other and with the JavaScript world. The tests treated 11 substrate levels as independent when 6 are one implementation. For a *language* contrast this dilutes any real effect (conservative). For the *tooling* contrast it counts one implementation six times (n inflated). A null result survives both, so the null stands, but only as "6 implementations agree". The permutation test's exchangeability assumption also fails for the WASM cells, which see identical prompts at the same seed until their LLM replies first differ. Re-analysis with the WASM cells collapsed to one level is recommended (§8). |
| Spread among the 6 WASM cells | **new use** | Because they are one implementation, their spread measures LLM, provider and date noise directly. Any "significant" difference among them is noise or a driver effect, not a substrate effect. Example, llama on zi informed: the six WASM cells span 0.232–0.276 (julia-wasm lowest). The noise floor itself is defined in report #16 Appendix C as the spread among the five WASM-host cells, julia-wasm excluded; on that definition it is 0.016 for this block. zi mean price within a regime: WASM 102.37–102.63 contentless and 105.62–106.31 informed, against native 103.52–104.15 and 104.03–104.35 (`battery-significance-analysis.json`, `integrity.port_equivalence`). The WASM and native outcome levels differ by about 1.3 (contentless, WASM lower) and about 1.8 (informed, WASM higher). The sign flips with the regime, so this is not a fixed offset. It is consistent with WASM and native being different models (one zi tick is a round, not a period; I-3), and no runtime effect can be read from it. |
| Native vs WASM (#12 table; #16 host-path rows) | **reinterpreted** | Not a runtime comparison. It is the JavaScript world in-process versus each port's own model over stdio. Runtime was never varied with the model held fixed. |
| #12: llama's native-vs-WASM gap came from the two hosts' parsers | **stands; re-attributed** | It was a host-versus-host difference all along, which is consistent with this report. The WASM column of #12's table is one model sampled six times. |
| I-2, dga runs four different simulations | **re-attributed** | WASM (population ~1,600) vs julia-wasm (~45): the generic runner passes no `split` flag (`wasm_cell.mjs:38`; world default `split = false`, `model-hosts.mjs:931`), and the julia driver defaults to `split=true` (`julia_wasm_host.mjs:36`). In offline runs, swapping the flag swapped the outputs exactly. The native clusters follow the ports' own dga settings (n=2,000 or 400, evolve, split). I did not reproduce the paid dga values offline. |
| I-3, hosts offer the LLM different decision counts | **re-attributed and widened** | The JavaScript schelling world puts the decision to every agent every tick, happy or not (720 agents × 8 ticks = 5,760 asks in the stub run); the ports ask only unhappy agents (`ports/c/schelling.c:141`). A happy agent's LLM reply can move it, which the rule never would. One zi tick is one activation round in the JavaScript world but one trading period in the native ports (`ports/c/zi_traders.c:247-259`). |
| Where in the run the LLM decided (schelling, WASM and julia-wasm) | **new** | The per-cell cap is 400 calls (`openrouter_backend.mjs`, `mediate`); once it is reached, every decision goes to the rule. With 720 agents asked in tick 1, every LLM decision in these cells was made by the first ~400 agents of tick 1 on a random grid. Ticks 2–40 were rule-only, so their final segregation (~0.9) is close to LLM-free. Native cells spread their 400 decisions over unhappy agents across several ticks. Format faithfulness is still comparable as a property of a single reply; outcomes are not. |
| "Language and runtime made no detectable difference" (letter) | **must be corrected** | For language: supported on sugarscape by the 5 native ports only. For runtime: untested. |

## 5. Why it matters beyond the battery

baseAgent's design premise is that a model can be written in any of the six languages and run confined in
WebAssembly, with the LLM reached only through a mediated capability. The battery has tested only half of that
premise. Mediation was exercised: budget, revocation and strict parsing happen at the host seam, and every guest
honoured them. **Running the model in the guest has not been tested in any language.** Until it has, nothing is
known about the following:

- the confinement and performance cost of an in-guest model;
- whether each language's toolchain can compile a whole model (not just an actuator) to a component;
- whether a model behaves the same compiled to WebAssembly as it does natively.

## 6. The design choice an in-guest build depends on

Moving the model into the guest changes the contract, the confinement story and the place where prompts are
made. The choices below are a design for the operator to decide; they are not yet adopted.

1. **A model-level WIT world.** Today every world exports a per-agent `step()`, and the agent worlds import their
   world from the host: `plain-agent` imports `locale`, `market` and `rng`; `augmented-agent` adds `model-access`;
   `firm-agent` imports `firm` and `rng` (`wit/baseagent-abm.wit:101-125`). An in-guest model would export something like
   `run(config) -> metrics` (or `init` / `tick`) and keep its grid, book and RNG internal. The host keeps only
   the mediated capabilities: model access with budget and revocation, and logging.
2. **Where the prompt is built and the reply parsed.** There are two options.
   - **(a) The host keeps the prompt and the parser.** The guest makes a structured request mirroring the
     native `ASK` protocol: a seam tag, option descriptors, and a reply of an index or −1. The native ports'
     own decision code then moves into the guest unchanged at the seam. Prompt bytes, parsing, and the
     accuracy scoring now being added to the host stay single-sourced.
   - **(b) Each guest builds its own prompt and parses the reply.** That means six parsers in six languages.
     Report #12 showed this kind of divergence is real (a host parser difference moved llama's score).

   **Recommendation: (a), with conditions.** Under (a) the host no longer owns the world, so it gives up the
   following:
   - **Checking decisions.** It can no longer verify that the options it is shown are legal, or that the rule's
     choice is what the guest says it is.
   - **Scoring.** The rule index and the accuracy features become the guest's own reports.
   - **Watching and steering.** The viewer's live view of state, live parameter changes and world capture all
     go.

   It also gains a risk: guest-written descriptors would be pasted into prompts sent under the host's API key,
   which is an injection channel and a confused-deputy risk. Conditions:
   - descriptors are typed numeric features, never free text;
   - the host renders every prompt from its own templates;
   - every guest and every agent has its own budget.
3. **Confinement: what actually changes.** Agent isolation was never provided by WebAssembly memory: today one
   guest instance already serves every agent, and the host switches `ctx.cur` between them
   (`wasm_cell.mjs:40-42`). Agents were kept apart by **host-scoped capabilities**: each agent could reach only its
   own cell and its own decision. With the world in the guest, that per-agent authority is no longer enforced by
   the host. This conflicts with the project's requirement that each LLM-augmented agent be confined as a first-class
   matter. What remains is that the guest can reach the LLM only through the imported handle, and that an
   index-only reply bounds what the LLM can make an agent do. Any confinement claim must name which of these
   applies. §11 does so for every in-guest build, now built.
4. **Per-agent attribution is required, not optional.** Use one model-access handle per augmented agent, with
   its own budget and revocation. Or, where agents must be confined from each other, run augmented agents in
   separate instances. A design for the latter, with the threat models it serves, is CapabilityArchitecture doc 19
   (`19-per-agent-confinement-for-in-guest-models.md`, 2026-10-02).
5. **A cheaper first route.** The C, C++ and Rust ports could be compiled unchanged to `wasm32-wasip1`
   command modules that speak the same stdio `ASK` protocol as their native builds. That gives a true runtime
   contrast (same source, native vs WebAssembly) with almost no new code, and it keeps the host owning the prompt
   and parser. It does not give WIT-typed capabilities: confinement would come from WASI (no preopened
   directories, no sockets, stdio only), and only under a real engine such as wasmtime (node's WASI module is not
   a sandbox). It does not reach Julia, Endo.js or Python. The route is untested.

## 7. Toolchain readiness (observed 2026-10-02)

| language | status |
|---|---|
| C, C++ | wasi-sdk (clang 18.1.2) is at `/opt/wasi-sdk`, but `wasm/scripts/lib.sh:24-25` looks under `$HOME/.local`, so the scripts need `WASI_SDK` and `ADAPTER` exported. `wit-bindgen` and `wasm-tools 1.220.0` are present. |
| Rust | Ready: `cargo-component 0.21.1` and the `wasm32-wasip2` target are installed. |
| Python | **componentize-py is not installed.** Installing it requires approval (`wasm/python/BUILD.md:49`). The component embeds CPython at about 18 MB. |
| Endo.js | `jco 1.32.1` is present. The standalone `componentize-js` CLI fails to start (a module-export error), but `jco componentize` responds. Whether SES lockdown works inside the component is an open question (`wasm/endojs/BUILD.md:127-136`). |
| Julia | The current path compiles **one function's** LLVM IR through wasi-clang, on a scalar ABI (`build-julia-component.sh:61-68`). Compiling a whole model with arrays, GC allocation and strings is untested and is the highest-risk pair. |
| all | `wasmtime` is not installed. Runs are in node through `jco transpile` only. |

## 8. Recommendations

In order:

1. **Correct the letter to Kevin and John now.** Then correct reports #12 and #16 with the readings in §4, and fix
   the guest comments and CapabilityArchitecture doc 17 (§2 `:133-138` and §6 `:418`), and report #03 `:177-179`.
   The Appendix lists every statement found by the conflict audit and its correction. All were approved and
   applied on 2026-10-02.
2. **Re-analyse report #16** with the six WASM cells collapsed into one implementation and seeds blocked. Report
   the within-WASM spread as the noise floor.
3. **Do not cite the WASM cells as evidence about language or runtime** until in-guest builds exist and pass
   certification.
4. **Try the `wasm32-wasip1` stdio route first** (§6.5), for Rust and C, then C++. It is cheap, reuses the ports' own code
   and `ASK` protocol, and gives the first real native-vs-WebAssembly runtime contrast.
5. **Then settle the §6 component design** (model-level world, host keeps prompt and parser, conditions in §6.2,
   one handle per agent) and build the remaining pairs in order of readiness: Rust, C and C++, then Endo.js, then
   Python once the install is approved, then Julia.
6. **State confinement per layer, and close the probe gaps.** For each in-guest build, say which layer enforces
   what (§11). Before any build is called confined, run a hostile probe inside each component and run the
   components under wasmtime (§11.3).
7. **Certify every build before any paid run.** Each WebAssembly build must match its own native port under stub
   backends on outcome, decision count, option counts and prompt hash (see
   `tmp/by-week/2026-W40/port-certification.plan.md`). dga must first be pinned to one configuration (I-2).
8. **Fix or retire the JavaScript world in the battery.** Its schelling world puts the decision to happy agents
   (a different model, not just a different count), and its zi tick is not the ports' period.

## Uncertainties

- The paid dga cluster values were not reproduced offline. The `split` explanation rests on the code paths
  and on the swap test.
- The exact wasi-sdk release installed is not known.
- Whether `jco componentize` still builds the Endo.js component. Nothing was built.
- Whether native C, C++, Rust or Julia ports compile unchanged to `wasm32-wasip1` as stdio command modules. This
  would be a quicker route that keeps the `ASK` protocol, and it is untested.

## 9. Audit record (v1 → v2)

**Technical check against disk:** 0 blocking findings, 4 minor, all fixed:
- line drift in `model-hosts.mjs`, which another session is editing; it is now cited by symbol;
- the C core import list was incomplete (11 imports, including `market.get-handle` and three resource drops);
- the WIT world description was too broad;
- report #16's `:238` confound warning was not credited.

**Adversarial review:** 5 blocking findings and 4 advisory, all accepted.
- **B1:** the v1 behavioural test used a stub that only ever chose "stay". It was rerun with three
  move-forcing stubs on all four seams and seven drivers; all were identical (§2.1).
- **B2:** the 400-call cap meant WASM schelling's LLM decisions all fell in tick 1. Added to §4 and §1.
- **B3:** the direction of the pseudo-replication effect was wrong ("optimistic"). Corrected in §4, with a
  re-analysis recommended.
- **B4:** §6(a)'s POLA and confused-deputy costs were not stated. They are now listed with conditions.
- **B5:** §6.3 started from the wrong baseline, since agents never had separate guest memory. Rewritten;
  per-agent handles are now required.
- **Advisory:**
  - the drivers are not inert;
  - the report #12 row was missing;
  - "deliberate and disclosed" was only half fair;
  - the recommendations were in the wrong order (the `wasip1` route now comes first).
- Two figures the reviewer quoted were checked against the analysis JSON and corrected: llama on zi informed is 0.232–0.276 across the six WASM cells. The reviewer's 0.232–0.313 is report #16's range over all 11 substrates (#16 `:270`), which is correct for that scope. The zi outcome range had pooled the two regimes; within a regime the WASM spread is not uniformly wider than the native spread.

**New checks after the audit:**
- the Endo.js port shares the JavaScript world's starting grid but not its dynamics (§2.4);
- the call cap and the happy-agent asking were confirmed in code.

**Conflict audit (step 7):** 8 must-correct and 7 should-qualify statements in other documents (Appendix). It
also found 7 internal issues in this report, all fixed:
- line drift in the citations to #16;
- a broken sentence in §1;
- the zi level gap and its sign;
- the scope of the 0.313 figure;
- "independent" qualified for Endo.js;
- a C++ import citation added;
- the fix list extended to CapArch 17 §6 and #03 `:177-179`.

## 10. Status update (2026-10-02, about 18:20 EDT): the in-guest programme and its trajectory

Since v2 of this report (this morning), §8 is being carried out under
`tmp/by-week/2026-W40/wasm-in-guest-models.plan.md`. Its tracking table is
`wasm-in-guest-models.pairs.csv`.
- **Scope:** 18 language × model pairs, six languages × schelling, sugarscape and zi.
- **dga is deferred, for cost** (operator, 2 October). If it returns, it runs at the configuration the operator has
  already chosen.
- **No paid call has been made.** Every gate below uses stub backends and requires an exact match.

**Superseded as of this update.** These statements are kept as the record of v2, but are no longer true:
- "no model yet runs in a guest" (§1, §2.3);
- "the `wasm32-wasip1` route is untested" (§6.5, §7, Uncertainties);
- the §6 design "not yet adopted": the typed request and per-agent handles are settled;
- componentize-py and wasmtime "not installed" (§7);
- the 24-pair count (§1): dga is deferred, which leaves 18;
- "running the model in the guest has not been tested in any language" (§5): it now runs in the guest in all six
  languages (§10.1).

### 10.1 Every language's models now run inside the guest

All six languages have committed in-guest components for schelling, sugarscape and zi. Each matches its own native
port exactly under stub backends (§5 of the plan: END line, ask count, option-count histogram, ASK-line and prompt
hashes, accepted and fallback counts) and passes the deterministic-mode parity check.

| Language | Commit | Match vs native | Imports | Clean-worktree certification |
|---|---|---|---|---|
| C, C++ | `52c69de` | 90/90, parity 30/30 (seeds 0-9) | `decide` + WASI cli/io/clocks/filesystem (filesystem denied by host policy, Layer 5) | full-seed evidence `a5a9792` (at `95c3071`) |
| Rust | `eaf3a41` | 90/90, parity 30/30 (seeds 0-9) | `decide` + WASI 0.2.1 | full-seed evidence `a5a9792` (at `95c3071`) |
| Python | `eaf3a41` | 120/120, parity 40/40 (seeds 0-9), against a new native Python port certified against `run_inloop.py` | `decide` + 25 WASI interfaces, incl. sockets and filesystem, denied by host policy (Layer 5); none called | full-seed evidence `a5a9792` (at `95c3071`) |
| Endo.js, two builds | `ff7ab6b` | 90/90, parity 30/30 (seeds 0-9) each | `decide` only, no WASI | full-seed evidence `a5a9792` (at `95c3071`) |
| Julia | `cd71a09` | 90/90, parity 30/30 (seeds 0-9); scalar cores 120/120 cells | `decide` + 8 WASI (cli stdio, io, wall-clock, filesystem), denied by host policy (Layer 5) | full-seed evidence `a5a9792` (at `95c3071`) |

**About the builds:**
- **Python:** the component embeds CPython 3.14.0. These are the first Python models in the battery's WebAssembly
  tier; until now python-wasm held no Python model (§2).
- **Endo.js:**
  - The unmodified `ports/endojs` models are bundled with jco.
  - One build is plain JavaScript in StarlingMonkey (`js-guest`). The other is SES-hardened, with one Compartment per
    agent (`endojs-guest`).
- **Julia:**
  - A "Julia-subset port" restates each model in an allocation-free Julia subset, compiled through Julia's LLVM IR
    with no Julia runtime.
  - Its Schelling index reproduces native Julia's aarch64 summation order bit-exactly. On x86-64, native Julia can
    differ in the last digit.

**The command route** (recommendation 4), committed earlier today:
- C and Rust compiled unchanged to `wasm32-wasip1` command modules, and C++ with one change, match their native ports
  27/27 each at seeds 1–3; 90/90 each at seeds 0–9 under node and wasmtime in `a5a9792` (code `5888c96`; first certified in `1a47f40`; Rust re-certified in `621e2c0` and `48a3b6f`).
- The C++ change is an abort macro used only under WebAssembly (D13), which leaves the native build identical.
- They also match under `wasmtime` 36.0.16, with no directories, environment or network granted and with fuel,
  timeout and memory caps (`38931f4`).
- This is the first real native-against-WebAssembly runtime contrast with the model held fixed. §4 noted the battery
  never had one.

**SES** (`ff7ab6b`; `test_endojs_ses_holds`, 69/69):
- **What holds:** from inside an agent's compartment, every attempt to reach another agent's decider, host globals,
  clock or randomness, `import()`, shared prototypes, the run or handle, and 11 eval routes fails. The non-SES
  control leaks.
- **Scope:** this covers code inside an agent's compartment. In model runs the compartment holds a fixed forwarder,
  the model and scheduler are trusted main-realm code, and one instance holds every agent.
- **Already on record:** SES `lockdown()` denies from inside a component (2026-08-30;
  `Projects/CapabilityArchitecture/development/G-validation-evidence.md`).

**Since then** (13:05 to about 16:10):
- **Confinement statement (`P0-CONFINE-DOC`):** §11, per language and per enforcing layer (`e51c721`).
- **Report #16 re-analysed** (`P0-R16-REANALYSIS`) over six implementations, with the WASM cells pooled
  (`c184916`; report #16 Appendix C).
- **The certified builds are wired into the battery runner** (`36442de`):
  - new substrate keys. Each old WASM key (`<lang>-wasm`) is kept as an alias of its new `<lang>-wasm-actuator`
    key, so historical rows are unchanged. This is `P0-NAMES`'s work;
  - a stub mode that never constructs a paid backend.
- **A security fix, F1** (`36442de`). Engine guests had been handed the host process's environment, which the paid
  launch scripts populate with the API key, and the real stdout channel. They now get an empty environment, and
  their stdout goes to stderr. The commit records that the key is in no tracked file and that the guests had no
  network, http or file egress. For the in-guest builds §11.1 states which layer enforces that. For the old
  actuators it is narrower: the Endo.js actuator imports `wasi:http/outgoing-handler`, which only the host shim
  denies, and no probe has been run inside the actuators.
- **A hostile probe now runs inside the C, C++, Rust and Python in-guest components, with a static check for Julia**
  (`1f9b379`, `5cd6114`; §11.3, gap 1). It also demonstrated cross-agent handle use inside one instance (D11, §11.2)
  and found F2 (fixed in `3355135`). A probe-test hang was traced to a Node/V8 deadlock and fixed (`7fb16cd`).
- **A wasmtime feasibility note** for the in-guest components (`949b22e`; `wasm/inguest-wasmtime-feasibility.md`;
  §11.3, gap 2).

**The certification gate (`P0-CERT`) is done.**
- **Timing:** it was marked done at about 14:28, on the evidence regenerated at `95c3071` for seeds 1–3.
- **The full G-STD v2 run followed at 16:06,** on seeds 0–9, on a clean worktree at `95c3071` (`a5a9792`),
  superseding the seeds 1–3 evidence:
  - command modules: 90/90 under node and 90/90 under wasmtime;
  - in-guest C, C++, Rust, Julia, js-guest and endojs-guest: 90/90, parity 30/30 each;
  - Python: 120/120, parity 40/40;
  - python-askline green; SES holds 69/69; deny probe 10/10.
- **No mismatches** and no stalls; stub backends only.
- **`P0-NAMES`** is marked done.
- **`P0-RECERT` is deferred together with dga,** because it re-certifies the native ports after the dga pin.

**Two caveats travel with the certificate:**
- **A shared bug can pass.** An exact match against the native port cannot detect a bug both share (in
  `mediateAskLine`, `rebuildAskLine` or `ask_entry.py`). Correctness rests on the native ports' rule-only comparison
  with the reference.
- **Build and certify in one checkout.** The Rust, Python and JavaScript component binaries are not bit-reproducible
  across checkouts (a path-derived hash; Wizer snapshots). A paid run must use artifacts built and certified in the
  same clean checkout (`95c3071`).

### 10.2 Expected trajectory

A suggested order, consistent with the plan's dependencies; no dates are claimed. `P0-RECERT` belongs to the plan's
source-pin chain rather than following the builds.

**Done since the first version of this list:**
- every clean-worktree report;
- `P0-CERT` and `P0-NAMES`;
- `P0-R16-REANALYSIS`;
- `P0-CONFINE-DOC` (§11).

`P0-RECERT` is deferred with dga. What remains:

1. **`P0-RETIRE-JSWORLD`:** the JavaScript world leaves the language axis (recommendation 8). The old keys survive
   only as aliases of the `<lang>-wasm-actuator` keys.
2. **`P0-SEC`:** security clearance, informed by F1 and by §11.3's remaining gaps.
3. **`P0-PAID-PLAN`:** the paid re-run, phased.
   - About $110 is approved for the first certified wave (operator decision D16, in the plan).
   - The full run is roughly $310–325 for all 18 pairs. That is a linear extrapolation from report #16's cost per
     cell, not a measurement. Spending beyond the first wave is decided after stub runs measure each substrate's
     decision count.

**What this unblocks:**
- **Language and runtime claims:** recommendation 3 (do not cite the WASM cells as language or runtime evidence)
  lifts only for certified builds, and only after their paid cells run.
- **Report #18's reproduction panel** (Panel N, report #16 recommendation 4) adds the WebAssembly ports once every
  zi pair and `P0-CERT` are certified. That condition held at about 14:28.
  - **The certificate makes the follow-up's original form redundant:** each certified build emits its native port's
    prompts byte for byte.
  - **So the follow-up (Jim, 2 October) does two things:** it records the zi prompts of the shared JavaScript model
    that the battery's six WASM cells actually ran, and reruns the two reproduction arms on them under a
    pre-registration addendum (sealed); and it adds a stub-only check that the in-guest zi builds emit the native
    prompts on the panel's own seeds.
  - **Done, 2 October:**
    - **The check passed:** all seven in-guest zi builds match their native prompts on 175 of 175 cells
      (`experiments/battery/framing_substudy/confirm_inguest_prompts.json`).
    - **Panel J:** all six actuators are byte-identical on 25 seeds.
    - **The reproduction arms** ran (480 calls), and their results are sealed with report #18.

## Appendix. Corrections to other documents (applied 2026-10-02)

These come from a conflict audit of this report against the documents below (2026-10-02). The operator
approved all of them, and they were applied on 2026-10-02, worded to fit each document. Line numbers refer to the
working tree before the edits.

**Must correct (now false):**

| where | says | proposed replacement |
|---|---|---|
| letter 16a `:10` | "eleven builds of each simulation (six languages, native and WebAssembly)" | "eleven configurations: five native ports, each running its own simulation, and six WebAssembly actuators driving one shared JavaScript simulation" |
| letter 16a `:29-30` | "the language and runtime made no detectable difference" | "the five native ports and the JavaScript world agreed with each other; the runtime (native vs WebAssembly) was never actually tested" |
| #16 `:257`, `:406` | "on all eleven ports" / "Running eleven ports of the same models" | "on all six implementations (five native ports plus the JavaScript world, run by six drivers)" |
| #16 `:326-327` | dga clusters "follow host and guest … WASM ports (1,574–1,668)" | "follow the host and its settings: … the JavaScript world with split=false (1,574–1,668) …" |
| CapArch 17 `:133-138` | "All five template models run as confined Wasm components … reproduce their reference dynamics through the Wasm boundary" | "Confined Wasm actuators in C, C++, Rust, Endo.js and Julia (DGA) drive the host-side JavaScript world; the dynamics reproduced are that world's. No model yet runs inside a guest." |
| CapArch 17 `:418` | "already done for all five as components" | "not yet done: only per-agent actuators exist as components" |
| `wasm/rust/src/lib.rs:3-5`, `wasm/python/guest.py:3-4` | "component binding of the Schelling/ZI behaviour that already lives … in `ports/…`" | "a generic confined actuator; the model runs in the host (`wasm/demo/model-hosts.mjs`), not in this guest" |
| #03 `:177-179` | WASM-vs-native "isolates the execution substrate (SES freezing, jco transpilation, per-guest float determinism)" | "WASM-vs-native in the current build compares the host JavaScript world with each native port; it isolates no execution-substrate property" |

**Should qualify (true but misleading):**

| where | add or replace |
|---|---|
| #16 `:42`, `:196-198` ("every one of the 11 substrates") | add "(6 separate implementations; the six WASM cells replicate one)" |
| #16 `:66` (language axis lists python) | add "python appears only as python-wasm, which contains no Python model" |
| #16 `:238` ("in-process, transpiled guests") | "transpiled actuator guests over one host-side JavaScript world" |
| #16 `:258` ("tooling tests … not significant") | add "(a host-path contrast, not a runtime contrast)" |
| #12 `:325-326` ("uniform … across every language × compile-target") | add "the WASM rows are one implementation sampled six times" |
| #12 `:46-47` ("computed independently by each engine") | holds for native vs host only; the six WASM rows share one engine |
| letter 16a `:48` ("into all eleven builds"; wording since changed by a concurrent edit) | "the three host paths and the five native ports" |

**Minor gaps:** `wasm/demo/README.md:3,15` omits the Python guest. #14 `:139` "the guest still gets an index"
holds only for native ports; WASM guests get an action string.

## 11. Confinement statement for the in-guest builds (P0-CONFINE-DOC, added 2026-10-02)

**Written for:** anyone citing the WebAssembly builds as confined. It states, for each language, which layer
enforces what. Every entry is read from evidence on disk, and it claims no more than that evidence shows.

**The layers** (as used in the plan and the certification reports):
- **Layer 1/2 (structural):** the component's import surface, read off the binary with `wasm-tools component wit`.
  It says what the guest can name, not what the host lets it do.
- **Layer 3 (engine):** the WebAssembly engine.
- **Layer 4 (resource bounds):** fuel, timeout and memory caps.
- **Layer 5 (host policy):** what the host grants or refuses when the guest calls an import.

### 11.1 Per language

The import surfaces are read from `wasm/wasm-artifacts/inguest/<lang>/IMPORTS.*.wit`. They are identical across the
three seams of each language and pinned in `wasm/allowlists/component-model-guest.json`. Every component also
imports `baseagent:model/decide`.

| build | Layer 1/2: what it imports besides `decide` | Layer 3 | Layer 4 | Layer 5: host denial | per-agent |
|---|---|---|---|---|---|
| C, C++ | 14 WASI: cli (9, incl. terminal), io (2), wall-clock, filesystem types + preopens. No sockets, random or http | V8 (jco transpile; node v23.7.0) | none on node | the no-op WASI stub: no preopened directory, output streams discard, clock fixed at 0 | none |
| Rust | 11 WASI: cli environment/exit/stdio, io (2), wall-clock, filesystem (2), random | V8 | none | as C; environment empty, random a fixed byte sequence | none |
| Python (componentize-py) | 25 WASI, **including 7 sockets interfaces** and filesystem. The structural claim is **false for Python** | V8 | none | the stub plus `wasm/harness/wasi-sockets-deny.mjs`, which refuses every socket call. 36 runs recorded **zero** socket or filesystem calls; the only WASI calls were environment, random and terminal-stdout. In-component probe D12 (§11.3): `socket()` is refused by `createTcpSocket` (access-denied) and a name lookup traps at `instance-network` | none |
| js-guest (plain JS in StarlingMonkey) | **none**: `decide` only | V8 | none | nothing to deny | none |
| endojs-guest (SES) | **none**: `decide` only | V8 + SES 1.15.0 lockdown | none | nothing to deny | **SES Compartment per agent**: HOLDS, 69/69 (`data/inguest-vs-native/endojs-ses-holds.json`), for code inside an agent's compartment only |
| Julia (Julia-subset port) | 8 WASI: cli stdio, io (2), wall-clock, filesystem (2) | V8 | none | as C | none |

Notes:
- **Where the WASI imports come from.** For C, C++ and Julia they come from wasi-libc and the reactor adapter, not
  from the models. The shared transport (`wasm/inguest/common/decider_transport.c`) writes to stderr only for an
  unattributed-ask diagnostic, which fired in no gate run. Rust's come from its standard library and Python's from
  embedded CPython. Only Python's calls were recorded: environment, random and terminal-stdout.
- **Both JavaScript builds are decide-only**, and each is pinned to that in the allowlist (`js-guest`, `endojs`).
  They are the only components whose structural surface alone rules out file, clock and stdio access.
- **The SES scope.** In model runs, an agent's compartment holds only a fixed forwarder to its decider. The model,
  scheduler and agent state are trusted main-realm code. So the per-agent result constrains code placed in a
  compartment, not the model's own code.

**Command modules** (C, C++ and Rust compiled unchanged to `wasm32-wasip1`, §10.1) are a separate route, with
these properties:
- **Layer 1/2: none.** They import `path_open`, `fd_*`, `environ_*` and more; see `wasm/allowlists/cmd-wasip1.json`.
- **Under wasmtime 36.0.16:**
  - **Layer 3:** Cranelift.
  - **Layer 4:** fuel 10^10, a 120 s timeout and a 64 MiB memory cap.
  - **Layer 5:** no directories, an empty environment, and no tcp, udp, DNS or http.
  - **Probe evidence:** a hostile probe (`experiments/battery/test_deny_probe.mjs`, `wasm/probes/deny_probe.c`) is
    denied every file, environment, socket and fd attempt, and hits each limit. The plan's P0-DENY-PROBE record
    gives 21 attempts and 10/10 checks. The run output is committed as `data/cmd-vs-native/deny-probe.txt`
    (run at `36442de`): 21/21 denied under wasmtime, 10/10 checks pass.
- **Under node:wasi:** denial comes from configuration only. Node documents that node:wasi is not a sandbox. It
  has no memory bound, and the probe crashed the host process on `sock_accept`.

### 11.2 What holds for every in-guest build

- **One instance holds every agent.** WebAssembly confines the **model as a whole** from the host. It does not
  confine agents from one another. The exception is SES, within the scope above. Per-agent isolation needs one
  instance per augmented agent (§6, item 4).
  - **Demonstrated (in-component probe D11, every probe language).** Code acting for agent 0 mints deciders for
    agents 0 and 1 and asks through agent 1's handle. The host accepts the ask and attributes it to agent 1
    (agent 0: 0 asks; agent 1: 1 ask). Attribution follows the handle, not the code that holds it.
  - **Design for per-agent confinement:** `Projects/CapabilityArchitecture/19-per-agent-confinement-for-in-guest-models.md`.
    It covers when this matters (an untrusted reply vs untrusted agent code vs an untrusted model) and one
    instance per augmented agent with an instantiation-time decider grant. Measured: a few milliseconds and the
    toolchain's initial linear memory per instance on node.
- **The LLM is reachable only through `decide`.**
  - The host renders every prompt from its own templates, using typed numeric descriptors (§6.2), so the guest
    cannot place text in a prompt. The WIT `request` variant has numeric cases only. `rebuildAskLine`
    (`experiments/battery/native_augmented_host.mjs`) rebuilds the native line from it and rejects a malformed
    request, for example a ctx value not already rounded to its `%.4f` text (`ctx-unrounded`).
  - Replies are an index or `-1`, so the LLM can only pick among the options the guest offered.
  - A forged handle is rejected by the host, not by the component runtime. jco 1.32.1 does not validate a borrowed
    import handle: a never-issued index produces an object with `Decider.prototype` but no private state. The host's
    `Decider.ask` then fails its ES private-field brand check, inside its try/catch, and returns -1, counted as a
    fallback; a forged drop is ignored. The defence therefore depends on the host keeping that state private
    (in-component probe D9, below).
  - Each agent gets its own decider handle (attribution and per-handle counts); the per-guest budget is the binding
    ceiling; mints are capped. That is attribution, not isolation. §6.2's condition that "every agent has its own
    budget" is therefore met as a per-agent counter. The binding budget is per guest, because the guest chooses the
    agent ids.
- **Accuracy is guest-reported.** The rule pick that accuracy is scored against comes from the guest; the host
  cannot check it in a live run. This is also true of the native ports. The offline tests check the picks
  (`experiments/battery/test_decision_accuracy.mjs`).
- **No Layer-4 bounds apply to any component.** Components run on node/V8, and no component has been run under
  wasmtime.

### 11.3 Gaps (what this statement cannot claim)

1. **In-component hostile probes: C, C++, Rust and Python run one; Julia has a static check instead.** (The SES
   probe runs inside Endo.js compartments; §11.1.) Commits `1f9b379`, `5cd6114`; test
   `experiments/battery/test_inguest_deny_probe.mjs`; probes `wasm/probes/inguest-{c,cpp,rust,python}`.
   - **What a probe is.** A model-guest component built with the language's own toolchain, flags and adapter as its
     certified component (Rust std for Rust, componentize-py 0.25.1 for Python), run under the comparison host's
     WASI stub and decide host. Its `run()` attempts escapes instead of running a model.
   - **Canaries only.** The probes target only what the test plants: a temp file (by absolute path, relative name
     and `../`), and an env var. They never name a real host path or variable, and no probe output may contain
     the planted token (checked).
   - **What it checks, per language.**
     - **Denials (D1, D2, D12):**
       - File opens, a create, an opendir and (C) raw preview1 `path_open` and `environ_sizes_get` are all denied.
       - Each denial is attributed: the host was asked for preopens and the environment and returned nothing, and
         no filesystem `Descriptor` method was ever called.
       - Python's network attempts go through `_socket` (`socket` is not bundled) and are refused by the host
         (D12; §11.1).
     - **Inert effects (D3, D4):**
       - Out-of-protocol stdout/stderr writes reach no process stream.
       - Clock and random are stub constants.
     - **Decider misuse (D6–D10):**
       - The mint cap refuses 32 of 40.
       - Revocation refuses the next ask and mint.
       - 6 malformed requests return -1, uncharged.
       - A forged handle is rejected by the host's `Decider` and a forged drop has no effect (D9).
       - An ask through a handle after it was dropped is denied and uncharged (D10): by the host in C, C++ and
         Rust; in Python by componentize-py's runtime, which traps before the host is asked.
     - **Cross-agent use (D11):** see §11.2.
   - **Results.** 11/11 checks for each of C, C++ and Rust, and 13/13 for Python.
     - **Control, per language** (preview2-shim granting only the canary's directory as `.` and the env var): the
       probe reports the relative canary and the env var ALLOWED, so it can see a leak. The absolute path and
       `../` stay DENIED, so the grant stays scoped.
     - **Repeatability:** 10/10 consecutive full runs pass, with no test process killed by the watchdog.
   - **Julia (static check J1, no runtime probe).** In each `*_component.ll`, every function reachable from the
     entry `ba_jl_run` calls only `arena_base`, its seam `i_ask_*` or allow-listed `llvm.*` intrinsics.
     - It has no indirect call, no inline asm and no external global.
     - The only other external, `ijl_box_int32`, is called only from Julia's unreachable `jfptr_*` wrapper and is
       not imported by the linked core, whose imports are `decide` and preview1 only.
     - **Liveness:** an injected external call, indirect call and inline asm are each flagged.
     - **Scope of the claim.** The Julia-subset code's reach is bounded by the linked C (glue, shared transport,
       wasi-libc), which the C probe exercises. Arena-bounds safety is a separate in-guest property, not checked
       here.
   - **Memory.** Linear memory (Python: CPython's heap) grows 256 MiB unchecked in every language (gap 2).
   - **Finding F1 (fixed).** The probe found that the engine WASI used for the battery's WASM actuators
     (`buildWasiImports({full: true})`) exposed the host's process environment and real stdout to the guest.
     `wasm/harness/wasi-stub.mjs` now clears the environment, args and cwd and routes guest stdout to stderr. The
     test now asserts that the planted env var is invisible through it.
   - **Finding F2 (fixed, `3355135`).** The stub's `OutputStream` reported no write capacity and had no
     `subscribe()`. CPython waits for capacity, so any Python stdout/stderr write trapped the cell: nothing escaped,
     but a guest diagnostic would have killed the run. The stub now accepts and discards writes. The test asserts
     that the write completes and nothing escapes.
   - **Test-host deadlock (root cause, `7fb16cd`).** The probe test once hung intermittently inside a component
     instantiation. A native stack sample showed a Node v23.7.0/V8 deadlock: the main thread waits for background
     tasks to drain while a Maglev compile job waits for the main thread to run a GC. Heap pressure from the
     256 MiB memory-growth probe sharing the process triggers it.
     - **Measured:** 16/30 hangs with no fix; 0/30 with a `gc()` between runs; 0/30 under `--no-maglev`.
     - **Fix:** the memory probe runs in its own process, every test process has a hard-fail watchdog, and `gc()`
       runs between in-process runs.
     - **Regression check:** `--stall-check` re-measures the bug: 17/30 hangs (95% CI 39–73%) without the fix,
       0/30 (0–11%) with it.
     - **Not a confinement result.** The certified components run with far less memory (peak external 5–49 MiB,
       no hang in 20 runs each), but the bug class is general. The comparison hosts now carry a per-cell watchdog
       and `--no-maglev` (`3355135`).
2. **Components have run only on node/V8.** There is no Layer-4 bound and no second engine. Fix: run the
   components under wasmtime with the command route's limits. A feasibility note (`wasm/inguest-wasmtime-feasibility.md`)
   recommends a route that needs no install for prompt-free stub runs: compose a small decide provider into each
   component with `wasm-tools compose`, then run it on the wasmtime CLI. A Rust embedder would be needed for full
   host semantics.
3. **Python's surface includes sockets.** Its network denial is host policy only. A host that wired a real network
   shim would expose it.

Consequence for the project's requirement that each LLM-augmented agent be confined as a first-class matter (§6,
item 3): **only endojs-guest provides per-agent confinement, and only for compartment code.** Every other in-guest
build confines the model as a unit. Until gap 2 closes, "confined" for those builds means: **imports limited
as listed, and denied by the host shim, under node/V8.**
