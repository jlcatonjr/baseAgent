# 01 — Literature Review: Visualization, Provenance/Trace Capture, and In-Browser Scientific Rendering

**Project:** `Projects/VisualizationAndTrace/` · **Author:** Claude (Opus 4.8, ResearchTeam
literature-review role) · **Created:** 2026-09-07
**Citation style:** Chicago author-date (17th ed.). Every external source cited below is drawn
**verbatim** from an already-verified pool bibliography (`Projects/ABMComputation/`,
`Projects/ABMFrameworks/`, `Projects/CapabilityArchitecture/`); no reference is invented. Each entry
in `## References` embeds its URL/DOI. **Well-formed is not resolved:** a resolving DOI shows a source
exists, never that it supports the specific claim attached — claims that would need content this
review cannot re-open are marked accordingly.

---

## 1. Purpose and framing

This review situates baseAgent's visualization-and-trace subsystem in three external literatures:
(a) the visualization facilities of established agent-based modeling (ABM) platforms; (b) the standards
and documentation protocols that govern what an agent-based model must expose to be reproducible and
inspectable; and (c) the in-browser / sandboxed execution substrate on which baseAgent's viewer runs.
The aim is not to survey visualization broadly but to locate the *specific* design choice baseAgent
makes — a **language-neutral trace as the data spine, one renderer for all producers** — against the
prevailing pattern in the field.

## 2. Visualization in established ABM platforms

Agent-based modeling grew up with visualization tightly coupled to a *platform*. NetLogo, the most
widely used environment, embeds a live view of turtles and patches directly in its runtime; the
design paper describes an observer/turtles/patches/links model in which the visual view and the model
state are one integrated system (Tisue and Wilensky 2004), and the language's canonical software
citation frames it as an all-in-one modeling environment (Wilensky 1999). The standard pedagogy
teaches modeling and its on-screen view together, tied to the concrete NetLogo platform (Wilensky and
Rand 2015).

MASON is the platform that most sharply anticipates baseAgent's separation of concerns: its design
enforces a strict **model/visualization split** in which a model can detach from one visualizer and
attach to another, or change platforms mid-run, while the paper also advances a reproducibility claim —
guaranteed duplicable results across platforms (Luke et al. 2005). Repast Simphony couples a JVM model
runtime to rich spatial/network views and integrated data logging (North et al. 2013); Mesa pairs a
Python model with a browser-based visualization and a `DataCollector` (Kazil, Masad, and Crooks 2020;
Mesa project 2025); Agents.jl provides a Julia model runtime with its own plotting and interaction
facilities (Datseris, Vahdati, and DuBois 2022). In every case the visualizer is a *component of the
platform*: the renderer knows the platform's in-memory agent representation.

**The contrast baseAgent draws.** The MASON model/visualization split is architectural but stays within
one language and one in-memory object model — visualization is decoupled from a *given* model, not from
the *language* the model is written in (Luke et al. 2005). baseAgent generalizes this one step further:
its renderer knows nothing about any agent object, only about a serialized data contract
(`viz/trace-schema.md`:66–69 `[INTERNAL]`), so a C, Rust, Julia, Endo.js, or Python run is rendered by
the same template unchanged. The field's dominant pattern is *platform-coupled visualization*;
baseAgent's is *contract-coupled visualization*. This is the review's load-bearing distinction, and it
rests on the MASON split as the closest prior art rather than on a claim of novelty *ex nihilo*.

## 3. What a model must expose: documentation and reproducibility standards

The ABM community's answer to a communication and replication crisis is the ODD protocol (Overview,
Design concepts, Details), which standardizes how a model is *described* so others can re-implement and
check it (Grimm et al. 2006). ODD has been revised twice as adoption exposed ambiguities (Grimm et al.
2010) and, in its current form, frames itself explicitly around clarity and replication (Grimm et al.
2020). The reproducibility problem ODD addresses is real and hard: independent re-implementation of
published ABMs has repeatedly failed to reproduce the originals' conclusions (Edmonds and Hales 2003),
and the "docking" methodology exists precisely because agent-based results can be platform- and
implementation-dependent (Axtell et al. 1996).

**Relevance to a trace schema.** ODD standardizes the *description* of a model — its rules, scheduling,
and design concepts — for a human re-implementer (Grimm et al. 2020). It does not standardize a
*machine-readable record of a run*. baseAgent's `baseagent-trace/v1` occupies the complementary slot:
it is not a description of the model but a serialized artifact of one execution — frames, series, and
events — that any renderer can consume and that a downstream run can replay
(`viz/trace-schema.md`:44–58 `[INTERNAL]`). Where ODD makes a model *re-describable*, the trace schema
makes a *run* re-renderable and, via record→replay, re-inspectable. The two are orthogonal answers to
adjacent reproducibility problems; a trace does not discharge ODD's documentation burden, and this
review does not claim it does. The schema's own reproducibility rule (include a `seed`; the same seed
must yield the same trace) is an internal determinism obligation, weaker than cross-platform bit
alignment and explicitly stated as such (`viz/trace-schema.md`:54–57 `[INTERNAL]`).

