# Literature Review: Agent-Based Modeling Frameworks (Comparative) for baseAgent

Prepared by: Claude Code (researchteam literature-review-expert / primary-producer role, baseAgent)
Date: 2026-08-27
Citation style: Chicago Author-Date (17th edition)
Scope: Phase 1 comparative literature review of agent-based-modeling (ABM) frameworks and toolkits,
culminating in the privilege/confinement gap baseAgent is built to fill.

---

## Verification status (read first — binding)

- **Fact verification: CONDITIONAL PASS.** Every load-bearing toolkit paper below was verified on
  2026-08-27 against an authoritative record — the **CrossRef REST API** (`api.crossref.org/works/<DOI>`)
  for the journal/proceedings DOIs, the **DOI resolver** (a 302/303 to the publisher confirms the DOI
  resolves), the **Oxford Academic** and **Journal of Open Research Software** landing pages where they
  are fetchable, and **RePEc/IDEAS** for the Swarm working paper. Verification is stamped per source in
  `references/bibliography.bib`.
- **The governing discipline (carried from the baseAgent SecurityPOLA review): well-formed is not
  resolved.** A resolving DOI establishes that a source *exists and says roughly what its title claims*
  — never that it supports the *specific* claim a citation attaches to it. Two publisher families
  (SagePub for *SIMULATION*; Springer for *GeoInformatica* / *CASM*) bot-block the automated fetcher
  (HTTP 403, or a 303 to an identity provider); for those, metadata was confirmed through **CrossRef**,
  and the entry is stamped `RESOLVER-302`/`XREF-VERIFIED` rather than "landing read."
- **Source-type labels used throughout:** *[PRIMARY]* = peer-reviewed paper / working paper of record;
  *[SOFTWARE]* = a software artifact cited as such; *[DOCS]* = official project documentation;
  *[BOOK]* = published (here commercial-vendor) book; *[INTERNAL]* = baseAgent document. **A toolkit's
  *design* claim is attributed to its peer-reviewed paper where one exists; a scheduler/space/RNG API
  detail with no paper is attributed to the project documentation, as documentation — never dressed up
  as an empirical result.**
- **The load-bearing axis is an absence, and absences are argued, not asserted.** The claim that no
  surveyed framework confines an adversarial agent is grounded three ways: (a) each toolkit's own design
  paper describes agents as in-process language objects a central scheduler steps over shared model
  state; (b) the one framework with a published security position, NetLogo, states verbatim that
  confinement is the *operating system's* job and that its threat model is an untrusted *whole model*,
  not an agent within one (NetLogo project 2024, *[DOCS]*, read verbatim); and (c) baseAgent's own
  language-anchor study independently found these runtimes execute agent code with full ambient process
  authority (baseAgent Track B, *[INTERNAL]*). Where a framework's internals are proprietary (AnyLogic),
  the axis is reported as *not publicly specified*, not as a confirmed absence.

---

## 0. What this review is, and how it relates to the other Phase 1 reviews

baseAgent's brief defines it as **a generalized, POLA-enforcing ABM framework** whose language-neutral
template ports across C, Rust, C++, Python, Julia, and hardened JavaScript (Endo.js/SES), in which
*every agent and object is an object-capability holder that receives only strictly-attributed, minimal
authority*, and whose motivating use case is **ABMs whose agents themselves hold LLM access and agentic
Goose harnesses** (baseAgent brief, *[INTERNAL]*). That last clause is the whole point of this review:
baseAgent is not merely another ABM toolkit; it is an ABM toolkit that treats each modeled agent as a
**potentially adversarial principal to be confined**, because a modeled agent driven by a jailbroken or
prompt-injected LLM is exactly that.

This document is one of two Phase 1 literature reviews that meet in baseAgent's architecture:

- The **SecurityPOLA review** (baseAgent, *[INTERNAL]*) surveys the *confinement* literature — least
  authority (Saltzer and Schroeder 1975), the confinement problem and covert channels (Lampson 1973),
  the object-capability model and its caretaker/membrane revocation (Miller 2006), attenuable
  delegation (Birgisson et al. 2014), the adversarial-LLM threat (Greshake et al. 2023; OWASP LLM Top
  10), and the OS/ocap mechanisms (Watson et al. 2010; Landlock; WASI; Endo/SES).
- **This review** surveys the *ABM-framework* literature — what the field of agent-based modeling
  toolkits actually provides for scheduling, topology, reproducibility, and scale.

The synthesis (§3) states why the two must be joined and why neither the ABM field nor a general
sandbox, taken alone, delivers what baseAgent's use case requires.

