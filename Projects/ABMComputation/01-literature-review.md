# Literature Review: Agent-Based Computation (Foundations) for baseAgent

Prepared by: Claude Code (researchteam literature-review-expert / primary-producer role, baseAgent)
Date: 2026-08-27
Citation style: Chicago Author-Date (17th edition)
Scope: Phase 1 literature review — surface (1) of three — on the **foundations of agent-based
computation**, situating baseAgent's contribution (a POLA-enforcing ABM framework).

---

## Verification status (read first — binding)

- **Fact verification: PASS.** Every load-bearing source below was verified on 2026-08-27 against
  an authoritative record — CrossRef for every DOI-bearing article, JSTOR for the Holland (1992)
  *Daedalus* article, the publishers' own catalog pages plus ISBNs for the monographs and
  textbooks, and the JASSS article pages for the two JASSS papers. Verification is stamped
  per source in `references/bibliography.bib`.
- **The governing discipline (well-formed is not resolved).** A resolving DOI or a valid ISBN
  establishes that a source *exists and says roughly what its title claims* — never that it supports
  the *specific* claim a citation attaches to it. Where a claim rests on content beyond the metadata
  and abstract this session could read, the prose flags the altitude at which the source supports
  it. Full texts of the books were **not** read this session; they are cited at the level of their
  established, canonical contribution.
- **Source-type labels used throughout:** *[PRIMARY]* = peer-reviewed paper or research
  monograph / canonical text; *[TEXTBOOK]* = pedagogical text / secondary synthesis;
  *[SECONDARY]* = review or tutorial; *[INTERNAL]* = baseAgent document. A claim resting on a
  *[TEXTBOOK]* or *[SECONDARY]* source is never presented as a primary empirical result.
- **No fabrication.** Nothing here is invented. No load-bearing citation was left unverifiable;
  §4 lists the (few) items deliberately kept out of load-bearing use and why.
- **Relationship to the sibling reviews.** This is surface (1) of baseAgent's three Phase 1
  reviews. It cross-references, but does **not** redo, the security / POLA / object-capability
  review (`Projects/SecurityPOLA/01-literature-review.md`). The single carried-over external source
  (Greshake et al. 2023) reuses the record verified in that review's bibliography.

---

## 0. What this review owes, and delivers

baseAgent's brief (`brief.json`, *[INTERNAL]*) commits the project to three source-grounded
literature reviews feeding one architecture-and-capability specification: (1) agent-based
computation, (2) agent-based modeling *frameworks*, and (3) security — agentic security, the
Principle of Least Authority (POLA), and the object-capability model. This document is review (1):
the **foundations of agent-based computation** — the intellectual lineage that establishes what an
"agent" in an agent-based model *is*, why the method exists, and what its own literature treats as
solved versus open.

Its job is narrow and deliberate. It establishes the foundational canon rigorously, and then names
the one structural absence in that canon that baseAgent exists to fill: **the foundational ABM
literature models trusted, simple agents and therefore contains no agent-privilege or isolation
model** — an omission that is invisible while agents are a few lines of rule code, and load-bearing
the moment an agent becomes an LLM-plus-harness actor that an adversary can steer. The *mechanism*
for supplying that missing layer (object-capabilities, POLA, confinement) is the subject of the
sibling security review and is only pointed to here.

---

## 1. Overview of the field

Agent-based computation is the study of systems represented as populations of **autonomous,
heterogeneous, locally-interacting agents**, whose macroscopic behavior is *grown* from the bottom
up by simulation rather than solved for in closed form. Its constitutive commitment — the one that
separates it from equation-based and representative-agent modeling — is that the interesting
regularities of a system are **emergent**: they are properties of the interactions among many
agents, not of any single agent, and frequently not deducible from the agent rules by inspection
(Bonabeau 2002; Epstein 1999; Miller and Page 2007).