## 4. Provenance and trace capture

The record→replay relationship the viewer implements — a live or wasm run can be downloaded as a
`baseagent-trace/v1` file and later replayed by the trace engine (`docs/viz-execution-modes-report.md`:
78–83 `[INTERNAL]`) — is a provenance idea: the run is captured as data that carries no live authority
(`docs/viz-execution-modes-report.md`:53–56 `[INTERNAL]`). The external ABM literature's nearest
analogues are the alignment/docking studies, which capture and compare *results* across independent
implementations to test whether they agree (Axtell et al. 1996; Edmonds and Hales 2003). baseAgent's
trace makes that comparison mechanical at the visualization layer: a Python trace and a Rust trace of
the same model render in the same panel because they share the data contract
(`docs/viz-execution-modes-report.md`:129–131 `[INTERNAL]`), turning cross-language docking into a
render-time overlay rather than a manual re-implementation exercise. This review notes the analogy at
the level of methodology, not as a claim that the trace subsystem performs statistical alignment (it
does not; it renders).

## 5. In-browser scientific rendering and its confinement substrate

baseAgent's viewer is unusual among ABM tools in that it runs the model **live in the browser under a
hardened object-capability runtime**, not merely as a plotting front-end. The confinement substrate is
documented in the capability literature the framework relies on: SES (Secure ECMAScript) provides
`lockdown()`/`harden()` so that, by default, compartments receive no ambient authority and no
host-provided APIs such as `fetch` (Agoric/endojs, SES Guide; Agoric/endojs, SES README). The wasm
mode's boundary is the WebAssembly Component Model, whose WIT interface layer defines the typed,
unforgeable capability handles a guest may name (Bytecode Alliance, WIT), and JavaScript itself can be
compiled into such a component with host access disabled by default (Bytecode Alliance, ComponentizeJS;
Bytecode Alliance, Component Model Introduction).

These sources ground the viewer's *substrate*, not its pixels. The framework's own honest ceiling is
explicit that the literal canvas/SVG rendering and pointer interactions are browser-only and not
captured in the build sandbox (`viz/README.md`:77–91 `[INTERNAL]`); what is validated in-session is the
*data path*, not the rendered image (`viz/check_render.mjs`:1–9 `[INTERNAL]`). This review therefore
treats the in-browser rendering claim as **substrate-grounded and behaviour-validated, pixel-unverified
in-session** — the same altitude the framework itself asserts.

## 6. Synthesis: where baseAgent sits

The external literature establishes three things this project builds on. First, ABM visualization has
historically been platform-coupled, with MASON's model/visualization split the closest prior move
toward decoupling (Luke et al. 2005; Tisue and Wilensky 2004; North et al. 2013; Kazil, Masad, and
Crooks 2020; Datseris, Vahdati, and DuBois 2022). Second, the community's reproducibility standard
(ODD) governs model *description*, leaving a machine-readable *run record* as a complementary,
unfilled slot (Grimm et al. 2006, 2010, 2020; Edmonds and Hales 2003; Axtell et al. 1996). Third, the
capability substrate that lets a model run confined in the browser is documented and real, while the
rendered image remains a browser-only artifact (Agoric/endojs SES Guide and README; Bytecode Alliance
WIT, ComponentizeJS, Component Model Introduction). baseAgent's contribution, developed against this
backdrop in Docs 02–03, is the **language-neutral trace as the shared data spine with one renderer**,
extending MASON's decoupling from *model-independent* to *language-independent* and pairing it with a
capability-confined live mode.

## 7. UNVERIFIED / excluded from load-bearing use

- No source in the available pool is specific to **in-browser D3 rendering of ABMs** or to **W3C PROV /
  formal provenance models**. Claims in §4–§5 about provenance and browser rendering are therefore
  argued by analogy to the docking/alignment literature and grounded in the framework's own internal
  files, not asserted from a dedicated external source. A future pass wanting a load-bearing external
  citation for formal provenance or for D3-in-science would need to fetch and verify one; none is
  fabricated here.
- The reproducibility claim attributed to MASON (cross-platform duplicable results) is cited at the
  altitude of the paper's abstract as recorded in the pool `.bib` note (Luke et al. 2005); this review
  did not re-open the MASON paper body and does not assert the claim beyond that altitude.

## References

> Each entry is on a single line and ends with its source link (URL/DOI), copied from
> `references/bibliography.bib`, per `docs/citation-claim-audit-protocol.md` Dimension A.