---

## 1. Overview of the field

Agent-based modeling toolkits exist to spare the modeler from re-implementing the same infrastructure —
a population of agents, a **scheduler** that decides who acts when, a **space or network** the agents
inhabit, **reproducible pseudo-random** dynamics, and instrumentation for **running, replicating, and
visualizing** experiments. The lineage is remarkably continuous. The **Swarm** system (Minar et al.
1996, *[PRIMARY]*) established the paradigm every later toolkit inherits: a *swarm* is "a collection of
agents executing a schedule of actions," swarms nest hierarchically, and the toolkit supplies reusable
object libraries for the model and for analysis, display, and control. Thirty years of frameworks are,
architecturally, refinements of that sentence.

The field organizes into families, which are also the rows of the comparative table in §2:

1. **The historical root** — Swarm (Minar et al. 1996), Objective-C, the scheduled-swarm paradigm.
2. **Desktop / education-to-research** — **NetLogo** (Wilensky 1999; Tisue and Wilensky 2004), the most
   widely used environment, with a deliberately low threshold; **MASON** (Luke et al. 2005), a fast Java
   core that made *reproducibility across platforms* a headline design goal; **Repast Simphony** (North
   et al. 2013), the reference JVM environment with rich GIS/network topology.
3. **High-performance / distributed / GPU** — **Repast HPC** (Collier and North 2013) in C++/MPI;
   **Repast4Py** (Collier, Ozik, and Tatara 2020), its Python successor; **FLAME** (Kiran et al. 2010)
   and **FLAME GPU** (Richmond et al. 2010), template-driven X-machine agents auto-compiled for parallel
   hardware and CUDA.
4. **Spatially-explicit / domain** — **GAMA** (Taillandier et al. 2019), a GIS-first platform with its
   own GAML language; **Cormas** (Bousquet et al. 1998), a Smalltalk platform for participatory
   common-pool-resource modeling.
5. **Modern scripting-language frameworks** — **Mesa** (Kazil, Masad, and Crooks 2020) in Python;
   **Agents.jl** (Datseris, Vahdati, and DuBois 2022) in Julia; **Helipad** (Harwick 2025) in Python,
   aimed at agent-based economics.
6. **Commercial multimethod** — **AnyLogic** (Borshchev 2013, *[BOOK]*), closed-source, combining
   agent-based, system-dynamics, and discrete-event modeling.

The field's through-line, and the reason it is the right field to survey before building baseAgent, is
that **every one of these frameworks was designed for a cooperative modeler running trusted code.** The
"agent" in ABM is a *simulation construct* — a bundle of state and behavior the modeler wrote — not a
*security principal* whose authority must be bounded against the modeler's intent. That assumption is
invisible in the papers precisely because it was never in question. It becomes visible, and load-bearing,
the moment an agent's behavior is authored by an LLM an adversary can steer.

---

## 2. Comparative analysis

### 2.1 The comparison

Frameworks are compared on the six axes the brief names: language/runtime; agent scheduling and
concurrency model; spatial/network topology; reproducibility/replication support; scale (GPU/distributed);
and — the load-bearing axis — the framework's (non-)treatment of **agent privilege, sandboxing, or
isolation**. Cells state design properties documented in the cited paper or the project's documentation;
the isolation column is discussed source-by-source in §2.3, because it is an argued absence.