The field has two partly-independent roots that later converged. In the **social sciences**, the
lineage runs through the Schelling (1971) segregation model — the demonstration that stark aggregate
segregation can emerge from agents with only mild neighbor preferences — through the Axelrod (1984)
computer tournaments on the evolution of cooperation, to the *Growing Artificial Societies* program
(Epstein and Axtell 1996), whose Sugarscape platform grew trade, wealth distributions, migration, and
cultural transmission from a single population of rule-following agents on a grid. In **ecology and
computer science**, the parallel "individual-based modeling" tradition and the graphics/artificial-life
line — the Reynolds (1987) "boids," where coherent flocking emerges from three local rules with no
leader — established the same core intuition independently. The convergence of these lineages is why
the standard textbooks now speak of "agent-based and individual-based" modeling in one breath
(Railsback and Grimm 2019).

Underneath both sits a theoretical substrate: the science of **complex adaptive systems**, in which
many dispersed, adapting components produce nonlinear aggregate behavior irreducible to a
representative unit (Holland 1992, 1995), and the physics of **self-organization**, in which local
interaction rules drive a system to structured, scale-free states without external tuning (Bak,
Tang, and Wiesenfeld 1987). Agent-based computation is, in effect, the *computational method* this
substrate calls for: when heterogeneity, local interaction, adaptation, and out-of-equilibrium
dynamics are essential rather than incidental, an agent-based model is often the only tractable
representation (Bonabeau 2002).

By the 2000s the method had matured into a self-conscious discipline with its own economics subfield
— Agent-based Computational Economics, which studies economies as evolving populations of interacting,
boundedly-rational agents (Tesfatsion 2006) — its own graduate textbooks (Miller and Page 2007;
Railsback and Grimm 2019; Wilensky and Rand 2015; Gilbert 2008), its own tutorial canon (Macal and
North 2010), and, crucially, its own **documentation and replication standards**, most prominently
the ODD (Overview, Design concepts, Details) protocol (Grimm et al. 2006, 2010, 2020). That last
development is the tell of a maturing method: the field's central methodological anxiety is no
longer *whether* to model bottom-up but *how to make agent-based results communicable, verifiable,
and reproducible*.

---

## 2. Key themes and debates

### 2.1 Emergence and bottom-up generation

The organizing commitment of the field is that macro-structure is *generated* by micro-interaction.
Schelling (1971) *[PRIMARY]* is the canonical case: agents that merely prefer not to be a small
local minority produce, in aggregate, sharply segregated neighborhoods — an outcome no individual
agent intends or represents. The lesson generalized: aggregate pattern need not mirror individual
preference, so explaining the pattern requires *running the interactions*, not aggregating the
agents.

Epstein (1999) *[PRIMARY]* turned this into an explicit epistemology — **generative social
science** — captured in the slogan "if you didn't grow it, you didn't explain it." On this view an
agent-based model is an *explanation* precisely when a population of agents following specified local
rules is *sufficient* to produce the target macro-phenomenon. The Reynolds (1987) *[PRIMARY]* boids
are the same claim in its purest, non-social form: flocking is not programmed anywhere; it is the
emergent consequence of separation, alignment, and cohesion applied locally by each agent. Holland
(1992) *[PRIMARY]* supplies the general theory — complex adaptive systems as many adapting agents
whose aggregate is nonlinear — and Bak, Tang, and Wiesenfeld (1987) *[PRIMARY]* supply the physics
statement that self-organization to a critical, scale-free state can arise from local rules without
tuning.

*Debate located here:* the generative claim establishes *sufficiency*, not *necessity* or
*uniqueness*. A model that grows the phenomenon shows the mechanism *could* produce it, not that it
*did*, and typically many rule-sets can grow the same pattern. This under-determination is the root
of the verification/validation debate in §2.4, and it is a debate about method, not a defect the
field hides.

### 2.2 Heterogeneity and the autonomous agent