Axtell, Robert, Robert Axelrod, Joshua M. Epstein, and Michael D. Cohen. 1996. "Aligning Simulation Models: A Case Study and Results." *Computational and Mathematical Organization Theory* 1 (2): 123–141. https://doi.org/10.1007/BF01299065

Datseris, George, Ali R. Vahdati, and Timothy C. DuBois. 2022. "Agents.jl: A Performant and Feature-Full Agent-Based Modeling Software of Minimal Code Complexity." *SIMULATION* 100 (10): 1019–1031. https://doi.org/10.1177/00375497211068820

Edmonds, Bruce, and David Hales. 2003. "Replication, Replication and Replication: Some Hard Lessons from Model Alignment." *Journal of Artificial Societies and Social Simulation* 6 (4): 11. https://www.jasss.org/6/4/11.html

Grimm, Volker, Uta Berger, Finn Bastiansen, Sigrunn Eliassen, Vincent Ginot, Jarl Giske, John Goss-Custard, et al. 2006. "A Standard Protocol for Describing Individual-Based and Agent-Based Models." *Ecological Modelling* 198 (1–2): 115–126. https://doi.org/10.1016/j.ecolmodel.2006.04.023

Grimm, Volker, Uta Berger, Donald L. DeAngelis, J. Gary Polhill, Jarl Giske, and Steven F. Railsback. 2010. "The ODD Protocol: A Review and First Update." *Ecological Modelling* 221 (23): 2760–2768. https://doi.org/10.1016/j.ecolmodel.2010.08.019

Grimm, Volker, Steven F. Railsback, Christian E. Vincenot, Uta Berger, Cara Gallagher, Donald L. DeAngelis, Bruce Edmonds, et al. 2020. "The ODD Protocol for Describing Agent-Based and Other Simulation Models: A Second Update to Improve Clarity, Replication, and Structural Realism." *Journal of Artificial Societies and Social Simulation* 23 (2): 7. https://doi.org/10.18564/jasss.4259

Kazil, Jackie, David Masad, and Andrew Crooks. 2020. "Utilizing Python for Agent-Based Modeling: The Mesa Framework." In *Social, Cultural, and Behavioral Modeling (SBP-BRiMS 2020)*, Lecture Notes in Computer Science 12268, 308–317. Springer. https://doi.org/10.1007/978-3-030-61255-9_30

Luke, Sean, Claudio Cioffi-Revilla, Liviu Panait, Keith Sullivan, and Gabriel Balan. 2005. "MASON: A Multiagent Simulation Environment." *SIMULATION* 81 (7): 517–527. https://doi.org/10.1177/0037549705058073

Mesa project (Project Mesa). 2025. *Mesa: Agent-Based Modeling in Python (Documentation).* https://mesa.readthedocs.io/latest/

North, Michael J., Nicholson T. Collier, Jonathan Ozik, Eric R. Tatara, Charles M. Macal, Mark Bragen, and Pam Sydelko. 2013. "Complex Adaptive Systems Modeling with Repast Simphony." *Complex Adaptive Systems Modeling* 1 (3). https://doi.org/10.1186/2194-3206-1-3

Tisue, Seth, and Uri Wilensky. 2004. "NetLogo: Design and Implementation of a Multi-Agent Modeling Environment." In *Proceedings of the Agent 2004 Conference on Social Dynamics*. Chicago, IL. https://ccl.northwestern.edu/2013/netlogo-agent2004c.pdf

Wilensky, Uri. 1999. *NetLogo.* Center for Connected Learning and Computer-Based Modeling, Northwestern University, Evanston, IL. http://ccl.northwestern.edu/netlogo/

Wilensky, Uri, and William Rand. 2015. *An Introduction to Agent-Based Modeling: Modeling Natural, Social, and Engineered Complex Systems with NetLogo.* Cambridge, MA: The MIT Press. https://mitpress.mit.edu/9780262731898/an-introduction-to-agent-based-modeling/

Agoric/endojs. n.d. *SES Guide: lockdown, harden, Compartment (Hardened JavaScript).* https://github.com/endojs/endo/blob/master/packages/ses/docs/guide.md

Agoric/endojs. n.d. *SES (Secure ECMAScript) — package README.* https://github.com/endojs/endo/blob/master/packages/ses/README.md

Bytecode Alliance. n.d. *WebAssembly Component Model: WIT (world, interface, resource, own/borrow).* https://component-model.bytecodealliance.org/design/wit.html

Bytecode Alliance. n.d. *ComponentizeJS: JavaScript to WebAssembly Component.* https://github.com/bytecodealliance/ComponentizeJS

Bytecode Alliance. n.d. *WebAssembly Component Model: Introduction (WASI 0.2 as WIT definitions).* https://component-model.bytecodealliance.org/introduction.html