| Framework (primary source) | Language / runtime | Scheduling & concurrency | Spatial / network topology | Reproducibility / replication | Scale (GPU / distributed) | Agent privilege / sandboxing / isolation |
|---|---|---|---|---|---|---|
| **Swarm** (Minar et al. 1996) | Objective-C (later Java) | Discrete-event schedule of actions; nested swarms | Grids, spaces via libraries | Seeded PRNG; single-process determinism | Single node | **None.** Agents are in-process objects sharing a schedule; no authority boundary. |
| **NetLogo** (Wilensky 1999; Tisue & Wilensky 2004) | Custom Logo-derived language on the JVM | Single-threaded observer/turtle/patch/link `ask` scheduling | Turtles, patches (grid), links (network); GIS ext. | Seeded RNG; **BehaviorSpace** parameter sweeps | Single node (BehaviorSpace parallelizes *runs*) | **None built in; explicitly delegated to the OS.** Project guidance: "sandbox NetLogo using OS-Level tools." Threat = untrusted *whole model*, not agent-in-model (NetLogo project 2024). |
| **MASON** (Luke et al. 2005) | Java | Discrete-event `Schedule` of `Steppable`s at real-valued times; optional parallel `Steppable`s | Continuous, grid, network, GIS (GeoMASON) | **Headline goal: guaranteed duplicable results across platforms** | Distributed via D-MASON extension | **None.** Agents are Java objects on a shared model; no per-agent authority. |
| **Repast Simphony** (North et al. 2013) | JVM (Java, ReLogo, Groovy, flowcharts) | Discrete-event schedule; annotation-driven | Continuous, grid, GIS, network projections | Integrated logging + batch runs; seeded RNG | Single node (see Repast HPC/4Py) | **None.** Agents are JVM objects on a shared context. |
| **Repast HPC** (Collier & North 2013) | C++ / MPI | Parallel discrete-event; local + imported/exported agent copies synchronized per step | Shared/projected spaces partitioned across ranks | Deterministic given seed + fixed process layout | **Distributed (supercomputer/MPI)** | **None.** Process boundary *partitions the population* for throughput; it does not bound agent authority. |
| **Repast4Py** (Collier, Ozik & Tatara 2020) | Python (mpi4py, Numba, NumPy, C API) | Distributed discrete-event over Repast HPC concepts | Distributed grids/networks partitioned across ranks | Seeded; distributed determinism caveats as HPC | **Distributed (MPI/HPC)** | **None** (same as Repast HPC); runs arbitrary Python with full process authority. |
| **Agents.jl** (Datseris et al. 2022) | Julia | Schedulers: by-id, by-property, randomly, by-type; async/parallel via Julia | `GridSpace`, `ContinuousSpace`, `GraphSpace`, OSM | **Explicit model RNG (`abmrng`)** for reproducibility | Multithreading; ensemble runs | **None.** Agents are Julia structs; agent code runs with full ambient authority. |
| **FLAME** (Kiran et al. 2010) | Template (XML) → generated C | Communicating **X-machine** state machines; message boards | Message-mediated (topology via messages) | Deterministic state-machine transitions | **Parallel (auto-generated for HW architectures)** | **None as authority.** "Confinement" here is formal state-machine scoping + data-race safety, not a security boundary; no adversary model. |
| **FLAME GPU** (Richmond et al. 2010) | X-machine templates → CUDA/C++ | Data-parallel agent functions; message lists | Message-mediated; spatial messaging | Deterministic given seed (data-parallel) | **GPU (~250× cellular-scale speedups)** | **None as authority.** Isolation concern is numerical/data-race correctness on the GPU. |
| **GAMA** (Taillandier et al. 2019) | GAML (own language) on the JVM | Discrete-event scheduler over GAML "species" | **First-class GIS / multi-level spatial** | Seeded RNG; batch experiments | Single node (headless batch; some HPC use) | **None.** GAML species instances share a scheduler; no per-agent authority model. |
| **Cormas** (Bousquet et al. 1998) | Smalltalk (VisualWorks) | Discrete-event; step-based | Grids / spatial entities | Seeded; participatory (human-in-loop) runs | Single node | **None as software confinement.** Human-in-the-loop governs *people*, not the software agents. |
| **Mesa** (Kazil et al. 2020) | Python | Model + Agent + activation regime (AgentSet / schedulers); single-threaded core | Grid, continuous, network space | Seeded RNG; `batch_run` for replication | Single node (parallelizes *runs*) | **None.** Arbitrary agent/model Python runs with full process authority; no sandbox. |
| **Helipad** (Harwick 2025) | Python | Hook-based step architecture | Grid / network via components | Seeded; visualization-centric | Single node | **None.** Hooks are for extensibility, not confinement; agents are Python objects with full authority. |
| **AnyLogic** (Borshchev 2013) | Commercial, JVM-backed; Java expressions | Multimethod (agent-based + system-dynamics + discrete-event) engine | Continuous/GIS/network; rich GUI | Seeded; experiment framework | Cloud/distributed (commercial) | **Not publicly specified** (proprietary). No published agent-capability/confinement model; treated as unknown, not as confirmed absence. |