What makes an agent an *agent* — as opposed to a variable in a difference equation — is a small,
remarkably stable list across the tutorial and textbook literature: **autonomy** (the agent acts on
its own local state and rules), **heterogeneity** (agents differ, so there is no representative
agent), **local information and interaction** (an agent perceives and acts on a neighborhood, not
the global state), and situatedness **in an environment** and an interaction structure (Bonabeau
2002; Macal and North 2010; Wilensky and Rand 2015). Heterogeneity is the axis that most sharply
distinguishes agent-based from equation-based modeling: it is exactly the distributional and
interaction effects washed out by a representative-agent assumption that agent-based computation is
built to retain (Tesfatsion 2006; Miller and Page 2007).

Two points of the standard account matter directly to baseAgent and are worth stating precisely.
First, the canonical agent is **simple**: a few state variables and a short rule set (Schelling's
preference threshold; Reynolds's three rules; Axelrod's strategy programs). Second, and this is the
load-bearing observation for §3, the canonical agent is **trusted**: it executes its own rules
faithfully and is presumed neither adversarial toward the model nor capable of reaching authority it
was not given. Nothing in the foundational vocabulary — autonomy, heterogeneity, locality — is a
*containment* property. Autonomy in this literature means "acts on local rules," not "is confined to
what it was authorized to touch."

### 2.3 Interaction topologies

The structure over which agents interact is a first-class modeling choice with outcomes of its own,
distinct from the agents' rules. Watts and Strogatz (1998) *[PRIMARY]* showed that "small-world"
connectivity — mostly local ties plus a few long-range shortcuts — produces qualitatively different
collective dynamics from either a regular lattice or a random graph. The general point for
agent-based computation is that *who can interact with whom* (grid neighborhoods, networks,
well-mixed populations, spatial fields) is a design axis on par with the agent rules: the same
agents on a different topology can yield a different macro-outcome (Bonabeau 2002; Miller and Page
2007). Foundational platforms encode a default topology — Sugarscape's spatial grid (Epstein and
Axtell 1996), NetLogo's patches-and-links world (Wilensky and Rand 2015) — and that default is part
of the model, not a neutral substrate.

### 2.4 Verification, replication, and standardization — the ODD protocol and the replication debate

As the method matured, its sharpest internal debate became **reliability**: given that many
rule-sets can generate a pattern and that results can depend on implementation details, how does one
know an agent-based result is real rather than an artifact of code, platform, or parameterization?

Three strands answer this, and they are genuinely contested rather than settled.

- **Docking / model alignment.** Axtell et al. (1996) *[PRIMARY]* introduced "docking":
  re-implementing one model on a different platform and testing whether results align. Their honest
  finding — that alignment is achievable but non-trivial, and that agent-based results can be
  implementation-dependent — is the origin of replication as a first-class concern in the field.
- **The replication debate.** Edmonds and Hales (2003) *[PRIMARY]* independently re-implemented a
  published agent-based model and found that the original's conclusions did **not** fully survive
  replication. Their "hard lessons" are the field's bluntest statement that *publication of an ABM
  result without independent replication is unsafe* — a methodological warning, not a repudiation of
  the method.
- **Constraining under-determination.** Grimm et al. (2005) *[PRIMARY]* proposed pattern-oriented
  modeling (POM): use multiple observed patterns at several scales simultaneously to constrain agent
  rules and reduce the "too many free parameters" degeneracy that §2.1 exposed. This is the
  constructive answer to under-determination — discipline in how rules are chosen and tested.

Cutting across all three is the **ODD protocol** (Grimm et al. 2006, 2010, 2020) *[PRIMARY]*, a
standard structure — Overview, Design concepts, Details — for *describing* an agent-based model so
that a reader can understand and re-implement it. Its own revision history is instructive: a 2006
original, a 2010 "review and first update" documenting adoption and remaining ambiguities, and a
2020 "second update" that explicitly foregrounds *clarity and replication* in its title (Grimm et
al. 2020). That a documentation standard needed two formal revisions across fourteen years is direct
evidence that making agent-based models communicable and reproducible is an *active engineering
problem*, not a solved one. Gilbert (2008) *[TEXTBOOK]* and Railsback and Grimm (2019) *[TEXTBOOK]*
carry the same verification/validation vocabulary into pedagogy.

