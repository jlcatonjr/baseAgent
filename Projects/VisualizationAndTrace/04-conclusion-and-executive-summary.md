# 04 — Conclusion and Executive Summary: Visualization and Trace

**Project:** `Projects/VisualizationAndTrace/` · **Author:** Claude (Opus 4.8, ResearchTeam
primary-producer role) · **Created:** 2026-09-07
**Citation style:** Chicago author-date. Internal claims are path-grounded `[INTERNAL]` (Docs 02–03);
external claims reuse the verified pool (Doc 01). Well-formed is not resolved; uncertain items are
marked UNVERIFIED.

---

## Executive summary

baseAgent's visualization-and-trace subsystem is a small set of files that carry a large architectural
idea: **one language-neutral data contract, one renderer, many producers and confinement tiers.**

- **The contract.** `baseagent-trace/v1` is a single JSON shape — `schema` + `model` required,
  everything else optional — that any language port emits and the one D3 template renders without
  knowing the producing language (`viz/trace-schema.md`:3–5, :46, :69 `[INTERNAL]`). It carries frames
  (spatial `cells` + agent-overlay `agents` + per-tick `scalars`), named `series`, and point `events`
  (`viz/trace-schema.md`:23–41 `[INTERNAL]`).
- **The three modes.** The viewer drives a model in exactly one of three ways per model/language cell:
  **trace** (replay a pre-recorded native run, no browser compute), **live** (compute `step()` now in
  JS under SES Layer-A `lockdown()`/`harden()`), or **wasm** (compute the agent decision now inside a
  jco-transpiled component under Layer-B, requiring built artifacts)
  (`docs/viz-execution-modes-report.md`:15–26 `[INTERNAL]`). All three share the L0 core model and the
  L3 data contract; they differ at L1 (where `step()` runs) and L2 (what confines it)
  (`docs/viz-execution-modes-report.md`:35–83 `[INTERNAL]`).
- **The rendering engine.** `viz/index.html` locks SES down first, then dynamically imports the Endo.js
  models and the wasm host; a uniform `LiveEngine` interface lets trace, live, and wasm engines plug
  into one canvas-grid + agent-overlay + D3-charts renderer and one `requestAnimationFrame` playback
  loop with decoupled speed/refresh controls; a `record()` accumulator lets any live/wasm run be
  downloaded as a `baseagent-trace/v1` file (`viz/index.html`:200–220, :240–243, :510–520, :713–790
  `[INTERNAL]`). D3 v7.9.0 and SES 1.13.1 are vendored so the page runs offline
  (`viz/index.html`:7–11 `[INTERNAL]`; `viz/vendor/d3.v7.min.js`:1, `viz/vendor/ses.umd.js`:1
  `[INTERNAL]`).
- **The validation ceiling.** `check_render.mjs` replays every d3 render computation (scales, scalar
  ramp, line path, bisector hover, events/CE scatter) against all sample traces using the same vendored
  d3 loaded the browser way, exiting non-zero on any NaN/bad-shape failure
  (`viz/check_render.mjs`:1–9, :29–100 `[INTERNAL]`). This proves the **data path**, not the pixels: the
  literal canvas/SVG rendering and pointer interactions are browser-only and not captured in-session
  (`viz/README.md`:77–91 `[INTERNAL]`).

## Synthesis: what the subsystem demonstrates

The subsystem is the framework's thesis made watchable. The external ABM literature shows visualization
has historically been *platform-coupled* — the renderer knows the platform's in-memory agent objects —
with MASON's model/visualization split the closest prior move toward decoupling (Luke et al. 2005;
Tisue and Wilensky 2004; North et al. 2013; Kazil, Masad, and Crooks 2020; Datseris, Vahdati, and
DuBois 2022). baseAgent pushes decoupling one axis further: from *model-independent* to
*language-independent*, by inserting a serialized contract between producer and renderer
(`viz/trace-schema.md`:5–8, :66–69 `[INTERNAL]`). The community's reproducibility standard, ODD,
governs model *description* for a human re-implementer (Grimm et al. 2006, 2010, 2020); the trace schema
fills the complementary slot of a machine-readable *run record* that a renderer consumes and a
downstream run can replay (`docs/viz-execution-modes-report.md`:78–83 `[INTERNAL]`) — the two are
orthogonal, and a trace does not discharge ODD's documentation burden.