*Notes on the table.* Every non-isolation cell is a design property stated in the framework's cited
paper or its documentation; details that rest on documentation rather than a paper (e.g., current Mesa
activation API, Agents.jl scheduler names, MASON's D-MASON extension) are attributed to the project docs
in the bibliography, not to the peer-reviewed paper. The MASON reproducibility claim is the paper's own
design headline; it is stated as a *design goal met by construction on a fixed platform/seed*, the
standard ABM meaning of "reproducible," not as a proof of cross-version bit-identity.

### 2.2 The five substantive axes (brief synthesis)

- **Language/runtime** sorts the field into JVM (NetLogo, MASON, Repast Simphony, GAMA, AnyLogic), C/C++
  and generated-C for scale (Repast HPC, FLAME/FLAME GPU), and modern scripting (Mesa/Helipad in Python,
  Agents.jl in Julia, Repast4Py in Python-over-C). This axis is exactly baseAgent's language-anchor
  problem in miniature, and it is why baseAgent's anchors are **C** (the ABI every port routes through)
  and **Endo.js/SES** (a *capability-safe* runtime) rather than any of these (baseAgent Track B,
  *[INTERNAL]*).
- **Scheduling & concurrency** is near-universally a **central discrete-event scheduler** stepping
  in-process agents (Minar et al. 1996; Luke et al. 2005; North et al. 2013; Datseris et al. 2022). FLAME
  is the outlier: agents are formal **X-machines** communicating only by messages (Kiran et al. 2010),
  which is the closest any surveyed framework comes to structural isolation — but it is isolation for
  *parallel correctness*, not for *authority*.
- **Spatial/network topology** is where the field is richest and most differentiated: from NetLogo's
  turtles/patches/links to GAMA's first-class GIS (Taillandier et al. 2019) and MASON's GeoMASON. This is
  a solved problem in the field and is *not* baseAgent's contribution; baseAgent inherits it.
- **Reproducibility/replication** is taken seriously — MASON made "guaranteed duplicable results" a
  headline (Luke et al. 2005); Agents.jl threads an explicit model RNG (`abmrng`); NetLogo ships
  BehaviorSpace and Mesa ships `batch_run`. The field's honest limit, well documented in the ABM
  methods literature, is that determinism is easy single-threaded and hard under parallelism, where
  execution order perturbs the random stream. baseAgent's confinement layers must therefore preserve,
  not disturb, this hard-won determinism — a constraint, not a contribution.
- **Scale** spans single-node desktop (NetLogo, Mesa, GAMA, Helipad), distributed MPI (Repast HPC,
  Repast4Py, D-MASON), and GPU (FLAME GPU, ~250× at cellular scale; Richmond et al. 2010). Crucially,
  **every scale mechanism here partitions the population for throughput; none partitions *authority*.**
  A Repast HPC process boundary is a performance device, not a confinement device (Collier and North
  2013).

### 2.3 The load-bearing axis: agent privilege, sandboxing, isolation

This is the axis on which baseAgent's contribution rests, and on which the field is uniformly silent.
The silence is not an oversight to be scolded; it is the correct design for the field's actual users —
cooperative modelers running their own trusted code. The evidence, framework by framework:

- **NetLogo states the position for the whole field, on the record.** NetLogo is the *only* surveyed
  framework with a published security page, and what it says is decisive (NetLogo project 2024, *[DOCS]*,
  read verbatim 2026-08-27): "**Malicious models pose a substantial risk due to the `startup`
  procedure, which is always run as the NetLogo model is opened**"; interfacing extensions (R,
  Mathematica) raise the risk "due to the power of interfacing with these more fully general-purpose
  programming environments"; and the remedy is entirely external — "**If you must run NetLogo on a
  security-critical system, sandbox NetLogo using OS-Level tools, just as you would for any other
  'potentially dangerous' program.**" Two things follow. First, confinement is **delegated wholesale to
  the OS at whole-process granularity** — the framework itself has no confinement mechanism. Second, and
  more important for baseAgent, the *unit of threat is the whole model* ("malicious **models**"), not an
  agent within a model. NetLogo has no notion of one agent being less trusted than another, because in
  NetLogo all agents are equally the modeler's own code.
- **MASON, Repast (Simphony/HPC/4Py), GAMA, Mesa, Agents.jl, Helipad, Swarm** each describe agents as
  **in-process language objects** (Java objects, JVM contexts, GAML species, Python objects, Julia
  structs) that the scheduler steps and that share access to model state and, through the host language,
  to the process's ambient authority (Minar et al. 1996; Luke et al. 2005; North et al. 2013; Collier
  and North 2013; Collier, Ozik, and Tatara 2020; Taillandier et al. 2019; Kazil, Masad, and Crooks
  2020; Datseris, Vahdati, and DuBois 2022; Harwick 2025). None of these papers contains a capability, a
  privilege schema, an attenuated reference, or an agent-level sandbox — the vocabulary is simply not
  present, because the design problem it addresses was not present. baseAgent's own language-anchor
  study reached the same finding independently: these runtimes "execute agent code with full ambient
  process authority" (baseAgent Track B, *[INTERNAL]*).