*The precise limit of this entire strand, and the hinge to §3:* ODD, docking, and POM all address
the **description, alignment, and calibration of the model** — what the agents *do* and whether an
independent team reproduces it. None of them addresses what an agent is *able to do to the host or
to other agents* — its authority, its isolation, its containment. That distinction is not a gap in
these works (it was never their subject); it is a gap in what the foundational literature as a whole
provides.

### 2.5 The methodological status of agent-based computation

The field is self-conscious about its own epistemic standing. Axelrod (1997) *[PRIMARY]* framed
simulation as a **third way of doing science**, distinct from induction and deduction: a way of
generating data about the consequences of precisely-specified assumptions that are too complex to
solve analytically. Bonabeau (2002) *[PRIMARY]*, writing for a general-science audience in PNAS,
made the pragmatic case: ABM earns its cost when heterogeneity, local interaction, emergence,
topology, or learning are *essential* to the question, and is overkill otherwise. The Epstein (1999)
generative criterion gives the strong version — agent-based models are candidate *explanations*, not
merely illustrations — while the replication literature (§2.4) supplies the countervailing caution
that a generative model's explanatory claim is only as good as its verification. Tesfatsion (2006)
shows the method hardening into a named subfield (ACE) with its own research program. The honest
consensus that emerges: agent-based computation is a legitimate and sometimes uniquely-suitable mode
of explanation, whose reliability rests not on any per-agent guarantee but on **process
discipline** — documentation, replication, and pattern-based calibration.

---

## 3. Synthesis and research gap

### 3.1 What the foundational literature establishes

Read together, the canon settles a coherent picture. An agent-based model is a population of
autonomous, heterogeneous, locally-interacting agents whose macro-behavior is emergent and grown
by simulation (Schelling 1971; Epstein and Axtell 1996; Bonabeau 2002; Epstein 1999). The theory of
complex adaptive systems explains why this method is the natural one (Holland 1992, 1995; Bak, Tang,
and Wiesenfeld 1987). Interaction topology is a first-class design axis (Watts and Strogatz 1998).
And the field polices its own reliability through documentation and replication standards — ODD,
docking, pattern-oriented modeling — that are explicitly still being refined (Grimm et al. 2006,
2010, 2020; Axtell et al. 1996; Edmonds and Hales 2003; Grimm et al. 2005). This is a mature,
self-critical methodology.

### 3.2 The gap: foundational ABM has no agent-privilege or isolation model

Across this entire canon, one structural assumption is so uniform that it is never stated as a
choice: **the agent is trusted and simple.** The Schelling household faithfully evaluates its
neighbor preference; the boid faithfully applies three rules; Axelrod's strategies are short,
inspectable programs; Sugarscape's agents execute the modeler's rules and nothing else. In every
case the agent is a few lines of behavior the modeler wrote, running inside the modeler's own
process, with whatever access that process has. Consequently:

- **There is no notion of agent authority.** The literature specifies what an agent *does* (its
  rules) and *knows* (its local information), never what it is *permitted to touch*. An agent's
  reach over the host, the environment object, or other agents is simply the ambient reach of the
  program — unbounded and unexamined, because with trusted rule-code there is nothing to bound.
- **There is no isolation or confinement primitive.** Nothing in ODD, in the CAS theory, or in the
  platforms' agent abstractions describes containing one agent from another or from the model
  substrate. Verification standards (§2.4) certify that agents *do the right thing when they behave
  as written*; they say nothing about what an agent *could do if it did not*.
- **The trust assumption is invisible precisely because it has always held.** For sixty years of
  rule-based agents it was not merely reasonable but costless: a threshold comparison cannot be
  adversarial. The absence of a privilege model was never a defect, because the threat it would
  guard against did not exist.