The three-mode design also makes the framework's confinement story legible in a single screen: the
`trace + live + wasm` selection places one core model on the spectrum data-only → Layer A (SES) →
Layer B (wasm sandbox), all meeting at one data contract
(`docs/viz-execution-modes-report.md`:149–152 `[INTERNAL]`). The confinement substrate is real and
documented — SES compartments receive no ambient authority by default (Agoric/endojs, SES Guide), and
the wasm boundary is the WIT-typed Component Model (Bytecode Alliance, WIT) — but the viewer's own
honesty constraints keep the claims at the right altitude: trace has no view-time boundary, wasm is
behaviour-validated in-browser with the structural guarantee only under wasmtime, and live degrades to
discipline-only if SES fails to lock (`docs/viz-execution-modes-report.md`:188–196 `[INTERNAL]`).

## Open items and honest ceiling

1. **Pixels are browser-only.** No in-session evidence exists for the rendered canvas/SVG image or
   pointer interactions; the sandbox has no browser (`viz/README.md`:77–91 `[INTERNAL]`). The validated
   claim is the data path, not the visual output.
2. **wasm mode needs built artifacts.** The wasm engines require operator-built artifacts under
   `wasm/wasm-artifacts/<lang>-augmented-transpiled/`; absent them the viewer shows a "build the
   artifacts" message (`viz/index.html`:396–403, :699–703 `[INTERNAL]`; `viz/README.md`:44–46
   `[INTERNAL]`). This reading did not instantiate them.
3. **Stale sample fixtures.** `viz/samples/` contains four older `*-wasm` / `wasm-*` fixtures not
   referenced by any current MATRIX cell (`viz/index.html`:450–492 `[INTERNAL]`; Doc 03 §8). They are
   candidates for a `@cleanup` review but were left untouched (non-destructive default).
4. **No dedicated external source for browser-D3-scientific-rendering or formal provenance.** Doc 01
   §7 marks this UNVERIFIED: the provenance and in-browser-rendering discussion is argued by analogy to
   the docking/alignment literature (Axtell et al. 1996; Edmonds and Hales 2003) and grounded in
   internal files, not in a dedicated verified external citation. None was fabricated.
5. **C++/Rust/Julia emitters are operator-OOB.** Their trace emitters are authored in `ports/` but
   their build/run is blocked in-session (`viz/trace-schema.md`:67–68 `[INTERNAL]`); the shipped
   non-Python fixtures were produced operator-side, and this project verified their *presence and
   consumption path*, not their regeneration.

## Audit readiness

This project is left audit-ready but does not self-certify. A clean `check_render.mjs` run and the
resolving pool DOIs are *navigation for a human to confirm*, never proof of non-fabrication. The
orchestrator's citation-and-claim audit (05) is the gate; every internal claim here and in Docs 02–03
cites a file:line the auditor can open, and every external claim reuses a verbatim pool `.bib` entry
listed in `references/bibliography.bib`.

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

North, Michael J., Nicholson T. Collier, Jonathan Ozik, Eric R. Tatara, Charles M. Macal, Mark Bragen, and Pam Sydelko. 2013. "Complex Adaptive Systems Modeling with Repast Simphony." *Complex Adaptive Systems Modeling* 1 (3). https://doi.org/10.1186/2194-3206-1-3

Tisue, Seth, and Uri Wilensky. 2004. "NetLogo: Design and Implementation of a Multi-Agent Modeling Environment." In *Proceedings of the Agent 2004 Conference on Social Dynamics*. Chicago, IL. https://ccl.northwestern.edu/2013/netlogo-agent2004c.pdf

Agoric/endojs. n.d. *SES Guide: lockdown, harden, Compartment (Hardened JavaScript).* https://github.com/endojs/endo/blob/master/packages/ses/docs/guide.md

Bytecode Alliance. n.d. *WebAssembly Component Model: WIT (world, interface, resource, own/borrow).* https://component-model.bytecodealliance.org/design/wit.html