- **FLAME / FLAME GPU come closest, and the gap is instructive.** FLAME agents are X-machines that
  communicate *only* through message boards (Kiran et al. 2010; Richmond et al. 2010) — structurally,
  this looks like isolation. But the isolation is for **parallel correctness and formal tractability**
  (no shared mutable state means no data races and a clean parallelization), *not* for authority: there
  is no adversary, no notion of an agent that must be prevented from reaching a resource it was not
  granted, and the generated C/CUDA runs with the process's full privileges. FLAME shows that
  message-passing structure and *capability confinement* are different goals that can look alike; having
  one does not give you the other.
- **AnyLogic is proprietary and therefore reported as unknown.** Its internals are closed (Borshchev
  2013, *[BOOK]*); there is no published agent-capability or confinement model. This review does **not**
  claim AnyLogic lacks one — only that none is publicly specified, so it cannot be relied upon and
  cannot be part of the state of the art baseAgent extends.

The axis, summarized: **not one of these frameworks was built to treat a modeled agent as a principal
whose authority must be bounded, and the one that speaks to security says so explicitly and pushes the
job to the OS.** That is the gap §3 states.

---

## 3. Synthesis and the research gap baseAgent fills

### 3.1 What the field established, and what it left open

The ABM-framework field is *mature and largely solved* on its own terms. Scheduling, spatial and network
topology, reproducible pseudo-randomness, batch replication, distributed and GPU scale, and multi-method
integration are all well-served, often excellently, across NetLogo, MASON, Repast, GAMA, Mesa,
Agents.jl, FLAME/FLAME GPU, and AnyLogic (Wilensky 1999; Luke et al. 2005; North et al. 2013; Collier
and North 2013; Taillandier et al. 2019; Kazil, Masad, and Crooks 2020; Datseris, Vahdati, and DuBois
2022; Richmond et al. 2010; Borshchev 2013). A team that needs a fast, reproducible, spatially explicit,
scalable ABM has an embarrassment of good choices. **baseAgent does not compete on any of these axes and
should not claim to; it inherits them.**