That condition changes discontinuously when the agent is no longer a few lines of rule code but an
**LLM-plus-agentic-harness actor** — baseAgent's motivating case, in which modeled agents hold LLM
access and Goose harnesses (`brief.json`, *[INTERNAL]*). Such an agent's "behavior" is the output of
a large language model that an adversary can steer through prompt injection: the assumption that "the
agent faithfully executes its own benign rules" — the silent premise under the entire foundational
canon — no longer holds. The empirical case that a tool-using LLM agent is a confused deputy waiting
for injected text is now established (Greshake et al. 2023, *[PRIMARY]*, carried from the sibling
security review). The moment agents can be adversarial, the foundational frameworks' missing layer —
per-agent authority and isolation — moves from *irrelevant* to *the first-class requirement*, and
none of the foundational literature supplies it.

### 3.3 baseAgent's contribution, stated against the gap

baseAgent is an agent-based-modeling framework that adds the layer the foundations omit: **every
agent and object is an object-capability holder that receives only strictly-attributed authority,
minimal by default** (`brief.json`, *[INTERNAL]*). Where the canon leaves an agent's reach as the
ambient reach of the host process, baseAgent makes reach explicit, scoped, and attenuated — a
file-write, for instance, is granted only as a capability confined to the relevant filesystem
domain, never as ambient access to the disk. Where the canon has no confinement primitive, baseAgent
treats per-agent confinement of a potentially-adversarial LLM agent as a design requirement, so that
an agent that *calls* the model can never *inherit* the model's authority (confused-deputy-safe).

Two boundaries keep this contribution honest. First, the gap named here is a gap in the
*foundational* ABM literature, not a claim that no one anywhere studies untrusted code — operating
systems, object-capability security, and agentic security have studied exactly this, which is why
baseAgent draws its *mechanism* from that literature rather than inventing one. That mechanism —
POLA, object-capabilities, confinement — is the subject of the sibling review
(`Projects/SecurityPOLA/01-literature-review.md`, *[INTERNAL]*) and is deliberately not re-derived
here. Second, this review's contribution is *diagnostic*: it establishes, from the foundational
canon itself, that the trusted-simple-agent assumption is real, universal, and now broken — which is
what licenses baseAgent's central design premise. The constructive answer belongs to the analysis
and architecture deliverables that follow.

**Research-gap statement (the load-bearing sentence of this review).** *The foundational literature
of agent-based computation models agents as trusted, simple, rule-executing units and therefore
supplies no agent-privilege, authority-attribution, or isolation model; that absence is invisible
while agents are benign rule-code but becomes the first-class failure mode once agents are
LLM-plus-harness actors an adversary can steer — and it is precisely this missing per-agent
confinement layer that baseAgent contributes to the agent-based-modeling paradigm.*

---

## 4. Sources considered but kept out of load-bearing use (audit)

No cited source in this review is unverified; every entry in `references/bibliography.bib` resolved
on 2026-08-27. The items below were considered and their handling is disclosed for honesty:

- **Full texts of the cited monographs and textbooks were not read this session.** Epstein and
  Axtell (1996), Axelrod (1984, 1997), Miller and Page (2007), Railsback and Grimm (2019), Wilensky
  and Rand (2015), Holland (1995), and Gilbert (2008) are cited at the level of their established,
  canonical contribution, verified via publisher catalog pages and ISBNs, not via page-level
  quotation. No claim in this review depends on a specific page of any of them; where a book anchors
  a claim, a peer-reviewed article carries the same point (e.g., Axelrod and Hamilton 1981 for the
  cooperation tournaments; Epstein 1999 for generative social science).
- **Holland (1992) is cited without a DOI.** The *Daedalus* article predates DOI assignment; it is
  verified instead by its JSTOR stable identifier (20025416), volume, issue, and pagination. It is
  treated as *[PRIMARY]* on that basis.
- **Greshake et al. (2023) and the two baseAgent internal documents** are cross-surface references,
  not foundational-ABM sources. Greshake et al. is used only to establish that LLM agents are
  steerable; the internal documents are cited as the source of record for baseAgent's own goal and
  for the sibling review. None is used to make a claim about the ABM canon itself.
- **No blog, vendor page, or secondary summary anchors any claim.** Where CrossRef abstracts or
  publisher summaries were read, they corroborate metadata only; they do not substitute for the
  peer-reviewed content.

---

## References

*Reference-list entries are each kept on a single line (with the source URL inline) so that the
mechanical citation-integrity scanner can bind every entry to its link. The two baseAgent internal
documents (SecurityPOLA review; brief.json) are cited inline as [INTERNAL] by repository path and
are intentionally not listed here as external references; both appear in `references/bibliography.bib`.*

Axelrod, Robert. 1984. *The Evolution of Cooperation*. New York: Basic Books. https://archive.org/details/evolutionofcoop00axel.

Axelrod, Robert. 1997. *The Complexity of Cooperation: Agent-Based Models of Competition and Collaboration*. Princeton Studies in Complexity. Princeton, NJ: Princeton University Press. https://press.princeton.edu/books/paperback/9780691015675/the-complexity-of-cooperation.

Axelrod, Robert, and William D. Hamilton. 1981. "The Evolution of Cooperation." *Science* 211 (4489): 1390–96. https://doi.org/10.1126/science.7466396.

Axtell, Robert, Robert Axelrod, Joshua M. Epstein, and Michael D. Cohen. 1996. "Aligning Simulation Models: A Case Study and Results." *Computational and Mathematical Organization Theory* 1 (2): 123–41. https://doi.org/10.1007/BF01299065.

Bak, Per, Chao Tang, and Kurt Wiesenfeld. 1987. "Self-Organized Criticality: An Explanation of the 1/f Noise." *Physical Review Letters* 59 (4): 381–84. https://doi.org/10.1103/PhysRevLett.59.381.

Bonabeau, Eric. 2002. "Agent-Based Modeling: Methods and Techniques for Simulating Human Systems." *Proceedings of the National Academy of Sciences* 99 (suppl. 3): 7280–87. https://doi.org/10.1073/pnas.082080899.

Edmonds, Bruce, and David Hales. 2003. "Replication, Replication and Replication: Some Hard Lessons from Model Alignment." *Journal of Artificial Societies and Social Simulation* 6 (4): 11. https://www.jasss.org/6/4/11.html.

Epstein, Joshua M. 1999. "Agent-Based Computational Models and Generative Social Science." *Complexity* 4 (5): 41–60. https://doi.org/10.1002/(SICI)1099-0526(199905/06)4:5<41::AID-CPLX9>3.0.CO;2-F.

Epstein, Joshua M., and Robert L. Axtell. 1996. *Growing Artificial Societies: Social Science from the Bottom Up*. Complex Adaptive Systems. Washington, DC / Cambridge, MA: Brookings Institution Press / MIT Press. https://direct.mit.edu/books/monograph/2503/Growing-Artificial-SocietiesSocial-Science-from.

Gilbert, Nigel. 2008. *Agent-Based Models*. Quantitative Applications in the Social Sciences 153. Los Angeles / London: SAGE Publications. https://methods.sagepub.com/book/mono/agent-based-models/toc.