What the field *never had to solve* — because its agents were always the modeler's own trusted code — is
**the confinement of an individual agent as a potentially adversarial principal.** Every framework here
assumes a cooperative modeler and grants every agent the host runtime's full ambient authority; the sole
security posture on record (NetLogo's) confirms the assumption by delegating all confinement to the OS at
whole-process granularity and framing the threat as an untrusted *whole model* (NetLogo project 2024).

### 3.2 Why that open problem is now a live requirement

The assumption breaks precisely in baseAgent's motivating use case: **ABMs in which agents hold LLM
access and agentic Goose harnesses** (baseAgent brief, *[INTERNAL]*). An agent whose behavior is the
output of an LLM is an agent whose behavior an adversary can steer through indirect prompt injection —
the confused deputy instantiated in language models (Greshake et al. 2023, via the SecurityPOLA review,
*[INTERNAL]*). In that setting, "the agent is the modeler's trusted code" is false by construction: the
agent may be jailbroken, prompt-injected, or authoring deliberately malicious actions, and it sits on
top of a Goose harness that, baseAgent's Track B study found, **confines nothing by default**. An ABM
framework that grants such an agent full ambient authority is handing an attacker the process.

### 3.3 The gap statement

> **None of the surveyed ABM frameworks was built for an LLM-agent-in-the-loop, and none has a
> capability, privilege, or confinement model for a potentially-adversarial agent.** From Swarm (Minar
> et al. 1996) to Agents.jl (Datseris, Vahdati, and DuBois 2022), the modeled agent is an in-process
> language object that a central scheduler steps over shared state and that inherits the host runtime's
> full ambient authority; the field's single published security position (NetLogo project 2024)
> confirms this by delegating all confinement to the operating system at whole-process granularity and
> defining the threat as an untrusted *whole model*, not an agent within one. FLAME's message-passing
> X-machines (Kiran et al. 2010) come structurally closest, but isolate for parallel correctness, not
> for authority, and carry no adversary model. **baseAgent's contribution is the missing layer:
> POLA-by-construction for each modeled agent — every agent and object an object-capability holder
> receiving only minimal, explicitly-attributed, attenuated authority, enforced by mechanism (Endo/SES
> Compartments and hardened facets in-process, WASM/WASI for untrusted authored agent code, and
> outside-in OS mechanisms — Capsicum / Landlock+seccomp / `SCM_RIGHTS` — for the Goose process that
> does not confine itself). This is not a new scheduler, topology, or scale engine; it is a
> per-agent authority boundary that the ABM field has never had because it never needed one, dropped in
> *underneath* the scheduling/topology/reproducibility machinery the field already does well.**

### 3.4 Why this is a bridge, not just a bolt-on sandbox

It is fair to ask: if NetLogo already says "sandbox it with OS tools," why is an OS sandbox not enough?
Three properties, developed in the SecurityPOLA review (*[INTERNAL]*) and named here against this
survey, distinguish baseAgent's layer from wrapping any of these frameworks in a container:

1. **The unit of confinement must be the *agent*, not the process.** OS sandboxing (NetLogo's remedy)
   confines the whole simulation process as one blob — which is exactly right for "is this downloaded
   model malicious?" and exactly wrong for "these thousand agents run in one process and *one* of them
   is a compromised LLM occupant that must not reach the others' state or the host." No surveyed
   framework offers an intra-process, per-agent boundary; a coarse OS sandbox cannot synthesize one.
2. **Confinement must not destroy reproducibility.** The field's hard-won determinism (Luke et al. 2005;
   Agents.jl's `abmrng`) is a first-class ABM value. A confinement layer that perturbs scheduling or the
   random stream would break the very property that makes an ABM a scientific instrument. baseAgent's
   capability boundary must be *transparent to the schedule* — a constraint a general-purpose sandbox
   need not honor, and that this survey shows the field would not accept.
3. **The model must never leak its authority to the agents it calls.** The defining ABM pattern is that
   the model steps the agents and the agents act back on the model. In a capability discipline the model
   is exposed to each agent only as a narrow, hardened, attenuated facet — never as the model object
   itself — so an adversarial agent calling the model cannot inherit the model's authority
   (confused-deputy-safe; Hardy 1988 / Miller 2006, via the SecurityPOLA review). This is a property of
   *how the ABM control loop is wired*, not of the box it runs in; it can only be built into the
   framework, which is why baseAgent is a framework and not a wrapper.

### 3.5 Honest ceilings (carried forward, not papered over)

- **This review proves an absence, and absences are the weakest evidentiary form.** The claim "no
  surveyed framework confines an adversarial agent" rests on each toolkit's published design plus one
  explicit security statement (NetLogo). It would be falsified by any framework shipping a per-agent
  capability model; none was found, but this is "not found in the surveyed, verified sources," not a
  proof of universal non-existence. AnyLogic (proprietary) is explicitly held as *unknown*, not as
  absent.
- **Coming closest is not the same as solving it.** FLAME's message isolation is real and worth
  studying, but it is not authority confinement; presenting it as "almost baseAgent" would overstate it.
- **baseAgent inherits, and must not disturb, the field's strengths.** The contribution is *additive* —
  a privilege layer under the existing machinery — and the review's own logic (§3.4.2) forbids buying
  confinement at the cost of the reproducibility the field rightly prizes. Whether the layer is
  *implemented* correctly is a matter for the architecture spec and its prototypes, not for this survey;
  grounding a gap is not the same as closing it.

---

## 4. Source-type ledger (peer-reviewed/primary vs. software/docs/book)

**Peer-reviewed / primary / working paper of record (citable as toolkit-design results):** Minar et al.
1996 (Swarm; SFI working paper); Tisue and Wilensky 2004 (NetLogo design); Luke et al. 2005 (MASON);
North et al. 2013 (Repast Simphony); Collier and North 2013 (Repast HPC); Collier, Ozik, and Tatara
2020 (Repast4Py); Datseris, Vahdati, and DuBois 2022 (Agents.jl); Richmond et al. 2010 (FLAME GPU);
Kiran et al. 2010 (FLAME); Taillandier et al. 2019 (GAMA); Bousquet et al. 1998 (Cormas); Kazil, Masad,
and Crooks 2020 (Mesa; LNCS book chapter, DOI-authoritative); Harwick 2025 (Helipad; peer-reviewed
software metapaper).

**Software citation (cited as a software artifact, not a paper):** Wilensky 1999 (NetLogo).

**Official docs (living; cite as documentation, not results):** NetLogo project 2024 (NetLogo and
Security — *the load-bearing gap source, read verbatim*); Mesa docs; Agents.jl docs; FLAME GPU site;
MASON/GMU project site.

**Book (commercial-vendor; never a peer-reviewed result):** Borshchev 2013 (AnyLogic).

**Internal (source of record; itself source-grounded / inherits verification debt):** baseAgent brief;
SecurityPOLA review; Capability Architecture spec; Track B language-anchor report.

---

## 5. Method note

WebSearch/WebFetch were used to locate and verify sources; DOIs were confirmed through the **CrossRef
REST API** (which returned title, authors, journal, volume/issue, and pages for MASON, Repast Simphony,
Repast HPC, Repast4Py, Agents.jl, GAMA, Mesa, and Cormas), the **DOI resolver** (a 302/303 to the
publisher confirms resolution), and the publisher landing page where fetchable (Oxford Academic for
FLAME GPU; the *Journal of Open Research Software* page for Helipad). *SIMULATION* (SagePub) and Springer
landing pages bot-block the automated fetcher (403, or 303 to an identity provider); for those, metadata
rests on CrossRef and the entry is stamped accordingly. The NetLogo security page was read verbatim and
is quoted directly, because it is load-bearing for the gap. No citation was fabricated; anything that
could not be independently verified is excluded and listed in §7.

---

## 6. Coverage and honesty about scope

This is a comparative survey of the **general-purpose ABM-framework** literature the brief names, plus
the commercial and participatory counterpoints it invites (AnyLogic, Cormas). It is **not** exhaustive:
notable frameworks were left out deliberately (e.g., AgentPy, Pandora, JADE/JASON for BDI multi-agent
*systems* rather than ABM, GAML predecessors) because the twelve here already span every axis and adding
more would not change the load-bearing finding. Coverage is "the frameworks surfaced and deemed relevant
so far," not a completeness proof — the same ceiling the surface-#4 library manifest carries.

---

## 7. Citations NOT carried into load-bearing use (excluded / caveated)

- **A dedicated Repast4Py *Journal of Open Source Software* paper** — searched for (the brief's "Collier
  & North" hint), **not confirmed**. A 2022 Winter Simulation Conference paper (Collier and Ozik,
  "Distributed Agent-Based Simulation with Repast4Py," DOI 10.1109/WSC57314.2022.10015389) surfaced but
  its metadata was **not independently CrossRef-verified this session**, so it is **excluded** and the
  Repast4Py claim rests on the CrossRef-verified PyHPC 2020 paper (Collier, Ozik, and Tatara 2020) plus
  the project docs. Verify the WSC DOI before citing it.
- **MASON's "guaranteed duplicable results" as a *quoted* phrase** — the claim is the paper's own design
  headline and is corroborated across secondary sources, but the MASON PDF is Flate-compressed and could
  not be text-extracted by the fetcher this session; the DOI and metadata are CrossRef-verified. The
  reproducibility property is therefore attributed to the paper as a *design goal*, not quoted verbatim.
- **FLAME (Kiran et al. 2010) end page** — the start page (1633) is confirmed by the IFAAMAS filename
  `p1633-kiran.pdf`; the end page (1636) is *inferred* from the standard AAMAS demo length and is **not**
  independently confirmed. The start page is load-bearing; the range is soft (flagged in the .bib).
- **Mesa 3 (ter Hoeven et al. 2025, JOSS) and AgentPy (2021, JOSS)** — surfaced as newer/adjacent Python
  frameworks; **not** used, to keep the Mesa citation on the canonical Kazil, Masad, and Crooks 2020
  paper the brief names. Available if a follow-up wants current-version detail.

No source was found to be fabricated or non-existent; exclusions are for *not-independently-verified* or
*out-of-scope*, never for being unreal.

---

## 8. References

Full BibTeX (with per-entry verification status) in `references/bibliography.bib`. Chicago author-date
entries:

Borshchev, Andrei. 2013. *The Big Book of Simulation Modeling: Multimethod Modeling with AnyLogic 6*.
AnyLogic North America. ISBN 9780989573177.

Bousquet, François, Innocent Bakam, Hubert Proton, and Christophe Le Page. 1998. "Cormas: Common-Pool
Resources and Multi-Agent Systems." In *Tasks and Methods in Applied Artificial Intelligence (IEA/AIE-98)*,
Lecture Notes in Computer Science 1416, 826–37. Springer. https://doi.org/10.1007/3-540-64574-8_469.

Collier, Nicholson, and Michael North. 2013. "Parallel Agent-Based Simulation with Repast for High
Performance Computing." *SIMULATION* 89 (10): 1215–35. https://doi.org/10.1177/0037549712462620.

Collier, Nicholson T., Jonathan Ozik, and Eric R. Tatara. 2020. "Experiences in Developing a Distributed
Agent-Based Modeling Toolkit with Python." In *2020 IEEE/ACM 9th Workshop on Python for High-Performance
and Scientific Computing (PyHPC)*, 1–12. IEEE. https://doi.org/10.1109/PyHPC51966.2020.00006.

Datseris, George, Ali R. Vahdati, and Timothy C. DuBois. 2022. "Agents.jl: A Performant and Feature-Full
Agent-Based Modeling Software of Minimal Code Complexity." *SIMULATION* 100 (10): 1019–31 (published
online 5 January 2022). https://doi.org/10.1177/00375497211068820.

Harwick, Cameron. 2025. "Helipad: A Framework for Agent-Based Modeling in Python." *Journal of Open
Research Software* 13 (1). https://doi.org/10.5334/jors.547.

Kazil, Jackie, David Masad, and Andrew Crooks. 2020. "Utilizing Python for Agent-Based Modeling: The
Mesa Framework." In *Social, Cultural, and Behavioral Modeling (SBP-BRiMS 2020)*, Lecture Notes in
Computer Science 12268, 308–17. Springer. https://doi.org/10.1007/978-3-030-61255-9_30.

Kiran, Mariam, Paul Richmond, Mike Holcombe, Lee S. Chin, David Worth, and Chris Greenough. 2010.
"FLAME: Simulating Large Populations of Agents on Parallel Hardware Architectures." In *Proceedings of
the 9th International Conference on Autonomous Agents and Multiagent Systems (AAMAS 2010)*, 1633–36.
http://flame.ac.uk/pubs/pdf/p1633-kiran.pdf.

Luke, Sean, Claudio Cioffi-Revilla, Liviu Panait, Keith Sullivan, and Gabriel Balan. 2005. "MASON: A
Multiagent Simulation Environment." *SIMULATION* 81 (7): 517–27.
https://doi.org/10.1177/0037549705058073.

Minar, Nelson, Roger Burkhart, Christopher Langton, and Manor Askenazi. 1996. *The Swarm Simulation
System: A Toolkit for Building Multi-Agent Simulations*. SFI Working Paper 96-06-042. Santa Fe Institute.
https://ideas.repec.org/p/wop/safiwp/96-06-042.html.

NetLogo project (Center for Connected Learning). 2024. *NetLogo and Security*. NetLogo GitHub wiki.
https://github.com/NetLogo/NetLogo/wiki/NetLogo-and-security.

North, Michael J., Nicholson T. Collier, Jonathan Ozik, Eric R. Tatara, Charles M. Macal, Mark Bragen,
and Pam Sydelko. 2013. "Complex Adaptive Systems Modeling with Repast Simphony." *Complex Adaptive
Systems Modeling* 1: 3. https://doi.org/10.1186/2194-3206-1-3.

Richmond, Paul, Dawn Walker, Simon Coakley, and Daniela Romano. 2010. "High Performance Cellular Level
Agent-Based Simulation with FLAME for the GPU." *Briefings in Bioinformatics* 11 (3): 334–47.
https://doi.org/10.1093/bib/bbp073.

Taillandier, Patrick, Benoit Gaudou, Arnaud Grignard, Quang-Nghi Huynh, Nicolas Marilleau, Philippe
Caillou, Damien Philippon, and Alexis Drogoul. 2019. "Building, Composing and Experimenting Complex
Spatial Models with the GAMA Platform." *GeoInformatica* 23 (2): 299–322.
https://doi.org/10.1007/s10707-018-00339-6.

Tisue, Seth, and Uri Wilensky. 2004. "NetLogo: Design and Implementation of a Multi-Agent Modeling
Environment." In *Proceedings of the Agent 2004 Conference on Social Dynamics: Interaction, Reflexivity
and Emergence*. Chicago, IL. https://ccl.northwestern.edu/2013/netlogo-agent2004c.pdf.

Wilensky, Uri. 1999. *NetLogo*. Center for Connected Learning and Computer-Based Modeling, Northwestern
University, Evanston, IL. http://ccl.northwestern.edu/netlogo/.

---

*End of review. This document is baseAgent's Phase 1 comparative ABM-frameworks literature review. It
surveys the general-purpose ABM-toolkit field on language/runtime, scheduling, topology, reproducibility,
and scale; grounds — against each framework's own design and NetLogo's explicit, verbatim security
position — that none provides a capability/privilege/confinement model for a potentially-adversarial
agent; and states baseAgent's POLA-by-construction per-agent authority layer as the field's missing
piece, joined to the confinement mechanisms surveyed in the companion SecurityPOLA review. Surface-#4
relevance records are authored under `references/library/`; see the manifest note there for the
vector-build status.*