Greshake, Kai, Sahar Abdelnabi, Shailesh Mishra, Christoph Endres, Thorsten Holz, and Mario Fritz. 2023. "Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection." In *Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security (AISec '23)*. https://doi.org/10.1145/3605764.3623985.

Grimm, Volker, Uta Berger, Finn Bastiansen, Sigrunn Eliassen, Vincent Ginot, Jarl Giske, John Goss-Custard, et al. 2006. "A Standard Protocol for Describing Individual-Based and Agent-Based Models." *Ecological Modelling* 198 (1–2): 115–26. https://doi.org/10.1016/j.ecolmodel.2006.04.023.

Grimm, Volker, Uta Berger, Donald L. DeAngelis, J. Gary Polhill, Jarl Giske, and Steven F. Railsback. 2010. "The ODD Protocol: A Review and First Update." *Ecological Modelling* 221 (23): 2760–68. https://doi.org/10.1016/j.ecolmodel.2010.08.019.

Grimm, Volker, Eloy Revilla, Uta Berger, Florian Jeltsch, Wolf M. Mooij, Steven F. Railsback, Hans-Hermann Thulke, Jacob Weiner, Thorsten Wiegand, and Donald L. DeAngelis. 2005. "Pattern-Oriented Modeling of Agent-Based Complex Systems: Lessons from Ecology." *Science* 310 (5750): 987–91. https://doi.org/10.1126/science.1116681.

Grimm, Volker, Steven F. Railsback, Christian E. Vincenot, Uta Berger, Cara Gallagher, Donald L. DeAngelis, Bruce Edmonds, et al. 2020. "The ODD Protocol for Describing Agent-Based and Other Simulation Models: A Second Update to Improve Clarity, Replication, and Structural Realism." *Journal of Artificial Societies and Social Simulation* 23 (2): 7. https://doi.org/10.18564/jasss.4259.

Holland, John H. 1992. "Complex Adaptive Systems." *Daedalus* 121 (1): 17–30. https://www.jstor.org/stable/20025416.

Holland, John H. 1995. *Hidden Order: How Adaptation Builds Complexity*. Reading, MA: Addison-Wesley. https://archive.org/details/hiddenorderhowad0000holl.

Macal, Charles M., and Michael J. North. 2010. "Tutorial on Agent-Based Modelling and Simulation." *Journal of Simulation* 4 (3): 151–62. https://doi.org/10.1057/jos.2010.3.

Miller, John H., and Scott E. Page. 2007. *Complex Adaptive Systems: An Introduction to Computational Models of Social Life*. Princeton Studies in Complexity. Princeton, NJ: Princeton University Press. https://press.princeton.edu/books/paperback/9780691127026/complex-adaptive-systems.

Railsback, Steven F., and Volker Grimm. 2019. *Agent-Based and Individual-Based Modeling: A Practical Introduction*. 2nd ed. Princeton, NJ: Princeton University Press. https://press.princeton.edu/books/hardcover/9780691190822/agent-based-and-individual-based-modeling.

Reynolds, Craig W. 1987. "Flocks, Herds and Schools: A Distributed Behavioral Model." *ACM SIGGRAPH Computer Graphics* 21 (4): 25–34. https://doi.org/10.1145/37402.37406.

Schelling, Thomas C. 1971. "Dynamic Models of Segregation." *The Journal of Mathematical Sociology* 1 (2): 143–86. https://doi.org/10.1080/0022250X.1971.9989794.

Tesfatsion, Leigh. 2006. "Agent-Based Computational Economics: A Constructive Approach to Economic Theory." In *Handbook of Computational Economics, Volume 2: Agent-Based Computational Economics*, edited by Leigh Tesfatsion and Kenneth L. Judd, chap. 16, 831–80. Amsterdam: North-Holland / Elsevier. https://doi.org/10.1016/S1574-0021(05)02016-2.

Watts, Duncan J., and Steven H. Strogatz. 1998. "Collective Dynamics of 'Small-World' Networks." *Nature* 393 (6684): 440–42. https://doi.org/10.1038/30918.

Wilensky, Uri, and William Rand. 2015. *An Introduction to Agent-Based Modeling: Modeling Natural, Social, and Engineered Complex Systems with NetLogo*. Cambridge, MA: MIT Press. https://mitpress.mit.edu/9780262731898/an-introduction-to-agent-based-modeling/.

---

*End of review. This document is surface (1) of baseAgent's Phase 1 literature program — the
foundations of agent-based computation. It establishes the trusted-simple-agent assumption as
universal across the ABM canon and names its breakdown under LLM+Goose agents as baseAgent's
research gap; the confinement mechanism that answers the gap is developed in the sibling
security/POLA review. Surface-#4 relevance records are authored under `references/library/`; see
the manifest note there for the vector-build status.*
